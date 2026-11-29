"""Render Japanese, data-driven MP4s with a bounded public distribution budget."""
import argparse
from collections import namedtuple
from contextlib import contextmanager
from dataclasses import asdict
from hashlib import sha256
import json
from math import pi
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urljoin
from urllib.request import Request, urlopen
import wave

import numpy as np
from PIL import Image

from gcfi.reports import MARKET_LINK
from gcfi.narration import VOICE, VOICE_LICENSE, Synthesizer, model_root, prepare
from gcfi.video_scene import ease, renderer, signed_rows
from gcfi.video_story import archive, chapters

MANIFEST = 'media/index.json'
MEDIA_BUDGET = 13 * 1024 * 1024
PROFILES = {
    'x-video': (1920, 1080, 960, 540, 40, 475),
    'vertical': (1080, 1920, 486, 864, 40, 475),
    'documentary': (1920, 1080, 960, 540, 180, 280),
}
FPS = 30
Cue = namedtuple('Cue', 'start end text')


def key_for(brief, frames, stories):
    payload = {'date': brief['as_of'], 'source_edition': brief['source_edition'], 'equities': brief['equities'],
               'frames': frames, 'profiles': PROFILES, 'fps': FPS,
               'stories': {key: [asdict(part) for part in story] for key, story in stories.items()}}
    generator = Path(__file__).parent
    code = b''.join((generator/name).read_bytes() for name in ('video.py', 'video_scene.py', 'video_story.py',
                                                              'narration.py'))
    return sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()+code).hexdigest()


def accelerate(sound, ratio):
    result = subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar','48000','-ac','1','-i','pipe:0',
                             '-af',f'atempo={ratio:.5f}','-f','f32le','pipe:1'],
                            input=sound.astype('<f4').tobytes(), check=True, capture_output=True, timeout=8)
    return np.frombuffer(result.stdout, dtype='<f4')


def write_wav(target, story, runtime, voice):
    hz = 48000
    audio = np.zeros(hz*runtime, dtype=np.float32)
    interval = runtime/len(story)
    cues = []
    for number, chapter in enumerate(story):
        start = number*interval
        phrases = []
        for text in chapter.narration:
            phrases.append((text, voice.speak(text)))
        spoken = sum(len(snd) for _, snd in phrases)/hz
        available = interval-.80-.28*(len(phrases)-1)
        cursor = start+.20
        for text, sound in phrases:
            if spoken > available:
                sound = accelerate(sound, spoken/available)
            if not np.isfinite(sound).all() or len(sound) < hz*.18 or np.sqrt(np.mean(sound**2)) < .014:
                raise ValueError('Narration became invalid before encoding')
            begin = round(cursor*hz)
            end = begin + len(sound)
            if end > min(len(audio), round((start+interval-.07)*hz)):
                raise ValueError('Narration and chapter timestamps disagree')
            audio[begin:end] += sound
            finish = end/hz
            cues.append(Cue(cursor, finish, text))
            cursor = finish+.28
        t = np.arange(hz//3, dtype=np.float32)/hz
        effect = .017*np.exp(-13*t)*(np.sin(2*pi*220*t)+.32*np.sin(2*pi*440*t))
        trigger = round(start*hz)
        audio[trigger:trigger+len(t)] += effect
    with wave.open(str(target), 'wb') as output:
        output.setparams((1, 2, hz, 0, 'NONE', 'not compressed'))
        output.writeframes((np.clip(audio,-.98,.98)*32767).astype('<i2').tobytes())
    return cues


def timestamp(seconds):
    ms = round(seconds*1000)
    hh, rest = divmod(ms, 3_600_000)
    mm, rest = divmod(rest, 60_000)
    ss, ms = divmod(rest, 1000)
    return f'{hh:02d}:{mm:02d}:{ss:02d}.{ms:03d}'


def vtt(cues):
    return 'WEBVTT\n\n' + '\n'.join(f'{timestamp(c.start)} --> {timestamp(c.end)}\n{c.text}\n' for c in cues)


@contextmanager
def pipe_video(args):
    process = subprocess.Popen(args, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        yield process.stdin
        process.stdin.close()
        process.stdin = None
        _, stderr = process.communicate(timeout=120)
        if process.returncode:
            raise RuntimeError(stderr.decode(errors='replace'))
    except BaseException:
        if process.poll() is None:
            process.kill()
        _, error = process.communicate()
        if error:
            print(error.decode(errors='replace'))
        raise


def caption_lines(text):
    if len(text) < 26:
        return (text,)
    pivot = len(text)//2
    options = [i+1 for i,ch in enumerate(text) if ch in '、。' and abs(i-pivot) <= 12]
    pivot = min(options, key=lambda i: abs(i-pivot)) if options else pivot
    return text[:pivot], text[pivot:]


def render_file(key, args, story, brief, frames, media, voice):
    width, height, draw_width, draw_height, runtime, maxrate = args
    peak = {mode: max(1, max((abs(value) for frame in frames
                             for side in signed_rows(frame, part, brief) for _, value in side), default=1))
            for mode, part in {part.mode: part for part in story}.items()}
    render = renderer(draw_width, draw_height, brief, frames, peak)
    target = media / f'{key}.mp4'
    with TemporaryDirectory() as temp:
        audio = Path(temp) / 'narration.wav'
        cues = write_wav(audio, story, runtime, voice)
        (media / f'{key}.vtt').write_text(vtt(cues))
        (media / f'{key}.txt').write_text('\n\n'.join(f"{part.title}\n"+'\n'.join(part.narration)
                                                       for part in story) + '\n')
        length = runtime/len(story)
        command = ['ffmpeg','-hide_banner','-loglevel','error','-y','-filter_threads','2',
                   '-f','rawvideo','-pix_fmt','rgb24','-s',f'{draw_width}x{draw_height}','-r',str(FPS),'-i','pipe:0',
                   '-i',str(audio),'-vf',f'scale={width}:{height}:flags=lanczos','-c:v','libx264','-threads','4',
                   '-preset','fast','-crf','20','-maxrate',f'{maxrate}k','-bufsize',f'{maxrate}k',
                   '-pix_fmt','yuv420p','-g',str(FPS*3),'-c:a','aac','-b:a','48k',
                   '-movflags','+faststart','-t',str(runtime),str(target)]
        cue_at = 0
        with pipe_video(command) as stream:
            for index in range(runtime*FPS):
                at = index/FPS
                part = min(len(story)-1, int(at/length))
                while cue_at < len(cues) and at >= cues[cue_at].end:
                    cue_at += 1
                caption = (caption_lines(cues[cue_at].text) if cue_at < len(cues) and at >= cues[cue_at].start else ())
                elapsed = at-part*length
                image = render(story[part], at, elapsed/length, caption)
                if part and elapsed < .30:
                    previous = render(story[part-1], at, 1., ())
                    image = Image.blend(previous, image, ease(elapsed/.30))
                if key == 'x-video' and index == FPS:
                    image.save(media/'poster.jpg', quality=89, optimize=True)
                stream.write(image.tobytes())
    return probe(target, args)


def probe(path, args):
    width, height, _, _, runtime, _ = args
    command = ['ffprobe','-v','error','-show_entries',
               'format=duration:stream=codec_type,codec_name,pix_fmt,width,height,avg_frame_rate',
               '-of','json',str(path)]
    data = json.loads(subprocess.check_output(command, timeout=20))
    video = next(row for row in data['streams'] if row['codec_type'] == 'video')
    audio = next((row for row in data['streams'] if row['codec_type'] == 'audio'), {})
    if ((video['width'], video['height'], video['avg_frame_rate'], video['codec_name'], video['pix_fmt'],
         audio.get('codec_name')) != (width, height, f'{FPS}/1','h264','yuv420p','aac')
            or abs(float(data['format']['duration'])-runtime) > .15):
        raise ValueError(f'Invalid distribution MP4 encoding: {path.name}')
    with path.open('rb') as source:
        header = source.read(8192)
    if b'ftyp' not in header[:32] or b'moov' not in header:
        raise ValueError(f'Invalid fast-start MP4: {path.name}')
    return {'path': path.name, 'width': width, 'height': height, 'fps': FPS,
            'duration': runtime, 'bytes': path.stat().st_size, 'sha256': digest(path),
            'caption': path.with_suffix('.vtt').name, 'transcript': path.with_suffix('.txt').name}


def digest(path):
    with path.open('rb') as file:
        from hashlib import file_digest
        return file_digest(file, 'sha256').hexdigest()


def media_get(name, limit):
    with urlopen(Request(urljoin(MARKET_LINK, f'media/{name}'),
                         headers={'User-Agent':'GCFI/1.0 public statistical dashboard'}), timeout=18) as r:
        body = r.read(limit+1)
    if not body or len(body) > limit:
        raise ValueError(f'Published media exceeds its size cap: {name}')
    return body


def reuse(media, fingerprint):
    try:
        old = json.loads(media_get('index.json', 20_000))
        if old.get('fingerprint') != fingerprint or set(old.get('files', {})) != set(PROFILES):
            return False
        for key, meta in old['files'].items():
            name = f'{key}.mp4'
            downloaded = media_get(name, MEDIA_BUDGET)
            if len(downloaded) != meta['bytes'] or sha256(downloaded).hexdigest() != meta['sha256']:
                return False
            (media/name).write_bytes(downloaded)
            for ext in ('vtt','txt'):
                name = f'{key}.{ext}'
                (media/name).write_bytes(media_get(name, 30_000))
        (media/'poster.jpg').write_bytes(media_get('poster.jpg', 500_000))
        (media/'index.json').write_text(json.dumps(old, ensure_ascii=False))
        verify(media)
        return True
    except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError) as error:
        print(f'Video reuse unavailable: {error}')
        return False


def verify(media):
    manifest = json.loads((media/'index.json').read_text())
    if manifest['status'] == 'missing':
        return
    if set(manifest['files']) != set(PROFILES) or manifest['voice_license'] != VOICE_LICENSE:
        raise ValueError('Incomplete video product or narration attribution')
    if sum(path.stat().st_size for path in media.iterdir()) > MEDIA_BUDGET:
        raise ValueError('Public video budget exceeded')
    for key, profile in PROFILES.items():
        declared = manifest['files'][key]
        if declared != probe(media/f'{key}.mp4', profile) or not (media/f'{key}.vtt').read_text().startswith('WEBVTT\n'):
            raise ValueError('Published media assets do not match the manifest')
        if not (media/f'{key}.txt').read_text().strip():
            raise ValueError('Missing narration transcript')
        verify_audio(media/f'{key}.mp4', (media/f'{key}.vtt').read_text())
    if not (media/'poster.jpg').read_bytes().startswith(b'\xff\xd8'):
        raise ValueError('Missing video poster')


def decode_seconds(clock):
    hour, minute, second = clock.split(':')
    return int(hour)*3600+int(minute)*60+float(second)


def verify_audio(path, captions):
    command = ['ffmpeg','-v','error','-i',str(path),'-vn','-ac','1','-ar','48000','-f','f32le','pipe:1']
    waveform = np.frombuffer(subprocess.check_output(command, timeout=40), dtype='<f4')
    cues = re.findall(r'([\d:.]+) --> ([\d:.]+)', captions)
    if not cues or not np.isfinite(waveform).all() or np.max(np.abs(waveform), initial=0.) >= .999:
        raise ValueError(f'Missing or clipped audio in {path.name}')
    previous = 0
    for first,last in cues:
        start, end = (round(decode_seconds(x)*48000) for x in (first,last))
        if not previous <= start < end <= waveform.size or np.sqrt(np.mean(waveform[start:end]**2)) < .014:
            raise ValueError(f'Inaudible or misaligned caption in {path.name} at {first}')
        previous = end


def build(output, *, try_reuse=True):
    brief = json.loads((output/'reports/index.json').read_text())
    etfs = json.loads((output/'etf-open.json').read_text())
    media = output/'media'
    with TemporaryDirectory(dir=output) as directory:
        temporary = Path(directory)
        if brief['status'] != 'ready':
            (temporary/'index.json').write_text('{"status":"missing"}')
        else:
            frames = archive(etfs['sessions'], etfs['labels'])
            research = json.loads((output/'reports/research.json').read_text())
            stories = {key: chapters(brief, frames, research, detailed=key == 'documentary') for key in PROFILES}
            fingerprint = key_for(brief, frames, stories)
            if not (try_reuse and reuse(temporary, fingerprint)):
                voice = Synthesizer(prepare(model_root()))
                files = {key: render_file(key, size, stories[key], brief, frames, temporary, voice)
                         for key, size in PROFILES.items()}
                manifest = {'status':'ready','as_of':brief['as_of'],'fingerprint':fingerprint,'files':files,
                            'source':brief['source'],'source_edition':brief['source_edition'],
                            'voice':VOICE, 'fallback_sentences':len(voice.fallback),
                            'voice_license':VOICE_LICENSE}
                (temporary/'index.json').write_text(json.dumps(manifest, ensure_ascii=False))
                verify(temporary)
            else:
                print(f'Reused verified video edition {brief["as_of"]}')
        if media.exists():
            shutil.rmtree(media)
        shutil.copytree(temporary, media)
    print(f'Video bundle: {sum(path.stat().st_size for path in media.iterdir()):,} bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--fresh', action='store_true')
    args = parser.parse_args()
    build(args.output, try_reuse=not args.fresh)

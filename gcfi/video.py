"""Render Japanese, data-driven MP4s with a bounded public distribution budget."""
import argparse
from bisect import bisect_right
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
from gcfi.video_scene import ease
from gcfi.video_market import SCENES, SHORT_SCENES, SUBJECT, renderer, sections, short_sections

MANIFEST = 'media/index.json'
MEDIA_BUDGET = 13 * 1024 * 1024
PROFILES = {
    'x-video': (1920, 1080, 960, 540, 40, 475),
    'vertical': (1080, 1920, 486, 864, 29, 475),
    'documentary': (1920, 1080, 960, 540, 180, 280),
}
FPS = 30
Cue = namedtuple('Cue', 'start end text chapter focus')
STORY_PROTOCOL = 'market-map-v1'


def key_for(episode, stories):
    payload = {'episode': episode, 'protocol': STORY_PROTOCOL, 'profiles': PROFILES, 'fps': FPS,
               'stories': {key: [asdict(part) for part in story] for key, story in stories.items()}}
    generator = Path(__file__).parent
    code = b''.join((generator/name).read_bytes() for name in ('video.py', 'video_scene.py', 'video_evidence.py',
                                                              'video_story.py', 'video_market.py', 'narration.py'))
    return sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()+code).hexdigest()


def accelerate(sound, ratio):
    result = subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar','48000','-ac','1','-i','pipe:0',
                             '-af',f'atempo={ratio:.5f}','-f','f32le','pipe:1'],
                            input=sound.astype('<f4').tobytes(), check=True, capture_output=True, timeout=8)
    return np.frombuffer(result.stdout, dtype='<f4')


def chapter_spans(durations, runtime):
    if runtime < 60:
        return [runtime/len(durations)]*len(durations), .28
    sentences = sum(len(chapter) for chapter in durations)
    spoken = sum(sum(chapter) for chapter in durations)
    if spoken+.8*len(durations)+.28*(sentences-len(durations)) >= runtime:
        return [runtime/len(durations)]*len(durations), .28
    # Give each sentence a similar reading pause, so a one-line opening
    # does not consume the same time as a three-part evidence chapter.
    extra = (runtime-spoken)/sentences
    return [sum(part)+extra*len(part) for part in durations], max(.28, min(extra*.78, 6.))


def write_wav(target, story, runtime, voice):
    hz = 48000
    audio = np.zeros(hz*runtime, dtype=np.float32)
    if runtime <= 30:
        # Original synthesized bed. Fade the ends and keep it below the narration.
        timeline=np.arange(audio.size,dtype=np.float32)/hz
        envelope=np.minimum(1,np.minimum(timeline,runtime-timeline))
        for frequency in (110, 164.81, 220, 261.63):
            audio += (.003*envelope*(.55+.45*np.sin(2*pi*.24*timeline))*np.sin(2*pi*frequency*timeline)).astype(np.float32)
    cues = []
    prepared = []
    for chapter in story:
        sounds = []
        for beat in chapter.beats:
            spoken_text = beat.narration or re.sub(r'(?<=\d),(?=\d)', '', beat.caption)
            sounds.append(voice.speak(spoken_text))
        prepared.append(sounds)
    intervals, gap = chapter_spans([[len(sound)/hz for sound in part] for part in prepared], runtime)
    start = 0.
    starts = []
    for chapter, sounds, interval in zip(story, prepared, intervals):
        starts.append(start)
        phrases = list(zip(chapter.beats, sounds))
        spoken = sum(len(snd) for _, snd in phrases)/hz
        available = interval-.80-gap*(len(phrases)-1)
        cursor = start+.20
        for beat, sound in phrases:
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
            cues.append(Cue(cursor, finish, beat.caption, chapter.key, beat.focus))
            cursor = finish+gap
        t = np.arange(hz//3, dtype=np.float32)/hz
        effect = .017*np.exp(-13*t)*(np.sin(2*pi*220*t)+.32*np.sin(2*pi*440*t))
        trigger = round(start*hz)
        audio[trigger:trigger+len(t)] += effect
        start += interval
    with wave.open(str(target), 'wb') as output:
        output.setparams((1, 2, hz, 0, 'NONE', 'not compressed'))
        output.writeframes((np.clip(audio,-.98,.98)*32767).astype('<i2').tobytes())
    return cues, starts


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
    tokens = [m.span() for m in re.finditer(
        r'\d[\d,.]*(?:億[\d,]*)?(?:万)?(?:米ドル|円|％|件|収録日|営業日|週間|倍)?|[A-Za-z][A-Za-z0-9&.-]*',text)]
    leading = '）)］」』】、。！？ぁぃぅぇぉっゃゅょァィゥェォッャュョー'
    trailing = '（(［「『【'
    allowed = [i for i in range(1,len(text)) if text[i] not in leading and text[i-1] not in trailing
               and all(not a<i<b for a,b in tokens)]
    options = [i for i in allowed if text[i-1] in '、。）)' and abs(i-pivot) <= 11]
    pivot = min(options or allowed, key=lambda i: abs(i-pivot), default=pivot)
    return text[:pivot], text[pivot:]


def render_file(key, args, story, episode, media, voice):
    width, height, draw_width, draw_height, runtime, maxrate = args
    render = renderer(draw_width, draw_height, episode, story)
    target = media / f'{key}.mp4'
    with TemporaryDirectory() as temp:
        audio = Path(temp) / 'narration.wav'
        cues, starts = write_wav(audio, story, runtime, voice)
        (media / f'{key}.vtt').write_text(vtt(cues))
        (media / f'{key}.en.vtt').write_text(vtt(english_captions(cues,episode)),encoding='utf-8')
        (media / f'{key}.txt').write_text('\n\n'.join(f"{part.title}\n"+'\n'.join(beat.caption for beat in part.beats)
                                                       for part in story) + '\n')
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
                part = bisect_right(starts, at)-1
                while cue_at < len(cues) and at >= cues[cue_at].end:
                    cue_at += 1
                speaking = cues[cue_at] if cue_at < len(cues) and cues[cue_at].start <= at else None
                prior = cues[cue_at-1] if cue_at else None
                section = story[part]
                focus = speaking.focus if speaking else prior.focus if prior and prior.chapter==section.key else section.beats[0].focus
                caption = caption_lines(speaking.text) if speaking else ()
                elapsed = at-starts[part]
                image = render(section, at, focus, caption, elapsed)
                if part and elapsed < .30:
                    previous = render(story[part-1], at, story[part-1].beats[-1].focus, (), at-starts[part-1])
                    image = Image.blend(previous, image, ease(elapsed/.30))
                if key == 'x-video' and index == FPS:
                    image.save(media/'poster.jpg', quality=89, optimize=True)
                stream.write(image.tobytes())
    return probe(target, args), [cue._asdict() for cue in cues]


def english_captions(cues, episode):
    def cash(value):
        return f'{value:+,.0f} USD'
    focus=episode['focus']
    captions={
        'market':f'{episode["date"]}: estimated net subscriptions for U.S.-listed ETFs: {cash(episode["net"])}.',
        'map':'Green is inflow and red is outflow. The central pool is schematic, and direct routes are unverified.',
        'regions':'U.S.-listed ETF flows grouped by the funds’ geographic exposure.',
        'sectors':'Industry groups of U.S.-listed ETFs, measured by estimated net subscriptions.',
        'themes':'Investment themes of U.S.-listed ETFs, measured by estimated net subscriptions.',
        'funds':f'{focus["ticker"]}: estimated net subscriptions of {cash(focus["flow"])}.',
        'history':'Daily observations can cover different numbers of funds. Source: ETFIQ.',
        'follow':'Follow global capital flows for free. Search GCFI. Link in profile.',
    }
    return [cue._replace(text=captions[cue.chapter]) for cue in cues]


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


def reuse(media, fingerprint, *, through=None):
    try:
        old = json.loads(media_get('index.json', 20_000))
        matches = (old.get('fingerprint') == fingerprint if through is None
                   else bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', old.get('as_of', ''))) and old['as_of'] <= through)
        if not matches or set(old.get('files', {})) != set(PROFILES):
            return False
        for key, meta in old['files'].items():
            name = f'{key}.mp4'
            downloaded = media_get(name, MEDIA_BUDGET)
            if len(downloaded) != meta['bytes'] or sha256(downloaded).hexdigest() != meta['sha256']:
                return False
            (media/name).write_bytes(downloaded)
            for ext in ('vtt','en.vtt','txt'):
                name = f'{key}.{ext}'
                (media/name).write_bytes(media_get(name, 30_000))
        (media/'poster.jpg').write_bytes(media_get('poster.jpg', 500_000))
        (media/'story.json').write_bytes(media_get('story.json', 50_000))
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
    if (set(manifest['files']) != set(PROFILES) or manifest['voice_license'] != VOICE_LICENSE
            or manifest.get('story_protocol') != STORY_PROTOCOL):
        raise ValueError('Incomplete video product or narration attribution')
    if sum(path.stat().st_size for path in media.iterdir()) > MEDIA_BUDGET:
        raise ValueError('Public video budget exceeded')
    storyboard = json.loads((media/'story.json').read_text())
    if (storyboard.get('market') != SUBJECT or manifest['subject'] != SUBJECT
            or set(storyboard['tracks']) != set(PROFILES)):
        raise ValueError('Missing market-flow video storyboard')
    for key, profile in PROFILES.items():
        declared = manifest['files'][key]
        captions = (media/f'{key}.vtt').read_text()
        cues = [Cue(**item) for item in storyboard['tracks'][key]]
        if (declared != probe(media/f'{key}.mp4', profile) or captions != vtt(cues)
                or tuple(dict.fromkeys(cue.chapter for cue in cues)) != (SHORT_SCENES if key=='vertical' else SCENES)
                or cues[0].focus != 'headline' or cues[0].start > .5 or 'NO TRADE' in captions):
            raise ValueError('Published media assets do not match the manifest')
        if not (media/f'{key}.txt').read_text().strip():
            raise ValueError('Missing narration transcript')
        en=(media/f'{key}.en.vtt').read_text()
        if not en.startswith('WEBVTT') or re.findall(r'([\d:.]+ --> [\d:.]+)', captions)!=re.findall(r'([\d:.]+ --> [\d:.]+)',en):
            raise ValueError('English caption timestamps diverge from the narration')
        verify_audio(media/f'{key}.mp4', captions)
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
    media = output/'media'
    with TemporaryDirectory(dir=output) as directory:
        temporary = Path(directory)
        if brief['status'] != 'ready' or not brief.get('market_video'):
            (temporary/'index.json').write_text('{"status":"missing"}')
        else:
            episode = brief['market_video']
            stories = {key: short_sections(episode) if key=='vertical' else sections(episode, detailed=key=='documentary')
                       for key in PROFILES}
            fingerprint = key_for(episode, stories)
            if not (try_reuse and reuse(temporary, fingerprint)):
                voice = Synthesizer(prepare(model_root()))
                results = {key: render_file(key, size, stories[key], episode, temporary, voice)
                           for key, size in PROFILES.items()}
                files = {key:result[0] for key,result in results.items()}
                (temporary/'story.json').write_text(json.dumps({'market':SUBJECT, 'as_of':episode['date'],
                    'tracks':{key:result[1] for key,result in results.items()}}, ensure_ascii=False))
                manifest = {'status':'ready','as_of':brief['as_of'],'fingerprint':fingerprint,'files':files,
                            'source':brief['source'],'source_edition':brief['source_edition'],
                            'story_protocol':STORY_PROTOCOL, 'subject':SUBJECT,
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
    parser.add_argument('--published', action='store_true')
    args = parser.parse_args()
    if args.published:
        through = json.loads((args.output/'reports/index.json').read_text())['as_of']
        media = args.output/'media'
        media.mkdir(exist_ok=True)
        if not reuse(media, None, through=through):
            raise SystemExit('Could not retain the verified published video edition')
    else:
        build(args.output, try_reuse=not args.fresh)

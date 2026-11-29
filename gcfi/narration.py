"""Japanese offline narration with pinned Kokoro weights and pronounceable typography."""
from hashlib import file_digest
from functools import lru_cache
from pathlib import Path
from urllib.request import Request, urlopen
import argparse
import json
import os
import re

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

VOICE = 'Kokoro-82M · Kumo / hexgrad'
VOICE_LICENSE = 'https://huggingface.co/hexgrad/Kokoro-82M/blob/main/LICENSE'
ROOT = 'https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/1939ad2a8e416c0acfeecc08a694d14ef25f2231/'
ASSETS = {
    'model.onnx': (ROOT+'onnx/model.onnx',
                   '8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb', 325_532_232),
    'jm_kumo.bin': (ROOT+'voices/jm_kumo.bin',
                    '09e959d239724c734d65661f06f14cdabcddfd476bfaaad905a937099ae9e64f', 522_240),
    'config.json': ('https://huggingface.co/hexgrad/Kokoro-82M/raw/f3ff3571791e39611d31c381e3a41a3af07b4987/config.json',
                    '5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f', 16_000),
}
READINGS = {
    'NASDAQ': 'ナスダック', 'ETF': 'イーティーエフ', 'NAV': '基準価額', 'USD': '米ドル',
    'SOXX': 'ソックス', 'SOXL': 'エスオーエックスエル', 'SMH': 'エスエムエイチ',
    'SPY': 'エスピーワイ', 'QQQ': 'キューキューキュー', 'IWM': 'アイダブリューエム',
    'IBIT': 'アイビット', 'GCFI': 'ジーシーエフアイ', 'N-PORT': 'エヌポート',
    '純設定': 'じゅんせってい', '純資産': 'じゅんしさん', '基準価額': 'きじゅんかがく',
    'NO TRADE': 'ノートレード',
}
LETTERS = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ',
                   'エー ビー シー ディー イー エフ ジー エイチ アイ ジェイ ケイ エル エム エヌ オー ピー キュー アール エス ティー ユー ブイ ダブリュー エックス ワイ ゼット'.split()))
DIGITS = 'ゼロ いち に さん よん ご ろく なな はち きゅう'.split()


def reading(text):
    codes = re.compile(r'(?<![A-Z])[A-Z]{2,6}(?![A-Z])')
    for phrase, spoken in READINGS.items():
        pattern = r'(?<![A-Z])'+re.escape(phrase)+r'(?![A-Z])' if phrase[0].isascii() else re.escape(phrase)
        text = re.sub(pattern, lambda _: spoken, text)
    text = codes.sub(lambda match: ''.join(LETTERS[ch] for ch in match[0]), text)
    text = re.sub(r'(\d+)\.(\d+)', lambda m: m[1]+'てん'+''.join(DIGITS[int(x)] for x in m[2]), text)
    return text.replace('％', 'パーセント').replace('%', 'パーセント').replace('σ', '標準偏差').replace('−', 'マイナス')


def valid_asset(path, expected, limit):
    if not path.is_file() or path.stat().st_size > limit:
        return False
    with path.open('rb') as file:
        return file_digest(file, 'sha256').hexdigest() == expected


def prepare(root):
    root.mkdir(parents=True, exist_ok=True)
    for name, (url, digest, limit) in ASSETS.items():
        path = root/name
        if valid_asset(path, digest, limit):
            continue
        temporary = path.with_suffix('.download')
        try:
            request = Request(url, headers={'User-Agent':'GCFI media renderer / pinned open-weight model'})
            with urlopen(request, timeout=45) as response, temporary.open('wb') as file:
                total = 0
                while chunk := response.read(1024*1024):
                    total += len(chunk)
                    if total > limit:
                        raise ValueError(f'Voice file exceeds limit: {name}')
                    file.write(chunk)
            if not valid_asset(temporary, digest, limit):
                raise ValueError(f'Voice file checksum mismatch: {name}')
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return root


def model_root():
    return Path(os.environ.get('GCFI_VOICE_DIR', '.cache/voice'))


class Synthesizer:
    def __init__(self, root):
        import onnxruntime as ort
        from misaki.ja import JAG2P
        self.g2p = JAG2P()
        self.vocab = json.loads((root/'config.json').read_text())['vocab']
        self.styles = np.fromfile(root/'jm_kumo.bin', dtype='<f4').reshape(-1,256)
        self.fallback = set()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.model = ort.InferenceSession(str(root/'model.onnx'), sess_options=options, providers=['CPUExecutionProvider'])

    def neural(self, text, speed):
        phonemes, _ = self.g2p(reading(text))
        ids = [self.vocab[ch] for ch in phonemes if ch in self.vocab]
        if not ids or len(ids) >= len(self.styles):
            raise ValueError('Narration sentence is empty or too long')
        result, *_ = self.model.run(None, {'input_ids': np.array([[0,*ids,0]], dtype=np.int64),
                                           'style': self.styles[len(ids)][None,:],
                                           'speed': np.array([speed], dtype=np.float32)})
        raw = result.reshape(-1)
        if not np.isfinite(raw).all() or np.max(np.abs(raw), initial=0.) > 8:
            raise ValueError('Neural model returned invalid samples')
        return clean(resample_poly(raw,2,1))

    @lru_cache(maxsize=48)
    def speak(self, text, speed=.98):
        try:
            return self.neural(text, speed)
        except ValueError as error:
            print(f'Neural phrase required a fallback: {error}')
        from pyopenjtalk import tts
        sound, sample_rate = tts(reading(text), speed=1.)
        if sample_rate != 48000:
            raise ValueError('Unexpected backup sample rate')
        self.fallback.add(text)
        return clean(sound/32768.)


def clean(sound):
    if len(sound) < 12000 or not np.isfinite(sound).all():
        raise ValueError('Voice segment is non-finite or too short')
    sound = sosfilt(butter(2, (70,10400), fs=48000, btype='bandpass', output='sos'), sound)
    span = np.flatnonzero(np.abs(sound) > max(.003, float(np.max(np.abs(sound)))*.015))
    if len(span) == 0:
        raise ValueError('Japanese narration is silent')
    sound = sound[max(0,span[0]-1200):span[-1]+3600].astype(np.float32)
    rms = float(np.sqrt(np.mean(sound**2)))
    peak = float(np.max(np.abs(sound)))
    if len(sound) < 12000 or not .003 < rms < 8:
        raise ValueError('Voice segment has invalid speech energy')
    gain = min(.68/peak, .126/rms)
    ramp = min(280, len(sound)//3)
    sound[:ramp] *= np.linspace(0,1,ramp)
    sound[-ramp:] *= np.linspace(1,0,ramp)
    return sound*gain


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prepare', action='store_true', required=True)
    parser.parse_args()
    path = prepare(model_root())
    print(f'Verified voice files: {sum((path/key).stat().st_size for key in ASSETS):,} bytes')

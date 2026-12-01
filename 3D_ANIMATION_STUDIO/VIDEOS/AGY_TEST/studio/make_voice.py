#!/usr/bin/env python3
"""Local Qwen3-TTS voice generation + Whisper word alignment for AGY_TEST (Apache-2.0, CPU only)."""
import json
import os
import re
import subprocess
import sys
import time

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)
STUDIO = os.path.abspath(os.path.join(VIDEO, '..', '..'))
SCRIPT_P = os.path.join(VIDEO, 'script.json')
NAR_DIR = os.path.join(VIDEO, 'audio', 'narration')
LINES_DIR = os.path.join(NAR_DIR, 'lines')

REF_AUDIO = {
    'N': (
        os.path.join(STUDIO, 'VIDEOS', 'VIDEO_026', 'audio', 'narration', 'raw_lines', 'N01.wav'),
        "Bob texted: Don't open the door... while sitting next to you.",
    ),
    'M': (
        os.path.join(STUDIO, 'VIDEOS', 'VIDEO_026', 'audio', 'narration', 'raw_lines', 'M01.wav'),
        "Bob... did you just text me?",
    ),
}

MODEL_ID = os.environ.get('QWEN_TTS_MODEL', 'Qwen/Qwen3-TTS-12Hz-0.6B-Base')


def _norm(s):
    return re.sub(r"[^a-z0-9' ]", ' ', s.lower()).split()


def _trim(y, sr, th=0.008, pad=0.09):
    a = np.abs(y)
    if a.max() < 1e-6:
        return y
    idx = np.where(a > th * a.max())[0]
    if not len(idx):
        return y
    return y[max(0, idx[0] - int(pad * sr)):min(len(y), idx[-1] + int(pad * sr))]


def _tempo(y, sr, rate):
    if abs(rate - 1.0) < 0.01:
        return y
    p_in = os.path.join(LINES_DIR, '_tmp_in.wav')
    p_out = os.path.join(LINES_DIR, '_tmp_out.wav')
    sf.write(p_in, y.astype(np.float32), sr)
    subprocess.run(['sox', p_in, p_out, 'tempo', '-s', f'{rate:.3f}'], check=True, stderr=subprocess.DEVNULL)
    out, _ = sf.read(p_out, dtype='float32')
    for p in (p_in, p_out):
        if os.path.exists(p):
            os.remove(p)
    return out


def _soft_fades(y, sr, fi_s=0.015, fo_s=0.090):
    y = y.astype(np.float32).copy()
    fi = min(len(y) // 4, int(fi_s * sr))
    fo = min(len(y) // 3, int(fo_s * sr))
    if fi > 1:
        y[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        y[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 2
    return y


def _to16k(y, sr):
    from scipy.signal import resample_poly
    return resample_poly(y, 16000, sr).astype(np.float32)


def make_silent_timing():
    """Fallback timing.json (no voice) if Qwen3-TTS is unavailable/timed out."""
    S = json.load(open(SCRIPT_P))
    os.makedirs(NAR_DIR, exist_ok=True)
    lines, words = [], []
    for ln in S['lines']:
        t0 = ln['start']
        t1 = ln['max_end'] - 0.15
        toks = ln['text'].split()
        dur = max(0.3, t1 - t0)
        for i, tok in enumerate(toks):
            words.append({
                'line': ln['id'],
                'text': tok,
                'start': round(t0 + dur * i / len(toks), 3),
                'end': round(t0 + dur * (i + 1) / len(toks), 3),
            })
        lines.append({'id': ln['id'], 'who': ln['who'], 'text': ln['text'], 'start': round(t0, 3), 'end': round(t1, 3)})
    json.dump({'voice': 'none', 'sample_rate': 24000, 'lines': lines, 'words': words, 'duration': S['duration']},
              open(os.path.join(NAR_DIR, 'timing.json'), 'w'), indent=1)
    print('SILENT_TIMING_OK')


def main():
    if '--silent' in sys.argv:
        make_silent_timing()
        return

    t_start = time.time()
    os.makedirs(LINES_DIR, exist_ok=True)
    S = json.load(open(SCRIPT_P))
    need_tts = any(not os.path.exists(os.path.join(LINES_DIR, f"{ln['id']}.wav")) for ln in S['lines'])
    model, prompts = None, {}
    if need_tts:
        import torch
        from qwen_tts import Qwen3TTSModel
        torch.set_num_threads(os.cpu_count() or 4)
        print(f'Loading {MODEL_ID} on CPU ({os.cpu_count()} threads)...', flush=True)
        t_load = time.time()
        model = Qwen3TTSModel.from_pretrained(MODEL_ID, device_map='cpu', dtype=torch.float32)
        print(f'Model loaded in {time.time() - t_load:.1f}s', flush=True)
        for who, (ref_wav, ref_txt) in REF_AUDIO.items():
            prompts[who] = model.create_voice_clone_prompt(ref_audio=ref_wav, ref_text=ref_txt)
            print(f'Voice prompt ready: {who} ({os.path.basename(ref_wav)})', flush=True)

    from faster_whisper import WhisperModel
    wm = WhisperModel('base.en', device='cpu', compute_type='int8')
    sr = 24000
    base_tempo = S.get('tempo', 1.05)

    placed_lines, placed_words, clips = [], [], []
    for idx, ln in enumerate(S['lines']):
        t_ln = time.time()
        lid = ln['id']
        who = ln['who']
        text_s = ln['text']
        out_wav = os.path.join(LINES_DIR, f'{lid}.wav')

        if os.path.exists(out_wav):
            y, sr = sf.read(out_wav, dtype='float32')
        else:
            best = None
            max_tok = max(36, int(12 * (0.55 * len(text_s.split()) + 2.2)))
            for take in range(2):
                torch.manual_seed(1000 * take + 10 + idx)
                ys, sr = model.generate_voice_clone(
                    text=text_s,
                    language='English',
                    voice_clone_prompt=prompts[who],
                    max_new_tokens=max_tok,
                )
                y0 = _trim(np.asarray(ys[0], np.float32), sr)
                segs, _ = wm.transcribe(_to16k(y0, sr), word_timestamps=False)
                hyp = _norm(' '.join(s.text for s in segs))
                ref = _norm(text_s)
                miss = sum(1 for x in ref if x not in hyp) + max(0, len(hyp) - len(ref))
                print(f'{lid} take {take}: {len(y0)/sr:.2f}s miss={miss} hyp="{" ".join(hyp)}" ({time.time()-t_ln:.1f}s)', flush=True)
                score = (miss, -float(np.std(y0)))
                if best is None or score < best[0]:
                    best = (score, y0)
                if miss == 0:
                    break
            y = best[1]
            sf.write(out_wav, y, sr)

        # Fit to slot cleanly with soft tempo adjustment + soft fades (never hard-cut)
        slot = ln['max_end'] - ln['start']
        tempo = ln.get('tempo', base_tempo)
        y_fit = _tempo(y, sr, tempo)
        if len(y_fit) / sr > slot:
            need = min(1.38, tempo * (len(y_fit) / sr) / max(0.3, slot - 0.05))
            y_fit = _tempo(y, sr, need)
            tempo = need
        y_fit = _soft_fades(y_fit, sr)
        d = len(y_fit) / sr
        t0 = ln['start']
        clips.append((t0, y_fit))

        # Word timestamps via faster-whisper
        segs, _ = wm.transcribe(_to16k(y_fit, sr), word_timestamps=True)
        hw = [w for s in segs for w in s.words]
        tw = text_s.split()
        if len(hw) == len(tw):
            spans = [(w.start, w.end) for w in hw]
        else:
            spans = [(d * i / len(tw), d * (i + 1) / len(tw)) for i in range(len(tw))]
        for word, (a, b) in zip(tw, spans):
            placed_words.append({'line': lid, 'text': word, 'start': round(t0 + a, 3), 'end': round(t0 + b, 3)})
        placed_lines.append({
            'id': lid, 'who': who, 'text': text_s,
            'start': round(t0, 3), 'end': round(t0 + d, 3), 'tempo': round(tempo, 3),
        })

    dur_s = S['duration']
    full = np.zeros(int(round(dur_s * sr)), dtype=np.float32)
    for t0, y_clip in clips:
        i0 = int(round(t0 * sr))
        m = min(len(y_clip), len(full) - i0)
        if m > 0:
            full[i0:i0 + m] += y_clip[:m]
    sf.write(os.path.join(NAR_DIR, 'narration_raw.wav'), full, sr)
    json.dump(
        {'voice': f'qwen3-tts ({MODEL_ID})', 'sample_rate': sr, 'lines': placed_lines, 'words': placed_words, 'duration': dur_s},
        open(os.path.join(NAR_DIR, 'timing.json'), 'w'),
        indent=1,
    )
    print(f'VOICE_OK {dur_s}s in {time.time() - t_start:.1f}s', flush=True)


if __name__ == '__main__':
    main()

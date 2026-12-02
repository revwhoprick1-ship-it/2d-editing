#!/usr/bin/env python3
"""Build museum night-shift tension score + custom stone/glass/beep SFX + studio SFX -> audio/mix_master.wav (-14 LUFS)."""
import json
import os
import subprocess
import sys
import time

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)
STUDIO = os.path.abspath(os.path.join(VIDEO, '..', '..'))
AUDIO_DIR = os.path.join(VIDEO, 'audio')
CUSTOM_DIR = os.path.join(AUDIO_DIR, 'custom_sfx')
sys.path.insert(0, os.path.join(STUDIO, 'PIPELINE', 'audio'))
import dsp  # noqa: E402

DURATION = 56.0


def _save_sfx(name, y):
    os.makedirs(CUSTOM_DIR, exist_ok=True)
    y = np.asarray(y, dtype=np.float32)
    pk = float(np.max(np.abs(y))) + 1e-6
    y = y / pk * 0.92
    sf.write(os.path.join(CUSTOM_DIR, f'{name}.wav'), y, dsp.SR)


def build_custom_sfx():
    sr = dsp.SR
    rng = np.random.default_rng(28028)

    # 1. Counter double-beep (0.55s)
    t = np.arange(int(0.55 * sr)) / sr
    b1 = np.sin(2 * np.pi * 1680 * t) * ((t >= 0.0) & (t < 0.11)) * np.exp(-t * 10)
    b2 = np.sin(2 * np.pi * 2120 * t) * ((t >= 0.16) & (t < 0.36)) * np.exp(-np.maximum(0, t - 0.16) * 8)
    _save_sfx('counter_beep', dsp.fade(b1 + b2, 0.005, 0.03))

    # 2. Heavy stone grind / head turn (0.9s)
    t = np.arange(int(0.9 * sr)) / sr
    n = rng.standard_normal(len(t))
    grind = dsp.bandpass(n, 140, 720) * (0.6 + 0.4 * np.sin(2 * np.pi * 18 * t))
    sub = np.sin(2 * np.pi * (85 - 25 * t) * t) * 0.5
    env = np.sin(np.pi * np.clip(t / 0.9, 0, 1)) ** 0.7
    _save_sfx('stone_grind', dsp.fade((grind * 0.7 + sub * 0.5) * env, 0.02, 0.08))

    # 3. Heavy stone footstep sprint on marble (0.35s)
    t = np.arange(int(0.35 * sr)) / sr
    thud = np.sin(2 * np.pi * (110 * np.exp(-t * 14) + 42) * t) * np.exp(-t * 16)
    clack = dsp.bandpass(rng.standard_normal(len(t)), 700, 2600) * np.exp(-t * 28) * 0.65
    _save_sfx('stone_step', dsp.fade(thud + clack, 0.003, 0.04))

    # 4. Fluorescent / museum relay click + buzz (0.35s)
    t = np.arange(int(0.35 * sr)) / sr
    click = dsp.bandpass(rng.standard_normal(len(t)), 1400, 5200) * np.exp(-t * 60)
    hum = np.sin(2 * np.pi * 120 * t) * np.exp(-t * 10) * 0.25
    _save_sfx('light_blink', dsp.fade(click + hum, 0.002, 0.04))

    # 5. Stone cracking & splitting open (1.3s)
    t = np.arange(int(1.3 * sr)) / sr
    cr = np.zeros_like(t)
    for ct in (0.05, 0.22, 0.44, 0.68, 0.92):
        m = t >= ct
        dt = t[m] - ct
        cr[m] += dsp.bandpass(rng.standard_normal(np.sum(m)), 450, 3400) * np.exp(-dt * 26)
        cr[m] += np.sin(2 * np.pi * 95 * dt) * np.exp(-dt * 18) * 0.6
    _save_sfx('stone_crack', dsp.fade(cr, 0.01, 0.10))

    # 6. Metal vent scrape above (1.6s)
    t = np.arange(int(1.6 * sr)) / sr
    sc = dsp.bandpass(rng.standard_normal(len(t)), 900, 3600) * (0.5 + 0.5 * np.sin(2 * np.pi * 6.5 * t))
    ring = np.sin(2 * np.pi * 410 * t) * 0.25 + np.sin(2 * np.pi * 635 * t) * 0.18
    env = np.sin(np.pi * np.clip(t / 1.6, 0, 1)) ** 0.6
    _save_sfx('vent_scrape', dsp.fade((sc * 0.65 + ring * 0.35) * env, 0.04, 0.12))

    # 7. Jumpscare glass shatter + stone shriek + sub slam (2.1s)
    t = np.arange(int(2.1 * sr)) / sr
    sub_hit = np.sin(2 * np.pi * (92 * np.exp(-t * 5) + 34) * t) * np.exp(-t * 2.5) * 1.1
    glass = dsp.highpass(rng.standard_normal(len(t)), 2200) * np.exp(-t * 4.5) * 0.8
    shriek_f = 620 + 280 * np.sin(2 * np.pi * 11 * t) * np.exp(-t * 1.2)
    shriek = np.tanh(2.5 * np.sin(2 * np.pi * np.cumsum(shriek_f) / sr)) * np.exp(-t * 1.6) * 0.65
    _save_sfx('jumpscare_shatter', dsp.fade(sub_hit + glass + shriek, 0.005, 0.15))

    # 8. Steel door bolt slam (0.7s)
    t = np.arange(int(0.7 * sr)) / sr
    slam = np.sin(2 * np.pi * 78 * t) * np.exp(-t * 12) + dsp.bandpass(rng.standard_normal(len(t)), 300, 1800) * np.exp(-t * 18) * 0.7
    bolt = np.sin(2 * np.pi * 920 * np.maximum(0, t - 0.18)) * (t >= 0.18) * np.exp(-np.maximum(0, t - 0.18) * 28) * 0.6
    _save_sfx('steel_bolt', dsp.fade(slam + bolt, 0.004, 0.06))


def build_music_bed(out_wav):
    """56s museum tension score with dead silence dip at 44.6-45.32s before jumpscare."""
    sr = dsp.SR
    n = int(round(DURATION * sr))
    t = np.arange(n) / sr

    sub = 0.21 * np.sin(2 * np.pi * 46.25 * t) + 0.13 * np.sin(2 * np.pi * 46.65 * t)
    ramp1 = np.clip((t - 3.0) / 24.0, 0.0, 1.0) ** 1.25
    ramp2 = np.clip((t - 25.0) / 15.0, 0.0, 1.0) ** 1.2
    c2 = dsp.saw(65.41, DURATION) * 0.13
    d2 = dsp.saw(69.30, DURATION) * 0.13 * ramp1
    g2 = dsp.saw(92.50, DURATION) * 0.11 * ramp2
    eerie = np.sin(2 * np.pi * 523.25 * t + 1.4 * np.sin(2 * np.pi * 0.45 * t)) * 0.04 * np.clip((t - 16.0) / 20.0, 0.0, 1.0)
    pad = dsp.lowpass(c2 + d2, 480.0, 2) + dsp.lowpass(g2, 860.0, 2) + eerie

    pulse = np.zeros(n)
    for p_start, p_end, rate in [(25.2, 38.2, 2.2), (38.2, 44.5, 3.2), (46.5, 55.6, 3.6)]:
        m = (t >= p_start) & (t < p_end)
        tm = t[m] - p_start
        beat = np.exp(-((tm * rate) % 1.0) * 9.0)
        pulse[m] = beat * np.sin(2 * np.pi * 54.0 * tm) * 0.26

    mono = sub + pad + pulse
    silence_mask = np.ones(n)
    for i_a, i_b, v0, v1 in [
        (44.40, 44.65, 1.0, 0.03),
        (44.65, 45.32, 0.03, 0.02),
        (45.32, 45.40, 0.02, 1.15),
    ]:
        a, b = int(i_a * sr), int(i_b * sr)
        silence_mask[a:b] = np.linspace(v0, v1, max(1, b - a))
    mono *= silence_mask

    L = mono * 0.88
    R = np.roll(mono, int(0.013 * sr)) * 0.88
    st = dsp.fade(np.stack([L, R], axis=1), 0.25, 0.25)
    sf.write(out_wav, st.astype(np.float32), sr)


def main():
    t0 = time.time()
    os.makedirs(AUDIO_DIR, exist_ok=True)
    build_custom_sfx()
    music_wav = os.path.join(AUDIO_DIR, 'music_score.wav')
    build_music_bed(music_wav)

    lib = {d['name']: 'AUDIO/' + d['file']
           for d in json.load(open(os.path.join(STUDIO, 'AUDIO', 'sound_effects', 'LIBRARY.json')))}

    def custom(name):
        return f'VIDEOS/VIDEO_028/audio/custom_sfx/{name}.wav'

    cues = []

    def add(t, src, gain, note, **kw):
        bus = kw.pop('bus', 'sfx')
        f = src if src.startswith('VIDEOS/') else lib[src]
        d = {'t': round(t, 3), 'file': f, 'gain': gain, 'bus': bus, 'note': note}
        d.update({k: v for k, v in kw.items() if v is not None})
        cues.append(d)

    # Ambience bed (museum room tone + sub dread, dips before jumpscare)
    add(0.0, 'dread_drone', -16, 'quiet museum hall sub dread', bus='amb', loop=True, dur=44.5, fade_in=0.25, fade_out=0.25)
    add(45.35, 'dread_drone', -14, 'dread returns on jumpscare', bus='amb', loop=True, dur=10.6, fade_in=0.05, fade_out=0.2)

    # Shot 1 (0.0-3.3s): Counter beeps 7/6 + stone head turns!
    add(0.00, custom('counter_beep'), -2.0, 'FRAME 0: counter beeps 7/6')
    add(0.95, custom('stone_grind'), -2.5, 'marble statue head grinds toward you')
    add(2.30, 'dramatic_hit', -6.0, 'realization hit')

    # Shot 2 (3.3-8.6s): Plaque + wet footprints
    add(3.30, 'whoosh_short', -7.5, 'pan to brass plaque')
    add(5.95, 'whoosh_short', -7.5, 'flashlight sweeps down to wet footprints')
    add(6.60, custom('stone_step'), -6.0, 'distant heavy stone step')

    # Shot 3 (8.6-13.9s): Hallway light blinks + sprinting stone boots
    for bt in (9.05, 10.60, 12.15):
        add(bt, custom('light_blink'), -3.5, 'ceiling light flickers off/on')
        add(bt + 0.14, custom('stone_step'), -2.0, 'heavy stone sprint step 1')
        add(bt + 0.36, custom('stone_step'), -1.5, 'heavy stone sprint step 2')

    # Shot 4 (13.9-19.2s): Security office lock + CCTV switch
    add(13.95, custom('steel_bolt'), -3.0, 'security glass door locks')
    add(16.70, custom('counter_beep'), -4.5, 'CCTV channel switches to CAM 4')

    # Shot 5 (19.2-25.2s): Camera 4 behind chair + whip spin
    add(19.25, 'glitch_stab', -5.5, 'CAM 4 glitch reveal behind chair')
    add(20.10, 'heartbeat_lubdub', -6.0, 'heartbeat rising', loop=True, dur=4.8, fade_out=0.2)
    add(22.00, 'whoosh_short', -5.0, 'spin around in chair')
    add(23.60, custom('stone_grind'), -5.5, 'faint stone scrape behind')

    # Shot 6 (25.2-31.1s): Power drops to moonlight + sprint across rotunda
    add(25.20, custom('light_blink'), -2.0, 'museum main power drops to moonlight')
    for ft in (25.8, 26.2, 26.6, 27.0, 27.4, 27.8, 28.2, 29.0, 29.4, 29.8):
        add(ft, 'footstep_hard', -5.0, 'sprinting across marble rotunda')

    # Shot 7 (31.1-38.3s): Balcony drop + stone cracks open + statue speaks
    add(31.15, 'bass_impact', -1.5, 'statue drops from balcony onto marble!')
    add(31.40, custom('stone_crack'), -1.5, 'marble face splits open')
    add(32.50, 'dramatic_hit', -4.0, 'glowing eyes ignite')

    # Shot 8 (38.3-45.3s): Dive into storage + bolt door + pounding -> silence -> vent scrape
    add(38.35, 'whoosh_short', -5.0, 'dive into restoration room')
    add(39.40, custom('steel_bolt'), -1.5, 'heavy steel door slams & bolts')
    add(40.10, custom('stone_step'), -1.5, 'heavy bang 1 on steel door')
    add(40.55, custom('stone_step'), -1.0, 'heavy bang 2 on steel door')
    add(42.85, custom('vent_scrape'), -3.0, 'claws scraping inside ceiling vent above')

    # Shot 9 (45.35-47.7s): JUMPSCARE!
    add(45.35, custom('jumpscare_shatter'), +1.5, 'JUMPSCARE: vent grate + glass shatters + stone shriek!')
    add(45.35, 'bass_impact', -2.0, 'chest-shaking sub hit')

    # Shot 10 (47.7-52.9s): Dragged back to Gallery 4 + your name on plaque
    add(47.75, 'whoosh_short', -5.0, 'dragged back to Gallery 4')
    add(50.00, custom('stone_grind'), -3.5, 'plaque carved reveal')
    add(51.10, 'heartbeat_lubdub', -4.5, 'pounding heart finale', loop=True, dur=4.4, fade_out=0.2)

    # Shot 11 (52.9-56.0s): Choice card + loop swell
    add(53.00, 'dramatic_hit', -4.5, 'choice card slam')
    add(55.05, 'loop_swell', -2.5, 'loop swell into Frame 0 beep!')

    nar_wav = os.path.join(AUDIO_DIR, 'narration', 'narration_raw.wav')
    if not os.path.exists(nar_wav):
        raise SystemExit(f'Missing {nar_wav} — wait for make_voice.py to finish!')

    cues_cfg = {
        'duration': DURATION,
        'loop': True,
        'narration': 'narration/narration_raw.wav',
        'narration_offset': 0.0,
        'music': 'music_score.wav',
        'music_gain_db': -8.5,
        'targets': {
            'narration_lufs': -16.0,
            'master_lufs': -14.0,
            'true_peak': -1.8,
            'duck_db': 7.0,
        },
        'cues': sorted(cues, key=lambda d: d['t']),
    }
    cues_p = os.path.join(AUDIO_DIR, 'cues.json')
    json.dump(cues_cfg, open(cues_p, 'w'), indent=1)

    subprocess.run([sys.executable, os.path.join(STUDIO, 'PIPELINE', 'audio', 'mix.py'), cues_p], check=True)
    print(f'AUDIO_MIX_DONE in {time.time() - t0:.2f}s')


if __name__ == '__main__':
    main()

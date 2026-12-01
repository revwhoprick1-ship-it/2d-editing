#!/usr/bin/env python3
"""Build procedural dread music bed + elevator horror SFX mix -> audio/mix_master.wav (-14 LUFS)."""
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
sys.path.insert(0, os.path.join(STUDIO, 'PIPELINE', 'audio'))
import dsp  # noqa: E402

DURATION = 12.0


def build_music_bed(out_wav):
    """Dark low-key 12 s elevator tension drone (55 Hz sub + minor-second dissonant swell, loop-ready)."""
    sr = dsp.SR
    n = int(round(DURATION * sr))
    t = np.arange(n) / sr
    # Deep 55 Hz sub drone with slow unsettling beat
    sub = 0.24 * np.sin(2 * np.pi * 55.0 * t) + 0.14 * np.sin(2 * np.pi * 55.35 * t)
    # Escalating dissonant strings/pad layer (D2 + Eb2 minor second tension)
    ramp_env = np.clip((t - 2.0) / 8.0, 0.0, 1.0) ** 1.4
    d2 = dsp.saw(73.42, DURATION) * 0.16 + dsp.saw(73.7, DURATION) * 0.12
    eb2 = dsp.saw(77.78, DURATION) * 0.15 * ramp_env
    high_tens = np.sin(2 * np.pi * 466.16 * t) * 0.04 * np.clip((t - 6.0) / 5.5, 0.0, 1.0)
    pad = dsp.lowpass(d2 + eb2, 420.0, 2) + high_tens
    mono = sub + pad
    # Stereo width via slight phase/delay offset
    L = mono * 0.9
    R = np.roll(mono, int(0.011 * sr)) * 0.9
    st = np.stack([L, R], axis=1)
    # Smooth loop fades
    st = dsp.fade(st, 0.25, 0.25)
    sf.write(out_wav, st.astype(np.float32), sr)


def main():
    t0 = time.time()
    os.makedirs(AUDIO_DIR, exist_ok=True)
    music_wav = os.path.join(AUDIO_DIR, 'music_score.wav')
    build_music_bed(music_wav)

    lib = {d['name']: 'AUDIO/' + d['file']
           for d in json.load(open(os.path.join(STUDIO, 'AUDIO', 'sound_effects', 'LIBRARY.json')))}

    cues = []

    def add(t, name, gain, note, **kw):
        bus = kw.pop('bus', 'sfx')
        d = {'t': round(t, 3), 'file': lib[name], 'gain': gain, 'bus': bus, 'note': note}
        d.update({k: v for k, v in kw.items() if v is not None})
        cues.append(d)

    # Ambience beds
    add(0.0, 'cable_hum', -10, 'elevator shaft motor hum', bus='amb', loop=True, dur=DURATION, fade_in=0.4, fade_out=0.2)
    add(0.0, 'dread_drone', -14, 'sub-bass dread bed', bus='amb', loop=True, dur=DURATION, fade_in=0.4, fade_out=0.2)

    # Shot 1 (0.0-3.2s): Frame-0 hit + eerie ding + flickering fluorescent + heartbeat
    add(0.0, 'scare_slam', -4, 'FRAME 0: sudden slam')
    add(0.08, 'elevator_ding_eerie', -7, 'eerie floor 13 ding')
    add(0.85, 'flicker_buzz', -9, 'fluorescent light flicker')
    add(1.60, 'elev_door_slide', -8, 'doors straining wider')
    add(2.35, 'flicker_buzz', -10, 'fluorescent stutter')

    # Shot 2 (3.2-6.2s): frantic CLOSE button presses + heavy door pry + heartbeat
    add(3.20, 'whoosh_short', -8, 'cut to button panel')
    for bt in (3.45, 3.85, 4.25, 4.65, 5.05):
        add(bt, 'button_click', -5, 'frantic CLOSE button press')
    add(3.60, 'metal_bang', -7, 'claw banging steel door')
    add(4.10, 'heartbeat_lubdub', -7, 'fast heartbeat', loop=True, dur=5.2, fade_out=0.2)
    add(5.30, 'bone_clicks', -6, 'monster neck cracking')

    # Shot 3 (6.2-9.2s): Doors SLAM SHUT + lights die + creature drops from ceiling hatch behind you
    add(6.20, 'metal_slam', -2, 'steel elevator doors slam shut')
    add(6.25, 'glitch_stab', -7, 'power failure glitch')
    add(7.05, 'creature_presence', -5, 'monster dropping behind mascot')
    add(8.20, 'bone_clicks', -6, 'monster tilting head behind neck')

    # Shot 4 (9.2-12.0s): Button 13 pressed from inside + lunge + loop swell into Frame 0
    add(9.20, 'whoosh_short', -6, 'push in on twist')
    add(9.55, 'button_click', -2, 'claw presses floor 13 from inside')
    add(9.60, 'elevator_ding_eerie', -6, 'floor 13 lit from inside')
    add(10.35, 'scare_shriek', -5, 'monster jaw unhinges & lunges')
    add(10.50, 'metal_screech', -7, 'metallic shriek')
    add(11.10, 'loop_swell', -4, 'swell straight into frame 0 slam')

    nar_wav = os.path.join(AUDIO_DIR, 'narration', 'narration_raw.wav')
    has_voice = os.path.exists(nar_wav)

    if not has_voice:
        # Provide a near-silent dummy narration track if running without voice so mix.py works identically
        os.makedirs(os.path.join(AUDIO_DIR, 'narration'), exist_ok=True)
        sf.write(nar_wav, np.zeros(int(round(DURATION * 24000)), dtype=np.float32), 24000)

    cues_cfg = {
        'duration': DURATION,
        'loop': True,
        'narration': 'narration/narration_raw.wav',
        'narration_offset': 0.0,
        'music': 'music_score.wav',
        'music_gain_db': -7 if has_voice else -4,
        'targets': {
            'narration_lufs': -16 if has_voice else -70,
            'master_lufs': -14,
            'true_peak': -2.0,
            'duck_db': 7 if has_voice else 0,
        },
        'cues': sorted(cues, key=lambda d: d['t']),
    }
    cues_p = os.path.join(AUDIO_DIR, 'cues.json')
    json.dump(cues_cfg, open(cues_p, 'w'), indent=1)

    if has_voice:
        subprocess.run([sys.executable, os.path.join(STUDIO, 'PIPELINE', 'audio', 'mix.py'), cues_p], check=True)
    else:
        # Mix music + SFX/ambience directly without narration normalization dividing by silence
        import pyloudnorm as pyln
        from scipy import signal
        sr = dsp.SR
        n = int(round(DURATION * sr))
        buses = {k: np.zeros((n, 2)) for k in ('music', 'sfx', 'amb')}
        mu, s = sf.read(music_wav, dtype='float64', always_2d=True)
        buses['music'][:min(n, len(mu))] += mu[:n] * dsp.from_db(-4.0)
        for c in cues_cfg['cues']:
            p = os.path.join(STUDIO, c['file'])
            x, s = sf.read(p, dtype='float64', always_2d=True)
            if s != sr:
                g = np.gcd(s, sr)
                x = signal.resample_poly(x, sr // g, s // g, axis=0)
            if x.shape[1] == 1:
                x = np.repeat(x, 2, 1)
            if c.get('loop') and c.get('dur') and len(x) < c['dur'] * sr:
                x = np.concatenate([x] * int(np.ceil(c['dur'] * sr / len(x))))
            if c.get('dur'):
                x = x[:int(c['dur'] * sr)]
            x = dsp.fade(x, c.get('fade_in', 0.002), c.get('fade_out', 0.01)) * dsp.from_db(c['gain'])
            i0 = int(c['t'] * sr)
            for k in range(0, len(x), n):
                seg = x[k:k + n]
                a = (i0 + k) % n
                m = min(len(seg), n - a)
                buses[c['bus']][a:a + m] += seg[:m]
                if m < len(seg):
                    buses[c['bus']][:len(seg) - m] += seg[m:]
        master = dsp.highpass(sum(buses.values()), 25, 2)
        meter = pyln.Meter(sr)
        for _ in range(2):
            ml = meter.integrated_loudness(master)
            master = master * dsp.from_db(-14.0 - ml)
            master = dsp.true_peak_limiter(master, -2.2)
        sf.write(os.path.join(AUDIO_DIR, 'mix_master.wav'), master.astype(np.float32), sr, subtype='PCM_24')
        print('MIX_NO_VOICE_OK', round(meter.integrated_loudness(master), 2), 'LUFS')

    print(f'AUDIO_DONE in {time.time() - t0:.2f}s (voice={has_voice})')


if __name__ == '__main__':
    main()

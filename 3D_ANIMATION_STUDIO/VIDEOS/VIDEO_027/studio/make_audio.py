#!/usr/bin/env python3
"""Build procedural abandoned-house dread score + custom scream/bangs + studio SFX -> audio/mix_master.wav (-14 LUFS)."""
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

DURATION = 56.0


def build_music_bed(out_wav):
    """56 s escalating abandoned-house horror score with a DEAD SILENCE drop at 44.8-45.35s right before the jump scare!"""
    sr = dsp.SR
    n = int(round(DURATION * sr))
    t = np.arange(n) / sr

    # Deep tectonic 48 Hz sub drone + slow menacing beat
    sub = 0.22 * np.sin(2 * np.pi * 48.0 * t) + 0.14 * np.sin(2 * np.pi * 48.42 * t)

    # Escalating dissonant horror strings (C#2 + D2 + G2 tritone tension)
    ramp1 = np.clip((t - 3.0) / 26.0, 0.0, 1.0) ** 1.3
    ramp2 = np.clip((t - 28.0) / 14.0, 0.0, 1.0) ** 1.2
    c2 = dsp.saw(69.30, DURATION) * 0.14
    d2 = dsp.saw(73.42, DURATION) * 0.14 * ramp1
    g2 = dsp.saw(98.00, DURATION) * 0.12 * ramp2
    high_eerie = np.sin(2 * np.pi * 554.37 * t + 1.5 * np.sin(2 * np.pi * 0.4 * t)) * 0.045 * np.clip((t - 18.0) / 20.0, 0.0, 1.0)
    pad = dsp.lowpass(c2 + d2, 460.0, 2) + dsp.lowpass(g2, 840.0, 2) + high_eerie

    # Urgent horror pulse during chase & finale (38.0-44.7s and 46.2-55.5s)
    pulse = np.zeros(n)
    for p_start, p_end, rate in [(29.5, 38.2, 2.0), (38.2, 44.6, 3.2), (46.8, 55.6, 3.6)]:
        m = (t >= p_start) & (t < p_end)
        tm = t[m] - p_start
        beat = np.exp(-((tm * rate) % 1.0) * 9.0)
        pulse[m] = beat * np.sin(2 * np.pi * 56.0 * tm) * 0.28

    mono = sub + pad + pulse

    # CRITICAL DYNAMIC CONTRAST: Drop music to near-DEAD SILENCE at 44.65-45.38s right before the 45.40s JUMP SCARE!
    # So the custom demonic scream explodes out of silence!
    silence_mask = np.ones(n)
    for i_a, i_b, v0, v1 in [
        (44.45, 44.70, 1.0, 0.03),
        (44.70, 45.38, 0.03, 0.02),
        (45.38, 45.45, 0.02, 1.15),
    ]:
        a, b = int(i_a * sr), int(i_b * sr)
        silence_mask[a:b] = np.linspace(v0, v1, max(1, b - a))
    mono *= silence_mask

    L = mono * 0.90
    R = np.roll(mono, int(0.013 * sr)) * 0.90
    st = np.stack([L, R], axis=1)
    st = dsp.fade(st, 0.25, 0.25)
    sf.write(out_wav, st.astype(np.float32), sr)


def main():
    t0 = time.time()
    os.makedirs(AUDIO_DIR, exist_ok=True)
    music_wav = os.path.join(AUDIO_DIR, 'music_score.wav')
    build_music_bed(music_wav)

    lib = {d['name']: 'AUDIO/' + d['file']
           for d in json.load(open(os.path.join(STUDIO, 'AUDIO', 'sound_effects', 'LIBRARY.json')))}

    def custom(name):
        return f'VIDEOS/VIDEO_027/audio/custom_sfx/{name}.wav'

    cues = []

    def add(t, src, gain, note, **kw):
        bus = kw.pop('bus', 'sfx')
        f = src if src.startswith('VIDEOS/') else lib[src]
        d = {'t': round(t, 3), 'file': f, 'gain': gain, 'bus': bus, 'note': note}
        d.update({k: v for k, v in kw.items() if v is not None})
        cues.append(d)

    # === AMBIENCE BEDS (cut briefly for 44.7-45.38s dead silence before jumpscare!) ===
    add(0.0, 'rain_window', -13, 'storm rain on shattered windows (part 1)', bus='amb', loop=True, dur=44.6, fade_in=0.2, fade_out=0.25)
    add(45.4, 'rain_window', -12, 'storm rain resumes on jumpscare', bus='amb', loop=True, dur=10.6, fade_in=0.05, fade_out=0.2)
    add(0.0, 'house_creak', -15, 'old abandoned house groaning', bus='amb', loop=True, dur=44.5, fade_in=0.5, fade_out=0.3)
    add(0.0, 'dread_drone', -15, 'sub-bass abandoned house dread', bus='amb', loop=True, dur=44.6, fade_in=0.3, fade_out=0.25)

    # === SHOT 1 (0.0-3.3s): FRAME 0 front oak door SLAM + deadbolt + violent bangs ===
    add(0.00, custom('heavy_door_slam'), -1.5, 'FRAME 0: heavy oak front door SLAMS shut')
    add(0.55, custom('iron_deadbolt_lock'), -3.5, 'iron deadbolt turns and locks from inside')
    add(1.35, custom('door_bang_violent'), -3.0, 'BANG 1 on interior door')
    add(1.78, custom('door_bang_violent'), -2.5, 'BANG 2 harder')
    add(2.22, custom('door_bang_violent'), -2.0, 'BANG 3 shaking foyer')
    add(2.60, 'thunder', -9.0, 'distant lightning thunder crack')

    # === SHOT 2 (3.3-8.7s): Flashlight sweep, carved rule, broken salt line ===
    add(3.30, 'whoosh_short', -7.0, 'flashlight pan to wall')
    add(3.55, custom('floorboard_creak'), -6.0, 'creaking step toward stairs')
    add(5.95, 'whoosh_short', -7.5, 'pan down to broken salt circle')
    add(6.30, custom('floorboard_creak'), -5.5, 'staircase wood groaning')
    add(7.40, 'stair_crawl', -6.5, 'faint four-limbed drag upstairs', dur=1.4)

    # === SHOT 3 (8.7-13.9s): Heavy ceiling stomps + plaster + framed painting crash ===
    add(8.80, custom('ceiling_stomp'), -2.0, 'STOMP 1 right above head')
    add(9.65, custom('ceiling_stomp'), -1.5, 'STOMP 2 closer')
    add(10.50, custom('ceiling_stomp'), -1.0, 'STOMP 3 heavy')
    add(11.35, custom('ceiling_stomp'), -1.0, 'STOMP 4 shaking rafters')
    add(12.15, custom('frame_crash'), -2.5, 'framed painting crashes & glass shatters')
    add(12.90, 'footstep_hard', -6.0, 'quick step back')
    add(13.20, 'footstep_hard', -5.5, 'running toward back door')

    # === SHOT 4 (13.9-19.3s): Chained basement door + claw slam through crack ===
    add(13.90, 'whoosh_short', -7.0, 'cut to basement door')
    add(14.15, custom('chain_rattle_slam'), -3.0, 'yanking chained door handle')
    add(15.60, custom('chain_rattle_slam'), -2.5, 'chains rattling harder')
    add(16.70, custom('door_bang_violent'), -1.0, 'CLAW SLAMS through splintered wood crack!')
    add(16.75, 'glitch_stab', -6.0, 'red eyes snap open in crack')
    add(17.90, 'bone_snap', -5.0, 'claw joints cracking')

    # === SHOT 5 (19.3-25.2s): Cracked mirror reveal — Demonic Sovereign + Aura ===
    add(19.30, 'whoosh_short', -6.5, 'skid into dining room')
    add(19.50, 'footstep_hard', -6.0, 'skid step 1')
    add(19.80, 'footstep_hard', -6.5, 'skid step 2')
    add(20.60, 'heartbeat_lubdub', -6.0, 'racing heartbeat in front of mirror', loop=True, dur=4.5, fade_out=0.2)
    add(21.40, custom('demon_aura_surge'), -3.5, 'demon reflection & crimson aura flare in mirror')
    add(23.60, 'creature_presence', -5.0, 'towering demonic presence behind shoulder')

    # === SHOT 6 (25.2-32.2s): Spin around, black oil drip, chandelier snap & drop ===
    add(25.20, 'whoosh_short', -5.5, 'whip spin around')
    add(26.85, custom('wet_ichor_drip'), -3.0, 'black oil drips onto flashlight lens')
    add(27.20, 'electronic_glitch', -7.0, 'flashlight beam flickers red')
    add(28.90, custom('chandelier_snap'), -1.5, 'chandelier chain groans, SNAPS, demon lands in doorway!')
    add(30.40, custom('floorboard_creak'), -4.0, 'floorboards buckling under demon weight')

    # === SHOT 7 (32.2-38.4s): Full Demonic Reveal + Aura Explosion + Demon Voice ===
    add(32.20, custom('demon_aura_surge'), -2.0, 'FULL DEMON AURA EXPLOSION')
    add(32.35, 'dramatic_hit', -4.0, 'six red eyes ignite')
    add(34.20, 'bone_snap', -5.5, 'four clawed arms unfurling')
    add(35.60, 'tendril_writhe', -7.0, 'shadow shroud tendrils writhing', dur=2.8)

    # === SHOT 8 (38.4-45.38s): Vault table, sprint, closet slam, banging -> DEAD SILENCE -> breath ===
    add(38.45, 'whoosh_short', -5.0, 'vault over rotted table')
    add(38.75, 'body_thud', -4.0, 'landing from vault')
    for ft in (39.0, 39.25, 39.5, 39.75):
        add(ft, 'footstep_hard', -4.5, 'frantic sprint down hall')
    add(39.95, custom('heavy_door_slam'), -1.5, 'SLAM closet door shut!')
    add(40.35, custom('door_bang_violent'), -1.5, 'DEMON BANG 1 on closet door')
    add(40.75, custom('door_bang_violent'), -1.0, 'DEMON BANG 2 on closet door')
    # 41.2-44.7s: eerie quiet inside closet -> 44.7-45.38s DEAD SILENCE except whisper-breath!
    add(42.85, custom('closet_breath'), -3.5, 'wet inhuman breathing INSIDE the closet behind your ear')
    add(44.95, custom('floorboard_creak'), -8.0, 'tiny wood creak right behind you in dead silence', dur=0.40)

    # === SHOT 9 (45.40-49.8s): THE SUPER SCARY JUMP SCARE — CUSTOM DEMONIC SCREAM/SCREECH! ===
    add(45.40, custom('demonic_scream_screech'), +1.5, 'SIGNATURE JUMP SCARE: custom demonic scream/screech + sub slam!')
    add(45.40, 'bass_impact', -2.5, 'chest-shaking sub impact underneath scream')
    add(47.70, custom('closet_door_rip'), -1.5, 'demon rips closet door off hinges!')
    add(48.35, 'tinnitus', -11.0, 'post-scare ear ringing', dur=2.2, fade_out=0.6)

    # === SHOT 10 (49.8-53.0s): Dive into foyer, demon crawling down ceiling ===
    add(49.80, 'whoosh_short', -5.5, 'dive back into foyer')
    add(50.10, 'stair_crawl', -3.5, 'demon scrambling down ceiling beams', dur=2.2)
    add(50.85, custom('ceiling_stomp'), -2.0, 'demon drops behind you in foyer')
    add(51.50, 'heartbeat_lubdub', -4.5, 'pounding heart finale', loop=True, dur=4.3, fade_out=0.2)

    # === SHOT 11 (53.0-56.0s): Under-3s Choosegame Card + Loop Swell into Frame 0 ===
    add(53.00, 'dramatic_hit', -4.5, 'choice card slam')
    add(55.05, 'loop_swell', -2.5, 'reverse swell straight into Frame 0 door slam!')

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

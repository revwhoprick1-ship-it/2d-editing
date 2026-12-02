#!/usr/bin/env python3
"""Custom horror sound design for VIDEO_027:
- Signature demonic scream/screech jump scare (formant vocal tract + subharmonic false-fold growl + banshee screech + sub slam)
- Multi-layered bangs, wood slams, iron locks, ceiling stomps, floorboards, chains, chandelier snap, closet breath, aura surge.
"""
import os
import sys
import numpy as np
import soundfile as sf
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)
STUDIO = os.path.abspath(os.path.join(VIDEO, '..', '..'))
OUT_DIR = os.path.join(VIDEO, 'audio', 'custom_sfx')
SR = 48000


def _bp(x, f0, q=4.0):
    f0 = np.clip(f0, 30.0, SR * 0.45)
    b, a = signal.iirpeak(f0 / (SR * 0.5), q)
    return signal.lfilter(b, a, x)


def _lp(x, fc, order=2):
    b, a = signal.butter(order, np.clip(fc / (SR * 0.5), 0.001, 0.99), btype='low')
    return signal.lfilter(b, a, x)


def _hp(x, fc, order=2):
    b, a = signal.butter(order, np.clip(fc / (SR * 0.5), 0.001, 0.99), btype='high')
    return signal.lfilter(b, a, x)


def _house_reverb(mono, wet=0.35, decay=0.55):
    """Abandoned house hall early reflections + stereo diffuse tail."""
    n = len(mono)
    L = mono.copy()
    R = mono.copy()
    # Early reflections (wood/plaster hall)
    taps_L = [(0.013, 0.32), (0.029, 0.24), (0.051, 0.17), (0.083, 0.12), (0.127, 0.08)]
    taps_R = [(0.017, 0.30), (0.034, 0.23), (0.059, 0.16), (0.092, 0.11), (0.141, 0.07)]
    for dt, g in taps_L:
        k = int(dt * SR)
        if k < n:
            L[k:] += mono[:-k] * g * wet
    for dt, g in taps_R:
        k = int(dt * SR)
        if k < n:
            R[k:] += mono[:-k] * g * wet
    # Simple stereo comb-based tail
    tail_L = np.zeros(n)
    tail_R = np.zeros(n)
    for dt, g in [(0.043, 0.55 * decay), (0.067, 0.48 * decay), (0.097, 0.42 * decay)]:
        k = int(dt * SR)
        buf = np.zeros(n)
        for rep in range(1, 9):
            off = rep * k
            if off >= n:
                break
            buf[off:] += mono[:-off] * (g ** rep)
        tail_L += buf
    for dt, g in [(0.047, 0.55 * decay), (0.071, 0.48 * decay), (0.103, 0.42 * decay)]:
        k = int(dt * SR)
        buf = np.zeros(n)
        for rep in range(1, 9):
            off = rep * k
            if off >= n:
                break
            buf[off:] += mono[:-off] * (g ** rep)
        tail_R += buf
    tail_L = _lp(tail_L, 3800.0, 2)
    tail_R = _lp(tail_R, 3600.0, 2)
    st = np.stack([L + tail_L * wet * 0.55, R + tail_R * wet * 0.55], axis=1)
    return st


def _norm_save(name, st, peak=0.94):
    if st.ndim == 1:
        st = np.stack([st, st], axis=1)
    # Soft clip safety + normalize
    st = np.tanh(st * 1.15) / np.tanh(1.15)
    pk = np.max(np.abs(st)) + 1e-9
    st = (st / pk * peak).astype(np.float32)
    # Tiny 2 ms fade-out to prevent end click (keep attack intact!)
    fo = min(len(st) // 8, int(0.015 * SR))
    if fo > 1:
        st[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
    sf.write(os.path.join(OUT_DIR, f'{name}.wav'), st, SR, subtype='PCM_24')


def make_demonic_scream_screech():
    """SUPER SCARY JUMP SCARE: Authentic formant-modeled demonic scream + banshee screech + subharmonic growl + zero-attack slam."""
    rng = np.random.default_rng(666)
    dur = 2.85
    n = int(dur * SR)
    t = np.arange(n) / SR

    # Vocal pitch contour: violent shriek attack -> cracking peak -> frantic screech -> dying rasp
    f0_base = np.interp(
        t,
        [0.0, 0.06, 0.18, 0.38, 0.62, 0.95, 1.35, 1.85, 2.5],
        [760.0, 1480.0, 1620.0, 1180.0, 1740.0, 1380.0, 960.0, 620.0, 380.0],
    )
    # Chaotic vocal-cord jitter + frantic scream vibrato
    jitter = _lp(rng.standard_normal(n), 45.0, 2) * 140.0
    vib = 68.0 * np.sin(2 * np.pi * 29.0 * t) + 32.0 * np.sin(2 * np.pi * 43.0 * t)
    f0 = np.clip(f0_base + jitter + vib, 180.0, 2400.0)
    phase = 2 * np.pi * np.cumsum(f0) / SR

    # Asymmetric glottal pulse source (saw + sharp harmonic edge)
    glottal = signal.sawtooth(phase, width=0.18) + 0.55 * signal.sawtooth(phase * 2.0 + 0.3, width=0.12)
    # False vocal-fold subharmonics (f0/2 and f0/3) -> raw terrifying scream texture!
    sub_fold = 0.72 * np.sin(phase * 0.5) + 0.52 * signal.sawtooth(phase / 3.0)
    vocal_src = np.tanh((glottal * (1.0 + 0.65 * sub_fold) + 0.45 * sub_fold) * 2.4)

    # Breathy turbulent throat air noise
    breath = rng.standard_normal(n) * 0.65

    # Vocal tract formants (wide-open screaming jaw: /æ/ + /i:/ hybrid)
    # Time-varying blend between open scream formants and razor-sharp screech formants
    raw_v = vocal_src + breath * 0.55
    f1 = _bp(raw_v, 940.0, q=4.5) * 1.4
    f2 = _bp(raw_v, 2280.0, q=7.0) * 1.8
    f3 = _bp(raw_v, 3380.0, q=8.5) * 1.35
    f4 = _bp(raw_v, 4450.0, q=9.0) * 0.75
    scream_body = np.tanh((f1 + f2 + f3 + f4) * 1.8)

    # Banshee high-register screech layer (inharmonic FM shriek)
    f_hi = np.interp(t, [0.0, 0.12, 0.55, 1.2, 2.2], [2100.0, 3150.0, 2850.0, 2350.0, 1400.0])
    fm_mod = 480.0 * np.sin(2 * np.pi * 61.0 * t) + 240.0 * np.sin(2 * np.pi * 137.0 * t)
    ph_hi = 2 * np.pi * np.cumsum(f_hi + fm_mod) / SR
    screech = np.sin(ph_hi) + 0.5 * signal.sawtooth(ph_hi * 1.498)
    screech = _bp(screech, 2950.0, q=3.2) * (0.65 + 0.35 * np.sin(2 * np.pi * 38.0 * t))

    # Guttural demonic sub-roar underneath (chest resonance 105-185 Hz)
    f_roar = np.interp(t, [0.0, 0.35, 1.3, 2.4], [185.0, 142.0, 112.0, 82.0])
    ph_r = 2 * np.pi * np.cumsum(f_roar + _lp(rng.standard_normal(n), 30.0) * 28.0) / SR
    roar = np.tanh((signal.sawtooth(ph_r) + 0.6 * np.sin(ph_r * 0.5)) * 3.0)
    roar = _bp(roar, 420.0, q=2.5) * 0.8 + _lp(roar, 260.0, 2) * 0.9

    # Scream amplitude envelope (ZERO attack on sample 0 -> full terror -> jagged sustain -> echo decay)
    env = np.interp(t, [0.0, 0.004, 0.14, 0.65, 1.25, 1.85, 2.65, 2.85], [1.0, 1.0, 0.96, 1.0, 0.72, 0.32, 0.04, 0.0])

    # Zero-attack jump-scare slam (sub drop + crisp transient slap)
    sub_f = 180.0 * np.exp(-t * 14.0) + 27.0
    sub_slam = np.sin(2 * np.pi * np.cumsum(sub_f) / SR) * np.exp(-t * 3.4) * 1.25
    slap = _hp(rng.standard_normal(n), 1200.0, 2) * np.exp(-t * 38.0) * 1.1

    mono = (scream_body * 0.95 + screech * 0.52 + roar * 0.68) * env + sub_slam + slap
    mono = _lp(mono, 9200.0, 2)  # Prevent harsh digital fizz while keeping razor presence

    # Add wide demonic stereo split + cavernous abandoned house reverb (preserve tail!)
    st = _house_reverb(mono, wet=0.44, decay=0.62)
    # Slight stereo pitch-decorrelation on high screech for enveloping terror
    st[:, 1] += np.roll(screech * env * 0.22, int(0.007 * SR))
    st[:, 0] += screech * env * 0.22
    _norm_save('demonic_scream_screech', st, peak=0.97)


def make_heavy_door_slam():
    """Massive oak front door slamming shut with hollow body, iron latch rattle, and hall slapback."""
    rng = np.random.default_rng(101)
    dur = 1.9
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Sample-0 sub pressure thump
    f_sub = 130.0 * np.exp(-t * 18.0) + 34.0
    sub = np.sin(2 * np.pi * np.cumsum(f_sub) / SR) * np.exp(-t * 5.2) * 1.2
    # Hollow oak panel resonances
    imp = rng.standard_normal(n) * np.exp(-t * 26.0)
    wood = (_bp(imp, 165.0, 5.0) * 1.2 + _bp(imp, 295.0, 6.0) * 0.9 + _bp(imp, 510.0, 7.0) * 0.6)
    # Sharp wood frame slap
    crack = _hp(rng.standard_normal(n), 900.0, 2) * np.exp(-t * 48.0) * 0.95
    # Iron latch rattle 35 ms after slam
    t_lat = np.maximum(0.0, t - 0.035)
    rattle_env = np.where(t >= 0.035, np.exp(-t_lat * 16.0) * (0.5 + 0.5 * np.sin(2 * np.pi * 42.0 * t_lat)), 0.0)
    rattle = _bp(rng.standard_normal(n), 2650.0, 8.0) * rattle_env * 0.55
    mono = sub + wood + crack + rattle
    _norm_save('heavy_door_slam', _house_reverb(mono, wet=0.40, decay=0.52), peak=0.95)


def make_iron_deadbolt_lock():
    """Heavy iron deadbolt grinding and snapping locked from inside."""
    rng = np.random.default_rng(102)
    dur = 0.70
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Metallic slide (0.0-0.18s)
    slide_env = np.exp(-((t - 0.09) / 0.055) ** 2)
    slide = (_bp(rng.standard_normal(n), 1850.0, 10.0) + _bp(rng.standard_normal(n), 3400.0, 12.0)) * slide_env * 0.55
    # Heavy steel clack at 0.19s + second catch at 0.25s
    mono = slide.copy()
    for t0, amp, f_ring in [(0.19, 1.0, 1420.0), (0.255, 0.75, 2180.0)]:
        dt = np.maximum(0.0, t - t0)
        m = t >= t0
        click = np.where(m, np.exp(-dt * 55.0) * rng.standard_normal(n), 0.0)
        ring = np.where(m, np.exp(-dt * 24.0) * np.sin(2 * np.pi * f_ring * dt), 0.0)
        thump = np.where(m, np.exp(-dt * 32.0) * np.sin(2 * np.pi * 210.0 * dt), 0.0)
        mono += (click * 0.7 + ring * 0.65 + thump * 0.5) * amp
    _norm_save('iron_deadbolt_lock', _house_reverb(mono, wet=0.28, decay=0.35), peak=0.92)


def make_door_bang_violent():
    """Violent heavy bang on thick wooden door (fist/claw pound + shaking panel + echo)."""
    rng = np.random.default_rng(103)
    dur = 1.15
    n = int(dur * SR)
    t = np.arange(n) / SR
    f_sub = 145.0 * np.exp(-t * 22.0) + 42.0
    sub = np.sin(2 * np.pi * np.cumsum(f_sub) / SR) * np.exp(-t * 7.5) * 1.15
    imp = rng.standard_normal(n) * np.exp(-t * 32.0)
    wood = _bp(imp, 140.0, 4.0) * 1.3 + _bp(imp, 360.0, 5.5) * 0.95 + _bp(imp, 880.0, 6.0) * 0.5
    slap = _hp(rng.standard_normal(n), 1400.0, 2) * np.exp(-t * 55.0) * 0.85
    # Secondary panel buzz
    buzz = _bp(rng.standard_normal(n), 420.0, 8.0) * np.exp(-t * 11.0) * (0.5 + 0.5 * np.sin(2 * np.pi * 28.0 * t)) * 0.35
    mono = sub + wood + slap + buzz
    _norm_save('door_bang_violent', _house_reverb(mono, wet=0.38, decay=0.48), peak=0.95)


def make_ceiling_stomp():
    """Heavy creature stomping on rotted floorboards directly overhead + plaster dust falling."""
    rng = np.random.default_rng(104)
    dur = 1.10
    n = int(dur * SR)
    t = np.arange(n) / SR
    f_sub = 98.0 * np.exp(-t * 16.0) + 32.0
    sub = np.sin(2 * np.pi * np.cumsum(f_sub) / SR) * np.exp(-t * 6.0) * 1.3
    thud = _lp(rng.standard_normal(n) * np.exp(-t * 18.0), 320.0, 2) * 1.1
    # Wood groan 40ms after impact
    t_cr = np.maximum(0.0, t - 0.04)
    creak_m = np.where(t >= 0.04, np.exp(-t_cr * 7.5) * np.sin(2 * np.pi * (240.0 - 70.0 * t_cr) * t_cr), 0.0)
    # Plaster dust grains trickling (0.12-0.85s)
    dust_env = np.where(t >= 0.12, np.exp(-(t - 0.12) * 3.8), 0.0)
    dust_imp = (rng.random(n) > 0.985).astype(float) * rng.standard_normal(n)
    dust = _hp(dust_imp, 2400.0, 2) * dust_env * 0.45
    mono = sub + thud + creak_m * 0.45 + dust
    _norm_save('ceiling_stomp', _house_reverb(mono, wet=0.36, decay=0.45), peak=0.94)


def make_floorboard_creak():
    """Authentic stick-slip wood floorboard creak."""
    rng = np.random.default_rng(105)
    dur = 1.35
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Variable pulse rate (stick-slip friction slowing down)
    rate = np.interp(t, [0.0, 0.35, 0.85, 1.35], [140.0, 88.0, 52.0, 26.0])
    ph = np.cumsum(rate) / SR
    pulses = (np.diff(np.floor(ph), prepend=0) > 0).astype(float)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7
    exc = pulses * env * (0.7 + 0.3 * rng.random(n))
    wood = _bp(exc, 390.0, 9.0) * 1.1 + _bp(exc, 760.0, 11.0) * 0.9 + _bp(exc, 1340.0, 12.0) * 0.6
    _norm_save('floorboard_creak', _house_reverb(wood, wet=0.30, decay=0.38), peak=0.88)


def make_frame_crash():
    """Framed painting falling and shattering on hardwood floor."""
    rng = np.random.default_rng(106)
    dur = 1.45
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Wood frame impact
    wood = _lp(rng.standard_normal(n) * np.exp(-t * 24.0), 650.0, 2) * 1.1
    # Glass shatter burst + scattering tinkles
    glass_burst = _hp(rng.standard_normal(n), 2800.0, 2) * np.exp(-t * 14.0) * 0.95
    shards = np.zeros(n)
    for _ in range(28):
        t0 = rng.uniform(0.02, 0.75)
        f0 = rng.uniform(3200.0, 7800.0)
        amp = rng.uniform(0.12, 0.45) * np.exp(-t0 * 2.5)
        dt = np.maximum(0.0, t - t0)
        shards += np.where(t >= t0, np.exp(-dt * 45.0) * np.sin(2 * np.pi * f0 * dt) * amp, 0.0)
    mono = wood + glass_burst + shards
    _norm_save('frame_crash', _house_reverb(mono, wet=0.36, decay=0.45), peak=0.92)


def make_chain_rattle_slam():
    """Rusted iron chains whipping + claw slamming splintered basement door."""
    rng = np.random.default_rng(107)
    dur = 1.45
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Door slam at t=0.05
    dt0 = np.maximum(0.0, t - 0.05)
    slam = np.where(t >= 0.05, np.sin(2 * np.pi * (120 * np.exp(-dt0 * 18) + 38) * dt0) * np.exp(-dt0 * 7.0), 0.0)
    # 16 metallic chain link clangs
    chains = np.zeros(n)
    for k in range(18):
        t0 = 0.02 + k * rng.uniform(0.032, 0.065)
        if t0 >= dur - 0.1:
            break
        dt = np.maximum(0.0, t - t0)
        f1 = rng.uniform(1900.0, 3600.0)
        f2 = f1 * rng.uniform(1.38, 1.62)
        amp = rng.uniform(0.25, 0.55) * np.exp(-t0 * 1.4)
        chains += np.where(t >= t0, np.exp(-dt * 28.0) * (np.sin(2 * np.pi * f1 * dt) + 0.7 * np.sin(2 * np.pi * f2 * dt)) * amp, 0.0)
    mono = slam * 1.15 + chains * 0.85
    _norm_save('chain_rattle_slam', _house_reverb(mono, wet=0.35, decay=0.44), peak=0.94)


def make_chandelier_snap():
    """Iron chain groaning -> metallic SNAP -> violent crash & demon landing thud."""
    rng = np.random.default_rng(108)
    dur = 2.2
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Straining metal groan (0.0-0.42s)
    groan_env = np.where(t < 0.45, np.sin(np.pi * np.clip(t / 0.45, 0, 1)), 0.0)
    groan = _bp(signal.sawtooth(2 * np.pi * (180 + 90 * t) * t), 920.0, 10.0) * groan_env * 0.55
    # Metallic SNAP at 0.45s
    dt_s = np.maximum(0.0, t - 0.45)
    snap = np.where(t >= 0.45, (_hp(rng.standard_normal(n), 2200.0, 2) * np.exp(-dt_s * 55.0) +
                                np.sin(2 * np.pi * 3100.0 * dt_s) * np.exp(-dt_s * 22.0)) * 0.95, 0.0)
    # Heavy demon landing + iron crash at 0.78s
    dt_c = np.maximum(0.0, t - 0.78)
    land = np.where(t >= 0.78, np.sin(2 * np.pi * (150 * np.exp(-dt_c * 15) + 30) * dt_c) * np.exp(-dt_c * 4.5) * 1.35, 0.0)
    crash = np.where(t >= 0.78, (_bp(rng.standard_normal(n), 1600.0, 4.0) * np.exp(-dt_c * 8.0) +
                                 _hp(rng.standard_normal(n), 3400.0, 2) * np.exp(-dt_c * 12.0)) * 0.85, 0.0)
    mono = groan + snap + land + crash
    _norm_save('chandelier_snap', _house_reverb(mono, wet=0.42, decay=0.55), peak=0.95)


def make_demon_aura_surge():
    """Supernatural crimson demonic aura flaring: deep 42 Hz sub-pulse + dark choir formant swell + crackling embers."""
    rng = np.random.default_rng(109)
    dur = 3.2
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.85
    sub = (np.sin(2 * np.pi * 42.0 * t) + 0.6 * np.sin(2 * np.pi * 43.4 * t)) * env * 0.95
    # Dark tritone/minor-second dissonant pad
    pad = (signal.sawtooth(2 * np.pi * 65.4 * t) +
           signal.sawtooth(2 * np.pi * 69.3 * t) * 0.8 +
           signal.sawtooth(2 * np.pi * 92.5 * t) * 0.7)
    pad = (_bp(pad, 310.0, 3.5) + _bp(pad, 780.0, 5.0) * 0.6) * env * 0.55
    # Crackling hellfire embers
    crackle = ((rng.random(n) > 0.992).astype(float) * rng.standard_normal(n))
    crackle = _hp(crackle, 3200.0, 2) * env * 0.55
    mono = sub + pad + crackle
    _norm_save('demon_aura_surge', _house_reverb(mono, wet=0.48, decay=0.60), peak=0.90)


def make_closet_door_rip():
    """Wooden closet door ripped violently off its hinges."""
    rng = np.random.default_rng(110)
    dur = 1.65
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Splintering wood cracks (0.0-0.28s)
    splinter = np.zeros(n)
    for k in range(12):
        t0 = k * 0.022 + rng.uniform(0.0, 0.01)
        dt = np.maximum(0.0, t - t0)
        splinter += np.where(t >= t0, _bp(rng.standard_normal(n), rng.uniform(700, 2400), 4.0) * np.exp(-dt * 42.0) * 0.7, 0.0)
    # Hinge metal snap at 0.14s
    dt_m = np.maximum(0.0, t - 0.14)
    hinge = np.where(t >= 0.14, np.sin(2 * np.pi * 2450 * dt_m) * np.exp(-dt_m * 28.0) * 0.6, 0.0)
    # Heavy wooden door crashing flat on floor at 0.36s
    dt_f = np.maximum(0.0, t - 0.36)
    crash = np.where(t >= 0.36, np.sin(2 * np.pi * (135 * np.exp(-dt_f * 16) + 32) * dt_f) * np.exp(-dt_f * 5.0) * 1.3, 0.0)
    crash += np.where(t >= 0.36, _lp(rng.standard_normal(n) * np.exp(-dt_f * 20.0), 900.0, 2) * 0.9, 0.0)
    mono = splinter + hinge + crash
    _norm_save('closet_door_rip', _house_reverb(mono, wet=0.38, decay=0.48), peak=0.95)


def make_closet_breath():
    """Close, wet, ragged inhuman breathing right behind your ear inside the dark closet."""
    rng = np.random.default_rng(111)
    dur = 1.45
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Slow chilling inhale (0.0-0.55s) + wet raspy exhale (0.65-1.35s)
    inh = np.exp(-((t - 0.28) / 0.18) ** 2)
    exh = np.exp(-((t - 0.98) / 0.24) ** 2)
    noise = rng.standard_normal(n)
    b_in = _bp(noise, 1150.0, 3.0) * inh * 0.65
    b_ex = (_bp(noise, 680.0, 3.5) + _bp(noise, 1650.0, 5.0) * 0.6) * exh * 0.95
    # Wet throat rattle during exhale
    rattle = np.sin(2 * np.pi * 34.0 * t) * 0.5 + 0.5
    b_ex *= (0.65 + 0.35 * rattle)
    mono = b_in + b_ex
    # Close stereo (slightly right ear!)
    st = np.stack([mono * 0.65, mono * 1.0], axis=1)
    _norm_save('closet_breath', st, peak=0.82)


def make_wet_ichor_drip():
    """Viscous black oil dripping onto glass flashlight lens."""
    rng = np.random.default_rng(112)
    dur = 0.50
    n = int(dur * SR)
    t = np.arange(n) / SR
    # Pitch-rising droplet plip + wet splat + faint electrical sizzle
    f_drop = 520.0 + 980.0 * (1.0 - np.exp(-t * 35.0))
    plip = np.sin(2 * np.pi * np.cumsum(f_drop) / SR) * np.exp(-t * 28.0) * 0.85
    splat = _bp(rng.standard_normal(n), 1400.0, 3.0) * np.exp(-t * 34.0) * 0.7
    sizzle = _hp(rng.standard_normal(n), 4200.0, 2) * np.exp(-t * 9.0) * 0.35
    _norm_save('wet_ichor_drip', _house_reverb(plip + splat + sizzle, wet=0.25, decay=0.3), peak=0.88)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    make_demonic_scream_screech()
    make_heavy_door_slam()
    make_iron_deadbolt_lock()
    make_door_bang_violent()
    make_ceiling_stomp()
    make_floorboard_creak()
    make_frame_crash()
    make_chain_rattle_slam()
    make_chandelier_snap()
    make_demon_aura_surge()
    make_closet_door_rip()
    make_closet_breath()
    make_wet_ichor_drip()
    print(f'CUSTOM_SFX_OK: {len(os.listdir(OUT_DIR))} files in {OUT_DIR}')


if __name__ == '__main__':
    main()

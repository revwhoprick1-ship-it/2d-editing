#!/usr/bin/env python3
"""2dEDIT Skia renderer for VIDEO_027: 'The Abandoned House Had One Rule: Never Look Up' (56.0s, 1680 frames @ 30fps).
Supports:
  --stills   Render key preview stills to stills/ for visual inspection & polish.
  (default)  Render all 1680 frames to frames2d/ALL/0000.jpg..1679.jpg using Pool(4).
"""
import json
import math
import multiprocessing
import os
import sys
import time

import skia

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)
STUDIO = os.path.abspath(os.path.join(VIDEO, '..', '..'))
sys.path.insert(0, os.path.join(STUDIO, 'PIPELINE', 'twod'))
sys.path.insert(0, HERE)

from flat import C, H, W, glow, lin, mascot, paint, poly, rad, shade  # noqa: E402
from kit import Cam, blink, dim, ease, flicker, keys, mouth_open, quad, ramp, text  # noqa: E402
from demon import draw_demon_aura, draw_demon_full, draw_demon_head, draw_demon_jumpscare  # noqa: E402

FPS = 30
DURATION = 56.0
N_FRAMES = int(round(DURATION * FPS))

TIMING_P = os.path.join(VIDEO, 'audio', 'narration', 'timing.json')
WORDS = json.load(open(TIMING_P))['words'] if os.path.exists(TIMING_P) else []


# === SHARED ABANDONED HOUSE SET HELPERS ===

def draw_vignette(cv, col='#030408', strength=0.78):
    cv.drawRect(skia.Rect(0, 0, W, H),
                paint(C('#FFFFFF'), shader=rad((W / 2, H * 0.48), 1120,
                                 [C(col, 0.0), C(col, strength * 0.45), C(col, strength)])))


def draw_film_grain(cv, fidx, alpha=0.05):
    """Lightweight deterministic dust/grain motes."""
    p = paint(C('#DCE4F0', alpha))
    for k in range(36):
        h = (fidx * 73 + k * 919) % 10000
        gx = (h * 137) % W
        gy = (h * 293) % H
        cv.drawCircle(gx, gy, 1.5 + (k % 2), p)


def draw_rain_window(cv, x, y, w, h, t, lightning=0.0):
    """Shattered Victorian window with rain streaks & moonlight/lightning."""
    sky_top = '#5C7298' if lightning > 0.3 else '#0E1524'
    sky_bot = '#3B4D70' if lightning > 0.3 else '#080C16'
    cv.drawRect(skia.Rect(x, y, x + w, y + h), paint(C('#FFFFFF'), shader=lin((x, y), (x, y + h), [C(sky_top), C(sky_bot)])))
    # Slanted rain streaks
    cv.save()
    cv.clipRect(skia.Rect(x, y, x + w, y + h))
    rp = paint(C('#9BB6DC', 0.35 + 0.3 * lightning), style='stroke', width=2.0)
    for k in range(28):
        rx = x + ((k * 37 + int(t * 260)) % int(w + 60)) - 30
        ry = y + ((k * 71 + int(t * 740)) % int(h + 80)) - 40
        cv.drawLine(rx, ry, rx - 14, ry + 42, rp)
    # Jagged cracked glass lines
    cp = paint(C('#C8D8F0', 0.42), style='stroke', width=2.2)
    cv.drawLine(x + w * 0.2, y, x + w * 0.55, y + h * 0.48, cp)
    cv.drawLine(x + w * 0.55, y + h * 0.48, x + w, y + h * 0.32, cp)
    cv.drawLine(x + w * 0.55, y + h * 0.48, x + w * 0.38, y + h, cp)
    cv.restore()
    # Window muntins & boarded-up crooked plank
    fp = paint(C('#14121A'), style='stroke', width=10.0)
    cv.drawRect(skia.Rect(x, y, x + w, y + h), fp)
    cv.drawLine(x + w / 2, y, x + w / 2, y + h, fp)
    cv.drawLine(x, y + h * 0.48, x + w, y + h * 0.48, fp)
    plank = poly([(x - 18, y + h * 0.62), (x + w + 18, y + h * 0.72),
                  (x + w + 14, y + h * 0.84), (x - 22, y + h * 0.74)])
    cv.drawPath(plank, paint(C('#241B16')))
    cv.drawPath(plank, paint(C('#0E0A08'), style='stroke', width=3.0))


def draw_peeling_wallpaper(cv, x0, y0, w, h, seed=0):
    """Vertical decaying stripes + dark moisture stains + peeling curl strips."""
    cv.drawRect(skia.Rect(x0, y0, x0 + w, y0 + h),
                paint(C('#FFFFFF'), shader=lin((x0, y0), (x0, y0 + h), [C('#1B1D26'), C('#14151D'), C('#0E0E14')])))
    # Faded Victorian vertical stripes
    sp = paint(C('#252734', 0.45))
    for sx in range(int(x0), int(x0 + w), 54):
        cv.drawRect(skia.Rect(sx, y0, sx + 18, y0 + h), sp)
    # Peeling dark tears
    for k in range(4):
        px = x0 + ((k * 237 + seed * 91) % max(100, int(w - 80)))
        py = y0 + 80 + (k * 163 % max(120, int(h - 240)))
        tear = poly([(px, py), (px + 28, py + 14), (px + 42, py + 150), (px + 12, py + 190), (px - 6, py + 95)])
        cv.drawPath(tear, paint(C('#0B0A0F', 0.85)))
        curl = poly([(px + 12, py + 190), (px + 42, py + 150), (px + 54, py + 178)])
        cv.drawPath(curl, paint(C('#2E2F3C')))


def draw_flashlight_cone(cv, ox, oy, tx, ty, spread=0.34, col='#FFECC0', alpha=0.34):
    """Painted volumetric flashlight beam from (ox,oy) toward (tx,ty)."""
    ang = math.atan2(ty - oy, tx - ox)
    dist = math.hypot(tx - ox, ty - oy)
    p1 = (ox + math.cos(ang - spread) * dist, oy + math.sin(ang - spread) * dist)
    p2 = (ox + math.cos(ang + spread) * dist, oy + math.sin(ang + spread) * dist)
    cone = poly([(ox, oy), p1, p2])
    cv.drawPath(cone, paint(C('#FFFFFF'), shader=lin((ox, oy), (tx, ty), [C(col, alpha), C(col, alpha * 0.28), C(col, 0.0)])))
    glow(cv, (tx, ty), dist * 0.28, col, alpha * 0.72)


def draw_wooden_floor(cv, y_floor, h_floor=650):
    cv.drawRect(skia.Rect(0, y_floor, W, y_floor + h_floor),
                paint(C('#FFFFFF'), shader=lin((0, y_floor), (0, y_floor + h_floor), [C('#191414'), C('#100C0D'), C('#080608')])))
    # Perspective floorboards
    lp = paint(C('#070506', 0.8), style='stroke', width=3.0)
    for k in range(-6, 7):
        cv.drawLine(W / 2 + k * 90, y_floor, W / 2 + k * 255, y_floor + h_floor, lp)
    for y in range(int(y_floor + 40), int(y_floor + h_floor), 95):
        cv.drawLine(0, y, W, y, paint(C('#070506', 0.45), style='stroke', width=2.0))


def draw_chandelier(cv, cx, top_y, swing_deg, t, broken=False):
    cv.save()
    cv.translate(cx, top_y)
    cv.rotate(swing_deg)
    ch_len = 240 if not broken else 110
    cv.drawLine(0, 0, 0, ch_len, paint(C('#2A2630'), style='stroke', width=6.0))
    if not broken:
        # Iron hoop & 4 crooked candle arms
        cv.drawOval(skia.Rect(-110, ch_len - 18, 110, ch_len + 22), paint(C('#1E1A24'), style='stroke', width=10.0))
        for dx in (-98, -42, 42, 98):
            cv.drawRect(skia.Rect(dx - 6, ch_len - 42, dx + 6, ch_len), paint(C('#3C3842')))
            # Tiny dying ember flicker on one candle
            if dx == -42:
                glow(cv, (dx, ch_len - 48), 28, '#FFB060', 0.35 * flicker(t, 3, 12.0, 0.3))
    cv.restore()


# === 11 SHOTS ===

def shot_01_foyer_slam(cv, t):
    """0.0-3.3s: FRAME 0 — Front oak door SLAMS shut, iron deadbolt locks, violent bangs shake foyer, you stumble back!"""
    u = t / 3.3
    # Impact shake on Frame 0 (0.0-0.35s) and bangs at 1.35, 1.78, 2.22s
    sh = 0.0
    for bt in (0.0, 1.35, 1.78, 2.22):
        if bt <= t < bt + 0.28:
            sh = max(sh, (1.0 - (t - bt) / 0.28) * (34.0 if bt == 0.0 else 22.0))
    jx = math.sin(t * 88.0) * sh
    jy = math.cos(t * 102.0) * sh
    lightning = 1.0 if (2.55 <= t < 2.72 or 2.80 <= t < 2.88) else 0.0

    cv.save()
    cv.translate(jx, jy)
    draw_peeling_wallpaper(cv, -60, -60, W + 120, 1380, seed=1)
    draw_wooden_floor(cv, 1310, 680)
    # Shattered foyer window left
    draw_rain_window(cv, 65, 340, 230, 560, t, lightning=lightning)
    # Heavy oak front door center-right
    dx, dy, dw, dh = 410, 380, 410, 930
    cv.drawRect(skia.Rect(dx - 22, dy - 22, dx + dw + 22, dy + dh), paint(C('#100C0D')))
    cv.drawRect(skia.Rect(dx, dy, dx + dw, dy + dh),
                paint(C('#FFFFFF'), shader=lin((dx, dy), (dx + dw, dy), [C('#2B1D18'), C('#1E1310'), C('#150D0B')])))
    # Door panels
    for py in (dy + 70, dy + 490):
        cv.drawRect(skia.Rect(dx + 46, py, dx + dw - 46, py + 340), paint(C('#140C0A'), style='stroke', width=8.0))
    # Iron deadbolt snapping locked at t=0.55s!
    bolt_x = ramp(t, 0.50, 0.72, dx + 38, dx + 8)
    cv.drawRect(skia.Rect(dx + 18, dy + 470, dx + 92, dy + 530), paint(C('#2E2E36')))
    cv.drawRect(skia.Rect(bolt_x, dy + 488, bolt_x + 48, dy + 512), paint(C('#8C94A2')))
    if 0.55 <= t < 0.95:
        glow(cv, (bolt_x + 12, dy + 500), 65, '#FF3238', 0.7 * (1.0 - (t - 0.55) / 0.4))

    # Red impact rings on door during bangs
    for bt in (1.35, 1.78, 2.22):
        if bt <= t < bt + 0.35:
            ru = (t - bt) / 0.35
            cv.drawCircle(dx + dw * 0.52, dy + 410, 35 + ru * 180,
                          paint(C('#FF2830', 0.55 * (1.0 - ru)), style='stroke', width=6.0))

    # Swaying chandelier + falling dust particles
    draw_chandelier(cv, W * 0.52, 0, math.sin(t * 4.2) * (12.0 + sh * 0.3), t)
    for k in range(24):
        py_d = (260 + k * 55 + t * 240) % 1350
        px_d = 140 + (k * 89) % 820 + math.sin(t * 3 + k) * 14
        cv.drawCircle(px_d, py_d, 2.5, paint(C('#B8B2A8', 0.45)))

    # Mascot stumbling back in lower-left, aiming trembling flashlight at the locked door
    mx = ramp(t, 0.0, 3.3, 355, 250)
    my = 1520 + math.sin(t * 9.0) * 10
    pts = mascot(cv, mx, my, s=0.68, head_turn=0.45, brow=0.9, sweat=True,
                 arm_r=(75 + math.sin(t * 14) * 5, 25), arm_l=(32, 35),
                 head_tilt=-8, lids=blink(t, [1.1, 2.5]),
                 item='flashlight', look=(0.7, -0.2), mouth='o', rim='#9FC3FF', rim_a=0.45)
    hr = pts['hand_r']
    draw_flashlight_cone(cv, hr.x() + 52, hr.y() - 14, dx + 220, dy + 440, spread=0.34, alpha=0.40 * flicker(t, 1, 14, 0.6))
    cv.restore()
    if lightning > 0.3:
        dim(cv, 0.25, '#A8C8FF')
    draw_vignette(cv)


def shot_02_rule_and_salt(cv, t):
    """3.3-8.7s: Flashlight sweeps peeling wall 'NEVER LOOK UP' -> pans down to stairs & BROKEN SALT LINE (Clue 1!)."""
    u = (t - 3.3) / 5.4
    pan_y = ramp(t, 5.6, 6.8, 0.0, -340.0)
    cv.save()
    cv.translate(0, pan_y)
    draw_peeling_wallpaper(cv, 0, 0, W, 1680, seed=2)
    draw_wooden_floor(cv, 1520, 650)

    # Grand rotting staircase on right
    for step in range(9):
        sy = 1520 - step * 68
        sx = 520 + step * 36
        cv.drawRect(skia.Rect(sx, sy - 68, W + 40, sy), paint(C('#211918' if step % 2 == 0 else '#181212')))
        cv.drawLine(sx, sy - 68, W + 40, sy - 68, paint(C('#382B28'), style='stroke', width=3.0))
    # Banister railing
    cv.drawLine(510, 1340, 960, 740, paint(C('#2C201C'), style='stroke', width=18.0))

    # Carved crimson-black rule scratched deep into wall
    text(cv, 'NEVER', 430, 560, 128, '#B8141E', alpha=0.88, skew=-0.08)
    text(cv, 'LOOK UP', 455, 685, 136, '#D41A24', alpha=0.92, skew=-0.06)
    # Deep claw gouges through the wall around text
    for k in range(4):
        cv.drawLine(170 + k * 24, 420, 640 + k * 18, 760, paint(C('#0A0406', 0.85), style='stroke', width=5.0))

    # BROKEN SALT LINE across base of stairs (CLUE 1: smeared by 4 massive claws!)
    salt_y = 1585
    for k in range(18):
        sx = 140 + k * 46
        if 490 <= sx <= 680:
            continue  # Smeared broken gap!
        cv.drawOval(skia.Rect(sx - 26, salt_y - 11, sx + 26, salt_y + 11), paint(C('#D8DDE6', 0.78)))
    # 4 smeared drag claw marks right through the broken salt gap going UP the stairs
    for k in range(4):
        cx0 = 510 + k * 42
        cv.drawLine(cx0, salt_y + 45, cx0 + 75, salt_y - 165, paint(C('#09070B', 0.90), style='stroke', width=10.0))
        cv.drawLine(cx0, salt_y + 45, cx0 + 75, salt_y - 165, paint(C('#7A121C', 0.45), style='stroke', width=3.0))

    # Mascot moving carefully across left, sweeping flashlight from wall down to broken salt line
    mx = ramp(t, 3.3, 8.7, 210, 315)
    my = 1710 + math.sin(t * 5.2) * 8
    aim_y = ramp(t, 5.4, 6.7, 610, 1560)
    aim_x = ramp(t, 5.4, 6.7, 450, 595)
    pts = mascot(cv, mx, my, s=0.68, head_turn=0.4, brow=0.75, walk=(t * 0.9) % 1.0,
                 arm_r=(ramp(t, 5.4, 6.7, 115, 55), 20), arm_l=(18, 25),
                 item='flashlight', look=(0.7, ramp(t, 5.4, 6.7, -0.5, 0.5)),
                 lids=blink(t, [4.8, 7.2]), mouth='frown', rim='#9FC3FF', rim_a=0.4)
    hr = pts['hand_r']
    draw_flashlight_cone(cv, hr.x(), hr.y(), aim_x, aim_y, spread=0.33, alpha=0.40)
    cv.restore()
    draw_vignette(cv)


def shot_03_ceiling_stomps(cv, t):
    """8.7-13.9s: Walking down dark hallway; heavy STOMPS above ceiling rain plaster; framed painting crashes!"""
    u = (t - 8.7) / 5.2
    stomp_sh = 0.0
    for st in (8.80, 9.65, 10.50, 11.35, 12.15):
        if st <= t < st + 0.25:
            stomp_sh = max(stomp_sh, (1.0 - (t - st) / 0.25) * 26.0)
    jx = math.sin(t * 95.0) * stomp_sh * 0.6
    jy = math.cos(t * 110.0) * stomp_sh

    cv.save()
    cv.translate(jx, jy)
    # One-point perspective corridor moving forward
    cam = Cam(z=ramp(t, 8.7, 13.9, 0.0, 2.4), eye=1.35, vx=540, vy=870, f=950)
    cv.drawRect(skia.Rect(0, 0, W, H), paint(C('#0B0B10')))
    # Corridor walls, ceiling, floor
    cv.drawPath(quad(cam, [(-2.2, 3.2, 0.2), (2.2, 3.2, 0.2), (2.2, 3.2, 12.0), (-2.2, 3.2, 12.0)]), paint(C('#14141C')))
    cv.drawPath(quad(cam, [(-2.2, 0.0, 0.2), (2.2, 0.0, 0.2), (2.2, 0.0, 12.0), (-2.2, 0.0, 12.0)]), paint(C('#181313')))
    cv.drawPath(quad(cam, [(-2.2, 0.0, 0.2), (-2.2, 3.2, 0.2), (-2.2, 3.2, 12.0), (-2.2, 0.0, 12.0)]), paint(C('#1D1E28')))
    cv.drawPath(quad(cam, [(2.2, 0.0, 0.2), (2.2, 3.2, 0.2), (2.2, 3.2, 12.0), (2.2, 0.0, 12.0)]), paint(C('#171822')))
    # Ceiling wood beams + spreading dark cracks on every stomp
    for bz in (2.0, 3.8, 5.6, 7.4, 9.2):
        if cam.d(bz) > 0.2:
            pL, pR = cam.p(-2.2, 3.2, bz), cam.p(2.2, 3.2, bz)
            cv.drawLine(pL[0], pL[1], pR[0], pR[1], paint(C('#0A080C'), style='stroke', width=14.0))

    # Bulging ceiling cracks + falling plaster dust
    if t >= 8.80:
        for k in range(5):
            cx_c = 280 + k * 130
            cv.drawLine(cx_c, 160, cx_c + (k % 2 * 40 - 20), 340, paint(C('#060508'), style='stroke', width=5.0))
        for k in range(34):
            dy = (210 + k * 41 + (t - 8.8) * 460) % 1350
            dx = 120 + (k * 97) % 840
            cv.drawCircle(dx, dy, 3.0 + (k % 3), paint(C('#C8C4BA', 0.65)))

    # Framed painting on right wall falls & shatters at t=12.15s!
    fall_u = ease((t - 11.85) / 0.30) if t >= 11.85 else 0.0
    fy = 640 + fall_u * 680
    frot = fall_u * 55.0 + (math.sin(t * 18) * 6.0 if 11.35 <= t < 11.85 else 0.0)
    cv.save()
    cv.translate(875, fy)
    cv.rotate(frot)
    cv.drawRect(skia.Rect(-85, -110, 85, 110), paint(C('#2A1F18')))
    cv.drawRect(skia.Rect(-68, -92, 68, 92), paint(C('#14141C')))
    cv.restore()
    if t >= 12.15:
        su = min(1.0, (t - 12.15) / 0.6)
        for k in range(12):
            sx = 850 + math.cos(k * 0.6) * (40 + su * 220)
            sy = 1360 + math.sin(k * 0.9) * (20 + su * 80)
            cv.drawPath(poly([(sx, sy), (sx + 16, sy - 8), (sx + 8, sy + 14)]), paint(C('#C8DCF4', 0.7 * (1 - su * 0.4))))

    # Mascot creeping forward, glancing nervously up (NOT looking straight up yet!)
    mx = ramp(t, 8.7, 13.9, 430, 520)
    my = 1560 + math.sin(t * 7.5) * 10
    pts = mascot(cv, mx, my, s=0.70, walk=(t * 1.1) % 1.0, brow=0.95, sweat=True,
                 arm_r=(105, 22), arm_l=(28, 35), item='flashlight', look=(0.4, -0.7),
                 head_tilt=-10, lids=blink(t, [10.1, 12.2]), mouth='o', rim='#9FC3FF', rim_a=0.4)
    hr = pts['hand_r']
    draw_flashlight_cone(cv, hr.x(), hr.y(), 640, 480, spread=0.35, alpha=0.36)
    cv.restore()
    draw_vignette(cv)


def shot_04_basement_claw(cv, t):
    """13.9-19.3s: Chained basement door; red slit eyes snap open in splintered crack + giant obsidian claw slams out!"""
    u = (t - 13.9) / 5.4
    claw_hit = t >= 16.70
    sh = max(0.0, (1.0 - (t - 16.70) / 0.35) * 32.0) if claw_hit else 0.0
    jx = math.sin(t * 105.0) * sh
    jy = math.cos(t * 120.0) * sh

    cv.save()
    cv.translate(jx, jy)
    draw_peeling_wallpaper(cv, -40, -40, W + 80, 1400, seed=4)
    draw_wooden_floor(cv, 1320, 680)

    # Splintered basement door centered right
    dx, dy, dw, dh = 460, 320, 460, 1000
    cv.drawRect(skia.Rect(dx - 24, dy - 24, dx + dw + 24, dy + dh), paint(C('#0C090A')))
    # Dark void crack inside door
    cv.drawRect(skia.Rect(dx, dy, dx + dw, dy + dh), paint(C('#060308')))
    # Door panels with a wide vertical splintered gap on the left edge
    gap_w = ramp(t, 16.65, 16.85, 36.0, 96.0)
    cv.drawRect(skia.Rect(dx + gap_w, dy, dx + dw, dy + dh),
                paint(C('#FFFFFF'), shader=lin((dx, dy), (dx + dw, dy), [C('#261C18'), C('#1A1210')])))
    # Heavy rusted iron chains wrapped across door (shaking when pulled!)
    rattle = math.sin(t * 45.0) * (10.0 if 14.15 <= t < 16.4 else 2.0)
    for cy_c in (dy + 410, dy + 470, dy + 530):
        cv.drawLine(dx - 24, cy_c + rattle, dx + dw + 24, cy_c - rattle,
                    paint(C('#4A4240'), style='stroke', width=18.0))
        cv.drawLine(dx - 24, cy_c + rattle, dx + dw + 24, cy_c - rattle,
                    paint(C('#84766E'), style='stroke', width=5.0))

    # Two glowing crimson slit eyes snap open inside the splintered dark crack!
    if t >= 15.8:
        ea = min(1.0, (t - 15.8) / 0.25)
        for ey in (dy + 310, dy + 345):
            glow(cv, (dx + gap_w * 0.45, ey), 36, '#FF1820', 0.85 * ea)
            cv.drawOval(skia.Rect(dx + gap_w * 0.45 - 12, ey - 5, dx + gap_w * 0.45 + 12, ey + 5),
                        paint(C('#FF3830', ea)))

    # Giant obsidian demonic claw shoots out of the crack at t=16.70s!
    if claw_hit:
        cu = min(1.0, (t - 16.70) / 0.16)
        from demon import _clawed_arm
        _clawed_arm(cv, [
            (dx + 35, dy + 380),
            (dx + 15 - cu * 105, dy + 350),
            (dx - 25 - cu * 225, dy + 375 + math.sin(t * 14) * 12),
        ], 1.85, t, secondary=False)

    # Mascot pulling chain then recoiling backward in terror
    mx = ramp(t, 13.9, 16.6, 295, 320) if not claw_hit else ramp(t, 16.7, 19.3, 300, 175)
    my = 1600 + math.sin(t * 10.0) * 8
    m_open = mouth_open(t, WORDS, {'M01'})
    pts = mascot(cv, mx, my, s=0.70, head_turn=0.5, brow=1.0, sweat=True,
                 arm_r=(88 if not claw_hit else 125, 20), arm_l=(45, 35),
                 item='flashlight', look=(0.8, -0.2),
                 mouth='open' if m_open > 0.05 else 'o', mouth_open=m_open,
                 lids=blink(t, [15.2, 17.8]), rim='#FF3840' if claw_hit else '#9FC3FF', rim_a=0.55)
    hr = pts['hand_r']
    draw_flashlight_cone(cv, hr.x(), hr.y(), dx + 60, dy + 420, spread=0.30, alpha=0.38)
    cv.restore()
    draw_vignette(cv)


def shot_05_mirror_reveal(cv, t):
    """19.3-25.2s: Ruined dining room cracked mirror — Demon + pulsing crimson Aura stands behind your reflection!
    CLUE 2: When flashlight sweeps across mirror (23.2-24.2s), demon reflection flickers/recoils from reflected light!"""
    u = (t - 19.3) / 5.9
    zoom = ramp(t, 20.5, 25.2, 1.0, 1.18)
    cv.save()
    cv.translate(W / 2, H * 0.45)
    cv.scale(zoom, zoom)
    cv.translate(-W / 2, -H * 0.45)

    draw_peeling_wallpaper(cv, -60, -60, W + 120, 1450, seed=5)
    draw_wooden_floor(cv, 1360, 650)

    # Tall ornate cracked Victorian mirror center
    mx0, my0, mw, mh = 185, 240, 710, 1020
    cv.drawRect(skia.Rect(mx0 - 26, my0 - 26, mx0 + mw + 26, my0 + mh + 26), paint(C('#2A1F1A')))
    cv.drawRect(skia.Rect(mx0 - 12, my0 - 12, mx0 + mw + 12, my0 + mh + 12), paint(C('#48362B'), style='stroke', width=6.0))
    # Mirror glass interior (clipped!)
    cv.save()
    cv.clipRect(skia.Rect(mx0, my0, mx0 + mw, my0 + mh))
    cv.drawRect(skia.Rect(mx0, my0, mx0 + mw, my0 + mh),
                paint(C('#FFFFFF'), shader=lin((mx0, my0), (mx0, my0 + mh), [C('#151C26'), C('#0E131B'), C('#090C12')])))

    # CLUE 2: Flashlight hits mirror at 23.2-24.3s -> demon flickers & recoils from reflected light!
    flash_on_mirror = (23.2 <= t < 24.3)
    demon_a = ramp(t, 20.8, 22.0, 0.0, 1.0) * (0.35 if (flash_on_mirror and int(t * 24) % 2 == 0) else 1.0)
    if demon_a > 0.02:
        cv.saveLayerAlpha(skia.Rect(mx0, my0, mx0 + mw, my0 + mh), int(255 * demon_a))
        draw_demon_full(cv, mx0 + mw * 0.56, my0 + 620, s=0.92, t=t,
                        jaw=ramp(t, 22.2, 24.8, 0.15, 0.65),
                        aura=1.05, reach=ramp(t, 22.5, 25.0, 0.1, 0.55),
                        head_tilt=math.sin(t * 1.8) * 8.0, look=(-0.2, 0.3), eye_flare=1.2)
        cv.restore()

    # Mascot reflection inside mirror
    mascot(cv, mx0 + mw * 0.34, my0 + 1010, s=0.56, brow=0.95, sweat=True,
           arm_r=(88, 20), item='flashlight', look=(0.3, -0.3), mouth='o', rim='#FF3238', rim_a=0.45)

    # Cracked mirror glass lines + specular sheen
    if flash_on_mirror:
        glow(cv, (mx0 + mw * 0.5, my0 + 520), 340, '#FFF4D0', 0.52)
    cp = paint(C('#B8CCE0', 0.50), style='stroke', width=2.6)
    cx_m, cy_m = mx0 + 520, my0 + 360
    for ang_d, ln in [(-140, 420), (-75, 290), (20, 260), (115, 580), (165, 390)]:
        ang = math.radians(ang_d)
        cv.drawLine(cx_m, cy_m, cx_m + math.cos(ang) * ln, cy_m + math.sin(ang) * ln, cp)
    cv.restore()

    # Foreground mascot silhouette (back view) facing mirror, freezing in terror
    m_x = ramp(t, 19.3, 20.6, 170, 320)
    pts = mascot(cv, m_x, 1740, s=0.80, view='back',
                 arm_r=(ramp(t, 22.8, 23.6, 75, 110), 22),
                 item='flashlight', rim='#FF3238', rim_a=0.5)
    hr = pts['hand_r']
    draw_flashlight_cone(cv, hr.x(), hr.y(), mx0 + 420, my0 + (500 if flash_on_mirror else 760),
                         spread=0.34, alpha=0.34)
    cv.restore()
    draw_vignette(cv)


def shot_06_chandelier_drop(cv, t):
    """25.2-32.2s: Spin around to empty dining room -> black oil drips onto lens -> chandelier snaps -> Demon drops into doorway!"""
    u = (t - 25.2) / 7.0
    snapped = t >= 29.35
    landed = t >= 29.68
    sh = max(0.0, (1.0 - (t - 29.68) / 0.45) * 34.0) if landed else 0.0
    jx = math.sin(t * 95.0) * sh
    jy = math.cos(t * 110.0) * sh

    cv.save()
    cv.translate(jx, jy)
    draw_peeling_wallpaper(cv, -50, -50, W + 100, 1420, seed=6)
    draw_wooden_floor(cv, 1340, 650)

    # Tall dark dining room archway in background center
    ax, ay, aw, ah = 310, 340, 460, 1000
    cv.drawRect(skia.Rect(ax - 24, ay - 24, ax + aw + 24, ay + ah), paint(C('#141016')))
    cv.drawRect(skia.Rect(ax, ay, ax + aw, ay + ah), paint(C('#050408')))

    # Swinging iron chandelier overhead -> snaps at 29.35s!
    swing = math.sin(t * 5.2) * (16.0 if not snapped else 4.0)
    draw_chandelier(cv, W * 0.5, 0, swing, t, broken=snapped)

    # Black ichor drop falling from ceiling onto camera/flashlight at 26.5-27.1s
    if 26.35 <= t < 27.2:
        du = (t - 26.35) / 0.50
        dy_drop = 220 + min(1.0, du) ** 2 * 1100
        cv.drawOval(skia.Rect(520, dy_drop - 18, 540, dy_drop + 18), paint(C('#08040A')))
    if t >= 26.85:
        # Black oil splat on lens edge
        cv.drawCircle(540, 1180, 26, paint(C('#0A040A', 0.65), blur=3.0))

    # DEMON DROPS INTO THE DOORWAY AT 29.68s!
    if t >= 29.45:
        drop_y = ramp(t, 29.45, 29.75, 260.0, 960.0)
        draw_demon_full(cv, W * 0.50, drop_y, s=1.02, t=t,
                        jaw=ramp(t, 29.7, 32.0, 0.2, 0.55),
                        aura=ramp(t, 29.6, 31.8, 0.4, 1.15),
                        reach=ramp(t, 29.7, 32.0, 0.1, 0.45),
                        head_tilt=ramp(t, 29.7, 31.5, -18, 8), eye_flare=1.2)

    # Mascot in foreground left, spinning around & stumbling back
    mx = ramp(t, 25.2, 32.2, 310, 185)
    pts = mascot(cv, mx, 1610, s=0.72, head_turn=0.5, brow=1.0, sweat=True,
                 arm_r=(108, 24), arm_l=(35, 30), item='flashlight', look=(0.7, -0.4), mouth='o',
                 rim='#FF3238', rim_a=0.55)
    hr = pts['hand_r']
    # Flashlight flickers crimson after oil drip!
    beam_col = '#FF4848' if (t >= 26.9 and flicker(t, 7, 16, 0.2) < 0.5) else '#FFECC0'
    draw_flashlight_cone(cv, hr.x(), hr.y(), W * 0.5, 860, spread=0.35, col=beam_col, alpha=0.34)
    cv.restore()
    draw_vignette(cv)


def shot_07_demon_full_reveal(cv, t):
    """32.2-38.4s: THE BIG EVENT — Dramatic slow-push hero reveal of the FULL COMPLEX DEMON + Aura Explosion + Demon Voice!"""
    u = (t - 32.2) / 6.2
    push = ramp(t, 32.2, 38.4, 0.96, 1.24)
    cv.save()
    cv.translate(W / 2, H * 0.48)
    cv.scale(push, push)
    cv.translate(-W / 2, -H * 0.48)

    # Dark shattered dining hall backdrop bathed in crimson demonic rim light
    draw_peeling_wallpaper(cv, -80, -80, W + 160, 1460, seed=7)
    draw_wooden_floor(cv, 1380, 680)
    glow(cv, (W / 2, H * 0.46), 720, '#6E0612', 0.55 + 0.15 * math.sin(t * 5.0))

    # Demon speaking D01 ("You broke the rule... you looked up.")
    d_mouth = mouth_open(t, WORDS, {'D01'})
    jaw_v = max(0.28, d_mouth * 0.95)
    draw_demon_full(
        cv, W * 0.50, 1020, s=1.42, t=t,
        jaw=jaw_v,
        aura=1.30,
        reach=ramp(t, 32.2, 38.4, 0.25, 0.85),
        head_tilt=math.sin(t * 1.6) * 10.0,
        look=(0.0, 0.25),
        eye_flare=1.35 + 0.2 * math.sin(t * 12.0),
    )

    # Foreground mascot silhouette bottom-left looking up in sheer terror
    mascot(cv, 190, 1820, s=0.74, head_turn=0.6, brow=1.0, sweat=True,
           arm_r=(118, 28), arm_l=(42, 38), item='flashlight', look=(0.8, -0.9),
           head_tilt=-18, mouth='o', rim='#FF2830', rim_a=0.75)
    cv.restore()
    draw_vignette(cv, '#080104', 0.82)


def shot_08_chase_and_closet(cv, t):
    """38.4-45.4s: Vault table & sprint (38.4-40.0s) -> SLAM into dark closet -> banging stops -> DEAD SILENCE -> red eyes RIGHT BEHIND YOU!"""
    if t < 40.0:
        # High-energy chase: vaulting over rotted table down hallway
        u = (t - 38.4) / 1.6
        jx = math.sin(t * 48) * 14
        jy = math.cos(t * 54) * 12
        cv.save()
        cv.translate(jx, jy)
        draw_peeling_wallpaper(cv, -40, -40, W + 80, 1420, seed=8)
        draw_wooden_floor(cv, 1340, 650)
        # Rotted wooden table center-left
        cv.drawRect(skia.Rect(240, 1210, 660, 1245), paint(C('#2A1C16')))
        cv.drawRect(skia.Rect(270, 1245, 295, 1420), paint(C('#1E1310')))
        cv.drawRect(skia.Rect(605, 1245, 630, 1420), paint(C('#1E1310')))
        # Demon lunging right behind in the background!
        draw_demon_full(cv, ramp(t, 38.4, 40.0, 140, 420), 1040, s=1.08, t=t * 1.4,
                        jaw=0.8, aura=1.2, reach=0.9, eye_flare=1.3)
        # Mascot vaulting & sprinting right
        mx = ramp(t, 38.4, 40.0, 380, 880)
        jump_arc = math.sin(min(1.0, u * 1.6) * math.pi) * 210
        mascot(cv, mx, 1520 - jump_arc, s=0.70, view='side', face=1, walk=(t * 2.8) % 1.0, run=True,
               brow=1.0, sweat=True, body_lean=16, arm_r=(72, 35), item='flashlight',
               look=(0.8, 0.0), mouth='o', rim='#FF3238', rim_a=0.6)
        cv.restore()
        draw_vignette(cv)
        return

    # 40.0-45.4s: INSIDE THE PITCH-DARK CLOSET
    sh = 0.0
    for bt in (40.0, 40.35, 40.75):
        if bt <= t < bt + 0.25:
            sh = max(sh, (1.0 - (t - bt) / 0.25) * 28.0)
    jx = math.sin(t * 92) * sh
    jy = math.cos(t * 108) * sh

    cv.save()
    cv.translate(jx, jy)
    # Tight slatted wooden closet interior
    cv.drawRect(skia.Rect(0, 0, W, H), paint(C('#070609')))
    for sx in range(0, W, 110):
        cv.drawLine(sx, 0, sx, H, paint(C('#141016'), style='stroke', width=4.0))
    # Faint moonlight slivers through closet door slats on left
    for sy in range(420, 1180, 56):
        cv.drawRect(skia.Rect(30, sy, 230, sy + 14), paint(C('#384B6E', 0.24)))

    # Flashlight dies at 44.55s -> pitch dark dead silence!
    light_on = t < 44.55
    # Mascot pressed against right wall, chest heaving
    heave = math.sin(t * 6.5) * 8
    mascot(cv, 460, 1620 + heave, s=0.86, head_turn=-0.4, brow=1.0, sweat=True,
           arm_r=(55, 65), arm_l=(32, 60), item='flashlight', look=(-0.6, 0.0),
           lids=blink(t, [41.5, 43.2]), mouth='o', rim='#5A78A8', rim_a=0.35)

    if light_on:
        glow(cv, (380, 1080), 340, '#FFE8B0', 0.24 * flicker(t, 9, 15, 0.35))
    else:
        # 44.55-45.4s: DEAD SILENCE IN PITCH DARKNESS... then 6 tiny crimson eyes slowly open RIGHT BEHIND HIS NECK!
        dim(cv, 0.72)
        if t >= 44.72:
            ea = min(1.0, (t - 44.72) / 0.45)
            # 6 terrifying glowing crimson eyes hovering right behind his shoulder!
            for ex, ey, er in [(705, 780, 12), (795, 780, 12), (688, 752, 7), (812, 752, 7), (732, 746, 6), (768, 746, 6)]:
                glow(cv, (ex, ey), er * 3.8, '#FF1820', 0.92 * ea)
                cv.drawCircle(ex, ey, er, paint(C('#FF282C', ea)))
    cv.restore()
    draw_vignette(cv, '#020204', 0.88)


def shot_09_jumpscare_and_rip(cv, t):
    """45.4-49.8s:
       45.40-47.70s: THE SUPER SCARY FULL-SCREEN JUMP SCARE (custom scream/screech!)
       47.70-49.80s: Demon tears closet door off hinges as you dive out into the foyer!"""
    if t < 47.70:
        u = (t - 45.40) / 2.30
        draw_demon_jumpscare(cv, t, u)
        return

    # 47.70-49.80s: Closet door ripped flying off hinges!
    u = (t - 47.70) / 2.10
    sh = max(0.0, (1.0 - u * 2.5) * 32.0)
    jx, jy = math.sin(t * 95) * sh, math.cos(t * 115) * sh
    cv.save()
    cv.translate(jx, jy)
    draw_peeling_wallpaper(cv, -50, -50, W + 100, 1420, seed=9)
    draw_wooden_floor(cv, 1340, 650)

    # Demon bursting out of shattered closet frame
    draw_demon_full(cv, 360 + u * 90, 990, s=1.22, t=t * 1.4, jaw=0.95, aura=1.35, reach=0.95, eye_flare=1.45)

    # Flying broken wooden door spinning through the air!
    cv.save()
    cv.translate(520 + u * 480, 920 - math.sin(u * math.pi) * 260)
    cv.rotate(u * 125.0)
    cv.drawRect(skia.Rect(-110, -280, 110, 280), paint(C('#241814')))
    cv.drawRect(skia.Rect(-110, -280, 110, 280), paint(C('#0D0806'), style='stroke', width=6.0))
    cv.restore()

    # Mascot diving forward out of reach
    mascot(cv, ramp(t, 47.7, 49.8, 620, 920), 1530, s=0.70, view='side', face=1,
           walk=(t * 3.0) % 1.0, run=True, brow=1.0, sweat=True, body_lean=18,
           arm_r=(68, 30), item='flashlight', look=(0.8, 0.1), mouth='o', rim='#FF3238', rim_a=0.6)
    cv.restore()
    draw_vignette(cv)


def shot_10_foyer_standoff(cv, t):
    """49.8-53.0s: Back in foyer — shows the 3 escape paths (Window, Cracked Mirror, Stairs) as Demon drops from ceiling behind you!"""
    u = (t - 49.8) / 3.2
    land_sh = max(0.0, (1.0 - (t - 50.85) / 0.35) * 28.0) if t >= 50.85 else 0.0
    cv.save()
    cv.translate(math.sin(t * 95) * land_sh, math.cos(t * 110) * land_sh)

    draw_peeling_wallpaper(cv, -50, -50, W + 100, 1400, seed=10)
    draw_wooden_floor(cv, 1320, 680)

    # Path 1 (Left): Shattered rain window
    draw_rain_window(cv, 50, 360, 220, 520, t, lightning=0.0)
    # Path 2 (Center-left): Cracked hallway mirror gleaming with reflected light
    cv.drawRect(skia.Rect(330, 420, 500, 960), paint(C('#2B201A')))
    cv.drawRect(skia.Rect(344, 434, 486, 946), paint(C('#1B2432')))
    glow(cv, (415, 680), 140, '#DCE8FF', 0.25)
    # Path 3 (Right): Grand stairs with broken salt line
    for step in range(7):
        sy = 1320 - step * 62
        sx = 720 + step * 32
        cv.drawRect(skia.Rect(sx, sy - 62, W + 40, sy), paint(C('#1F1817' if step % 2 == 0 else '#161111')))

    # Demon crawling upside-down on ceiling (49.8-50.65s) then DROPPING behind you at 50.85s!
    if t < 50.65:
        draw_demon_full(cv, ramp(t, 49.8, 50.65, 280, 580), 270, s=0.95, t=t * 1.5,
                        jaw=0.8, aura=1.15, reach=0.7, crawl=True, eye_flare=1.3)
    else:
        dy = ramp(t, 50.65, 50.92, 320.0, 980.0)
        draw_demon_full(cv, 575, dy, s=1.22, t=t * 1.2,
                        jaw=0.85, aura=1.35, reach=ramp(t, 50.9, 53.0, 0.4, 0.95), eye_flare=1.4)

    # Mascot skidding to a halt in foreground, panting, looking left-right at the 3 paths
    mx = ramp(t, 49.8, 53.0, 240, 360)
    mascot(cv, mx, 1615, s=0.72, brow=1.0, sweat=True,
           arm_r=(82, 24), arm_l=(36, 32), item='flashlight',
           look=(math.sin(t * 7.0) * 0.8, -0.3), mouth='o', rim='#FF3238', rim_a=0.65)
    cv.restore()
    draw_vignette(cv)


def shot_11_choice_lunge(cv, t):
    """53.0-56.0s: Under-3s choosegame finale — Demon lunges in slow-mo behind the choice card, slamming straight into Frame 0!"""
    u = (t - 53.0) / 3.0
    sc = ramp(t, 53.0, 56.0, 1.30, 2.35)
    cv.drawRect(skia.Rect(0, 0, W, H), paint(C('#08040A')))
    glow(cv, (W / 2, H * 0.46), 780, '#780814', 0.55 + 0.25 * u)
    draw_demon_full(cv, W / 2, 1020 + u * 160, s=sc, t=t * 1.3,
                    jaw=ramp(t, 53.0, 56.0, 0.65, 1.25),
                    aura=1.4, reach=1.0, eye_flare=1.45)
    # Darken slightly for crisp choice card readability, then red flash on final 0.15s into Frame 0 loop!
    dim(cv, 0.36)
    if t >= 55.82:
        dim(cv, (t - 55.82) / 0.18 * 0.65, '#B01018')
    draw_vignette(cv, '#040104', 0.80)


def render_frame(fidx):
    t = fidx / FPS
    surf = skia.Surface(W, H)
    cv = surf.getCanvas()
    cv.clear(C('#06060A'))

    if t < 3.3:
        shot_01_foyer_slam(cv, t)
    elif t < 8.7:
        shot_02_rule_and_salt(cv, t)
    elif t < 13.9:
        shot_03_ceiling_stomps(cv, t)
    elif t < 19.3:
        shot_04_basement_claw(cv, t)
    elif t < 25.2:
        shot_05_mirror_reveal(cv, t)
    elif t < 32.2:
        shot_06_chandelier_drop(cv, t)
    elif t < 38.4:
        shot_07_demon_full_reveal(cv, t)
    elif t < 45.4:
        shot_08_chase_and_closet(cv, t)
    elif t < 49.8:
        shot_09_jumpscare_and_rip(cv, t)
    elif t < 53.0:
        shot_10_foyer_standoff(cv, t)
    else:
        shot_11_choice_lunge(cv, t)

    draw_film_grain(cv, fidx, alpha=0.045)
    return surf.makeImageSnapshot()


def _worker(args):
    fidx, out_p = args
    img = render_frame(fidx)
    img.save(out_p, skia.kJPEG, 92)
    return fidx


def main():
    t0 = time.time()
    if '--stills' in sys.argv:
        stills_dir = os.path.join(VIDEO, 'stills')
        os.makedirs(stills_dir, exist_ok=True)
        key_times = [
            ('s01_foyer_f0', 0.05),
            ('s02_rule_wall', 4.5),
            ('s02_broken_salt', 7.2),
            ('s03_ceiling_stomp', 10.6),
            ('s04_basement_claw', 17.1),
            ('s05_mirror_demon', 22.8),
            ('s06_chandelier_drop', 30.8),
            ('s07_demon_reveal', 35.5),
            ('s08_closet_eyes', 45.15),
            ('s09_jumpscare', 45.75),
            ('s10_foyer_standoff', 51.8),
            ('s11_choice_lunge', 54.5),
        ]
        for name, ts in key_times:
            img = render_frame(int(round(ts * FPS)))
            img.save(os.path.join(stills_dir, f'{name}.jpg'), skia.kJPEG, 92)
        print(f'STILLS_OK: {len(key_times)} stills in {time.time() - t0:.2f}s -> {stills_dir}')
        return

    out_dir = os.path.join(VIDEO, 'frames2d', 'ALL')
    os.makedirs(out_dir, exist_ok=True)
    jobs = [(i, os.path.join(out_dir, f'{i:04d}.jpg')) for i in range(N_FRAMES)]
    with multiprocessing.Pool(4) as pool:
        for done, _ in enumerate(pool.imap_unordered(_worker, jobs, chunksize=16), 1):
            if done % 300 == 0 or done == N_FRAMES:
                print(f'Rendered {done}/{N_FRAMES} frames ({time.time() - t0:.1f}s)', flush=True)
    print(f'RENDER_OK: {N_FRAMES} frames in {time.time() - t0:.2f}s')


if __name__ == '__main__':
    main()

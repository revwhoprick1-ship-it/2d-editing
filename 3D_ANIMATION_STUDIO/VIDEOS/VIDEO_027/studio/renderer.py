#!/usr/bin/env python3
"""2dEDIT Skia renderer for VIDEO_027: 'The Abandoned House Had One Rule: Never Look Up' (56.0s, 1680 frames @ 30fps).

Fixes applied:
- Frame 0 opens immediately in danger (slamming door shockwave, crimson deadbolt spark, giant obsidian claw
  reaching through the shattered window/door crack, 6 red eyes looming behind glass, mascot recoiling in terror).
- Bright, clearly visible moody horror lighting (detailed Victorian wallpaper, crown molding, wainscoting,
  visible floorboards, moonlight shafts, warm chandelier bounce, gentle vignette <= 0.34).
- 100% physically accurate flashlight: straight arm (ang, 0) + barrel + white lens tip + light cone share
  the exact same world-space axis; free arm hangs straight down (4, 0).
- Dedicated soft dark contrast scrims behind top HUD/watermark and mid-screen caption band.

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

from flat import C, H, W, glow, lin, mascot, paint, poly, rad  # noqa: E402
from kit import Cam, blink, dim, ease, flicker, mouth_open, quad, ramp, text  # noqa: E402
from demon import _clawed_arm, draw_demon_full, draw_demon_jumpscare  # noqa: E402

FPS = 30
DURATION = 56.0
N_FRAMES = int(round(DURATION * FPS))

TIMING_P = os.path.join(VIDEO, 'audio', 'narration', 'timing.json')
WORDS = json.load(open(TIMING_P))['words'] if os.path.exists(TIMING_P) else []


# =====================================================================
# EXACT FLASHLIGHT + STRAIGHT-ARM HELPERS
# =====================================================================

def draw_flashlight_beam(cv, ox, oy, ux, uy, length=560.0, spread=0.22, col='#FFF3CC', alpha=0.40):
    """Physically accurate light cone starting at lens tip (ox, oy) strictly along unit vector (ux, uy)."""
    ang = math.atan2(uy, ux)
    tx, ty = ox + ux * length, oy + uy * length
    p1 = (ox + math.cos(ang - spread) * length, oy + math.sin(ang - spread) * length)
    p2 = (ox + math.cos(ang + spread) * length, oy + math.sin(ang + spread) * length)
    cone = poly([(ox, oy), p1, p2])
    cv.drawPath(
        cone,
        paint(C('#FFFFFF'), shader=lin((ox, oy), (tx, ty), [C(col, alpha), C(col, alpha * 0.34), C(col, 0.0)]),
              blend=skia.BlendMode.kPlus),
    )
    glow(cv, (ox, oy), 26, '#FFFBE6', min(0.85, alpha * 1.9))
    glow(cv, (ox + ux * length * 0.72, oy + uy * length * 0.72), length * 0.25, col, alpha * 0.56)


def draw_mascot_with_flashlight(cv, mx, my, s, tx, ty, beam_len=580.0, beam_alpha=0.40, spread=0.22,
                                beam_col='#FFF3CC', view='front', face=1, **pose):
    """Draw VIDEO_027 mascot with straight arms and a 100% physically aligned flashlight aimed at (tx, ty).

    - Free arm (arm_l) hangs straight down naturally: (4, 0).
    - Flashlight arm (arm_r) is straight (bend=0) pointing directly from shoulder toward (tx, ty).
    - Light cone originates at the exact white lens tip (132*s past hand_r along barrel axis).
    """
    bw = pose.get('belly', 1.0)
    if view == 'side':
        sh_x, sh_y = mx, my - 720.0 * s
        ang_rad = math.atan2((tx - sh_x) * face, ty - sh_y)
    else:
        sh_x, sh_y = mx + (112.0 * bw - 14.0) * s, my - 720.0 * s
        ang_rad = math.atan2(tx - sh_x, ty - sh_y)

    ang_deg = math.degrees(ang_rad)
    p = dict(
        arm_l=(4, 0),
        arm_r=(ang_deg, 0),
        body_lean=0.0,
        item='flashlight',
        view=view,
        face=face,
    )
    p.update(pose)
    pts = mascot(cv, mx, my, s=s, **p)
    hr = pts['hand_r']
    # Convert device-space hand_r back into current canvas coordinates (respects pan/zoom/shake!)
    inv = skia.Matrix()
    if cv.getTotalMatrix().invert(inv):
        lhr = inv.mapXY(hr.x(), hr.y())
        hx, hy = lhr.x(), lhr.y()
    else:
        hx, hy = hr.x(), hr.y()

    if view == 'side':
        extra_lean = math.radians(10.0) if (p.get('run') and p.get('walk') is not None) else 0.0
        eff = ang_rad - extra_lean
        ux = face * math.sin(eff)
        uy = math.cos(eff)
    else:
        ux = math.sin(ang_rad)
        uy = math.cos(ang_rad)

    lens_x = hx + ux * 132.0 * s
    lens_y = hy + uy * 132.0 * s
    dist = min(beam_len, max(220.0, math.hypot(tx - lens_x, ty - lens_y) * 1.12))
    if beam_alpha > 0.01:
        draw_flashlight_beam(cv, lens_x, lens_y, ux, uy, length=dist, spread=spread, col=beam_col, alpha=beam_alpha)
    return pts, (lens_x, lens_y), (ux, uy)


# =====================================================================
# SHARED ABANDONED HOUSE SET HELPERS (WELL-LIT LOW-KEY HORROR)
# =====================================================================

def draw_vignette(cv, col='#05060C', strength=0.30):
    """Gentle cinematic edge framing that keeps the entire room clearly visible."""
    cv.drawRect(
        skia.Rect(0, 0, W, H),
        paint(C('#FFFFFF'), shader=rad((W / 2, H * 0.48), 1240,
                                       [C(col, 0.0), C(col, strength * 0.35), C(col, strength)])),
    )


def draw_ui_contrast_scrims(cv, t):
    """Soft dark contrast bands behind top HUD/watermark and mid-screen caption zone."""
    in_jumpscare = (45.40 <= t < 47.70)
    if not in_jumpscare:
        # Top scrim for HUD (y=185) and watermark (y=278)
        cv.drawRect(
            skia.Rect(0, 0, W, 345),
            paint(C('#FFFFFF'), shader=lin((0, 0), (0, 345),
                                           [C('#030408', 0.82), C('#030408', 0.62), C('#030408', 0.0)],
                                           [0.0, 0.62, 1.0])),
        )
    if not in_jumpscare and t < 53.0:
        # Mid-screen soft scrim behind captions (y=1240)
        cv.drawRect(
            skia.Rect(0, 1090, W, 1390),
            paint(C('#FFFFFF'), shader=lin((0, 1090), (0, 1390),
                                           [C('#030408', 0.0), C('#030408', 0.54), C('#030408', 0.54), C('#030408', 0.0)],
                                           [0.0, 0.28, 0.72, 1.0])),
        )


def draw_film_grain(cv, fidx, alpha=0.04):
    """Lightweight deterministic dust/grain motes."""
    p = paint(C('#DCE4F0', alpha))
    for k in range(36):
        h = (fidx * 73 + k * 919) % 10000
        gx = (h * 137) % W
        gy = (h * 293) % H
        cv.drawCircle(gx, gy, 1.5 + (k % 2), p)


def draw_rain_window(cv, x, y, w, h, t, lightning=0.0, show_threat=False):
    """Shattered Victorian window with rain streaks, moonlight shaft, and optional looming demon eyes."""
    sky_top = '#6E88B4' if lightning > 0.3 else '#223352'
    sky_bot = '#465D88' if lightning > 0.3 else '#131E34'
    cv.drawRect(skia.Rect(x, y, x + w, y + h),
                paint(C('#FFFFFF'), shader=lin((x, y), (x, y + h), [C(sky_top), C(sky_bot)])))

    cv.save()
    cv.clipRect(skia.Rect(x, y, x + w, y + h))
    # Optional looming demonic silhouette + 6 blazing red eyes right outside the window
    if show_threat:
        cx_w, cy_w = x + w * 0.52, y + h * 0.34
        # Dark horned silhouette
        cv.drawOval(skia.Rect(cx_w - 68, cy_w - 58, cx_w + 68, cy_w + 88), paint(C('#09050A', 0.88)))
        for sx in (-1, 1):
            horn = poly([(cx_w + sx * 24, cy_w - 38), (cx_w + sx * 76, cy_w - 135), (cx_w + sx * 48, cy_w - 22)])
            cv.drawPath(horn, paint(C('#08040A', 0.92)))
        # 6 glowing crimson eyes staring straight in!
        for ex, ey, er in [
            (cx_w - 26, cy_w + 4, 8), (cx_w + 26, cy_w + 4, 8),
            (cx_w - 36, cy_w - 16, 5), (cx_w + 36, cy_w - 16, 5),
            (cx_w - 14, cy_w - 20, 4.5), (cx_w + 14, cy_w - 20, 4.5),
        ]:
            glow(cv, (ex, ey), er * 4.2, '#FF1E28', 0.92)
            cv.drawCircle(ex, ey, er, paint(C('#FF363C')))

    # Slanted rain streaks
    rp = paint(C('#B4CEF0', 0.45 + 0.3 * lightning), style='stroke', width=2.2)
    for k in range(28):
        rx = x + ((k * 37 + int(t * 260)) % int(w + 60)) - 30
        ry = y + ((k * 71 + int(t * 740)) % int(h + 80)) - 40
        cv.drawLine(rx, ry, rx - 14, ry + 42, rp)
    # Jagged cracked glass lines
    cp = paint(C('#DCE8FA', 0.55), style='stroke', width=2.4)
    cv.drawLine(x + w * 0.2, y, x + w * 0.55, y + h * 0.48, cp)
    cv.drawLine(x + w * 0.55, y + h * 0.48, x + w, y + h * 0.32, cp)
    cv.drawLine(x + w * 0.55, y + h * 0.48, x + w * 0.38, y + h, cp)
    cv.restore()

    # Window frame, muntins & boarded-up crooked plank
    fp = paint(C('#241D26'), style='stroke', width=10.0)
    cv.drawRect(skia.Rect(x, y, x + w, y + h), fp)
    cv.drawLine(x + w / 2, y, x + w / 2, y + h, fp)
    cv.drawLine(x, y + h * 0.48, x + w, y + h * 0.48, fp)
    plank = poly([(x - 18, y + h * 0.64), (x + w + 18, y + h * 0.74),
                  (x + w + 14, y + h * 0.86), (x - 22, y + h * 0.76)])
    cv.drawPath(plank, paint(C('#3B2C22')))
    cv.drawPath(plank, paint(C('#18110C'), style='stroke', width=3.0))

    # Cool moonlight shaft casting diagonally into the room
    shaft = poly([(x, y + h), (x + w, y + h * 0.3), (x + w + 260, y + h + 460), (x + 60, y + h + 460)])
    cv.drawPath(
        shaft,
        paint(C('#FFFFFF'),
              shader=lin((x + w * 0.5, y + h * 0.5), (x + w + 160, y + h + 440),
                         [C('#7DA8E8', 0.16 + 0.14 * lightning), C('#7DA8E8', 0.0)]),
              blend=skia.BlendMode.kPlus),
    )


def draw_peeling_wallpaper(cv, x0, y0, w, h, seed=0, y_floor=None):
    """Well-lit moody Victorian wallpaper: vertical stripes, crown molding, wainscoting & peeling curls."""
    cv.drawRect(
        skia.Rect(x0, y0, x0 + w, y0 + h),
        paint(C('#FFFFFF'), shader=lin((x0, y0), (x0, y0 + h), [C('#2E3342'), C('#232734'), C('#1A1D28')])),
    )
    # Visible Victorian vertical stripes
    sp = paint(C('#3C4256', 0.36))
    for sx in range(int(x0), int(x0 + w), 54):
        cv.drawRect(skia.Rect(sx, y0, sx + 18, y0 + h), sp)

    # Peeling dark tears with highlight curl edges
    for k in range(4):
        px = x0 + ((k * 237 + seed * 91) % max(100, int(w - 80)))
        py = y0 + 180 + (k * 163 % max(120, int(h - 360)))
        tear = poly([(px, py), (px + 28, py + 14), (px + 42, py + 150), (px + 12, py + 190), (px - 6, py + 95)])
        cv.drawPath(tear, paint(C('#14131C', 0.85)))
        curl = poly([(px + 12, py + 190), (px + 42, py + 150), (px + 56, py + 178)])
        cv.drawPath(curl, paint(C('#484C60')))

    # Wooden wainscoting & baseboard along bottom of wall
    if y_floor is not None:
        wy = y_floor - 250
        cv.drawRect(skia.Rect(x0, wy, x0 + w, y_floor),
                    paint(C('#FFFFFF'), shader=lin((x0, wy), (x0, y_floor), [C('#362620'), C('#281C17')])))
        cv.drawRect(skia.Rect(x0, wy - 10, x0 + w, wy + 6), paint(C('#4E382E')))
        for px in range(int(x0) + 28, int(x0 + w) - 40, 190):
            cv.drawRect(skia.Rect(px, wy + 26, px + 156, y_floor - 42), paint(C('#241814')))
            cv.drawRect(skia.Rect(px, wy + 26, px + 156, y_floor - 42),
                        paint(C('#523B30', 0.75), style='stroke', width=3.0))
        cv.drawRect(skia.Rect(x0, y_floor - 26, x0 + w, y_floor), paint(C('#1E1410')))


def draw_wooden_floor(cv, y_floor, h_floor=650):
    """Clearly visible aged hardwood floor with perspective planks."""
    cv.drawRect(
        skia.Rect(0, y_floor, W, y_floor + h_floor),
        paint(C('#FFFFFF'), shader=lin((0, y_floor), (0, y_floor + h_floor), [C('#302420'), C('#221916'), C('#16100F')])),
    )
    lp = paint(C('#120C0B', 0.85), style='stroke', width=3.0)
    for k in range(-6, 7):
        cv.drawLine(W / 2 + k * 90, y_floor, W / 2 + k * 255, y_floor + h_floor, lp)
    for y in range(int(y_floor + 40), int(y_floor + h_floor), 95):
        cv.drawLine(0, y, W, y, paint(C('#120C0B', 0.55), style='stroke', width=2.0))
    # Crisp floor horizon molding line
    cv.drawLine(0, y_floor, W, y_floor, paint(C('#120C0B'), style='stroke', width=4.0))


def draw_chandelier(cv, cx, top_y, swing_deg, t, broken=False):
    cv.save()
    cv.translate(cx, top_y)
    cv.rotate(swing_deg)
    ch_len = 240 if not broken else 110
    cv.drawLine(0, 0, 0, ch_len, paint(C('#484252'), style='stroke', width=6.0))
    if not broken:
        cv.drawOval(skia.Rect(-110, ch_len - 18, 110, ch_len + 22), paint(C('#342E3D'), style='stroke', width=10.0))
        for dx in (-98, -42, 42, 98):
            cv.drawRect(skia.Rect(dx - 6, ch_len - 42, dx + 6, ch_len), paint(C('#5A5464')))
            if dx in (-42, 42):
                flk = flicker(t, 3 if dx < 0 else 5, 12.0, 0.35)
                glow(cv, (dx, ch_len - 48), 54, '#FFB868', 0.45 * flk)
                glow(cv, (dx, ch_len - 48), 180, '#FFA450', 0.16 * flk)
    cv.restore()


# =====================================================================
# 11 SHOTS
# =====================================================================

def shot_01_foyer_slam(cv, t):
    """0.0-3.3s: FRAME 0 ALREADY IN DANGER — Heavy oak door slams shut with red shockwave, deadbolt sparks,
    demon's 6 red eyes loom in shattered window, giant obsidian claw lunges through door crack, mascot recoils!"""
    sh = 0.0
    for bt in (0.0, 1.35, 1.78, 2.22):
        if bt <= t < bt + 0.30:
            sh = max(sh, (1.0 - (t - bt) / 0.30) * (32.0 if bt == 0.0 else 22.0))
    jx = math.sin(t * 88.0) * sh
    jy = math.cos(t * 102.0) * sh
    lightning = 1.0 if (t < 0.14 or 2.55 <= t < 2.72 or 2.80 <= t < 2.88) else 0.0

    cv.save()
    cv.translate(jx, jy)
    draw_peeling_wallpaper(cv, -60, -60, W + 120, 1380, seed=1, y_floor=1310)
    draw_wooden_floor(cv, 1310, 680)

    # Shattered foyer window left — with demon's horned silhouette & 6 blazing crimson eyes ALREADY staring in!
    draw_rain_window(cv, 55, 355, 240, 560, t, lightning=lightning, show_threat=True)

    # Heavy oak front door center-right
    dx, dy, dw, dh = 415, 380, 420, 930
    cv.drawRect(skia.Rect(dx - 24, dy - 24, dx + dw + 24, dy + dh), paint(C('#1B1416')))
    # Dark splintered gap on right edge of door where claw forces through!
    cv.drawRect(skia.Rect(dx, dy, dx + dw, dy + dh), paint(C('#07040A')))
    cv.drawRect(skia.Rect(dx, dy, dx + dw - 28, dy + dh),
                paint(C('#FFFFFF'), shader=lin((dx, dy), (dx + dw, dy), [C('#442E24'), C('#33211A'), C('#241712')])))
    # Door recessed panels
    for py in (dy + 70, dy + 490):
        cv.drawRect(skia.Rect(dx + 44, py, dx + dw - 68, py + 340), paint(C('#1E130F'), style='stroke', width=8.0))

    # Iron deadbolt snapping locked RIGHT AT FRAME 0 (0.0 -> 0.55s) with bright crimson spark!
    bolt_x = ramp(t, 0.0, 0.45, dx + 38, dx + 8)
    cv.drawRect(skia.Rect(dx + 18, dy + 470, dx + 92, dy + 530), paint(C('#484A56')))
    cv.drawRect(skia.Rect(bolt_x, dy + 488, bolt_x + 48, dy + 512), paint(C('#B2BAC8')))
    if t < 0.85:
        glow(cv, (bolt_x + 12, dy + 500), 95, '#FF2C34', 0.85 * (1.0 - t / 0.85))

    # Giant obsidian demonic claw reaching & scraping out of the door's dark right gap RIGHT ON FRAME 0!
    claw_ext = ramp(t, 0.0, 0.45, 0.72, 1.0) if t < 1.2 else (0.85 + 0.15 * math.sin(t * 14.0))
    _clawed_arm(cv, [
        (dx + dw + 20, dy + 280),
        (dx + dw - 45 * claw_ext, dy + 310),
        (dx + dw - 155 * claw_ext, dy + 365 + math.sin(t * 16.0) * 14),
    ], 1.55, t, secondary=False)
    glow(cv, (dx + dw - 95 * claw_ext, dy + 350), 150, '#FF222A', 0.42)

    # Red impact shockwave rings on Frame 0 (already expanded at t=0.0!) and on bangs
    for bt in (0.0, 1.35, 1.78, 2.22):
        if bt <= t < bt + 0.42:
            ru = (t - bt) / 0.42
            r_start = 85.0 if bt == 0.0 else 35.0
            cv.drawCircle(dx + dw * 0.48, dy + 410, r_start + ru * 185,
                          paint(C('#FF2830', 0.72 * (1.0 - ru)), style='stroke', width=7.0))

    # Swaying chandelier + falling plaster dust particles
    draw_chandelier(cv, W * 0.54, 0, math.sin(t * 4.6) * (14.0 + sh * 0.3), t)
    for k in range(28):
        py_d = (260 + k * 55 + t * 260) % 1350
        px_d = 120 + (k * 89) % 860 + math.sin(t * 3 + k) * 14
        cv.drawCircle(px_d, py_d, 2.8, paint(C('#D4CEC4', 0.55)))

    # Mascot stumbling back in terror — straight hanging left arm, straight right arm aiming flashlight at claw/door!
    mx = ramp(t, 0.0, 3.3, 330, 235)
    my = 1545 + math.sin(t * 9.0) * 8
    draw_mascot_with_flashlight(
        cv, mx, my, s=0.68,
        tx=dx + dw - 110, ty=dy + 370,
        beam_len=620.0,
        beam_alpha=0.44 * flicker(t, 1, 14, 0.65),
        spread=0.22,
        head_turn=0.45, brow=1.0, sweat=True,
        head_tilt=-10, lids=blink(t, [1.2, 2.6]),
        look=(0.75, -0.25), mouth='o',
        rim='#FF323A', rim_a=0.68,
    )
    cv.restore()
    if lightning > 0.3:
        dim(cv, 0.16, '#A8C8FF')
    draw_vignette(cv, strength=0.30)


def shot_02_rule_and_salt(cv, t):
    """3.3-8.7s: Flashlight sweeps peeling wall 'NEVER LOOK UP' -> pans down to stairs & BROKEN SALT LINE (Clue 1!)."""
    pan_y = ramp(t, 5.6, 6.8, 0.0, -340.0)
    cv.save()
    cv.translate(0, pan_y)
    draw_peeling_wallpaper(cv, 0, 0, W, 1520, seed=2, y_floor=1520)
    draw_wooden_floor(cv, 1520, 650)

    # Grand rotting staircase on right
    for step in range(9):
        sy = 1520 - step * 68
        sx = 520 + step * 36
        cv.drawRect(skia.Rect(sx, sy - 68, W + 40, sy), paint(C('#362A27' if step % 2 == 0 else '#2A201E')))
        cv.drawLine(sx, sy - 68, W + 40, sy - 68, paint(C('#54423D'), style='stroke', width=3.0))
    cv.drawLine(510, 1340, 960, 740, paint(C('#45332C'), style='stroke', width=18.0))

    # Carved crimson-black rule scratched deep into wall
    text(cv, 'NEVER', 430, 560, 128, '#D81E28', alpha=0.92, skew=-0.08)
    text(cv, 'LOOK UP', 455, 685, 136, '#EE2630', alpha=0.95, skew=-0.06)
    for k in range(4):
        cv.drawLine(170 + k * 24, 420, 640 + k * 18, 760, paint(C('#14080C', 0.85), style='stroke', width=5.0))

    # BROKEN SALT LINE across base of stairs (CLUE 1)
    salt_y = 1585
    for k in range(18):
        sx = 140 + k * 46
        if 490 <= sx <= 680:
            continue
        cv.drawOval(skia.Rect(sx - 26, salt_y - 11, sx + 26, salt_y + 11), paint(C('#E4E8F0', 0.88)))
    for k in range(4):
        cx0 = 510 + k * 42
        cv.drawLine(cx0, salt_y + 45, cx0 + 75, salt_y - 165, paint(C('#100B12', 0.92), style='stroke', width=10.0))
        cv.drawLine(cx0, salt_y + 45, cx0 + 75, salt_y - 165, paint(C('#A81A24', 0.55), style='stroke', width=3.0))

    # Mascot moving carefully across left, straight arm sweeping flashlight from wall down to broken salt line
    mx = ramp(t, 3.3, 8.7, 210, 315)
    my = 1710 + math.sin(t * 5.2) * 8
    aim_y = ramp(t, 5.4, 6.7, 610, 1560)
    aim_x = ramp(t, 5.4, 6.7, 450, 595)
    draw_mascot_with_flashlight(
        cv, mx, my, s=0.68,
        tx=aim_x, ty=aim_y,
        beam_len=640.0, beam_alpha=0.42, spread=0.22,
        head_turn=0.4, brow=0.8, walk=(t * 0.9) % 1.0,
        look=(0.7, ramp(t, 5.4, 6.7, -0.5, 0.5)),
        lids=blink(t, [4.8, 7.2]), mouth='frown',
        rim='#9FC3FF', rim_a=0.45,
    )
    cv.restore()
    draw_vignette(cv, strength=0.30)


def shot_03_ceiling_stomps(cv, t):
    """8.7-13.9s: Walking down dark hallway; heavy STOMPS above ceiling rain plaster; framed painting crashes!"""
    stomp_sh = 0.0
    for st in (8.80, 9.65, 10.50, 11.35, 12.15):
        if st <= t < st + 0.25:
            stomp_sh = max(stomp_sh, (1.0 - (t - st) / 0.25) * 26.0)
    jx = math.sin(t * 95.0) * stomp_sh * 0.6
    jy = math.cos(t * 110.0) * stomp_sh

    cv.save()
    cv.translate(jx, jy)
    cam = Cam(z=ramp(t, 8.7, 13.9, 0.0, 2.4), eye=1.35, vx=540, vy=870, f=950)
    cv.drawRect(skia.Rect(0, 0, W, H), paint(C('#12131B')))
    # Corridor walls, ceiling, floor (clearly lit low-key)
    cv.drawPath(quad(cam, [(-2.2, 3.2, 0.2), (2.2, 3.2, 0.2), (2.2, 3.2, 12.0), (-2.2, 3.2, 12.0)]), paint(C('#242634')))
    cv.drawPath(quad(cam, [(-2.2, 0.0, 0.2), (2.2, 0.0, 0.2), (2.2, 0.0, 12.0), (-2.2, 0.0, 12.0)]), paint(C('#2D2322')))
    cv.drawPath(quad(cam, [(-2.2, 0.0, 0.2), (-2.2, 3.2, 0.2), (-2.2, 3.2, 12.0), (-2.2, 0.0, 12.0)]), paint(C('#323548')))
    cv.drawPath(quad(cam, [(2.2, 0.0, 0.2), (2.2, 3.2, 0.2), (2.2, 3.2, 12.0), (2.2, 0.0, 12.0)]), paint(C('#2A2D3E')))
    # Warm distant hallway sconce glow for depth
    glow(cv, (540, 820), 280, '#FFBA70', 0.22 * flicker(t, 4, 9, 0.4))

    for bz in (2.0, 3.8, 5.6, 7.4, 9.2):
        if cam.d(bz) > 0.2:
            pL, pR = cam.p(-2.2, 3.2, bz), cam.p(2.2, 3.2, bz)
            cv.drawLine(pL[0], pL[1], pR[0], pR[1], paint(C('#141118'), style='stroke', width=14.0))

    if t >= 8.80:
        for k in range(5):
            cx_c = 280 + k * 130
            cv.drawLine(cx_c, 180, cx_c + (k % 2 * 40 - 20), 360, paint(C('#0B090E'), style='stroke', width=5.5))
        for k in range(34):
            dy = (210 + k * 41 + (t - 8.8) * 460) % 1350
            dx = 120 + (k * 97) % 840
            cv.drawCircle(dx, dy, 3.2 + (k % 3), paint(C('#DCD8CE', 0.72)))

    # Framed painting on right wall falls & shatters at t=12.15s
    fall_u = ease((t - 11.85) / 0.30) if t >= 11.85 else 0.0
    fy = 640 + fall_u * 680
    frot = fall_u * 55.0 + (math.sin(t * 18) * 6.0 if 11.35 <= t < 11.85 else 0.0)
    cv.save()
    cv.translate(875, fy)
    cv.rotate(frot)
    cv.drawRect(skia.Rect(-85, -110, 85, 110), paint(C('#483526')))
    cv.drawRect(skia.Rect(-68, -92, 68, 92), paint(C('#242636')))
    cv.restore()
    if t >= 12.15:
        su = min(1.0, (t - 12.15) / 0.6)
        for k in range(12):
            sx = 850 + math.cos(k * 0.6) * (40 + su * 220)
            sy = 1360 + math.sin(k * 0.9) * (20 + su * 80)
            cv.drawPath(poly([(sx, sy), (sx + 16, sy - 8), (sx + 8, sy + 14)]),
                        paint(C('#D4E6FA', 0.8 * (1 - su * 0.4))))

    # Mascot creeping forward, aiming straight flashlight arm toward cracking ceiling ahead
    mx = ramp(t, 8.7, 13.9, 390, 480)
    my = 1560 + math.sin(t * 7.5) * 10
    draw_mascot_with_flashlight(
        cv, mx, my, s=0.70,
        tx=700, ty=440,
        beam_len=660.0, beam_alpha=0.40, spread=0.22,
        walk=(t * 1.1) % 1.0, brow=0.95, sweat=True,
        look=(0.45, -0.7), head_tilt=-10,
        lids=blink(t, [10.1, 12.2]), mouth='o',
        rim='#9FC3FF', rim_a=0.45,
    )
    cv.restore()
    draw_vignette(cv, strength=0.30)


def shot_04_basement_claw(cv, t):
    """13.9-19.3s: Chained basement door; red slit eyes snap open in splintered crack + giant obsidian claw slams out!"""
    claw_hit = t >= 16.70
    sh = max(0.0, (1.0 - (t - 16.70) / 0.35) * 32.0) if claw_hit else 0.0
    jx = math.sin(t * 105.0) * sh
    jy = math.cos(t * 120.0) * sh

    cv.save()
    cv.translate(jx, jy)
    draw_peeling_wallpaper(cv, -40, -40, W + 80, 1400, seed=4, y_floor=1320)
    draw_wooden_floor(cv, 1320, 680)

    # Splintered basement door centered right
    dx, dy, dw, dh = 460, 320, 460, 1000
    cv.drawRect(skia.Rect(dx - 24, dy - 24, dx + dw + 24, dy + dh), paint(C('#1B1416')))
    cv.drawRect(skia.Rect(dx, dy, dx + dw, dy + dh), paint(C('#07040A')))
    gap_w = ramp(t, 16.65, 16.85, 36.0, 96.0)
    cv.drawRect(skia.Rect(dx + gap_w, dy, dx + dw, dy + dh),
                paint(C('#FFFFFF'), shader=lin((dx, dy), (dx + dw, dy), [C('#3F2E26'), C('#2C1F1A')])))
    # Heavy rusted iron chains wrapped across door
    rattle = math.sin(t * 45.0) * (10.0 if 14.15 <= t < 16.4 else 2.0)
    for cy_c in (dy + 410, dy + 470, dy + 530):
        cv.drawLine(dx - 24, cy_c + rattle, dx + dw + 24, cy_c - rattle,
                    paint(C('#5C524E'), style='stroke', width=18.0))
        cv.drawLine(dx - 24, cy_c + rattle, dx + dw + 24, cy_c - rattle,
                    paint(C('#9C8C82'), style='stroke', width=5.0))

    # Two glowing crimson slit eyes snap open inside the splintered dark crack
    if t >= 15.8:
        ea = min(1.0, (t - 15.8) / 0.25)
        for ey in (dy + 310, dy + 345):
            glow(cv, (dx + gap_w * 0.45, ey), 42, '#FF1820', 0.90 * ea)
            cv.drawOval(skia.Rect(dx + gap_w * 0.45 - 12, ey - 5, dx + gap_w * 0.45 + 12, ey + 5),
                        paint(C('#FF3830', ea)))

    # Giant obsidian demonic claw shoots out of the crack at t=16.70s
    if claw_hit:
        cu = min(1.0, (t - 16.70) / 0.16)
        _clawed_arm(cv, [
            (dx + 35, dy + 380),
            (dx + 15 - cu * 105, dy + 350),
            (dx - 25 - cu * 225, dy + 375 + math.sin(t * 14) * 12),
        ], 1.85, t, secondary=False)

    # Mascot backing away in terror, straight arm aiming flashlight straight at the crack/claw
    mx = ramp(t, 13.9, 16.6, 285, 310) if not claw_hit else ramp(t, 16.7, 19.3, 290, 175)
    my = 1600 + math.sin(t * 10.0) * 8
    m_open = mouth_open(t, WORDS, {'M01'})
    draw_mascot_with_flashlight(
        cv, mx, my, s=0.70,
        tx=dx + 45, ty=dy + 370,
        beam_len=600.0, beam_alpha=0.42, spread=0.22,
        head_turn=0.5, brow=1.0, sweat=True,
        look=(0.8, -0.2),
        mouth='open' if m_open > 0.05 else 'o', mouth_open=m_open,
        lids=blink(t, [15.2, 17.8]),
        rim='#FF3840' if claw_hit else '#9FC3FF', rim_a=0.60,
    )
    cv.restore()
    draw_vignette(cv, strength=0.30)


def shot_05_mirror_reveal(cv, t):
    """19.3-25.2s: Ruined dining room cracked mirror — Demon + pulsing crimson Aura stands behind your reflection!
    CLUE 2: When flashlight sweeps across mirror (23.2-24.2s), demon reflection flickers/recoils from reflected light!"""
    zoom = ramp(t, 20.5, 25.2, 1.0, 1.16)
    cv.save()
    cv.translate(W / 2, H * 0.45)
    cv.scale(zoom, zoom)
    cv.translate(-W / 2, -H * 0.45)

    draw_peeling_wallpaper(cv, -60, -60, W + 120, 1450, seed=5, y_floor=1360)
    draw_wooden_floor(cv, 1360, 650)

    # Tall ornate cracked Victorian mirror center
    mx0, my0, mw, mh = 185, 290, 710, 990
    cv.drawRect(skia.Rect(mx0 - 26, my0 - 26, mx0 + mw + 26, my0 + mh + 26), paint(C('#453328')))
    cv.drawRect(skia.Rect(mx0 - 12, my0 - 12, mx0 + mw + 12, my0 + mh + 12),
                paint(C('#6E523E'), style='stroke', width=6.0))
    cv.save()
    cv.clipRect(skia.Rect(mx0, my0, mx0 + mw, my0 + mh))
    cv.drawRect(
        skia.Rect(mx0, my0, mx0 + mw, my0 + mh),
        paint(C('#FFFFFF'), shader=lin((mx0, my0), (mx0, my0 + mh), [C('#232E3E'), C('#18202D'), C('#10151E')])),
    )

    # CLUE 2: Flashlight hits mirror at 23.2-24.3s -> demon flickers & recoils!
    flash_on_mirror = (23.2 <= t < 24.3)
    demon_a = ramp(t, 20.8, 22.0, 0.0, 1.0) * (0.35 if (flash_on_mirror and int(t * 24) % 2 == 0) else 1.0)
    if demon_a > 0.02:
        cv.saveLayerAlpha(skia.Rect(mx0, my0, mx0 + mw, my0 + mh), int(255 * demon_a))
        draw_demon_full(
            cv, mx0 + mw * 0.56, my0 + 610, s=0.92, t=t,
            jaw=ramp(t, 22.2, 24.8, 0.15, 0.65),
            aura=1.05, reach=ramp(t, 22.5, 25.0, 0.1, 0.55),
            head_tilt=math.sin(t * 1.8) * 8.0, look=(-0.2, 0.3), eye_flare=1.2,
        )
        cv.restore()

    # Mascot reflection inside mirror — straight natural arms!
    mascot(
        cv, mx0 + mw * 0.32, my0 + 980, s=0.56, brow=0.95, sweat=True,
        arm_l=(4, 0), arm_r=(118 if flash_on_mirror else 82, 0),
        item='flashlight', look=(0.3, -0.3), mouth='o', rim='#FF3238', rim_a=0.45,
    )

    if flash_on_mirror:
        glow(cv, (mx0 + mw * 0.5, my0 + 500), 340, '#FFF4D0', 0.55)
    cp = paint(C('#C8DCF0', 0.58), style='stroke', width=2.6)
    cx_m, cy_m = mx0 + 520, my0 + 340
    for ang_d, ln in [(-140, 420), (-75, 290), (20, 260), (115, 580), (165, 390)]:
        ang = math.radians(ang_d)
        cv.drawLine(cx_m, cy_m, cx_m + math.cos(ang) * ln, cy_m + math.sin(ang) * ln, cp)
    cv.restore()

    # Foreground mascot (back view) aiming straight flashlight arm at the mirror
    m_x = ramp(t, 19.3, 20.6, 175, 315)
    aim_y = my0 + (480 if flash_on_mirror else 740)
    draw_mascot_with_flashlight(
        cv, m_x, 1740, s=0.80,
        tx=mx0 + 440, ty=aim_y,
        beam_len=660.0, beam_alpha=0.38, spread=0.22,
        view='back', rim='#FF3238', rim_a=0.55,
    )
    cv.restore()
    draw_vignette(cv, strength=0.30)


def shot_06_chandelier_drop(cv, t):
    """25.2-32.2s: Spin around to empty dining room -> black oil drips onto lens -> chandelier snaps -> Demon drops!"""
    snapped = t >= 29.35
    landed = t >= 29.68
    sh = max(0.0, (1.0 - (t - 29.68) / 0.45) * 34.0) if landed else 0.0
    jx = math.sin(t * 95.0) * sh
    jy = math.cos(t * 110.0) * sh

    cv.save()
    cv.translate(jx, jy)
    draw_peeling_wallpaper(cv, -50, -50, W + 100, 1420, seed=6, y_floor=1340)
    draw_wooden_floor(cv, 1340, 650)

    # Tall dark dining room archway in background center
    ax, ay, aw, ah = 310, 340, 460, 1000
    cv.drawRect(skia.Rect(ax - 24, ay - 24, ax + aw + 24, ay + ah), paint(C('#241D26')))
    cv.drawRect(skia.Rect(ax, ay, ax + aw, ay + ah), paint(C('#09070D')))

    swing = math.sin(t * 5.2) * (16.0 if not snapped else 4.0)
    draw_chandelier(cv, W * 0.5, 0, swing, t, broken=snapped)

    # Black ichor drop falling onto lens at 26.35-27.2s
    if 26.35 <= t < 27.2:
        du = (t - 26.35) / 0.50
        dy_drop = 220 + min(1.0, du) ** 2 * 1100
        cv.drawOval(skia.Rect(520, dy_drop - 18, 540, dy_drop + 18), paint(C('#08040A')))
    if t >= 26.85:
        cv.drawCircle(540, 1180, 26, paint(C('#0A040A', 0.65), blur=3.0))

    # DEMON DROPS INTO THE DOORWAY AT 29.68s
    if t >= 29.45:
        drop_y = ramp(t, 29.45, 29.75, 260.0, 960.0)
        draw_demon_full(
            cv, W * 0.50, drop_y, s=1.02, t=t,
            jaw=ramp(t, 29.7, 32.0, 0.2, 0.55),
            aura=ramp(t, 29.6, 31.8, 0.4, 1.15),
            reach=ramp(t, 29.7, 32.0, 0.1, 0.45),
            head_tilt=ramp(t, 29.7, 31.5, -18, 8), eye_flare=1.2,
        )

    # Mascot in foreground left aiming straight flashlight arm at doorway / demon
    mx = ramp(t, 25.2, 32.2, 300, 185)
    beam_col = '#FF4848' if (t >= 26.9 and flicker(t, 7, 16, 0.2) < 0.5) else '#FFF3CC'
    draw_mascot_with_flashlight(
        cv, mx, 1610, s=0.72,
        tx=W * 0.52, ty=840,
        beam_len=660.0, beam_alpha=0.40, spread=0.22,
        beam_col=beam_col,
        head_turn=0.5, brow=1.0, sweat=True,
        look=(0.7, -0.4), mouth='o',
        rim='#FF3238', rim_a=0.58,
    )
    cv.restore()
    draw_vignette(cv, strength=0.30)


def shot_07_demon_full_reveal(cv, t):
    """32.2-38.4s: THE BIG EVENT — Dramatic slow-push hero reveal of the FULL COMPLEX DEMON + Aura Explosion!"""
    push = ramp(t, 32.2, 38.4, 0.96, 1.22)
    cv.save()
    cv.translate(W / 2, H * 0.48)
    cv.scale(push, push)
    cv.translate(-W / 2, -H * 0.48)

    draw_peeling_wallpaper(cv, -80, -80, W + 160, 1460, seed=7, y_floor=1380)
    draw_wooden_floor(cv, 1380, 680)
    glow(cv, (W / 2, H * 0.46), 740, '#8A0A18', 0.58 + 0.15 * math.sin(t * 5.0))

    d_mouth = mouth_open(t, WORDS, {'D01'})
    jaw_v = max(0.28, d_mouth * 0.95)
    draw_demon_full(
        cv, W * 0.50, 1020, s=1.42, t=t,
        jaw=jaw_v, aura=1.30,
        reach=ramp(t, 32.2, 38.4, 0.25, 0.85),
        head_tilt=math.sin(t * 1.6) * 10.0,
        look=(0.0, 0.25),
        eye_flare=1.35 + 0.2 * math.sin(t * 12.0),
    )

    # Foreground mascot bottom-left aiming straight flashlight arm up at the demon!
    draw_mascot_with_flashlight(
        cv, 185, 1820, s=0.74,
        tx=W * 0.50, ty=820,
        beam_len=660.0, beam_alpha=0.36, spread=0.22,
        head_turn=0.6, brow=1.0, sweat=True,
        look=(0.8, -0.9), head_tilt=-16, mouth='o',
        rim='#FF2830', rim_a=0.75,
    )
    cv.restore()
    draw_vignette(cv, '#080104', strength=0.40)


def shot_08_chase_and_closet(cv, t):
    """38.4-45.4s: Vault table & sprint (38.4-40.0s) -> SLAM into closet -> DEAD SILENCE -> 6 red eyes behind neck!"""
    if t < 40.0:
        u = (t - 38.4) / 1.6
        jx = math.sin(t * 48) * 14
        jy = math.cos(t * 54) * 12
        cv.save()
        cv.translate(jx, jy)
        draw_peeling_wallpaper(cv, -40, -40, W + 80, 1420, seed=8, y_floor=1340)
        draw_wooden_floor(cv, 1340, 650)
        # Rotted wooden table center-left
        cv.drawRect(skia.Rect(240, 1210, 660, 1245), paint(C('#453024')))
        cv.drawRect(skia.Rect(270, 1245, 295, 1420), paint(C('#33221A')))
        cv.drawRect(skia.Rect(605, 1245, 630, 1420), paint(C('#33221A')))
        # Demon lunging right behind
        draw_demon_full(
            cv, ramp(t, 38.4, 40.0, 140, 420), 1040, s=1.08, t=t * 1.4,
            jaw=0.8, aura=1.2, reach=0.9, eye_flare=1.3,
        )
        # Mascot vaulting & sprinting right with straight forward-aimed flashlight
        mx = ramp(t, 38.4, 40.0, 380, 880)
        jump_arc = math.sin(min(1.0, u * 1.6) * math.pi) * 210
        my = 1520 - jump_arc
        draw_mascot_with_flashlight(
            cv, mx, my, s=0.70,
            tx=mx + 380, ty=my - 520,
            beam_len=520.0, beam_alpha=0.38, spread=0.22,
            view='side', face=1, walk=(t * 2.8) % 1.0, run=True,
            brow=1.0, sweat=True, look=(0.8, 0.0), mouth='o',
            rim='#FF3238', rim_a=0.60,
        )
        cv.restore()
        draw_vignette(cv, strength=0.30)
        return

    # 40.0-45.4s: INSIDE THE SLATTED CLOSET
    sh = 0.0
    for bt in (40.0, 40.35, 40.75):
        if bt <= t < bt + 0.25:
            sh = max(sh, (1.0 - (t - bt) / 0.25) * 28.0)
    jx = math.sin(t * 92) * sh
    jy = math.cos(t * 108) * sh

    cv.save()
    cv.translate(jx, jy)
    cv.drawRect(skia.Rect(0, 0, W, H), paint(C('#14121A')))
    for sx in range(0, W, 110):
        cv.drawLine(sx, 0, sx, H, paint(C('#241F2B'), style='stroke', width=4.0))
    # Moonlight slivers through closet door slats on left
    for sy in range(420, 1180, 56):
        cv.drawRect(skia.Rect(30, sy, 230, sy + 14), paint(C('#5C7BB0', 0.34)))

    light_on = t < 44.55
    heave = math.sin(t * 6.5) * 8
    draw_mascot_with_flashlight(
        cv, 460, 1620 + heave, s=0.84,
        tx=650, ty=1380,
        beam_len=480.0,
        beam_alpha=0.36 * flicker(t, 9, 15, 0.35) if light_on else 0.0,
        spread=0.24,
        head_turn=-0.4, brow=1.0, sweat=True,
        look=(-0.6, 0.0), lids=blink(t, [41.5, 43.2]), mouth='o',
        rim='#6E92C8', rim_a=0.45,
    )

    if not light_on:
        # 44.55-45.4s: Flashlight dies -> tense darkness -> 6 glowing crimson eyes open right behind his neck!
        dim(cv, 0.62)
        if t >= 44.72:
            ea = min(1.0, (t - 44.72) / 0.45)
            for ex, ey, er in [
                (705, 780, 12), (795, 780, 12),
                (688, 752, 7), (812, 752, 7),
                (732, 746, 6), (768, 746, 6),
            ]:
                glow(cv, (ex, ey), er * 4.0, '#FF1820', 0.94 * ea)
                cv.drawCircle(ex, ey, er, paint(C('#FF282C', ea)))
    cv.restore()
    draw_vignette(cv, '#020204', strength=0.48 if light_on else 0.62)


def shot_09_jumpscare_and_rip(cv, t):
    """45.4-49.8s: 45.40-47.70s FULL-SCREEN JUMPSCARE; 47.70-49.80s Demon tears closet door off hinges!"""
    if t < 47.70:
        u = (t - 45.40) / 2.30
        draw_demon_jumpscare(cv, t, u)
        return

    u = (t - 47.70) / 2.10
    sh = max(0.0, (1.0 - u * 2.5) * 32.0)
    jx, jy = math.sin(t * 95) * sh, math.cos(t * 115) * sh
    cv.save()
    cv.translate(jx, jy)
    draw_peeling_wallpaper(cv, -50, -50, W + 100, 1420, seed=9, y_floor=1340)
    draw_wooden_floor(cv, 1340, 650)

    draw_demon_full(cv, 360 + u * 90, 990, s=1.22, t=t * 1.4, jaw=0.95, aura=1.35, reach=0.95, eye_flare=1.45)

    # Flying broken wooden door spinning through the air
    cv.save()
    cv.translate(520 + u * 480, 920 - math.sin(u * math.pi) * 260)
    cv.rotate(u * 125.0)
    cv.drawRect(skia.Rect(-110, -280, 110, 280), paint(C('#3E2B22')))
    cv.drawRect(skia.Rect(-110, -280, 110, 280), paint(C('#160E0A'), style='stroke', width=6.0))
    cv.restore()

    # Mascot diving forward out of reach with straight forward-aimed flashlight
    mx = ramp(t, 47.7, 49.8, 620, 920)
    draw_mascot_with_flashlight(
        cv, mx, 1530, s=0.70,
        tx=mx + 380, ty=1060,
        beam_len=500.0, beam_alpha=0.38, spread=0.22,
        view='side', face=1, walk=(t * 3.0) % 1.0, run=True,
        brow=1.0, sweat=True, look=(0.8, 0.1), mouth='o',
        rim='#FF3238', rim_a=0.60,
    )
    cv.restore()
    draw_vignette(cv, strength=0.30)


def shot_10_foyer_standoff(cv, t):
    """49.8-53.0s: Back in foyer — shows the 3 escape paths (Window, Cracked Mirror, Stairs) as Demon drops!"""
    land_sh = max(0.0, (1.0 - (t - 50.85) / 0.35) * 28.0) if t >= 50.85 else 0.0
    cv.save()
    cv.translate(math.sin(t * 95) * land_sh, math.cos(t * 110) * land_sh)

    draw_peeling_wallpaper(cv, -50, -50, W + 100, 1400, seed=10, y_floor=1320)
    draw_wooden_floor(cv, 1320, 680)

    # Path 1 (Left): Shattered rain window
    draw_rain_window(cv, 50, 360, 220, 520, t, lightning=0.0)
    # Path 2 (Center-left): Cracked hallway mirror gleaming with reflected light
    cv.drawRect(skia.Rect(330, 420, 500, 960), paint(C('#453328')))
    cv.drawRect(skia.Rect(344, 434, 486, 946), paint(C('#243248')))
    glow(cv, (415, 680), 150, '#DCE8FF', 0.32)
    # Path 3 (Right): Grand stairs
    for step in range(7):
        sy = 1320 - step * 62
        sx = 720 + step * 32
        cv.drawRect(skia.Rect(sx, sy - 62, W + 40, sy), paint(C('#342825' if step % 2 == 0 else '#281F1D')))

    # Demon crawling upside-down on ceiling then DROPPING behind you at 50.85s
    if t < 50.65:
        demon_x = ramp(t, 49.8, 50.65, 280, 580)
        demon_y = 290.0
        draw_demon_full(cv, demon_x, demon_y, s=0.95, t=t * 1.5,
                        jaw=0.8, aura=1.15, reach=0.7, crawl=True, eye_flare=1.3)
    else:
        demon_x = 575.0
        demon_y = ramp(t, 50.65, 50.92, 320.0, 980.0)
        draw_demon_full(cv, demon_x, demon_y, s=1.22, t=t * 1.2,
                        jaw=0.85, aura=1.35, reach=ramp(t, 50.9, 53.0, 0.4, 0.95), eye_flare=1.4)

    # Mascot skidding to a halt in foreground, straight arm aiming flashlight at the demon
    mx = ramp(t, 49.8, 53.0, 240, 340)
    draw_mascot_with_flashlight(
        cv, mx, 1615, s=0.72,
        tx=demon_x, ty=demon_y - 120,
        beam_len=660.0, beam_alpha=0.40, spread=0.22,
        brow=1.0, sweat=True,
        look=(math.sin(t * 7.0) * 0.8, -0.3), mouth='o',
        rim='#FF3238', rim_a=0.65,
    )
    cv.restore()
    draw_vignette(cv, strength=0.30)


def shot_11_choice_lunge(cv, t):
    """53.0-56.0s: Under-3s choosegame finale — Demon lunges in slow-mo behind the choice card!"""
    u = (t - 53.0) / 3.0
    sc = ramp(t, 53.0, 56.0, 1.30, 2.35)
    cv.drawRect(skia.Rect(0, 0, W, H), paint(C('#0A060E')))
    glow(cv, (W / 2, H * 0.46), 780, '#880A18', 0.58 + 0.25 * u)
    draw_demon_full(
        cv, W / 2, 1020 + u * 160, s=sc, t=t * 1.3,
        jaw=ramp(t, 53.0, 56.0, 0.65, 1.25),
        aura=1.4, reach=1.0, eye_flare=1.45,
    )
    # Darken for high choice card & caption contrast, then red flash on final 0.18s into Frame 0 loop
    dim(cv, 0.46)
    if t >= 55.82:
        dim(cv, (t - 55.82) / 0.18 * 0.65, '#B01018')
    draw_vignette(cv, '#040104', strength=0.45)


def render_frame(fidx):
    t = fidx / FPS
    surf = skia.Surface(W, H)
    cv = surf.getCanvas()
    cv.clear(C('#08080E'))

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

    draw_ui_contrast_scrims(cv, t)
    draw_film_grain(cv, fidx, alpha=0.04)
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
            ('s01_foyer_f0', 0.0),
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

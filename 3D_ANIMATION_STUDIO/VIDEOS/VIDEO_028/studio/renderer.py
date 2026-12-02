#!/usr/bin/env python3
"""2dEDIT Skia renderer for VIDEO_028: 'The Night-Shift Museum Had One Extra Statue' (56.0s, 1680 frames @ 30fps).

Fixes & Upgrades:
- Bright, clearly visible atmospheric museum lighting (warm track-lights, wall sconces, desk lamps, bright moonlight shafts, gentle vignette <= 0.28).
- Richly detailed 2D vector rooms (marble checkered floors, wainscoting, gilded paintings with artwork, velvet ropes, glass display cases, CCTV security desk, restoration room crates/easels/vents).
- 100% physically accurate flashlight: straight arm + barrel + lens + light cone share the exact same world-space axis from the lens tip.
- Straight, natural arms: free arm hangs straight down (4, 0); both arms straight down when not aiming flashlight; straight aligned arm (ang, 0) when aiming.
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
from statue import draw_statue_awakened, draw_statue_dormant, draw_statue_jumpscare, draw_statue_pedestal  # noqa: E402

FPS = 30
DURATION = 56.0
N_FRAMES = int(round(DURATION * FPS))

TIMING_P = os.path.join(VIDEO, 'audio', 'narration', 'timing.json')
WORDS = json.load(open(TIMING_P))['words'] if os.path.exists(TIMING_P) else []


# =====================================================================
# EXACT FLASHLIGHT + STRAIGHT-ARM HELPER
# =====================================================================

def draw_flashlight_beam(cv, ox, oy, ux, uy, length=520.0, spread=0.24, col='#FFF3CC', alpha=0.38):
    """Draw a physically accurate light cone starting at lens tip (ox, oy) strictly along unit vector (ux, uy)."""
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
    # Bright lens hotspot + subtle target pool
    glow(cv, (ox, oy), 26, '#FFFBE6', min(0.85, alpha * 1.9))
    glow(cv, (ox + ux * length * 0.72, oy + uy * length * 0.72), length * 0.24, col, alpha * 0.55)


def draw_guard_with_flashlight(cv, mx, my, s, tx, ty, beam_len=560.0, beam_alpha=0.38, spread=0.22,
                               view='front', face=1, **pose):
    """Draw mascot with straight arms and a 100% physically aligned flashlight aimed directly at (tx, ty).

    - Free arm (arm_l) hangs straight down naturally: (4, 0).
    - Flashlight arm (arm_r) is straight (bend=0) pointing directly from shoulder toward (tx, ty).
    - Light cone originates at the exact white lens tip (132*s past hand_r along barrel axis) and shoots strictly along barrel axis.
    """
    bw = pose.get('belly', 1.0)
    # Shoulder position in canvas coordinates (with lean=0, crouch=0)
    if view == 'side':
        sh_x, sh_y = mx, my - 720.0 * s
        ang_rad = math.atan2((tx - sh_x) * face, ty - sh_y)
    else:
        sh_x, sh_y = mx + (112.0 * bw - 14.0) * s, my - 720.0 * s
        ang_rad = math.atan2(tx - sh_x, ty - sh_y)

    ang_deg = math.degrees(ang_rad)
    # Keep arm straight (bend = 0) and free arm straight down (4, 0)
    p = dict(
        arm_l=(4, 0),
        arm_r=(ang_deg, 0),
        body_lean=0.0,
        item='flashlight',
        view=view,
        face=face,
        cap='#1E2A42',
        shirt='#2D4268',
        shirt_sh='#1E2D4A',
        pants='#1E2433',
        pants_sh='#141824',
    )
    p.update(pose)
    pts = mascot(cv, mx, my, s=s, **p)
    hr = pts['hand_r']

    # Exact unit vector along forearm & flashlight barrel in canvas coordinates
    if view == 'side':
        ux = face * math.sin(ang_rad)
        uy = math.cos(ang_rad)
    else:
        ux = math.sin(ang_rad)
        uy = math.cos(ang_rad)

    # White lens tip is 132 local units past hand_r along (ux, uy)
    lens_x = hr.x() + ux * 132.0 * s
    lens_y = hr.y() + uy * 132.0 * s
    dist = min(beam_len, max(220.0, math.hypot(tx - lens_x, ty - lens_y) * 1.12))
    if beam_alpha > 0.01:
        draw_flashlight_beam(cv, lens_x, lens_y, ux, uy, length=dist, spread=spread, alpha=beam_alpha)
    return pts, (lens_x, lens_y), (ux, uy)


def draw_guard_straight(cv, mx, my, s, view='front', face=1, **pose):
    """Draw night-shift guard with straight natural hanging arms (4, 0) — no awkward lifted arms."""
    p = dict(
        arm_l=(4, 0),
        arm_r=(4, 0),
        view=view,
        face=face,
        cap='#1E2A42',
        shirt='#2D4268',
        shirt_sh='#1E2D4A',
        pants='#1E2433',
        pants_sh='#141824',
    )
    p.update(pose)
    return mascot(cv, mx, my, s=s, **p)


# =====================================================================
# DETAILED, WELL-LIT 2D MUSEUM BACKGROUND HELPERS
# =====================================================================

def draw_gentle_vignette(cv, strength=0.26):
    """Subtle cinematic edge framing that keeps the entire room clearly visible."""
    cv.drawRect(
        skia.Rect(0, 0, W, H),
        paint(C('#FFFFFF'), shader=rad((W * 0.5, H * 0.46), 1280,
                                       [C('#070B14', 0.0), C('#070B14', strength * 0.35), C('#070B14', strength)])),
    )


def draw_museum_wall(cv, y_floor=1340, wall_top='#3B4760', wall_bot='#293347', wainscot=True):
    """Richly detailed museum gallery wall: plaster gradient, crown molding, wooden wainscoting & baseboards."""
    cv.drawRect(skia.Rect(0, 0, W, y_floor),
                paint(C('#FFFFFF'), shader=lin((0, 0), (0, y_floor), [C(wall_top), C(wall_bot)])))
    # Subtle damask vertical wall stripes for texture
    sp = paint(C('#4D5B78', 0.25))
    for sx in range(0, W, 60):
        cv.drawRect(skia.Rect(sx, 0, sx + 22, y_floor), sp)
    # Crown molding at top
    cv.drawRect(skia.Rect(0, 0, W, 62), paint(C('#242C3D')))
    cv.drawRect(skia.Rect(0, 56, W, 72), paint(C('#52607D')))
    cv.drawLine(0, 72, W, 72, paint(C('#1B2130'), style='stroke', width=4.0))

    if wainscot:
        wy = y_floor - 310
        # Mahogany chair rail & wainscoting panels
        cv.drawRect(skia.Rect(0, wy, W, y_floor),
                    paint(C('#FFFFFF'), shader=lin((0, wy), (0, y_floor), [C('#4D3528'), C('#3B271D')])))
        cv.drawRect(skia.Rect(0, wy - 14, W, wy + 8), paint(C('#694A38')))
        cv.drawLine(0, wy + 8, W, wy + 8, paint(C('#241610'), style='stroke', width=4.0))
        # Recessed wood panels
        for px in range(36, W - 40, 210):
            cv.drawRect(skia.Rect(px, wy + 34, px + 174, y_floor - 54), paint(C('#322017')))
            cv.drawRect(skia.Rect(px, wy + 34, px + 174, y_floor - 54), paint(C('#6E4E3B', 0.8), style='stroke', width=4.0))
        # Baseboard trim
        cv.drawRect(skia.Rect(0, y_floor - 32, W, y_floor), paint(C('#2C1C14')))
        cv.drawLine(0, y_floor - 32, W, y_floor - 32, paint(C('#6B4D3A'), style='stroke', width=3.0))


def draw_marble_floor(cv, y_floor=1340, h_floor=620, light_tint='#8E99AD', dark_tint='#505A6E'):
    """Perspective checkered marble museum floor with soft reflections."""
    cv.drawRect(skia.Rect(0, y_floor, W, y_floor + h_floor),
                paint(C('#FFFFFF'), shader=lin((0, y_floor), (0, y_floor + h_floor), [C(dark_tint), C('#2C3342')])))
    rows = 6
    cols = 8
    for r in range(rows):
        u0 = (r / rows) ** 1.35
        u1 = ((r + 1) / rows) ** 1.35
        y0 = y_floor + u0 * h_floor
        y1 = y_floor + u1 * h_floor
        w0 = 135 + u0 * 190
        w1 = 135 + u1 * 190
        for c in range(-cols // 2, cols // 2):
            if (r + c) % 2 == 0:
                x00 = W * 0.5 + c * w0
                x01 = W * 0.5 + (c + 1) * w0
                x10 = W * 0.5 + c * w1
                x11 = W * 0.5 + (c + 1) * w1
                tile = poly([(x00, y0), (x01, y0), (x11, y1), (x10, y1)])
                cv.drawPath(tile, paint(C(light_tint, 0.72 - u0 * 0.25)))
    # Crisp horizon molding line
    cv.drawLine(0, y_floor, W, y_floor, paint(C('#222836'), style='stroke', width=4.0))


def draw_framed_painting(cv, x, y, w, h, kind='landscape', spot_alpha=0.28):
    """Ornate gilded museum picture frame with visible 2D artwork + overhead gallery spotlight."""
    if spot_alpha > 0.01:
        # Warm museum track-light cone washing down over painting
        cone = poly([(x + w * 0.5, y - 140), (x - 45, y + h + 90), (x + w + 45, y + h + 90)])
        cv.drawPath(cone, paint(C('#FFFFFF'), shader=lin((x + w * 0.5, y - 140), (x + w * 0.5, y + h + 90),
                                                         [C('#FFE8B6', spot_alpha), C('#FFE8B6', 0.0)]),
                                blend=skia.BlendMode.kPlus))
    # Drop shadow
    cv.drawRect(skia.Rect(x + 10, y + 12, x + w + 10, y + h + 12), paint(C('#0A0E18', 0.40), blur=8))
    # Gold frame
    cv.drawRect(skia.Rect(x, y, x + w, y + h),
                paint(C('#FFFFFF'), shader=lin((x, y), (x + w, y + h), [C('#E2BE68'), C('#A87F2E'), C('#D8B258')])))
    cv.drawRect(skia.Rect(x, y, x + w, y + h), paint(C('#543D12'), style='stroke', width=4.0))
    # Inner mat & canvas
    ix, iy, iw, ih = x + 16, y + 16, w - 32, h - 32
    cv.save()
    cv.clipRect(skia.Rect(ix, iy, ix + iw, iy + ih))
    if kind == 'landscape':
        cv.drawRect(skia.Rect(ix, iy, ix + iw, iy + ih),
                    paint(C('#FFFFFF'), shader=lin((ix, iy), (ix, iy + ih), [C('#4D6F96'), C('#9EB6C8'), C('#3E5942')])))
        cv.drawCircle(ix + iw * 0.72, iy + ih * 0.28, min(iw, ih) * 0.14, paint(C('#F5E6B8')))
        cv.drawPath(poly([(ix, iy + ih), (ix + iw * 0.35, iy + ih * 0.45), (ix + iw * 0.68, iy + ih)]), paint(C('#2F443A')))
        cv.drawPath(poly([(ix + iw * 0.38, iy + ih), (ix + iw * 0.75, iy + ih * 0.38), (ix + iw, iy + ih)]), paint(C('#22332C')))
    elif kind == 'portrait':
        cv.drawRect(skia.Rect(ix, iy, ix + iw, iy + ih),
                    paint(C('#FFFFFF'), shader=lin((ix, iy), (ix, iy + ih), [C('#4B3330'), C('#281A1A')])))
        cv.drawOval(skia.Rect(ix + iw * 0.25, iy + ih * 0.56, ix + iw * 0.75, iy + ih * 1.12), paint(C('#242A3A')))
        cv.drawOval(skia.Rect(ix + iw * 0.34, iy + ih * 0.18, ix + iw * 0.66, iy + ih * 0.54), paint(C('#D6B292')))
        cv.drawCircle(ix + iw * 0.44, iy + ih * 0.34, 4, paint(C('#1E1410')))
        cv.drawCircle(ix + iw * 0.56, iy + ih * 0.34, 4, paint(C('#1E1410')))
    else:  # seascape
        cv.drawRect(skia.Rect(ix, iy, ix + iw, iy + ih),
                    paint(C('#FFFFFF'), shader=lin((ix, iy), (ix, iy + ih), [C('#334D72'), C('#7D94B2'), C('#1E344D')])))
        cv.drawPath(poly([(ix + iw * 0.2, iy + ih * 0.68), (ix + iw * 0.8, iy + ih * 0.68),
                          (ix + iw * 0.68, iy + ih * 0.78), (ix + iw * 0.32, iy + ih * 0.78)]), paint(C('#3B261C')))
        cv.drawPath(poly([(ix + iw * 0.48, iy + ih * 0.28), (ix + iw * 0.48, iy + ih * 0.66),
                          (ix + iw * 0.72, iy + ih * 0.60)]), paint(C('#EAE4D4')))
    cv.restore()
    cv.drawRect(skia.Rect(ix, iy, ix + iw, iy + ih), paint(C('#3E2C0E'), style='stroke', width=3.0))


def draw_arched_window(cv, x, y, w, h, moonlight=0.55):
    """Tall arched museum window with moon, starry night sky, city skyline & angled moonlight shaft."""
    arch = skia.Path()
    arch.moveTo(x, y + h)
    arch.lineTo(x, y + w * 0.5)
    arch.arcTo(skia.Rect(x, y, x + w, y + w), 180, 180, False)
    arch.lineTo(x + w, y + h)
    arch.close()

    cv.save()
    cv.clipPath(arch, skia.ClipOp.kIntersect, True)
    cv.drawRect(skia.Rect(x, y, x + w, y + h),
                paint(C('#FFFFFF'), shader=lin((x, y), (x, y + h), [C('#1B2F52'), C('#2D4A78'), C('#466796')])))
    # Bright moon + halo
    mx, my = x + w * 0.62, y + w * 0.44
    glow(cv, (mx, my), 95, '#CFE4FF', 0.65)
    cv.drawCircle(mx, my, 32, paint(C('#F2F7FF')))
    # Distant city skyline silhouettes
    for k, (bx, bw, bh) in enumerate([(0, 48, 120), (46, 56, 170), (98, 44, 105), (138, 62, 155), (195, 55, 130)]):
        cv.drawRect(skia.Rect(x + bx, y + h - bh, x + bx + bw, y + h), paint(C('#142038')))
        for wy in range(int(y + h - bh + 18), int(y + h - 18), 26):
            for wx in range(int(x + bx + 10), int(x + bx + bw - 12), 18):
                if (wx + wy + k) % 3 == 0:
                    cv.drawRect(skia.Rect(wx, wy, wx + 8, wy + 12), paint(C('#FFE599', 0.7)))
    cv.restore()

    # Window stone/wood frame & mullions
    fp = paint(C('#242B3A'), style='stroke', width=10.0)
    cv.drawPath(arch, fp)
    cv.drawLine(x + w * 0.5, y, x + w * 0.5, y + h, paint(C('#242B3A'), style='stroke', width=7.0))
    for gy in (y + w * 0.5, y + h * 0.62, y + h * 0.82):
        cv.drawLine(x, gy, x + w, gy, paint(C('#242B3A'), style='stroke', width=6.0))

    # Volumetric moonlight shaft falling across gallery floor
    if moonlight > 0.05:
        shaft = poly([(x + 8, y + h * 0.4), (x + w - 8, y + h * 0.35),
                      (x + w + 260, y + h + 440), (x + 120, y + h + 440)])
        cv.drawPath(shaft, paint(C('#FFFFFF'), shader=lin((x + w * 0.5, y + h * 0.4), (x + w + 180, y + h + 420),
                                                          [C('#B8D8FF', 0.24 * moonlight), C('#B8D8FF', 0.0)]),
                                 blend=skia.BlendMode.kPlus))


def draw_velvet_rope(cv, x1, x2, floor_y):
    """Brass museum stanchion posts with draped crimson velvet rope."""
    post_h = 205
    for px in (x1, x2):
        cv.drawOval(skia.Rect(px - 28, floor_y - 10, px + 28, floor_y + 12), paint(C('#9C782C')))
        cv.drawRect(skia.Rect(px - 8, floor_y - post_h, px + 8, floor_y),
                    paint(C('#FFFFFF'), shader=lin((px - 8, 0), (px + 8, 0), [C('#F0D278'), C('#A67F2E')])))
        cv.drawCircle(px, floor_y - post_h - 10, 14, paint(C('#F2D47C')))
    rope = skia.Path()
    rope.moveTo(x1, floor_y - post_h + 18)
    rope.quadTo((x1 + x2) * 0.5, floor_y - post_h + 95, x2, floor_y - post_h + 18)
    cv.drawPath(rope, paint(C('#8C1622'), style='stroke', width=14.0))
    cv.drawPath(rope, paint(C('#C92A38'), style='stroke', width=5.0))


def draw_wall_sconce(cv, x, y, on=True, warm=True):
    """Brass museum wall sconce with glowing glass shade and warm light pool."""
    cv.drawRect(skia.Rect(x - 14, y - 6, x + 14, y + 36), paint(C('#B89038')))
    cv.drawPath(poly([(x - 26, y - 48), (x + 26, y - 48), (x + 16, y - 4), (x - 16, y - 4)]),
                paint(C('#FFF2CC' if on else '#485060')))
    if on:
        col = '#FFDCA0' if warm else '#A8D0FF'
        glow(cv, (x, y - 28), 210, col, 0.42)
        glow(cv, (x, y - 28), 55, '#FFFDF0', 0.65)


def draw_exit_sign(cv, cx, y):
    """Glowing red museum EXIT sign."""
    cv.drawRect(skia.Rect(cx - 72, y - 28, cx + 72, y + 28), paint(C('#241418')))
    cv.drawRect(skia.Rect(cx - 66, y - 22, cx + 66, y + 22), paint(C('#D92228')))
    glow(cv, (cx, y), 140, '#FF3238', 0.35)
    text(cv, 'EXIT', cx, y + 13, 34, '#FFF2F2', alpha=0.95)


# =====================================================================
# 11 SHOTS (56.0s TOTAL)
# =====================================================================

def shot_01_gallery_count(cv, t):
    """0.0-3.3s: FRAME 0 — Brightly lit Gallery 4! Guard checks counter (7/6); hooded statue behind rope turns head!"""
    sh = (1.0 - t / 0.25) * 16.0 if t < 0.25 else 0.0
    jx, jy = math.sin(t * 90) * sh, math.cos(t * 105) * sh

    cv.save()
    cv.translate(jx, jy)
    draw_museum_wall(cv, y_floor=1340)
    draw_marble_floor(cv, y_floor=1340)

    # Rich gallery background details: tall moonlit window left, gilded paintings, wall sconce, overhead track bar
    draw_arched_window(cv, 62, 260, 235, 640, moonlight=0.65)
    draw_framed_painting(cv, 340, 340, 230, 310, kind='landscape', spot_alpha=0.30)
    draw_framed_painting(cv, 800, 340, 225, 310, kind='portrait', spot_alpha=0.30)
    draw_wall_sconce(cv, 685, 510, on=True)
    # Ceiling track light bar
    cv.drawRect(skia.Rect(160, 96, 920, 114), paint(C('#222836')))
    for lx in (280, 540, 790):
        cv.drawRect(skia.Rect(lx - 18, 114, lx + 18, 142), paint(C('#343D52')))
        glow(cv, (lx, 152), 180, '#FFE8BA', 0.28)

    # Pedestal + Hooded Statue 7 on right — head snaps 45° toward guard starting at t=0.95s!
    head_turn = ramp(t, 0.95, 1.55, 0.0, -0.88)
    eye_glow = ramp(t, 1.45, 2.30, 0.0, 0.85)
    draw_statue_pedestal(cv, 760, 1340, w=230, h=205, plaque_text='NO. 07', plaque_glow=eye_glow * 0.5)
    draw_statue_dormant(cv, 760, 1135, s=0.72, head_turn=head_turn, eye_glow=eye_glow, t=t)
    draw_velvet_rope(cv, 575, 955, 1355)

    # Floating bright security tablet readout upper-left above guard (7/6 alert!)
    beep = 1.0 if int(t * 6) % 2 == 0 else 0.55
    cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(68, 540, 316, 668), 16, 16), paint(C('#1A2232', 0.94)))
    cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(68, 540, 316, 668), 16, 16),
                 paint(C('#FF3B30', beep), style='stroke', width=5.0))
    text(cv, 'GALLERY 4 COUNT', 192, 582, 24, '#C8D6EC')
    text(cv, '7 / 6  ALERT', 192, 642, 42, '#FF4238', alpha=0.85 + 0.15 * beep)

    # Night-shift guard on lower-left, straight arms, aiming flashlight STRAIGHT at statue's face!
    mx = ramp(t, 0.0, 3.3, 305, 265)
    my = 1545
    draw_guard_with_flashlight(
        cv, mx, my, s=0.66, tx=760, ty=620, beam_len=660, beam_alpha=0.38,
        head_turn=0.45, brow=0.85, sweat=True,
        look=(0.7, -0.25), mouth='o' if t > 1.1 else 'frown',
        lids=blink(t, [1.8]), rim='#FFE4B0', rim_a=0.35,
    )
    cv.restore()
    draw_gentle_vignette(cv, 0.24)


def shot_02_plaque_and_footprints(cv, t):
    """3.3-8.6s: Brass wall plaque 'NEVER TURN YOUR BACK' -> pan down to marble pedestal + wet footprints on floor."""
    pan_y = ramp(t, 5.65, 6.85, 0.0, -340.0)

    cv.save()
    cv.translate(0, pan_y)
    draw_museum_wall(cv, y_floor=1560, wall_top='#3D4963', wall_bot='#2A3449')
    draw_marble_floor(cv, y_floor=1560, h_floor=660)

    # Detailed museum gallery backdrop: fluted column, framed seascape, sconce
    cv.drawRect(skia.Rect(870, 70, 1010, 1560),
                paint(C('#FFFFFF'), shader=lin((870, 0), (1010, 0), [C('#C8CFD9'), C('#98A3B5'), C('#687386')])))
    for fx in range(890, 1000, 24):
        cv.drawLine(fx, 85, fx, 1545, paint(C('#545E70', 0.55), style='stroke', width=4.0))
    draw_framed_painting(cv, 62, 310, 240, 330, kind='seascape', spot_alpha=0.30)
    draw_wall_sconce(cv, 810, 480, on=True)

    # Ornate brass rule plaque mounted on gallery wall
    px, py, pw, ph = 355, 375, 425, 290
    cv.drawRect(skia.Rect(px + 10, py + 12, px + pw + 10, py + ph + 12), paint(C('#0A0E18', 0.45), blur=10))
    cv.drawRect(skia.Rect(px, py, px + pw, py + ph),
                paint(C('#FFFFFF'), shader=lin((px, py), (px + pw, py + ph), [C('#E5C36B'), C('#B38A34'), C('#8C6720')])))
    cv.drawRect(skia.Rect(px + 14, py + 14, px + pw - 14, py + ph - 14), paint(C('#4D360E'), style='stroke', width=4.0))
    text(cv, 'GALLERY RULE', px + pw * 0.5, py + 72, 34, '#3A2608')
    text(cv, 'NEVER TURN', px + pw * 0.5, py + 158, 62, '#7A1014')
    text(cv, 'YOUR BACK', px + pw * 0.5, py + 232, 66, '#7A1014')

    # Empty marble pedestal on right + wet dark footprints leading OFF it across the marble floor!
    draw_statue_pedestal(cv, 680, 1560, w=230, h=205, plaque_text='---', plaque_glow=0.0)
    for k in range(5):
        fx = 640 - k * 82
        fy = 1610 + (k % 2) * 34 + k * 28
        cv.drawOval(skia.Rect(fx - 26, fy - 13, fx + 26, fy + 13), paint(C('#1E2A3C', 0.85)))
        cv.drawOval(skia.Rect(fx - 22, fy - 9, fx + 22, fy + 9), paint(C('#3B506B', 0.55)))

    # Guard stepping carefully on left, sweeping flashlight from brass plaque straight down to the wet footprints!
    mx = ramp(t, 3.3, 8.6, 220, 290)
    my = 1740
    aim_x = ramp(t, 5.5, 6.75, 565, 520)
    aim_y = ramp(t, 5.5, 6.75, 520, 1665)
    draw_guard_with_flashlight(
        cv, mx, my, s=0.66, tx=aim_x, ty=aim_y, beam_len=640, beam_alpha=0.38,
        head_turn=0.45, brow=0.75, walk=(t * 0.8) % 1.0,
        look=(0.7, ramp(t, 5.5, 6.75, -0.45, 0.55)),
        lids=blink(t, [4.9, 7.3]), mouth='frown', rim='#FFE4B0', rim_a=0.32,
    )
    cv.restore()
    draw_gentle_vignette(cv, 0.24)


def shot_03_hallway_blink(cv, t):
    """8.6-13.9s: Detailed Portrait Hallway! Overhead lights blink off/on; each blink statue teleports closer!"""
    # 3 distinct light blinks: [9.05-9.45], [10.60-11.00], [12.15-12.55]
    dark = any(b <= t < b + 0.38 for b in (9.05, 10.60, 12.15))
    stage = 0
    if t >= 9.43:
        stage = 1
    if t >= 10.98:
        stage = 2
    if t >= 12.53:
        stage = 3

    sh = 14.0 if dark else 0.0
    cv.save()
    cv.translate(math.sin(t * 95) * sh * 0.5, math.cos(t * 110) * sh * 0.5)

    # Perspective Portrait Hallway (clearly lit when lights ON, moonlit-dim when blinking)
    cam = Cam(z=ramp(t, 8.6, 13.9, 0.2, 1.8), eye=1.35, vx=540, vy=860, f=940)
    ceil_c = '#38435A' if not dark else '#1B2232'
    wall_l = '#44526E' if not dark else '#222A3C'
    wall_r = '#39465E' if not dark else '#1C2434'
    flr_c = '#5D667A' if not dark else '#2A3140'

    cv.drawRect(skia.Rect(0, 0, W, H), paint(C('#1E2534')))
    cv.drawPath(quad(cam, [(-2.4, 3.2, 0.2), (2.4, 3.2, 0.2), (2.4, 3.2, 14.0), (-2.4, 3.2, 14.0)]), paint(C(ceil_c)))
    cv.drawPath(quad(cam, [(-2.4, 0.0, 0.2), (2.4, 0.0, 0.2), (2.4, 0.0, 14.0), (-2.4, 0.0, 14.0)]), paint(C(flr_c)))
    cv.drawPath(quad(cam, [(-2.4, 0.0, 0.2), (-2.4, 3.2, 0.2), (-2.4, 3.2, 14.0), (-2.4, 0.0, 14.0)]), paint(C(wall_l)))
    cv.drawPath(quad(cam, [(2.4, 0.0, 0.2), (2.4, 3.2, 0.2), (2.4, 3.2, 14.0), (2.4, 0.0, 14.0)]), paint(C(wall_r)))
    # Wainscoting bands along both perspective walls
    cv.drawPath(quad(cam, [(-2.4, 0.0, 0.2), (-2.4, 1.0, 0.2), (-2.4, 1.0, 14.0), (-2.4, 0.0, 14.0)]),
                paint(C('#4C3426' if not dark else '#261A14')))
    cv.drawPath(quad(cam, [(2.4, 0.0, 0.2), (2.4, 1.0, 0.2), (2.4, 1.0, 14.0), (2.4, 0.0, 14.0)]),
                paint(C('#3F2A1F' if not dark else '#201510')))
    # Crimson museum carpet runner with gold trim down the center
    cv.drawPath(quad(cam, [(-1.05, 0.01, 0.2), (1.05, 0.01, 0.2), (1.05, 0.01, 14.0), (-1.05, 0.01, 14.0)]),
                paint(C('#7A222C' if not dark else '#3C1218')))
    cv.drawPath(quad(cam, [(-0.92, 0.01, 0.2), (0.92, 0.01, 0.2), (0.92, 0.01, 14.0), (-0.92, 0.01, 14.0)]),
                paint(C('#D4AC52' if not dark else '#685428'), style='stroke', width=4.0))

    # Gilded portrait frames & ceiling lamps at depth intervals
    for bz in (3.0, 5.2, 7.6, 10.2):
        if cam.d(bz) > 0.3:
            # Left & right portrait frames
            for side in (-1, 1):
                wx = side * 2.38
                cv.drawPath(quad(cam, [(wx, 1.25, bz - 0.55), (wx, 2.35, bz - 0.55),
                                       (wx, 2.35, bz + 0.55), (wx, 1.25, bz + 0.55)]),
                            paint(C('#C89E44' if not dark else '#5C4A22')))
                cv.drawPath(quad(cam, [(wx, 1.35, bz - 0.45), (wx, 2.25, bz - 0.45),
                                       (wx, 2.25, bz + 0.45), (wx, 1.35, bz + 0.45)]),
                            paint(C('#2D3A4E' if not dark else '#151B26')))
            # Ceiling light fixture + warm glow
            cp = cam.p(0.0, 3.15, bz)
            cv.drawOval(skia.Rect(cp[0] - 42, cp[1] - 10, cp[0] + 42, cp[1] + 10),
                        paint(C('#FFF6D6' if not dark else '#3B4252')))
            if not dark:
                glow(cv, (cp[0], cp[1] + 14), 210, '#FFE4A8', 0.34)

    # Far hallway arch + EXIT sign
    p_ex = cam.p(0.0, 2.75, 13.5)
    draw_exit_sign(cv, p_ex[0], p_ex[1])

    # Statue jumps closer every time lights snap back ON!
    st_z = [10.5, 7.2, 4.7, 3.1][stage]
    sp = cam.p(0.15, 0.0, st_z)
    sc = min(0.95, 1.85 / max(1.2, cam.d(st_z)))
    draw_statue_dormant(cv, sp[0], sp[1], s=sc, head_turn=-0.25 if stage >= 2 else 0.0,
                        eye_glow=0.35 + stage * 0.22, stride=0.45 if stage >= 1 else 0.0, t=t)

    # Guard backing away in lower-left, aiming flashlight STRAIGHT down the hallway at the statue!
    mx = 250 + math.sin(t * 7.0) * 14
    my = 1605
    draw_guard_with_flashlight(
        cv, mx, my, s=0.68, tx=sp[0], ty=sp[1] - 450 * sc,
        beam_len=740, beam_alpha=0.48 if dark else 0.32,
        head_turn=0.35, brow=0.95, sweat=True, walk=(t * 1.1) % 1.0,
        look=(0.55, -0.15), mouth='o' if stage >= 2 else 'frown',
        lids=blink(t, [10.2, 13.0]), rim='#FFE4B0', rim_a=0.35,
    )
    cv.restore()
    draw_gentle_vignette(cv, 0.26)


def shot_04_security_office(cv, t):
    """13.9-19.2s: Bright, detailed Security Office! Glass door locked; guard checks 4 live CCTV monitors."""
    draw_museum_wall(cv, y_floor=1360, wall_top='#3E4B63', wall_bot='#2F3B52', wainscot=False)
    # Office tiled floor
    draw_marble_floor(cv, y_floor=1360, h_floor=600, light_tint='#6E7B8F', dark_tint='#4B5568')

    # Glass security door on left looking out to lit hallway
    cv.drawRect(skia.Rect(68, 300, 345, 1360), paint(C('#2A3346')))
    cv.drawRect(skia.Rect(92, 340, 321, 930),
                paint(C('#FFFFFF'), shader=lin((92, 340), (321, 930), [C('#4C6386'), C('#2F4260')])))
    # Hallway reflection lines through glass
    cv.drawLine(120, 360, 290, 900, paint(C('#B8D6FF', 0.22), style='stroke', width=14.0))
    # Heavy steel lock handle (locked!)
    cv.drawRect(skia.Rect(272, 975, 318, 1025), paint(C('#9BA6B8')))
    cv.drawCircle(295, 1000, 9, paint(C('#38D964')))  # Green LOCKED indicator LED

    # Corkboard with pinned museum floorplan & red notes above desk
    cv.drawRect(skia.Rect(405, 290, 995, 560), paint(C('#8C6342')))
    cv.drawRect(skia.Rect(405, 290, 995, 560), paint(C('#4D3420'), style='stroke', width=10.0))
    # Pinned map & yellow sticky notes
    cv.drawRect(skia.Rect(440, 322, 650, 520), paint(C('#E6E2D5')))
    cv.drawRect(skia.Rect(460, 350, 630, 495), paint(C('#38527A'), style='stroke', width=4.0))
    cv.drawRect(skia.Rect(700, 330, 795, 420), paint(C('#F5DF78')))
    cv.drawRect(skia.Rect(825, 355, 955, 485), paint(C('#ECE8DC')))
    cv.drawLine(550, 410, 745, 375, paint(C('#D92828'), style='stroke', width=3.0))

    # Security Desk + 4 Glowing CCTV Monitors + Warm Brass Desk Lamp + Coffee Mug
    cv.drawRect(skia.Rect(380, 1030, 1040, 1365), paint(C('#5C402E')))
    cv.drawRect(skia.Rect(370, 1015, 1050, 1052), paint(C('#7A563E')))
    # 4 CCTV monitors (2x2 grid)
    cam4_active = t >= 16.70
    labels = ['CAM 1: FOYER', 'CAM 2: ROTUNDA', 'CAM 3: HALLWAY', 'CAM 4: OFFICE']
    for idx, (mx0, my0) in enumerate([(415, 620), (705, 620), (415, 815), (705, 815)]):
        cv.drawRect(skia.Rect(mx0, my0, mx0 + 265, my0 + 175), paint(C('#1E2430')))
        is_c4 = (idx == 3 and cam4_active)
        bg_c = '#2A1C22' if is_c4 else '#1F3448'
        cv.drawRect(skia.Rect(mx0 + 10, my0 + 10, mx0 + 255, my0 + 165), paint(C(bg_c)))
        glow(cv, (mx0 + 132, my0 + 88), 110, '#FF4A42' if is_c4 else '#6EB8FF', 0.26)
        # Mini room perspective lines inside CCTV feed
        cv.drawLine(mx0 + 10, my0 + 165, mx0 + 85, my0 + 95, paint(C('#7FAAD4', 0.35), style='stroke', width=2.0))
        cv.drawLine(mx0 + 255, my0 + 165, mx0 + 180, my0 + 95, paint(C('#7FAAD4', 0.35), style='stroke', width=2.0))
        if is_c4:
            # Tiny statue silhouette appearing in CAM 4!
            draw_statue_dormant(cv, mx0 + 170, my0 + 162, s=0.14, head_turn=-0.4, eye_glow=0.9, t=t)
        text(cv, labels[idx], mx0 + 132, my0 + 36, 20, '#FF685E' if is_c4 else '#B8E0FF')

    # Warm brass desk lamp on right + coffee mug
    cv.drawLine(980, 1015, 995, 920, paint(C('#C89E44'), style='stroke', width=8.0))
    cv.drawPath(poly([(945, 920), (1025, 920), (1005, 885), (965, 885)]), paint(C('#3B7A58')))
    glow(cv, (985, 945), 240, '#FFDF9E', 0.45)
    cv.drawRect(skia.Rect(425, 960, 470, 1015), paint(C('#E6E8EE')))
    cv.drawOval(skia.Rect(462, 972, 484, 1002), paint(C('#E6E8EE'), style='stroke', width=5.0))

    # Guard standing neatly by desk (BOTH arms straight down — NO awkward lifted arm!), speaking M01!
    mo = mouth_open(t, WORDS, 'M01')
    draw_guard_straight(
        cv, 340, 1580, s=0.68,
        head_turn=0.45, brow=0.80, sweat=True,
        look=(0.75, -0.35), mouth='open' if mo > 0.1 else 'frown', mouth_open=mo,
        lids=blink(t, [15.1, 17.9]), rim='#8EC8FF', rim_a=0.38,
    )
    draw_gentle_vignette(cv, 0.22)


def shot_05_cam4_and_spin(cv, t):
    """19.2-25.2s: First half (19.2-22.0s) close-up on CAM 4 monitor showing statue behind your chair;
    Second half (22.0-25.2s) you spin around in the lit office — empty room, stone dust on your shoulder!"""
    if t < 22.0:
        # Close-up of CAM 4 CCTV monitor screen (bright green-blue CRT with crisp office interior!)
        cv.drawRect(skia.Rect(0, 0, W, H), paint(C('#1A202C')))
        cv.drawRect(skia.Rect(58, 250, W - 58, 1480), paint(C('#24384C')))
        # Office interior seen from ceiling CCTV camera
        cv.save()
        cv.clipRect(skia.Rect(58, 250, W - 58, 1480))
        draw_museum_wall(cv, y_floor=1180, wall_top='#38546E', wall_bot='#283E54', wainscot=False)
        draw_marble_floor(cv, y_floor=1180, h_floor=360, light_tint='#62829E', dark_tint='#3F5970')
        # Back of guard seated/standing facing desk
        draw_guard_straight(cv, 370, 1420, s=0.66, view='back', rim='#98D4FF', rim_a=0.4)
        # Hooded Statue standing RIGHT BEHIND HIM!
        draw_statue_dormant(cv, 675, 1340, s=0.84, head_turn=-0.55, eye_glow=ramp(t, 19.4, 21.6, 0.4, 1.0),
                            stride=0.35, t=t)
        # Subtle CRT scanlines
        sp = paint(C('#A8E0FF', 0.08))
        for sy in range(250, 1480, 12):
            cv.drawRect(skia.Rect(58, sy, W - 58, sy + 3), sp)
        cv.restore()
        cv.drawRect(skia.Rect(58, 250, W - 58, 1480), paint(C('#5B7692'), style='stroke', width=12.0))
        text(cv, 'CAM 04 — SECURITY OFFICE', 540, 325, 36, '#A8F0FF')
        text(cv, 'LIVE FEED', 220, 1440, 30, '#FF4238')
        draw_gentle_vignette(cv, 0.22)
    else:
        # 22.0-25.2s: Whip-spin around! Bright office behind you is EMPTY — cold stone dust falls on your shoulder!
        u = (t - 22.0) / 3.2
        draw_museum_wall(cv, y_floor=1360, wall_top='#43516B', wall_bot='#2F3B52', wainscot=True)
        draw_marble_floor(cv, y_floor=1360, h_floor=600, light_tint='#808CA1', dark_tint='#525D70')
        # Background lockers + wall clock + lit overhead fluorescent + corkboard
        for lx in (95, 225, 355):
            cv.drawRect(skia.Rect(lx, 420, lx + 115, 1360), paint(C('#55657D')))
            cv.drawRect(skia.Rect(lx, 420, lx + 115, 1360), paint(C('#2A3444'), style='stroke', width=5.0))
            for vy in (465, 482, 499):
                cv.drawLine(lx + 24, vy, lx + 90, vy, paint(C('#2A3444'), style='stroke', width=4.0))
        # Wall clock showing 02:14
        cv.drawCircle(760, 440, 74, paint(C('#EEF2F8')))
        cv.drawCircle(760, 440, 74, paint(C('#2D3648'), style='stroke', width=10.0))
        cv.drawLine(760, 440, 792, 412, paint(C('#1E2430'), style='stroke', width=7.0))
        cv.drawLine(760, 440, 760, 382, paint(C('#1E2430'), style='stroke', width=5.0))
        draw_wall_sconce(cv, 940, 560, on=True)

        # Guard spun around, both arms straight down (4, 0), looking in shock at grey stone dust on his shoulder!
        draw_guard_straight(
            cv, 540, 1590, s=0.76,
            head_turn=-0.35, brow=0.95, sweat=True,
            look=(-0.65, 0.55), mouth='o', lids=blink(t, [23.4]),
            rim='#FFE4B0', rim_a=0.35,
        )
        # Grey marble dust motes drifting onto his right shoulder!
        for k in range(22):
            dx = 605 + math.sin(k * 2.1 + t * 2.5) * 42
            dy = 930 + ((k * 23 + u * 260) % 190)
            cv.drawCircle(dx, dy, 4.5 + (k % 3), paint(C('#CFD6E3', 0.85)))
        draw_gentle_vignette(cv, 0.22)


def shot_06_rotunda_sprint(cv, t):
    """25.2-31.1s: Main Rotunda! Bright blue moonlight shafts + fluted columns + glass display cases with statue reflection!"""
    u = (t - 25.2) / 5.9
    scroll = u * 720.0

    # Moonlit blue-slate rotunda wall (bright & crisp!)
    draw_museum_wall(cv, y_floor=1350, wall_top='#2F466B', wall_bot='#20314D', wainscot=True)
    draw_marble_floor(cv, y_floor=1350, h_floor=620, light_tint='#7D96B8', dark_tint='#425775')

    # Tall arched moonlit windows scrolling past
    for k in range(3):
        wx = int((110 + k * 520 - scroll * 0.55) % 1560) - 240
        draw_arched_window(cv, wx, 240, 220, 620, moonlight=0.80)

    # Fluted marble columns scrolling past
    for k in range(4):
        cx = int((380 + k * 420 - scroll * 0.72) % 1680) - 200
        cv.drawRect(skia.Rect(cx - 48, 80, cx + 48, 1350),
                    paint(C('#FFFFFF'), shader=lin((cx - 48, 0), (cx + 48, 0), [C('#C8D6E8'), C('#8FA3BE'), C('#5A6D88')])))
        for fx in (-24, 0, 24):
            cv.drawLine(cx + fx, 95, cx + fx, 1340, paint(C('#4A5C76', 0.45), style='stroke', width=4.0))

    # Glass display cases with golden artifacts AND reflection of the statue sprinting beside you!
    for k in range(2):
        gx = int((260 + k * 660 - scroll) % 1320) - 180
        gy = 780
        # Wooden base
        cv.drawRect(skia.Rect(gx, gy + 360, gx + 310, 1350), paint(C('#4D3426')))
        cv.drawRect(skia.Rect(gx + 14, gy + 380, gx + 296, 1330), paint(C('#6E4C38'), style='stroke', width=4.0))
        # Glass vitrine
        cv.drawRect(skia.Rect(gx + 10, gy, gx + 300, gy + 360), paint(C('#8AC4F0', 0.24)))
        # Golden museum crown / chalice inside
        cv.drawPath(poly([(gx + 115, gy + 335), (gx + 195, gy + 335), (gx + 210, gy + 265),
                          (gx + 175, gy + 295), (gx + 155, gy + 245), (gx + 135, gy + 295), (gx + 100, gy + 265)]),
                    paint(C('#E8C258')))
        # REFLECTION OF THE STATUE SPRINTING INSIDE THE GLASS CASE!
        cv.save()
        cv.clipRect(skia.Rect(gx + 10, gy, gx + 300, gy + 360))
        draw_statue_dormant(cv, gx + 155, gy + 480, s=0.42, head_turn=0.5, eye_glow=0.95, stride=0.65, t=t, alpha=0.55)
        cv.drawLine(gx + 30, gy + 15, gx + 125, gy + 345, paint(C('#FFFFFF', 0.25), style='stroke', width=14.0))
        cv.restore()
        cv.drawRect(skia.Rect(gx + 10, gy, gx + 300, gy + 360), paint(C('#CFE6FA', 0.75), style='stroke', width=5.0))

    draw_exit_sign(cv, 890, 290)

    # Guard sprinting right in side profile, aiming flashlight STRAIGHT ahead!
    mx = ramp(t, 25.2, 31.1, 240, 420)
    my = 1560 + abs(math.sin(t * 14.0)) * -18
    draw_guard_with_flashlight(
        cv, mx, my, s=0.68, tx=mx + 560, ty=my - 500, beam_len=640, beam_alpha=0.40,
        view='side', face=1, run=True, walk=(t * 2.2) % 1.0,
        brow=0.95, sweat=True, look=(0.8, -0.1), mouth='o',
        rim='#A8D4FF', rim_a=0.45,
    )
    draw_gentle_vignette(cv, 0.24)


def shot_07_balcony_reveal(cv, t):
    """31.1-38.3s: Big Reveal! Statue drops from upper balcony onto marble floor; stone face splits open & speaks D01!"""
    drop_u = ease(min(1.0, (t - 31.1) / 0.45))
    sh = (1.0 - (t - 31.45) / 0.35) * 28.0 if 31.45 <= t < 31.80 else 0.0
    cv.save()
    cv.translate(math.sin(t * 105) * sh, math.cos(t * 115) * sh)

    draw_museum_wall(cv, y_floor=1360, wall_top='#2E3E5A', wall_bot='#1F2A3E', wainscot=True)
    draw_marble_floor(cv, y_floor=1360, h_floor=600, light_tint='#7B8CA8', dark_tint='#425068')

    # Grand double exit doors with chains in background + balcony railing above
    cv.drawRect(skia.Rect(270, 560, 810, 1360), paint(C('#4D3224')))
    cv.drawRect(skia.Rect(270, 560, 810, 1360), paint(C('#241610'), style='stroke', width=10.0))
    cv.drawLine(540, 560, 540, 1360, paint(C('#241610'), style='stroke', width=8.0))
    # Upper gallery balcony balustrade
    cv.drawRect(skia.Rect(0, 260, W, 310), paint(C('#A5B0C2')))
    for bx in range(40, W, 68):
        cv.drawRect(skia.Rect(bx, 185, bx + 22, 265), paint(C('#8C98AC')))
    cv.drawRect(skia.Rect(0, 165, W, 195), paint(C('#C8D2E2')))
    draw_wall_sconce(cv, 155, 620, on=True)
    draw_wall_sconce(cv, 925, 620, on=True)
    draw_exit_sign(cv, 540, 495)

    # Cracked impact ring on marble floor where statue landed
    if drop_u > 0.85:
        for k in range(6):
            a = k * (math.pi / 3) + 0.3
            cv.drawLine(560, 1380, 560 + math.cos(a) * 185, 1380 + math.sin(a) * 58,
                        paint(C('#1B202C', 0.85), style='stroke', width=5.0))

    # Awakened Statue dropping from balcony (y=740 -> 1390) & speaking D01!
    sy = 740 + drop_u * 650
    mo_d = mouth_open(t, WORDS, 'D01')
    draw_statue_awakened(cv, 575, sy, s=0.92, t=t, mouth_open=mo_d, glow_int=1.15)

    # Guard on lower-left aiming flashlight STRAIGHT up at the awakened statue's split face!
    draw_guard_with_flashlight(
        cv, 215, 1650, s=0.68, tx=575, ty=sy - 690, beam_len=660, beam_alpha=0.40,
        head_turn=0.45, brow=1.0, sweat=True,
        look=(0.75, -0.55), mouth='o', lids=blink(t, [33.2, 36.4]),
        rim='#FF7C42', rim_a=0.48,
    )
    cv.restore()
    draw_gentle_vignette(cv, 0.25)


def shot_08_storage_vent(cv, t):
    """38.3-45.3s: Warm-lit Restoration Storage Room! Guard bolts steel door -> silence -> claws scrape in ceiling vent!"""
    bang_sh = 0.0
    for bt in (40.10, 40.55):
        if bt <= t < bt + 0.25:
            bang_sh = max(bang_sh, (1.0 - (t - bt) / 0.25) * 20.0)
    cv.save()
    cv.translate(math.sin(t * 95) * bang_sh, math.cos(t * 110) * bang_sh)

    # Warm storage plaster wall + concrete floor
    draw_museum_wall(cv, y_floor=1360, wall_top='#4E4A46', wall_bot='#363432', wainscot=False)
    cv.drawRect(skia.Rect(0, 1360, W, H),
                paint(C('#FFFFFF'), shader=lin((0, 1360), (0, H), [C('#5E6066'), C('#3B3D42')])))

    # Hanging warm work-lamp casting bright pool across storage room!
    sway = math.sin(t * 3.0) * 6.0 if t < 41.2 else math.sin(t * 1.4) * 1.5
    cv.save()
    cv.translate(540, 0)
    cv.rotate(sway)
    cv.drawLine(0, 0, 0, 290, paint(C('#2A2C30'), style='stroke', width=6.0))
    cv.drawPath(poly([(-72, 345), (72, 345), (36, 285), (-36, 285)]), paint(C('#3E4A44')))
    cv.drawCircle(0, 352, 22, paint(C('#FFF6D0')))
    glow(cv, (0, 385), 420, '#FFE09E', 0.42)
    cv.restore()

    # Detailed storage props: wooden shipping crates on right, easel with canvas, painting rack
    cv.drawRect(skia.Rect(730, 1020, 1010, 1360), paint(C('#8C6540')))
    cv.drawRect(skia.Rect(730, 1020, 1010, 1360), paint(C('#4D351E'), style='stroke', width=8.0))
    cv.drawLine(730, 1020, 1010, 1360, paint(C('#5C4024'), style='stroke', width=10.0))
    cv.drawLine(1010, 1020, 730, 1360, paint(C('#5C4024'), style='stroke', width=10.0))
    text(cv, 'FRAGILE', 870, 1205, 32, '#3A2410')
    # Stacked smaller crate + propped gold frame
    cv.drawRect(skia.Rect(785, 810, 995, 1020), paint(C('#7A5838')))
    cv.drawRect(skia.Rect(785, 810, 995, 1020), paint(C('#452F1B'), style='stroke', width=7.0))
    draw_framed_painting(cv, 440, 860, 210, 275, kind='landscape', spot_alpha=0.0)

    # Heavy steel door on left with sliding deadbolt
    cv.drawRect(skia.Rect(65, 440, 345, 1360), paint(C('#525E6E')))
    cv.drawRect(skia.Rect(65, 440, 345, 1360), paint(C('#2A323D'), style='stroke', width=10.0))
    bolt_x = ramp(t, 39.20, 39.55, 255, 305)
    cv.drawRect(skia.Rect(245, 920, 330, 970), paint(C('#2D3440')))
    cv.drawRect(skia.Rect(bolt_x, 935, bolt_x + 56, 955), paint(C('#C8D4E4')))

    # Ceiling air-vent grate directly above guard (at t >= 42.8s, glowing red eyes & stone claws grip the vent!)
    vx, vy, vw, vh = 435, 395, 290, 115
    cv.drawRect(skia.Rect(vx, vy, vx + vw, vy + vh), paint(C('#1B1F28')))
    for gy in range(vy + 18, vy + vh, 20):
        cv.drawLine(vx + 8, gy, vx + vw - 8, gy, paint(C('#7C889A'), style='stroke', width=5.0))
    cv.drawRect(skia.Rect(vx, vy, vx + vw, vy + vh), paint(C('#9AA6B8'), style='stroke', width=8.0))
    if t >= 42.8:
        # Glowing eyes peering through vent slats + falling dust!
        eg = ramp(t, 42.8, 44.8, 0.25, 1.0)
        glow(cv, (vx + 115, vy + 55), 42, '#FF4818', 0.85 * eg)
        glow(cv, (vx + 175, vy + 55), 42, '#FF4818', 0.85 * eg)
        cv.drawCircle(vx + 115, vy + 55, 7, paint(C('#FFF4B8', eg)))
        cv.drawCircle(vx + 175, vy + 55, 7, paint(C('#FFF4B8', eg)))
        for k in range(14):
            dx = vx + 30 + (k * 29) % (vw - 60)
            dy = vy + vh + ((t - 42.8) * 320 + k * 45) % 520
            cv.drawCircle(dx, dy, 3.5, paint(C('#CFD6E2', 0.75)))

    # Guard on floor: first looking at bolted door (t < 42.7), then aiming flashlight STRAIGHT UP at ceiling vent!
    aim_x = ramp(t, 42.5, 43.1, 210, 580)
    aim_y = ramp(t, 42.5, 43.1, 920, 450)
    draw_guard_with_flashlight(
        cv, 290, 1600, s=0.68, tx=aim_x, ty=aim_y, beam_len=780, beam_alpha=0.40,
        head_turn=ramp(t, 42.5, 43.1, -0.35, 0.25),
        brow=0.95, sweat=True,
        look=(ramp(t, 42.5, 43.1, -0.5, 0.2), ramp(t, 42.5, 43.1, 0.0, -0.85)),
        mouth='o' if t >= 42.8 else 'frown',
        lids=blink(t, [41.4]), rim='#FFE4B0', rim_a=0.36,
    )
    cv.restore()
    draw_gentle_vignette(cv, 0.24)


def shot_09_jumpscare(cv, t):
    """45.3-47.7s: FULL-SCREEN JUMPSCARE — statue shatters vent grate & glass!"""
    draw_statue_jumpscare(cv, t - 45.3, dur=2.4)


def shot_10_plaque_twist(cv, t):
    """47.7-53.0s: Back in brightly lit Gallery 4! Velvet rope wraps your ankles; Pedestal 7 has YOUR NAME on it!"""
    draw_museum_wall(cv, y_floor=1340, wall_top='#3B4760', wall_bot='#293347')
    draw_marble_floor(cv, y_floor=1340)
    draw_arched_window(cv, 62, 260, 235, 640, moonlight=0.70)
    draw_framed_painting(cv, 340, 340, 230, 310, kind='landscape', spot_alpha=0.30)
    draw_wall_sconce(cv, 685, 510, on=True)

    # Empty Pedestal 7 with glowing freshly carved 'YOU' brass plaque!
    pg = ramp(t, 49.8, 51.6, 0.0, 1.0)
    draw_statue_pedestal(cv, 775, 1340, w=245, h=215, plaque_text='NO. 07: YOU', plaque_glow=pg)

    # Awakened statue looming behind the guard
    draw_statue_awakened(cv, 465, 1370, s=0.78, t=t, mouth_open=0.45, glow_int=0.95)

    # Guard on left, straight arms, frozen in terror as velvet rope coils around his shoes!
    draw_guard_straight(
        cv, 305, 1560, s=0.68,
        head_turn=0.45, brow=1.0, sweat=True,
        look=(0.8, 0.1), mouth='o',
        rim='#FF6A38', rim_a=0.45,
    )
    # Red velvet rope wrapped around guard's ankles
    for ry in (1525, 1545):
        cv.drawArc(skia.Rect(240, ry - 14, 370, ry + 14), 0, 180, False, paint(C('#B51E2C'), style='stroke', width=12.0))
    draw_gentle_vignette(cv, 0.26)


def shot_11_choice_card(cv, t):
    """53.0-56.0s: Fast <3s choice card backdrop with glowing statue & Gallery 4 loop tension."""
    draw_museum_wall(cv, y_floor=1340, wall_top='#3B2630', wall_bot='#24161E')
    draw_marble_floor(cv, y_floor=1340, light_tint='#6E5864', dark_tint='#3B2C35')
    draw_statue_awakened(cv, W * 0.5, 1440, s=1.05, t=t, mouth_open=0.65, glow_int=1.15)
    dim(cv, 0.32, '#1A080A')
    draw_gentle_vignette(cv, 0.30)


def render_frame(fidx):
    t = fidx / FPS
    surf = skia.Surface(W, H)
    cv = surf.getCanvas()
    cv.clear(skia.ColorBLACK)

    if t < 3.3:
        shot_01_gallery_count(cv, t)
    elif t < 8.6:
        shot_02_plaque_and_footprints(cv, t)
    elif t < 13.9:
        shot_03_hallway_blink(cv, t)
    elif t < 19.2:
        shot_04_security_office(cv, t)
    elif t < 25.2:
        shot_05_cam4_and_spin(cv, t)
    elif t < 31.1:
        shot_06_rotunda_sprint(cv, t)
    elif t < 38.3:
        shot_07_balcony_reveal(cv, t)
    elif t < 45.3:
        shot_08_storage_vent(cv, t)
    elif t < 47.7:
        shot_09_jumpscare(cv, t)
    elif t < 53.0:
        shot_10_plaque_twist(cv, t)
    else:
        shot_11_choice_card(cv, t)

    return surf.makeImageSnapshot()


def _worker(args):
    f0, f1, out_dir = args
    for f in range(f0, f1):
        img = render_frame(f)
        img.save(os.path.join(out_dir, f'{f:04d}.jpg'), skia.kJPEG, 92)


def main():
    if '--stills' in sys.argv:
        stills_dir = os.path.join(VIDEO, 'stills')
        os.makedirs(stills_dir, exist_ok=True)
        key_times = [
            ('01_gallery_f0', 0.2),
            ('02_plaque_flash', 4.5),
            ('03_hallway_lit', 11.4),
            ('04_security_office', 17.5),
            ('05_cam4_behind', 20.5),
            ('06_rotunda_sprint', 27.5),
            ('07_balcony_reveal', 35.8),
            ('08_storage_vent', 43.8),
            ('09_jumpscare', 45.9),
            ('10_plaque_twist', 51.2),
        ]
        for name, ts in key_times:
            img = render_frame(int(round(ts * FPS)))
            img.save(os.path.join(stills_dir, f'{name}.jpg'), skia.kJPEG, 92)
        print(f'STILLS_OK ({len(key_times)} stills) -> {stills_dir}')
        return

    t0 = time.time()
    out_dir = os.path.join(VIDEO, 'frames2d', 'ALL')
    os.makedirs(out_dir, exist_ok=True)
    n_proc = min(4, os.cpu_count() or 4)
    chunk = (N_FRAMES + n_proc - 1) // n_proc
    jobs = [(i * chunk, min(N_FRAMES, (i + 1) * chunk), out_dir) for i in range(n_proc)]
    with multiprocessing.Pool(n_proc) as pool:
        pool.map(_worker, jobs)
    print(f'RENDER_OK {N_FRAMES} frames in {time.time() - t0:.1f}s -> {out_dir}')


if __name__ == '__main__':
    main()

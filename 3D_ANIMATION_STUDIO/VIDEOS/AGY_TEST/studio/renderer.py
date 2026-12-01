#!/usr/bin/env python3
"""AGY_TEST 2dEDIT renderer — 12.0 s (360 frames @ 30 fps, 1080x1920) with Skia + Pool(4).

Uses PIPELINE/twod/flat.py + kit.py: flat vector cut-out puppet (flat fill + cel-shadow + rim light),
dark muted elevator cab, painted volumetric light cones, radial glows, low-key vignette, constant motion.
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import skia

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)
STUDIO = os.path.abspath(os.path.join(VIDEO, '..', '..'))
sys.path.insert(0, os.path.join(STUDIO, 'PIPELINE', 'twod'))

from flat import C, H, W, blob, glow, lin, mascot, monster, paint, poly, rad, shade  # noqa: E402
from kit import blink, dim, ease, flicker, keys, mouth_open, ramp, text  # noqa: E402

FPS = 30
DURATION = 12.0
NF = int(round(DURATION * FPS))
OUT = os.path.join(VIDEO, 'frames2d', 'ALL')
TIMING_PATH = os.path.join(VIDEO, 'audio', 'narration', 'timing.json')

WORDS = []
if os.path.exists(TIMING_PATH):
    try:
        WORDS = json.load(open(TIMING_PATH)).get('words', [])
    except Exception:
        WORDS = []


def _rnd(k):
    return (math.sin(k * 12.9898 + 4.1414) * 43758.5453) % 1.0


def _shake(f, f0, dur_f, amp):
    if not (f0 <= f < f0 + dur_f):
        return 0.0, 0.0
    k = 1.0 - (f - f0) / max(1, dur_f)
    return (_rnd(f * 3.7) * 2 - 1) * amp * k, (_rnd(f * 9.1 + 1.3) * 2 - 1) * amp * k


def _sway(t, amp=1.0):
    return (
        amp * (6.0 * math.sin(t * 1.9) + 2.5 * math.sin(t * 4.3)),
        amp * (4.5 * math.sin(t * 2.4 + 0.7)),
        amp * 0.35 * math.sin(t * 1.4),
    )


def _talk_m01(t):
    if WORDS:
        return mouth_open(t, WORDS, {'M01'})
    if 3.30 <= t <= 5.20:
        return 0.35 + 0.55 * abs(math.sin(2 * math.pi * 5.2 * (t - 3.30)))
    return 0.0


def _light_cone(cv, top_l, top_r, bot_l, bot_r, col, alpha):
    """Painted volumetric light cone (additive linear gradient)."""
    if alpha <= 0.005:
        return
    p = poly([top_l, top_r, bot_r, bot_l])
    sh = lin(
        ((top_l[0] + top_r[0]) * 0.5, top_l[1]),
        ((bot_l[0] + bot_r[0]) * 0.5, bot_l[1]),
        [C(col, alpha), C(col, alpha * 0.38), C(col, 0.0)],
        [0.0, 0.5, 1.0],
    )
    cv.drawPath(p, paint(col, shader=sh, blend=skia.BlendMode.kPlus))


def _flashlight_cone(cv, origin, angle_deg, length, spread_deg, col='#D8ECFF', alpha=0.28):
    """Painted flashlight cone originating from the character's hand."""
    if alpha <= 0.005:
        return
    ox, oy = origin
    a1 = math.radians(angle_deg - spread_deg * 0.5)
    a2 = math.radians(angle_deg + spread_deg * 0.5)
    p1 = (ox + math.cos(a1) * length, oy + math.sin(a1) * length)
    p2 = (ox + math.cos(a2) * length, oy + math.sin(a2) * length)
    pm = (ox + math.cos(math.radians(angle_deg)) * length, oy + math.sin(math.radians(angle_deg)) * length)
    p = poly([(ox, oy), p1, p2])
    sh = lin((ox, oy), pm, [C(col, alpha), C(col, alpha * 0.35), C(col, 0.0)], [0.0, 0.45, 1.0])
    cv.drawPath(p, paint(col, shader=sh, blend=skia.BlendMode.kPlus))
    glow(cv, (ox, oy), 55, '#FFF5DC', alpha * 1.4)


def _elevator_cab(cv, t, door_gap=100.0, fluor=1.0, alarm=0.5, floor_txt='13',
                  btn13_lit=True, close_lit=False, hatch_open=0.0, draw_shaft_fn=None):
    """Dark muted one-point perspective elevator interior facing the steel doors."""
    # Base dark metal fill
    cv.drawRect(skia.Rect(0, 0, W, H), paint('#0C0F14'))

    vx0, vx1, vy0, vy1 = 150, 930, 350, 1520

    # --- Elevator shaft behind doors (pitch dark + depth bars)
    cv.drawRect(skia.Rect(vx0, vy0, vx1, vy1), paint('#040508'))
    # Shaft horizontal cable/girder hints
    for gy in (480, 740, 1020, 1300):
        cv.drawRect(skia.Rect(vx0, gy, vx1, gy + 16), paint('#0C1018'))
    cv.drawLine(480, vy0, 480, vy1, paint('#141A24', style='stroke', width=6))
    cv.drawLine(600, vy0, 600, vy1, paint('#11161E', style='stroke', width=4))

    if draw_shaft_fn is not None:
        cv.save()
        cv.clipRect(skia.Rect(vx0, vy0, vx1, vy1))
        draw_shaft_fn(cv)
        cv.restore()

    # --- Sliding steel elevator doors (parting from center cx=540)
    cx = 540.0
    half_gap = max(0.0, door_gap * 0.5)
    dl_r = cx - half_gap
    dr_l = cx + half_gap

    # Left door leaf
    if dl_r > vx0:
        cv.drawRect(skia.Rect(vx0, vy0 + 60, dl_r, vy1),
                    paint('#27303B', shader=lin((vx0, vy0), (vx0, vy1), [C('#343F4D'), C('#1C222B')])))
        cv.drawRect(skia.Rect(dl_r - 12, vy0 + 60, dl_r, vy1), paint('#151A20'))
        # Steel panel seam
        if dl_r - vx0 > 70:
            cv.drawRect(skia.Rect(vx0 + 28, vy0 + 110, dl_r - 28, vy1 - 120),
                        paint(C('#3B4756', 0.45), style='stroke', width=3))
    # Right door leaf
    if dr_l < vx1:
        cv.drawRect(skia.Rect(dr_l, vy0 + 60, vx1, vy1),
                    paint('#27303B', shader=lin((vx1, vy0), (vx1, vy1), [C('#343F4D'), C('#1C222B')])))
        cv.drawRect(skia.Rect(dr_l, vy0 + 60, dr_l + 12, vy1), paint('#151A20'))
        if vx1 - dr_l > 70:
            cv.drawRect(skia.Rect(dr_l + 28, vy0 + 110, vx1 - 28, vy1 - 120),
                        paint(C('#3B4756', 0.45), style='stroke', width=3))

    # Door header frame + digital floor display
    cv.drawRect(skia.Rect(vx0 - 14, vy0 - 12, vx1 + 14, vy0 + 68), paint('#1B212A'))
    cv.drawRect(skia.Rect(450, vy0 - 2, 630, vy0 + 54), paint('#090A0D'))
    cv.drawRect(skia.Rect(450, vy0 - 2, 630, vy0 + 54), paint('#2D3642', style='stroke', width=3))
    text(cv, floor_txt, 540, vy0 + 44, 46, '#FF362E', alpha=0.95)
    glow(cv, (540, vy0 + 26), 110, '#FF362E', 0.35 + 0.15 * alarm)

    # Door jamb pillars
    cv.drawRect(skia.Rect(vx0 - 22, vy0, vx0 + 10, vy1), paint('#1D242E'))
    cv.drawRect(skia.Rect(vx1 - 10, vy0, vx1 + 22, vy1), paint('#1D242E'))

    # --- Side walls (muted brushed steel)
    cv.drawPath(poly([(0, 0), (vx0, vy0), (vx0, vy1), (0, H)]),
                paint('#1B222B', shader=lin((0, 0), (vx0, 0), [C('#10151C'), C('#27303B')])))
    cv.drawPath(poly([(W, 0), (vx1, vy0), (vx1, vy1), (W, H)]),
                paint('#1E2530', shader=lin((W, 0), (vx1, 0), [C('#12171F'), C('#2C3643')])))

    # --- Ceiling + fluorescent light panel + optional open hatch
    cv.drawPath(poly([(0, 0), (W, 0), (vx1, vy0), (vx0, vy0)]), paint('#10141B'))
    if hatch_open > 0.01:
        # Dark void ceiling hatch opening
        hx0, hx1 = 360, 720
        hy0, hy1 = 180, 325
        cv.drawPath(poly([(hx0, hy0), (hx1, hy0), (hx1 - 24, hy1), (hx0 + 24, hy1)]), paint('#030406'))
        # Tilted hatch lid hanging down
        drop = 75 * hatch_open
        cv.drawPath(poly([(hx0, hy0), (hx1, hy0), (hx1 - 10, hy0 + drop), (hx0 + 10, hy0 + drop)]), paint('#1E2630'))
    else:
        fl_col = '#CFE2FF' if fluor > 0.4 else '#2F3B4D'
        cv.drawPath(poly([(340, 145), (740, 145), (695, 290), (385, 290)]), paint(fl_col))
        if fluor > 0.2:
            glow(cv, (540, 220), 420, '#9FC3FF', 0.30 * fluor)

    # --- Floor (scuffed muted vinyl/metal)
    cv.drawPath(poly([(0, H), (vx0, vy1), (vx1, vy1), (W, H)]),
                paint('#1D1B1A', shader=lin((0, vy1), (0, H), [C('#191716'), C('#292421')])))
    # Metal door track sill
    cv.drawRect(skia.Rect(vx0, vy1 - 6, vx1, vy1 + 14), paint('#434E5B'))

    # --- Side handrails
    cv.drawPath(poly([(0, 1185), (vx0, 1065), (vx0, 1084), (0, 1212)]), paint('#5D6875'))
    cv.drawPath(poly([(vx1, 1065), (W, 1185), (W, 1212), (vx1, 1084)]), paint('#5D6875'))

    # --- Right-wall elevator button panel
    cv.drawPath(poly([(952, 745), (1048, 718), (1048, 1045), (952, 1025)]), paint('#2D3540'))
    cv.drawPath(poly([(952, 745), (1048, 718), (1048, 1045), (952, 1025)]), paint('#4A5564', style='stroke', width=3))
    btns = [
        (1000, 775, '#FF3B2F' if btn13_lit else '#646C77', btn13_lit),  # Floor 13 / Alarm
        (980, 840, '#B9C0CA', False),
        (1020, 840, '#B9C0CA', False),
        (980, 900, '#B9C0CA', False),
        (1020, 900, '#FFB547' if close_lit else '#9EA6B2', close_lit),  # CLOSE button
        (1000, 968, '#FF3B2F', True),  # STOP/CALL
    ]
    for bx, by, bcol, is_lit in btns:
        cv.drawCircle(bx, by, 14, paint(bcol))
        if is_lit:
            glow(cv, (bx, by), 65, bcol, 0.55 if bcol == '#FF3B2F' else 0.40)

    # --- Painted overhead volumetric light cone (cool fluorescent)
    if fluor > 0.08:
        _light_cone(cv, (375, 290), (705, 290), (120, 1780), (960, 1780), '#9FC3FF', 0.20 * fluor)
    # --- Emergency crimson top glow
    if alarm > 0.05:
        glow(cv, (540, 120), 820, '#E8242C', 0.22 * alarm)


def _claw_on_door(cv, x, y, grip=1.0, side=1):
    """Long dark clawed hand emerging from the shaft gap and curling around the steel door edge.
    side=+1 -> left door edge (arm comes from right/+x gap, fingers wrap left/-x onto door face).
    side=-1 -> right door edge (arm comes from left/-x gap, fingers wrap right/+x onto door face).
    """
    cv.save()
    cv.translate(x, y)
    cv.scale(side, 1.0)
    # Dark wrist emerging from the gap (+x is inside the dark shaft gap)
    cv.drawPath(poly([(55, 16), (12, 4), (-2, 0)], closed=False), paint('#06070A', style='stroke', width=28))
    # Palm pressing the door edge
    cv.drawOval(skia.Rect(-22, -26, 16, 28), paint('#08090E'))
    # Four too-long fingers wrapping onto the front face of the steel door (-x direction)
    for k in range(4):
        fy = -24 + k * 16
        curl = 18 + 10 * grip
        cv.drawPath(
            poly([(-8, fy), (-28 - k * 2, fy - 4), (-44 - curl, fy + 5)], closed=False),
            paint('#090A0F', style='stroke', width=10),
        )
        cv.drawCircle(-26 - k * 2, fy - 3, 3.5, paint(C('#9FC3FF', 0.40)))
    cv.restore()


def _elevator_back_wall(cv, t, alarm=0.8, hatch_open=1.0):
    """Reverse angle inside cab: looking toward the back steel wall & open ceiling hatch."""
    cv.drawRect(skia.Rect(0, 0, W, H), paint('#090B0F'))
    vx0, vx1, vy0, vy1 = 130, 950, 320, 1580
    # Back brushed steel wall
    cv.drawRect(skia.Rect(vx0, vy0, vx1, vy1),
                paint('#242B34', shader=lin((0, vy0), (0, vy1), [C('#2E3642'), C('#141920')])))
    for i in range(3):
        px = vx0 + 26 + i * ((vx1 - vx0 - 52) / 3)
        pw = (vx1 - vx0 - 52) / 3 - 14
        cv.drawRect(skia.Rect(px, vy0 + 40, px + pw, vy1 - 150),
                    paint('#28313D', shader=lin((px, 0), (px + pw, 0), [C('#303A47'), C('#1F2630')])))
    # Side walls
    cv.drawPath(poly([(0, 0), (vx0, vy0), (vx0, vy1), (0, H)]), paint('#131820'))
    cv.drawPath(poly([(W, 0), (vx1, vy0), (vx1, vy1), (W, H)]), paint('#161C25'))
    # Ceiling with open black hatch right behind mascot
    cv.drawPath(poly([(0, 0), (W, 0), (vx1, vy0), (vx0, vy0)]), paint('#0B0E14'))
    cv.drawPath(poly([(330, 150), (750, 150), (700, 305), (380, 305)]), paint('#020204'))
    # Floor + handrail
    cv.drawPath(poly([(0, H), (vx0, vy1), (vx1, vy1), (W, H)]), paint('#191615'))
    cv.drawRect(skia.Rect(vx0, 1080, vx1, 1102), paint('#5A6472'))
    # Crimson emergency light cone from top
    pulse = 0.65 + 0.35 * math.sin(t * 9.0)
    _light_cone(cv, (360, 290), (720, 290), (80, 1820), (1000, 1820), '#E81F28', 0.26 * alarm * pulse)
    glow(cv, (540, 220), 650, '#FF2A32', 0.25 * alarm * pulse)


def _draw_shot1(cv, f, t):
    """0.0-3.2s: HOOK (Frame 0 in danger!). Doors pried open with monster peering in & claws on edges; mascot backs away."""
    fl = flicker(t, seed=11, rate=10.0, low=0.28)
    alarm = 0.55 + 0.45 * math.sin(t * 7.5)
    door_gap = ramp(t, 0.0, 3.2, 165.0, 245.0) + 6.0 * math.sin(t * 22.0)

    # Camera: Frame 0 impact shake + steady push-in + handheld sway
    sh = _shake(f, 0, 12, 24.0)
    sw = _sway(t, 1.0)
    zoom = ramp(t, 0.0, 3.2, 1.0, 1.12)
    cv.save()
    cv.translate(540 + sh[0] + sw[0], 960 + sh[1] + sw[1])
    cv.rotate(sw[2])
    cv.scale(zoom, zoom)
    cv.translate(-540, -960)

    def shaft(c):
        # Monster clearly visible inside the pried elevator door gap right from Frame 0
        monster(
            c, 520 + 10 * math.sin(t * 2.5), 2040, s=0.68,
            look=(0.45, 0.15), head_tilt=20.0 + 6 * math.sin(t * 3.1),
            arm=ramp(t, 0.0, 3.2, 0.25, 0.65), eye_glow=1.0, flashlight=False,
            jaw=ramp(t, 1.2, 3.2, 0.10, 0.45), rim='#9FC3FF',
        )

    floor_lbl = '13' if int(t * 5) % 4 != 3 else '12'
    _elevator_cab(cv, t, door_gap=door_gap, fluor=fl, alarm=alarm, floor_txt=floor_lbl, btn13_lit=True, draw_shaft_fn=shaft)

    # Clawed hands wrapping FROM the dark shaft gap around both door edges
    cx_left = 540.0 - door_gap * 0.5
    cx_right = 540.0 + door_gap * 0.5
    _claw_on_door(cv, cx_left, 880 + 8 * math.sin(t * 14.0), grip=0.85 + 0.15 * math.sin(t * 9), side=1)
    _claw_on_door(cv, cx_right, 1020 + 6 * math.cos(t * 12.0), grip=0.9, side=-1)

    # Mascot positioned right-of-center so Frame 0 shows BOTH mascot in danger AND monster peering through the gap
    mx = ramp(t, 0.0, 3.2, 695.0, 745.0)
    my = 1745.0 + 8.0 * math.sin(t * 6.0)
    walk_ph = (t * 0.85) % 1.0
    look_x = keys(t, [(0.0, -0.9), (1.2, -0.8), (1.7, -0.3), (2.3, -0.95), (3.2, -1.0)])
    look_y = keys(t, [(0.0, -0.35), (1.4, -0.8), (2.1, -0.25), (3.2, -0.2)])
    out = mascot(
        cv, mx, my, s=0.86,
        look=(look_x, look_y),
        brow=0.95,
        lids=blink(t, [1.45, 2.75]),
        mouth='o' if t < 0.8 else 'frown',
        head_tilt=-8.0 + 3.0 * math.sin(t * 4.5),
        head_turn=keys(t, [(0.0, -0.55), (1.5, -0.2), (2.4, -0.7), (3.2, -0.75)]),
        body_lean=ramp(t, 0.0, 3.2, 6.0, 12.0),
        arm_l=(32 + 6 * math.sin(t * 8), 42),
        arm_r=(24 + 5 * math.sin(t * 7.5), -20),
        walk=walk_ph,
        sweat=True,
        light_side=-1,
        rim='#9FC3FF',
        rim_a=0.78,
        item='flashlight',
    )
    # Painted flashlight cone aligned with the mascot's flashlight pointing down-left across the floor/doors
    hr = out.get('hand_r')
    hx, hy = (hr.x(), hr.y()) if hr is not None else (mx + 90, my - 500)
    _flashlight_cone(cv, (hx - 8, hy + 95), angle_deg=142.0 + 7.0 * math.sin(t * 5.2), length=720, spread_deg=32, alpha=0.26 * fl)

    cv.restore()
    # Low-key vignette + crisp subtle white-blue impact flash on frame 0 only
    shade(cv, (540, 880), 1180, 0.72)
    if f == 0:
        dim(cv, 0.10, '#9FC3FF')


def _draw_shot2(cv, f, t):
    """3.2-6.2s: ESCALATION. Mascot slams the CLOSE button yelling 'Come on, close!' while doors pry wide open."""
    lt = t - 3.2
    fl = flicker(t, seed=29, rate=14.0, low=0.18)
    alarm = 0.65 + 0.35 * math.sin(t * 11.0)
    door_gap = ramp(lt, 0.0, 3.0, 245.0, 420.0)

    sh = _shake(f, 96, 8, 16.0)
    if 122 <= f < 130 or 152 <= f < 160:
        s2 = _shake(f, 122 if f < 140 else 152, 8, 12.0)
        sh = (sh[0] + s2[0], sh[1] + s2[1])
    sw = _sway(t, 1.3)
    zoom = ramp(lt, 0.0, 3.0, 1.06, 1.18)

    cv.save()
    cv.translate(540 + sh[0] + sw[0], 960 + sh[1] + sw[1])
    cv.rotate(sw[2] * 1.2)
    cv.scale(zoom, zoom)
    cv.translate(-585, -945)

    def shaft(c):
        # Monster stepping closer into the open door frame, leaning forward
        ms = ramp(lt, 0.0, 3.0, 0.72, 0.86)
        monster(
            c, 485 + 14 * math.sin(t * 3.5), 2100, s=ms,
            look=(0.65, 0.15), head_tilt=26.0 + 8 * math.sin(t * 4.2),
            arm=ramp(lt, 0.0, 3.0, 0.50, 0.95), step=(lt * 0.45) % 1.0,
            eye_glow=1.0, flashlight=False, jaw=ramp(lt, 0.4, 3.0, 0.30, 0.75), rim='#9FC3FF',
        )

    close_press = (int(lt * 5.0) % 2 == 0)
    _elevator_cab(
        cv, t, door_gap=door_gap, fluor=fl, alarm=alarm,
        floor_txt='ERR' if int(lt * 6) % 2 == 0 else '13',
        btn13_lit=True, close_lit=close_press, draw_shaft_fn=shaft,
    )

    _claw_on_door(cv, 540.0 - door_gap * 0.5, 890, grip=1.0, side=1)
    _claw_on_door(cv, 540.0 + door_gap * 0.5, 1020, grip=1.0, side=-1)

    # Mascot in side profile clearly framed inside the right third, mashing the CLOSE button
    jab = 22.0 * abs(math.sin(lt * 11.0))
    mo = _talk_m01(t)
    mascot(
        cv, 725.0 + 14.0 * math.sin(lt * 5.5), 1745.0, s=0.90,
        view='side', face=1,
        look=(0.45, -0.15),
        brow=1.0,
        lids=blink(t, [4.6]),
        mouth='open' if mo > 0.1 else 'frown',
        mouth_open=mo,
        head_tilt=-8.0 + 4.0 * math.sin(lt * 9.0),
        body_lean=12.0 + 4.0 * math.sin(lt * 11.0),
        arm_r=(54.0 + jab * 0.55, 28.0),
        arm_l=(26.0, 38.0),
        walk=(lt * 1.1) % 1.0,
        sweat=True,
        rim='#FF4640', rim_a=0.75,
    )

    cv.restore()
    shade(cv, (560, 860), 1120, 0.75)


def _draw_shot3(cv, f, t):
    """6.2-9.2s: REVEAL. Doors slam shut, lights die to crimson, monster drops from ceiling hatch RIGHT BEHIND mascot!"""
    lt = t - 6.2
    sh = _shake(f, 186, 14, 34.0)
    sw = _sway(t, 1.2)
    zoom = ramp(lt, 0.0, 3.0, 1.02, 1.18)

    cv.save()
    cv.translate(540 + sh[0] + sw[0], 960 + sh[1] + sw[1])
    cv.rotate(sw[2])
    cv.scale(zoom, zoom)
    cv.translate(-540, -935)

    _elevator_back_wall(cv, t, alarm=1.0, hatch_open=1.0)

    # Monster descending silently from the ceiling hatch right behind the mascot (head framed cleanly below top HUD)
    m_y = keys(lt, [(0.0, 1780.0), (0.5, 1840.0), (1.8, 2060.0), (3.0, 2140.0)])
    m_jaw = ramp(lt, 0.9, 3.0, 0.05, 0.85)
    monster(
        cv, 510 + 10 * math.sin(t * 2.5), m_y, s=0.80,
        look=(0.15, 0.55), head_tilt=-24.0 + 8 * math.sin(t * 3.2),
        arm=ramp(lt, 0.6, 3.0, 0.2, 0.95), step=None,
        eye_glow=1.0, flashlight=False, jaw=m_jaw, rim='#FF3B36',
    )
    glow(cv, (495, m_y - 1480), 180, '#E8F3FF', 0.25)

    # Mascot in foreground turning around in terror
    turn = keys(lt, [(0.0, -0.55), (0.8, -0.2), (1.5, 0.75), (3.0, 0.9)])
    pupil_k = ramp(lt, 0.9, 2.2, 1.0, 0.42)
    crouch_k = ramp(lt, 1.1, 3.0, 0.0, 0.32)
    mascot(
        cv, 560 + 8 * math.sin(t * 16.0), 1820.0, s=1.02,
        look=(keys(lt, [(0.0, -0.6), (1.3, 0.8), (3.0, 0.9)]), keys(lt, [(0.0, 0.0), (1.4, -0.7), (3.0, -0.85)])),
        brow=1.0,
        lids=blink(t, [7.2]),
        mouth='o',
        head_tilt=keys(lt, [(0.0, -4.0), (1.6, 12.0), (3.0, 16.0)]),
        head_turn=turn,
        body_lean=keys(lt, [(0.0, 0.0), (1.8, -10.0), (3.0, -14.0)]),
        arm_l=(36 + 8 * math.sin(t * 14), 55),
        arm_r=(42 + 8 * math.cos(t * 14), 60),
        crouch=crouch_k,
        pupil=pupil_k,
        sweat=True,
        light_side=1,
        rim='#FF362E', rim_a=0.88,
    )

    cv.restore()
    shade(cv, (540, 820), 1080, 0.80)
    if f < 190:
        dim(cv, 0.65 * (1 - (f - 186) / 4.0), '#FFFFFF')


def _draw_shot4(cv, f, t):
    """9.2-12.0s: TWIST + LOOP. Monster's claw taps '13' from inside; glowing eyes & unhinged jaw lunge at camera."""
    lt = t - 9.2
    strobe = 1.0 if (f % 4 < 2) else 0.35
    sh = _shake(f, 276, 84, ramp(lt, 0.0, 2.8, 10.0, 34.0))
    sw = _sway(t, 1.5)
    zoom = ramp(lt, 0.0, 2.8, 1.04, 1.48)

    cv.save()
    cv.translate(540 + sh[0] + sw[0], 960 + sh[1] + sw[1])
    cv.rotate(sw[2] * 1.8)
    cv.scale(zoom, zoom)
    cv.translate(-540, -900)

    _elevator_back_wall(cv, t, alarm=strobe, hatch_open=1.0)

    # Close-up red button panel glowing '13' on the right edge as monster's claw presses it from inside
    cv.drawRoundRect(skia.Rect(790, 790, 945, 1010), 14, 14, paint('#202630'))
    cv.drawCircle(868, 875, 36, paint('#FF2824'))
    text(cv, '13', 868, 892, 46, '#FFFFFF')
    glow(cv, (868, 875), 175, '#FF2824', 0.85 * strobe)

    # Monster framed so its glowing eyes & wide unhinged jaw dominate upper-center frame (y ~ 480-720)
    ms = ramp(lt, 0.0, 2.6, 0.92, 1.16)
    m_feet_y = 2260.0 + 460.0 * ease(lt / 2.6)
    monster(
        cv, 500 + 14 * math.sin(t * 14), m_feet_y, s=ms,
        look=(0.0, 0.15), head_tilt=12.0 * math.sin(t * 7.5),
        arm=0.85, eye_glow=1.0, flashlight=False,
        jaw=ramp(lt, 0.0, 1.2, 0.65, 1.35), rim='#FF362E',
    )
    # Eyes glow bloom right on monster's face
    glow(cv, (500, m_feet_y - 1880 * ms), 210, '#E8F3FF', 0.32)

    # Clawed arm reaching from monster's right shoulder to the edge of the glowing '13' button (keeping '13' readable)
    tap = ease(min(1.0, lt / 0.55))
    sh_y = m_feet_y - 1680 * ms
    cv.drawPath(
        poly([(500 + 105 * ms, sh_y), (710, 860), (710 + 112 * tap, 860 + 14 * tap)], closed=False),
        paint('#06070A', style='stroke', width=24),
    )

    # Mascot pushed down in bottom-left foreground looking up in terror
    mascot(
        cv, 325 + 10 * math.sin(t * 20), 1960.0, s=0.88,
        look=(0.7, -0.85), brow=1.0, mouth='open', mouth_open=0.9,
        head_tilt=18.0, head_turn=0.55, body_lean=-16.0,
        arm_l=(75, 45), arm_r=(82, 50), pupil=0.35, sweat=True,
        light_side=1, rim='#FF2A26', rim_a=0.95,
    )

    cv.restore()
    shade(cv, (540, 860), 1020, 0.80)

    # Loop transition: red strobe + snap into frame 0 slam
    if f >= NF - 6:
        k = (f - (NF - 6)) / 6.0
        dim(cv, 0.75 * k, '#180204')


def render_frame(f):
    t = f / FPS
    srf = skia.Surface(W, H)
    cv = srf.getCanvas()
    cv.clear(skia.ColorBLACK)
    if t < 3.2:
        _draw_shot1(cv, f, t)
    elif t < 6.2:
        _draw_shot2(cv, f, t)
    elif t < 9.2:
        _draw_shot3(cv, f, t)
    else:
        _draw_shot4(cv, f, t)
    return srf.makeImageSnapshot()


def _worker(f):
    p = os.path.join(OUT, f'{f:04d}.jpg')
    if os.path.exists(p):
        return
    render_frame(f).save(p, skia.kJPEG, 92)


def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    if '--stills' in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index('--stills') + 1].split(',')]
        sd = os.path.join(VIDEO, 'stills')
        os.makedirs(sd, exist_ok=True)
        for tt in ts:
            render_frame(min(NF - 1, int(round(tt * FPS)))).save(os.path.join(sd, f'f_{tt:05.2f}.jpg'), skia.kJPEG, 90)
        print('STILLS_OK', len(ts), f'{time.time() - t0:.2f}s')
        return
    with Pool(4) as pool:
        pool.map(_worker, range(NF), chunksize=10)
    print(f'RENDER_OK {NF} frames in {time.time() - t0:.2f}s')


if __name__ == '__main__':
    main()

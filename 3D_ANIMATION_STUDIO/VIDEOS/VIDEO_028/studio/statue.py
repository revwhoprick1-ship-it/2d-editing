"""Custom 2dEDIT Statue Entity for VIDEO_028 ('The Night-Shift Museum Had One Extra Statue').

Draws the hooded classical marble statue in 3 escalating states:
- draw_statue_dormant: pale marble + carved drapery folds, subtle uncanny tilt, cracks near eyes
- draw_statue_awakened: split marble face, glowing amber-crimson eyes, cracked stone torso & jagged limbs, dust aura
- draw_statue_jumpscare: full-screen shattered marble face + glowing eyes + reaching stone claws!
"""
import math
import skia
from flat import C, H, W, blob, glow, lin, paint, poly, rad


def draw_statue_pedestal(cv, cx, floor_y, w=250, h=220, plaque_text='NO. 07', plaque_glow=0.0):
    """Detailed carved marble museum pedestal with molding and brass plaque."""
    # Shadow on marble floor
    cv.drawOval(skia.Rect(cx - w * 0.72, floor_y - 18, cx + w * 0.72, floor_y + 24),
                paint(C('#0A0E18', 0.45), blur=12))
    # Bottom plinth step
    cv.drawRect(skia.Rect(cx - w * 0.62, floor_y - 36, cx + w * 0.62, floor_y),
                paint(C('#FFFFFF'), shader=lin((cx - w * 0.6, floor_y), (cx + w * 0.6, floor_y),
                                               [C('#B8BDC8'), C('#8C94A4'), C('#626B7C')])))
    # Main pedestal shaft
    shaft = skia.Rect(cx - w * 0.48, floor_y - h + 32, cx + w * 0.48, floor_y - 36)
    cv.drawRect(shaft, paint(C('#FFFFFF'), shader=lin((cx - w * 0.5, floor_y), (cx + w * 0.5, floor_y),
                                                      [C('#CED3DE'), C('#A5AEBE'), C('#727B8E')])))
    # Recessed decorative panel
    cv.drawRect(skia.Rect(cx - w * 0.36, floor_y - h + 52, cx + w * 0.36, floor_y - 54),
                paint(C('#6E778A', 0.65), style='stroke', width=4.0))
    # Top cornice
    cv.drawRect(skia.Rect(cx - w * 0.58, floor_y - h, cx + w * 0.58, floor_y - h + 34),
                paint(C('#FFFFFF'), shader=lin((cx - w * 0.6, floor_y - h), (cx + w * 0.6, floor_y - h),
                                               [C('#DCE1EB'), C('#B2BAC9'), C('#7F899C')])))
    cv.drawRect(skia.Rect(cx - w * 0.58, floor_y - h, cx + w * 0.58, floor_y - h + 34),
                paint(C('#454D5E', 0.7), style='stroke', width=3.0))
    # Brass nameplate
    px0, py0, px1, py1 = cx - 78, floor_y - h * 0.56, cx + 78, floor_y - h * 0.56 + 44
    cv.drawRect(skia.Rect(px0, py0, px1, py1),
                paint(C('#FFFFFF'), shader=lin((px0, py0), (px1, py1), [C('#E5C168'), C('#B88E38'), C('#8A6620')])))
    cv.drawRect(skia.Rect(px0, py0, px1, py1), paint(C('#4E3810'), style='stroke', width=3.0))
    if plaque_glow > 0.05:
        glow(cv, (cx, (py0 + py1) * 0.5), 95, '#FF5238', 0.45 * plaque_glow)
    # Corner rivets
    for rx in (px0 + 8, px1 - 8):
        for ry in (py0 + 8, py1 - 8):
            cv.drawCircle(rx, ry, 2.8, paint(C('#4E3810')))
    if plaque_text:
        from kit import text
        text(cv, plaque_text, cx, py1 - 11, 26, '#2A1D06' if plaque_glow < 0.3 else '#6A0A0E', alpha=0.95)


def draw_statue_dormant(cv, cx, feet_y, s=1.0, head_turn=0.0, eye_glow=0.0, stride=0.0, t=0.0, alpha=1.0):
    """Tall classical hooded marble statue. Feet at (cx, feet_y). head_turn in -1..1."""
    cv.save()
    cv.translate(cx, feet_y)
    cv.scale(s, s)
    if alpha < 0.99:
        cv.saveLayerAlpha(None, int(alpha * 255))

    # Marble shading palette (clearly visible stone with light/shadow planes)
    m_hi = '#D8DDE6'
    m_mid = '#A6B0C2'
    m_sh = '#6C7588'
    m_dk = '#3F4656'

    # Floor contact shadow
    cv.drawOval(skia.Rect(-115, -18, 115, 22), paint(C('#090C14', 0.45), blur=10))

    # Draped stone robe / lower body (slight stride split when moving)
    sw = stride * 45.0
    robe = poly([
        (-86, -460), (86, -460),
        (110 + sw, -210), (124 + sw * 1.2, 0),
        (20, -10), (-20, -10),
        (-124 - sw * 0.6, 0), (-106 - sw * 0.4, -210),
    ])
    cv.drawPath(robe, paint(C('#FFFFFF'), shader=lin((-110, -460), (120, 0), [C(m_hi), C(m_mid), C(m_sh)])))
    # Carved marble drapery folds
    for fx, fbot in ((-52, -16), (-12, -12), (28, -14), (66, -18)):
        cv.drawLine(fx * 0.8, -445, fx + sw * 0.3, fbot, paint(C(m_dk, 0.55), style='stroke', width=6.0))
        cv.drawLine(fx * 0.8 + 6, -445, fx + sw * 0.3 + 6, fbot, paint(C('#EFF3FA', 0.35), style='stroke', width=3.0))
    cv.drawPath(robe, paint(C(m_dk, 0.75), style='stroke', width=4.0))

    # Upper torso & draped mantle
    torso = poly([(-118, -680), (118, -680), (92, -455), (-92, -455)])
    cv.drawPath(torso, paint(C('#FFFFFF'), shader=lin((-115, -680), (115, -455), [C(m_hi), C(m_mid), C(m_sh)])))
    cv.drawPath(torso, paint(C(m_dk, 0.75), style='stroke', width=4.0))

    # Arms folded or slightly reaching when striding
    if stride > 0.15:
        # Reaching forward/down slightly
        cv.drawPath(poly([(-110, -660), (-165, -520), (-135, -390), (-105, -405), (-125, -515), (-82, -640)]),
                    paint(C(m_mid)))
        cv.drawPath(poly([(110, -660), (168, -515), (142, -385), (112, -400), (128, -510), (82, -640)]),
                    paint(C(m_sh)))
    else:
        # Classical folded arms across chest
        cv.drawPath(poly([(-112, -650), (-128, -530), (35, -515), (35, -560), (-82, -568), (-82, -640)]),
                    paint(C(m_hi)))
        cv.drawPath(poly([(112, -650), (128, -525), (-25, -505), (-25, -548), (84, -558), (84, -640)]),
                    paint(C(m_mid)))
        cv.drawLine(-90, -532, 90, -520, paint(C(m_dk, 0.65), style='stroke', width=4.5))

    # Hooded classical head
    cv.save()
    cv.translate(0, -760)
    cv.rotate(head_turn * 10.0)
    # Stone hood outer silhouette
    hood = blob([(-105, 65), (-124, -40), (-92, -135), (0, -172), (92, -135), (124, -40), (105, 65), (0, 86)])
    cv.drawPath(hood, paint(C('#FFFFFF'), shader=lin((-110, -160), (115, 70), [C(m_hi), C(m_mid), C(m_sh)])))
    cv.drawPath(hood, paint(C(m_dk, 0.8), style='stroke', width=4.5))

    # Deep hood shadow recess
    fx = head_turn * 34.0
    recess = blob([(-76 + fx * 0.5, 42), (-86 + fx * 0.5, -36), (-56 + fx * 0.5, -108),
                   (fx * 0.5, -126), (56 + fx * 0.5, -108), (86 + fx * 0.5, -36), (76 + fx * 0.5, 42)])
    cv.drawPath(recess, paint(C('#2A303E')))

    # Carved marble face inside hood
    face = blob([(-58 + fx, 36), (-64 + fx, -30), (-38 + fx, -92), (fx, -106),
                 (38 + fx, -92), (64 + fx, -30), (58 + fx, 36), (fx, 56)])
    cv.drawPath(face, paint(C('#FFFFFF'), shader=lin((-60 + fx, -90), (60 + fx, 40), [C('#CFD6E2'), C('#9AA4B8'), C('#677084')])))
    # Carved nose bridge & stern brow
    cv.drawLine(fx, -44, fx + head_turn * 6, 4, paint(C(m_dk, 0.7), style='stroke', width=4.5))
    cv.drawLine(fx - 26, 26, fx + 26, 26, paint(C(m_dk, 0.75), style='stroke', width=4.0))

    # Hairline marble cracks across forehead/cheek
    cv.drawLine(fx - 18, -96, fx - 4, -56, paint(C('#1E222C', 0.75), style='stroke', width=2.5))
    cv.drawLine(fx - 4, -56, fx + 12, -32, paint(C('#1E222C', 0.7), style='stroke', width=2.0))

    # Hollow carved eyes (glow amber-red when awakened!)
    for side in (-1, 1):
        ex, ey = fx + side * 26, -24
        cv.drawOval(skia.Rect(ex - 14, ey - 9, ex + 14, ey + 9), paint(C('#1B1F29')))
        if eye_glow > 0.05:
            glow(cv, (ex, ey), 32 * eye_glow, '#FF4A20', 0.8 * eye_glow)
            cv.drawCircle(ex, ey, 5.5, paint(C('#FFE694', min(1.0, eye_glow))))
    cv.restore()

    if alpha < 0.99:
        cv.restore()
    cv.restore()


def draw_statue_awakened(cv, cx, feet_y, s=1.0, t=0.0, mouth_open=0.0, glow_int=1.0):
    """Full awakened marble-and-shadow horror: cracked open face, glowing golden-red furnace cracks, 4 long stone limbs."""
    cv.save()
    cv.translate(cx, feet_y)
    cv.scale(s, s)

    breathe = math.sin(t * 5.2) * 10.0

    # Ambient golden-crimson aura behind cracked statue
    glow(cv, (0, -560), 340, '#FF4218', 0.32 * glow_int)

    # Shattered marble shards floating slightly around it
    for k in range(8):
        ang = t * 1.4 + k * 0.785
        rx = math.cos(ang) * (175 + (k % 3) * 35)
        ry = -540 + math.sin(ang * 1.2) * 190
        shard = poly([(rx, ry - 18), (rx + 14, ry + 4), (rx - 4, ry + 20), (rx - 14, ry - 2)])
        cv.drawPath(shard, paint(C('#BCC4D4' if k % 2 == 0 else '#828C9E', 0.85)))

    # Tall jagged legs + tattered marble cloak
    cloak = poly([
        (-130, -680), (130, -680), (175, -180), (120, 0),
        (55, -80), (0, 0), (-55, -80), (-120, 0), (-175, -180),
    ])
    cv.drawPath(cloak, paint(C('#FFFFFF'), shader=lin((-150, -680), (150, 0), [C('#9EA8BA'), C('#626C7E'), C('#2E3442')])))
    cv.drawPath(cloak, paint(C('#1B202C'), style='stroke', width=5.0))

    # Glowing magma/amber fissure down torso
    fissure = poly([(-14, -640), (18, -560), (-10, -470), (22, -370), (0, -280),
                    (-22, -370), (4, -470), (-26, -560)])
    glow(cv, (0, -480), 140, '#FF5A1A', 0.55 * glow_int)
    cv.drawPath(fissure, paint(C('#FF7B24')))
    cv.drawPath(fissure, paint(C('#FFF0A8'), style='stroke', width=4.0))

    # Long reaching marble arms with sharp stone claws
    for side in (-1, 1):
        sw = math.sin(t * 4.5 + side) * 24.0
        sh_x, sh_y = side * 124, -650 + breathe * 0.5
        el_x, el_y = side * 240, -520 + sw
        hd_x, hd_y = side * 270, -330 + sw * 1.2
        cv.drawLine(sh_x, sh_y, el_x, el_y, paint(C('#8C96AA'), style='stroke', width=34.0))
        cv.drawLine(el_x, el_y, hd_x, hd_y, paint(C('#A5B0C4'), style='stroke', width=26.0))
        cv.drawLine(sh_x, sh_y, el_x, el_y, paint(C('#282E3B'), style='stroke', width=4.0))
        # 3 stone claws
        for ck in (-1, 0, 1):
            cv.drawLine(hd_x, hd_y, hd_x + side * 24 + ck * 22, hd_y + 72,
                        paint(C('#D2D8E4'), style='stroke', width=8.0))

    # Split marble head with glowing interior
    cv.save()
    cv.translate(0, -780 + breathe)
    hood = blob([(-125, 70), (-145, -50), (-105, -165), (0, -210), (105, -165), (145, -50), (125, 70)])
    cv.drawPath(hood, paint(C('#FFFFFF'), shader=lin((-130, -190), (130, 70), [C('#CBD2DF'), C('#8B95A8'), C('#4B5364')])))
    cv.drawPath(hood, paint(C('#1E232E'), style='stroke', width=5.0))

    # Dark glowing cavity inside split face
    cv.drawOval(skia.Rect(-88, -130, 88, 66), paint(C('#1A0908')))
    glow(cv, (0, -30), 115, '#FF4818', 0.65 * glow_int)

    # Split marble mask halves pulled apart
    gap = 12.0 + mouth_open * 16.0
    left_half = poly([(-86, -110), (-gap, -125), (-gap + 8, -20), (-gap - 6, 55), (-78, 38)])
    right_half = poly([(86, -110), (gap, -125), (gap - 8, -20), (gap + 6, 55), (78, 38)])
    cv.drawPath(left_half, paint(C('#D4DAE6')))
    cv.drawPath(right_half, paint(C('#A4AEBF')))
    cv.drawPath(left_half, paint(C('#2A2F3D'), style='stroke', width=4.0))
    cv.drawPath(right_half, paint(C('#2A2F3D'), style='stroke', width=4.0))

    # 4 glowing amber-red eyes (2 primary + 2 smaller crack eyes)
    for ex, ey, er in ((-42, -42, 18), (42, -42, 18), (-24, -76, 9), (24, -76, 9)):
        glow(cv, (ex, ey), er * 3.2, '#FF4418', 0.85 * glow_int)
        cv.drawOval(skia.Rect(ex - er, ey - er * 0.6, ex + er, ey + er * 0.6), paint(C('#FF5C1E')))
        cv.drawCircle(ex, ey, er * 0.42, paint(C('#FFF6C8')))

    # Jagged stone jaw / glowing mouth
    mo = 22.0 + mouth_open * 48.0
    cv.drawOval(skia.Rect(-48, 10, 48, 28 + mo), paint(C('#FF5418', 0.85)))
    cv.drawOval(skia.Rect(-38, 14, 38, 22 + mo * 0.85), paint(C('#200806')))
    # Stone teeth
    for tx in range(-32, 36, 16):
        cv.drawPath(poly([(tx - 5, 12), (tx, 26 + mo * 0.2), (tx + 5, 12)]), paint(C('#E2E6F0')))
        cv.drawPath(poly([(tx - 5, 24 + mo), (tx, 10 + mo * 0.8), (tx + 5, 24 + mo)]), paint(C('#C8D0DF')))
    cv.restore()
    cv.restore()


def draw_statue_jumpscare(cv, t_local, dur=2.2):
    """Full-screen high-impact marble statue lunging out of the vent + shattering glass!"""
    u = max(0.0, min(1.0, t_local / dur))
    shake = (1.0 - u * 0.45) * 42.0
    jx = math.sin(t_local * 135.0) * shake
    jy = math.cos(t_local * 155.0) * shake
    zoom = 1.05 + u * 0.48

    # High-contrast crimson-amber flash backdrop
    bg = '#5E1610' if int(t_local * 24) % 2 == 0 else '#1C0A0C'
    cv.drawRect(skia.Rect(0, 0, W, H), paint(C(bg)))
    glow(cv, (W * 0.5, H * 0.45), 680, '#FF5420', 0.65)

    # Radial motion speed lines
    sp = paint(C('#FFE0B8', 0.35), style='stroke', width=5.0)
    for k in range(28):
        a = k * (2 * math.pi / 28) + t_local * 1.2
        cv.drawLine(W * 0.5 + math.cos(a) * 240, H * 0.45 + math.sin(a) * 240,
                    W * 0.5 + math.cos(a) * 1100, H * 0.45 + math.sin(a) * 1100, sp)

    cv.save()
    cv.translate(W * 0.5 + jx, H * 0.5 + jy)
    cv.scale(zoom, zoom)
    draw_statue_awakened(cv, 0, 680, s=1.35, t=t_local * 2.5, mouth_open=1.0, glow_int=1.4)
    cv.restore()

    # Flying shattered glass shards across foreground
    for k in range(18):
        ang = k * 0.35 + 0.2
        dist = 140 + u * 920 * (0.6 + (k % 4) * 0.15)
        sx = W * 0.5 + math.cos(ang) * dist
        sy = H * 0.45 + math.sin(ang) * dist
        sh = poly([(sx, sy - 30), (sx + 24, sy + 12), (sx - 18, sy + 26)])
        cv.drawPath(sh, paint(C('#D8ECFF', 0.55)))
        cv.drawPath(sh, paint(C('#FFFFFF', 0.8), style='stroke', width=2.5))

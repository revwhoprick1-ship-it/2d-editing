"""Complex, highly detailed demonic entity + multi-layered aura + extreme jump-scare renderer for VIDEO_027 (Skia 2dEDIT)."""
import math
import os
import sys

import skia

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(STUDIO, 'PIPELINE', 'twod'))
from flat import C, H, W, blob, glow, lin, paint, poly, rad  # noqa: E402


def _rot_pt(cx, cy, dx, dy, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)


def draw_demon_aura(cv, cx, cy, s, t, intensity=1.0):
    """Multi-layered demonic aura: pulsing crimson/violet energy, rotating occult sigil rings, shadow-flame wisps, embers."""
    if intensity <= 0.01:
        return
    pulse = 0.86 + 0.14 * math.sin(t * 5.2) + 0.07 * math.sin(t * 13.0)
    a = min(1.3, intensity * pulse)

    # 1. Outer violet-black void halo & inner crimson furnace bloom
    glow(cv, (cx, cy - 40 * s), 520 * s * (0.95 + 0.06 * pulse), '#2A0416', min(0.75, 0.55 * a))
    glow(cv, (cx, cy - 60 * s), 340 * s * pulse, '#8A0818', min(0.70, 0.45 * a))
    glow(cv, (cx, cy - 85 * s), 190 * s * pulse, '#E01E28', min(0.55, 0.34 * a))

    # 2. Rotating Occult Sigil Ring behind the demon's shoulders/horns
    cv.save()
    cv.translate(cx, cy - 125 * s)
    r1 = 215 * s
    r2 = 178 * s
    # Outer ring rotating clockwise
    cv.save()
    cv.rotate(math.degrees(t * 0.35))
    cv.drawCircle(0, 0, r1, paint(C('#D91E2A', min(0.65, 0.42 * a)), style='stroke', width=3.5 * s, blur=1.5 * s))
    cv.drawCircle(0, 0, r1 - 14 * s, paint(C('#FF3840', min(0.50, 0.28 * a)), style='stroke', width=1.8 * s))
    # 8-pointed arcane star inside ring
    for off in (0.0, math.pi / 4):
        pts = [(r2 * math.cos(off + k * math.pi / 2), r2 * math.sin(off + k * math.pi / 2)) for k in range(4)]
        cv.drawPath(poly(pts), paint(C('#CC1824', min(0.55, 0.34 * a)), style='stroke', width=2.4 * s))
    # 12 angular rune notches around perimeter
    for k in range(12):
        ang = k * math.pi / 6
        p0 = (r1 * 0.88 * math.cos(ang), r1 * 0.88 * math.sin(ang))
        p1 = (r1 * 1.07 * math.cos(ang), r1 * 1.07 * math.sin(ang))
        cv.drawLine(p0[0], p0[1], p1[0], p1[1], paint(C('#FF4448', min(0.70, 0.48 * a)), style='stroke', width=3.0 * s))
    cv.restore()

    # Counter-rotating inner broken sigil arcs
    cv.save()
    cv.rotate(math.degrees(-t * 0.55))
    for k in range(6):
        start_d = k * 60 + 8
        cv.drawArc(skia.Rect(-135 * s, -135 * s, 135 * s, 135 * s), start_d, 36, False,
                   paint(C('#FF2A32', min(0.60, 0.36 * a)), style='stroke', width=2.8 * s))
    cv.restore()
    cv.restore()

    # 3. Writhing shadow-flame aura tendrils rising around body
    for k in range(10):
        side = -1 if k % 2 == 0 else 1
        idx = k // 2
        bx = cx + side * (55 + idx * 36) * s
        by = cy + (130 - idx * 38) * s
        w_h = (130 + (k * 31 % 90)) * s * (0.85 + 0.2 * math.sin(t * 4.5 + k))
        sway1 = math.sin(t * 3.8 + k * 1.3) * 28 * s
        sway2 = math.cos(t * 4.9 + k * 0.9) * 34 * s
        p = skia.Path()
        p.moveTo(bx - 16 * s, by)
        p.quadTo(bx - 22 * s + sway1, by - w_h * 0.5, bx + sway2, by - w_h)
        p.quadTo(bx + 18 * s + sway1, by - w_h * 0.5, bx + 16 * s, by)
        p.close()
        cv.drawPath(p, paint(C('#12040C', min(0.75, 0.58 * a)), blur=4.0 * s))
        cv.drawPath(p, paint(C('#C81624', min(0.55, 0.36 * a)), style='stroke', width=2.2 * s, blur=1.5 * s))

    # 4. Rising glowing hellfire embers
    for k in range(22):
        seed = k * 1.713
        prog = (t * (0.35 + (k % 5) * 0.08) + (k * 0.137)) % 1.0
        ex = cx + math.sin(seed * 3.7 + prog * 5.0) * (160 + (k % 4) * 45) * s
        ey = cy + 190 * s - prog * 540 * s
        er = (2.2 + (k % 4) * 1.2) * s * (1.0 - prog * 0.6)
        ea = math.sin(prog * math.pi) * min(1.0, a)
        col = '#FF6A38' if k % 3 == 0 else ('#FF2830' if k % 3 == 1 else '#FFD078')
        cv.drawCircle(ex, ey, er * 2.2, paint(C('#D01820', 0.35 * ea), blur=4.0 * s))
        cv.drawCircle(ex, ey, er, paint(C(col, 0.90 * ea)))


def _clawed_arm(cv, pts, s, t, rim='#FF3238', secondary=False):
    """Multi-jointed gaunt demonic arm with bony elbow ridge, tendon lines, and 4 razor obsidian talons."""
    w0 = (17 if not secondary else 11) * s
    w1 = (12 if not secondary else 8) * s
    # Upper arm & forearm silhouettes
    for (ax, ay), (bx, by), w in [(pts[0], pts[1], w0), (pts[1], pts[2], w1)]:
        ang = math.atan2(by - ay, bx - ax)
        nx, ny = -math.sin(ang), math.cos(ang)
        seg = poly([
            (ax + nx * w, ay + ny * w),
            (bx + nx * w * 0.72, by + ny * w * 0.72),
            (bx - nx * w * 0.72, by - ny * w * 0.72),
            (ax - nx * w, ay - ny * w),
        ])
        cv.drawPath(seg, paint(C('#141118')))
        # Cel highlight & crimson rim edge
        cv.drawLine(ax + nx * w * 0.7, ay + ny * w * 0.7, bx + nx * w * 0.55, by + ny * w * 0.55,
                    paint(C(rim, 0.55), style='stroke', width=2.4 * s))
        # Exposed pale bone ridge along center
        cv.drawLine(ax, ay, bx, by, paint(C('#3B3442', 0.8), style='stroke', width=3.0 * s))

    # Spiked elbow spur
    ex, ey = pts[1]
    ang_e = math.atan2(pts[1][1] - pts[0][1], pts[1][0] - pts[0][0]) - 0.6
    spur = poly([
        (ex - 6 * s, ey - 6 * s),
        (ex + math.cos(ang_e) * 28 * s, ey + math.sin(ang_e) * 28 * s),
        (ex + 6 * s, ey + 6 * s),
    ])
    cv.drawPath(spur, paint(C('#2A222E')))

    # Gaunt palm + 4 curved razor talons
    hx, hy = pts[2]
    dir_a = math.atan2(pts[2][1] - pts[1][1], pts[2][0] - pts[1][0])
    cv.drawCircle(hx, hy, (13 if not secondary else 9) * s, paint(C('#1A1520')))
    spreads = (-0.52, -0.18, 0.16, 0.50)
    lengths = (46, 58, 54, 42) if not secondary else (34, 42, 38, 30)
    for idx, (sp, ln) in enumerate(zip(spreads, lengths)):
        a1 = dir_a + sp + 0.08 * math.sin(t * 4.0 + idx)
        a2 = a1 + (0.28 if sp >= 0 else -0.22)
        mx = hx + math.cos(a1) * ln * 0.55 * s
        my = hy + math.sin(a1) * ln * 0.55 * s
        tx = mx + math.cos(a2) * ln * 0.55 * s
        ty = my + math.sin(a2) * ln * 0.55 * s
        p = skia.Path()
        nx, ny = -math.sin(a1) * 4.2 * s, math.cos(a1) * 4.2 * s
        p.moveTo(hx + nx, hy + ny)
        p.quadTo(mx + nx * 0.6, my + ny * 0.6, tx, ty)
        p.quadTo(mx - nx * 0.6, my - ny * 0.6, hx - nx, hy - ny)
        p.close()
        cv.drawPath(p, paint(C('#0D0A10')))
        cv.drawPath(p, paint(C('#FF3840', 0.65), style='stroke', width=1.6 * s))


def draw_demon_head(cv, hx, hy, s, t, jaw=0.0, head_tilt=0.0, look=(0.0, 0.0), eye_flare=1.0, detail_close=False):
    """Hyper-detailed demonic skull-head: multi-branch obsidian antlers, orbiting broken halo, 6 slit eyes, unhinging fanged jaw."""
    cv.save()
    cv.translate(hx, hy)
    cv.rotate(head_tilt)

    # 1. Orbiting Shattered Halo behind horns
    for k in range(5):
        ang = -math.pi * 0.85 + k * (math.pi * 0.425) + 0.08 * math.sin(t * 2.2 + k)
        rad_h = (138 + 10 * math.sin(t * 3.1 + k * 1.4)) * s
        sx = math.cos(ang) * rad_h
        sy = math.sin(ang) * rad_h * 0.65 - 75 * s
        sh = poly([
            (sx - 16 * s, sy - 4 * s),
            (sx + 2 * s, sy - 12 * s),
            (sx + 18 * s, sy + 2 * s),
            (sx - 4 * s, sy + 9 * s),
        ])
        cv.drawPath(sh, paint(C('#1A0C14')))
        cv.drawPath(sh, paint(C('#FF2A32', 0.85), style='stroke', width=2.2 * s))

    # 2. Massive Multi-Branching Obsidian Antler-Horns (left & right)
    for side in (-1, 1):
        # Main sweeping curved horn
        hp = skia.Path()
        hp.moveTo(side * 34 * s, -42 * s)
        hp.cubicTo(side * 95 * s, -72 * s, side * 145 * s, -155 * s, side * 112 * s, -228 * s)
        hp.cubicTo(side * 118 * s, -162 * s, side * 78 * s, -98 * s, side * 18 * s, -62 * s)
        hp.close()
        cv.drawPath(hp, paint(C('#120E16')))
        cv.drawPath(hp, paint(C('#48384A', 0.85), style='stroke', width=2.4 * s))

        # Secondary outer jagged tine
        t1 = poly([
            (side * 86 * s, -108 * s),
            (side * 168 * s, -142 * s),
            (side * 145 * s, -105 * s),
            (side * 92 * s, -88 * s),
        ])
        cv.drawPath(t1, paint(C('#16101C')))
        cv.drawPath(t1, paint(C('#CC222C', 0.70), style='stroke', width=1.8 * s))

        # Inner crown spike
        t2 = poly([
            (side * 42 * s, -60 * s),
            (side * 68 * s, -148 * s),
            (side * 52 * s, -102 * s),
            (side * 24 * s, -66 * s),
        ])
        cv.drawPath(t2, paint(C('#1C1622')))
        cv.drawPath(t2, paint(C('#FF3840', 0.55), style='stroke', width=1.6 * s))

        # Glowing magma crack veins along main horn
        cv.drawLine(side * 44 * s, -58 * s, side * 98 * s, -125 * s,
                    paint(C('#FF262E', 0.75 * eye_flare), style='stroke', width=2.0 * s, blur=1.2 * s))

    # 3. Articulated Lower Jaw + Blazing Throat Cavity + Double Needle Fangs
    jaw_drop = jaw * 58 * s
    if jaw > 0.04:
        # Blazing crimson inner throat void
        throat = poly([
            (-42 * s, 14 * s),
            (42 * s, 14 * s),
            (36 * s, 44 * s + jaw_drop),
            (0, 56 * s + jaw_drop),
            (-36 * s, 44 * s + jaw_drop),
        ])
        cv.drawPath(throat, paint(C('#FFFFFF'), shader=rad((0, 28 * s + jaw_drop * 0.4), 65 * s,
                                             [C('#FF4428', 0.95), C('#6E0610', 0.98), C('#0A0206', 1.0)])))
        # Stretched flesh/ichor tendons at jaw corners
        for side in (-1, 1):
            for k in range(3):
                ox = side * (34 - k * 5) * s
                cv.drawLine(ox, 16 * s, ox * 0.88, 38 * s + jaw_drop,
                            paint(C('#1B070C', 0.9), style='stroke', width=(3.2 - k * 0.6) * s))
        # Lower jaw bone
        lj = poly([
            (-44 * s, 26 * s + jaw_drop * 0.65),
            (-34 * s, 54 * s + jaw_drop),
            (0, 68 * s + jaw_drop),
            (34 * s, 54 * s + jaw_drop),
            (44 * s, 26 * s + jaw_drop * 0.65),
            (28 * s, 44 * s + jaw_drop * 0.88),
            (0, 52 * s + jaw_drop * 0.92),
            (-28 * s, 44 * s + jaw_drop * 0.88),
        ])
        cv.drawPath(lj, paint(C('#2A242E')))
        cv.drawPath(lj, paint(C('#54485A'), style='stroke', width=2.0 * s))

        # Lower needle fangs
        for i in range(-4, 5):
            fx = i * 8.2 * s
            fh = (18 if abs(i) in (2, 3) else 13) * s
            fy = 44 * s + jaw_drop * 0.92
            fang = poly([(fx - 3.2 * s, fy + 4 * s), (fx, fy - fh), (fx + 3.2 * s, fy + 4 * s)])
            cv.drawPath(fang, paint(C('#DDD4CC')))

    # 4. Upper Skull & Cracked Ash-Porcelain Faceplate
    skull = poly([
        (0, -74 * s),
        (46 * s, -56 * s),
        (60 * s, -16 * s),
        (52 * s, 16 * s),
        (36 * s, 30 * s),
        (0, 26 * s),
        (-36 * s, 30 * s),
        (-52 * s, 16 * s),
        (-60 * s, -16 * s),
        (-46 * s, -56 * s),
    ])
    cv.drawPath(skull, paint(C('#FFFFFF'), shader=lin((0, -74 * s), (0, 32 * s), [C('#3A323E'), C('#241E28'), C('#141018')])))
    # Cel-shadow right side & crimson rim light left/top
    sh_r = poly([(4 * s, -72 * s), (46 * s, -56 * s), (60 * s, -16 * s), (52 * s, 16 * s), (36 * s, 30 * s), (6 * s, 26 * s)])
    cv.drawPath(sh_r, paint(C('#0B0810', 0.45)))
    cv.drawPath(skull, paint(C('#FF323A', 0.55), style='stroke', width=2.4 * s))

    # Carved cheekbone hollows & forehead glowing fissure
    for side in (-1, 1):
        cheek = poly([
            (side * 22 * s, 6 * s),
            (side * 50 * s, -2 * s),
            (side * 44 * s, 16 * s),
            (side * 26 * s, 20 * s),
        ])
        cv.drawPath(cheek, paint(C('#0E0A12', 0.85)))
    # Glowing vertical forehead brand / crack
    crack = poly([
        (0, -68 * s),
        (5 * s, -48 * s),
        (-2 * s, -36 * s),
        (4 * s, -22 * s),
        (-1 * s, -12 * s),
        (-5 * s, -34 * s),
        (1 * s, -46 * s),
    ])
    cv.drawPath(crack, paint(C('#FF2028', 0.90 * eye_flare), blur=3.0 * s))
    cv.drawPath(crack, paint(C('#FF9870', 0.95 * eye_flare)))

    # Upper needle fangs (always slightly visible in snarl, full when jaw opens)
    for i in range(-4, 5):
        fx = i * 8.4 * s
        fh = (22 if abs(i) in (2, 3) else 14) * s * (0.45 + 0.65 * jaw)
        fy = 20 * s
        fang = poly([(fx - 3.4 * s, fy), (fx, fy + fh), (fx + 3.4 * s, fy)])
        cv.drawPath(fang, paint(C('#E6DDD4')))
        if detail_close:
            cv.drawPath(fang, paint(C('#5A0810', 0.55), style='stroke', width=1.4 * s))

    # 5. SIX GLOWING CRIMSON SLIT EYES (2 main + 4 secondary brow/temple eyes)
    lx, ly = look[0] * 4.5 * s, look[1] * 3.0 * s
    eyes_spec = [
        # (x, y, rx, ry, rot_deg, is_main)
        (-25 * s, -12 * s, 14.5 * s, 7.2 * s, 16, True),
        (25 * s, -12 * s, 14.5 * s, 7.2 * s, -16, True),
        (-36 * s, -28 * s, 8.0 * s, 4.0 * s, 26, False),
        (36 * s, -28 * s, 8.0 * s, 4.0 * s, -26, False),
        (-15 * s, -32 * s, 6.5 * s, 3.4 * s, 12, False),
        (15 * s, -32 * s, 6.5 * s, 3.4 * s, -12, False),
    ]
    for ex, ey, rx, ry, rot, is_main in eyes_spec:
        cv.save()
        cv.translate(ex, ey)
        cv.rotate(rot)
        # Sunken dark socket
        cv.drawOval(skia.Rect(-rx * 1.25, -ry * 1.35, rx * 1.25, ry * 1.35), paint(C('#08040A')))
        # Crimson bloom
        if eye_flare > 0.05:
            glow(cv, (0, 0), rx * (3.2 if is_main else 2.4), '#FF1820', min(0.95, 0.72 * eye_flare))
            # Glowing sclera
            cv.drawOval(skia.Rect(-rx, -ry, rx, ry), paint(C('#FF262A', min(1.0, eye_flare))))
            cv.drawOval(skia.Rect(-rx * 0.65, -ry * 0.65, rx * 0.65, ry * 0.65), paint(C('#FFD090', min(1.0, 0.85 * eye_flare))))
            # Vertical razor slit pupil
            cv.drawOval(skia.Rect(lx - rx * 0.14, ly - ry * 0.92, lx + rx * 0.14, ly + ry * 0.92), paint(C('#0A0206')))
        cv.restore()

    # 6. Dripping black ichor from jaw/mouth
    for k, dx in enumerate((-26, -8, 12, 28)):
        drip_l = (18 + 22 * ((t * 1.4 + k * 0.37) % 1.0)) * s * (0.4 + 0.6 * jaw)
        cv.drawLine(dx * s, 24 * s, dx * s, 24 * s + drip_l, paint(C('#08040A', 0.9), style='stroke', width=2.4 * s))
        cv.drawCircle(dx * s, 24 * s + drip_l, 2.8 * s, paint(C('#120610')))

    cv.restore()


def draw_demon_full(cv, x, y, s=1.0, t=0.0, jaw=0.2, aura=1.0, reach=0.0, head_tilt=0.0,
                    look=(0.0, 0.0), eye_flare=1.0, crawl=False):
    """Full-body complex demonic titan: aura + tattered shroud + exposed ribcage with burning furnace core + 4 clawed arms + head."""
    # Draw aura behind body first
    draw_demon_aura(cv, x, y - 40 * s, s, t, intensity=aura)

    cv.save()
    cv.translate(x, y)
    if crawl:
        cv.rotate(180)
    breathe = math.sin(t * 2.8) * 6 * s

    # 1. Tattered Shadow Cloak / Burial Shroud with animated ragged hems
    w1 = math.sin(t * 3.4) * 18 * s
    w2 = math.cos(t * 4.1) * 22 * s
    cloak = poly([
        (-115 * s, -135 * s + breathe),
        (115 * s, -135 * s + breathe),
        (158 * s + w1, 145 * s),
        (110 * s + w2, 245 * s),
        (55 * s + w1, 185 * s),
        (12 * s + w2, 265 * s),
        (-38 * s + w1, 195 * s),
        (-95 * s + w2, 252 * s),
        (-152 * s + w1, 155 * s),
    ])
    cv.drawPath(cloak, paint(C('#FFFFFF'), shader=lin((0, -140 * s), (0, 260 * s), [C('#16121C'), C('#0C0810'), C('#050308')])))
    cv.drawPath(cloak, paint(C('#8C121C', 0.55 * aura), style='stroke', width=2.6 * s))

    # 2. Broad Spiked Obsidian Shoulders / Pauldrons
    for side in (-1, 1):
        pauldron = poly([
            (side * 28 * s, -155 * s + breathe),
            (side * 126 * s, -132 * s + breathe),
            (side * 148 * s, -84 * s + breathe),
            (side * 86 * s, -88 * s + breathe),
        ])
        cv.drawPath(pauldron, paint(C('#1E1824')))
        cv.drawPath(pauldron, paint(C('#FF2C34', 0.45 * aura), style='stroke', width=2.2 * s))
        # Shoulder bone spike
        sp = poly([
            (side * 96 * s, -138 * s + breathe),
            (side * 155 * s, -192 * s + breathe),
            (side * 122 * s, -118 * s + breathe),
        ])
        cv.drawPath(sp, paint(C('#2A2230')))

    # 3. Torso Void + Roaring Hellfire Furnace Core + Exposed 5-Pair Skeletal Ribcage
    torso = poly([
        (-74 * s, -135 * s + breathe),
        (74 * s, -135 * s + breathe),
        (48 * s, 85 * s),
        (-48 * s, 85 * s),
    ])
    cv.drawPath(torso, paint(C('#0A060C')))

    # Pulsing Hellfire Soul-Core inside ribs
    core_p = 0.85 + 0.15 * math.sin(t * 7.5)
    glow(cv, (0, -45 * s + breathe), 115 * s * core_p, '#D0141C', min(0.9, 0.72 * aura))
    cv.drawCircle(0, -45 * s + breathe, 42 * s * core_p,
                  paint(C('#FFFFFF'), shader=rad((0, -45 * s + breathe), 44 * s * core_p,
                                   [C('#FFF0B0'), C('#FF6A20'), C('#B80C18', 0.0)])))

    # 5 Pairs of Curved Ash-Bone Ribs over the furnace core
    for k in range(5):
        ry = (-108 + k * 32) * s + breathe
        rw = (76 - k * 7) * s
        for side in (-1, 1):
            rp = skia.Path()
            rp.moveTo(side * 10 * s, ry + 6 * s)
            rp.quadTo(side * rw * 0.65, ry - 10 * s, side * rw, ry + 14 * s)
            rp.quadTo(side * rw * 0.62, ry + 2 * s, side * 10 * s, ry + 18 * s)
            rp.close()
            cv.drawPath(rp, paint(C('#483E4E')))
            cv.drawPath(rp, paint(C('#FF5038', 0.45 * core_p), style='stroke', width=1.6 * s))
    # Central spiked sternum
    sternum = poly([(0, -125 * s + breathe), (12 * s, -80 * s + breathe), (8 * s, 30 * s),
                    (0, 52 * s), (-8 * s, 30 * s), (-12 * s, -80 * s + breathe)])
    cv.drawPath(sternum, paint(C('#2A222E')))

    # 4. FOUR MULTI-JOINTED CLAWED ARMS
    sw = math.sin(t * 2.5) * 14 * s
    # Primary Left & Right massive arms
    _clawed_arm(cv, [
        (-118 * s, -112 * s + breathe),
        ((-182 - reach * 30) * s, (-15 - reach * 45) * s + sw),
        ((-155 - reach * 65) * s, (118 - reach * 125) * s - sw),
    ], s, t, secondary=False)
    _clawed_arm(cv, [
        (118 * s, -112 * s + breathe),
        ((182 + reach * 30) * s, (-15 - reach * 45) * s - sw),
        ((155 + reach * 65) * s, (118 - reach * 125) * s + sw),
    ], s, t, secondary=False)

    # Secondary gaunt arms emerging from lower ribs
    _clawed_arm(cv, [
        (-56 * s, -10 * s + breathe),
        ((-132 - reach * 20) * s, (25 - reach * 35) * s - sw * 0.7),
        ((-118 - reach * 45) * s, (108 - reach * 70) * s + sw * 0.7),
    ], s, t + 1.1, secondary=True)
    _clawed_arm(cv, [
        (56 * s, -10 * s + breathe),
        ((132 + reach * 20) * s, (25 - reach * 35) * s + sw * 0.7),
        ((118 + reach * 45) * s, (108 - reach * 70) * s - sw * 0.7),
    ], s, t + 2.2, secondary=True)

    # 5. Elongated Skeletal Neck + Hyper-Detailed Head
    neck = poly([(-24 * s, -142 * s + breathe), (24 * s, -142 * s + breathe),
                 (16 * s, -215 * s + breathe), (-16 * s, -215 * s + breathe)])
    cv.drawPath(neck, paint(C('#16111B')))
    draw_demon_head(cv, 0, -242 * s + breathe, s * 1.08, t, jaw=jaw, head_tilt=head_tilt,
                    look=look, eye_flare=eye_flare, detail_close=(s > 1.3))
    cv.restore()


def draw_demon_jumpscare(cv, t, u):
    """EXTREME FULL-SCREEN JUMP SCARE (u in 0..1): violent demonic lunge straight at camera, unhinged jaw, 6 blazing eyes, strobe!"""
    # Violent high-frequency camera shake
    amp = 48 * (1.0 - 0.5 * u)
    jx = math.sin(t * 97.0) * amp + math.cos(t * 163.0) * amp * 0.5
    jy = math.cos(t * 113.0) * amp + math.sin(t * 181.0) * amp * 0.5

    # Background: blazing crimson hell-aura + strobe flashes on first 0.35s
    frame_idx = int(t * 30)
    strobe = (u < 0.28) and (frame_idx % 3 == 0)
    bg_col = '#2E0208' if not strobe else '#FF1E26'
    cv.drawRect(skia.Rect(0, 0, W, H), paint(C(bg_col)))

    # Expanding crimson shockwave rings
    for k in range(4):
        rr = ((u * 2.2 + k * 0.25) % 1.0) * 1150
        cv.drawCircle(W / 2 + jx, H / 2 + jy, rr,
                      paint(C('#FF242C', 0.45 * (1.0 - rr / 1150)), style='stroke', width=14.0, blur=6.0))

    # Rapid zoom lunge from s=2.2 to s=4.1
    sc = 2.2 + 1.9 * (1.0 - (1.0 - min(1.0, u * 1.8)) ** 3)
    draw_demon_aura(cv, W / 2 + jx, H / 2 + 80 + jy, sc * 0.65, t * 2.2, intensity=1.4)

    # Four massive clawed hands grabbing the edges of the screen!
    for side in (-1, 1):
        _clawed_arm(cv, [
            (W / 2 + side * 620 + jx, H * 0.85 + jy),
            (W / 2 + side * 420 + jx, H * 0.62 + jy),
            (W / 2 + side * (310 - 95 * min(1.0, u * 2.5)) + jx, H * 0.48 + jy),
        ], 2.2, t * 3.0, secondary=False)

    # Full-screen hyper-detailed demonic head with jaw unhinged WIDE OPEN
    jaw_open = min(1.35, 0.75 + 0.60 * math.sin(min(1.0, u * 2.2) * math.pi * 0.5) + 0.15 * math.sin(t * 45.0))
    tilt = math.sin(t * 38.0) * 9.0
    draw_demon_head(cv, W / 2 + jx, H * 0.47 + jy, sc, t * 2.0, jaw=jaw_open,
                    head_tilt=tilt, look=(0.0, 0.0), eye_flare=1.5, detail_close=True)

    # Eye lens-flare streaks across full screen on peak impact
    if u < 0.55:
        fa = (1.0 - u / 0.55) * 0.75
        cv.drawLine(0, H * 0.43 + jy, W, H * 0.43 + jy, paint(C('#FF3838', fa), style='stroke', width=12.0, blur=8.0))
        cv.drawLine(0, H * 0.43 + jy, W, H * 0.43 + jy, paint(C('#FFF0C0', fa * 0.8), style='stroke', width=3.5))

    # Heavy crimson vignette
    cv.drawRect(skia.Rect(0, 0, W, H),
                paint(C('#FFFFFF'), shader=rad((W / 2, H / 2), 1100, [C('#000000', 0.0), C('#1A0004', 0.45), C('#000000', 0.88)])))

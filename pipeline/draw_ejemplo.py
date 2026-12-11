"""Flat 2D wobbly cartoon renderer for the 'cosquillas' short. 1080x1920, 30 fps."""
import math, random, sys, subprocess
import cairocffi as cairo

W, H, FPS = 1080, 1920, 30
N = 832
PLUM = (0.20, 0.10, 0.25)
YEL = (1.0, 0.79, 0.30)
BLU = (0.43, 0.78, 1.0)
PINK = (1.0, 0.62, 0.77)
PINK_D = (0.90, 0.42, 0.60)
WHITE = (1, 1, 1)


def hexc(h):
    h = h.lstrip('#'); return tuple(int(h[i:i+2], 16) / 255 for i in (0, 2, 4))


def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def smooth(x): x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10)
def ease_out(x): x = clamp(x); return 1 - (1 - x) ** 3
def back(x, s=1.7):
    x = clamp(x) - 1; return x * x * ((s + 1) * x + s) + 1
def lerp(a, b, t): return a + (b - a) * t
def prog(f, a, b): return clamp((f - a) / max(1, b - a))


def jit(seed, f, i, amp):
    """boiling-line jitter: changes every 3 frames."""
    r = random.Random(hash((seed, f // 3, i)) & 0xffffffff)
    return (r.random() - 0.5) * 2 * amp


def smooth_path(ctx, pts, closed=True):
    n = len(pts)
    if n < 3: return
    ctx.move_to(*pts[0])
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if (closed or i > 0) else pts[i]
        p1 = pts[i]; p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if (closed or i + 2 < n) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        ctx.curve_to(*c1, *c2, *p2)
    if closed: ctx.close_path()


def fill_stroke(ctx, fill, lw=9, stroke=PLUM):
    ctx.set_source_rgb(*fill); ctx.fill_preserve()
    ctx.set_source_rgb(*stroke); ctx.set_line_width(lw); ctx.stroke()


def blob(ctx, cx, cy, rx, ry, f, seed, amp=3, n=28, fill=WHITE, lw=9, pw=0.85, wig=None):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        px = rx * math.copysign(abs(c) ** pw, c)
        py = ry * math.copysign(abs(s) ** pw, s)
        if wig: px += wig(py)
        pts.append((cx + px + jit(seed, f, i, amp), cy + py + jit(seed + 7, f, i, amp)))
    smooth_path(ctx, pts)
    fill_stroke(ctx, fill, lw)


def wline(ctx, pts, f, seed, lw=14, col=PLUM, amp=2):
    pts = [(x + jit(seed, f, i, amp), y + jit(seed + 3, f, i, amp)) for i, (x, y) in enumerate(pts)]
    ctx.set_source_rgb(*col); ctx.set_line_width(lw)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    smooth_path(ctx, pts, closed=False); ctx.stroke()


def text(ctx, s, x, y, size, col=PLUM, fill=WHITE, lw=10, rot=0):
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot)
    ctx.select_font_face("Poppins", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    xb, yb, tw, th, _, _ = ctx.text_extents(s)
    ctx.move_to(-tw / 2 - xb, th / 2)
    ctx.text_path(s)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgb(*col); ctx.set_line_width(lw); ctx.stroke_preserve()
    ctx.set_source_rgb(*fill); ctx.fill()
    ctx.restore()


# ---------------- backgrounds ----------------
def bg(ctx, top, bot, floor=None, f=0, dots=True):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot)
    ctx.set_source(g); ctx.paint()
    if dots:  # drifting soft dots for life
        ctx.set_source_rgba(1, 1, 1, 0.13)
        for i in range(18):
            r = random.Random(i)
            x = (r.random() * W + f * (0.6 + r.random())) % (W + 200) - 100
            y = r.random() * H * 0.7
            ctx.arc(x, y, 18 + r.random() * 40, 0, 2 * math.pi); ctx.fill()
    if floor:
        pts = [(-40, 1480 + jit(5, f, 0, 4)), (W / 2, 1460 + jit(5, f, 1, 4)), (W + 40, 1480 + jit(5, f, 2, 4)),
               (W + 40, H + 40), (-40, H + 40)]
        ctx.move_to(*pts[0]); ctx.curve_to(300, 1450, 780, 1450, *pts[2])
        ctx.line_to(*pts[3]); ctx.line_to(*pts[4]); ctx.close_path()
        fill_stroke(ctx, floor, 9)


# ---------------- characters ----------------
def face(ctx, x, y, s, f, seed, eyes='open', mouth='flat', look=(0, 0), brows=None, blink_at=()):
    ex = 62 * s
    closed = any(0 <= f - b < 4 for b in blink_at)
    for side in (-1, 1):
        cx = x + side * ex
        if eyes == 'laugh' or closed:
            wline(ctx, [(cx - 26 * s, y + 6 * s), (cx, y - 14 * s), (cx + 26 * s, y + 6 * s)], f, seed + side, lw=10 * s)
        else:
            ry = 40 * s if eyes != 'half' else 22 * s
            blob(ctx, cx, y, 30 * s, ry, f, seed + side, amp=1.5, n=18, lw=8 * s)
            ctx.set_source_rgb(*PLUM)
            py = y + look[1] * 12 * s + (10 * s if eyes == 'half' else 0)
            ctx.arc(cx + look[0] * 12 * s, py, 13 * s, 0, 2 * math.pi); ctx.fill()
            if eyes == 'half':  # heavy lid
                ctx.set_source_rgb(*PLUM); ctx.set_line_width(9 * s)
                ctx.move_to(cx - 32 * s, y - 2 * s); ctx.line_to(cx + 32 * s, y - 2 * s); ctx.stroke()
        if brows:
            a = brows * side
            wline(ctx, [(cx - 30 * s, y - 62 * s - a * 14 * s), (cx + 30 * s, y - 62 * s + a * 14 * s)], f, seed + 9 + side, lw=11 * s)
    my = y + 90 * s
    if mouth == 'flat':
        wline(ctx, [(x - 40 * s, my), (x, my + 2 * s), (x + 40 * s, my)], f, seed + 20, lw=10 * s)
    elif mouth == 'smile':
        wline(ctx, [(x - 50 * s, my - 10 * s), (x, my + 22 * s), (x + 50 * s, my - 10 * s)], f, seed + 20, lw=10 * s)
    elif mouth == 'sad':
        wline(ctx, [(x - 45 * s, my + 14 * s), (x, my - 6 * s), (x + 45 * s, my + 14 * s)], f, seed + 20, lw=10 * s)
    elif mouth in ('laugh', 'o'):
        if mouth == 'laugh':
            ctx.move_to(x - 70 * s, my - 15 * s); ctx.curve_to(x - 60 * s, my + 90 * s, x + 60 * s, my + 90 * s, x + 70 * s, my - 15 * s)
            ctx.close_path()
        else:
            ctx.new_path(); ctx.arc(x, my + 10 * s, 26 * s, 0, 2 * math.pi)
        ctx.set_source_rgb(0.55, 0.12, 0.22); ctx.fill_preserve()
        ctx.set_source_rgb(*PLUM); ctx.set_line_width(9 * s); ctx.stroke()


def bean(ctx, x, y, s, color, f, seed, eyes='open', mouth='flat', hands=None, wiggle=0, tilt=0,
         look=(0, 0), brows=None, blink_at=(), squash=0, face_dir=0, legs=True):
    """x,y = feet. hands: list of (dx,dy) hand positions relative to body center."""
    bh, bw = 520 * s * (1 - squash), 320 * s * (1 + squash * 0.6)
    cy = y - 60 * s - bh / 2
    ctx.save(); ctx.translate(x, y); ctx.rotate(tilt); ctx.translate(-x, -y)
    if legs:
        for side in (-1, 1):
            lx = x + side * 70 * s
            wline(ctx, [(lx, cy + bh / 2 - 20 * s), (lx + side * 6 * s, y - 20 * s), (lx + side * 40 * s, y - 8 * s)], f, seed + 40 + side, lw=16 * s)
    ph = f * 0.9
    wig = (lambda py: wiggle * 60 * s * math.sin(py / bh * 2 * math.pi * 1.2 + ph)) if wiggle else None
    blob(ctx, x, cy, bw / 2, bh / 2, f, seed, amp=3, n=30, fill=color, lw=10, pw=0.75, wig=wig)
    # belly highlight
    ctx.set_source_rgba(1, 1, 1, 0.25)
    ctx.save(); ctx.translate(x - bw * 0.18, cy - bh * 0.2); ctx.scale(bw * 0.12, bh * 0.2)
    ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore(); ctx.fill()
    fx = x + face_dir * 40 * s + (wig(-bh * 0.22) if wig else 0)
    face(ctx, fx, cy - bh * 0.22, s, f, seed, eyes, mouth, look, brows, blink_at)
    if hands:
        for i, (dx, dy) in enumerate(hands):
            side = -1 if dx < 0 else 1
            sx, sy = x + side * bw * 0.42, cy + bh * 0.02
            hx, hy = x + dx * s, cy + dy * s
            mx, my = (sx + hx) / 2 + side * 30 * s, (sy + hy) / 2 + 40 * s
            wline(ctx, [(sx, sy), (mx, my), (hx, hy)], f, seed + 60 + i, lw=15 * s)
            blob(ctx, hx, hy, 26 * s, 26 * s, f, seed + 70 + i, amp=1.5, n=14, fill=color, lw=8 * s)
    ctx.restore()
    return cy, bh


def brain(ctx, x, y, s, f, seed, eyes='open', mouth='smile', look=(0, 0), legs=False, blink_at=()):
    if legs:
        for side in (-1, 1):
            wline(ctx, [(x + side * 60 * s, y + 150 * s), (x + side * 70 * s, y + 300 * s), (x + side * 110 * s, y + 310 * s)], f, seed + side, lw=16 * s)
    blob(ctx, x, y, 260 * s, 190 * s, f, seed, amp=3, n=34, fill=PINK, lw=10)
    # folds
    for i, (a, b, c) in enumerate([((-180, -60), (-120, -120), (-40, -90)), ((40, -130), (110, -80), (170, -110)),
                                   ((-200, 40), (-150, 0), (-90, 30)), ((100, 30), (170, 60), (210, 10)),
                                   ((-20, -160), (10, -120), (-10, -60))]):
        wline(ctx, [(x + a[0] * s, y + a[1] * s), (x + b[0] * s, y + b[1] * s), (x + c[0] * s, y + c[1] * s)], f, seed + 30 + i, lw=8 * s, col=PINK_D)
    face(ctx, x, y + 10 * s, s * 0.8, f, seed + 5, eyes, mouth, look, blink_at=blink_at)


def detective(ctx, x, y, s, f, seed, wave=0, megaphone=0):
    """the cerebellum spy: small dark-pink blob with hat and shades."""
    blob(ctx, x, y, 110 * s, 80 * s, f, seed, amp=2, n=24, fill=PINK_D, lw=9)
    for i in range(3):
        wline(ctx, [(x - 70 * s, y - 30 * s + i * 30 * s), (x, y - 20 * s + i * 30 * s), (x + 70 * s, y - 30 * s + i * 30 * s)], f, seed + i, lw=6 * s, col=(0.7, 0.28, 0.45))
    # shades
    ctx.set_source_rgb(*PLUM)
    for side in (-1, 1):
        ctx.save(); ctx.translate(x + side * 35 * s, y - 20 * s); ctx.scale(30 * s, 18 * s)
        ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore(); ctx.fill()
    ctx.set_line_width(7 * s); ctx.move_to(x - 10 * s, y - 22 * s); ctx.line_to(x + 10 * s, y - 22 * s); ctx.stroke()
    # hat
    ctx.move_to(x - 120 * s, y - 70 * s); ctx.line_to(x + 120 * s, y - 70 * s); ctx.line_to(x + 80 * s, y - 85 * s)
    ctx.line_to(x + 60 * s, y - 160 * s); ctx.line_to(x - 60 * s, y - 160 * s); ctx.line_to(x - 80 * s, y - 85 * s); ctx.close_path()
    fill_stroke(ctx, (0.55, 0.42, 0.30), 8)
    ctx.set_source_rgb(*PLUM); ctx.rectangle(x - 70 * s, y - 100 * s, 140 * s, 18 * s); ctx.fill()
    # waving / megaphone arm
    if wave:
        a = math.sin(f * 0.6) * 0.5
        hx, hy = x + 140 * s + math.cos(a) * 30 * s, y - 70 * s + math.sin(a) * 30 * s
        wline(ctx, [(x + 95 * s, y + 10 * s), (x + 130 * s, y - 20 * s), (hx, hy)], f, seed + 50, lw=12 * s)
        blob(ctx, hx, hy, 20 * s, 20 * s, f, seed + 51, n=12, fill=PINK_D, lw=7 * s)
    if megaphone:
        mx, my = x + 150 * s, y + 10 * s
        ctx.move_to(mx - 40 * s, my - 18 * s); ctx.line_to(mx + 80 * s, my - 55 * s); ctx.line_to(mx + 80 * s, my + 55 * s)
        ctx.line_to(mx - 40 * s, my + 18 * s); ctx.close_path(); fill_stroke(ctx, (1, 0.45, 0.3), 8)


def popcorn(ctx, x, y, s, f, seed):
    ctx.move_to(x - 70 * s, y - 100 * s); ctx.line_to(x + 70 * s, y - 100 * s); ctx.line_to(x + 50 * s, y + 80 * s)
    ctx.line_to(x - 50 * s, y + 80 * s); ctx.close_path(); fill_stroke(ctx, (0.95, 0.25, 0.25), 8)
    for i in range(-2, 3):
        ctx.set_source_rgb(1, 1, 1); ctx.rectangle(x + i * 26 * s - 6 * s, y - 95 * s, 12 * s, 170 * s); ctx.fill()
    for i in range(6):
        blob(ctx, x - 55 * s + i * 22 * s, y - 115 * s + (i % 2) * 12 * s, 22 * s, 20 * s, f, seed + i, n=10, fill=(1, 0.95, 0.75), lw=5 * s)


def motion_lines(ctx, x, y, r, f, seed, n=3, col=PLUM):
    for i in range(n):
        a = -math.pi / 2 + (i - (n - 1) / 2) * 0.5
        l0, l1 = r, r + 40 + 15 * math.sin(f * 0.8 + i)
        wline(ctx, [(x + math.cos(a) * l0, y + math.sin(a) * l0), (x + math.cos(a) * l1, y + math.sin(a) * l1)], f, seed + i, lw=9, col=col)


def sweat(ctx, x, y, s, f, seed):
    ctx.move_to(x, y - 40 * s); ctx.curve_to(x + 30 * s, y, x + 30 * s, y + 30 * s, x, y + 30 * s)
    ctx.curve_to(x - 30 * s, y + 30 * s, x - 30 * s, y, x, y - 40 * s); ctx.close_path()
    fill_stroke(ctx, (0.6, 0.88, 1), 7)


# ---------------- shots ----------------
def cam(ctx, scale, cx, cy, roll=0, shake=0, f=0):
    sx = jit(99, f * 3, 0, shake); sy = jit(98, f * 3, 1, shake)
    ctx.translate(W / 2 + sx, H / 2 + sy); ctx.rotate(roll); ctx.scale(scale, scale); ctx.translate(-cx, -cy)


def shot_A(ctx, f):  # 0-131 self-tickle, deadpan
    bg(ctx, hexc('#FFE08A'), hexc('#FFB347'), floor=hexc('#E8913A'), f=f)
    t = f / 131
    ctx.save(); cam(ctx, lerp(1.35, 1.5, smooth(t)), W / 2, 1080, roll=0.02 * math.sin(f * 0.05), f=f)
    hard = f >= 75
    sp = 1.4 if hard else 0.8
    amp = 14 if hard else 7
    wob = math.sin(f * sp) * amp
    bean(ctx, W / 2, 1520, 1.15, YEL, f, 11, eyes='half', mouth='flat', brows=(0.6 if hard else None),
         hands=[(-130 + wob, 60), (130 - wob, 60 + wob * 0.5)], blink_at=(40,), squash=0.02 * math.sin(f * 0.3))
    if hard:
        motion_lines(ctx, W / 2 - 280, 1100, 40, f, 5); motion_lines(ctx, W / 2 + 280, 1100, 40, f, 6)
        k = back(prog(f, 80, 92))
        if k > 0: sweat(ctx, W / 2 + 230, 640, 1.2 * k, f, 3)
    ctx.restore()


def shot_B(ctx, f):  # 132-204 close-up fingers on ribs -> "nada"
    bg(ctx, hexc('#FFE08A'), hexc('#FFB347'), f=f)
    t = (f - 132) / 72
    ctx.save(); cam(ctx, lerp(1.9, 2.05, t), W / 2 - 60, 930, f=f)
    stopped = f >= 178
    wob = 0 if stopped else math.sin(f * 1.6) * 16
    bean(ctx, W / 2, 1520, 1.15, YEL, f, 11, eyes='half', mouth='flat', look=(-0.6, 0.6) if not stopped else (1, 0),
         hands=[(-130 + wob, 60), (130 - wob, 60)], blink_at=(186,))
    if not stopped:
        motion_lines(ctx, W / 2 - 220, 1060, 30, f, 5, n=3)
    else:
        k = back(prog(f, 180, 190))
        for i in range(3):
            ctx.set_source_rgb(*PLUM); ctx.arc(W / 2 + 120 + i * 34, 690, 9 * k, 0, 2 * math.pi); ctx.fill()
    ctx.restore()


def shot_C(ctx, f):  # 205-302 friend tickles -> worm laugh
    bg(ctx, hexc('#B8F2C8'), hexc('#5CC98A'), floor=hexc('#3FAE6E'), f=f)
    ctx.save(); cam(ctx, 1.0 + 0.04 * smooth(prog(f, 205, 302)), W / 2, 960, shake=(6 if f > 249 else 0), f=f)
    enter = ease_out(prog(f, 205, 228))
    fx = lerp(W + 300, W / 2 + 270, enter)
    laughing = f >= 232
    wob = math.sin(f * 1.5) * 18
    tilt = 0.12 * math.sin(f * 0.7) if laughing else 0
    bean(ctx, W / 2 - 150, 1500, 0.95, YEL, f, 11, eyes='laugh' if laughing else 'open', mouth='laugh' if laughing else 'o',
         hands=[(-170, -60 + wob), (160, -90 - wob)] if laughing else [(-150, 80), (150, 80)],
         wiggle=(1.0 if f >= 249 else 0.4) if laughing else 0, tilt=tilt, look=(1, 0))
    bean(ctx, fx, 1500, 0.9, BLU, f, 22, eyes='open', mouth='smile', look=(-1, 0.3), face_dir=-1, brows=-0.5,
         hands=[(-230 + wob, 20), (-200 - wob, 120)] if enter > 0.9 else [(-150, 60), (140, 60)], blink_at=(215,))
    if laughing:
        for i, (dx, dy, fr) in enumerate([(-330, 560, 236), (60, 480, 252), (-420, 760, 268), (120, 700, 282)]):
            k = back(prog(f, fr, fr + 8))
            if k > 0:
                text(ctx, "JA", W / 2 - 150 + dx, dy - (f - fr) * 1.2, 120 * k, fill=hexc('#FF5D8F'), rot=0.2 * math.sin(i + f * 0.2))
    ctx.restore()


def shot_D(ctx, f):  # 303-341 ¿Por qué?
    bg(ctx, hexc('#7B6CF6'), hexc('#4B3FC4'), f=f)
    ctx.save(); cam(ctx, 1.0 + 0.06 * prog(f, 303, 341), W / 2, H / 2, roll=-0.03, f=f)
    k = back(prog(f, 303, 314))
    text(ctx, "?", W / 2 + 130, 720, 640 * k + 1, fill=hexc('#FFD23F'), lw=18, rot=0.15 * math.sin(f * 0.25))
    bean(ctx, W / 2 - 170, 1650, 0.75, YEL, f, 11, eyes='open', mouth='o', look=(1, -1), brows=-0.6,
         hands=[(-130, 60), (40, -330 + math.sin(f * 1.2) * 12)])
    ctx.restore()


def shot_E(ctx, f):  # 342-432 inside head: brain + cerebellum spy
    p = smooth(prog(f, 342, 360))
    if p < 1:  # zoom into Pepe's head
        bg(ctx, hexc('#7B6CF6'), hexc('#4B3FC4'), f=f)
        ctx.save(); cam(ctx, lerp(1.0, 6.0, p), W / 2 - 170, lerp(1100, 760, p), f=f)
        bean(ctx, W / 2 - 170, 1650, 0.75, YEL, f, 11, eyes='open', mouth='o', look=(1, -1), hands=[(-130, 60), (40, -330)])
        ctx.restore()
        ctx.set_source_rgba(1, 1, 1, clamp((p - 0.7) / 0.3)); ctx.paint()
        return
    bg(ctx, hexc('#FFD6E7'), hexc('#F7A1C4'), f=f)
    ctx.set_source_rgba(1, 1, 1, clamp(1 - (f - 360) / 8)); ctx.paint()
    ctx.save(); cam(ctx, lerp(1.0, 1.15, smooth(prog(f, 360, 432))), W / 2, lerp(900, 1050, smooth(prog(f, 380, 410))), f=f)
    brain(ctx, W / 2, 820, 1.3, f, 33, eyes='open', mouth='smile', look=(0.6, 0.8), blink_at=(372,))
    peek = back(prog(f, 372, 386))
    spot = prog(f, 392, 400)
    if spot > 0:
        g = cairo.RadialGradient(W / 2 + 160, 1180, 40, W / 2 + 160, 1180, 360)
        g.add_color_stop_rgba(0, 1, 1, 0.7, 0.75 * spot); g.add_color_stop_rgba(1, 1, 1, 0.7, 0)
        ctx.set_source(g); ctx.paint()
    detective(ctx, W / 2 + 160, lerp(1260, 1150, peek), 1.25, f, 44, wave=(f > 386))
    ctx.restore()


def shot_F(ctx, f):  # 433-572 hand moves, spy warns the body: "tranquilos, que soy yo"
    bg(ctx, hexc('#A8E6FF'), hexc('#5DB8F0'), floor=hexc('#3E9AD6'), f=f)
    ctx.save(); cam(ctx, lerp(1.0, 1.08, smooth(prog(f, 433, 572))), W / 2, 980, f=f)
    lift = smooth(prog(f, 440, 470))
    hand = (lerp(-150, -250, lift), lerp(60, -260, lift) + math.sin(f * 0.4) * 20 * lift)
    calm = f >= 527
    cy, bh = bean(ctx, W / 2 + 60, 1520, 1.0, YEL, f, 11, eyes='half' if calm else 'open', mouth='smile' if calm else 'flat',
                  hands=[hand, (150, 80)], look=(-1, -0.5))
    # cutaway head window with spy
    hx, hy = W / 2 + 60, cy - bh * 0.22 - 330
    k = back(prog(f, 445, 460))
    if k > 0:
        blob(ctx, hx + 120, hy, 170 * k, 130 * k, f, 55, n=24, fill=WHITE, lw=8)
        ctx.move_to(hx + 40, hy + 110 * k); ctx.line_to(hx + 10, hy + 220 * k); ctx.line_to(hx + 100, hy + 120 * k)
        ctx.close_path(); fill_stroke(ctx, WHITE, 8)
        detective(ctx, hx + 70, hy + 20, 0.75 * k, f, 44, megaphone=1)
    # signal arcs from megaphone down to belly/hand
    if f > 470:
        for i in range(4):
            ph = ((f - 470) * 0.04 + i * 0.25) % 1
            ctx.set_source_rgba(1, 0.45, 0.3, 1 - ph); ctx.set_line_width(10)
            ctx.arc(hx + 210, hy + 30, 40 + ph * 520, 1.6, 2.4); ctx.stroke()
    if calm:  # body parts relax: tiny Zzz + thumbs-up bubble
        kk = back(prog(f, 527, 540))
        blob(ctx, W / 2 + 380, 1050, 95 * kk + 1, 80 * kk + 1, f, 66, n=20, fill=WHITE, lw=8)
        if kk > 0.5:
            # thumbs up
            tx, ty = W / 2 + 380, 1060
            blob(ctx, tx, ty + 10, 40, 32, f, 67, n=14, fill=YEL, lw=7)
            blob(ctx, tx - 10, ty - 40, 14, 30, f, 68, n=12, fill=YEL, lw=7)
        text(ctx, "Z", W / 2 + 280 + math.sin(f * 0.1) * 10, 1230 - (f - 527) * 1.5, 70, fill=hexc('#B7A6FF'), lw=8)
    ctx.restore()


def shot_G(ctx, f):  # 573-621 the surprise switches off
    d = smooth(prog(f, 578, 606))
    top = tuple(lerp(a, b, d) for a, b in zip(hexc('#FFE066'), hexc('#2C2A4A')))
    bot = tuple(lerp(a, b, d) for a, b in zip(hexc('#FF9F1C'), hexc('#1B1A33')))
    bg(ctx, top, bot, f=f, dots=False)
    ctx.save(); cam(ctx, 1.0 + 0.05 * prog(f, 573, 621), W / 2, H / 2, f=f)
    # glow
    g = cairo.RadialGradient(W / 2, 820, 50, W / 2, 820, 600)
    g.add_color_stop_rgba(0, 1, 1, 0.6, 0.8 * (1 - d)); g.add_color_stop_rgba(1, 1, 1, 0.6, 0)
    ctx.set_source(g); ctx.paint()
    droop = d
    ctx.save(); ctx.translate(W / 2, 1150); ctx.rotate(0.5 * droop + 0.06 * math.sin(f * 0.35) * droop); ctx.scale(1, 1 - 0.35 * droop - 0.03 * math.sin(f * 0.5) * droop)
    col = tuple(lerp(a, b, droop) for a, b in zip(hexc('#FF4D6D'), (0.45, 0.42, 0.5)))
    text(ctx, "!", 0, -330, 700, fill=col, lw=20)
    ctx.restore()
    # cord + switch
    wline(ctx, [(W / 2 + 200, 1500), (W / 2 + 320, 1560), (W / 2 + 380, 1700)], f, 9, lw=10)
    blob(ctx, W / 2 + 380, 1720, 50, 40, f, 8, n=14, fill=(0.85, 0.85, 0.9), lw=7)
    ctx.restore()


def shot_H(ctx, f):  # 622-725 only works if you don't see it coming
    bg(ctx, hexc('#FFC2D1'), hexc('#FF8FAB'), floor=hexc('#E86A8E'), f=f)
    ctx.save(); cam(ctx, lerp(1.0, 1.12, smooth(prog(f, 622, 700))), W / 2, 960, shake=(10 if f >= 700 else 0), f=f)
    sneak = ease_out(prog(f, 630, 690))
    jolt = f >= 700
    look = (-1, 0) if not jolt else (0, 0)
    if 655 < f < 700: look = (math.sin(f * 0.35), -0.3)
    bean(ctx, W / 2 - 120, 1500, 1.0, YEL, f, 11, eyes='laugh' if jolt else 'open', mouth='laugh' if jolt else 'flat',
         hands=[(-170, -120), (170, -140)] if jolt else [(-150, 80), (150, 80)], look=look,
         wiggle=0.8 if jolt else 0, tilt=0.1 * math.sin(f * 0.8) if jolt else 0, squash=-0.08 * back(prog(f, 700, 708)) if jolt else 0)
    # sneaking blue hand from right edge
    hx = lerp(W + 120, W / 2 + 170, sneak)
    wline(ctx, [(W + 80, 1150), (lerp(W + 90, W / 2 + 330, sneak), 1120), (hx, 1060)], f, 77, lw=17)
    wob = math.sin(f * 1.4) * 10 if sneak > 0.5 else 0
    blob(ctx, hx, 1060 + wob, 30, 30, f, 78, n=14, fill=BLU, lw=8)
    if 655 < f < 700:
        k = back(prog(f, 658, 668))
        text(ctx, "?", W / 2 - 340, 560, 150 * k + 1, fill=hexc('#FFD23F'), rot=-0.2)
    if jolt:
        motion_lines(ctx, W / 2 - 120, 620, 60, f, 4, n=5)
    ctx.restore()


def shot_I(ctx, f):  # 726-832 cinema: brain spoils the ending
    bg(ctx, hexc('#2B2350'), hexc('#120E26'), f=f, dots=False)
    ctx.save(); cam(ctx, lerp(1.0, 1.2, smooth(prog(f, 726, 820))), W / 2, lerp(1000, 1080, smooth(prog(f, 726, 820))),
                    roll=(0.04 * back(prog(f, 812, 820)) if f > 812 else 0), shake=(8 if f >= 812 else 0), f=f)
    # screen glow from the top
    flick = 0.5 + 0.1 * math.sin(f * 0.9) + 0.05 * math.sin(f * 2.3)
    g = cairo.LinearGradient(0, 0, 0, 1100)
    g.add_color_stop_rgba(0, 0.6, 0.85, 1, flick); g.add_color_stop_rgba(1, 0.6, 0.85, 1, 0)
    ctx.set_source(g); ctx.rectangle(0, 0, W, 1100); ctx.fill()
    # seats
    for sx in (W / 2 - 230, W / 2 + 230):
        blob(ctx, sx, 1500, 210, 260, f, int(sx), n=20, fill=hexc('#C0304A'), lw=9, pw=0.6)
    whisper = f >= 750
    spoiled = f >= 800
    lean = smooth(prog(f, 735, 760)) * (1 - smooth(prog(f, 812, 826)) * 0.3)
    # brain on left seat
    ctx.save(); ctx.translate(W / 2 - 230, 1050); ctx.rotate(0.25 * lean); ctx.translate(-(W / 2 - 230), -1050)
    brain(ctx, W / 2 - 230 + 60 * lean, 1050, 0.75, f, 33, eyes='open', mouth=('o' if whisper and (f // 4) % 2 else 'smile'),
          look=(1, 0), legs=True, blink_at=(740,))
    ctx.restore()
    # Pepe on right seat
    bean(ctx, W / 2 + 230, 1650, 0.85, YEL, f, 11, eyes='open', mouth='sad' if spoiled else 'smile',
         look=(-1, 0) if whisper else (0, -1), brows=(0.7 if spoiled else None),
         hands=[(-60, 120), (150, 150)], squash=(0.05 * back(prog(f, 812, 818)) if f >= 812 else 0))
    # popcorn + burst on the last word
    burst = prog(f, 812, 832)
    popcorn(ctx, W / 2 + 230 + 150, 1470, 0.7, f, 90)
    if burst > 0:
        for i in range(14):
            r = random.Random(i)
            a = -math.pi / 2 + (r.random() - 0.5) * 2.2
            v = 500 + r.random() * 500
            px = W / 2 + 380 + math.cos(a) * v * burst
            py = 1380 + math.sin(a) * v * burst + 900 * burst * burst
            blob(ctx, px, py, 20, 18, f, 200 + i, n=10, fill=(1, 0.95, 0.75), lw=5)
    ctx.restore()


SHOTS = [(0, 131, shot_A), (132, 204, shot_B), (205, 302, shot_C), (303, 341, shot_D), (342, 432, shot_E),
         (433, 572, shot_F), (573, 621, shot_G), (622, 725, shot_H), (726, N - 1, shot_I)]


def render(f):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
    for a, b, fn in SHOTS:
        if a <= f <= b:
            fn(ctx, f)
            if f - a < 3 and a > 0 and fn is not shot_E:  # tiny white pop on cuts
                ctx.set_source_rgba(1, 1, 1, 0.35 * (1 - (f - a) / 3)); ctx.paint()
            break
    return surf


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'stills':
        for f in map(int, sys.argv[2].split(',')):
            render(f).write_to_png(f'stills/f{f:04d}.png')
    else:  # scene render: python3 draw.py scene <idx>
        i = int(sys.argv[2]); a, b, fn = SHOTS[i]
        out = f'scenes/s{i:02d}'
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS),
                              '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', out + '.tmp.mp4'],
                             stdin=subprocess.PIPE)
        for f in range(a, b + 1):
            s = render(f); s.flush(); p.stdin.write(bytes(s.get_data()))
        p.stdin.close(); rc = p.wait()
        if rc == 0:
            import os; os.replace(out + '.tmp.mp4', out + '.mp4')
        sys.exit(rc)

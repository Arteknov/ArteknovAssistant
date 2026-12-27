"""Arteknov, "Esto era un muro". 18 s, 1920x1080, 60 fps.

One wall of 2304 cells plays every role: brick, mapped facade, sensor, light, code, name.
  python film.py --sheet out/sheet.png
  python film.py --movie out/picture.mp4
Add --vertical for the 1080x1920 reel. It shares the clock and the score, not the layout.
"""
import argparse, math, os, re, subprocess, sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import skia as sk

HERE = Path(__file__).resolve().parent
SKILL = os.environ.get("CINETIC", str(HERE.parents[1] / ".claude/skills/cinetic-studio"))
sys.path.insert(0, SKILL + "/scripts")
from lettering import shape  # noqa: E402

V = "--vertical" in sys.argv
W, H = (1080, 1920) if V else (1920, 1080)
FPS, SECONDS, C = 60, 18, 30
COLS, ROWS = W // C, H // C
BEBAS, MONO = str(HERE / "fonts/Bebas.ttf"), str(HERE / "fonts/DMMono.ttf")
WHITE, GREEN, BLUE = np.array([255, 255, 255.]), np.array([15, 206, 131.]), np.array([105, 143, 255.])
SIZE = 190
U, GROUND, STRIDE, PACE = (96, 1560, 105, 230) if V else (108, 1010, 165, 500)   # figure

gx, gy = np.meshgrid((np.arange(COLS) + .5) * C, (np.arange(ROWS) + .5) * C)
GRID = np.stack([gx.ravel(), gy.ravel()], 1)
N = len(GRID)
rng = np.random.default_rng(7)
R1, R2 = rng.random(N), rng.random(N)


def ph(t, a, b): return np.clip((t - a) / (b - a), 0, 1)
def ease(t, a, b):
    x = ph(t, a, b); return x * x * x * (x * (6 * x - 15) + 10)
def out(t, a, b): return 1 - (1 - ph(t, a, b)) ** 4
def bump(x, w): return np.exp(-(x / w) ** 2)


# ---------------------------------------------------------------- body
def centre(t):
    if V: return 1290 - 560 * out(t, 3.9, 5.2) - 30 * ease(t, 5, 7.6) - 270 * ease(t, 7.75, 9.3) + 40 * ease(t, 9.3, 11)
    return 1960 - 560 * out(t, 3.9, 5.2) - 40 * ease(t, 5, 7.6) - 880 * ease(t, 7.75, 9.3) + 40 * ease(t, 9.3, 11)


def body(t):
    """Joints of a dancer. Order: head neck shL shR elL elR wrL wrR hipL hipR knL knR anL anR."""
    u, x, g = U, centre(t), GROUND
    v = (centre(t + .03) - centre(t - .03)) / .06
    walk = min(1, abs(v) / PACE)
    p = centre(t) / STRIDE * math.pi * .5
    beat = abs(math.sin(math.pi * t)) * .16 * (1 - walk)
    lean = np.clip(v / 6000, -.22, .22)
    hip = np.array([x, g - (4.0 - beat) * u])
    neck = hip + np.array([lean * 2.4 * u + math.sin(math.pi * t) * .16 * u, -2.45 * u])
    head = neck + np.array([lean * .5 * u, -.78 * u])
    shl, shr = neck + [-.82 * u, .12 * u], neck + [.82 * u, .12 * u]
    hl, hr = hip + [-.42 * u, 0], hip + [.42 * u, 0]

    def limb(o, a, b, l1, l2):
        k = o + np.array([math.sin(a), math.cos(a)]) * l1 * u
        return k, k + np.array([math.sin(b), math.cos(b)]) * l2 * u
    s = math.sin(p) * .46 * walk
    kl, al = limb(hl, s - .10, s - .10 - .35 * walk * (1 - math.sin(p)) * .5, 1.95, 2.0)
    kr, ar = limb(hr, -s + .10, -s + .10 - .35 * walk * (1 + math.sin(p)) * .5, 1.95, 2.0)
    # The arm that lands on 6.0 is what makes the wall answer.
    push = out(t, 5.72, 6.0) * (1 - ease(t, 7.4, 7.9))
    lift = out(t, 9.2, 9.75) * (1 - ease(t, 10.75, 11.1))
    sway = .16 * math.sin(math.pi * t)
    ea = -.35 - s * .8 + sway; eb = -.2 - s * 1.1 + sway
    la = ea * (1 - push) + (-1.62) * push; lb = eb * (1 - push) + (-1.72) * push
    la = la * (1 - lift) - 2.25 * lift; lb = lb * (1 - lift) - 2.75 * lift
    ra = .35 + s * .8 + sway; rb = .2 + s * 1.1 + sway
    ra = ra * (1 - lift) + 2.25 * lift; rb = rb * (1 - lift) + 2.75 * lift
    el, wl = limb(shl, la, lb, 1.35, 1.3)
    er, wr = limb(shr, ra, rb, 1.35, 1.3)
    return np.array([head, neck, shl, shr, el, er, wl, wr, hl, hr, kl, kr, al, ar])


BONES = [(1, 2, .3), (1, 3, .3), (2, 4, .3), (3, 5, .3), (4, 6, .24), (5, 7, .24), (2, 8, .45), (3, 9, .45),
         (1, 8, .5), (1, 9, .5), (8, 9, .4), (8, 10, .38), (9, 11, .38), (10, 12, .28), (11, 13, .28), (0, 1, .22)]


def body_field(t):
    """Signed distance in pixels from every cell to the silhouette."""
    j = body(t)
    d = np.hypot(*(GRID - j[0]).T) - 58 * U / 108
    for a, b, r in BONES:
        v = j[b] - j[a]
        q = np.clip(((GRID - j[a]) @ v) / max(v @ v, 1e-6), 0, 1)
        d = np.minimum(d, np.hypot(*(GRID - j[a] - q[:, None] * v).T) - r * U)
    return d


# ---------------------------------------------------------------- code that moves, then a name
T_FREE, T_HOME = 11.0, 14.0


@lru_cache(1)
def flow():
    """Positions on a 120 Hz clock, so the picture is the same however it is sampled."""
    p = GRID.copy(); track = [p.copy()]
    for i in range(int((T_HOME + 1.4 - T_FREE) * 120)):
        t = i / 120
        x, y = p[:, 0] / 330, p[:, 1] / 330
        a = t * .9
        vx = np.cos(y * 1.7 + a) + .7 * np.cos(y * 3.1 - x * 1.3 + a * 1.4)
        vy = np.sin(x * 1.5 - a) + .7 * np.sin(x * 2.7 + y * 1.1 - a)
        # leaves along the arms raised at 11.0
        g = out(t, -.05, .5 + 1) * (1 + 1.5 * bump(t - 1.5, .28))
        d = GRID - np.array([470, 1080] if V else [560, 420]); d = d / (np.hypot(*d.T)[:, None] + 60)
        burst = 900 * math.exp(-t * 4.2)
        p = p + (np.stack([vx, vy], 1) * 300 * g * (.65 + .7 * R1[:, None]) + d * burst) / 120
        track.append(p.copy())
    return np.array(track)


def flow_at(t):
    f = flow(); k = np.clip((t - T_FREE) * 120, 0, len(f) - 1.001); i = int(k)
    return f[i] + (f[i + 1] - f[i]) * (k - i)


class Logo:
    """The Arteknov logo, from brand/arteknov-white.svg (absolute M L Q C Z only), centred at x, y."""
    def __init__(self, wide, x, y):
        d = re.search(r' d="([^"]+)"', (HERE / "brand/arteknov-white.svg").read_text())[1]
        p = sk.Path(); p.setFillType(sk.PathFillType.kEvenOdd)
        for verb, nums in re.findall(r"([MLQCZ])([^MLQCZ]*)", d):
            getattr(p, {"M": "moveTo", "L": "lineTo", "Q": "quadTo", "C": "cubicTo", "Z": "close"}[verb])(*map(float, nums.split()))
        b = p.computeTightBounds(); k = wide / b.width()
        self.path = sk.Path()
        p.transform(sk.Matrix.MakeAll(k, 0, x - b.centerX() * k, 0, k, y - b.centerY() * k, 0, 0, 1), self.path)
        b = self.path.computeTightBounds(); self.ink = (b.left(), b.top(), b.right(), b.bottom())


@lru_cache(1)
def home():
    """Give every cell a place inside the logo, sorted so paths cross little."""
    mark = Logo(*((900, W / 2, 800) if V else (960, W / 2, 430)))
    l, tp, r, b = mark.ink

    def inside(step):
        xs, ys = np.meshgrid(np.arange(l + step / 2, r, step), np.arange(tp + step / 2, b, step))
        return [(x, y) for x, y in zip(xs.ravel(), ys.ravel()) if mark.path.contains(float(x), float(y))]
    # the largest spacing that still seats every cell, so few seats stay empty
    step = next(k for k in np.arange(16, 4, -.1) if len(inside(k)) >= N)
    step = next(k for k in np.arange(step + .1, step - .005, -.01) if len(inside(k)) >= N)
    q = inside(step); best = np.array(q)[np.linspace(0, len(q) - 1, N).astype(int)]
    src = flow_at(T_HOME)
    dst = np.empty_like(best)
    so = np.argsort(src[:, 0]); do = np.argsort(best[:, 0], kind="stable")
    for k in np.array_split(np.arange(N), 48):
        a, c = so[k], do[k]
        dst[a[np.argsort(src[a, 1])]] = best[c[np.argsort(best[c, 1])]]
    return dst, float(step), mark


# ---------------------------------------------------------------- type
def ink(c, path, alpha=1., color=(255, 255, 255)):
    if alpha > .003:
        c.drawPath(path, sk.Paint(AntiAlias=True, Color=sk.Color(*map(int, color), int(255 * min(1, alpha)))))


def clip_word(c, text, x, base, size, rise, alpha=1., color=(255, 255, 255)):
    """rise 0 is in place, 1 is just below its slot, -1 just above it."""
    if abs(rise) >= 1: return
    p = shape(BEBAS, text).place(size, x, base)
    c.save(); c.clipRect(sk.Rect.MakeLTRB(0, base - size * .74, W, base + size * .02), doAntiAlias=True)
    c.translate(0, rise * size * .78); ink(c, p.path, alpha, color); c.restore()


def width(text, size=SIZE): return shape(BEBAS, text).width(size)


def service(c, t, a, b, text, x=120, y=960):
    k = out(t, a, a + .3) * (1 - ease(t, b - .2, b))
    if k <= 0: return
    n = max(1, int(round(len(text) * ph(t, a, a + .45))))
    c.drawRect(sk.Rect.MakeXYWH(x, y - 27, 14, 28), sk.Paint(Color=sk.Color(15, 206, 131, int(255 * k))))
    if text[:n].strip(): ink(c, shape(MONO, text[:n]).place(40, x + 34, y).path, k)


BASE = 605


# Reel lines: text, size, baseline, enters, leaves, colour. A line that replaces another takes its slot.
REEL = [("ESTO", 300, 800, -.5, 3.62, WHITE), ("ES", 300, 1040, -.2, 1.72, WHITE), ("ERA", 300, 1040, 1.72, 3.66, GREEN),
        ("UN MURO", 300, 1280, 0, 3.7, WHITE), ("TE", 250, 510, 4.25, 7.6, WHITE), ("VE", 250, 707, 4.35, 5.76, WHITE),
        ("RESPONDE", 250, 707, 5.76, 7.64, GREEN), ("TE SIGUE", 250, 510, 8.7, 10.72, WHITE), ("CON LUZ", 250, 707, 8.82, 10.76, WHITE),
        ("NUNCA", 300, 890, 11.4, 13.6, WHITE), ("SE REPITE", 300, 1130, 11.52, 13.64, WHITE)]
LEFT = 90
LABELS = [(2.2, 3.95, "Video mapping"), (4.75, 5.98, "Visión artificial"), (6.12, 7.9, "Instalaciones interactivas"),
          (9.35, 11, "Diseño lumínico"), (12, 13.95, "Arte generativo")]


def reel_words(c, t):
    for text, size, base, a, b, color in REEL:
        if a <= t < b + .4:
            swap = text in ("ERA", "RESPONDE")
            k = ease(t, a, a + .28) if swap else out(t, a, a + .45)
            clip_word(c, text, LEFT, base, size, 1 - k - ease(t, b, b + (.28 if text in ("ES", "VE") else .36)), color=color)
    for a, b, text in LABELS: service(c, t, a, b, text, x=LEFT, y=272)


def reel_quiet(t, pts):
    q = np.zeros(len(pts))
    rows = [(base - size * .7, base, LEFT + width(text, size), out(t, a - .1, a + .3) * (1 - ease(t, b, b + .36)))
            for text, size, base, a, b, _ in REEL]
    rows += [(240, 278, LEFT + 34 + shape(MONO, x).width(40), out(t, a - .1, a + .2) * (1 - ease(t, b - .2, b))) for a, b, x in LABELS]
    for top, bottom, right, g in rows:
        if g > 0:
            dx = np.maximum(np.maximum(LEFT - 14 - pts[:, 0], pts[:, 0] - right - 14), 0)
            dy = np.maximum(np.maximum(top - 12 - pts[:, 1], pts[:, 1] - bottom - 12), 0)
            q = np.maximum(q, g * np.exp(-(np.hypot(dx, dy) / 28) ** 2))
    return q


def words(c, t):
    if V: return reel_words(c, t)
    sp = width("A A") - width("AA")
    # A. One verb changes. The phrase holds, the wall does not.
    if t < 4.2:
        k = ease(t, 1.72, 2.0); leave = ease(t, 3.62, 3.98)
        k2 = ease(t, 1.62, 1.88); wv = width("ES") * (1 - k2) + width("ERA") * k2
        total = width("ESTO") + sp + wv + sp + width("UN MURO")
        x = (W - total) / 2
        enter = 1 - out(t, .05, .5)
        clip_word(c, "ESTO", x, BASE, SIZE, enter - leave)
        x2 = x + width("ESTO") + sp
        if t < 2.0: clip_word(c, "ES", x2, BASE, SIZE, (1 - out(t, .13, .58)) - k)
        if t > 1.72: clip_word(c, "ERA", x2, BASE, SIZE, 1 - k - leave, color=GREEN)
        clip_word(c, "UN MURO", x2 + wv + sp, BASE, SIZE, 1 - out(t, .21, .66) - leave)
    # B. TE stays, the second word takes on more.
    if 4 < t < 8:
        x, k, leave = 120, ease(t, 5.76, 6.0), ease(t, 7.6, 7.9)
        clip_word(c, "TE", x, BASE, SIZE, 1 - out(t, 4.25, 4.65) - leave)
        x2 = x + width("TE") + sp
        clip_word(c, "VE", x2, BASE, SIZE, 1 - out(t, 4.35, 4.75) - k)
        if t > 5.76: clip_word(c, "RESPONDE", x2, BASE, SIZE, 1 - k - leave, color=GREEN)
    # C. The figure has crossed, so the line changes side.
    if 8 < t < 11.2:
        x, leave = 1800 - width("TE SIGUE CON LUZ"), ease(t, 10.72, 11.0)
        for i, (w, off) in enumerate((("TE", ""), ("SIGUE", "TE "), ("CON LUZ", "TE SIGUE "))):
            px = x + (width(off + "A") - width("A") if off else 0)
            clip_word(c, w, px, BASE, SIZE, 1 - out(t, 8.75 + .1 * i, 9.2 + .1 * i) - leave)
    # D.
    if 11 < t < 14.2:
        leave = ease(t, 13.62, 13.95)
        tot = width("NUNCA SE REPITE"); x = (W - tot) / 2
        for i, (w, off) in enumerate((("NUNCA", ""), ("SE", "NUNCA "), ("REPITE", "NUNCA SE "))):
            px = x + (width(off + "A") - width("A") if off else 0)
            clip_word(c, w, px, BASE, SIZE, 1 - out(t, 11.45 + .1 * i, 11.9 + .1 * i) - leave)
    service(c, t, 2.2, 3.95, "Video mapping")
    service(c, t, 4.75, 5.98, "Visión artificial")
    service(c, t, 6.12, 7.9, "Instalaciones interactivas")
    service(c, t, 9.35, 11, "Diseño lumínico", x=1800 - 34 - shape(MONO, "Diseño lumínico").width(40))
    service(c, t, 12, 13.95, "Arte generativo")


def quiet(t, pts):
    """Leave a dark, still place under the line being read."""
    if V: return reel_quiet(t, pts)
    def box(l, r, a):
        dx = np.maximum(np.maximum(l - pts[:, 0], pts[:, 0] - r), 0)
        dy = np.maximum(np.abs(pts[:, 1] - 540) - 90, 0)
        return a * np.exp(-(np.hypot(dx, dy) / 46) ** 2)
    q = np.zeros(len(pts))
    if t < 4.2: q = np.maximum(q, box(440, 1480, out(t, 0, .4) * (1 - ease(t, 3.6, 4))))
    if 4 < t < 8:
        q = np.maximum(q, box(100, 130 + width("TE VE") + (width("TE RESPONDE") - width("TE VE")) * ease(t, 5.7, 6),
                              out(t, 4.1, 4.5) * (1 - ease(t, 7.6, 7.95))))
    if 8.4 < t < 11.2: q = np.maximum(q, box(1790 - width("TE SIGUE CON LUZ"), 1820, out(t, 8.6, 9) * (1 - ease(t, 10.7, 11))))
    if 11 < t < 14.2: q = np.maximum(q, box(420, 1500, out(t, 11.3, 11.8) * (1 - ease(t, 13.6, 14))))
    for a, b, l, r in ((2.1, 3.95, 110, 500), (4.7, 7.9, 110, 830), (9.25, 11, 1380, 1810), (11.9, 13.95, 110, 550)):
        g = out(t, a, a + .3) * (1 - ease(t, b - .2, b))
        if g > 0:
            dx = np.maximum(np.maximum(l - pts[:, 0], pts[:, 0] - r), 0); dy = np.maximum(np.abs(pts[:, 1] - 947) - 26, 0)
            q = np.maximum(q, g * np.exp(-(np.hypot(dx, dy) / 26) ** 2))
    return q


# ---------------------------------------------------------------- the wall
def cells(t):
    """position, size, lift, brightness 0-1, colour"""
    x, y = GRID.T
    pos, size = GRID.copy(), np.full(N, C - 3.)
    col = np.tile(WHITE, (N, 1)); lift = np.zeros(N)
    lum = .085 + .035 * R1
    lum *= out(t, -.35 if V else 0, .9)   # a reel needs a first frame

    # A. projected facade: a front leaves the changed verb, then shapes turn on the beat
    a = 1 - ease(t, 3.7, 4.2)
    if t >= 1.95 and a > 0:
        r = np.hypot(x - (260 if V else 860), (y - (940 if V else 540)) * 1.15); front = (t - 1.97) * 1900
        on = np.clip((front - r) / 110, 0, 1)
        edge = bump(r - front, 95)
        bx, by = np.floor(x / 120), np.floor(y / 120)
        k = (t - 2) * 2; i = math.floor(k); f = out(k - i, 0, .55)
        def pat(n):
            n %= 4
            if n == 0: return ((bx + by) % 2)
            if n == 1: return (np.floor((x + y) / 120) % 3 == 0) * 1.
            if n == 2: return (np.floor(np.maximum(abs(x - W / 2), abs(y - H / 2)) / 90) % 2)
            return (np.floor((x - y) / 150) % 2 == 0) * 1.
        m = pat(i - 1) * (1 - f) + pat(i) * f
        lift = lift + a * (on * m * .55 + edge * .8)
        lum = lum + a * (on * m * (.42 + .3 * R1) + edge * .6)
        tint = ((np.floor(x / 240) + np.floor(y / 180) + i) % 5 == 0) * on * a
        col = col + (BLUE - col) * tint[:, None]

    # B, C. the wall reads the body
    pres = out(t, 4, 4.4) * (1 - ease(t, 10.95, 11.2))
    if 3.9 < t < 11.3:
        d = body_field(t); inside = 1 / (1 + np.exp(np.clip(d / 7, -40, 40)))
        near = np.exp(-np.maximum(d, 0) / 70)
        trail = np.zeros(N)
        for q in (1, 2, 3):
            dd = body_field(t - .11 * q); trail = np.maximum(trail, (dd < 0) * (.42 - .1 * q))
        lift = lift + pres * (.5 * inside + .16 * near)
        lum = lum + pres * (.8 * inside + .14 * near + trail * (1 - inside))
        col = col + (BLUE - col) * (trail * (1 - inside) * 2.2 * pres).clip(0, 1)[:, None]
        # each touch on the beat sends a ring from the hand
        for hit, amp in ((6.0, 1.), (6.5, .55), (7.0, .8), (7.5, .5)):
            if hit <= t < hit + 1.3:
                o = body(hit)[6]; r = np.hypot(x - o[0], y - o[1]); s = t - hit
                ring = bump(r - s * 1350, 75) * amp * math.exp(-s * 1.3)
                lift = lift + ring * .8; lum = lum + ring * .8
                col = col + (GREEN - col) * (ring * (1 - inside)).clip(0, 1)[:, None]
        # C. three beams keep the figure
        lum = lum + beams_on(t, x, y) * (.24 if V else .5)
    q = quiet(t, pos)
    lift = lift * (1 - q); lum = lum * (1 - .93 * q)

    # D. the same cells leave the grid
    if t > T_FREE:
        go = out(t, T_FREE, T_FREE + .35)
        pos = flow_at(t)
        size = size + (9 + 9 * R2 - size) * go
        fl = .25 + .75 * R2 ** 1.5
        lum = lum * (1 - go) + go * fl
        pick = (R1 > .82) * 1. + (R1 < .12) * 2.
        dc = np.where((pick == 1)[:, None], BLUE, np.where((pick == 2)[:, None], GREEN, WHITE))
        col = col + (dc - col) * go; lift = lift * (1 - go)
        lum = lum * (1 - .93 * quiet(t, pos))
    # E. and become the name
    if t > T_HOME - .35:
        dst, step, mark = home(); l, _, r, _ = mark.ink
        delay = (dst[:, 0] - l) / (r - l) * .35 + .12 * R1
        k = ph(t, T_HOME - .3 + delay, T_HOME + .42 + delay); k = k * k * (3 - 2 * k); k = 1 - (1 - k) ** 1.6
        side = np.stack([-(dst - pos)[:, 1], (dst - pos)[:, 0]], 1) * (.22 * np.sin(math.pi * k) * (R2 - .5))[:, None]
        pos = pos + (dst - pos) * k[:, None] + side
        size = size + (step * 1.06 - size) * k
        lum = lum + (1 - lum) * k; col = col + (WHITE - col) * k[:, None]
        # keep only what the letters need at the edge
        lum = lum * (1 - ease(t, 15.05, 15.3))
    return pos, size, lift, np.clip(lum, 0, 1), col


def beam_geo(t):
    j = body(t); tgt = (j[8] + j[9]) / 2
    for i, x0 in enumerate((60, 540, 1020) if V else (260, 960, 1660)):
        lag = body(t - .05 * (i + 1)); tg = (lag[8] + lag[9]) / 2
        yield np.array([x0, -80.]), tg + [0, 150], 200


def beam_level(t): return out(t, 7.98, 8.2) * (1 - ease(t, 10.85, 11.1)) * (.86 + .14 * math.exp(-((t * 2) % 1) * 5))


def beams_on(t, x, y):
    g = beam_level(t)
    if g <= 0: return 0
    s = np.zeros(N)
    for o, e, w in beam_geo(t):
        v = e - o; L = np.hypot(*v); v = v / L
        a = (x - o[0]) * v[0] + (y - o[1]) * v[1]; b = abs(-(x - o[0]) * v[1] + (y - o[1]) * v[0])
        hw = 18 + (w - 18) * np.clip(a / L, 0, 1.2)
        s += np.clip((hw - b) / 26, 0, 1) * (.35 + .4 * np.clip(a / L, 0, 1))
    return s * g


def draw_wall(c, t):
    pos, size, lift, lum, col = cells(t)
    cx, cy = W / 2, H / 2
    # blocks lean outward, so painting from the rim to the middle hides exactly what it should
    order = np.argsort(-np.hypot(pos[:, 0] - cx, pos[:, 1] - cy), kind="stable")
    rgb = np.clip(col * lum[:, None], 0, 255).astype(int)
    side = (rgb * .34).astype(int)
    p = sk.Paint(AntiAlias=True)
    prev = flow_at(t - .035) if T_FREE + .05 < t < T_HOME - .2 else None
    if prev is not None:
        now = flow_at(t); q = 1 - .93 * quiet(t, pos)
        c.save()
        line = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeCap=sk.Paint.kRound_Cap)
        for i in range(N):
            line.setStrokeWidth(float(size[i] * .55)); line.setColor(sk.Color(*map(int, rgb[i])))
            line.setAlpha(int(150 * q[i])); c.drawLine(*map(float, prev[i]), *map(float, now[i]), line)
        c.restore()
    for i in order:
        if lum[i] < .004: continue
        h = size[i] / 2; x, y = pos[i]; z = lift[i]
        l, tt, r, b = x - h, y - h, x + h, y + h
        if z > .01:
            s = 1 + .17 * z
            L, T, R, B = cx + (l - cx) * s, cy + (tt - cy) * s, cx + (r - cx) * s, cy + (b - cy) * s
            p.setColor(sk.Color(*map(int, side[i])))
            for a in (((l, tt), (L, T), (L, B), (l, b)) if L > l else ((r, tt), (R, T), (R, B), (r, b)),
                      ((l, tt), (L, T), (R, T), (r, tt)) if T > tt else ((l, b), (L, B), (R, B), (r, b))):
                c.drawPath(sk.Path.Polygon([sk.Point(*map(float, q)) for q in a], True), p)
            l, tt, r, b = L, T, R, B
        p.setColor(sk.Color(*map(int, rgb[i]))); c.drawRect(sk.Rect.MakeLTRB(*map(float, (l, tt, r, b))), p)
    # lit air
    g = beam_level(t) if 7.9 < t < 11.2 else 0
    if g > 0:
        for o, e, w in beam_geo(t):
            v = e - o; L = np.hypot(*v); v = v / L; n = np.array([-v[1], v[0]]); f = o + v * L * 1.18
            path = sk.Path.Polygon([sk.Point(*map(float, q)) for q in (o - n * 16, o + n * 16, f + n * w, f - n * w)], True)
            sh = sk.GradientShader.MakeLinear([sk.Point(*map(float, o)), sk.Point(*map(float, f))],
                                              [sk.Color(190, 208, 255, int((80 if V else 105) * g)), sk.Color(105, 143, 255, int((5 if V else 14) * g))])
            c.drawPath(path, sk.Paint(AntiAlias=True, Shader=sh, BlendMode=sk.BlendMode.kPlus,
                                      MaskFilter=sk.MaskFilter.MakeBlur(sk.kNormal_BlurStyle, 7)))


def tracking(c, t):
    """What the camera reads: landmarks and links over the figure."""
    k = out(t, 4.6, 4.9) * (1 - ease(t, 7.75, 8.05))
    if k <= 0: return
    j = body(t); a = int(255 * k)
    line = sk.Paint(AntiAlias=True, Color=sk.Color(15, 206, 131, a), StrokeWidth=5, Style=sk.Paint.kStroke_Style)
    links = [(0, 1), (2, 3), (2, 4), (4, 6), (3, 5), (5, 7), (2, 8), (3, 9), (8, 9), (8, 10), (10, 12), (9, 11), (11, 13)]
    for n, (p, q) in enumerate(links):
        f = out(t, 4.6 + .03 * n, 4.85 + .03 * n); e = j[p] + (j[q] - j[p]) * f
        c.drawLine(*map(float, j[p]), *map(float, e), line)
    for n, q in enumerate(j):
        s = out(t, 4.55 + .03 * n, 4.8 + .03 * n)
        c.drawCircle(*map(float, q), 12 * s, sk.Paint(AntiAlias=True, Color=sk.Color(0, 0, 0, a)))
        c.drawCircle(*map(float, q), 8 * s, sk.Paint(AntiAlias=True, Color=sk.Color(15, 206, 131, a)))


def picture(i, samples=4):
    acc = np.zeros((H, W, 3), np.float32)
    surf = np.zeros((H, W, 4), np.uint8)
    moving = i / FPS > .9 and i / FPS < 15.4
    n = samples if moving else 1
    for s in range(n):
        t = (i + ((s + .5) / n - .5) * .45) / FPS if n > 1 else i / FPS
        can = sk.Surface(surf, colorType=sk.kRGBA_8888_ColorType).getCanvas()
        can.clear(sk.ColorBLACK); draw_wall(can, max(t, 0)); tracking(can, t)
        acc += surf[..., :3]
    base = np.clip(acc / n + .5, 0, 255).astype(np.uint8)
    surf[..., :3] = base; surf[..., 3] = 255
    can = sk.Surface(surf, colorType=sk.kRGBA_8888_ColorType).getCanvas()
    t = i / FPS
    words(can, t)
    if t > 15:
        _, _, mark = home(); ink(can, mark.path, ease(t, 15.0, 15.25))
        tag = [("Experiencias inmersivas", 1165), ("y sistemas en tiempo real", 1220)] if V else \
              [("Experiencias inmersivas y sistemas en tiempo real", 795)]
        for text, y in tag: ink(can, shape(MONO, text).place(40, W / 2, y, align=.5, center_ink=not V).path, ease(t, 15.4, 15.75))
        b = shape(MONO, "arteknov.com").place(40, W / 2, 1315 if V else 865, align=.5, center_ink=True)
        ink(can, b.path, ease(t, 15.9, 16.2), GREEN)
    return surf[..., :3].copy()


def job(i): return picture(i).tobytes()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--movie"); ap.add_argument("--sheet"); ap.add_argument("--vertical", action="store_true")
    ap.add_argument("--at", type=float, nargs="*"); a = ap.parse_args()
    if a.sheet:
        import cv2
        ts = a.at or [.9, 1.85, 2.2, 3.3, 4.3, 5.4, 6.15, 7.2, 8.3, 10.2, 11.15, 12.8, 14.1, 14.6, 15.15, 17]
        im = [cv2.resize(picture(round(t * FPS)), (W // 2, H // 2), interpolation=cv2.INTER_AREA) for t in ts]
        n = 4 if V else 2
        while len(im) % n: im.append(im[0] * 0)
        Path(a.sheet).parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(a.sheet, np.vstack([np.hstack(im[k:k + n]) for k in range(0, len(im), n)])[..., ::-1])
    if a.movie:
        Path(a.movie).parent.mkdir(parents=True, exist_ok=True)
        flow(); home()
        enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-threads", "2",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart", a.movie], stdin=subprocess.PIPE)
        with Pool(4) as pool:
            for k, b in enumerate(pool.imap(job, range(FPS * SECONDS), chunksize=2)):
                enc.stdin.write(b)
                if k % 180 == 0: print(k, flush=True)
        enc.stdin.close()
        if enc.wait(): raise SystemExit("encode failed")


if __name__ == "__main__": main()

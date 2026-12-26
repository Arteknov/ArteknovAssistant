"""Original synthesized score and effects for the film. 120 bpm, so a beat is 30 frames.
  python score.py out/score.wav
"""
import sys, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
SR, SEC = 48000, 18
N = SR * SEC; rng = np.random.default_rng(3)
music, fx, send = (np.zeros((N, 2)) for _ in range(3))
def flt(x, f, kind): return sosfilt(butter(2, f, kind, fs=SR, output="sos"), x, axis=0)
def tt(d): return np.arange(int(d * SR)) / SR
def put(bus, x, t, g=1., pan=0., wet=0.):
    i = int(round(t * SR))
    if i < 0: x = x[-i:]; i = 0
    x = x[:N - i]; a = (pan + 1) * np.pi / 4
    st = np.stack([x * np.cos(a), x * np.sin(a)], 1) * g * 1.414 if x.ndim == 1 else x * g
    bus[i:i + len(x)] += st; send[i:i + len(x)] += st * wet
def kick():
    t = tt(.42); return np.sin(2 * np.pi * (46 * t + 95 / 32 * (1 - np.exp(-32 * t)))) * np.exp(-t * 8) + rng.normal(size=len(t)) * np.exp(-t * 500) * .15
def hat(d): t = tt(.12); return flt(rng.normal(size=len(t)), 7500, "high") * np.exp(-t * d)
def clap():
    t = tt(.3); e = sum(np.exp(-np.maximum(t - o, 0) * (150 if o < .02 else 20)) * (t >= o) for o in (0, .01, .022))
    return flt(rng.normal(size=len(t)), [900, 5200], "band") * e
def saw(f, t, k=14): return sum(np.sin(2 * np.pi * f * h * t) / h for h in range(1, k) if f * h < 16000)
mid = lambda m: 440 * 2 ** ((m - 69) / 12)
def pluck(m, d=.4):
    t = tt(d); f = mid(m); return (np.sin(2 * np.pi * f * t + 2.2 * np.exp(-t * 14) * np.sin(4 * np.pi * f * t))) * np.exp(-t * 9)
def impact():
    t = tt(1.6); return np.sin(2 * np.pi * (34 * t + 3 * (1 - np.exp(-t * 14)))) * np.exp(-t * 2.6) + flt(rng.normal(size=len(t)), 2200, "low") * np.exp(-t * 9) * .7
def rise(d, lo=400, hi=7000):
    t = tt(d); n = rng.normal(size=len(t)); a, b = flt(n, lo, "high"), flt(n, hi, "high"); x = t / d
    return (a * (1 - x) + b * x) * x ** 2.6
def tick(f=2600): t = tt(.05); return np.sin(2 * np.pi * f * t) * np.exp(-t * 110)

# harmony: Dm, Bb, F, C feel, two bars held under the wall, then moving
chords = [(0, 4, (38, 50, 57, 62)), (4, 6, (34, 50, 58, 65)), (6, 8, (41, 53, 57, 60)), (8, 9.5, (38, 53, 57, 62)),
          (9.5, 11, (36, 52, 55, 64)), (11, 12.5, (34, 53, 58, 62)), (12.5, 14, (36, 55, 60, 64)), (14.5, 18, (38, 50, 57, 62, 65))]
for a, b, notes in chords:
    d = b - a + .35; t = tt(d); env = np.minimum(1, t / .12) * np.minimum(1, (d - t) / .34)
    if b == 18: env *= np.exp(-t * .75)
    for ch in (0, 1):
        x = sum(saw(mid(m) * (1 + .0022 * (ch - .5) * (k - 1)), t, 9) for k, m in enumerate(notes[1:])) / len(notes)
        s = np.zeros((len(t), 2)); s[:, ch] = flt(x, 520 if a < 4 else 1100, "low") * env
        put(music, s, a, .16, wet=.35)
    if a >= 4 or b == 18:
        put(music, np.sin(2 * np.pi * mid(notes[0]) * t) * env, a, .2)
arp = {4: (62, 65, 70, 74), 6: (60, 65, 69, 72), 8: (62, 65, 69, 74), 9.5: (60, 64, 67, 72), 11: (62, 65, 70, 77), 12.5: (64, 67, 72, 76)}
for i in range(int(4 / .125), int(13.75 / .125)):
    t = i * .125; key = max(k for k in arp if k <= t)
    if t >= 11 or i % 4 != 3: put(music, pluck(arp[key][(i * 3) % 4] + (12 if t >= 11 and i % 5 == 0 else 0)), t, .10 if i % 4 else .14, .55 * np.sin(i * 1.7), .3)
side = np.ones(N)
for i in range(4, 28):
    t = i * .5
    if t in (10.5, 13.5): continue
    put(music, kick(), t, .62); j = int(t * SR); e = 1 - .55 * np.exp(-tt(.5) * 9); side[j:j + len(e)] = np.minimum(side[j:j + len(e)], e)
    if t >= 4: put(music, hat(45), t + .25, .10, .25)
    if t >= 6:
        put(music, hat(90), t + .125, .045, -.3); put(music, hat(90), t + .375, .05, -.3)
        if i % 2: put(music, clap(), t, .16, wet=.2)
# the picture, on the picture's clock
for k, t in enumerate((.12, .2, .28)): put(fx, tick(1500 - 200 * k), t, .10, wet=.3)
put(fx, rise(1.1), .9, .16); put(fx, impact(), 2.0, .75, wet=.3)
for k, t in enumerate((2.5, 3.0, 3.5)):
    n = tt(.16); put(fx, flt(rng.normal(size=len(n)), [250, 1600], "band") * np.exp(-n * 32), t, .5, (-.6, .6, 0)[k], .25)
for k in range(14): put(fx, tick(2400 + 90 * k), 4.58 + .03 * k, .07, .5, .2)          # landmarks
for t, g in ((6, 1), (6.5, .55), (7, .8), (7.5, .5)):                                       # hand on the wall
    n = tt(.9); f = 220 + 520 * np.exp(-n * 5); put(fx, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-n * 6), t, .30 * g, .1, .5)
put(fx, impact(), 6, .35)
for k, t in enumerate((7.98, 8.03, 8.08)):                                                   # three lamps
    n = tt(.25); put(fx, flt(rng.normal(size=len(n)), 1800, "high") * np.exp(-n * 60) + np.sin(2 * np.pi * 110 * n) * np.exp(-n * 24), t, .30, (-.7, 0, .7)[k], .35)
n = tt(1.4); w = flt(rng.normal(size=len(n)), [300, 1400], "band") * np.sin(np.pi * n / 1.4) ** 2; p = (.6 - 1.2 * n / 1.4 + 1) * np.pi / 4
put(fx, np.stack([w * np.cos(p), w * np.sin(p)], 1), 7.8, .35)
put(fx, rise(.8), 10.2, .16); put(fx, impact(), 11, .7, wet=.3)
for k in range(70):                                                                         # cells find their place
    x = (k / 70) ** .8; put(fx, tick(1700 + 1500 * rng.random()), 13.75 + 1.1 * x, .055, 1.4 * x - .7, .25)
put(fx, rise(.9, 700, 8000), 13.6, .15); put(fx, impact(), 14.5, .55, wet=.4)
for k, m in enumerate((74, 77, 81)): put(fx, pluck(m, 1.4), 15.5 + .08 * k, .10, .3 * (k - 1), .6)

ir = rng.normal(size=(int(1.9 * SR), 2)) * np.exp(-tt(1.9) * 3.6)[:, None]; ir = flt(ir, [250, 6000], "band"); ir /= np.sqrt((ir ** 2).sum(0))
wet = np.stack([fftconvolve(send[:, c], ir[:, c])[:N] for c in (0, 1)], 1)
mix = music * side[:, None] + fx + wet * .5
mix = np.tanh(flt(mix, 28, "high") * 1.25)
fade = np.ones(N); m = int(.9 * SR); fade[-m:] = np.cos(np.linspace(0, np.pi / 2, m)) ** 2; mix *= fade[:, None]
mix *= .8 / abs(mix).max()
with wave.open(sys.argv[1], "wb") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((mix * 32767).astype("<i2").tobytes())

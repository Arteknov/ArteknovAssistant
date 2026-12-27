"""Música original, 96 BPM, 20 s en bucle exacto. Parte del patrón de la demo de la página de cursos.
  python musica.py salida.wav"""
import sys, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
SR, D = 48000, 20; N = SR * D; B = 60 / 96; rng = np.random.default_rng(9)
bus, env = np.zeros((N, 2)), np.zeros((N, 2))
tt = lambda d: np.arange(int(d * SR)) / SR
def flt(x, f, k): return sosfilt(butter(2, f, k, fs=SR, output="sos"), x, axis=0)
def put(x, t, g, pan=0., wet=0.):
    a = (pan + 1) * np.pi / 4; st = np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.414 * g if x.ndim == 1 else x * g
    i = (int(round(t * SR)) + np.arange(len(st))) % N          # las colas vuelven al inicio: bucle sin salto
    np.add.at(bus, i, st); np.add.at(env, i, st * wet)
t = tt(.42); kick = np.sin(2 * np.pi * (44 * t + 96 / 26 * (1 - np.exp(-26 * t)))) * np.exp(-t * 7.5)
t = tt(.07); hat = flt(rng.normal(size=len(t)), 6200, "high") * np.exp(-t * 85)
t = tt(.25); snap = flt(rng.normal(size=len(t)), [1400, 6000], "band") * np.exp(-t * 26)
def saw(f, t, top): return sum(np.sin(2 * np.pi * f * h * t) / h for h in range(1, int(top / f) + 1))
NOTE = [41.2, 41.2, 32.7, 36.71, 41.2, 48.99, 32.7, 36.71]          # E E C D E G C D
CH = [(164.8, 246.9, 392.), (164.8, 246.9, 440.), (130.8, 246.9, 329.6), (146.8, 220., 369.9)]
for b in range(32):
    put(kick, b * B, .78); put(hat, (b + .5) * B, .11, .25)
    if b >= 8: put(hat, (b + .25) * B, .045, -.35); put(hat, (b + .75) * B, .055, -.35)
    if b >= 8 and b % 4 == 2: put(snap, b * B, .13, 0, .5)
    if b % 4 == 2: put(np.sin(2 * np.pi * 82.4 * tt(.4)) * np.exp(-tt(.4) * 7), (b + .5) * B, .16)
for c in range(8):
    t = tt(4 * B + .25); e = np.minimum(1, t / .02) * np.minimum(1, (t[-1] - t) / .25 + 1e-6) * (.45 + .55 * np.exp(-t * 1.1))
    put(flt(saw(NOTE[c], t, 700), 260, "low") * e, c * 4 * B, .24)
    e = np.minimum(1, t / .9) * np.minimum(1, (t[-1] - t) / .5 + 1e-6)
    for k, f in enumerate(CH[c % 4]):
        put(flt(saw(f * (1 + .0018 * (k - 1)), t, 3500), 700 + 160 * c % 800, "low") * e, c * 4 * B, .04, (-.7, .7, 0)[k], .6)
    w = tt(1.6); put(np.sin(2 * np.pi * (36 * w + 3 * (1 - np.exp(-9 * w)))) * np.exp(-w * 2.6), c * 4 * B, .5, 0, .2)   # la onda que empuja la superficie
for s in range(4):                                              # la obra entra por esquirlas: 3.1 a 5 s de cada tramo
    for k in range(34):
        x = (k + rng.random()) / 34; w = tt(.09); f = 1500 + 3800 * rng.random()
        put((np.sin(2 * np.pi * f * w) + .5 * np.sin(2 * np.pi * f * 2.76 * w)) * np.exp(-w * 60), s * 5 + 3.1 + 1.8 * x, .028 * np.sin(np.pi * x) + .006, 1.6 * rng.random() - .8, .7)
    w = tt(1.9); x = w / 1.9; put(flt(rng.normal(size=len(w)), [500, 5000], "band") * x ** 2.2 * np.minimum(1, (1 - x) / .03), s * 5 + 3.1, .06, 0, .4)
ir = rng.normal(size=(int(2.4 * SR), 2)) * np.exp(-tt(2.4) * 2.8)[:, None]; ir = flt(ir, [300, 6500], "band"); ir /= np.sqrt((ir ** 2).sum(0))
F = lambda x: np.fft.rfft(x, N, axis=0); wet = np.fft.irfft(F(env) * F(ir), N, axis=0)
duck = 1 - .4 * np.exp(-((np.arange(N) / SR) % B) * 9)
mix = np.tanh((bus * .9 + (wet * .55) * duck[:, None]) * 1.15); mix *= .8 / abs(mix).max()
with wave.open(sys.argv[1], "wb") as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((mix * 32767).astype("<i2").tobytes())

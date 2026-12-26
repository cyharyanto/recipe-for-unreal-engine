"""Quiet outdoor sound, synthesised: wind over open ground, grass and leaves, and a very distant sea. Loops without a seam."""

import wave

import numpy as np

from kit.mesh import PROJECT

sr = 48000
T = 48
n = sr * T
f = np.fft.rfftfreq(n, 1 / sr)
f[0] = 1


def band(lo, hi, slope, seed):
    g = np.random.default_rng(seed)
    s = (g.normal(size=len(f)) + 1j * g.normal(size=len(f))) * f**-slope / (1 + (lo / f) ** 4) / (1 + (f / hi) ** 4)
    x = np.fft.irfft(s, n)
    return x / x.std()


def slow(period, seed, p=1.0):
    g = np.random.default_rng(seed)
    waves = np.zeros(n // 2 + 1, complex)
    for k in range(1, int(T / period) + 1):
        height, phase = g.normal(), g.uniform(0, 6.28)
        waves[k] = height * n / 2 * (np.sin(phase) - 1j * np.cos(phase))
    x = np.fft.irfft(waves, n)
    x = (x - x.min()) / np.ptp(x)
    return x**p


gust = slow(5, 1, 1.4)
out = []
for c in (0, 1):
    wind = band(70, 420, 0.7, 10 + c) * (0.25 + 0.75 * gust)
    leaf = band(1800, 7000, 0.25, 20 + c) * (0.08 + 0.92 * np.roll(gust, sr // 3) ** 1.6) * (0.7 + 0.3 * slow(0.35, 30 + c))
    sea = band(60, 700, 0.5, 40 + c) * (0.35 + 0.65 * slow(7, 50))
    out.append(0.55 * wind + 0.2 * leaf + 0.16 * sea)
x = np.stack(out, 1)
x = x / np.abs(x).max() * 0.5
PROJECT.sound.mkdir(parents=True, exist_ok=True)
with wave.open(str(PROJECT.sound / "ambience.wav"), "wb") as file:
    file.setnchannels(2)
    file.setsampwidth(2)
    file.setframerate(sr)
    file.writeframes((x * 32767).astype("<i2").tobytes())
print("seconds", T, "loop seam jump", abs(x[0] - x[-1]).max().round(4), "rms dB", (20 * np.log10(x.std())).round(1))

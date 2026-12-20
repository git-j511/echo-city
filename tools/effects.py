# SPDX-License-Identifier: MIT

"""Non-musical prop and environment effects for the fictional river town."""

import argparse
import json
import wave
from pathlib import Path

import numpy as np
from numpy import clip, exp, pi, sin

ROOT = Path(__file__).resolve().parents[1]
R = 44100
rng = np.random.default_rng(613267)


def sec(duration):
    return np.arange(round(duration * R)) / R


def rms(y):
    return np.sqrt(np.mean(y * y) + 1e-13)


def level(y):
    return y / rms(y)


def noise(n, lo, hi, k=2):
    x = rng.standard_normal(n)
    hz = np.fft.rfftfreq(n, 1 / R)
    resp = (1 + (hz / hi) ** (k * 2)) ** -0.5
    if lo > 0:
        resp *= (1 + (lo / (hz + 0.05)) ** (k * 2)) ** -0.5
    return level(np.fft.irfft(np.fft.rfft(x) * resp, n))


def sstep(x):
    x = clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def pad(y, start, end):
    t = sec(len(y) / R)
    a = sstep(t / start) * sstep((len(t) / R - t) / end)
    return y * (a if y.ndim == 1 else a[:, None])


def slow(t, n=9):
    return np.interp(t, np.linspace(0, t[-1], n), rng.uniform(0.25, 1, n))


def mix(left, src, start, vol=1, pan=0):
    i = round(R * start)
    n = min(len(src), len(left) - i)
    if n <= 0:
        return
    if src.ndim == 1:
        p = np.clip(np.asarray(pan), -0.98, 0.98)
        w = np.sqrt(np.stack((1 - p, 1 + p), axis=-1))
        if w.ndim > 1:
            w = w[:n]
        left[i : i + n] += src[:n, None] * w * vol
    else:
        left[i : i + n] += src[:n] * vol


def diffuse(src, tr=0.85, early=0.073):
    # Sparse quayside reflections and a diffuse tail in a wide outdoor space.
    dst = np.zeros((len(src) + round(tr * R), 2))
    for ch in range(2):
        imp = np.zeros(round(tr * R))
        imp[0] = 1
        for off, g in [
            (early, 0.19),
            (0.155, 0.13),
            (0.257, 0.075),
            (0.391, 0.06),
            (0.512, 0.022),
        ]:
            j = int((off + rng.uniform(-0.012, 0.012)) * R)
            if 0 < j < len(imp):
                imp[j] = g
        t = sec(tr)
        h = noise(len(t), 120, 2400, k=3) * np.exp(-6 * t / tr) * sstep(t / 0.062)
        imp += h * (0.38 / max(0.01, np.linalg.norm(h)))
        n = len(dst)
        dst[:, ch] = np.fft.irfft(np.fft.rfft(imp, n) * np.fft.rfft(src, n), n)
    return dst


def horn():
    # A single, long, unpitched-in-context pressure-valve blast with a ragged release.
    t = sec(2.46)
    n = len(t)
    press = sstep((t - 0.026) / 0.092) * (1 - sstep((t - 1.875) / 0.165))
    flutter = noise(n, 1.0, 5) * 0.0028 + noise(n, 14, 43) * 0.0007
    pulse = 146.3 * (0.955 + 0.045 * press - 0.011 * t / 2 + flutter) - 7.5 * exp(
        -t / 0.046
    )
    phase = np.cumsum(pulse) * 2 * pi / R
    air = noise(n, 250, 1280)
    raw = (
        0.88 * sin(phase)
        + 0.68 * sin(2 * phase - 0.42)
        + 0.45 * sin(3 * phase + 0.54)
        + 0.15 * sin(4 * phase + 0.21)
        + 0.066 * sin(5 * phase - 0.52)
        + 0.043 * sin(6 * phase + 1.48)
        + 0.03 * sin(7 * phase - 0.4)
        + 0.017 * sin(9 * phase + 0.4)
    )
    raw += (
        0.10 * sin(phase * 1.014 + 0.36)
        + 0.061 * sin(2.017 * phase + 1)
        + 0.031 * air
        + 0.018 * noise(n, 1300, 2500)
    )
    src = np.tanh(0.82 * raw) * press * (0.955 + 0.025 * noise(n, 0, 5))
    src += 0.042 * air * sstep(t / 0.02) * exp(-t / 0.20) + 0.027 * noise(
        n, 360, 1650
    ) * sstep((t - 1.88) / 0.07) * exp(-np.maximum(t - 1.98, 0) / 0.08)
    a = diffuse(src, 1.74, 0.091)
    return a / rms(a[: round(2 * R)])


def ripple(d, amt=1):
    t = sec(d)
    n = len(t)
    x = np.zeros((n, 2))
    for c in [0, 1]:
        # Distant wind pressure, medium surface agitation and small lapping crests.
        x[:, c] += noise(n, 35, 185) * 0.010 + noise(n, 195, 1070) * 0.004
        x[:, c] += noise(n, 740, 4400) * (0.003 + slow(t, 13) * 0.004)
        x[:, c] += (
            0.008
            * noise(n, 220, 1520)
            * (0.5 + 0.5 * sin(4.42 * t + c + slow(t, 7))) ** 2
        )
    for a in np.arange(0.03, d, 0.45):
        u = sec(rng.uniform(0.23, 0.87))
        m = len(u)
        v = noise(m, 380, 2400, 1) * 0.012 * exp(-u * 4) * sstep(u / 0.038)
        mix(x, v, a + rng.uniform(0, 0.22), 0.75, rng.uniform(-0.87, 0.87))
    for j in range(int(d * 72)):
        u = sec(0.065)
        freq = rng.uniform(360, 2500)
        a = rng.uniform(0.0025, 0.020)
        blip = (
            sin(2 * pi * freq * (u + u**2 * 6))
            * exp(-u * rng.uniform(103, 281))
            * sstep(u / 0.001)
        )
        mix(x, blip, rng.uniform(0, d), a, rng.uniform(-0.9, 0.9))
    return x * amt


def distant_gull():
    u = sec(0.82)
    n = len(u)
    f = np.interp(
        u,
        [0, 0.08, 0.18, 0.25, 0.38, 0.5, 0.62, 0.8],
        [799, 986, 1126, 1090, 935, 850, 742, 650],
    )
    ph = np.cumsum(f + 7 * noise(n, 1, 22)) * pi * 2 / R
    return pad(
        (sin(ph) + 0.19 * sin(ph * 2) + 0.045 * noise(n, 830, 2450)) * exp(-u * 2.4),
        0.10,
        0.35,
    )


def bell():
    # Bicycle thumb lever pushing the metal striker into the shell, then bouncing off.
    t = sec(1.61)
    n = len(t)
    x = 0.21 * noise(n, 800, 6900) * exp(-195 * t)
    for f, g, r in [
        (1738, 1, 3.7),
        (1744, 0.46, 3.97),
        (4212, 0.36, 6.7),
        (4206, 0.29, 9.8),
        (6810, 0.15, 11),
        (8287, 0.11, 17.4),
        (9569, 0.059, 27),
    ]:
        x += g * sin(2 * pi * f * t + 0.12) * exp(-t * r)
    x *= sstep(t / 0.0013)
    return diffuse(x, 0.56, 0.041)


def button():
    t = sec(0.18)
    return (
        (noise(len(t), 380, 2100) * 0.31 + sin(2 * pi * (395 * t - 1320 * t * t)))
        * exp(-64 * t)
        * sstep(t / 0.001)
    )


def bicycle(d):
    t = sec(d)
    n = len(t)
    x = np.zeros((n, 2))
    for c in (0, 1):
        x[:, c] = 0.009 * noise(n, 85, 430) + 0.004 * noise(n, 940, 5500)
    weight = 0.17 + exp(-((t - 1.84) ** 2) / 1.14)
    tire = (0.019 * noise(n, 160, 980) + 0.004 * noise(n, 1470, 5900)) * weight
    mix(x, tire, 0, 1, (t / d - 0.5) * 1.45)
    j = 0.072
    while j < d:
        u = sec(0.038)
        tick = (
            exp(-u * 242)
            * (
                0.45 * noise(len(u), 1500, 7900)
                + sin(2 * pi * rng.uniform(1200, 2700) * u)
            )
            * 0.025
        )
        mix(
            x, tick, j, weight[int(j * R)] * rng.uniform(0.4, 1), 0.85 * (j / d * 2 - 1)
        )
        j += rng.uniform(0.031, 0.041)
    b = bell()
    for j, p, g in [(0.91, -0.31, 0.217), (1.34, 0.08, 0.176)]:
        mix(x, button(), j - 0.047, 0.079, p)
        mix(x, b, j, g, p)
    return x


def rain(d):
    t = sec(d)
    n = len(t)
    x = np.zeros((n, 2))
    for c in (0, 1):
        x[:, c] = (
            0.011 * noise(n, 75, 450)
            + 0.013 * noise(n, 550, 2000)
            + 0.019 * noise(n, 2200, 7800)
            + 0.006 * noise(n, 8000, 14700)
        ) * (0.78 + 0.37 * slow(t))
    # Individually varied impacts on fired-clay tile, with occasional fat drips.
    for i in range(round(244 * d)):
        a = rng.uniform(0, d)
        u = sec(0.05)
        f = rng.uniform(1250, 7300)
        drop = (
            0.42 * rng.standard_normal(len(u)) + sin(2 * pi * f * u * (1 + u * 7))
        ) * exp(-u * rng.uniform(260, 680))
        mix(x, drop, a, rng.uniform(0.012, 0.095), rng.uniform(-0.92, 0.92))
    for a in (0.28, 0.69, 1.23, 1.29, 1.85, 2.08, 2.86, 3.15, 3.52, 3.76):
        u = sec(0.138)
        f = rng.uniform(350, 980)
        drop = (
            0.61 * sin(2 * pi * f * (u + u * u * 5)) * sstep(u / 0.002)
            + noise(len(u), 810, 4800) * 0.36
        ) * exp(-u * rng.uniform(63, 114))
        mix(x, drop, a, rng.uniform(0.102, 0.229), rng.uniform(-0.72, 0.72))
    return x


def quiet(d):
    n = len(sec(d))
    x = np.zeros((n, 2))
    for j in (0, 1):
        x[:, j] = 0.006 * noise(n, 60, 270) + 0.003 * noise(n, 240, 1250)
    return x


def write(output, name, x):
    peak = np.max(np.abs(x))
    if peak > 0.86:
        x *= 0.86 / peak
    with wave.open(str(output / (name + ".wav")), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(R)
        w.writeframes((clip(x, -0.98, 0.98) * 32767).round().astype("<i2").tobytes())
    print(
        f"{name:9s} {len(x) / R:.2f}s  peak {20 * np.log10(np.abs(x).max()):.1f} dBFS   rms {20 * np.log10(rms(x)):.1f} dBFS"
    )


def create(output):
    shots = json.loads((ROOT / "story.json").read_text("utf8"))
    order = [
        "cover",
        "child",
        "ferry",
        "pier",
        "rec",
        "map",
        "bike",
        "rain",
        "night",
        "wakeup",
        "logo",
        "listen",
    ]
    if [shot["shot"] for shot in shots] != order:
        raise ValueError("Keep the original 12 scene IDs and their order.")
    if shots[4]["seconds"] < 4.84:
        raise ValueError("The recording scene needs at least 4.84 seconds of sound.")
    if any(not 0.5 <= shot["seconds"] <= 120 for shot in shots[:-1]):
        raise ValueError("For sound synthesis, choose 0.5 to 120 seconds per scene.")
    rng.bit_generator.state = np.random.default_rng(613267).bit_generator.state
    output.mkdir(parents=True, exist_ok=True)
    blast = horn()
    gull = distant_gull()
    for s in shots:
        k = s["shot"]
        d = s["seconds"]
        if k == "listen":
            continue
        if k == "cover":
            x = ripple(d, 1.35)
            mix(x, gull, 0.75, 0.031, -0.45)
            mix(x, gull, 1.95, 0.017, 0.2)
        if k == "child":
            x = quiet(d) + ripple(d, 0.40)
            mix(x, gull, 2.1, 0.013, 0.35)
            t = sec(0.95)
            cloth = noise(len(t), 640, 4200) * slow(t, 16)
            mix(x, pad(cloth, 0.39, 0.43), 0.47, 0.016, -0.24)
        if k == "ferry":
            x = ripple(d, 1.7)
            mix(x, blast, 0.84, 0.133)
        if k == "pier":
            x = ripple(d, 0.76)
            mix(x, gull, 0.59, 0.022, 0.41)
            u = sec(1.03)
            creak = (
                np.sin(2 * pi * (243 * u + 9 * np.sin(u * 6.6)))
                * exp(-4 * u)
                * sstep(u / 0.14)
            )
            mix(x, creak, 2.44, 0.021, -0.47)
        if k == "rec":
            x = ripple(d, 1.03)
            mix(x, button(), 0.59, 0.167, 0.13)
            mix(x, blast, 1.11, 0.116)
            mix(x, button(), 4.5, 0.092, 0.08)
            save = x[round(0.84 * R) : round(4.84 * R)].copy()
            write(output, "dock", pad(save, 0.078, 0.45))
        if k == "map":
            x = ripple(d, 0.63)
            mix(x, button(), 1.24, 0.115, -0.24)
            mix(x, gull, 2.84, 0.015, -0.14)
        if k == "bike":
            x = bicycle(d)
            write(output, "bridge", pad(x.copy(), 0.09, 0.38))
        if k == "rain":
            x = rain(d)
            write(output, "roof", pad(x.copy(), 0.09, 0.55))
        if k == "night":
            x = quiet(d)
            mix(x, button(), 1.56, 0.086, 0.17)
            mix(x, button(), 2.44, 0.108, 0.29)
        if k == "wakeup":
            x = quiet(d) + ripple(d, 0.41)
            # The actual recording from scene five returns as the bedside alarm.
            mix(x, save, 0.5, 0.91)
            mix(x, gull, 3.66, 0.017, 0.27)
        if k == "logo":
            x = ripple(d, 0.99)
            mix(x, gull, 0.98, 0.012, 0.07)
        x = pad(
            x,
            0.29 if k != "cover" else 0.71,
            1.1 if k in ("logo", "night", "pier") else 0.51,
        )
        write(output, k, x)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=ROOT / "build/sounds",
        help="Destination for 14 WAV files",
    )
    create(parser.parse_args().output)

"""Synthesize the small demo inputs in examples/data (no third-party data).

    python examples/make_data.py

tones.wav    6 s, 16 kHz mono: five tone bursts (see TONES) over light noise
sensor.csv   60 s at 20 Hz: temperature drift and a vibration channel with three shocks (see SHOCKS)
shapes.mp4   4 s, 10 fps, 320x240: a red disc moving left to right and a blue square moving top to bottom (needs ffmpeg)
"""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent / "data"
SR = 16000
TONES = [(0.5, 440.0), (1.5, 660.0), (2.5, 880.0), (3.5, 660.0), (4.5, 440.0)]
TONE_S = 0.4
SHOCKS = [12.0, 31.5, 47.25]


def tones() -> None:
    rng = np.random.default_rng(0)
    t = np.arange(int(6.0 * SR)) / SR
    y = 0.01 * rng.standard_normal(t.size)
    for start, f in TONES:
        m = (t >= start) & (t < start + TONE_S)
        env = np.sin(np.pi * (t[m] - start) / TONE_S) ** 0.5
        y[m] += 0.5 * env * np.sin(2 * np.pi * f * t[m])
    pcm = (np.clip(y, -1, 1) * 32767).astype("<i2")
    with wave.open(str(OUT / "tones.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def sensor() -> None:
    rng = np.random.default_rng(1)
    t = np.arange(0, 60, 0.05)
    temp = 21.0 + 0.03 * t + 0.05 * rng.standard_normal(t.size)
    acc = 1.0 + 0.05 * rng.standard_normal(t.size)
    for s in SHOCKS:
        acc += 2.5 * np.exp(-((t - s) / 0.1) ** 2)
    lines = ["time_s,temp_c,accel_z_g"] + [f"{a:.2f},{b:.3f},{c:.4f}" for a, b, c in zip(t, temp, acc)]
    (OUT / "sensor.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def shapes() -> None:
    w, h, fps, n = 320, 240, 10, 40
    frames = np.empty((n, h, w, 3), np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    for i in range(n):
        f = np.full((h, w, 3), 235, np.uint8)
        cx, cy = 20 + i * (w - 40) / (n - 1), 80
        f[(xx - cx) ** 2 + (yy - cy) ** 2 <= 15 ** 2] = (220, 30, 30)
        sx, sy = 220, int(10 + i * (h - 50) / (n - 1))
        f[sy:sy + 30, sx:sx + 30] = (30, 60, 220)
        frames[i] = f
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
           "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT / "shapes.mp4")]
    subprocess.run(cmd, input=frames.tobytes(), check=True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    tones()
    sensor()
    shapes()
    for p in sorted(OUT.iterdir()):
        print(f"{p.name:12s} {p.stat().st_size / 1024:7.1f} KB")

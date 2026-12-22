#!/usr/bin/env python3
"""SYNTHETIC format-2 DataLogger log and plain background video for video_overlay.py (TCAN-53). No real track or sensor data.

    python make_overlay_demo.py OUTDIR      # writes LOG0001.CSV and background.mp4, prints the video_overlay.py command

Like a log of today's firmware: the DataLogger's analog CAN frames are all zero (no sensor curves yet).
"""
import math
import os
import struct
import subprocess
import sys

import export_gpsimu_log as ex
import track_analysis as ta

LAT0, LON0 = 45.0, -75.0
UNIX0 = 1797775200  # 2026-12-20 14:00:00 UTC
EPOCH = 1
G = ta.G


def latlon(x, y):
    return LAT0 + math.degrees(y / ta.R_EARTH), LON0 + math.degrees(x / (ta.R_EARTH * math.cos(math.radians(LAT0))))


def track():
    """A closed made-up circuit of about 2 km, resampled to 2 m steps -> points and signed curvature (+ = left)."""
    raw = []
    for i in range(4000):
        a = 2 * math.pi * i / 4000
        r = 300 * (1 + 0.22 * math.sin(2 * a + 0.6) + 0.13 * math.cos(3 * a))
        raw.append((1.25 * r * math.cos(a), 0.8 * r * math.sin(a)))
    d = [0.0]
    for p, q in zip(raw, raw[1:] + raw[:1]):
        d.append(d[-1] + math.dist(p, q))
    n = int(d[-1] / 2)
    step, pts, j = d[-1] / n, [], 0
    for i in range(n):
        while d[j + 1] < i * step:
            j += 1
        f = (i * step - d[j]) / (d[j + 1] - d[j])
        p, q = raw[j], raw[(j + 1) % len(raw)]
        pts.append((p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1])))
    k = []
    for i in range(n):
        a, b, c = pts[i - 4], pts[i], pts[(i + 4) % n]
        h0, h1 = math.atan2(b[1] - a[1], b[0] - a[0]), math.atan2(c[1] - b[1], c[0] - b[0])
        k.append(((h1 - h0 + math.pi) % (2 * math.pi) - math.pi) / (4 * step))
    return pts, k, step


def speed_profile(k, step, grip):
    n = len(k)
    v = [min(52.0, math.sqrt(grip * 1.15 * G / max(abs(c), 1e-6))) for c in k]
    for _ in range(2):
        for i in range(n):  # acceleration limit
            v[(i + 1) % n] = min(v[(i + 1) % n], math.sqrt(v[i] ** 2 + 2 * grip * 0.42 * G * (1 - v[i] / 75) * step))
        for i in range(n - 1, -1, -1):  # braking limit
            v[i] = min(v[i], math.sqrt(v[(i + 1) % n] ** 2 + 2 * grip * 0.95 * G * step))
    return v


def drive(laps):
    """-> samples every 10 ms: (x, y, speed m/s, ax g, ay g), and the lap time of each full lap. Starts 150 m before the line (point 0)."""
    pts, k, step = track()
    n = len(pts)
    profiles = [speed_profile(k, step, g) for g in (0.93, 0.97, 1.0, 0.95, 0.985, 0.94, 0.99)]
    s, out, crossed, t = -150.0, [], [], 0.0
    while True:
        lap = int(s // (n * step))
        if lap >= laps and s % (n * step) > 120:
            return out, [b - a for a, b in zip(crossed, crossed[1:])]
        v = profiles[lap % len(profiles)]
        u = (s / step) % n
        i, f = int(u), u - int(u)
        j = (i + 1) % n
        speed = v[i] + f * (v[j] - v[i])
        ax = (v[j] ** 2 - v[i] ** 2) / (2 * step) / G
        ay = speed ** 2 * (k[i] + f * (k[j] - k[i])) / G
        out.append((pts[i][0] + f * (pts[j][0] - pts[i][0]), pts[i][1] + f * (pts[j][1] - pts[i][1]), speed, ax, ay))
        nxt = s + speed * 0.01
        if s // (n * step) != nxt // (n * step) and nxt >= 0:
            crossed.append(t + 0.01 * (nxt // (n * step) * n * step - s) / (nxt - s))
        s, t = nxt, t + 0.01


def line():
    """Start/finish across point 0 as LAT1,LON1,LAT2,LON2 (cars cross from the right of 1->2 to its left)."""
    pts, _, _ = track()
    hx, hy = pts[1][0] - pts[-1][0], pts[1][1] - pts[-1][1]
    nx, ny = -hy / math.hypot(hx, hy) * 12, hx / math.hypot(hx, hy) * 12
    (x, y) = pts[0]
    # A->B = left side to right side, so the left normal of A->B points along the direction of travel
    return (*latlon(x - (-nx), y - (-ny)), *latlon(x + (-nx), y + (-ny)))


def rec(us, typ, *values):
    h = struct.pack(ex.FMT[typ][1], *values).hex().upper()
    return f"{us // 1000},REC,{typ:03X},{len(h) // 2},{h}"


def can(us, fid, data):
    return f"{us // 1000},RX,{fid:03X},{len(data)},{data.hex().upper()}"


def write_log(path, laps=4, gap=None, analog=(0, 0, 0)):
    """gap: (from_s, to_s) without GNSS, IMU and CAN data. analog: (oil degC, coolant degC, oil bar). -> lap times."""
    samples, times = drive(laps)
    out = [ex.HEADER, "0,NOTE,,,start"]
    out.append(rec(1000, 0, 2, 1, EPOCH, 0x19, 3, 0, 0, 1, 1000, UNIX0, 1000, 833, 10, 104, 1, 0))
    for i, (x, y, v, ax, ay) in enumerate(samples):
        us = 1_000_000 + i * 10_000
        if i % 100 == 0:
            out.append(rec(us, 4, EPOCH, 0x19, 3, 0, 1, i // 100 & 255, us, UNIX0 + us // 1_000_000, us, 0))
        if gap and gap[0] <= i / 100 < gap[1]:
            continue
        rumble = 0.03 * math.sin(i * 2.1)
        out.append(rec(us, 3, i & 255, EPOCH, 3, 0, 0, 0, us, 10000, round((ax + rumble) * 1000), round((ay + rumble) * 1000), 1000,
                       0, 0, round(math.degrees(ay * G / max(v, 1)) * 10), 0, 0, 0))
        if i % 10 == 0:
            lat, lon = latlon(x, y)
            out.append(rec(us, 1, i // 10 & 255, EPOCH, 3 | 0x7FF8, 7, 14, us, round(lat * 1e7), round(lon * 1e7), 400, 80, 120,
                           round(v * 360), 0, 20, 1, 0, UNIX0 + us // 1_000_000, us // 1000 % 1000))
            out.append(can(us, 0x300, struct.pack("<BhB", 62, 385 + i // 3000, 0x20)))
            out.append(can(us, 0x200, struct.pack("<hhH", round(analog[0] * 10), round(analog[1] * 10), 0)))
        if i % 2 == 0:
            gear_top = next(t for t in (17, 27, 36, 45, 60) if v < t)  # made-up gearbox
            out.append(can(us, 0x100, struct.pack("<HH", round(6800 * v / gear_top), round(v * 360))))
            out.append(can(us, 0x203, struct.pack("<H", round(analog[2] * 100))))
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return times


def background(path, seconds, size="1920x1080", rate=30):
    """Bright sky over dark tarmac: the two backgrounds the panels must stay readable on. creation_time = the log's first second."""
    import datetime
    created = datetime.datetime.fromtimestamp(UNIX0 + 1, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=0xd5dce5:s={size}:r={rate}:d={seconds},"
                    "drawbox=y=ih*0.48:w=iw:h=ih*0.52:color=0x61646a:t=fill", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-metadata", f"creation_time={created}", path], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    d = sys.argv[1]
    os.makedirs(d, exist_ok=True)
    times = write_log(os.path.join(d, "LOG0001.CSV"))
    background(os.path.join(d, "background.mp4"), 330)
    print("lap times in the synthetic data:", ", ".join(f"{t:.3f}" for t in times))
    print(f"video_overlay.py {d}/background.mp4 {d}/LOG0001.CSV -o {d}/preview.png --still 290 --line " + ",".join(f"{v:.7f}" for v in line()))

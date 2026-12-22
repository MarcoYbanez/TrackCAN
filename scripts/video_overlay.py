#!/usr/bin/env python3
"""Draws a data overlay from TrackCAN DataLogger logs onto on-board video (TCAN-53). Needs Pillow >= 10.1 and ffmpeg/ffprobe.

    python video_overlay.py VIDEO LOG0001.CSV [LOG0002.CSV ...] -o out.mp4 --line LAT1,LON1,LAT2,LON2 [--offset S]
    python video_overlay.py VIDEO LOG0001.CSV -o frame.png --still 95 --offset 2.5      # one frame, to find the offset

Only channels that the log really holds are drawn. A value is held from its latest sample for a short time and then blanked, never interpolated.
Usage, time sync and limits: docs/video-overlay.md.
"""
import argparse
import bisect
import csv
import datetime
import json
import math
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

import export_gpsimu_log as ex
import track_analysis as ta

DBC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "can", "trackcan.dbc")
FIXES = ("2D", "3D", "GNSS+DR")
TRACE_S = 30.0  # speed trace length
TRAIL_S = 1.0  # G dot trail
G_SMOOTH_S = 0.1  # trailing mean over valid samples only (engine vibration)


# ---------------------------------------------------------------- data
class Channel:
    """Time-stamped values (UTC seconds). at() holds the latest sample for at most max_age seconds, then returns None."""

    def __init__(self, points=(), max_age=0.5):
        pts = sorted(points, key=lambda p: p[0])
        self.t, self.v, self.max_age = [p[0] for p in pts], [p[1] for p in pts], max_age

    def __bool__(self):
        return bool(self.t)

    def at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.v[i] if i >= 0 and t - self.t[i] <= self.max_age else None

    def window(self, t0, t1):
        a, b = bisect.bisect_left(self.t, t0), bisect.bisect_right(self.t, t1)
        return list(zip(self.t[a:b], self.v[a:b]))


def export_log(paths):
    """Runs the existing exporter and reads its CSVs back. Raw IMU lines are dropped first: not drawn, and most of a high-res file."""
    files = [(os.path.basename(p), [l for l in ex.read_lines(p) if ",REC,002," not in l]) for p in paths]
    with tempfile.TemporaryDirectory() as d:
        problems, _ = ex.export(files, d, DBC)
        out = {}
        for n in ("gnss", "imu_proc", "can"):
            with open(os.path.join(d, n + ".csv"), newline="") as f:
                out[n] = list(csv.DictReader(f))
    for p in problems[:5]:
        print("WARNING log:", p, file=sys.stderr)
    return out


def axis(spec):
    """'+x', '-y', ... -> (column, sign)"""
    s = spec.strip().lower()
    sign = -1 if s.startswith("-") else 1
    s = s.lstrip("+-")
    if s not in ("x", "y", "z"):
        raise argparse.ArgumentTypeError(f"axis must be x, y or z with an optional sign, got {spec!r}")
    return f"a{s}_g", sign


def load(paths, long_axis=("ax_g", 1), lat_axis=("ay_g", 1), max_gap=0.5, line=None, reverse=False, min_lap=20.0):
    """-> dict of channels, the track and the laps."""
    rows = export_log(paths)
    utc = lambda r: int(r["utc_unix_us"]) / 1e6
    num = lambda s: float(s) if s != "" else None

    gnss = [r for r in rows["gnss"] if r["utc_unix_us"]]
    pos, speed = [], []
    for r in gnss:
        ok = r["fix_type"] in FIXES and r["lat_deg"] != "" and r["lon_deg"] != ""
        pos.append((utc(r), (float(r["lat_deg"]), float(r["lon_deg"])) if ok else None))
        speed.append((utc(r), num(r["speed_kmh"]) if r["fix_type"] in FIXES else None))

    g, uncal = [], False
    for r in rows["imu_proc"]:
        if not r["utc_unix_us"] or r["accel_valid"] != "1" or r["accel_sat"] == "1" or r["repeated"] == "1":
            continue
        uncal |= r["cal_applied"] != "1"
        g.append((utc(r), (long_axis[1] * float(r[long_axis[0]]), lat_axis[1] * float(r[lat_axis[0]]))))

    can = {k: [] for k in ("rpm", "oil_temp", "coolant", "oil_press", "ethanol", "fuel_temp")}
    sigs = {i: ex.dbc_signals(DBC, i) for i in (0x200, 0x203, 0x300)}
    for r in rows["can"]:
        if not r["utc_unix_us"]:
            continue
        i, t = int(r["id"], 16), utc(r)
        if i == 0x100 and r["rpm"] != "":  # 0 is what the Dash sends for "no tach signal" as well as for a stopped engine
            can["rpm"].append((t, float(r["rpm"]) or None))
        elif i in sigs and len(r["data"]) >= {0x200: 12, 0x203: 4, 0x300: 8}[i]:
            d = ex.decode(sigs[i], r["data"])
            if i == 0x200:
                can["oil_temp"].append((t, d["OilTemp"]))
                can["coolant"].append((t, d["CoolantTemp"]))
            elif i == 0x203:
                can["oil_press"].append((t, d["OilPressure"]))
            else:
                good = d["SignalValid"] and not d["OutputIsDefault"]
                can["ethanol"].append((t, d["EthanolContent"] if good else None))
                can["fuel_temp"].append((t, d["FuelTemp"] if d["FuelTemp"] > -3000 else None))
    # A channel with no real value in the whole log is hidden. For these three, zero is not a real value: the DataLogger sends zeros for its analog
    # inputs today and the Dash sends 0 rpm without a tach signal. (0 % ethanol is a real reading.)
    zero_is_absent = ("rpm", "oil_temp", "coolant", "oil_press")
    ages = {"rpm": 0.2, "oil_press": 0.3}
    data = {k: Channel(v if any(x if k in zero_is_absent else x is not None for _, x in v) else (), ages.get(k, 1.5)) for k, v in can.items()}
    data.update(pos=Channel(pos if any(p for _, p in pos) else (), max_gap), speed=Channel(speed if any(v is not None for _, v in speed) else (), max_gap),
                g=Channel(g, min(max_gap, 0.2)), uncal=uncal)
    data["track"], data["sf"], data["crossings"], data["laps"], data["issues"] = [], None, [], [], []
    if data["pos"]:
        analyse_laps(data, gnss, line, dict(ta.DEFAULTS, max_gap=max_gap, reverse=reverse, min_lap=min_lap))
    times = [t for c in data.values() if isinstance(c, Channel) for t in c.t[:1] + c.t[-1:]]
    if not times:
        raise ta.AnalysisError("the log has no drawable sample with a UTC time (is there a PPS-locked time record?)")
    data["span"] = (min(times), max(times))
    return data


def analyse_laps(data, gnss, line, cfg):
    """Feeds the GNSS epochs to track_analysis (projection, quality checks, line crossings, lap validity)."""
    samples, last = [], None
    for r in gnss:
        t = int(r["utc_unix_us"]) / 1e6
        if last is not None and t <= last:
            continue
        last = t
        ok = r["fix_type"] in FIXES and r["lat_deg"] != "" and r["lon_deg"] != ""
        samples.append(dict(t=t, lat=float(r["lat_deg"] or 0), lon=float(r["lon_deg"] or 0), speed=float(r["speed_kmh"] or 0) / 3.6, course=0.0,
                            fix=int(ok), ax=0.0, ay=0.0, az=0.0, gx=0.0, gy=0.0, gz=0.0, rpm=None, gnss_ok=ok, imu_ok=True, seq=None))
    try:
        origin = ta.project(samples, 1)
        data["origin"] = origin
        segs, prev = [[]], None
        for s in samples:  # outline of everything driven, broken at gaps
            if s["x"] is None or (prev is not None and s["t"] - prev > cfg["max_gap"]):
                segs.append([])
            if s["x"] is not None:
                segs[-1].append((s["x"], s["y"]))
                prev = s["t"]
        data["track"] = [s for s in segs if len(s) > 1]
        if not line:
            return
        xy = [ta.to_xy(line[0], line[1], origin), ta.to_xy(line[2], line[3], origin)]
        data["sf"] = ((xy[0][0] + xy[1][0]) / 2, (xy[0][1] + xy[1][1]) / 2)
        data["issues"] = ta.check_quality(samples, cfg)
        crossings = ta.find_crossings(samples, xy, cfg)[0]
        data["crossings"] = [c[0] for c in crossings]
        data["laps"] = ta.build_laps(samples, crossings, data["issues"], cfg)
        best = min((l for l in data["laps"] if l["valid"]), key=lambda l: l["time"], default=None)
        if best:  # one clean lap makes a thinner map than every lap on top of each other
            data["track"] = [[(s["x"], s["y"]) for s in best["samples"]]]
        if len(crossings) < 2:
            print("WARNING laps: fewer than 2 start/finish crossings (check --line and --reverse)", file=sys.stderr)
    except ta.AnalysisError as e:
        print("WARNING laps/map:", e, file=sys.stderr)


def lap_state(data, t):
    """-> (number of the running lap or None, its elapsed time or None, completed laps, best completed lap or None) as known at time t."""
    done = [l for l in data["laps"] if l["t1"] <= t]
    best = min((l for l in done if l["valid"]), key=lambda l: l["time"], default=None)
    n = bisect.bisect_right(data["crossings"], t)
    elapsed = None
    if n:
        t0 = data["crossings"][n - 1]
        # a data defect since the line may hide a crossing: the running time is then unknown
        if data["pos"].at(t) is not None and not any(ta.hit(i, t0, t) for i in data["issues"] if i["kind"] != "imu_invalid"):
            elapsed = t - t0
    return (n or None), elapsed, done, best


# ---------------------------------------------------------------- drawing (all coordinates in 1080p pixels)
BG, EDGE = (13, 16, 22, 198), (255, 255, 255, 28)
WHITE, GREY, FAINT = (242, 244, 247, 255), (172, 180, 192, 255), (255, 255, 255, 55)
ACCENT, WARN, ALERT = (70, 196, 255, 255), (255, 178, 36, 255), (255, 82, 82, 255)
SS = 2  # supersampling for smooth edges
_fonts = {}


class Panel:
    def __init__(self, w, h, k):
        self.k = k * SS
        self.size = (max(2, round(w * k) // 2 * 2), max(2, round(h * k) // 2 * 2))
        self.im = Image.new("RGBA", (self.size[0] * SS, self.size[1] * SS))
        self.d = ImageDraw.Draw(self.im)
        self.d.rounded_rectangle([0, 0, self.im.width - 1, self.im.height - 1], 10 * self.k, BG, EDGE, max(1, round(self.k)))

    def copy(self):
        p = object.__new__(Panel)
        p.k, p.size, p.im = self.k, self.size, self.im.copy()
        p.d = ImageDraw.Draw(p.im, "RGBA")
        return p

    def font(self, px):
        size = max(6, round(px * self.k))
        if size not in _fonts:
            _fonts[size] = ImageFont.load_default(size)  # Aileron (CC0), shipped inside Pillow
        return _fonts[size]

    def text(self, x, y, s, px, fill=WHITE, anchor="l"):
        """Baseline at y. Digits get equal cells so changing numbers do not jitter."""
        f = self.font(px)
        cell = f.getlength("0")
        widths = [cell if c.isdigit() else f.getlength(c) for c in s]
        x = x * self.k - {"l": 0, "m": 0.5, "r": 1}[anchor] * sum(widths)
        for c, w in zip(s, widths):
            self.d.text((x + (w - f.getlength(c)) / 2, y * self.k), c, font=f, fill=fill, anchor="ls")
            x += w

    def line(self, pts, fill, width):
        if len(pts) > 1:
            self.d.line([(x * self.k, y * self.k) for x, y in pts], fill=fill, width=max(1, round(width * self.k)), joint="curve")

    def dot(self, x, y, r, fill=None, outline=None, width=1.5):
        k = self.k
        self.d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=fill, outline=outline, width=max(1, round(width * k)))

    def bar(self, x, y, w, h, fill):
        if w > 0:
            self.d.rectangle([x * self.k, y * self.k, (x + w) * self.k, (y + h) * self.k], fill=fill)

    def finish(self):
        return self.im.reduce(SS)


def fmt_lap(s, places=3):
    ms = round(s * 1000)
    out = f"{ms // 60000}:{ms % 60000 // 1000:02d}.{ms % 1000:03d}"
    return out[: len(out) - (3 - places)]


M = 32  # margin from the frame edge
LAP_ROWS = 5
DASH = "--"  # shown where there is no data


def laps_panel(data, k):
    w, h = 300, 142 + 32 * LAP_ROWS
    base = Panel(w, h, k)
    base.line([(20, 108), (w - 20, 108)], FAINT, 1)

    def laps(p, t):
        n, elapsed, done, best = lap_state(data, t)
        p.text(20, 36, f"LAP {n}" if n else "OUT LAP", 18, GREY)
        p.text(20, 88, fmt_lap(elapsed, 1) if elapsed is not None else DASH, 52)
        p.text(20, 134, "BEST", 16, ACCENT if best else GREY)
        p.text(w - 20, 134, fmt_lap(best["time"]) if best else DASH, 24, ACCENT if best else GREY, "r")
        for i, l in enumerate(reversed(done[-LAP_ROWS:])):
            col = ACCENT if l is best else WHITE if l["valid"] else GREY
            p.text(20, 170 + 32 * i, str(l["n"]), 22, GREY)
            p.text(w - 20, 170 + 32 * i, fmt_lap(l["time"]) if l["valid"] else "no time", 22, col, "r")

    return "tl", (M, M), base, laps


def map_panel(data, k):
    w, h, pad = 330, 260, 24
    xs, ys = [x for s in data["track"] for x, _ in s], [y for s in data["track"] for _, y in s]
    sc = min((w - 2 * pad) / max(max(xs) - min(xs), 1), (h - 2 * pad) / max(max(ys) - min(ys), 1))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    at = lambda x, y: (w / 2 + (x - cx) * sc, h / 2 - (y - cy) * sc)  # north up
    base = Panel(w, h, k)
    for seg in data["track"]:
        base.line([at(*p) for p in seg], (255, 255, 255, 190), 4)
    if data["sf"]:
        sx, sy = at(*data["sf"])
        for i in range(4):  # small chequered marker
            for j in range(4):
                base.bar(sx - 8 + 4 * i, sy - 8 + 4 * j, 4, 4, (255, 255, 255, 255) if (i + j) % 2 else (0, 0, 0, 255))

    def track(p, t):
        pos = data["pos"].at(t)
        if pos is None:
            p.text(20, 32, "NO GPS", 16, WARN)
            return
        p.dot(*at(*ta.to_xy(pos[0], pos[1], data["origin"])), 9, ACCENT, (13, 16, 22, 255), 2.5)

    return "tr", (M, M), base, track


def g_panel(data, k):
    w, h, cx, cy, r, full = 280, 334, 140, 152, 108, 1.5
    base = Panel(w, h, k)
    base.text(20, 30, "G", 18, GREY)
    for ring in (0.5, 1.0, 1.5):
        base.dot(cx, cy, r * ring / full, outline=FAINT)
    base.line([(cx - r, cy), (cx + r, cy)], FAINT, 1)
    base.line([(cx, cy - r), (cx, cy + r)], FAINT, 1)
    base.text(cx + 6, cy - r / full + 14, "1.0", 14, GREY)
    base.text(70, h - 46, "LAT", 16, GREY, "m")
    base.text(210, h - 46, "LONG", 16, GREY, "m")

    def mean(t):
        win = [v for _, v in data["g"].window(t - G_SMOOTH_S, t)]
        return (sum(v[0] for v in win) / len(win), sum(v[1] for v in win) / len(win)) if win and data["g"].at(t) else None

    def spot(v):
        # the dot goes where the driver is pushed: braking up, left-hand bend right
        x, y = v[1] / full * r, -v[0] / full * r
        m = max(1.0, math.hypot(x, y) / r)
        return cx + x / m, cy + y / m

    def friction(p, t):
        if data["uncal"]:
            p.text(w - 20, 30, "UNCALIBRATED", 15, WARN, "r")
        v = mean(t)
        if v:
            trail = [mean(t - TRAIL_S * i / 12) for i in range(12, 0, -1)]
            for i, q in enumerate(trail):
                if q:
                    p.dot(*spot(q), 3.5, ACCENT[:3] + (70 + 15 * i,))
            p.dot(*spot(v), 9, ACCENT, WHITE, 2)
        p.text(70, h - 16, f"{abs(v[1]):.2f}" if v else DASH, 28, WHITE, "m")
        p.text(210, h - 16, f"{v[0]:+.2f}" if v else DASH, 28, WHITE, "m")

    return "bl", (M, M), base, friction


def speed_panel(data, k, mph=False, redline=None, hide=()):
    rpm = bool(data["rpm"]) and "rpm" not in hide
    w, h = 400, 224 + (58 if rpm else 0)
    unit, conv = ("mph", 0.621371) if mph else ("km/h", 1.0)
    vmax = max(v for v in data["speed"].v if v is not None) or 1.0
    base = Panel(w, h, k)
    base.text(w - 20, 76, unit, 20, GREY, "r")
    base.text(w - 20, 38, "GPS", 15, GREY, "r")
    y0, y1 = h - 20, h - 84  # trace box
    base.text(20, y1 - 10, f"SPEED, LAST {TRACE_S:.0f} s", 15, GREY)
    base.text(w - 20, y1 - 10, f"max {vmax * conv:.0f}", 15, GREY, "r")
    base.line([(20, y0), (w - 20, y0)], FAINT, 1)
    rpm_top = max((v for v in data["rpm"].v if v), default=0)
    rpm_full = math.ceil(max(rpm_top, redline or 0, 1) / 1000) * 1000

    def spd(p, t):
        v = data["speed"].at(t)
        p.text(w - 84, 100, f"{v * conv:.0f}" if v is not None else DASH, 96, WHITE, "r")
        if rpm:
            n = data["rpm"].at(t)
            hot = n is not None and redline and n >= redline
            p.text(20, 134, "RPM", 16, GREY)
            p.text(w - 20, 136, f"{n:.0f}" if n else DASH, 28, ALERT if hot else WHITE, "r")
            p.bar(20, 146, w - 40, 8, FAINT)
            if n:
                p.bar(20, 146, (w - 40) * min(n / rpm_full, 1), 8, ALERT if hot else ACCENT)
            if redline:
                p.bar(20 + (w - 40) * redline / rpm_full, 142, 2, 16, ALERT)
        seg, prev = [], None
        for ts, val in data["speed"].window(t - TRACE_S, t) + [(None, None)]:
            if val is None or (prev is not None and ts - prev > data["speed"].max_age):  # break the line at a gap
                p.line(seg, ACCENT, 2.5)
                seg = []
            if val is not None:
                seg.append((20 + (w - 40) * (ts - t + TRACE_S) / TRACE_S, y0 - (y0 - y1) * val / vmax))
            prev = ts

    return "br", (M, M), base, spd


def temps_panel(data, k, below, hide=()):
    cells = [c for c in (("oil_temp", "OIL °C", 0), ("coolant", "COOLANT °C", 0), ("oil_press", "OIL bar", 1),
                         ("ethanol", "ETHANOL %", 0), ("fuel_temp", "FUEL °C", 0)) if data[c[0]] and c[0] not in hide]
    if not cells:
        return None
    cw = 400 / max(len(cells), 3)
    base = Panel(cw * len(cells), 82, k)
    for i, (_, label, _) in enumerate(cells):
        base.text(cw * (i + 0.5), 28, label, 15, GREY, "m")

    def temps(p, t):
        for i, (key, _, places) in enumerate(cells):
            v = data[key].at(t)
            p.text(cw * (i + 0.5), 66, f"{v:.{places}f}" if v is not None else DASH, 32, WHITE, "m")

    return "br", (M, M + below + 12 if below else M), base, temps


def build_panels(data, k, mph=False, redline=None, hide=()):
    """-> list of (name, anchor corner, (dx, dy) from that corner in 1080p px, static Panel, draw(panel, t))."""
    out = []
    if data["crossings"] and "laps" not in hide:
        out.append(("laps", *laps_panel(data, k)))
    if data["track"] and "map" not in hide:
        out.append(("map", *map_panel(data, k)))
    if data["g"] and "g" not in hide:
        out.append(("g", *g_panel(data, k)))
    below = 0
    if data["speed"] and "speed" not in hide:
        out.append(("speed", *speed_panel(data, k, mph, redline, hide)))
        below = out[-1][3].size[1] / k  # the temperature strip sits on top of the speed panel
    temps = temps_panel(data, k, below, hide)
    if temps:
        out.append(("temps", *temps))
    return out


class Layout:
    """Packs the panels into one small image (an atlas) so only the panel pixels are drawn and piped; ffmpeg crops and places each."""

    def __init__(self, data, width, height, **kw):
        k = min(width / 1920, height / 1080)
        self.panels = build_panels(data, k, **kw)
        if not self.panels:
            raise ta.AnalysisError("nothing to draw")
        self.slots, y = [], 0
        for _, corner, (dx, dy), base, _ in self.panels:
            pw, ph = base.size
            px = round(dx * k) if corner[1] == "l" else width - pw - round(dx * k)
            py = round(dy * k) if corner[0] == "t" else height - ph - round(dy * k)
            self.slots.append((y, pw, ph, px, py))
            y += ph
        self.size = (max(s[1] for s in self.slots), y)

    def atlas(self, t):
        im = Image.new("RGBA", self.size)
        for (_, _, _, base, draw), slot in zip(self.panels, self.slots):
            p = base.copy()
            draw(p, t)
            im.paste(p.finish(), (0, slot[0]))
        return im

    def filter(self, matrix):
        n = len(self.slots)
        f = [f"[1:v]split={n}" + "".join(f"[a{i}]" for i in range(n))]
        last = "0:v"  # timestamps left alone: rebasing only the video would shift it against the copied audio
        for i, (y, w, h, px, py) in enumerate(self.slots):
            f.append(f"[a{i}]crop={w}:{h}:0:{y}:exact=1,scale=out_color_matrix={matrix},format=yuva420p[p{i}]")
            f.append(f"[{last}][p{i}]overlay={px}:{py}:eof_action=repeat[v{i}]")
            last = f"v{i}"
        return ";".join(f), f"[{last}]"


# ---------------------------------------------------------------- video
def probe(path):
    j = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path]))
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    w, h = v["width"], v["height"]
    rot = next((d["rotation"] for d in v.get("side_data_list", []) if "rotation" in d), 0)
    if int(rot) % 180:  # ffmpeg rotates on decode
        w, h = h, w
    created = j["format"].get("tags", {}).get("creation_time") or v.get("tags", {}).get("creation_time")
    return dict(width=w, height=h, duration=float(j["format"]["duration"]), created=created)


def parse_utc(s):
    d = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)).timestamp()


def render(video, out, layout, start_utc, t_from, duration, fps, encoder, still=False):
    """start_utc: UTC of video time 0. The overlay is drawn at `fps` and held between frames; the video keeps its own frame rate."""
    n = 1 if still else max(1, math.ceil(duration * fps))
    graph, label = layout.filter("bt709")
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{t_from}", "-i", video, "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % layout.size,
           "-r", f"{fps}", "-i", "pipe:0", "-filter_complex", graph, "-map", label]
    if still:
        cmd += ["-frames:v", "1", "-update", "1", out]
    else:
        quality = ["-crf", "20", "-preset", "veryfast"] if encoder.startswith("libx26") else ["-b:v", "40M"]
        cmd += ["-map", "0:a?", "-c:a", "copy", "-c:v", encoder, *quality, "-pix_fmt", "yuv420p", "-t", f"{duration}", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(n):
            p.stdin.write(layout.atlas(start_utc + t_from + i / fps).tobytes())
        p.stdin.close()
    except BrokenPipeError:
        pass  # ffmpeg stopped early; its exit code and message say why
    if p.wait() != 0:
        raise SystemExit("ffmpeg failed")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video")
    ap.add_argument("log", nargs="+", help="DataLogger log file(s), in order")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--line", help="start/finish line LAT1,LON1,LAT2,LON2 (as in track_analysis.py); without it no lap times")
    ap.add_argument("--reverse", action="store_true")
    ap.add_argument("--min-lap", type=float, default=20.0)
    ap.add_argument("--offset", type=float, default=0.0, help="seconds ADDED to the camera start time (positive: camera clock is behind)")
    ap.add_argument("--start-utc", help="UTC of the first video frame, e.g. 2026-12-20T14:03:05.2Z (instead of the file's creation_time)")
    ap.add_argument("--long-axis", type=axis, default="+x", help="IMU axis that is forward-positive (use --long-axis=-y for a negative one)")
    ap.add_argument("--lat-axis", type=axis, default="+y", help="IMU axis that is left-positive")
    ap.add_argument("--max-gap", type=float, default=0.5, help="GPS age in seconds after which it is blanked")
    ap.add_argument("--hide", default="", help="comma list: laps,map,g,speed,rpm,oil_temp,coolant,oil_press,ethanol,fuel_temp")
    ap.add_argument("--redline", type=float, help="RPM drawn in red from here (no default)")
    ap.add_argument("--mph", action="store_true")
    ap.add_argument("--still", type=float, help="write one PNG of the frame at this video time")
    ap.add_argument("--from", dest="t_from", type=float, default=0.0)
    ap.add_argument("--duration", type=float)
    ap.add_argument("--fps", type=float, default=15.0, help="overlay update rate")
    ap.add_argument("--encoder", default="libx264", help="e.g. h264_videotoolbox (Mac hardware), libx265")
    a = ap.parse_args(argv)
    if os.path.exists(a.out) and any(os.path.exists(p) and os.path.samefile(a.out, p) for p in (a.video, *a.log)):
        ap.error("-o is one of the input files")  # ffmpeg -y would destroy it
    line = None
    if a.line:
        line = [float(x) for x in a.line.split(",")]
        if len(line) != 4:
            ap.error("--line needs LAT1,LON1,LAT2,LON2")

    info = probe(a.video)
    if not a.start_utc and not info["created"]:
        ap.error("the video has no creation_time: give --start-utc")
    start = parse_utc(a.start_utc or info["created"]) + a.offset
    try:
        data = load(a.log, a.long_axis, a.lat_axis, a.max_gap, line, a.reverse, a.min_lap)
        t_from = a.still if a.still is not None else a.t_from
        duration = min(a.duration or info["duration"], info["duration"] - t_from)
        iso = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        print(f"video {iso(start)} to {iso(start + info['duration'])} UTC; log {iso(data['span'][0])} to {iso(data['span'][1])} UTC")
        if not 0 <= t_from < info["duration"]:
            ap.error("--from/--still is outside the video")
        if start + info["duration"] < data["span"][0] or start > data["span"][1]:
            raise ta.AnalysisError("video and log do not overlap: check the camera clock, its time zone and --offset")
        layout = Layout(data, info["width"], info["height"], mph=a.mph, redline=a.redline, hide=set(a.hide.split(",")))
    except ta.AnalysisError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    render(a.video, a.out, layout, start, t_from, duration, a.fps, a.encoder, still=a.still is not None)
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

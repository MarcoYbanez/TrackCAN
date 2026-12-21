#!/usr/bin/env python3
"""Offline track analysis of a GPS/IMU log (TCAN-52). Standard library only; plots are written as SVG.

    python3 -I scripts/track_analysis.py LOG.csv --line LAT1,LON1,LAT2,LON2 [--outdir out] [--reverse] [--min-lap 20] ...

Reads the log through ONE adapter (read_log), so the log format (ticket TCAN-51) can change without touching the analysis.
Detects laps by crossing the start/finish line, times them, compares them, writes <outdir>/summary.csv and <outdir>/track.svg.
It refuses (exit 2) when the log cannot be trusted, and marks a lap invalid (no time, no distance) when a defect touches it.
It never interpolates across a gap or a bad fix. See docs/track-analysis.md for the format, projection, limits and assumptions.
Exit codes: 0 computed (warnings are printed), 2 refused or bad command line (stderr says which).
"""
import argparse
import csv
import math
import os
import sys

SPEC = "gpsimu-log-v0-PROVISIONAL"  # TCAN-51 defines the real columns; change read_log() only
G = 9.80665
R_EARTH = 6371008.8  # mean radius, m (sphere)
MAX_EXTENT_M = 20000.0  # the projection error bound in the docs is only derived for tracks up to this size


class AnalysisError(Exception):
    """The log cannot be analysed without inventing values."""


# ---------------------------------------------------------------- adapter: the only code that knows the file's columns
COLS = ["t_s", "lat_deg", "lon_deg", "speed_mps", "course_deg", "fix_quality", "ax_g", "ay_g", "az_g",
        "gx_dps", "gy_dps", "gz_dps", "rpm", "gnss_valid", "imu_valid"]  # `seq` and any other column are optional


def read_log(path):
    """File -> list of samples (dicts with the canonical keys t lat lon speed course fix ax ay az gx gy gz rpm gnss_ok imu_ok seq extra).
    Units out: s, deg, m/s, deg, g, deg/s. Raises AnalysisError for anything not matching the spec."""
    with open(path, newline="") as f:
        first = f.readline().strip()
        if first != f"#spec={SPEC}":
            raise AnalysisError(f"line 1 must be '#spec={SPEC}', got {first!r}")
        rd = csv.DictReader(f)
        missing = [c for c in COLS if c not in (rd.fieldnames or [])]
        if missing:
            raise AnalysisError(f"missing columns: {missing}")
        out = []
        for n, r in enumerate(rd, start=3):
            try:
                f_ = lambda k: float(r[k])
                out.append(dict(
                    t=f_("t_s"), lat=f_("lat_deg"), lon=f_("lon_deg"), speed=f_("speed_mps"), course=f_("course_deg"),
                    fix=int(r["fix_quality"]), ax=f_("ax_g"), ay=f_("ay_g"), az=f_("az_g"),
                    gx=f_("gx_dps"), gy=f_("gy_dps"), gz=f_("gz_dps"), rpm=float(r["rpm"]) if r["rpm"] else None,
                    gnss_ok=r["gnss_valid"] == "1", imu_ok=r["imu_valid"] == "1",
                    seq=int(r["seq"]) if r.get("seq") else None,
                    extra={k: v for k, v in r.items() if k not in COLS and k != "seq"}))
            except (ValueError, TypeError, KeyError) as e:
                raise AnalysisError(f"line {n}: unreadable row ({e})")
    if len(out) < 2:
        raise AnalysisError("fewer than 2 samples")
    return out


# ---------------------------------------------------------------- projection
def project(samples, min_fix):
    """Local equirectangular metres about the first good fix: x = R*dlon*cos(lat0) east, y = R*dlat north. Sets s['x'], s['y'] (None when the
    fix is bad). Returns the origin (lat0, lon0). Refuses when the track is wider than MAX_EXTENT_M."""
    good = [s for s in samples if s["gnss_ok"] and s["fix"] >= min_fix]
    if not good:
        raise AnalysisError("no sample has a valid GNSS fix")
    lat0, lon0 = good[0]["lat"], good[0]["lon"]
    k = math.cos(math.radians(lat0))
    ok_ids = {id(s) for s in good}
    for s in samples:
        if id(s) in ok_ids:
            s["x"] = math.radians(s["lon"] - lon0) * R_EARTH * k
            s["y"] = math.radians(s["lat"] - lat0) * R_EARTH
        else:
            s["x"] = s["y"] = None
    xs = [s["x"] for s in good]
    ys = [s["y"] for s in good]
    if max(max(xs) - min(xs), max(ys) - min(ys)) > MAX_EXTENT_M:
        raise AnalysisError(f"track extent over {MAX_EXTENT_M:.0f} m: projection error bound not valid")
    return lat0, lon0


def to_xy(lat, lon, origin):
    return (math.radians(lon - origin[1]) * R_EARTH * math.cos(math.radians(origin[0])), math.radians(lat - origin[0]) * R_EARTH)


# ---------------------------------------------------------------- data quality
def check_quality(samples, cfg):
    """-> issues: dicts {kind, t0, t1, text}. Refuses on time that does not strictly increase or when too much of the log is bad."""
    issues = []
    for a, b in zip(samples, samples[1:]):
        if b["t"] <= a["t"]:
            raise AnalysisError(f"time does not increase at t={b['t']} (previous {a['t']})")
        if b["t"] - a["t"] > cfg["max_gap"]:
            issues.append(dict(kind="gap", t0=a["t"], t1=b["t"], text=f"time gap {b['t'] - a['t']:.3f} s"))
        if a["seq"] is not None and b["seq"] is not None and (b["seq"] - a["seq"]) % 65536 != 1:
            issues.append(dict(kind="dropped", t0=a["t"], t1=b["t"], text=f"sequence {a['seq']} -> {b['seq']}"))
    bad = 0
    for kind, ok, label in (("low_fix", lambda s: s["gnss_ok"] and s["fix"] >= cfg["min_fix"], "GNSS fix bad/low quality"),
                            ("imu_invalid", lambda s: s["imu_ok"], "IMU flagged invalid")):
        run = None
        for i, s in enumerate(samples + [None]):
            if s is not None and not ok(s):
                run = [i, i] if run is None else [run[0], i]
                if kind == "low_fix":
                    bad += 1
            elif run:  # a bad run: the intervals next to it are unknown too
                lo, hi = samples[max(run[0] - 1, 0)], samples[min(run[1] + 1, len(samples) - 1)]
                issues.append(dict(kind=kind, t0=lo["t"], t1=hi["t"], text=f"{label} for {run[1] - run[0] + 1} samples"))
                run = None
    if bad > cfg["max_bad_fraction"] * len(samples):
        raise AnalysisError(f"{bad} of {len(samples)} samples have no usable fix: refusing")
    # stale: position frozen while the logged speed says the car moves
    start, reported = None, False
    for i in range(1, len(samples)):
        a, b = samples[i - 1], samples[i]
        if a["x"] is not None and (a["x"], a["y"]) == (b["x"], b["y"]) and b["speed"] > 1.0:
            if start is None:
                start, reported = i - 1, False
            if not reported and b["t"] - samples[start]["t"] >= cfg["stale_s"]:
                issues.append(dict(kind="stale", t0=samples[start]["t"], t1=b["t"], text="position frozen while speed > 1 m/s"))
                reported = True
            elif reported:
                issues[-1]["t1"] = b["t"]  # still frozen: extend the issue
        else:
            start = None
    return issues


def hit(issue, t0, t1):
    return issue["t0"] < t1 and issue["t1"] > t0


# ---------------------------------------------------------------- laps
def find_crossings(samples, line_xy, cfg):
    """Forward crossings of the start/finish segment, debounced. Direction: the car must cross from the right of A->B to its left
    (moving along the left normal of A->B); cfg['reverse'] flips that. -> (times, counts)."""
    (ax_, ay_), (bx, by) = line_xy
    if cfg["reverse"]:
        (ax_, ay_), (bx, by) = (bx, by), (ax_, ay_)
    ex, ey = bx - ax_, by - ay_
    ln = math.hypot(ex, ey)
    if ln < 1.0:
        raise AnalysisError("start/finish line shorter than 1 m")
    nx, ny = -ey / ln, ex / ln  # left normal
    sd = lambda s: (s["x"] - ax_) * nx + (s["y"] - ay_) * ny
    counts = dict(wrong_direction=0, debounced=0)
    times = []  # (t, x, y)
    for a, b in zip(samples, samples[1:]):
        if a["x"] is None or b["x"] is None or b["t"] - a["t"] > cfg["max_gap"]:
            continue
        da, db = sd(a), sd(b)
        if (da < 0 <= db) or (db < 0 <= da):  # half-open so a sample exactly on the line counts once
            f = -da / (db - da)
            px, py = a["x"] + f * (b["x"] - a["x"]), a["y"] + f * (b["y"] - a["y"])
            u = ((px - ax_) * ex + (py - ay_) * ey) / (ln * ln)
            if not 0 <= u <= 1:
                continue  # passed the line's extension, not the line
            if da >= 0:
                counts["wrong_direction"] += 1
                continue
            t = a["t"] + f * (b["t"] - a["t"])
            if times and t - times[-1][0] < cfg["min_lap"]:
                counts["debounced"] += 1
                continue
            times.append((t, px, py))
    return times, counts


def build_laps(samples, crossings, issues, cfg):
    laps = []
    for n, ((t0, x0, y0), (t1, x1, y1)) in enumerate(zip(crossings, crossings[1:]), start=1):
        inside = [s for s in samples if t0 < s["t"] < t1]
        lap = dict(n=n, t0=t0, t1=t1, valid=True, reasons=[], imu_ok=True)
        for iss in issues:
            if hit(iss, t0, t1):
                if iss["kind"] == "imu_invalid":
                    lap["imu_ok"] = False
                    lap["reasons"].append(iss["text"] + " (G/yaw not used)")
                else:
                    lap["valid"] = False
                    lap["reasons"].append(f"{iss['kind']}: {iss['text']}")
        if not lap["valid"]:
            laps.append(lap)
            continue
        pts = [(t0, x0, y0)] + [(s["t"], s["x"], s["y"]) for s in inside] + [(t1, x1, y1)]
        d = [0.0]
        for p, q in zip(pts, pts[1:]):
            d.append(d[-1] + math.hypot(q[1] - p[1], q[2] - p[2]))
        lap.update(time=t1 - t0, dist=d[-1], samples=inside, d=d[1:-1])
        lap["max_speed"] = max(s["speed"] for s in inside) if inside else None
        lap["min_speed"] = min(s["speed"] for s in inside) if inside else None
        lap["brakes"] = brake_zones(inside, lap["d"], cfg) if lap["imu_ok"] else None
        laps.append(lap)
    return laps


def brake_zones(inside, d, cfg):
    """Distances from the line where longitudinal decel stays above the threshold for at least brake_min_s."""
    zones, run = [], []
    for s, ds in zip(inside + [None], d + [None]):
        if s is not None and s["ax"] <= -cfg["brake_g"]:
            run.append((s["t"], ds))
        else:
            if len(run) >= 2 and run[-1][0] - run[0][0] >= cfg["brake_min_s"]:
                zones.append(run[0][1])
            run = []
    return zones


def stdev(v):
    if len(v) < 2:
        return None
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def speed_at(lap, dist):
    """Linear interpolation of speed at a distance into the lap, only between that lap's own samples."""
    d, s = lap["d"], lap["samples"]
    if not d or dist < d[0] or dist > d[-1]:
        return None
    lo, hi = 0, len(d) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if d[mid] <= dist else (lo, mid)
    f = 0 if d[hi] == d[lo] else (dist - d[lo]) / (d[hi] - d[lo])
    return s[lo]["speed"] + f * (s[hi]["speed"] - s[lo]["speed"])


def compare(laps):
    """Basic comparison of the valid laps: best, mean, stdev, delta to best, RMS speed difference to the best lap, brake-point spread."""
    ok = [l for l in laps if l["valid"]]
    if not ok:
        return dict(best=None)
    best = min(ok, key=lambda l: l["time"])
    times = [l["time"] for l in ok]
    for l in ok:
        l["delta"] = l["time"] - best["time"]
        sq = []
        for dist in range(0, int(min(l["dist"], best["dist"]))):
            a, b = speed_at(l, dist), speed_at(best, dist)
            if a is not None and b is not None:
                sq.append((a - b) ** 2)
        l["rms_speed_diff"] = math.sqrt(sum(sq) / len(sq)) if sq else None
    zs = [l["brakes"] for l in ok if l["brakes"] is not None]
    spread = None
    if zs and len({len(z) for z in zs}) == 1:
        spread = [stdev([z[i] for z in zs]) for i in range(len(zs[0]))]
    return dict(best=best, mean=sum(times) / len(times), stdev=stdev(times), brake_spread=spread, n_valid=len(ok))


# ---------------------------------------------------------------- outputs
def write_summary(path, laps):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["lap", "t_start_s", "t_end_s", "valid", "lap_time_s", "distance_m", "max_speed_mps", "min_speed_mps",
                    "delta_to_best_s", "rms_speed_diff_mps", "brake_zone_starts_m", "notes"])
        for l in laps:
            if l["valid"]:
                b = "" if l["brakes"] is None else ";".join(f"{z:.1f}" for z in l["brakes"])
                rms = "" if l.get("rms_speed_diff") is None else f"{l['rms_speed_diff']:.3f}"
                w.writerow([l["n"], f"{l['t0']:.4f}", f"{l['t1']:.4f}", 1, f"{l['time']:.4f}", f"{l['dist']:.1f}",
                            f"{l['max_speed']:.2f}", f"{l['min_speed']:.2f}", f"{l['delta']:.4f}", rms, b, "; ".join(l["reasons"])])
            else:  # no values are invented for an invalid lap
                w.writerow([l["n"], f"{l['t0']:.4f}", f"{l['t1']:.4f}", 0, "", "", "", "", "", "", "", "; ".join(l["reasons"])])


PALETTE = ["#1f77b4", "#d95f02", "#1b9e77", "#7570b3", "#e7298a", "#66a61e"]


def panel(ox, oy, w, h, title, series, equal=False):
    """One SVG plot area. series: [(label, colour, xs, ys)]."""
    xs = [x for s in series for x in s[2]] or [0, 1]
    ys = [y for s in series for y in s[3]] or [0, 1]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    x1, y1 = (x1, y1) if x1 > x0 and y1 > y0 else (x0 + 1, y0 + 1)
    if equal:
        sc = min(w / (x1 - x0), h / (y1 - y0))
        sx = sy = sc
    else:
        sx, sy = w / (x1 - x0), h / (y1 - y0)
    out = [f'<g transform="translate({ox},{oy})"><rect width="{w}" height="{h}" fill="none" stroke="#888"/>',
           f'<text x="0" y="-6" font-size="12" fill="currentColor">{title}</text>',
           f'<text x="0" y="{h + 12}" font-size="10" fill="currentColor">{x0:.4g}</text><text x="{w}" y="{h + 12}" font-size="10" text-anchor="end" fill="currentColor">{x1:.4g}</text>',
           f'<text x="-3" y="{h}" font-size="10" text-anchor="end" fill="currentColor">{y0:.4g}</text><text x="-3" y="10" font-size="10" text-anchor="end" fill="currentColor">{y1:.4g}</text>']
    for i, (label, col, px, py) in enumerate(series):
        pts = " ".join(f"{(x - x0) * sx:.1f},{h - (y - y0) * sy:.1f}" for x, y in zip(px, py))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="1.2"><title>{label}</title></polyline>')
    return "\n".join(out) + "</g>"


def write_svg(path, samples, laps):
    good = [s for s in samples if s["x"] is not None]
    ok = [l for l in laps if l["valid"]]
    t = lambda k, ss=samples: [s["t"] for s in ss]
    v = lambda k, ss=samples: [s[k] for s in ss]
    imu = [s for s in samples if s["imu_ok"]]
    colour = lambda i: PALETTE[i % len(PALETTE)]
    W, H = 460, 230
    parts = [panel(50, 30, W, H, "Driven line (m, local east/north)", [("all", "#888", v("x", good), v("y", good))] +
                   [(f"lap {l['n']}", colour(i), [s["x"] for s in l["samples"]], [s["y"] for s in l["samples"]]) for i, l in enumerate(ok)], equal=True),
             panel(560, 30, W, H, "Speed (m/s) vs time (s)", [("speed", colour(0), t(0), v("speed"))]),
             panel(50, 300, W, H, "Longitudinal (blue) and lateral (orange) G vs time", [("ax", colour(0), t(0, imu), v("ax", imu)), ("ay", colour(1), t(0, imu), v("ay", imu))]),
             panel(560, 300, W, H, "Yaw rate gz (deg/s, + = left) vs time", [("gz", colour(0), t(0, imu), v("gz", imu))]),
             panel(50, 570, W, H, "Speed (m/s) vs lap distance (m), one line per valid lap",
                   [(f"lap {l['n']}", colour(i), l["d"], [s["speed"] for s in l["samples"]]) for i, l in enumerate(ok)])]
    with open(path, "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="1050" height="840" font-family="sans-serif">\n' + "\n".join(parts) + "\n</svg>\n")


# ---------------------------------------------------------------- driver
DEFAULTS = dict(max_gap=0.5, min_fix=1, stale_s=0.5, min_lap=20.0, reverse=False, brake_g=0.3, brake_min_s=0.2, max_bad_fraction=0.5)


def analyse(samples, line_latlon, cfg):
    """-> (laps, comparison, issues, counts). Raises AnalysisError when the log is not trustworthy."""
    cfg = {**DEFAULTS, **cfg}
    origin = project(samples, cfg["min_fix"])
    issues = check_quality(samples, cfg)
    line = [to_xy(line_latlon[0], line_latlon[1], origin), to_xy(line_latlon[2], line_latlon[3], origin)]
    crossings, counts = find_crossings(samples, line, cfg)
    if len(crossings) < 2:
        raise AnalysisError(f"fewer than 2 valid start/finish crossings ({len(crossings)}); wrong-direction crossings seen: {counts['wrong_direction']}")
    laps = build_laps(samples, [c[:3] for c in crossings], issues, cfg)
    return laps, compare(laps), issues, counts


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("log")
    p.add_argument("--line", required=True, help="start/finish line: LAT1,LON1,LAT2,LON2 (cars cross from the right of 1->2 to its left)")
    p.add_argument("--outdir", default="track_out")
    p.add_argument("--reverse", action="store_true", help="accept the opposite crossing direction")
    for k, typ in (("min_lap", float), ("max_gap", float), ("stale_s", float), ("brake_g", float), ("brake_min_s", float), ("min_fix", int)):
        p.add_argument("--" + k.replace("_", "-"), type=typ, default=DEFAULTS[k])
    a = p.parse_args(argv)
    try:
        line = [float(x) for x in a.line.split(",")]
        assert len(line) == 4
    except (ValueError, AssertionError):
        p.error("--line needs LAT1,LON1,LAT2,LON2")
    cfg = {k: getattr(a, k) for k in DEFAULTS if hasattr(a, k)}
    try:
        samples = read_log(a.log)
        laps, cmp_, issues, counts = analyse(samples, line, cfg)
    except AnalysisError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    os.makedirs(a.outdir, exist_ok=True)
    write_summary(os.path.join(a.outdir, "summary.csv"), laps)
    write_svg(os.path.join(a.outdir, "track.svg"), samples, laps)
    for i in issues:
        print(f"WARNING {i['kind']} {i['t0']:.3f}-{i['t1']:.3f} s: {i['text']}")
    print(f"crossings rejected: wrong direction {counts['wrong_direction']}, debounced {counts['debounced']}")
    for l in laps:
        print(f"lap {l['n']}: " + (f"{l['time']:.3f} s, {l['dist']:.0f} m" if l["valid"] else "INVALID, " + "; ".join(l["reasons"])))
    if cmp_["best"]:
        sd = cmp_["stdev"]
        print(f"best lap {cmp_['best']['n']} {cmp_['best']['time']:.3f} s, mean {cmp_['mean']:.3f} s, stdev " + ("n/a (one lap)" if sd is None else f"{sd:.3f} s"))
    print("Accuracy of these times is not estimated from this log (see docs/track-analysis.md).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

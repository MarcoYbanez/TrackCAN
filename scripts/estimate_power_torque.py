#!/usr/bin/env python3
"""Offline power and torque ESTIMATE from a logged straight-line pull (TCAN-42). Not a dyno.

    python3 -I scripts/estimate_power_torque.py --car scripts/power_torque_car.toml LOG.csv [--out DIR] [--assume-full-throttle]

Method and error budget: docs/journal/2026-12-17-tcan42-power-torque.md. Usage: scripts/power_torque_README.md.
Input is the PROVISIONAL decoded CSV "trackcan-power-torque-csv v1" (see read_log); the real DataLogger columns come with TCAN-51 and
only read_log() has to change. A pull that fails a check is REJECTED with the reason, never turned into a number.
Exit 0 = at least one pull accepted, 2 = nothing accepted or bad input. Standard library only (numpy/matplotlib are NOT installed here and not used).
"""
import argparse
import csv
import hashlib
import json
import math
import os
import sys
import tomllib

VERSION = "1"
FORMAT_LINE = "# trackcan-power-torque-csv v1"
G = 9.80665  # standard gravity, m/s^2
HP_W = 745.69987  # mechanical horsepower in W
LBFT_NM = 1.3558179  # lbf*ft in N*m

# Defaults for the validity gates. They are engineering judgements (see the journal), overridable in the car file's [limits] table.
LIMITS = {
    "throttle_full_pct": 95.0,      # a sample counts as full throttle at or above this
    "min_pull_s": 4.0,              # shortest accepted pull
    "min_rpm_span": 1500.0,         # rev range the pull must cover (after smoothing trim)
    "min_accel_ms2": 0.5,           # a pull that never accelerates this hard is not a full-load pull
    "max_gap_s": 0.25,              # a gap between samples bigger than this = stale/lost data
    "max_dt_jitter": 0.25,          # sample spacing may vary this fraction around the median (the smoother assumes even spacing)
    "frozen_samples": 6,            # this many identical consecutive speed or rpm values = a held (stale) value
    "max_speed_noise_ms": 0.15,     # RMS of raw minus smoothed speed
    "ratio_tolerance": 0.05,        # measured rpm-per-speed vs the gear's expected: beyond this is wheelspin, clutch slip, wrong gear or tyre size
    "max_slope_accel_ms2": 0.30,    # mean |logged long. accel - d(speed)/dt| (about 3 % grade); only checked when the accel column exists
    "smooth_window_s": 0.8,         # quadratic Savitzky-Golay window
}
CAR_KEYS = ["mass_kg", "cda_m2", "crr", "drivetrain_loss", "tyre_circumference_m", "final_drive",
            "wheel_inertia_kgm2", "engine_inertia_kgm2", "air_density_kg_m3"]
# plausibility ranges: catch unit mistakes (lb for kg, ft for m), not wrong-but-plausible numbers
CAR_RANGE = {"mass_kg": (500, 4000), "cda_m2": (0.2, 2.5), "crr": (0.004, 0.05), "drivetrain_loss": (0.0, 0.4),
             "tyre_circumference_m": (1.2, 3.2), "final_drive": (1.5, 7.0), "wheel_inertia_kgm2": (0.5, 40),
             "engine_inertia_kgm2": (0.05, 3.0), "air_density_kg_m3": (0.9, 1.4)}


class Rejected(Exception):
    """Bad input or bad constants: the message is shown to the user and nothing is computed."""


# ---------------------------------------------------------------- input

def read_log(path):
    """THE adapter for the log columns (TCAN-51 replaces this one function). Returns (samples, columns).

    Provisional v1: first line `# trackcan-power-torque-csv v1`, then a header with required t_s, speed_kmh, rpm and optional
    accel_long_ms2, gear, throttle_pct, valid (1/0). A blank optional cell means "not available for this sample".
    A sample is a dict: t (s), v (m/s), rpm, a_log (m/s^2 or None), gear (int or None), thr (% or None), ok (bool)."""
    with open(path, newline="") as f:
        lines = f.read().splitlines()
    if not lines or lines[0].strip() != FORMAT_LINE:
        raise Rejected(f"{path}: line 1 must be {FORMAT_LINE!r} (found {lines[0]!r}): wrong or unversioned log format" if lines else f"{path}: empty file")
    if len(lines) < 3:
        raise Rejected(f"{path}: no data rows")
    cols = [c.strip() for c in lines[1].split(",")]
    for need in ("t_s", "speed_kmh", "rpm"):
        if need not in cols:
            raise Rejected(f"{path}: required column {need!r} is missing (header: {cols})")
    samples = []
    for n, row in enumerate(csv.reader(lines[2:]), start=3):
        if len(row) != len(cols):
            raise Rejected(f"{path} line {n}: {len(row)} cells, header has {len(cols)} (cut short?)")
        r = dict(zip(cols, (c.strip() for c in row)))

        def num(name, optional=False):
            if name not in r or (optional and r[name] == ""):
                return None
            try:
                x = float(r[name])
            except ValueError:
                raise Rejected(f"{path} line {n}: {name} is not a number: {r[name]!r}")
            if not math.isfinite(x):
                raise Rejected(f"{path} line {n}: {name} is not finite: {r[name]!r}")
            return x
        t, v, rpm = num("t_s"), num("speed_kmh"), num("rpm")
        if samples and t <= samples[-1]["t"]:
            raise Rejected(f"{path} line {n}: time does not increase ({t} after {samples[-1]['t']})")
        if rpm < 0 or v < 0:
            raise Rejected(f"{path} line {n}: negative speed or rpm")
        gear = num("gear", True)
        valid = num("valid", True)
        samples.append({"t": t, "v": v / 3.6, "rpm": rpm, "a_log": num("accel_long_ms2", True),
                        "gear": None if gear is None else int(gear), "thr": num("throttle_pct", True), "ok": valid != 0})
    return samples, set(cols)


def load_car(path):
    """Car file -> (car dict, gear ratios list, limits dict, confirmed). Refuses missing, empty or implausible constants."""
    try:
        with open(path, "rb") as f:
            raw = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise Rejected(f"car file {path}: {e}")
    car, ratios = raw.get("car", {}), raw.get("gears", {}).get("ratios", [])
    missing = [k for k in CAR_KEYS if not isinstance(car.get(k), (int, float)) or isinstance(car.get(k), bool)]
    if missing:
        raise Rejected(f"car file {path}: missing or non-numeric constants: {', '.join(missing)}. Nothing is computed from guessed values.")
    if not ratios or not all(isinstance(x, (int, float)) and x > 0 for x in ratios):
        raise Rejected(f"car file {path}: [gears] ratios is empty or invalid. Fill in the gearbox ratios from the service manual (1st gear first).")
    for k, (lo, hi) in CAR_RANGE.items():
        if not lo <= car[k] <= hi:
            raise Rejected(f"car file {path}: {k} = {car[k]} is outside the plausible range {lo} to {hi} (wrong unit?)")
    for x in ratios:
        if not 0.5 <= x <= 6:
            raise Rejected(f"car file {path}: gear ratio {x} is outside the plausible range 0.5 to 6")
    limits = dict(LIMITS)
    for k, x in raw.get("limits", {}).items():
        if k not in LIMITS:
            raise Rejected(f"car file {path}: unknown limit {k!r}")
        limits[k] = x
    return {k: float(car[k]) for k in CAR_KEYS}, [float(x) for x in ratios], limits, car.get("confirmed") is True


# ---------------------------------------------------------------- maths

def sg(y, w, dt):
    """Quadratic Savitzky-Golay over odd window w on evenly spaced y: (smoothed, first derivative per second) for the interior points."""
    h = w // 2
    js = range(-h, h + 1)
    s2, s4 = sum(j * j for j in js), sum(j ** 4 for j in js)
    den = w * s4 - s2 * s2
    c0 = [(s4 - j * j * s2) / den for j in js]
    sm, d = [], []
    for i in range(h, len(y) - h):
        win = y[i - h:i + h + 1]
        sm.append(sum(c * x for c, x in zip(c0, win)))
        d.append(sum(j * x for j, x in zip(js, win)) / s2 / dt)
    return sm, d


def estimate_point(c, v, a, rpm, rpm_dot):
    """The inverse road-load equations at one instant. c: car constants. Returns road power (W), crank power (W), crank torque (N*m).
    P_road = (m + Iw/r^2) a v + Crr m g v + 1/2 rho CdA v^3 ;  P_crank = P_road / (1 - loss) + Ie w dw/dt ;  T = P_crank / w."""
    r = c["tyre_circumference_m"] / (2 * math.pi)
    p_road = ((c["mass_kg"] + c["wheel_inertia_kgm2"] / r ** 2) * a + c["crr"] * c["mass_kg"] * G + 0.5 * c["air_density_kg_m3"] * c["cda_m2"] * v * v) * v
    w, wd = rpm * 2 * math.pi / 60, rpm_dot * 2 * math.pi / 60
    p_crank = p_road / (1 - c["drivetrain_loss"]) + c["engine_inertia_kgm2"] * w * wd
    return p_road, p_crank, p_crank / w


def ratio_of(rpm, v, c):
    """Measured engine-rev per wheel-rev (gear * final drive) from rpm and speed."""
    return rpm * c["tyre_circumference_m"] / (60 * v)


def find_runs(samples, limits, use_throttle):
    """Index ranges (lo, hi) of contiguous full-throttle samples. Without a throttle column: a crude acceleration test over +-0.5 s."""
    mask = []
    for i, s in enumerate(samples):
        if use_throttle:
            mask.append(s["thr"] is not None and s["thr"] >= limits["throttle_full_pct"])
        else:
            lo, hi = i, i
            while lo > 0 and samples[i]["t"] - samples[lo - 1]["t"] <= 0.5:
                lo -= 1
            while hi < len(samples) - 1 and samples[hi + 1]["t"] - samples[i]["t"] <= 0.5:
                hi += 1
            span = samples[hi]["t"] - samples[lo]["t"]
            mask.append(span > 0 and (samples[hi]["v"] - samples[lo]["v"]) / span >= limits["min_accel_ms2"])
    runs, start = [], None
    for i, m in enumerate(mask + [False]):
        if m and start is None:
            start = i
        elif not m and start is not None:
            runs.append((start, i - 1))
            start = None
    return runs


def process_pull(samples, lo, hi, car, ratios, limits):
    """One candidate pull -> (reasons, result). reasons is a list of rejection messages; result is None unless reasons is empty."""
    run = samples[lo:hi + 1]
    why = []
    t0, dur = run[0]["t"], run[-1]["t"] - run[0]["t"]
    if dur < limits["min_pull_s"]:
        why.append(f"too short: {dur:.1f} s, need at least {limits['min_pull_s']} s")
    if not all(s["ok"] for s in run):
        why.append(f"{sum(not s['ok'] for s in run)} sample(s) flagged invalid (valid=0) inside the pull")
    dts = [b["t"] - a["t"] for a, b in zip(run, run[1:])]
    if not dts:
        return why + ["a single sample is not a pull"], None
    med = sorted(dts)[len(dts) // 2]
    if max(dts) > limits["max_gap_s"]:
        why.append(f"stale or lost data: a {max(dts):.2f} s gap between samples (limit {limits['max_gap_s']} s)")
    elif max(abs(d - med) for d in dts) > limits["max_dt_jitter"] * med:
        why.append(f"sample spacing is uneven (median {med * 1000:.0f} ms, range {min(dts) * 1000:.0f} to {max(dts) * 1000:.0f} ms): the smoother needs even spacing")
    for key, name in (("v", "speed"), ("rpm", "rpm")):
        n = best = 1
        for a, b in zip(run, run[1:]):
            n = n + 1 if a[key] == b[key] else 1
            best = max(best, n)
        if best >= limits["frozen_samples"]:
            why.append(f"stale {name}: the same value repeated {best} samples in a row")
    if why:
        return why, None
    dt = (run[-1]["t"] - run[0]["t"]) / (len(run) - 1)
    w = max(5, 2 * round((limits["smooth_window_s"] / dt - 1) / 2) + 1)
    if len(run) < w + 2:
        return [f"too short: {len(run)} samples, the smoother needs more than {w + 1}"], None
    v_s, a_s = sg([s["v"] for s in run], w, dt)
    rpm_s, rpmd_s = sg([s["rpm"] for s in run], w, dt)
    h = w // 2
    inner = run[h:len(run) - h]
    # gear: from the column when present, otherwise from the speed/rpm ratio; the ratio (on smoothed values) is also the wheelspin gate
    gears = {s["gear"] for s in run}
    ks = [ratio_of(r, v, car) for r, v in zip(rpm_s, v_s) if v > 1]
    if len(ks) < len(v_s):
        why.append("speed is below 3.6 km/h: speed/rpm cannot be checked")
    expected = None
    if gears != {None}:
        if None in gears or 0 in gears:
            why.append("gear unknown for some samples")
        elif len(gears) > 1:
            why.append(f"gear changes inside the pull ({sorted(gears)}): pull in ONE gear")
        elif not 1 <= next(iter(gears)) <= len(ratios):
            why.append(f"gear {next(iter(gears))} is not in the car file (it has {len(ratios)} gears)")
        else:
            expected = ratios[next(iter(gears)) - 1] * car["final_drive"]
    elif ks:
        near = [min(range(len(ratios)), key=lambda g: abs(k / (ratios[g] * car["final_drive"]) - 1)) for k in ks]
        if len(set(near)) > 1:
            why.append("gear unknown and the speed/rpm ratio matches more than one gear: gear changed or wheelspin")
        else:
            expected = ratios[near[0]] * car["final_drive"]
    if expected and ks:
        worst = max(abs(k / expected - 1) for k in ks)
        if worst > limits["ratio_tolerance"]:
            other = [g + 1 for g, rr in enumerate(ratios) if abs(sum(ks) / len(ks) / (rr * car["final_drive"]) - 1) <= limits["ratio_tolerance"]]
            why.append(f"speed and rpm disagree with the gear by up to {worst * 100:.1f} % (limit {limits['ratio_tolerance'] * 100:.0f} %): wheelspin, clutch slip, wrong gear "
                       f"or wrong tyre circumference" + (f" (the data fits gear {other[0]})" if other and gears != {None} else ""))
    if why:
        return why, None
    noise = math.sqrt(sum((s["v"] - x) ** 2 for s, x in zip(inner, v_s)) / len(v_s))
    if noise > limits["max_speed_noise_ms"]:
        why.append(f"too noisy: speed scatter {noise:.2f} m/s RMS around its smooth curve (limit {limits['max_speed_noise_ms']})")
    if min(a_s) < limits["min_accel_ms2"]:
        why.append(f"not a clean full-load pull: acceleration drops to {min(a_s):.2f} m/s^2 (needs {limits['min_accel_ms2']} throughout)")
    span = max(rpm_s) - min(rpm_s)
    if span < limits["min_rpm_span"]:
        why.append(f"rev range too small: {span:.0f} rpm, need {limits['min_rpm_span']:.0f}")
    if any(s["a_log"] is not None for s in inner):
        diffs = [abs(s["a_log"] - a) for s, a in zip(inner, a_s) if s["a_log"] is not None]
        if sum(diffs) / len(diffs) > limits["max_slope_accel_ms2"]:
            why.append(f"logged acceleration and d(speed)/dt differ by {sum(diffs) / len(diffs):.2f} m/s^2 on average: road slope, sensor offset or bad speed (limit {limits['max_slope_accel_ms2']})")
    if why:
        return why, None
    rows = []
    for s, v, a, r, rd in zip(inner, v_s, a_s, rpm_s, rpmd_s):
        p_road, p_crank, tq = estimate_point(car, v, a, r, rd)
        rows.append({"t_s": s["t"], "speed_kmh": v * 3.6, "rpm": r, "accel_ms2": a, "wheel_kw": p_road / 1000, "power_kw": p_crank / 1000,
                     "power_hp": p_crank / HP_W, "torque_nm": tq, "torque_lbft": tq / LBFT_NM})
    return [], {"rows": rows, "start_s": t0, "duration_s": dur, "speed_noise_ms": noise,
                "slope_checked": any(s["a_log"] is not None for s in inner)}


# ---------------------------------------------------------------- output

def svg_plot(pulls, banner):
    """Power (hp) and torque (N*m) against rpm, stdlib SVG. Two y axes; each is labelled by its own line colour."""
    W, H, L, R, T, B = 760, 440, 70, 70, 50, 50
    rows = [r for p in pulls for r in p["rows"]]
    x0, x1 = min(r["rpm"] for r in rows), max(r["rpm"] for r in rows)
    ymax = {k: max(r[k] for r in rows) * 1.1 for k in ("power_hp", "torque_nm")}
    px = lambda x: L + (x - x0) / (x1 - x0) * (W - L - R)
    py = lambda y, k: H - B - y / ymax[k] * (H - T - B)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="sans-serif" font-size="12">',
           f'<rect width="{W}" height="{H}" fill="white"/>']
    if banner:
        out.append(f'<text x="{W / 2}" y="20" text-anchor="middle" fill="#b00020" font-weight="bold">{banner}</text>')
    out.append(f'<text x="{W / 2}" y="40" text-anchor="middle">ESTIMATE from a road pull, not a dyno</text>')
    for k, col, x, side in (("power_hp", "#0072B2", L, "Power (hp, at the crank)"), ("torque_nm", "#D55E00", W - R, "Torque (N*m)")):
        for p in pulls:
            pts = " ".join(f"{px(r['rpm']):.1f},{py(r[k], k):.1f}" for r in p["rows"])
            out.append(f'<polyline fill="none" stroke="{col}" stroke-width="2" points="{pts}"/>')
        for i in range(6):
            y = ymax[k] * i / 5
            out.append(f'<text x="{x + (-6 if x == L else 6)}" y="{py(y, k) + 4:.1f}" text-anchor="{"end" if x == L else "start"}" fill="{col}">{y:.0f}</text>')
        out.append(f'<text x="{x}" y="{T - 8}" text-anchor="{"start" if x == L else "end"}" fill="{col}">{side}</text>')
    for i in range(6):
        x = x0 + (x1 - x0) * i / 5
        out.append(f'<text x="{px(x):.1f}" y="{H - B + 18}" text-anchor="middle">{x:.0f}</text>')
    out.append(f'<text x="{W / 2}" y="{H - 8}" text-anchor="middle">Engine speed (rpm)</text>')
    out.append(f'<rect x="{L}" y="{T}" width="{W - L - R}" height="{H - T - B}" fill="none" stroke="#888"/></svg>')
    return "\n".join(out)


def run_tool(log_path, car_path, out_dir, assume_full_throttle=False, log=print):
    car, ratios, limits, confirmed = load_car(car_path)
    samples, cols = read_log(log_path)
    banner = None if confirmed else "UNCONFIRMED CAR CONSTANTS: placeholders, this is NOT a real result"
    if banner:
        log("!" * 78 + f"\n!! {banner}\n!! Set confirmed = true in {car_path} only after every value is measured or read from a source.\n" + "!" * 78)
    use_thr = "throttle_pct" in cols
    if not use_thr and not assume_full_throttle:
        raise Rejected("no throttle_pct column: full throttle cannot be confirmed. Add the throttle column or pass --assume-full-throttle "
                       "(then any hard acceleration is treated as a full-load pull).")
    runs = find_runs(samples, limits, use_thr)
    if not runs:
        raise Rejected("no full-throttle pull found in the log" if use_thr else "no hard acceleration found in the log")
    accepted, decisions = [], []
    for n, (lo, hi) in enumerate(runs, start=1):
        why, res = process_pull(samples, lo, hi, car, ratios, limits)
        t0, t1 = samples[lo]["t"], samples[hi]["t"]
        decisions.append({"pull": n, "from_s": t0, "to_s": t1, "accepted": not why, "reasons": why})
        if why:
            log(f"pull {n} ({t0:.1f} to {t1:.1f} s) REJECTED:\n" + "\n".join(f"  - {w}" for w in why))
        else:
            res["id"] = n
            accepted.append(res)
            peak = max(res["rows"], key=lambda r: r["power_kw"])
            tpk = max(res["rows"], key=lambda r: r["torque_nm"])
            log(f"pull {n} ({t0:.1f} to {t1:.1f} s) accepted: peak {peak['power_hp']:.0f} hp at {peak['rpm']:.0f} rpm, "
                f"peak {tpk['torque_nm']:.0f} N*m ({tpk['torque_lbft']:.0f} lb-ft) at {tpk['rpm']:.0f} rpm  [ESTIMATE]")
    warnings = ["flat road, no wind and constant air density are ASSUMED; headwind, tailwind or slope bias the result (docs/journal/2026-12-17-tcan42-power-torque.md)",
                "drivetrain loss is one constant fraction; real loss changes with gear, rpm and temperature",
                "the result is an estimate, typically +-5 to +-15 % at best (not a measured accuracy); validate it against a known figure first"]
    if not any(p["slope_checked"] for p in accepted):
        warnings.append("no logged longitudinal acceleration: road slope was NOT checked")
    if not use_thr:
        warnings.append("full throttle was ASSUMED from hard acceleration (--assume-full-throttle)")
    if banner:
        warnings.insert(0, banner)
    if not accepted:
        raise Rejected("no pull passed the checks, so no number is given (reasons above)")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "results.csv"), "w", newline="") as f:
        if banner:
            f.write(f"# {banner}\n")
        f.write("# ESTIMATE from a road pull, not a dyno. Power and torque are at the crank, after the assumed drivetrain loss.\n")
        wr = csv.writer(f)
        keys = ["pull"] + list(accepted[0]["rows"][0])
        wr.writerow(keys)
        for p in accepted:
            for r in p["rows"]:
                wr.writerow([p["id"]] + [f"{r[k]:.4f}" for k in keys[1:]])
    with open(log_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(out_dir, "inputs.json"), "w") as f:
        json.dump({"tool_version": VERSION, "log_file": os.path.basename(log_path), "log_sha256": digest, "samples": len(samples),
                   "car_file": os.path.basename(car_path), "constants_confirmed": confirmed, "car": car, "gear_ratios": ratios,
                   "limits": limits, "assume_full_throttle": assume_full_throttle, "pulls": decisions, "warnings": warnings}, f, indent=2)
    with open(os.path.join(out_dir, "plot.svg"), "w") as f:
        f.write(svg_plot(accepted, banner))
    log(f"saved results.csv, inputs.json, plot.svg in {out_dir}")
    for w in warnings:
        log(f"WARNING: {w}")
    return accepted


def main(argv=None):
    ap = argparse.ArgumentParser(description="Offline power/torque ESTIMATE from a logged pull (not a dyno).")
    ap.add_argument("log")
    ap.add_argument("--car", required=True, help="car constants file (TOML)")
    ap.add_argument("--out", help="output folder (default: <log name>_power_torque next to the log)")
    ap.add_argument("--assume-full-throttle", action="store_true", help="log has no throttle column: treat hard acceleration as full throttle")
    a = ap.parse_args(argv)
    out = a.out or os.path.splitext(a.log)[0] + "_power_torque"
    try:
        run_tool(a.log, a.car, out, a.assume_full_throttle)
    except Rejected as e:
        print(f"REJECTED: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

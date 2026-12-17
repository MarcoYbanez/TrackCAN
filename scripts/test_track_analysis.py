#!/usr/bin/env python3
"""Tests for track_analysis.py on SYNTHETIC logs with answers worked out by hand (TCAN-52). No real GNSS data is involved anywhere.

    python3 -I scripts/test_track_analysis.py              # the tests
    python3 -I scripts/test_track_analysis.py --mutations  # break the tool in known ways; every break must make a test fail
"""
import csv
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import track_analysis as ta  # noqa: E402

G, RE = ta.G, 6371008.8  # RE written out again here, not imported
LAT0, LON0 = 45.0, -75.0
LINE = (LAT0 + math.degrees(10 / RE), LON0, LAT0 - math.degrees(10 / RE), LON0)  # x=0, from y=+10 to y=-10: cars at heading +x cross it left-ward


def latlon(x, y):
    return LAT0 + math.degrees(y / RE), LON0 + math.degrees(x / (RE * math.cos(math.radians(LAT0))))


# ------------------------------------------------------------ synthetic tracks: position, heading, curvature at distance s from the line
def circle(R):
    def f(s):
        p = s / R
        return R * math.sin(p), R - R * math.cos(p), p, 1 / R
    return f, 2 * math.pi * R


def oval(L, R):
    P = 2 * L + 2 * math.pi * R

    def f(s):
        s %= P
        if s < L:
            return s, 0, 0, 0
        if s < L + math.pi * R:
            p = (s - L) / R
            return L + R * math.sin(p), R - R * math.cos(p), p, 1 / R
        if s < 2 * L + math.pi * R:
            return L - (s - L - math.pi * R), 2 * R, math.pi, 0
        p = (s - 2 * L - math.pi * R) / R
        return -R * math.sin(p), R + R * math.cos(p), math.pi + p, 1 / R
    return f, P


def const_speed(v, P):  # tau -> (s, speed, accel); lap time P/v
    return lambda tau: (v * tau, v, 0.0), P / v


OV_L, OV_R = 200.0, 50.0
OV_P = 2 * OV_L + 2 * math.pi * OV_R


def braking(tau):  # 30 m/s to s=150 m, then -8 m/s2 to 20 m/s (1.25 s, 31.25 m), then 20 m/s: lap time worked out by hand below
    if tau < 5:
        return 30 * tau, 30.0, 0.0
    if tau < 6.25:
        u = tau - 5
        return 150 + 30 * u - 4 * u * u, 30 - 8 * u, -8.0
    return 181.25 + 20 * (tau - 6.25), 20.0, 0.0


BRAKING_LAP_S = 6.25 + (OV_P - 181.25) / 20  # 32.895463...

COLS = ta.COLS + ["seq"]


def gen(track, profile, lap_s, t0, t1, dt=0.1, sigma=0.0, seed=1):
    """Rows (dicts keyed by the file's columns) sampled every dt from t0 to t1; the profile repeats every lap_s."""
    rng = random.Random(seed)
    rows, k = [], 0
    while t0 + k * dt <= t1 + 1e-9:
        t = t0 + k * dt
        tau = t % lap_s
        s, v, a = profile(tau)
        x, y, h, c = track(s)
        la, lo = latlon(x + rng.gauss(0, sigma), y + rng.gauss(0, sigma))
        rows.append(dict(t_s=round(t, 6), lat_deg=f"{la:.10f}", lon_deg=f"{lo:.10f}", speed_mps=v, course_deg=(90 - math.degrees(h)) % 360,
                         fix_quality=1, ax_g=a / G, ay_g=v * v * c / G, az_g=1.0, gx_dps=0, gy_dps=0, gz_dps=math.degrees(v * c), rpm=3000,
                         gnss_valid=1, imu_valid=1, seq=k))
        k += 1
    return rows


def circle_log(laps=3, **kw):
    track, P = circle(100.0)
    prof, T = const_speed(20.0, P)  # lap time = 2*pi*100/20 = 10*pi s, by hand
    return gen(track, prof, T, -3.03, laps * T + 3.0, **kw), T


def oval_log(laps=3, **kw):
    track, P = oval(OV_L, OV_R)
    return gen(track, braking, BRAKING_LAP_S, -3.03, laps * BRAKING_LAP_S + 3.0, **kw)


def renumber(rows):
    for i, r in enumerate(rows):
        r["seq"] = i
    return rows


def write(rows, d, name="log.csv", spec=ta.SPEC):
    p = os.path.join(d, name)
    with open(p, "w", newline="") as f:
        f.write(f"#spec={spec}\n")
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    return p


def run(rows, line=LINE, **cfg):
    with tempfile.TemporaryDirectory() as d:
        return ta.analyse(ta.read_log(write(rows, d)), line, cfg)


def refused(rows, line=LINE, **cfg):
    try:
        run(rows, line, **cfg)
    except ta.AnalysisError as e:
        return str(e)
    return None


def close(a, b, tol, what=""):
    assert abs(a - b) <= tol, f"{what}: {a} vs {b} (tol {tol})"


# ------------------------------------------------------------ tests
def test_circle_lap_times_and_distance():
    rows, T = circle_log()
    close(T, 10 * math.pi, 1e-12, "hand value")
    laps, cmp_, issues, counts = run(rows)
    assert len(laps) == 3 and not issues and counts == dict(wrong_direction=0, debounced=0)
    for l in laps:
        assert l["valid"]
        close(l["time"], 10 * math.pi, 0.001, "lap time")
        close(l["dist"], 200 * math.pi, 200 * math.pi * 0.001, "lap distance")  # chords: shorter than the arc by ~dtheta^2/24 = 1.7e-5
    close(cmp_["stdev"], 0, 0.001, "stdev")
    close(cmp_["best"]["time"], 10 * math.pi, 0.001, "best")


def test_oval_lap_time_and_braking_point_hand_computed():
    laps, cmp_, issues, counts = run(oval_log())
    assert len(laps) == 3 and all(l["valid"] for l in laps) and not issues
    for n, l in enumerate(laps):
        close(l["time"], BRAKING_LAP_S, 0.005, "lap time")  # the profile steps 20 -> 30 m/s at the line: linear interpolation over one 0.1 s sample is off by ~1 ms there
        close(l["dist"], OV_P, OV_P * 0.001, "perimeter 400+100*pi")
        assert len(l["brakes"]) == 1
        tk = -3.03 + 0.1 * math.ceil((n * BRAKING_LAP_S + 5.0 + 3.03) / 0.1 - 1e-9)  # first sample at or after the onset
        u = tk - n * BRAKING_LAP_S - 5
        close(l["brakes"][0], 150 + 30 * u - 4 * u * u, 0.05, "braking zone start")
    close(BRAKING_LAP_S, 32.8954627, 1e-6, "hand value")


def test_noise_error_matches_the_noise_model_only():
    """sigma 0.5 m per axis: a crossing time is off by about sqrt(2/3)*sigma/v = 0.0204 s, a lap time by sqrt(2) of that = 0.0289 s (model)."""
    pred = math.sqrt(2) * math.sqrt(2 / 3) * 0.5 / 20
    errs = []
    for seed in range(60):
        rows, T = circle_log(sigma=0.5, seed=seed)
        errs += [l["time"] - T for l in run(rows)[0]]
    rms = math.sqrt(sum(e * e for e in errs) / len(errs))
    assert 0.6 * pred < rms < 1.4 * pred, (rms, pred)
    assert max(abs(e) for e in errs) < 0.2
    test_noise_error_matches_the_noise_model_only.rms = (rms, pred, len(errs))


def test_gap_inside_a_lap_invalidates_only_that_lap():
    rows, T = circle_log()
    rows = renumber([r for r in rows if not T + 10 <= r["t_s"] <= T + 11.5])
    laps, cmp_, issues, _ = run(rows)
    assert [l["valid"] for l in laps] == [True, False, True]
    assert any("gap" in x for x in laps[1]["reasons"]) and "time" not in laps[1]
    assert [i["kind"] for i in issues] == ["gap"]
    close(laps[0]["time"], T, 0.001), close(laps[2]["time"], T, 0.001)
    assert cmp_["n_valid"] == 2


def test_gap_over_the_line_does_not_merge_laps():
    rows, T = circle_log()
    rows = renumber([r for r in rows if not T - 1 <= r["t_s"] <= T + 1])  # the crossing at t=T is lost
    laps, *_ = run(rows)
    assert [l["valid"] for l in laps] == [False, True]  # [0, 2T] is not reported as a 2T lap
    close(laps[1]["time"], T, 0.001)


def test_dropped_sample_found_by_sequence_number():
    rows, T = circle_log()
    del rows[int((T + 10 + 3.03) / 0.1) + 3]  # one sample, seq jumps by 2, no time gap beyond 0.5 s
    laps, _, issues, _ = run(rows)
    assert [i["kind"] for i in issues] == ["dropped"] and [l["valid"] for l in laps] == [True, False, True]


def test_low_fix_and_invalid_flag():
    for field, bad in (("fix_quality", 0), ("gnss_valid", 0)):
        rows, T = circle_log()
        for r in rows:
            if T + 5 <= r["t_s"] <= T + 8:
                r[field] = bad
        laps, _, issues, _ = run(rows)
        assert [l["valid"] for l in laps] == [True, False, True] and issues[0]["kind"] == "low_fix", field
    rows, T = circle_log()
    for r in rows:
        if r["t_s"] > 1:
            r["fix_quality"] = 0
    assert "no usable fix" in refused(rows)
    for r in rows:
        r["fix_quality"] = 0
    assert "no sample has a valid GNSS fix" in refused(rows)


def test_stale_position_is_flagged():
    rows, T = circle_log()
    hold = [r for r in rows if T + 10 <= r["t_s"] <= T + 11][0]
    for r in rows:
        if T + 10 <= r["t_s"] <= T + 11:
            r["lat_deg"], r["lon_deg"] = hold["lat_deg"], hold["lon_deg"]
    laps, _, issues, _ = run(rows)
    assert [i["kind"] for i in issues] == ["stale"] and [l["valid"] for l in laps] == [True, False, True]
    close(issues[0]["t1"] - issues[0]["t0"], 1.0, 0.11, "stale span")


def test_time_going_backwards_or_repeating_is_refused():
    rows, T = circle_log()
    a = [dict(r) for r in rows]
    a[100]["t_s"] = a[99]["t_s"]
    assert "does not increase" in refused(a)
    b = [dict(r) for r in rows]
    b[100]["t_s"] = b[98]["t_s"]
    assert "does not increase" in refused(b)


def test_imu_invalid_keeps_the_lap_time_but_not_the_g_values():
    rows = oval_log()
    for r in rows:
        if BRAKING_LAP_S + 3 <= r["t_s"] <= BRAKING_LAP_S + 4:
            r["imu_valid"] = 0
    laps, *_ = run(rows)
    assert [l["valid"] for l in laps] == [True] * 3 and laps[1]["brakes"] is None and laps[0]["brakes"] and laps[2]["brakes"]
    close(laps[1]["time"], BRAKING_LAP_S, 0.005)


def test_wrong_direction_is_not_a_lap():
    rows, T = circle_log()
    swapped = LINE[2:] + LINE[:2]
    msg = refused(rows, swapped)
    assert msg and "wrong-direction crossings seen: 4" in msg, msg
    laps, *_ = run(rows, swapped, reverse=True)
    assert len(laps) == 3 and all(l["valid"] for l in laps)


def row(t, x, y, **kw):
    la, lo = latlon(x, y)
    d = dict(t_s=t, lat_deg=f"{la:.10f}", lon_deg=f"{lo:.10f}", speed_mps=20, course_deg=90, fix_quality=1, ax_g=0, ay_g=0, az_g=1, gx_dps=0, gy_dps=0,
             gz_dps=0, rpm="", gnss_valid=1, imu_valid=1, seq="")
    d.update(kw)
    return d


def test_jitter_at_the_line_counts_one_crossing_per_pass():
    xs = [-4, -2, 0.3, -0.3, 0.3, -0.3, 0.3, 2, 4]  # forward, back, forward, back, forward
    rows = []
    for c in (0.0, 30.0):
        rows += [row(c - 0.2 + 0.1 * i, x, 0) for i, x in enumerate(xs)]
        if c == 0.0:
            rows.append(row(15.0, 100, 100))  # far away (the car has gone round); the jump back crosses the line the wrong way once
    laps, _, _, counts = run(rows, max_gap=100)
    assert len(laps) == 1 and counts == dict(wrong_direction=5, debounced=4), (len(laps), counts)
    close(laps[0]["t0"], -0.1 + 0.1 * (2 / 2.3), 1e-6, "first crossing, interpolated by hand: 2/2.3 of the way")
    close(laps[0]["time"], 30.0, 1e-6, "lap time")


def test_crossing_outside_the_line_segment_is_ignored():
    rows = [row(0.1 * i, -4 + 0.4 * i, 30) for i in range(20)]  # crosses x=0 at y=30, 20 m beyond the end of the 20 m line
    assert "fewer than 2" in refused(rows)


def test_one_crossing_is_not_a_lap():
    rows, T = circle_log(1)
    assert "fewer than 2" in refused([r for r in rows if r["t_s"] < T - 1])


def test_projection_against_haversine():
    def hav(a, b):
        p1, p2 = math.radians(a[0]), math.radians(b[0])
        h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
        return 2 * RE * math.asin(math.sqrt(h))
    worst = 0
    for lat in (0.0, 45.0, 60.0):
        o = (lat, 10.0)
        for dx, dy in ((2000, 0), (0, 2000), (1400, 1400), (-1400, 1400), (3000, 3000)):
            q = (lat + math.degrees(dy / RE), 10.0 + math.degrees(dx / (RE * math.cos(math.radians(lat)))))
            x, y = ta.to_xy(q[0], q[1], o)
            worst = max(worst, abs(math.hypot(x, y) - hav(o, q)))
            if (dx, dy) != (3000, 3000):
                assert abs(math.hypot(x, y) - hav(o, q)) < 0.3, (lat, dx, dy)
    test_projection_against_haversine.worst = worst
    assert refused([row(0, 0, 0), row(1, 25000, 0)], max_gap=5) and "extent" in refused([row(0, 0, 0), row(1, 25000, 0)], max_gap=5)


def test_stdev_uses_n_minus_1():
    close(ta.stdev([10, 12, 14]), 2.0, 1e-12)
    assert ta.stdev([5]) is None


def test_adapter_rejects_bad_files():
    rows, _ = circle_log(1)
    with tempfile.TemporaryDirectory() as d:
        for what, p in (("spec", write(rows, d, spec="other")), ):
            try:
                ta.read_log(p)
            except ta.AnalysisError as e:
                assert "#spec=" in str(e)
            else:
                raise AssertionError(what)
        r2 = [{k: v for k, v in r.items() if k != "gz_dps"} for r in rows]
        p = os.path.join(d, "m.csv")
        with open(p, "w", newline="") as f:
            f.write(f"#spec={ta.SPEC}\n")
            w = csv.DictWriter(f, fieldnames=[c for c in COLS if c != "gz_dps"])
            w.writeheader()
            w.writerows(r2)
        try:
            ta.read_log(p)
        except ta.AnalysisError as e:
            assert "gz_dps" in str(e)
        else:
            raise AssertionError("missing column")
        rows[3]["lat_deg"] = "north"
        try:
            ta.read_log(write(rows, d))
        except ta.AnalysisError as e:
            assert "unreadable" in str(e)
        else:
            raise AssertionError("bad number")
        # extra engine channels pass through, rpm may be blank
        rows, _ = circle_log(1)
        for r in rows:
            r["oil_psi"] = 40
            r["rpm"] = ""
        p = os.path.join(d, "x.csv")
        with open(p, "w", newline="") as f:
            f.write(f"#spec={ta.SPEC}\n")
            w = csv.DictWriter(f, fieldnames=COLS + ["oil_psi"])
            w.writeheader()
            w.writerows(rows)
        s = ta.read_log(p)
        assert s[0]["extra"] == {"oil_psi": "40"} and s[0]["rpm"] is None


def test_cli_end_to_end():
    with tempfile.TemporaryDirectory() as d:
        p = write(oval_log(), d)
        cmd = [sys.executable, "-I", os.path.join(HERE, "track_analysis.py"), p, "--line", ",".join(map(str, LINE)), "--outdir", os.path.join(d, "o")]
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        with open(os.path.join(d, "o", "summary.csv")) as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 3 and all(x["valid"] == "1" for x in rows)
        close(float(rows[0]["lap_time_s"]), BRAKING_LAP_S, 0.001)
        assert rows[0]["delta_to_best_s"] and 150 <= float(rows[0]["brake_zone_starts_m"]) < 154
        svg = open(os.path.join(d, "o", "track.svg")).read()
        assert svg.count("<polyline") >= 5 and "Yaw rate" in svg
        bad = subprocess.run(cmd[:5] + ["0,0,0,0.0001"] + cmd[6:], capture_output=True, text=True)
        assert bad.returncode == 2 and "REFUSED" in bad.stderr


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_")]


def main():
    bad = 0
    for t in TESTS:
        try:
            t()
            print("ok    " + t.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print(f"FAIL  {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(TESTS) - bad}/{len(TESTS)} tests passed")
    if hasattr(test_noise_error_matches_the_noise_model_only, "rms"):
        print("noise model: lap-time error RMS %.4f s measured vs %.4f s predicted, %d laps" % test_noise_error_matches_the_noise_model_only.rms)
    if hasattr(test_projection_against_haversine, "worst"):
        print("projection vs haversine, worst error over the test points (up to 4.2 km, lat 0-60): %.3f m" % test_projection_against_haversine.worst)
    return 1 if bad else 0


MUTATIONS = [  # (what, old, new): each edit of track_analysis.py must make at least one test fail
    ("accept wrong-direction crossings", 'if da >= 0:\n                counts["wrong_direction"] += 1\n                continue', 'if False:\n                continue'),
    ("no debounce", 't - times[-1][0] < cfg["min_lap"]', 't - times[-1][0] < 0'),
    ("no interpolation of the crossing time", "f = -da / (db - da)", "f = 0.5"),
    ("time gaps not flagged", 'if b["t"] - a["t"] > cfg["max_gap"]:\n            issues', 'if False:\n            issues'),
    ("defect does not invalidate the lap", 'lap["valid"] = False\n', 'lap["valid"] = True\n'),
    ("fix quality ignored", 's["gnss_ok"] and s["fix"] >= cfg["min_fix"]', 's["gnss_ok"]'),
    ("braking threshold ignored", 's["ax"] <= -cfg["brake_g"]', 's["ax"] <= 0'),
    ("projection without cos(lat)", "* R_EARTH * k", "* R_EARTH"),
    ("dropped samples not flagged", "% 65536 != 1", "% 65536 < 0"),
    ("stale position not flagged", 'b["speed"] > 1.0', 'b["speed"] > 1e9'),
    ("repeated timestamp accepted", 'if b["t"] <= a["t"]:', 'if b["t"] < a["t"]:'),
    ("IMU invalid not honoured", 'lap["imu_ok"] = False', 'lap["imu_ok"] = True'),
    ("one crossing accepted as a lap", 'len(crossings) < 2', 'len(crossings) < 1'),
    ("mostly-bad log not refused", 'bad > cfg["max_bad_fraction"] * len(samples)', 'bad > 1e9'),
    ("distance not along the path", "math.hypot(q[1] - p[1], q[2] - p[2])", "abs(q[1] - p[1])"),
    ("stdev divides by n", "/ (len(v) - 1))", "/ len(v))"),
    ("crossing beyond the line's end accepted", "if not 0 <= u <= 1:", "if False:"),
    ("gap over the line merges laps", 'or b["t"] - a["t"] > cfg["max_gap"]:\n            continue', ':\n            continue'),
]


def mutations():
    src = open(os.path.join(HERE, "track_analysis.py")).read()
    missed = 0
    for what, old, new in MUTATIONS:
        assert src.count(old) == 1, f"mutation text not found exactly once: {what}"
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "track_analysis.py"), "w").write(src.replace(old, new))
            shutil.copy(os.path.join(HERE, "test_track_analysis.py"), d)
            r = subprocess.run([sys.executable, "-I", os.path.join(d, "test_track_analysis.py")], capture_output=True, text=True)
        caught = r.returncode != 0
        missed += not caught
        print(f"{'caught' if caught else 'MISSED'}  {what}")
    print(f"{len(MUTATIONS) - missed}/{len(MUTATIONS)} mutations caught")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(mutations() if "--mutations" in sys.argv else main())

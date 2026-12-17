#!/usr/bin/env python3
"""Tests for estimate_power_torque.py (TCAN-42): hand-computed spot checks, synthetic pulls built by the FORWARD equations that the
inverse must recover, and every rejection path (each must pass a good log and fail a log broken in exactly that way).

    python3 -I scripts/test_estimate_power_torque.py
"""
import math
import os
import random
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import estimate_power_torque as E  # noqa: E402

CHECKS = 0


def check(cond, msg):
    global CHECKS
    CHECKS += 1
    if not cond:
        raise AssertionError(msg)


def close(a, b, rel, msg):
    check(abs(a - b) <= rel * abs(b), f"{msg}: {a} vs {b} (tolerance {rel * 100}%)")


# A made-up test car (NOT the owner's car). Gear 3 is 1.5, final drive 4.0, so 6.0 engine revs per wheel rev.
CAR = {"mass_kg": 1400.0, "cda_m2": 0.65, "crr": 0.013, "drivetrain_loss": 0.15, "tyre_circumference_m": 1.95, "final_drive": 4.0,
       "wheel_inertia_kgm2": 3.0, "engine_inertia_kgm2": 0.2, "air_density_kg_m3": 1.2}
RATIOS = [3.5, 2.2, 1.5, 1.1, 0.85]


def true_torque(rpm):
    """The known engine (crank) torque curve of the synthetic car, N*m: rises to a peak at 4500 rpm then falls."""
    return 200 + 0.03 * (rpm - 2000) if rpm < 4500 else 275 - 0.05 * (rpm - 4500)


def forward_pull(gear=3, t_end=12.0, hz=20, rpm0=2500.0, car=CAR):
    """Integrate the forward equations (dt 1 ms) and sample at hz. a = (eta G T/r - R) / (m + Iw/r^2 + eta Ie G^2/r^2): the engine's own
    inertia is carried by the crank, the wheel inertia by the road side. Returns a list of dicts: t, v (m/s), rpm, a, torque, power_w."""
    r = car["tyre_circumference_m"] / (2 * math.pi)
    G = RATIOS[gear - 1] * car["final_drive"]
    eta = 1 - car["drivetrain_loss"]
    v = rpm0 * car["tyre_circumference_m"] / (60 * G)
    out, t, dt = [], 0.0, 0.001
    nxt = 0.0
    while t <= t_end + 1e-9:
        rpm = v / r * G * 60 / (2 * math.pi)
        T = true_torque(rpm)
        R = car["crr"] * car["mass_kg"] * E.G + 0.5 * car["air_density_kg_m3"] * car["cda_m2"] * v * v
        a = (eta * G * T / r - R) / (car["mass_kg"] + car["wheel_inertia_kgm2"] / r ** 2 + eta * car["engine_inertia_kgm2"] * G * G / r ** 2)
        if t >= nxt - 1e-9:
            out.append({"t": round(t, 3), "v": v, "rpm": rpm, "a": a, "torque": T, "power_w": T * rpm * 2 * math.pi / 60})
            nxt += 1 / hz
        v += a * dt
        t += dt
    return out


def to_rows(pull, gear=3, throttle=100.0, noise=0.0, seed=1, t0=100.0, with_accel=False, quantize=True):
    rnd = random.Random(seed)
    rows = []
    for s in pull:
        v = s["v"] + rnd.gauss(0, noise)
        rows.append({"t_s": f"{t0 + s['t']:.3f}", "speed_kmh": f"{v * 3.6:.2f}" if quantize else f"{v * 3.6:.6f}", "rpm": f"{s['rpm']:.0f}" if quantize else f"{s['rpm']:.4f}",
                     "accel_long_ms2": f"{s['a']:.3f}" if with_accel else "", "gear": "" if gear is None else str(gear),
                     "throttle_pct": "" if throttle is None else f"{throttle:.0f}", "valid": "1"})
    return rows


def write_log(path, rows, cols=("t_s", "speed_kmh", "rpm", "accel_long_ms2", "gear", "throttle_pct", "valid"), first=E.FORMAT_LINE):
    with open(path, "w") as f:
        f.write(first + "\n" + ",".join(cols) + "\n")
        for r in rows:
            f.write(",".join(r[c] for c in cols) + "\n")


def write_car(path, car=CAR, ratios=RATIOS, confirmed=True, extra=""):
    with open(path, "w") as f:
        f.write(f"[car]\nconfirmed = {'true' if confirmed else 'false'}\n")
        for k, v in car.items():
            f.write(f"{k} = {v}\n")
        f.write(f"[gears]\nratios = {list(ratios)}\n{extra}")


def run(rows, car=CAR, ratios=RATIOS, confirmed=True, extra="", cols=("t_s", "speed_kmh", "rpm", "accel_long_ms2", "gear", "throttle_pct", "valid"),
        assume=False, first=E.FORMAT_LINE):
    """Returns (accepted pulls or None, log text). None = rejected (Rejected raised)."""
    with tempfile.TemporaryDirectory() as d:
        write_log(os.path.join(d, "l.csv"), rows, cols, first)
        write_car(os.path.join(d, "car.toml"), car, ratios, confirmed, extra)
        msgs = []
        try:
            acc = E.run_tool(os.path.join(d, "l.csv"), os.path.join(d, "car.toml"), os.path.join(d, "out"), assume, log=msgs.append)
        except E.Rejected as e:
            return None, "\n".join(msgs + [str(e)])
        files = sorted(os.listdir(os.path.join(d, "out")))
        check(files == ["inputs.json", "plot.svg", "results.csv"], f"output files {files}")
        return acc, "\n".join(msgs)


def rejects(rows, needle, **kw):
    acc, text = run(rows, **kw)
    check(acc is None, f"expected a rejection containing {needle!r}, but a result was produced")
    check(needle in text, f"rejection text lacks {needle!r}:\n{text}")


# ---------------------------------------------------------------- 1. hand-computed spot checks
def spot_checks():
    c = {"mass_kg": 1000.0, "cda_m2": 0.5, "crr": 0.01, "drivetrain_loss": 0.2, "tyre_circumference_m": 2 * math.pi,  # r = 1 m
         "wheel_inertia_kgm2": 0.0, "engine_inertia_kgm2": 0.0, "air_density_kg_m3": 1.2}
    # v=20, a=2: F = 1000*2 + 0.01*1000*9.80665 + 0.5*1.2*0.5*400 = 2000 + 98.0665 + 120 = 2218.0665 N; P_road = 44361.33 W
    p_road, p_crank, tq = E.estimate_point(c, 20.0, 2.0, 3000.0, 0.0)
    close(p_road, 44361.33, 1e-6, "road power")
    close(p_crank, 55451.66, 1e-6, "crank power = road / 0.8")
    close(tq, 55451.66 / (3000 * 2 * math.pi / 60), 1e-6, "torque = P / omega (omega = 314.159 rad/s, T = 176.5 N*m)")
    close(tq, 176.51, 1e-3, "torque value worked by hand")
    close(p_crank / E.HP_W, 74.36, 1e-3, "hp worked by hand")
    # engine inertia: Ie=0.2, 600 rpm/s = 62.8319 rad/s^2 -> 0.2 * 314.159 * 62.8319 = 3947.84 W added AFTER the loss division
    c2 = dict(c, engine_inertia_kgm2=0.2)
    close(E.estimate_point(c2, 20.0, 2.0, 3000.0, 600.0)[1] - p_crank, 3947.84, 1e-5, "engine inertia power")
    # wheel inertia: Iw=10 at r=1 adds 10*2*20 = 400 W on the road, 500 W at the crank
    c3 = dict(c, wheel_inertia_kgm2=10.0)
    close(E.estimate_point(c3, 20.0, 2.0, 3000.0, 0.0)[1] - p_crank, 500.0, 1e-6, "wheel inertia power")
    # the torque form T = F r / (G eta) must agree with P/omega when speed and rpm are consistent: v=20, r=1 -> w_w=20, G=5 -> 1000 rad/s... use rpm
    G = 5.0
    rpm = 20.0 / 1.0 * G * 60 / (2 * math.pi)
    F = 2218.0665
    close(E.estimate_point(c, 20.0, 2.0, rpm, 0.0)[2], F * 1.0 / (G * 0.8), 1e-9, "torque form F r / (G eta) agrees with P / omega")
    # speed/rpm ratio: 3000 rpm, 20 m/s, C = 2 pi -> 3000*2pi/(60*20) = 15.708 engine revs per wheel rev
    close(E.ratio_of(3000.0, 20.0, c), 3000 * 2 * math.pi / 1200, 1e-12, "ratio")
    # Savitzky-Golay on an exact quadratic returns it exactly, with the exact slope
    y = [3 + 2 * (i * 0.1) + 0.5 * (i * 0.1) ** 2 for i in range(20)]
    sm, d = E.sg(y, 7, 0.1)
    check(abs(sm[0] - y[3]) < 1e-9 and abs(d[0] - (2 + (3 * 0.1))) < 1e-9, "SG exact on a quadratic")
    check(len(sm) == 14, "SG drops half a window each side")


# ---------------------------------------------------------------- 2. the inverse recovers the forward model
def recover(rows, pull, tol, label, **kw):
    acc, text = run(rows, **kw)
    check(acc is not None and len(acc) == 1, f"{label}: expected one accepted pull:\n{text}")
    worst_p = worst_t = 0.0
    for r in acc[0]["rows"]:
        s = min(pull, key=lambda q: abs(q["t"] + 100.0 - r["t_s"]))
        # the truth at the smoothed point's own rpm (the curve is known as a function of rpm)
        T = true_torque(r["rpm"])
        P = T * r["rpm"] * 2 * math.pi / 60
        worst_t = max(worst_t, abs(r["torque_nm"] / T - 1))
        worst_p = max(worst_p, abs(r["power_kw"] * 1000 / P - 1))
    check(worst_p <= tol and worst_t <= tol, f"{label}: worst error power {worst_p * 100:.2f}% torque {worst_t * 100:.2f}% over tolerance {tol * 100}%")
    return worst_p, worst_t


def recovery():
    pull = forward_pull()
    rpms = [s["rpm"] for s in pull]
    check(min(rpms) < 2600 and max(rpms) > 5000, f"synthetic pull spans {min(rpms):.0f} to {max(rpms):.0f} rpm")
    # DBC-resolution quantisation (0.01 km/h, 1 rpm) only: 1.5 %. The worst point (1.1 %) is the sharp kink of the synthetic torque curve at 4500 rpm that the smoother rounds
    recover(to_rows(pull), pull, 0.015, "quantised, no noise")
    # no gear column: the gear is found from speed/rpm
    recover(to_rows(pull, gear=None), pull, 0.015, "gear inferred", cols=("t_s", "speed_kmh", "rpm", "throttle_pct", "valid"))
    # 10 Hz and 50 Hz sampling
    for hz in (10, 50):
        p = forward_pull(hz=hz)
        recover(to_rows(p), p, 0.015, f"{hz} Hz")
    # speed noise 0.03 m/s (0.1 km/h) sigma, several seeds -> worst single point within 7 %
    for seed in (1, 2, 3, 4, 5):
        recover(to_rows(pull, noise=0.03, seed=seed), pull, 0.07, f"noise seed {seed}")
    # a different gear
    p2 = forward_pull(gear=2, t_end=6.0, rpm0=3000.0)
    recover(to_rows(p2, gear=2), p2, 0.03, "gear 2")
    # logged long. accel equal to the truth: the slope check passes
    recover(to_rows(pull, with_accel=True), pull, 0.015, "with accel column")
    # the forward model itself: first sample, torque curve peak sanity (hand: 200 + 0.03*500 = 215 at 2500 rpm)
    close(true_torque(2500.0), 215.0, 1e-12, "torque curve at 2500")


# ---------------------------------------------------------------- 3. every rejection path
def rejections():
    pull = forward_pull()
    good = to_rows(pull)
    n = len(good)
    # --- constants
    rejects(good, "missing or non-numeric constants: mass_kg", car={k: v for k, v in CAR.items() if k != "mass_kg"})
    rejects(good, "missing or non-numeric constants: cda_m2, crr", car={k: v for k, v in CAR.items() if k not in ("cda_m2", "crr")})
    rejects(good, "[gears] ratios is empty", ratios=[])
    rejects(good, "outside the plausible range", car=dict(CAR, mass_kg=3300 * 2.2))
    rejects(good, "outside the plausible range", car=dict(CAR, tyre_circumference_m=77.0))
    rejects(good, "unknown limit", extra="[limits]\nbogus = 1\n")
    # --- the log file itself
    rejects(good, "unversioned log format", first="# something else")
    rejects(good, "required column 'rpm' is missing", cols=("t_s", "speed_kmh", "throttle_pct"))
    bad = [dict(r) for r in good]
    bad[40]["rpm"] = "nan"
    rejects(bad, "rpm is not finite")
    bad = [dict(r) for r in good]
    bad[40]["speed_kmh"] = "fast"
    rejects(bad, "speed_kmh is not a number")
    bad = [dict(r) for r in good]
    bad[40]["t_s"] = bad[38]["t_s"]
    rejects(bad, "time does not increase")
    bad = [dict(r) for r in good]
    bad[40]["rpm"] = "-5"
    rejects(bad, "negative speed or rpm")
    # --- throttle
    rejects(to_rows(pull, throttle=None), "no throttle_pct column", cols=("t_s", "speed_kmh", "rpm", "gear", "valid"))
    rejects(to_rows(pull, throttle=60), "no full-throttle pull found")
    acc, _ = run(to_rows(pull), cols=("t_s", "speed_kmh", "rpm", "gear", "valid"), assume=True)
    check(acc is not None, "--assume-full-throttle accepts a hard pull")
    # --- gear
    rejects(to_rows(pull, gear=7), "gear 7 is not in the car file")
    r = to_rows(pull)
    for x in r[100:]:
        x["gear"] = "4"
    rejects(r, "gear changes inside the pull")
    r = to_rows(pull)
    r[60]["gear"] = ""
    rejects(r, "gear unknown for some samples")
    r = to_rows(pull)
    for x in r:
        x["gear"] = "0"
    rejects(r, "gear unknown")
    rejects(to_rows(pull, gear=4), "the data fits gear 3")  # the column says 4, speed and rpm say 3
    # no gear column, rpm that fits no gear at all
    r = to_rows(pull, gear=None)
    for x in r:
        x["rpm"] = f"{float(x['rpm']) * 1.25:.0f}"
    rejects(r, "speed and rpm disagree", cols=("t_s", "speed_kmh", "rpm", "throttle_pct", "valid"))
    # no gear column, a shift in the middle: rpm drops to the next gear's ratio
    r = to_rows(pull, gear=None)
    for x in r[120:]:
        x["rpm"] = f"{float(x['rpm']) * 1.5 / 1.1:.0f}"
    rejects(r, "gear unknown and the speed/rpm ratio matches more than one gear", cols=("t_s", "speed_kmh", "rpm", "throttle_pct", "valid"))
    # --- wheelspin: rpm runs away from speed for the middle of the pull (clutch or tyres)
    r = to_rows(pull)
    for x in r[40:90]:
        x["rpm"] = f"{float(x['rpm']) * 1.12:.0f}"
    rejects(r, "wheelspin, clutch slip, wrong gear")
    # a 3 % excess is inside the tolerance: still accepted (the tolerance is deliberate)
    r = to_rows(pull)
    for x in r[40:90]:
        x["rpm"] = f"{float(x['rpm']) * 1.03:.0f}"
    check(run(r)[0] is not None, "3 % ratio error is inside the 5 % tolerance")
    # --- too short / too small a rev range
    short = forward_pull(t_end=3.0)
    rejects(to_rows(short), "too short: 3.0 s")
    slow = forward_pull(gear=5, t_end=4.5)  # 5th gear: 2500 to 3030 rpm in 4.5 s
    rejects(to_rows(slow, gear=5), "rev range too small")
    # --- acceleration fades toward top speed (5th gear, 40 s): not a clean full-load pull
    rejects(to_rows(forward_pull(gear=5, t_end=40), gear=5), "not a clean full-load pull")
    # --- noise
    rejects(to_rows(pull, noise=0.4, seed=3), "too noisy")
    # --- stale / lost data
    r = to_rows(pull)
    del r[100:106]
    rejects(r, "stale or lost data: a 0.35 s gap")
    r = to_rows(pull)
    for x in r[80:90]:
        x["speed_kmh"] = r[80]["speed_kmh"]
    rejects(r, "stale speed: the same value repeated")
    r = to_rows(pull)
    for x in r[80:90]:
        x["rpm"] = r[80]["rpm"]
    rejects(r, "stale rpm")
    r = to_rows(pull)
    r[70]["valid"] = "0"
    rejects(r, "flagged invalid")
    r = to_rows(pull)
    del r[50:52]  # a 0.15 s gap (two missing samples at 20 Hz) is under the 0.25 s gap limit but is uneven spacing
    rejects(r, "spacing is uneven")
    # --- not full load
    rejects(good[:40], "too short")
    r = to_rows(pull)
    for x in r:
        x["speed_kmh"] = f"{float(x['speed_kmh']) * 0 + 50:.2f}"  # constant speed: never accelerates (also frozen)
    rejects(r, "stale speed")
    # --- slope: the logged accelerometer reads 0.6 m/s^2 more than the wheel speed derivative gives (about a 6 % grade)
    r = to_rows(pull, with_accel=True)
    for x in r:
        x["accel_long_ms2"] = f"{float(x['accel_long_ms2']) + 0.6:.3f}"
    rejects(r, "road slope, sensor offset or bad speed")
    # a 0.1 m/s^2 offset is inside the limit
    r = to_rows(pull, with_accel=True)
    for x in r:
        x["accel_long_ms2"] = f"{float(x['accel_long_ms2']) + 0.1:.3f}"
    check(run(r)[0] is not None, "0.1 m/s^2 accel offset is inside the limit")
    # --- two pulls in one log: a good one is kept, a bad one is named and rejected
    r2 = to_rows(pull, t0=200.0)
    for x in r2[40:90]:
        x["rpm"] = f"{float(x['rpm']) * 1.12:.0f}"
    idle_row = dict(good[0], throttle_pct="0", t_s="150.000")
    acc, text = run(good + [idle_row] + r2)
    check(acc is not None and len(acc) == 1 and acc[0]["id"] == 1, "good pull kept")
    check("pull 2" in text and "REJECTED" in text, "bad second pull reported")
    check(n > 200, "synthetic pull length")


# ---------------------------------------------------------------- 4. output, warnings, command line
def outputs():
    import json
    import subprocess
    pull = forward_pull()
    rows = to_rows(pull)
    acc, text = run(rows, confirmed=False)
    check(acc is not None and "UNCONFIRMED CAR CONSTANTS" in text and "ESTIMATE" in text, "loud warning when unconfirmed")
    acc, text = run(rows, confirmed=True)
    check("UNCONFIRMED" not in text and "WARNING: flat road" in text and "slope was NOT checked" in text, "confirmed run: no banner, standing caveats")
    with tempfile.TemporaryDirectory() as d:
        write_log(os.path.join(d, "l.csv"), rows)
        write_car(os.path.join(d, "car.toml"), confirmed=False)
        out = os.path.join(d, "o")
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "estimate_power_torque.py"), "--car", os.path.join(d, "car.toml"), "--out", out, os.path.join(d, "l.csv")],
                           capture_output=True, text=True)
        check(r.returncode == 0 and "!!" in r.stdout and "accepted" in r.stdout, f"CLI success: {r.stdout}{r.stderr}")
        meta = json.load(open(os.path.join(out, "inputs.json")))
        check(meta["car"]["mass_kg"] == 1400.0 and meta["constants_confirmed"] is False and meta["gear_ratios"] == RATIOS and len(meta["log_sha256"]) == 64
              and meta["pulls"][0]["accepted"] is True and meta["limits"]["min_pull_s"] == 4.0, "inputs.json holds the inputs used")
        csvtext = open(os.path.join(out, "results.csv")).read()
        check(csvtext.startswith("# UNCONFIRMED") and "pull,t_s,speed_kmh,rpm" in csvtext, "results.csv is stamped and has a header")
        svg = open(os.path.join(out, "plot.svg")).read()
        check(svg.startswith("<svg") and "UNCONFIRMED" in svg and "not a dyno" in svg and svg.count("<polyline") == 2, "plot has both curves and the stamp")
        # CLI rejection: exit 2, message on stderr, no outputs
        os.remove(os.path.join(d, "car.toml"))
        write_car(os.path.join(d, "car.toml"), ratios=[])
        out2 = os.path.join(d, "o2")
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "estimate_power_torque.py"), "--car", os.path.join(d, "car.toml"), "--out", out2, os.path.join(d, "l.csv")],
                           capture_output=True, text=True)
        check(r.returncode == 2 and "REJECTED" in r.stderr and not os.path.exists(out2), "CLI rejects with exit 2 and writes nothing")
    # the shipped placeholder car file must refuse to run (gear ratios are empty on purpose)
    try:
        E.load_car(os.path.join(HERE, "power_torque_car.toml"))
        check(False, "shipped car file must be refused")
    except E.Rejected as e:
        check("ratios is empty" in str(e), "shipped car file refused for its empty gears")


if __name__ == "__main__":
    for step in (spot_checks, recovery, rejections, outputs):
        step()
    print(f"{CHECKS} checks passed")

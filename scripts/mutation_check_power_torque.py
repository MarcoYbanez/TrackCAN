#!/usr/bin/env python3
"""Mutation check for estimate_power_torque.py (TCAN-42): each deliberate bug must make test_estimate_power_torque.py FAIL.

    python3 -I scripts/mutation_check_power_torque.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = "estimate_power_torque.py"
MUTATIONS = [  # (what, exact text in the tool, replacement)
    ("aero term loses its 1/2", "0.5 * c[\"air_density_kg_m3\"]", "1.0 * c[\"air_density_kg_m3\"]"),
    ("rolling resistance dropped", "c[\"crr\"] * c[\"mass_kg\"] * G", "0 * c[\"mass_kg\"] * G"),
    ("drag speed squared -> linear", "c[\"cda_m2\"] * v * v) * v", "c[\"cda_m2\"] * v) * v"),
    ("drivetrain loss ignored", "p_road / (1 - c[\"drivetrain_loss\"])", "p_road"),
    ("loss applied the wrong way (x instead of /)", "p_road / (1 - c[\"drivetrain_loss\"])", "p_road * (1 - c[\"drivetrain_loss\"])"),
    ("engine inertia term dropped", "+ c[\"engine_inertia_kgm2\"] * w * wd", "+ 0"),
    ("wheel inertia term dropped", "c[\"wheel_inertia_kgm2\"] / r ** 2) * a", "0 / r ** 2) * a"),
    ("rpm to rad/s wrong (60 -> 30)", "rpm * 2 * math.pi / 60, rpm_dot", "rpm * 2 * math.pi / 30, rpm_dot"),
    ("gravity constant wrong", "G = 9.80665", "G = 9.0"),
    ("hp constant wrong", "HP_W = 745.69987", "HP_W = 735.49875"),
    ("SG derivative sign flipped", "sum(j * x for j, x in zip(js, win)) / s2 / dt", "-sum(j * x for j, x in zip(js, win)) / s2 / dt"),
    ("SG derivative not divided by dt", "/ s2 / dt", "/ s2"),
    ("SG smoothing weights wrong", "(s4 - j * j * s2) / den", "(s4 - j * j * s2) / (den * 1.01)"),
    ("ratio uses wrong circumference scaling", "rpm * c[\"tyre_circumference_m\"] / (60 * v)", "rpm * c[\"tyre_circumference_m\"] / (30 * v)"),
    ("wheelspin gate off", "if worst > limits[\"ratio_tolerance\"]:", "if False:"),
    ("gear change gate off", "elif len(gears) > 1:", "elif False:"),
    ("unknown gear gate off", "if None in gears or 0 in gears:", "if False:"),
    ("gear not in car file gate off", "elif not 1 <= next(iter(gears)) <= len(ratios):", "elif False:"),
    ("inferred gear change gate off", "if len(set(near)) > 1:", "if False:"),
    ("short pull gate off", "if dur < limits[\"min_pull_s\"]:", "if False:"),
    ("invalid-sample gate off", "if not all(s[\"ok\"] for s in run):", "if False:"),
    ("gap gate off", "if max(dts) > limits[\"max_gap_s\"]:", "if False:"),
    ("uneven spacing gate off", "elif max(abs(d - med) for d in dts)", "elif False and max(abs(d - med) for d in dts)"),
    ("frozen value gate off", "if best >= limits[\"frozen_samples\"]:", "if False:"),
    ("noise gate off", "if noise > limits[\"max_speed_noise_ms\"]:", "if False:"),
    ("rev-range gate off", "if span < limits[\"min_rpm_span\"]:", "if False:"),
    ("not-accelerating gate off", "if min(a_s) < limits[\"min_accel_ms2\"]:", "if False:"),
    ("slope gate off", "if sum(diffs) / len(diffs) > limits[\"max_slope_accel_ms2\"]:", "if False:"),
    ("throttle threshold ignored", "s[\"thr\"] >= limits[\"throttle_full_pct\"]", "s[\"thr\"] >= 0"),
    ("missing-throttle refusal off", "if not use_thr and not assume_full_throttle:", "if False:"),
    ("empty gear table accepted", "if not ratios or not all(", "if not all("),
    ("missing constant check off", "if missing:", "if False:"),
    ("plausibility range check off", "if not lo <= car[k] <= hi:", "if False:"),
    ("unconfirmed banner never shown", "if banner:\n        log(", "if False:\n        log("),
    ("format version not checked", "lines[0].strip() != FORMAT_LINE", "False"),
    ("time order not checked", "if samples and t <= samples[-1][\"t\"]:", "if False:"),
    ("NaN not rejected", "if not math.isfinite(x):", "if False:"),
    ("rejection exit code 0", "        return 2\n", "        return 0\n"),
    ("no result when nothing accepted -> still writes", "if not accepted:\n        raise Rejected", "if False:\n        raise Rejected"),
]


def main():
    caught = 0
    with tempfile.TemporaryDirectory() as d:
        for f in os.listdir(HERE):
            if f.endswith((".py", ".toml")):
                shutil.copy(os.path.join(HERE, f), d)
        src = open(os.path.join(HERE, TOOL)).read()
        for what, old, new in MUTATIONS:
            if src.count(old) != 1:
                print(f"BAD MUTATION (matches {src.count(old)}x): {what}")
                return 2
            open(os.path.join(d, TOOL), "w").write(src.replace(old, new))
            r = subprocess.run([sys.executable, "-I", os.path.join(d, "test_estimate_power_torque.py")], capture_output=True, text=True)
            if r.returncode == 0:
                print(f"SURVIVED: {what}")
            else:
                caught += 1
    print(f"{caught} of {len(MUTATIONS)} mutations caught")
    return 0 if caught == len(MUTATIONS) else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Sensitivity of the power estimate to each input, at one worked point of the SYNTHETIC test car (TCAN-42). Reproduces the journal's table.

    python3 -I scripts/power_torque_sensitivity.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import estimate_power_torque as E  # noqa: E402
import test_estimate_power_torque as T  # noqa: E402

c = dict(T.CAR)
r = c["tyre_circumference_m"] / (2 * math.pi)
for gear, kmh in ((3, 100), (5, 160)):
    G, v = T.RATIOS[gear - 1] * c["final_drive"], kmh / 3.6
    rpm = v / r * G * 60 / (2 * math.pi)
    eta = 1 - c["drivetrain_loss"]
    R = c["crr"] * c["mass_kg"] * E.G + 0.5 * c["air_density_kg_m3"] * c["cda_m2"] * v * v
    a = (eta * G * T.true_torque(rpm) / r - R) / (c["mass_kg"] + c["wheel_inertia_kgm2"] / r ** 2 + eta * c["engine_inertia_kgm2"] * G * G / r ** 2)
    rd = a * G / r * 60 / (2 * math.pi)
    p0 = E.estimate_point(c, v, a, rpm, rd)[1]
    print(f"\ngear {gear} at {kmh} km/h: a = {a:.2f} m/s^2, {rpm:.0f} rpm, crank power {p0 / 1000:.1f} kW = {p0 / E.HP_W:.0f} hp")

    def d(**kw):
        cc = dict(c, **kw)
        return (E.estimate_point(cc, v, a, rpm, rd)[1] / p0 - 1) * 100
    rows = [("mass +10 %", d(mass_kg=c["mass_kg"] * 1.1)), ("Cd*A +10 %", d(cda_m2=c["cda_m2"] * 1.1)), ("Crr +10 %", d(crr=c["crr"] * 1.1)),
            ("drivetrain loss +5 points (15 -> 20 %)", d(drivetrain_loss=0.20)), ("tyre circumference +3 %", d(tyre_circumference_m=c["tyre_circumference_m"] * 1.03)),
            ("gear ratio +3 %", 0.0), ("wheel inertia +50 %", d(wheel_inertia_kgm2=c["wheel_inertia_kgm2"] * 1.5)),
            ("engine inertia +50 %", d(engine_inertia_kgm2=c["engine_inertia_kgm2"] * 1.5)), ("air density +5 %", d(air_density_kg_m3=c["air_density_kg_m3"] * 1.05)),
            ("measured accel +0.1 m/s^2", (E.estimate_point(c, v, a + 0.1, rpm, rd)[1] / p0 - 1) * 100),
            ("measured speed +1 %", (E.estimate_point(c, v * 1.01, a, rpm, rd)[1] / p0 - 1) * 100)]
    for name, x in rows:
        print(f"  {name:42s} {x:+6.2f} %")
    wind = 0.5 * c["air_density_kg_m3"] * c["cda_m2"] * ((v + 5) ** 2 - v * v) * v / eta
    grade = c["mass_kg"] * E.G * math.sin(math.atan(0.01)) * v / eta
    print(f"  5 m/s headwind the tool cannot see: reads {wind / (p0 + wind) * 100:.1f} % low;  1 % uphill grade: reads {grade / (p0 + grade) * 100:.1f} % low")

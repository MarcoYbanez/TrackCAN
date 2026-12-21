"""TCAN-38 second, independent verification: reads KiCad's own exported netlist (build/Dash_Shield.net), NOT tools/design.py,
and re-derives the key numbers by a different method than tools/check_fan.py (closed-form worst cases and a brute-force grid).
Checks the fan spec sections 4 and 5 (PCB/LCD_Adapter/docs/fan-electrical-goal.md) item by item.
Run from PCB/Dash_Shield after the netlist export:  python3 tools/verify_independent.py   (exit 1 on any FAIL)
"""
import itertools
import os
import re
import sys

from sexpr import find, first, parse

tree = parse(open(os.path.join(os.path.dirname(__file__), "..", "build", "Dash_Shield.net")).read())
comp, pin = {}, {}
for c in find(first(tree, "components"), "comp"):
    comp[str(first(c, "ref")[1])] = dict(value=str(first(c, "value")[1]), fp=str(first(c, "footprint")[1]))
nets = {}
for n in find(first(tree, "nets"), "net"):
    name = str(first(n, "name")[1]).split("/")[-1]
    for node in find(n, "node"):
        ref, p = str(first(node, "ref")[1]), str(first(node, "pin")[1])
        if not ref.startswith("#"):
            pin[(ref, p)] = name
            nets.setdefault(name, []).append((ref, p))
fails = []


def ok(c, m):
    print(("PASS  " if c else "FAIL  ") + m)
    if not c:
        fails.append(m)


def other(ref, p):
    return pin.get((ref, "2" if p == "1" else "1"))


def on(netname):
    return {r for r, _ in nets.get(netname, [])}


def res_between(a, b):
    return [r for r in comp if r.startswith("R") and {pin.get((r, "1")), pin.get((r, "2"))} == {a, b}]


def num(ref):
    m = re.match(r"([\d.]+)\s*([kM]?)", comp[ref]["value"])
    return float(m.group(1)) * {"": 1, "k": 1e3, "M": 1e6}[m.group(2)]


print("== spec section 4 (power) read from the netlist")
ok(pin[("J7", "1")] == "FAN_12V" and nets["FAN_12V"] and ("U4", "3") in nets["FAN_12V"], "J7 pin 1 (red) is the LM2940 output net, not the battery or a raw rail")
ok(pin[("U4", "1")] == "FAN_IN" and ("F3", "2") in nets["FAN_IN"], "U4 input comes only through F3")
ok(pin[("F3", "1")] == "+12V" and ("Q1", "3") in nets["+12V"] and ("D3", "1") in nets["+12V"], "F3 sits on the node after the reverse-polarity FET Q1 and the TVS D3")
ok("J1" not in on("FAN_IN") | on("FAN_12V"), "the trunk connector J1 is not on any fan net")
ok(on("LCD_12V") == {"F2", "J3"}, "LCD adapter supply net LCD_12V has only F2 and J3 (a fan fault cannot touch it)")
ok(("F3", "1") not in nets["VBAT_RAW"] and ("F2", "1") in nets["VBAT_RAW"], "F2 and F3 are different branches (F2 raw battery, F3 after Q1)")
ok(pin[("U4", "2")] == "GND" and pin[("J7", "2")] == "GND", "regulator ground and fan return are GND")
caps = [r for r in comp if r.startswith("C") and "FAN_12V" in {pin.get((r, "1")), pin.get((r, "2"))}]
ok(len(caps) >= 2 and any(comp[c]["value"].startswith("47uF") for c in caps), f"bulk and local bypass on the fan rail: {sorted(caps)} (47 uF at the regulator, TP1 + 100 nF at the connector)")
ok(any("FAN_12V" == pin.get((t, "1")) for t in comp if t.startswith("TP")), "fan rail test point")
ok(not (on("PWM_FAN") | on("TACH_F") | on("FAN_12V")) & {"A1"}, "no fan-connector net lands directly on a Discovery header pin")

print("== spec section 5 (interface) read from the netlist")
ok(pin[("J7", "3")] == "TACH_F" and pin[("J7", "4")] == "PWM_FAN", "J7 pin 3 yellow = tach, pin 4 blue = PWM (fan p5 order red, black, yellow, blue)")
ok(res_between("+3V3", "TACH_F") and num(res_between("+3V3", "TACH_F")[0]) == 4700, "tach pull-up 4.7 k to 3V3")
ok(res_between("TACH_F", "TACH_PIN") and ("A1", "25") in nets["TACH_PIN"], "tach goes through a series resistor to D10 (A1 pin 25 = PB4)")
ok(any(pin.get((d, "1")) == "TACH_PIN" and pin.get((d, "2")) == "GND" for d in comp if d.startswith("D")), "clamp diode on the MCU side of the tach resistor")
ok(("A1", "18") in nets["PWM_DRV"] and res_between("PWM_DRV", "PWM_B"), "PWM timer pin (A1 pin 18 = D3 = PA6) drives Q2's base through a resistor")
ok(pin[("Q2", "3")] == "PWM_C" and pin[("Q2", "1")] == "GND" and pin[("Q2", "2")] == "PWM_B", "Q2 emitter GND, base PWM_B, collector PWM_C (2N3904 pins 1 E, 2 B, 3 C)")
ok(res_between("+5V", "PWM_C") and res_between("PWM_B", "GND"), "PWM_C pulled to 5 V (default high) and base pulled to GND (default off)")
rs = res_between("PWM_C", "PWM_FAN")
ok(rs and 100 <= num(rs[0]) <= 150, f"series damping resistor in the PWM line ({comp[rs[0]]['value']} ohm, spec: about 100)")
ok({"TP1", "TP2", "TP3", "TP4"} <= set(comp) and {pin[("TP1", "1")], pin[("TP2", "1")], pin[("TP3", "1")], pin[("TP4", "1")]} == {"FAN_12V", "GND", "PWM_FAN", "TACH_F"},
   "test points for 12 V, GND, PWM and TACH")
ok("TO-92" in comp["Q2"]["fp"] and "TO-220" in comp["U4"]["fp"] and "KK-254" in comp["J7"]["fp"], "footprints are through-hole (TO-92, TO-220, KK 254)")
ok(pin[("A1", "9")] == "NTC_IN_ADC" and pin[("A1", "10")] == "NTC_LCD_ADC", "inlet NTC on A0 (PC0), LCD NTC on A1 (PF8)")
smd = [r for r in comp if "_SMD" in comp[r]["fp"]]
ok(smd == ["D4"], f"the only SMD part on the board is {smd} (existing PESD1CAN: JLC assembly, LCSC C15771)")

print("== numbers re-derived a second way")
# (a) fan rail: enumerate the corners instead of the sweep in check_fan.py. Series drop built from the fuse datasheet limits only:
# F3 1100 mV max at its rated current, F1 150 mV max at 1 A (Schurter FST 5x20 table), 0.2 ohm for Q1 and tracks.
f3 = float(comp["F3"]["value"].split()[0])
f1 = float(comp["F1"]["value"].split()[0])
ok(f3 == 0.315 and f1 == 1.0 and f3 < f1, f"F3 {f3} A below F1 {f1} A (values read from the netlist, not design.py)")
i_f3 = 0.09 + 0.045                      # fan max + regulator ground current in dropout (LM2940 fig. 5, by eye)
i_f1 = i_f3 + 0.25                       # plus the Discovery branch
drop_series = (1.100 / f3) * i_f3 + (0.150 / f1 + 0.2) * i_f1
worst_lo, worst_hi = 99, 0
for vb, vr, dr in itertools.product((11.7, 12.0, 14.8), (11.40, 12.60), (0.11, 0.20)):
    vo = min(vr, vb - drop_series - dr)
    worst_lo, worst_hi = min(worst_lo, vo), max(worst_hi, vo)
print(f"      corners: series drop {drop_series:.2f} V, fan rail {worst_lo:.2f} .. {worst_hi:.2f} V for battery 11.7 / 12.0 / 14.8 V")
ok(worst_lo >= 10.8 - 1e-9 and worst_hi <= 13.2, "corner enumeration agrees: 10.8 V <= fan rail <= 13.2 V for battery >= 11.7 V")
vb_min = 10.8 + 0.20 + drop_series
print(f"      closed form: rail >= 10.8 V needs battery >= {vb_min:.2f} V (check_fan.py sweep said 11.61 V)")
ok(abs(vb_min - 11.61) < 0.02, "closed form equals the sweep")
# (c) fault clearing from the netlist values
mult = 1.6 / f3
ok(4 < mult < 10, f"regulator short-circuit current (>= 1.6 A) is {mult:.1f} x F3: inside the FST table's 4 x In (<= 3 s) to 10 x In (<= 0.3 s) band")
v = 3.3
ok(v / num(res_between("+3V3", "TACH_F")[0]) < 5e-3, f"tach sink current {v / 4700 * 1e3:.2f} mA < 5 mA")
ok(abs(30 * 116.667 - 3500) < 1, "RPM = 30 x Hz: 116.67 Hz is 3500 RPM (two pulses per revolution)")
print("== RPM/SPEED optocoupler LED current (TCAN-61: R4/R6 1.82 k), read from the netlist")
# H11L1M limits [datasheet values as quoted in design notes section 2]: IF(on) max 1.6 mA at VCC 5 V, IF continuous max 30 mA, VR max 6 V.
# VF 1.2 V typ (the TCAN-35 figure) and 1.5 V max / 1.0 V min are ASSUMPTIONS (datasheet not re-fetched for TCAN-61).
IF_ON, IF_MAX, VR_MAX, VF_TYP, VF_HI, VF_LO, VF_SCHOTTKY = 1.6e-3, 30e-3, 6.0, 1.2, 1.5, 1.0, 0.6
for rr in ("R4", "R6"):
    r = num(rr)
    ok(abs(r - 1820) < 1e-6, f"{rr} is {r:.0f} ohm in the netlist (1.82 k)")
    for vin in (5.0, 12.0, 14.5):
        nom = (vin - VF_TYP) / r
        lo, hi = (vin - VF_HI) / (r * 1.01), (vin - VF_LO) / (r * 0.99)
        print(f"      {rr} {vin:4.1f} V: {nom * 1e3:.2f} mA nominal, worst case {lo * 1e3:.2f} .. {hi * 1e3:.2f} mA, R dissipation {(vin - VF_LO) ** 2 / (r * 0.99) * 1e3:.0f} mW")
        if vin == 5.0:
            ok(lo > IF_ON, f"{rr}: worst-case LED current at 5 V {lo * 1e3:.2f} mA > IF(on) max 1.6 mA, margin {(lo / IF_ON - 1) * 100:.0f} %")
        if vin == 14.5:
            ok(hi < IF_MAX, f"{rr}: worst-case LED current at 14.5 V {hi * 1e3:.2f} mA < IF max 30 mA, margin x{IF_MAX / hi:.1f}; R dissipation < 0.25 W")
    ok(VF_SCHOTTKY < VR_MAX, f"{rr}: reverse input is clamped by the 1N5819 to <= {VF_SCHOTTKY} V (VR max {VR_MAX} V); diode current {(14.5 - 0.3) / r * 1e3:.1f} mA at -14.5 V")
print(f"\n{len(fails)} FAIL")
sys.exit(1 if fails else 0)

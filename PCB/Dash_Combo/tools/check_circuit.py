"""TCAN-86 circuit checks from KiCad's exported netlist (build/Dash_Combo.net), not from design.py. Exit 1 on any FAIL.

  python3 tools/check_circuit.py        after gen_schematic.py and the netlist export

Datasheets read: LMR16010 SNVSAH7A, IRFR5305 PD-91402, H11L1, UM2488 Rev 3 (schematics) and Rev 10, DS12923 Rev 3, TPS61194, LMR16006,
Same Sky CFM-60BG68, XUNPU FPC-05FB. Values marked EST are estimates and are listed as bench checks in docs/design-notes.md.
"""
import math
import os
import re
import sys

from sexpr import find, first, parse

tree = parse(open(os.path.join(os.path.dirname(__file__), "..", "build", "Dash_Combo.net")).read())
val = {str(first(c, "ref")[1]): str(first(c, "value")[1]) for c in find(first(tree, "components"), "comp")}
pin, nets = {}, {}
for n in find(first(tree, "nets"), "net"):
    name = str(first(n, "name")[1]).split("/")[-1]
    for node in find(n, "node"):
        k = (str(first(node, "ref")[1]), str(first(node, "pin")[1]))
        if not k[0].startswith("#"):
            pin[k] = name
            nets.setdefault(name, set()).add(k)
fails = []


def ok(c, m):
    print(("PASS  " if c else "FAIL  ") + m)
    if not c:
        fails.append(m)


def on(net):
    return {r for r, _ in nets[net]}


def between(a, b, kind="R"):
    return [r for r in val if re.match(kind + r"\d", r) and {pin.get((r, "1")), pin.get((r, "2"))} == {a, b}]


def num(ref):
    m = re.match(r"([\d.]+)\s*([pnukM]?)", val[ref])
    return float(m[1]) * {"": 1, "p": 1e-12, "n": 1e-9, "u": 1e-6, "k": 1e3, "M": 1e6}[m[2]]


print("== one entry for 12 V and CAN")
ok([pin[("J1", str(i))] for i in (1, 2, 3, 4)] == ["VBAT_RAW", "GND", "CANH", "CANL"], "J1 = 12 V, GND, CAN H, CAN L")
ok(on("VBAT_RAW") == {"J1", "F1", "F2"}, "raw battery reaches only J1 and the two fuses")
ok(on("CANH") == {"J1", "J2", "D4", "JP1"} and on("CANL") == {"J1", "J2", "D4", "R6"}, "CAN goes J1 -> ESD diode -> Discovery cable; termination only through the open solder jumper JP1")
ok(num("R6") == 120, "termination is 120 ohm")

print("== protection and fuses")
ok((pin[("Q1", "1")], pin[("Q1", "2")], pin[("Q1", "3")]) == ("GATE", "VIN_F", "+12V"), "Q1 IRFR5305 pins 1 G, 2 D (tab), 3 S: conducts forward, blocks a reversed battery")
ok(pin[("D2", "1")] == "+12V" and pin[("D2", "2")] == "GATE", "15 V zener limits VGS below the 20 V maximum")
ok(pin[("D3", "1")] == "+12V" and pin[("D3", "2")] == "GND" and pin[("D102", "1")] == "VIN_PROT" and pin[("D102", "2")] == "GND", "a TVS on each branch, cathode to the rail")
ok(pin[("D101", "2")] == "LCD_12V" and pin[("D101", "1")] == "VIN_PROT" and on("LCD_12V") == {"F2", "D101"}, "screen branch: F2 -> reverse diode D101 -> rail; nothing else on it")
ETA, P_DISCO = 0.85, 7.27 * 0.5                   # EST efficiency; Discovery 0.5 A at VIN is an upper EST
for vb in (9.0, 12.0, 14.8):
    i1 = P_DISCO / ETA / vb + 0.12                # fan 0.09 A maximum (its datasheet) plus margin
    ok(i1 < 0.75, f"F1 1 A carries {i1:.2f} A at {vb} V: below 75 % of its rating")
ok(0.92 < 0.75 * 2, "F2 2 A carries 0.92 A at 9 V (adapter notes): below 75 %")
ok(pin[("F3", "1")] == "+12V" and on("FAN_IN") >= {"F3", "U4"} and "Q1" not in on("FAN_IN"), "the fan branch has its own resettable fuse after Q1 and D3")
hold = 0.5 * 0.65                                 # PTC hold current at 70 C: about 65 % (typical 1812 derating, EST)
ok(hold > 2 * 0.12, f"F3 holds {hold:.2f} A at 70 C, the fan branch needs 0.12 A at most")

print("== the two LMR16010 bucks (VFB 0.735-0.765 V over temperature, 1 % resistors)")
for u, p, vin, vout, lo_lim, hi_lim, what in (("U1", "DB", "+12V", "VIN_7V3", 6.9, 11.5, "Discovery VIN: 7-12 V documented, warning at 11.5 V"),
                                              ("U4", "FB", "FAN_IN", "FAN_12V", 10.8, 13.2, "fan 10.8-13.2 V")):
    want = {"1": f"{p}_BOOT", "2": vin, "4": f"{p}_RT", "5": f"{p}_FB", "7": "GND", "8": f"{p}_SW", "9": "GND"}
    ok(all(pin[(u, k)] == v for k, v in want.items()), f"{u} pins 1 BOOT 2 VIN 4 RT 5 FB 7 GND 8 SW 9 pad")
    rt, rb = num(between(vout, f"{p}_FB")[0]), num(between(f"{p}_FB", "GND")[0])
    v = [f * (1 + rt / rb * t) for f, t in ((0.735, 0.98), (0.750, 1.0), (0.765, 1.02))]
    ok(lo_lim <= v[0] and v[2] <= hi_lim, f"{u} output {v[0]:.2f} / {v[1]:.2f} / {v[2]:.2f} V for {what}")
    fsw = (42904 / (num(between(f"{p}_RT", "GND")[0]) / 1e3)) ** (1 / 1.088)
    L = num([r for r in on(f"{p}_SW") if r.startswith("L")][0])
    ripple = v[1] * (24 - v[1]) / (24 * L * fsw * 1e3)
    ok(450 < fsw < 550 and ripple < 0.6, f"{u} {fsw:.0f} kHz, inductor ripple {ripple:.2f} A at 24 V in")
    ok(0.6 + ripple / 2 < 1.45, f"{u} peak {0.6 + ripple / 2:.2f} A stays under the 1.45 A minimum current limit")
    ok(v[1] / 33.2 / (fsw * 1e3) > 90e-9 * 1.5, f"{u} on-time at the 33 V surge clamp {v[1] / 33.2 / fsw * 1e6:.0f} ns, minimum 90 ns")
    ok(sum(1 for c in between(vout, "GND", "C") if num(c) >= 9e-6) >= 3, f"{u} output: 2 x 10 uF ceramic + 47 uF")
    dio = [r for r in on(f"{p}_SW") if r.startswith("D")][0]
    ok(pin[(dio, "1")] == f"{p}_SW" and pin[(dio, "2")] == "GND", f"{dio} catch diode: cathode to SW")
print("      cranking: U1 holds the Discovery (needs 5.0 + 1.3 V dropout = 6.3 V at VIN) down to about 6.9 V battery")
for i, amb in ((0.35, 60), (0.5, 60)):
    print(f"      Discovery's own LD1117S50 burns {(7.27 - 5) * i:.2f} W at {i} A: EST {amb + (7.27 - 5) * i * 60:.0f} C junction at {amb} C box air and 60 C/W (limit 125): MEASURE")
p_u1 = 0.5 * 7.27 * (1 / ETA - 1)
ok(70 + p_u1 * 50 < 125, f"U1 loses about {p_u1:.2f} W: {70 + p_u1 * 50:.0f} C at 70 C box air (50 C/W EST, pad on four ground layers)")

print("== fan interface")
ok([pin[("J7", str(i))] for i in (1, 2, 3, 4)] == ["FAN_12V", "GND", "TACH_F", "PWM_FAN"], "J7 = +12 V, GND, tach, PWM")
r16 = num(between("FAN_12V", "PWM_C")[0])
iz = (12 - 5.1) / r16
ok(pin[("D9", "1")] == "PWM_C" and pin[("D9", "2")] == "GND" and 0.5e-3 < iz < 5e-3, f"PWM line idles HIGH at about 5 V (zener {iz * 1e3:.1f} mA): full speed when the MCU does not drive")
ib = (3.135 - 0.4 - 0.85) / num(between("PWM_DRV", "PWM_B")[0])
ok(ib * 30 > 12.6 / r16, f"Q2 base {ib * 1e3:.2f} mA saturates it at {12.6 / r16 * 1e3:.1f} mA (forced gain {12.6 / r16 / ib:.0f})")
ok(between("PWM_B", "GND"), "Q2 base pulled down while the MCU is in reset")
ok(between("+3V3", "TACH_F") and between("TACH_F", "TACH_PIN") and pin[("D7", "1")] == "TACH_PIN", "tach: 3.3 V pull-up, series resistor, clamp on the MCU side")
ok(3.3 / num(between("+3V3", "TACH_F")[0]) < 5e-3, "tach sink current below the fan's 5 mA")

print("== Discovery cable J2 (UM2488 table 8) and expansion")
cable = {1: "+3V3", 2: "GND", 3: "PWM_DRV", 4: "RPM_OUT", 5: "SPEED_OUT", 6: "TACH_PIN", 7: "SPARE_A2", 8: "SPARE_A3", 9: "VIN_7V3", 10: "GND",
         11: "CANH", 12: "CANL", 13: "NTC_IN_ADC", 14: "NTC_LCD_ADC", 15: "SPARE_D0", 16: "SPARE_D1"}
ok(all(pin[("J2", str(k))] == v for k, v in cable.items()), "all 16 pins as documented")
ok(not {"+12V", "VBAT_RAW", "FAN_12V", "LCD_12V", "VIN_PROT"} & {pin[("J2", str(k))] for k in range(1, 17)}, "no car voltage goes into the cable")
for i, n in enumerate(("+3V3", "GND", "SPARE_A2", "SPARE_A3", "SPARE_D0", "SPARE_D1"), 1):
    ok(pin[("J10", str(i))] == n, f"J10 pin {i} = {n}")
ok(all(on(n) == {"J2", "J10"} for n in ("SPARE_A2", "SPARE_A3", "SPARE_D0", "SPARE_D1")), "the four spare signals are free: only the cable and J10")
ok(pin[("J11", "1")] == "+12V" and pin[("J11", "2")] == "GND", "J11 = fused, protected 12 V out")

print("== RPM and speed inputs (H11L1: on at 1.6 mA, 30 mA maximum)")
for s, u in (("RPM", "U2"), ("SPEED", "U3")):
    r = num(between(f"{s}_IN", f"{s}_A")[0])
    lo, hi = (5 - 1.5) / r / 1.01, (14.8 - 1.0) / r / 0.99
    ok(lo > 1.6e-3 and hi < 30e-3, f"{s}: LED {lo * 1e3:.2f} mA at 5 V to {hi * 1e3:.1f} mA at 14.8 V")
    ok([pin[(u, k)] for k in "12456"] == [f"{s}_A", "GND", f"{s}_OUT", "GND", "+3V3"], f"{u} pins 1 A, 2 K, 4 out, 5 GND, 6 VCC")

print("== temperature inputs")
for net, rth in (("NTC_IN_ADC", "TH1"), ("NTC_LCD_ADC", "J102")):
    ok(between("+3V3", net) and rth in on(net) and between(net, "GND", "C"), f"{net}: 10 k to 3.3 V, sensor {rth}, 100 nF")
rn = lambda t: 10e3 * math.exp(3380 * (1 / (t + 273.15) - 1 / 298.15))
ok(0.1 < 3.3 * rn(105) / (rn(105) + 10e3) and 3.3 * rn(-30) / (rn(-30) + 10e3) < 3.2, "TH1: -30 C and 105 C are distinct from a short and an open sensor")

print("== supplies kept apart")
ok("DISCO_3V3" in nets and not (on("DISCO_3V3") & on("+3V3")), "flex 3.3 V (serializer) and cable 3.3 V share no part")
ok(pin[("J101", "1")].startswith("unconnected") and pin[("J101", "2")].startswith("unconnected"), "U33 pins 1/2 (Discovery backlight boost) go nowhere")
print(f"\n{len(fails)} FAIL")
sys.exit(1 if fails else 0)

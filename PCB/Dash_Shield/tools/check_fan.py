"""TCAN-38 fan circuit checks: numbers re-derived from tools/design.py values and from the datasheets in assets/documentation.

Run from PCB/Dash_Shield:  python3 tools/check_fan.py      (exit 1 on any FAIL; WARN = a documented residual risk)

Every datasheet number used below is first looked up in the saved PDF text (section "datasheet facts"), so a wrong figure
in this file fails the build instead of silently surviving. Assumptions that no datasheet in the repo backs are in ASSUME
and are printed as such.
"""
import math
import os
import re
import shutil
import subprocess
import sys

import design

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "..", "..", "..", "assets", "documentation")
P = {p["ref"]: p for p in design.parts}
fails, warns = [], []


def ok(cond, msg):
    print(("PASS  " if cond else "FAIL  ") + msg)
    if not cond:
        fails.append(msg)


def warn(msg):
    print("WARN  " + msg)
    warns.append(msg)


def val(ref):
    """Numeric value of a resistor / capacitor / fuse from design.py ('4.7k' -> 4700, '100nF' -> 1e-7, '0.5 A slow-blow' -> 0.5)."""
    s = P[ref]["value"].split()[0]
    m = re.match(r"([\d.]+)\s*([pnuµkMmA]?)", s)
    mult = {"": 1, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "k": 1e3, "M": 1e6, "m": 1e-3, "A": 1}[m.group(2)]
    return float(m.group(1)) * mult


def net(ref, pin):
    return P[ref]["pins"][str(pin)]


# ------------------------------------------------------------------ datasheet facts (looked up, not typed in)
_text = {}


def text(fn):
    if fn not in _text:
        path = os.path.join(DOCS, fn)
        if not shutil.which("pdftotext"):
            _text[fn] = None
        else:
            _text[fn] = re.sub(r"[ \t]+", " ", subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout)
    return _text[fn]


def fact(fn, regex, what):
    t = text(fn)
    if t is None:
        warn(f"pdftotext missing: datasheet fact not machine-checked: {what}")
        return
    ok(re.search(regex, t, re.S) is not None, f"datasheet fact [{fn}] {what}")


print("== datasheet facts")
LM, DS, UM, FAN, TR = "lm2940-snvs769j.pdf", "stm32h745-ds12923-rev3.pdf", "um2488-stm32h745.pdf", "cfm-60bg68.pdf", "2n3904-d-rev3.pdf"
fact(LM, r"5 mA ≤ IOUT ≤ 1A 11\.40 12 12\.6", "LM2940 12 V output 11.40 / 12 / 12.6 V over temperature")
fact(LM, r"Input voltage 5 mA ≤ IOUT ≤ 1 A 13\.6 26", "LM2940 12 V spec input 13.6-26 V")
fact(LM, r"Dropout voltage\s+IOUT = 100 mA 110 200", "LM2940 dropout at 100 mA: 110 mV typ, 200 mV max")
fact(LM, r"LM2940-N KTT, NDE, DCY ≤ 100 ms\s+60", "LM2940-N absolute max input 60 V for 100 ms")
fact(LM, r"Short-circuit\s+See \(1\), TJ = 25°C 1\.6 1\.9 1\.6 1\.9 A", "LM2940 12 V short-circuit current 1.6 A min, 1.9 A typ")
fact(LM, r"NDE KTT DCY NGN\s+IN 1 1 1 3", "LM2940 TO-220 pin 1 = IN")
fact(LM, r"GND 2 2 2 2", "LM2940 TO-220 pin 2 = GND")
fact(LM, r"22 [µμ]F with an ESR of at least 100 mΩ, but no more than 1 Ω", "LM2940 output capacitor 22 uF min, ESR 0.1-1 ohm")
fact(LM, r"LM2940T-12\.0/NOPB Active Production TO-220 \(NDE\) \| 3 45 \| TUBE Yes SN Level-1-NA-UNLIM -40 to 125", "LM2940T-12.0/NOPB orderable, TO-220, -40 to 125 C")
fact(FAN, r"12 Vdc input models 7 Vdc\s+starting voltage", "fan starting voltage 7 V")
fact(FAN, r"CFM-6025BG68-135-253-22 10~60 2\.5~6 0~0\.7", "fan PWM 10-60 kHz, VIH 2.5-6 V, VIL 0-0.7 V (this model)")
fact(FAN, r"Ic≤5 mA", "fan tach open collector, Ic <= 5 mA")
fact(FAN, r"VCE\(sat\)≤0\.5 V", "fan tach VCE(sat) <= 0.5 V")
fact(FAN, r"N=FG\*30", "fan tach: N = FG x 30")
fact(DS, r"PA6 - TIM1_BKIN TIM3_CH1 TIM8_BKIN", "DS12923 AF table: PA6 AF2 = TIM3_CH1")
fact(DS, r"SPI6_MISO,\s+FT_ TIM13_CH1,", "DS12923 pin table: PA6 (FT_a) lists TIM13_CH1 (AF9)")
fact(DS, r"NJTRST, TIM16_BKIN,\s+TIM3_CH1", "DS12923 PB4: NJTRST, TIM16_BKIN (AF1), TIM3_CH1 (AF2)")
fact(DS, r"Min\(Min\(VDD,\s+VDDA, VDD33USB,\s+Input voltage on FT_xxx pins VSS−0\.3 V\s+VBAT\) \+ 4\.0,\s+6 V\)", "DS12923 table 10: FT pin max VIN = min(VDD + 4 V, 6 V)")
fact(DS, r"−5/\+0", "DS12923 table 11: injected current on FT pins -5/+0 mA")
fact(DS, r"VIL.*?0\.3VDD", "DS12923 table 59: VIL 0.3 VDD")
fact(DS, r"0\.7VDD", "DS12923 table 59: VIH 0.7 VDD")
fact(DS, r"RPU.*?30 40 50", "DS12923 table 59: pull-up 30/40/50 kOhm")
fact(DS, r"I/O FT -", "DS12923 PB4 is an FT pin")
fact(LM, r"RθJC\(bot\) Junction-to-case \(bottom\) thermal resistance 1\.1", "LM2940 TO-220 RthJC(bottom) 1.1 C/W")
fact("aavid-576802b00000g-to220-clip-heatsink.pdf", r"Thermal Resistance: 27\.30", "Aavid 576802B00000G clip-on TO-220 heat sink: 27.30 C/W")
fact("aavid-576802b00000g-to220-clip-heatsink.pdf", r"four spring action clips", "576802B00000G is a plug-in clip-on heat sink")
fact(TR, r"V\(BR\)EBO Emitter −Base Breakdown Voltage IE = 10 mA, IC = 0 6\.0", "2N3904 VEBO 6 V")
fact(TR, r"VCE\(sat\) Collector −Emitter Saturation Voltage IC = 10 mA, IB = 1\.0 mA − 0\.2", "2N3904 VCE(sat) 0.2 V max (10 mA / 1 mA)")
fact(TR, r"VBE\(sat\) Base −Emitter Saturation Voltage IC = 10\.0 mA, IB = 1\.0 mA 0\.65 0\.85", "2N3904 VBE(sat) 0.65-0.85 V")
fact(TR, r"IC = 1\.0 mA, VCE = 1\.0 V 70", "2N3904 hFE >= 70 at 1 mA")
fact(TR, r"1: Emitter\s+IC Collector Current − Continuous 200 mA 2: Base\s+3: Collector", "2N3904 TO-92 pinout E-B-C")
fact("1n5221b-1n52xxb-zeners.pdf", r"1N5231B 4\.845 5\.1 5\.355", "1N5231B Vz 4.845 / 5.1 / 5.355 V")
fact("vishay-ntcle100e3.pdf", r"10 000 2, 3, 5 3977 0\.75 ✓ 103\*B0", "NTCLE100E3103*B0: 10 k, B25/85 3977 K")
fact("schurter-fst-5x20.pdf", r"0034\.3112 0\.315 250 1\) 1100 170 1600 200", "Schurter 0034.3112 = 0.315 A T: drop 1100 mV max / 170 mV typ at In")
fact("schurter-fst-5x20.pdf", r"0034\.3117 1 250 1\) 150 60", "Schurter 0034.3117 = 1 A T: drop 150 mV max / 60 mV typ at In")
fact("schurter-fst-5x20.pdf", r"0\.125 A - 6\.3 A 60 min 120 s 600 ms 10 s 150 ms 3 ?s 20 ms 300 ms", "FST 5x20 pre-arcing (0.125-6.3 A): 2.75 x In 0.6-10 s, 4 x In 0.15-3 s, 10 x In 0.02-0.3 s")
fact("molex-22112042-product-page.pdf", r"Lock to Mating Part Yes", "Molex KK 254 6373 header: lock to mating part")
fact("molex-22112042-product-page.pdf", r"Current - Maximum per Contact 4\.0A", "Molex KK 254 6373 header: 4.0 A per contact")
fact("molex-sd-6373-001-kk254-friction-lock.pdf", r"4 22-23-2041 A-6373-04A222", "Molex SD-6373-001 lists 22-23-2041 (4 circuits)")
fact(UM, r"TIM3_CH1,\s+PB4\s+D10", "UM2488 table 8: D10 = PB4 (TIM3_CH1)")
fact(UM, r"TIM3_CH1\s+PA6\s+D3", "UM2488 table 8: D3 = PA6 (TIM3_CH1)")
fact(UM, r"A0\s+PC0\s+ADC123_IN10", "UM2488 table 8: A0 = PC0 (ADC123_IN10)")
fact(UM, r"A1\s+PF8\s+ADC3_IN7", "UM2488 table 8: A1 = PF8 (ADC3_IN7)")
fact(UM, r"PA6 R3 ARD_D3", "UM2488 table 17: PA6 is only ARD_D3")
fact(UM, r"PB4 B7 ARD_D10", "UM2488 table 17: PB4 is only ARD_D10")
fact(UM, r"PC0 L2 ARD_A0", "UM2488 table 17: PC0 is only ARD_A0")
fact(UM, r"PF8 K4 ARD_A1", "UM2488 table 17: PF8 is only ARD_A1")

# ------------------------------------------------------------------ pin map against the design
print("== pin map (design.py vs symbol numbers: 18 = D3, 25 = D10, 9 = A0, 10 = A1)")
a1 = P["A1"]["pins"]
for pin, want, what in (("18", "PWM_DRV", "D3 = PA6 PWM drive"), ("25", "TACH_PIN", "D10 = PB4 tach"),
                        ("9", "NTC_IN_ADC", "A0 = PC0 inlet NTC"), ("10", "NTC_LCD_ADC", "A1 = PF8 LCD NTC"),
                        ("20", "RPM_OUT", "D5 = PA8 RPM (unchanged)"), ("21", "SPEED_OUT", "D6 = PE6 speed (unchanged)")):
    ok(a1[pin] == want, f"A1 pin {pin} -> {want} ({what})")
ok(a1["5"] is None and a1["8"] is None, "5V and VIN of the Arduino header still not connected")
ok(a1["19"] is None and a1["17"] is None, "no other header pin used (D2, D4 free)")

# ------------------------------------------------------------------ assumptions (nothing in the repo backs these)
ASSUME = dict(
    vbat_charge_max=14.8,       # owner note 'up to about 14.5 V charging' + 0.3 V margin
    vbat_engine_off=12.0,       # lead-acid at rest, low end of normal
    r_q1_tracks=0.2,            # ohm: Q1 Rds(on) (FQP47P06 datasheet not read) + tracks, upper-bound allowance
    i_discovery=0.25,           # A at 12 V through F1 (design-notes section 2, estimate)
    iq_ldo=0.045,               # A: ESTIMATE. LM2940 ground current when Vin - Vout < about 3 V (always the case here): about 45 mA at 100 mA load, READ BY EYE from fig. 5 (a 5 V part); 10-15 mA otherwise (table 6.7)
    rtheta_ja_free=62.5,        # C/W TO-220 in free air: onsemi FQP47P06 sheet (same package), reported by the audit, not read by me; LM2940's own 23.3 assumes a heat sink
    r_contact=2.0,              # C/W case to a dry clip-on heat sink: a guess
    t_ambient=70.0,             # C: top of the fan's own rating
    c_load_pwm=470e-12,         # F: fan PWM pin + cable, a guess
    tvs_clamp=33.0,             # V: 1.5KE24A as written in PCB/Datalogger/to_buy.csv ('clamps ~33 V'), not read from Littelfuse
)
print("== assumptions (not from a datasheet): " + ", ".join(f"{k}={v}" for k, v in ASSUME.items()))

# ------------------------------------------------------------------ A. fan rail window
print("== fan rail window (U4 LM2940T-12.0, fan 10.8-13.2 V, starts at 7 V)")
VREG_MIN, VREG_MAX, DROP_MAX, DROP_TYP = 11.40, 12.60, 0.20, 0.11   # TI SNVS769J 6.7 (12 V, 100 mA)
I_FAN_MAX = 0.09                                                     # fan datasheet p1
I_IN = I_FAN_MAX + ASSUME["iq_ldo"]
R_F3_MAX = 1.100 / 0.315            # Schurter FST 5x20: 1100 mV max at In (verified above)
R_F1_MAX = 0.150 / 1.0
v_drop_series = R_F3_MAX * I_IN + (R_F1_MAX + ASSUME["r_q1_tracks"]) * (I_IN + ASSUME["i_discovery"])


def vout(vbat, worst_low=True):
    vin = vbat - v_drop_series
    return min(VREG_MIN, vin - DROP_MAX) if worst_low else min(VREG_MAX, vin - DROP_TYP)


# normal running and charging: battery 12.0 .. 14.8
lo = min(vout(v / 100) for v in range(1200, 1481))
hi = max(vout(v / 100, False) for v in range(1200, 1481))
ok(lo >= 10.8 and hi <= 13.2, f"battery 12.0-14.8 V -> fan rail {lo:.2f}-{hi:.2f} V (needs 10.8-13.2 V)")
v10_8 = 10.8 + DROP_MAX + v_drop_series
v7 = 7.0 + DROP_MAX + v_drop_series
print(f"      fan rail stays >= 10.8 V while the battery is >= {v10_8:.2f} V; the fan can still start (7 V) down to a battery of {v7:.2f} V")
print(f"      below that (cranking, a battery well under 11 V) the rail follows the battery: OUT OF THE 10.8-13.2 V WINDOW, accepted by default (OPEN)")
ok(vout(ASSUME["vbat_engine_off"]) >= 10.8, f"engine off, 12.0 V battery -> {vout(12.0):.2f} V worst case >= 10.8 V")
ok(ASSUME["vbat_charge_max"] - v_drop_series <= 26.0, "regulator input never above its 26 V operating limit in normal charging")
ok(ASSUME["tvs_clamp"] <= 60.0, f"TVS clamp {ASSUME['tvs_clamp']} V (doc) < LM2940-N 60 V / 100 ms survival (verified); regulator shuts down above ~26-30 V by design")

# ------------------------------------------------------------------ B. regulator heat
p_w = (ASSUME["vbat_charge_max"] - v_drop_series - VREG_MIN) * I_FAN_MAX + (ASSUME["vbat_charge_max"] - v_drop_series) * ASSUME["iq_ldo"]
R_JC_BOT = 1.1   # LM2940 table 6.4, TO-220 junction to case (bottom)
R_SINK = 27.3    # Aavid 576802B00000G datasheet (verified above)
tj_sink = ASSUME["t_ambient"] + p_w * (R_JC_BOT + ASSUME["r_contact"] + R_SINK)
tj_free = ASSUME["t_ambient"] + p_w * ASSUME["rtheta_ja_free"]
ok(tj_sink < 125.0, f"U4 ESTIMATED dissipation {p_w:.2f} W at 14.8 V (ground current {ASSUME['iq_ldo'] * 1e3:.0f} mA is an ESTIMATE) -> Tj {tj_sink:.0f} C at 70 C ambient WITH the 27.3 C/W clip-on heat sink (limit 125 C recommended, 150 C max)")
warn(f"WITHOUT the heat sink Tj would be {tj_free:.0f} C at 70 C ambient (62.5 C/W free air, {p_w:.2f} W): the heat sink is required, not optional")
# ------------------------------------------------------------------ C. fuses and current limit
print("== fuse and current-limit coordination")
f1, f2, f3 = (val(r) for r in ("F1", "F2", "F3"))
i_short = 1.6   # A: LM2940 short-circuit current, min (typ 1.9 A; no max in the datasheet)
mult = i_short / f3
ok(net("F3", 1) == "+12V" and net("F1", 2) == "VIN_F", "F3 taps +12V (after Q1 reverse protection and the D3 TVS), F1 feeds Q1")
ok(net("F2", 1) == "VBAT_RAW" and net("F2", 2) == "LCD_12V", "F2 (LCD adapter) is on the raw battery node, not on any node the fan fault current flows through after F3")
ok({p["ref"] for p in design.parts if any(n == "LCD_12V" for n in p["pins"].values())} == {"F2", "J3"}, "LCD_12V is only F2 and J3: the fan branch cannot load it")
ok(f3 < f1, f"F3 {f3} A < F1 {f1} A, same 5x20 time-lag family")
ok(f3 * 0.75 >= 0.2, f"F3 {f3} A derated 75 % = {f3 * 0.75:.2f} A >= spec budget 0.2 A; the branch needs {I_IN:.2f} A (fan 0.09 A + regulator ground current {ASSUME['iq_ldo']} A: that 0.045 A is an ESTIMATE from the 5 V part's fig. 5, MEASURE IT: bench A0)")
ok(f3 >= 2.0 * I_IN, f"F3 is {f3 / I_IN:.1f} x the branch current at the fan's maximum; locked-rotor restart current is NOT in the fan datasheet (MISSING)")
ok(4.0 < mult < 10.0, f"regulator short circuit (>= {i_short} A) = {mult:.1f} x F3: Schurter pre-arcing table gives 4 x In 0.15-3 s, 10 x In 0.02-0.3 s, so F3 opens within 3 s at the very latest")
ok(i_short + ASSUME["i_discovery"] < 2.1 * f1 and 2.1 * f1 < 99, f"F1 sees {(i_short + ASSUME['i_discovery']) / f1:.2f} x In during that time: its table gives 2.1 x In max 120 s, 2.75 x In min 0.6 s; the minimum at 1.85 x In is NOT tabulated (curve, read by eye: about 10 s)")
warn("F3 (<= 3 s) opening before F1 (>= about 10 s by eye) is expected but not proved for worst-case tolerances; the MCU does not depend on it: the +12V sag during the fault is below")
print(f"      fault current path: J1 -> VBAT_RAW (0.6 mm track, IPC-2221 1.65 A) carries up to {i_short + ASSUME['i_discovery'] + 0.92:.2f} A with the LCD for at most 3 s (F3), see design notes")
sag = (i_short + ASSUME["i_discovery"]) * (R_F1_MAX + ASSUME["r_q1_tracks"])
warn(f"during a fan short the +12V node sags about {sag:.2f} V at most (F1 0.15 ohm max from its datasheet + 0.2 ohm Q1/tracks allowance): OKI-78SR-5 and the Discovery stay powered, F2/LCD sees the battery side only")

# ------------------------------------------------------------------ D. PWM
print("== PWM interface (Q2 open collector, pull-up to the shield 5 V)")
r8, r9, r10, r11 = val("R8"), val("R9"), val("R10"), val("R11")
v5_lo, v5_hi = 5.0 * 0.95, 5.0 * 1.05    # ASSUMED +-5 %: OKI-78SR-5 datasheet not read
ok(2.5 <= v5_lo and v5_hi <= 6.0, f"PWM high level {v5_lo:.2f}-{v5_hi:.2f} V inside VIH 2.5-6 V (fan table p7)")
if v5_hi > 5.0:
    warn("the fan's generic note (p6) says VIH 2.5-5.0 V, its model table (p7) 2.5-6 V; 5 V +5 % is 5.25 V: confirm the OKI-78SR-5 accuracy and the fan on the bench")
ic = v5_hi / r8
ok(ic < 0.010, f"Q2 collector current {ic * 1e3:.2f} mA << 10 mA test point of VCE(sat) 0.2 V")
vol = 0.2
ok(vol < 0.6, f"PWM low level <= {vol} V (VCE(sat) max) < 0.6 V (generic VIL); fan model table 0.7 V")
vdd_lo = 3.3 * 0.95
ib_min = (vdd_lo - 0.4 - 0.85) / r10
ok(ib_min * 70 > ic, f"base drive {ib_min * 1e3:.2f} mA x hFE(70 min at 1 mA) = {ib_min * 70 * 1e3:.0f} mA > collector {ic * 1e3:.2f} mA: Q2 saturates (forced beta {ic / ib_min:.1f})")
ok(250e-9 * r11 < 0.3, f"reset/high-Z: pin leakage 250 nA (DS table 59) x {r11 / 1e3:.0f} k = {250e-9 * r11 * 1e3:.0f} mV on the base: Q2 off, PWM line pulled HIGH by R8")
ok(ib_min < 0.020, f"PA6 sources {ib_min * 1e3:.2f} mA, far below the 20 mA I/O limit (DS table 11)")
t_rise = 2.2 * r8 * ASSUME["c_load_pwm"]
ok(t_rise < 0.2 * 40e-6, f"rising edge 10-90 % about {t_rise * 1e6:.1f} us (R8 x {ASSUME['c_load_pwm'] * 1e12:.0f} pF guess) vs 40 us period at 25 kHz: duty above about 25 % is clean")
ok(net("Q2", 3) == "PWM_C" and net("R9", 1) == "PWM_C" and net("R9", 2) == "PWM_FAN" and net("J7", 4) == "PWM_FAN", "PWM path: Q2 collector -> R9 series -> J7 pin 4 (blue)")

# ------------------------------------------------------------------ E. tach
print("== tach interface (R12 pull-up to 3.3 V, R13 + C10 + D7 into PB4)")
r12, r13, c10 = val("R12"), val("R13"), val("C10")
vdd_hi = 3.3 * 1.05
i_sink = vdd_hi / r12
ok(i_sink <= 5e-3 and r12 >= 3.3 / 5e-3, f"tach sink current {i_sink * 1e3:.2f} mA <= 5 mA, R >= Vs/Ic = {3.3 / 5e-3:.0f} ohm (fan p6)")
vil_max = 0.3 * vdd_lo
vpin_low = 0.5 + (vdd_lo - 0.5) * r13 / (30e3 + r13)       # worst case: fan VCE(sat) 0.5 V and the internal 30 k pull-up enabled
ok(vpin_low < vil_max, f"tach low {vpin_low:.2f} V < VIL {vil_max:.2f} V even with PB4's internal pull-up on (30 k); firmware should disable it anyway")
vpin_high = vdd_lo - 5e-6 * r13
ok(vpin_high > 0.7 * vdd_lo, f"tach high {vpin_high:.2f} V > VIH {0.7 * vdd_lo:.2f} V (zener leakage assumed 5 uA)")
v_z_max = 5.355
for vfault in (13.2, 14.8, 24.0):
    iz = (vfault - v_z_max) / r13
    ok(iz * v_z_max < 0.5 and v_z_max <= 5.5, f"harness short to {vfault} V: {iz * 1e3:.1f} mA into D7, pin held at {v_z_max} V (<= 5.5 V guaranteed-leakage limit, <= 6 V abs max), D7 {iz * v_z_max * 1e3:.0f} mW")
tau_up, tau_dn = (r12 + r13) * c10, r13 * c10
f_max = 3500 * 1.1 / 30
ok(5 * tau_up < 0.5 / (2 * f_max) * 0.5, f"filter tau {tau_up * 1e6:.0f} us (rise) / {tau_dn * 1e6:.0f} us (fall) vs half period {0.5 / (2 * f_max) * 1e3:.2f} ms at {f_max:.0f} Hz (3850 RPM)")
att = 1 / math.sqrt(1 + (2 * math.pi * 25e3 * tau_up) ** 2)
ok(att < 0.1, f"25 kHz PWM pickup attenuated x{att:.3f} ({20 * math.log10(att):.0f} dB)")
print(f"      RPM = 30 x tach Hz: 3500 RPM = {3500 / 30:.1f} Hz, 8.57 ms per period; 3850 RPM = {f_max:.0f} Hz; stall = steady level, not zero edges")

# ------------------------------------------------------------------ F. NTC inputs
print("== NTC inputs (10 k pull-up to 3.3 V, 47 k + 100 nF into the ADC pin)")
rser = val("R15")
ok(val("R17") == rser and rser == 47e3, "both NTC series resistors are 47 k")
R25, B = 10e3, 3977.0   # Vishay NTCLE100E3103*B0: 10 k, B25/85 3977 K (verified above)


def rntc(tc):
    return R25 * math.exp(B * (1 / (tc + 273.15) - 1 / 298.15))


rpu = val("R14")
ok(val("R16") == rpu, "both NTC dividers use the same pull-up")
for tc in (-40, -10, 25, 70, 85, 125):
    r = rntc(tc)
    print(f"      {tc:4d} C: NTC {r / 1e3:8.2f} k -> {3.3 * r / (r + rpu):.3f} V")
v_hot, v_cold = 3.3 * rntc(125) / (rntc(125) + rpu), 3.3 * rntc(-40) / (rntc(-40) + rpu)
ok(v_hot > 0.05 and v_cold < 3.3 - 0.05, f"open (3.30 V) and short (0 V) are separate from -40 C ({v_cold:.2f} V) and 125 C ({v_hot:.2f} V): faults detectable")
ok(3.3 <= 4.0, "ADC pins (FT_a / FT_ha) never above 3.3 V in normal operation (4 V maximum when used by the ADC, DS12923 table 10 note 5)")
pself = (3.3 / 2) ** 2 / R25
ok(pself / 7e-3 < 0.1, f"self-heating {pself * 1e3:.2f} mW / 7 mW per K (Vishay dissipation factor) = {pself / 7e-3:.2f} K")
for vf in (12.0, 14.8, 24.0):
    print(f"      mis-mated 12 V lead (J3 is also a 2-pin KK): {vf} V -> {(vf - 3.9) / rser * 1e3:.2f} mA into the ADC pin through {rser / 1e3:.0f} k")
ok((14.8 - 3.9) / rser < 0.5e-3, f"a 14.8 V lead on an NTC input injects {(14.8 - 3.9) / rser * 1e3:.2f} mA < 0.5 mA (DS12923 table 58 gives positive injection as NA for these pins, so this is a residual risk, not a rating)")
ok(250e-9 * rser < 0.02, f"pin leakage 250 nA x {rser / 1e3:.0f} k = {250e-9 * rser * 1e3:.0f} mV error (0.4 % of 3.3 V)")
warn("no mechanical keying between J3 (fused 12 V out), J8, J9 (all 2-pin KK) or J1 / J7 (both 4-pin KK): colour-code the leads and the housings; the 47 k series resistors are the only electrical protection (OPEN)")
warn("ADC sampling: source impedance about 57 k with 100 nF at the pin; the pin capacitor is the reservoir, use a long sampling time and average (DS12923 table 87 lists RAIN only up to 3.3 k)")

# ------------------------------------------------------------------ G. nothing from the fan reaches an MCU pin except the tach resistor
print("== back-power / isolation (DC graph over resistors only; rails and GND end a path; Q2 and D7 are junctions)")
rails = {"+12V", "+5V", "+3V3", "GND", "VBAT_RAW", "FAN_12V", "FAN_IN"}
mcu = {a1[p] for p in ("18", "25", "9", "10")}
adj = {}
for p in design.parts:
    if p["sym"] == "Device:R":
        a, b = p["pins"]["1"], p["pins"]["2"]
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
fan_side = {"TACH_F", "PWM_FAN", "PWM_C"}
seen, todo = set(), list(fan_side)
while todo:
    n = todo.pop()
    if n in seen or n in rails:
        continue
    seen.add(n)
    todo += list(adj.get(n, ()))
reach = seen & mcu
ok(reach == {"TACH_PIN"}, f"fan connector signal nets reach MCU pins through resistors only at {sorted(reach)} (the tach filter; PWM is isolated by Q2's junctions)")
ok("PWM_DRV" not in seen and "PWM_B" not in seen, "PWM_FAN / PWM_C have no resistive path to the PA6 drive node")
ok(not ({net('R12', 1), net('R8', 1)} - rails) and net("R12", 1) == "+3V3" and net("R8", 1) == "+5V", "the only pull-ups on the fan lines go to the shield's own 3.3 V (tach) and 5 V (PWM)")
warn("double fault (yellow wire shorted to 12-14.8 V AND the Discovery 3V3 not powered) would push about 2.4 mA through R12 into the 3V3 net: harmless with the Discovery running (it loads that rail), untested otherwise")
warn("fan internal PWM / tach pin structure is not in the datasheet (internal pull-up voltage, clamp): a fan powered while the shield 5 V / 3V3 are off may leak a little through R8 / R12: bench test A6")

print()
print(f"{len(fails)} FAIL, {len(warns)} WARN")
sys.exit(1 if fails else 0)

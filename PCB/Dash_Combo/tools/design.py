"""TCAN-86 Dash combo board: LCD adapter (TCAN-33/62) + dash shield (TCAN-85) on one 96 x 88 mm board, so every dash board
lies in one layer behind the screen. Single source of truth for parts and connections; gen_schematic.py turns it into KiCad files.

References below 100 come from the shield, 101 and up from the LCD adapter (adapter J1 = J101 ...). What changed against the two
source boards, and every datasheet page behind it: docs/design-notes.md.
"""

# ---- footprints ---------------------------------------------------------------------------------------------
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
SMA = "Diode_SMD:D_SMA"
SMC = "Diode_SMD:D_SMC"
HDR2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
HDR6 = "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical"
SJ = "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm"
R0805 = "Resistor_SMD:R_0805_2012Metric"
R1206 = "Resistor_SMD:R_1206_3216Metric"
SOD123 = "Diode_SMD:D_SOD-123"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
CP8 = "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm"
CPE = "Capacitor_SMD:CP_Elec_6.3x7.7"
FUSEH = "Fuse:Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open"
OPTO = "Package_DIP:SMDIP-6_W9.53mm"
HSOP8 = "Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias"
MF16 = "Connector_Molex:Molex_Micro-Fit_3.0_43045-1600_2x08_P3.00mm_Horizontal"
KKRA = "dash_combo:Molex_KK-254_22-05-30{0}1_1x{0:02d}_P2.54mm_Horizontal"
FPC = "dash_combo:XUNPU_FPC-05FB-{0}PH20_1x{0}-1MP_P0.50mm_Horizontal"
TP = "TestPoint:TestPoint_Pad_D1.5mm"

# LCSC part numbers (JLC API 2026-12-02, see design-notes section 8)
LCSC_R = {"32.4k": "C13187", "24.9k": "C25962", "604k": "C23216", "130k": "C22795", "33.2k": "C23003",
          "10k": "C25804", "100k": "C25803", "100R": "C22775", "47R": "C23182", "1k": "C21190", "0R": "C21189", "11.5k": "C25949", "150k": "C22807", "49.9k": "C23184",
          "4.7k": "C23162"}
LCSC_C = {"100n": "C14663", "10n": "C1589", "1u": "C15849", "1.5n": "C37788", "220n": "C21120", "4.7p": "C1669",
          "10u/25V": "C15850", "10u/50V": "C138687", "47u/50V": "C72523", "22p": "C1653"}

parts = []


def add(ref, sym, value, fp, pins, sheet, lcsc="", dnp=False, note="", mpn="", own=""):
    """own: "" = placed by JLC (needs lcsc), "have" / "buy" = hand-soldered through-hole part."""
    parts.append(dict(ref=ref, sym=sym, value=value, fp=fp, pins=pins, sheet=sheet, lcsc=lcsc, dnp=dnp, note=note, mpn=mpn, own=own))


def R(ref, value, a, b, sheet, dnp=False):
    add(ref, "Device:R", value, R0603, {"1": a, "2": b}, sheet, LCSC_R.get(value, ""), dnp)


def C(ref, value, a, b, sheet, dnp=False):
    fp = {"10u/25V": C0805, "10u/50V": C1210}.get(value, C0603)
    shown = value.replace("u", "uF").replace("n", "nF").replace("p", "pF") if "/" not in value else value.replace("u", "uF ")
    add(ref, "Device:C", shown, fp, {"1": a, "2": b}, sheet, LCSC_C.get(value, ""), dnp)


def TPt(ref, net, sheet):
    add(ref, "Connector:TestPoint", net, TP, {"1": net}, sheet)



def R8(ref, value, a, b, sheet, note=""):         # 0805 / 1206 resistors of the shield (car-side parts keep their power rating)
    big = {"120": "C17909", "1.82k": "C247413"}
    add(ref, "Device:R", value, R1206 if value in big else R0805, {"1": a, "2": b}, sheet, big.get(value) or {"1k": "C17513", "10k": "C17414"}[value], note=note)


def buck(u, prefix, vin, vout, rbot, rtop, refs, sheet, note):
    """LMR16010 (TI SNVSAH7A): 1 BOOT, 2 VIN, 3 EN (floats = on), 4 RT, 5 FB, 6 PGOOD, 7 GND, 8 SW, 9 pad. Vout = 0.75 x (1 + rtop/rbot)."""
    cin, chf, cb, ind, dio, rt, rt1, rb1, co1, co2, cbulk = refs
    add(u, "dash_combo:LMR16010", "LMR16010PDDAR", HSOP8, {"1": f"{prefix}_BOOT", "2": vin, "3": None, "4": f"{prefix}_RT", "5": f"{prefix}_FB",
        "6": None, "7": "GND", "8": f"{prefix}_SW", "9": "GND"}, sheet, "C183084", note=note)
    C(cin, "10u/50V", vin, "GND", sheet)
    C(chf, "100n", vin, "GND", sheet)
    C(cb, "100n", f"{prefix}_BOOT", f"{prefix}_SW", sheet)
    add(ind, "Device:L", "22uH", "dash_combo:L_Sunlord_SWPA6045S", {"1": f"{prefix}_SW", "2": vout}, sheet, "C83454")
    add(dio, "Device:D_Schottky", "SS56", SMA, {"1": f"{prefix}_SW", "2": "GND"}, sheet, "C65009", note="buck catch diode")
    R(rt, "49.9k", f"{prefix}_RT", "GND", sheet)              # 500 kHz (datasheet table 1)
    R(rt1, rtop, vout, f"{prefix}_FB", sheet)
    R(rb1, rbot, f"{prefix}_FB", "GND", sheet)
    C(co1, "10u/50V", vout, "GND", sheet)
    C(co2, "10u/50V", vout, "GND", sheet)
    add(cbulk, "Device:C_Polarized", "47uF 50V", CPE, {"1": vout, "2": "GND"}, sheet, LCSC_C["47u/50V"])


# ======================================= sheet: power (shield) =================================================
S = "power"
add("J1", "Connector_Generic:Conn_01x04", "12V_CAN", KKRA.format(4), {"1": "VBAT_RAW", "2": "GND", "3": "CANH", "4": "CANL"}, S,
    note="the node's only 12 V / CAN entry, same pin order as every node: 1 = 12 V, 2 = GND, 3 = CAN H, 4 = CAN L", mpn="Molex 22-05-3041", own="buy")
add("F1", "Device:Fuse", "1 A slow-blow 5x20", FUSEH, {"1": "VBAT_RAW", "2": "VIN_F"}, S, note="Discovery and fan branch",
    mpn="Schurter 0031.8201 holder + 0034.3117 1 A T", own="buy")
add("F2", "Device:Fuse", "2 A slow-blow 5x20", FUSEH, {"1": "VBAT_RAW", "2": "LCD_12V"}, S, note="screen branch: 0.69 A at 12 V, 0.92 A at 9 V",
    mpn="Schurter 0031.8201 holder + 0034.3120 2 A T", own="buy")
add("Q1", "Transistor_FET:Q_PMOS_GDS", "IRFR5305", "Package_TO_SOT_SMD:TO-252-3_TabPin2", {"1": "GATE", "2": "VIN_F", "3": "+12V"}, S, "C2624", note="reverse polarity")
R8("R1", "10k", "GATE", "GND", S)
add("D2", "Device:D_Zener", "BZT52C15", SOD123, {"1": "+12V", "2": "GATE"}, S, "C173427", note="holds the gate within +-20 V")
add("D3", "Device:D_Zener", "1.5SMC24A", SMC, {"1": "+12V", "2": "GND"}, S, "C1975264", note="TVS, clamp 33.2 V (not SMCJ24A)")
add("C1", "Device:C_Polarized", "100uF 50V", CP8, {"1": "+12V", "2": "GND"}, S, mpn="Rubycon 50YXJ100MTA8X11.5", own="have")
# 7.27 V into the Discovery's VIN (CN3 pin 8, documented 7-12 V, jumper JP8 on E5V): just above the minimum, because its linear
# LD1117S50 burns the rest as heat (UM2488 Rev 3 fig. 16)
buck("U1", "DB", "+12V", "VIN_7V3", "11.5k", "100k", ("C2", "C3", "C4", "L1", "D1", "R3", "R4", "R5", "C5", "C6", "C7"), S, "feeds the Discovery VIN")
add("LED1", "Device:LED", "POWER", "LED_SMD:LED_0805_2012Metric", {"1": "GND", "2": "LED_A"}, S, "C2297")
R8("R2", "1k", "VIN_7V3", "LED_A", S)
for ref, net in (("TP1", "+12V"), ("TP2", "VIN_7V3"), ("TP3", "GND")):
    TPt(ref, net, S)

# ======================================= sheet: io =============================================================
S = "io"
add("J2", "Connector_Generic:Conn_02x08_Top_Bottom", "to DISCO 16P", MF16,
    {"1": "+3V3", "2": "GND", "3": "PWM_DRV", "4": "RPM_OUT", "5": "SPEED_OUT", "6": "TACH_PIN", "7": "SPARE_A2", "8": "SPARE_A3",
     "9": "VIN_7V3", "10": "GND", "11": "CANH", "12": "CANL", "13": "NTC_IN_ADC", "14": "NTC_LCD_ADC", "15": "SPARE_D0", "16": "SPARE_D1"}, S,
    note="one cable to the Discovery: 1 3V3, 2 GND, 3 D3, 4 D5, 5 D6, 6 D10, 7 A2, 8 A3, 9 VIN, 10 GND, 11/12 CAN H/L (CN11), 13 A0, 14 A1, 15 D0, 16 D1",
    mpn="Molex 43045-1600 (mates 43025-1600)", own="buy")
add("J10", "Connector_Generic:Conn_01x06", "SPARE 3.3V I/O", HDR6, {"1": "+3V3", "2": "GND", "3": "SPARE_A2", "4": "SPARE_A3", "5": "SPARE_D0", "6": "SPARE_D1"}, S,
    dnp=True, note="expansion pads, straight to the Discovery pins: 3.3 V signals only")
add("J11", "Connector_Generic:Conn_01x02", "12V OUT SPARE", HDR2, {"1": "+12V", "2": "GND"}, S, dnp=True,
    note="expansion pads: protected 12 V OUT, shares F1 (keep under 0.3 A)")
add("JP1", "Jumper:SolderJumper_2_Open", "CAN TERM", SJ, {"1": "CANH", "2": "CAN_TERM"}, S, note="bridge only if the dash is a physical end of the bus")
R8("R6", "120", "CAN_TERM", "CANL", S)
add("D4", "dash_combo:PESD1CAN", "PESD1CAN", SOT23, {"1": "CANH", "2": "CANL", "3": "GND"}, S, "C15771")
add("J6", "Connector_Generic:Conn_01x03", "RPM SPEED GND", KKRA.format(3), {"1": "RPM_IN", "2": "SPEED_IN", "3": "GND"}, S, mpn="Molex 22-05-3031", own="buy")
for ref, rin, dz, rpu, cap, sig in (("U2", "R7", "D5", "R8", "C8", "RPM"), ("U3", "R9", "D6", "R10", "C9", "SPEED")):
    R8(rin, "1.82k", f"{sig}_IN", f"{sig}_A", S, "LED current 2.1 mA at 5 V, 5.9 mA at 12 V")
    add(dz, "Device:D_Schottky", "SS14", SMA, {"1": f"{sig}_A", "2": "GND"}, S, "C2480", note="reverse protection across the LED")
    add(ref, "Isolator:H11L1", "H11L1", OPTO, {"1": f"{sig}_A", "2": "GND", "3": None, "4": f"{sig}_OUT", "5": "GND", "6": "+3V3"}, S, "C20082",
        note="Schmitt trigger, open collector, LOW while the input LED is on")
    R(rpu, "4.7k", f"{sig}_OUT", "+3V3", S)
    C(cap, "100n", "+3V3", "GND", S)

# ======================================= sheet: fan ============================================================
S = "fan"
add("F3", "Device:Polyfuse", "0.5 A 60 V PTC", "Fuse:Fuse_1812_4532Metric", {"1": "+12V", "2": "FAN_IN"}, S, "C70113",
    note="own limit for the fan branch, resets by itself")
buck("U4", "FB", "FAN_IN", "FAN_12V", "10k", "150k", ("C10", "C11", "C12", "L2", "D8", "R11", "R12", "R13", "C13", "C14", "C15"), S,
     "12.0 V for the fan: no heat to speak of, unlike the LM2940 it replaces")
add("J7", "Connector_Generic:Conn_01x04", "FAN", KKRA.format(4), {"1": "FAN_12V", "2": "GND", "3": "TACH_F", "4": "PWM_FAN"}, S,
    note="1 +12 V, 2 GND, 3 tach, 4 PWM; a 2-wire fan uses pins 1 and 2 only", mpn="Molex 22-05-3041", own="buy")
add("Q2", "Transistor_BJT:MMBT3904", "MMBT3904", SOT23, {"1": "PWM_B", "2": "GND", "3": "PWM_C"}, S, "C20526", note="MCU high = fan PWM line low")
R("R14", "4.7k", "PWM_DRV", "PWM_B", S)
R("R15", "100k", "PWM_B", "GND", S)
R("R16", "4.7k", "FAN_12V", "PWM_C", S)                     # full speed whenever the MCU does not drive, Discovery powered or not
add("D9", "Device:D_Zener", "BZT52C5V1", SOD123, {"1": "PWM_C", "2": "GND"}, S, "C173407", note="holds the PWM line at about 5 V (fan input 2.5-6 V)")
R8("R17", "120", "PWM_C", "PWM_FAN", S)
R("R18", "4.7k", "+3V3", "TACH_F", S)
R("R19", "4.7k", "TACH_F", "TACH_PIN", S)
C("C16", "10n", "TACH_PIN", "GND", S)
add("D7", "Device:D_Zener", "BZT52C5V1", SOD123, {"1": "TACH_PIN", "2": "GND"}, S, "C173407", note="clamps a harness short on the tach wire")
R("R20", "10k", "+3V3", "NTC_IN_ADC", S)
add("TH1", "Device:Thermistor_NTC", "10k B3380", R0603, {"1": "NTC_IN_ADC", "2": "GND"}, S, "C13564", note="box air temperature, on the board under the fan intake (NCP18XH103F03RB)")
C("C17", "100n", "NTC_IN_ADC", "GND", S)
R("R21", "10k", "+3V3", "NTC_LCD_ADC", S)                   # the panel's own NTC, ribbon pins 40 and 42
C("C18", "100n", "NTC_LCD_ADC", "GND", S)
for ref, net in (("TP4", "FAN_12V"), ("TP5", "PWM_FAN"), ("TP6", "TACH_F")):
    TPt(ref, net, S)

# ======================================= sheet: lcdpower (adapter: 12 V, 3.3 V, panel switch) ==================
S = "lcdpower"
add("D101", "Device:D_Schottky", "SS56", SMA, {"1": "VIN_PROT", "2": "LCD_12V"}, S, "C65009", note="reverse polarity")
add("D102", "Device:D_Zener", "SMCJ24A", SMC, {"1": "VIN_PROT", "2": "GND"}, S, "C151903", note="unidirectional TVS, VC 38.9 V")
add("C101", "Device:C_Polarized", "47uF 50V", "Capacitor_SMD:CP_Elec_6.3x7.7", {"1": "VIN_PROT", "2": "GND"}, S, LCSC_C["47u/50V"])
C("C102", "10u/50V", "VIN_PROT", "GND", S)
C("C103", "100n", "VIN_PROT", "GND", S)
# LMR16006X (DDC): 1 CB, 2 GND, 3 FB, 4 SHDN, 5 VIN, 6 SW  [S8 pin table]
add("U103", "dash_combo:LMR16006X", "LMR16006XDDCR", "Package_TO_SOT_SMD:TSOT-23-6",
    {"1": "BUCK_CB", "2": "GND", "3": "BUCK_FB", "4": "BUCK_EN", "5": "VIN_PROT", "6": "BUCK_SW"}, S, "C87080")
R("R101", "100k", "VIN_PROT", "BUCK_EN", S)
C("C104", "100n", "BUCK_CB", "BUCK_SW", S)
add("L102", "Device:L", "22uH", "dash_combo:L_Sunlord_SWPA6045S", {"1": "BUCK_SW", "2": "3V3_BUCK"}, S, "C83454")
add("D103", "Device:D_Schottky", "SS56", SMA, {"1": "BUCK_SW", "2": "GND"}, S, "C65009", note="buck catch diode")
R("R102", "33.2k", "3V3_BUCK", "BUCK_FB", S)
R("R103", "10k", "BUCK_FB", "GND", S)
C("C105", "10u/25V", "3V3_BUCK", "GND", S)
C("C106", "10u/25V", "3V3_BUCK", "GND", S)
# TPS22918 (DBV): 1 VIN, 2 GND, 3 ON, 4 CT, 5 QOD, 6 VOUT  [S9 pin table]
add("U104", "dash_combo:TPS22918", "TPS22918DBVR", "Package_TO_SOT_SMD:SOT-23-6",
    {"1": "3V3_BUCK", "2": "GND", "3": "PANEL_PWR_EN", "4": "LS_CT", "5": "LS_QOD", "6": "LCD_VDD"}, S, "C131941")
C("C107", "1u", "3V3_BUCK", "GND", S)
C("C108", "1.5n", "LS_CT", "GND", S)
R("R104", "47R", "LS_QOD", "LCD_VDD", S)         # QOD: 47 ohm tolerates ~155 uF of panel capacitance (sim_power_sequence.py)
C("C109", "10u/25V", "LCD_VDD", "GND", S)
C("C110", "100n", "LCD_VDD", "GND", S)
R("R105", "100k", "PANEL_PWR_EN", "GND", S)
for ref, net in (("TP101", "VIN_PROT"), ("TP102", "3V3_BUCK"), ("TP103", "LCD_VDD"), ("TP104", "GND"),
                 ("TP106", "PANEL_PWR_EN")):
    TPt(ref, net, S)

# ======================================= sheet: video =========================================================
S = "video"
# J1 = Discovery U33 order (UM2488 Table 11). Pins 1, 2 = Discovery backlight boost: never connected.
rgb = {5: "LCD_R0", 6: "LCD_R1", 7: "LCD_R2", 8: "LCD_R3", 9: "LCD_R4", 10: "LCD_R5", 11: "LCD_R6", 12: "LCD_R7",
       13: "LCD_G0", 14: "LCD_G1", 15: "LCD_G2", 16: "LCD_G3", 17: "LCD_G4", 18: "LCD_G5", 19: "LCD_G6", 20: "LCD_G7",
       21: "LCD_B0", 22: "LCD_B1", 23: "LCD_B2", 24: "LCD_B3", 25: "LCD_B4", 26: "LCD_B5", 27: "LCD_B6", 28: "LCD_B7"}
j1 = {"1": None, "2": None, "3": "GND", "4": "DISCO_3V3", "29": "GND", "30": "LCD_CLK", "31": "DISP_IN",
      "32": "LCD_HSYNC", "33": "LCD_VSYNC", "34": "LCD_DE", "35": "GND", "36": "GND", "37": "RST_IN",
      "38": "PANEL_PWR_EN", "39": "BL_PWM_N", "40": "BL_FAULT_N", "MP": "GND"}
j1.update({str(k): v for k, v in rgb.items()})
# The L flex lies flat, copper toward the back of the box, so its contacts face away from this board. The tail leaves U33
# upward, so the pins arrive in order, U33 pin 1 at the top (tools/gen_flex.py asserts it from the geometry). FPC-05FB has contacts on both faces, so either face works.
add("J101", "Connector_Generic_MountingPin:Conn_01x40_MountingPin", "DISCO U33 (40P 0.5mm)", FPC.format(40), j1, S, "C2856837",
    note="pad n = Discovery U33 pin n; receives the L-shaped 40-way flex")
# SN65LVDS93A bit map (design-notes 5.1): D input -> LTDC signal
dmap = {0: "LCD_R0", 1: "LCD_R1", 2: "LCD_R2", 3: "LCD_R3", 4: "LCD_R4", 6: "LCD_R5", 27: "LCD_R6", 5: "LCD_R7",
        7: "LCD_G0", 8: "LCD_G1", 9: "LCD_G2", 12: "LCD_G3", 13: "LCD_G4", 14: "LCD_G5", 10: "LCD_G6", 11: "LCD_G7",
        15: "LCD_B0", 18: "LCD_B1", 19: "LCD_B2", 20: "LCD_B3", 21: "LCD_B4", 22: "LCD_B5", 16: "LCD_B6", 17: "LCD_B7",
        24: "LCD_HSYNC", 25: "LCD_VSYNC", 26: "LCD_DE", 23: "GND"}
# SN65LVDS93A DGG pin numbers of D0..D27 [S5 pin table]
dpin = {0: 51, 1: 52, 2: 54, 3: 55, 4: 56, 5: 2, 6: 3, 7: 4, 8: 6, 9: 7, 10: 8, 11: 10, 12: 11, 13: 12, 14: 14,
        15: 15, 16: 16, 17: 18, 18: 19, 19: 20, 20: 22, 21: 23, 22: 24, 23: 25, 24: 27, 25: 28, 26: 30, 27: 50}
u1 = {str(dpin[d]): net for d, net in dmap.items()}
u1.update({"1": "DISCO_3V3", "26": "DISCO_3V3", "9": "DISCO_3V3", "34": "DISCO_3V3", "44": "DISCO_3V3",
           "17": "SER_CLKSEL", "31": "LCD_CLK", "32": "SER_SHTDN",
           "47": "LVDS_Y0_P", "48": "LVDS_Y0_N", "45": "LVDS_Y1_P", "46": "LVDS_Y1_N", "41": "LVDS_Y2_P",
           "42": "LVDS_Y2_N", "37": "LVDS_Y3_P", "38": "LVDS_Y3_N", "39": "LVDS_CLK_P", "40": "LVDS_CLK_N"})
for g in (5, 13, 21, 29, 33, 35, 36, 43, 49, 53):
    u1[str(g)] = "GND"
assert len(u1) == 56, len(u1)
add("U101", "dash_combo:SN65LVDS93A", "SN65LVDS93ADGGR", "Package_SO:TSSOP-56_6.1x14mm_P0.5mm", u1, S, "C131728",
    note="alt SN75LVDS83BDGGR C35164 (same pinout, -10..70 C)")
R("R106", "10k", "DISCO_3V3", "SER_CLKSEL", S)
R("R107", "10k", "LCD_VDD", "SER_SHTDN", S)
C("C111", "220n", "SER_SHTDN", "GND", S)
C("C112", "100n", "DISCO_3V3", "GND", S)   # IOVCC pin 1
C("C113", "100n", "DISCO_3V3", "GND", S)   # IOVCC pin 26
C("C114", "100n", "DISCO_3V3", "GND", S)   # VCC pin 9
C("C115", "10n", "DISCO_3V3", "GND", S)
C("C116", "100n", "DISCO_3V3", "GND", S)   # PLLVCC pin 34
C("C117", "10n", "DISCO_3V3", "GND", S)
C("C118", "100n", "DISCO_3V3", "GND", S)   # LVDSVCC pin 44
C("C119", "10n", "DISCO_3V3", "GND", S)
C("C120", "10u/25V", "DISCO_3V3", "GND", S)
R("R108", "100k", "RST_IN", "GND", S)
R("R109", "100k", "DISCO_3V3", "BL_PWM_N", S)
R("R110", "10k", "DISCO_3V3", "BL_FAULT_N", S)
R("R111", "100R", "LCD_CLK", "CLK_RC", S)     # AC termination of LCD_CLK at the receiver: sim_rgb_link.py shows it removes
C("C121", "22p", "CLK_RC", "GND", S)          # false clock edges on long flex; harmless on a short one
for ref, net in (("TP107", "DISCO_3V3"), ("TP108", "LCD_CLK"), ("TP109", "SER_SHTDN"), ("TP110", "GND")):
    TPt(ref, net, S)

# ======================================= sheet: panel =========================================================
S = "panel"
j2 = {str(p): "LCD_VDD" for p in (3, 6, 16, 37, 44, 54, 57)}
j2.update({str(p): "GND" for p in (1, 4, 7, 15, 17, 20, 23, 26, 29, 32, 33, 39, 43, 45, 53, 59)})
j2.update({str(p): None for p in (2, 5, 9, 10, 11, 12, 13, 14, 41, 50, 56, 58, 60)})
j2.update({"8": "PANEL_FAIL_DET", "18": "LVDS_Y3_P", "19": "LVDS_Y3_N", "21": "LVDS_CLK_P", "22": "LVDS_CLK_N",
           "24": "LVDS_Y2_P", "25": "LVDS_Y2_N", "27": "LVDS_Y1_P", "28": "LVDS_Y1_N", "30": "LVDS_Y0_P",
           "31": "LVDS_Y0_N", "34": "PANEL_RESET", "35": "PANEL_STBYB", "36": "PANEL_RL", "38": "PANEL_TB",
           "40": "NTC_LCD_ADC", "42": "GND", "46": "LED_K1", "47": "LED_K2", "48": "LED_K3", "49": "LED_K4",
           "51": "VBOOST", "52": "VBOOST", "55": "PANEL_SELB", "MP": "GND"})
assert len(j2) == 61, len(j2)
# The panel ribbon comes up through the board slot and folds down into J102, which turns it over: pad 1 receives panel pin 60.
add("J102", "Connector_Generic_MountingPin:Conn_01x60_MountingPin", "ET088BA01-GL (60P 0.5mm)", FPC.format(60),
    {(str(61 - int(k)) if k != "MP" else k): v for k, v in j2.items()}, S, "C2856839", note="pad n = panel CN1 pin 61 - n")
# SN74LVC2G34 (DBV): 1 1A, 2 GND, 3 2A, 4 2Y, 5 VCC, 6 1Y  [SCES359K]
add("U105", "dash_combo:74LVC2G34", "SN74LVC2G34DBVR", "Package_TO_SOT_SMD:SOT-23-6",
    {"1": "RST_IN", "2": "GND", "3": "DISP_IN", "4": "PANEL_STBYB", "5": "LCD_VDD", "6": "PANEL_RESET"}, S, "C347589",
    note="Ioff buffer on the switched panel rail")
C("C122", "100n", "LCD_VDD", "GND", S)
R("R112", "10k", "LCD_VDD", "PANEL_RL", S)
add("JP102", "Jumper:SolderJumper_2_Open", "RL (solder bridge = low)", SJ, {"1": "PANEL_RL", "2": "GND"}, S)
R("R113", "10k", "LCD_VDD", "PANEL_TB", S)
add("JP103", "Jumper:SolderJumper_2_Open", "TB (solder bridge = low)", SJ, {"1": "PANEL_TB", "2": "GND"}, S)
R("R114", "10k", "LCD_VDD", "PANEL_SELB", S)
for i, pair in enumerate(("Y0", "Y1", "Y2", "Y3", "CLK")):   # DNP: only if the panel has no internal 100 ohm
    R(f"R{115 + i}", "100R", f"LVDS_{pair}_P", f"LVDS_{pair}_N", S, dnp=True)
C("C123", "10u/25V", "LCD_VDD", "GND", S)
C("C124", "100n", "LCD_VDD", "GND", S)
for ref, net in (("TP111", "PANEL_RESET"), ("TP112", "PANEL_STBYB"), ("TP113", "PANEL_FAIL_DET"), ("TP114", "NTC_LCD_ADC")):
    TPt(ref, net, S)

# ======================================= sheet: backlight =====================================================
S = "backlight"
add("JP101", "Jumper:SolderJumper_2_Open", "BL power (bridge last)", SJ, {"1": "VIN_PROT", "2": "VIN_BL"}, S,
    note="staged bring-up: leave open for the first power-up")
# TPS61194 (PWP): 1 VIN, 2 LDO, 3 FSET, 4 VDDIO/EN, 5 FAULT, 6 SYNC, 7 PWM, 8 NC, 9 GND, 10 ISET, 11 GND,
# 12 OUT4, 13 OUT3, 14 OUT2, 15 OUT1, 16 FB, 17 PGND, 18 SW, 19 NC, 20 VIN, 21 thermal pad  [S7 table 5-1]
add("U102", "dash_combo:TPS61194", "TPS61194PWPR", "Package_SO:HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_ThermalVias",
    {"1": "VIN_BL", "2": "BL_LDO", "3": "BL_FSET", "4": "LCD_VDD", "5": "BL_FAULT_N", "6": "LCD_VDD", "7": "BL_PWM",
     "8": None, "9": "GND", "10": "BL_ISET", "11": "GND", "12": "LED_K4", "13": "LED_K3", "14": "LED_K2",
     "15": "LED_K1", "16": "BL_FB", "17": "GND", "18": "BL_SW", "19": None, "20": "VIN_BL", "21": "GND"}, S, "C2678565",
    note="alt TPS61194PWPRQ1 C485994")
C("C125", "10u/50V", "VIN_BL", "GND", S)
C("C126", "10u/50V", "VIN_BL", "GND", S)
C("C127", "10u/50V", "VIN_BL", "GND", S)
C("C128", "100n", "VIN_BL", "GND", S)
add("L101", "Device:L", "4.7uH", "dash_combo:L_Sunlord_SWPA6045S", {"1": "VIN_BL", "2": "BL_SW"}, S, "C78804")
add("D104", "Device:D_Schottky", "SS56", SMA, {"1": "VBOOST", "2": "BL_SW"}, S, "C65009", note="boost diode")
C("C129", "10u/50V", "VBOOST", "GND", S)
C("C130", "10u/50V", "VBOOST", "GND", S)
C("C131", "10u/50V", "VBOOST", "GND", S)
R("R120", "604k", "VBOOST", "BL_FB", S)
C("C132", "4.7p", "VBOOST", "BL_FB", S)
R("R121", "130k", "BL_FB", "GND", S)
R("R122", "32.4k", "BL_ISET", "GND", S)
R("R123", "24.9k", "BL_FSET", "GND", S)
C("C133", "1u", "BL_LDO", "GND", S)
add("Q101", "Transistor_FET:2N7002", "2N7002", "Package_TO_SOT_SMD:SOT-23", {"1": "BL_PWM_N", "2": "GND", "3": "BL_PWM"}, S,
    "C8545", note="inverts PD12: PD12 high (or MCU in reset) = backlight off")
R("R124", "10k", "LCD_VDD", "BL_PWM", S)
for ref, net in (("TP116", "VIN_BL"), ("TP117", "VBOOST"), ("TP118", "BL_PWM"), ("TP119", "BL_FAULT_N")):
    TPt(ref, net, S)

# power flags: nets whose only source is a passive pin (connector, inductor, fuse, jumper)
PWR_FLAGS = {"power": ["+12V", "GND", "VIN_7V3"], "io": ["+3V3"], "fan": ["FAN_IN", "FAN_12V"], "lcdpower": ["VIN_PROT", "3V3_BUCK"],
             "video": ["DISCO_3V3"], "backlight": ["VIN_BL"]}

SHEETS = [("power", "12 V input, fuses, protection, 7.3 V feed for the Discovery"),
          ("io", "Cable to the Discovery, CAN pass-through, RPM and speed inputs, expansion pads"),
          ("fan", "Exhaust fan: 12 V buck, PWM and tach interface, temperature inputs"),
          ("lcdpower", "Screen branch: 12 V protection, 3.3 V and panel switch"), ("video", "Discovery interface and LVDS serializer"),
          ("panel", "Panel connector and control"), ("backlight", "Backlight driver")]

if __name__ == "__main__":
    refs = [p["ref"] for p in parts]
    assert len(refs) == len(set(refs)), "duplicate reference"
    nets = {}
    for p in parts:
        for pin, net in p["pins"].items():
            if net:
                nets.setdefault(net, []).append(f'{p["ref"]}.{pin}')
    single = {n: v for n, v in nets.items() if len(v) < 2}
    print(len(parts), "parts,", len(nets), "nets")
    print("single-pin nets:", single)

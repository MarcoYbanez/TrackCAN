"""TCAN-33 LCD adapter: the single source of truth for parts and connections.

Every pin number below was checked against the datasheet table quoted in docs/design-notes.md.
gen_schematic.py turns this into the KiCad schematic; the PCB is built from the schematic's netlist.
Net names: see design-notes section 5.
"""

# ---- footprints ---------------------------------------------------------------------------------------------
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
SMA = "Diode_SMD:D_SMA"
SMC = "Diode_SMD:D_SMC"
HDR2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
TP = "TestPoint:TestPoint_Pad_D1.5mm"

# LCSC part numbers (JLC API 2026-12-02, see design-notes section 8)
LCSC_R = {"32.4k": "C13187", "24.9k": "C25962", "604k": "C23216", "130k": "C22795", "33.2k": "C23003",
          "10k": "C25804", "100k": "C25803", "100R": "C22775", "47R": "C23182", "1k": "C21190", "0R": "C21189"}
LCSC_C = {"100n": "C14663", "10n": "C1589", "1u": "C15849", "1.5n": "C37788", "220n": "C21120", "4.7p": "C1669",
          "10u/25V": "C15850", "10u/50V": "C138687", "47u/50V": "C72523", "22p": "C1653"}

parts = []


def add(ref, sym, value, fp, pins, sheet, lcsc="", dnp=False, note=""):
    parts.append(dict(ref=ref, sym=sym, value=value, fp=fp, pins=pins, sheet=sheet, lcsc=lcsc, dnp=dnp, note=note))


def R(ref, value, a, b, sheet, dnp=False):
    add(ref, "Device:R", value, R0603, {"1": a, "2": b}, sheet, LCSC_R.get(value, ""), dnp)


def C(ref, value, a, b, sheet, dnp=False):
    fp = {"10u/25V": C0805, "10u/50V": C1210}.get(value, C0603)
    shown = value.replace("u", "uF").replace("n", "nF").replace("p", "pF") if "/" not in value else value.replace("u", "uF ")
    add(ref, "Device:C", shown, fp, {"1": a, "2": b}, sheet, LCSC_C.get(value, ""), dnp)


def TPt(ref, net, sheet):
    add(ref, "Connector:TestPoint", net, TP, {"1": net}, sheet)


# ======================================= sheet: power =========================================================
S = "power"
add("J3", "Connector_Generic:Conn_01x02", "12V IN (KK254)", "Connector_Molex:Molex_KK-254_AE-6410-02A_1x02_P2.54mm_Vertical",
    {"1": "VIN_12V", "2": "GND"}, S, "C293316", note="Molex 22-27-2021; pin 1 = +12 V. Inline 2 A fuse in the harness.")
add("D1", "Device:D_Schottky", "SS56", SMA, {"1": "VIN_PROT", "2": "VIN_12V"}, S, "C65009", note="reverse polarity")
add("D2", "Device:D_Zener", "SMCJ24A", SMC, {"1": "VIN_PROT", "2": "GND"}, S, "C151903", note="unidirectional TVS, VC 38.9 V")
add("C1", "Device:C_Polarized", "47uF 50V", "Capacitor_SMD:CP_Elec_6.3x7.7", {"1": "VIN_PROT", "2": "GND"}, S, LCSC_C["47u/50V"])
C("C2", "10u/50V", "VIN_PROT", "GND", S)
C("C3", "100n", "VIN_PROT", "GND", S)
# LMR16006X (DDC): 1 CB, 2 GND, 3 FB, 4 SHDN, 5 VIN, 6 SW  [S8 pin table]
add("U3", "lcd_adapter:LMR16006X", "LMR16006XDDCR", "Package_TO_SOT_SMD:TSOT-23-6",
    {"1": "BUCK_CB", "2": "GND", "3": "BUCK_FB", "4": "BUCK_EN", "5": "VIN_PROT", "6": "BUCK_SW"}, S, "C87080")
R("R1", "100k", "VIN_PROT", "BUCK_EN", S)
C("C4", "100n", "BUCK_CB", "BUCK_SW", S)
add("L2", "Device:L", "22uH", "lcd_adapter:L_Sunlord_SWPA6045S", {"1": "BUCK_SW", "2": "3V3_BUCK"}, S, "C83454")
add("D3", "Device:D_Schottky", "SS56", SMA, {"1": "BUCK_SW", "2": "GND"}, S, "C65009", note="buck catch diode")
R("R2", "33.2k", "3V3_BUCK", "BUCK_FB", S)
R("R3", "10k", "BUCK_FB", "GND", S)
C("C5", "10u/25V", "3V3_BUCK", "GND", S)
C("C6", "10u/25V", "3V3_BUCK", "GND", S)
# TPS22918 (DBV): 1 VIN, 2 GND, 3 ON, 4 CT, 5 QOD, 6 VOUT  [S9 pin table]
add("U4", "lcd_adapter:TPS22918", "TPS22918DBVR", "Package_TO_SOT_SMD:SOT-23-6",
    {"1": "3V3_BUCK", "2": "GND", "3": "PANEL_PWR_EN", "4": "LS_CT", "5": "LS_QOD", "6": "LCD_VDD"}, S, "C131941")
C("C7", "1u", "3V3_BUCK", "GND", S)
C("C8", "1.5n", "LS_CT", "GND", S)
R("R4", "47R", "LS_QOD", "LCD_VDD", S)         # QOD: 47 ohm tolerates ~155 uF of panel capacitance (sim_power_sequence.py)
C("C9", "10u/25V", "LCD_VDD", "GND", S)
C("C10", "100n", "LCD_VDD", "GND", S)
R("R5", "100k", "PANEL_PWR_EN", "GND", S)
for ref, net in (("TP1", "VIN_PROT"), ("TP2", "3V3_BUCK"), ("TP3", "LCD_VDD"), ("TP4", "GND"), ("TP5", "GND"),
                 ("TP6", "PANEL_PWR_EN")):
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
add("J1", "Connector_Generic_MountingPin:Conn_01x40_MountingPin", "DISCO U33 (40P 0.5mm)",
    "lcd_adapter:JUSHUO_AFC01-S40FCA-00_1x40-1MP_P0.50mm_Horizontal", j1, S, "C262674",
    note="pin n = Discovery U33 pin n; receives the 40-way flex tail")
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
add("U1", "lcd_adapter:SN65LVDS93A", "SN65LVDS93ADGGR", "Package_SO:TSSOP-56_6.1x14mm_P0.5mm", u1, S, "C131728",
    note="alt SN75LVDS83BDGGR C35164 (same pinout, -10..70 C)")
R("R6", "10k", "DISCO_3V3", "SER_CLKSEL", S)
R("R7", "10k", "LCD_VDD", "SER_SHTDN", S)
C("C11", "220n", "SER_SHTDN", "GND", S)
C("C12", "100n", "DISCO_3V3", "GND", S)   # IOVCC pin 1
C("C13", "100n", "DISCO_3V3", "GND", S)   # IOVCC pin 26
C("C14", "100n", "DISCO_3V3", "GND", S)   # VCC pin 9
C("C15", "10n", "DISCO_3V3", "GND", S)
C("C16", "100n", "DISCO_3V3", "GND", S)   # PLLVCC pin 34
C("C17", "10n", "DISCO_3V3", "GND", S)
C("C18", "100n", "DISCO_3V3", "GND", S)   # LVDSVCC pin 44
C("C19", "10n", "DISCO_3V3", "GND", S)
C("C20", "10u/25V", "DISCO_3V3", "GND", S)
R("R8", "100k", "RST_IN", "GND", S)
R("R9", "100k", "DISCO_3V3", "BL_PWM_N", S)
R("R10", "10k", "DISCO_3V3", "BL_FAULT_N", S)
R("R11", "100R", "LCD_CLK", "CLK_RC", S)     # AC termination of LCD_CLK at the receiver: sim_rgb_link.py shows it removes
C("C21", "22p", "CLK_RC", "GND", S)          # false clock edges on long flex; harmless on a short one
for ref, net in (("TP7", "DISCO_3V3"), ("TP8", "LCD_CLK"), ("TP9", "SER_SHTDN"), ("TP10", "GND")):
    TPt(ref, net, S)

# ======================================= sheet: panel =========================================================
S = "panel"
j2 = {str(p): "LCD_VDD" for p in (3, 6, 16, 37, 44, 54, 57)}
j2.update({str(p): "GND" for p in (1, 4, 7, 15, 17, 20, 23, 26, 29, 32, 33, 39, 43, 45, 53, 59)})
j2.update({str(p): None for p in (2, 5, 9, 10, 11, 12, 13, 14, 41, 50, 56, 58, 60)})
j2.update({"8": "PANEL_FAIL_DET", "18": "LVDS_Y3_P", "19": "LVDS_Y3_N", "21": "LVDS_CLK_P", "22": "LVDS_CLK_N",
           "24": "LVDS_Y2_P", "25": "LVDS_Y2_N", "27": "LVDS_Y1_P", "28": "LVDS_Y1_N", "30": "LVDS_Y0_P",
           "31": "LVDS_Y0_N", "34": "PANEL_RESET", "35": "PANEL_STBYB", "36": "PANEL_RL", "38": "PANEL_TB",
           "40": "PANEL_NTC1", "42": "PANEL_NTC2", "46": "LED_K1", "47": "LED_K2", "48": "LED_K3", "49": "LED_K4",
           "51": "VBOOST", "52": "VBOOST", "55": "PANEL_SELB", "MP": "GND"})
assert len(j2) == 61, len(j2)
add("J2", "Connector_Generic_MountingPin:Conn_01x60_MountingPin", "ET088BA01-GL (60P 0.5mm)",
    "lcd_adapter:JUSHUO_AFC01-S60FCA-00_1x60-1MP_P0.50mm_Horizontal", j2, S, "C262678",
    note="pin n = panel CN1 pin n (S1 p8-9)")
# SN74LVC2G34 (DBV): 1 1A, 2 GND, 3 2A, 4 2Y, 5 VCC, 6 1Y  [SCES359K]
add("U5", "lcd_adapter:74LVC2G34", "SN74LVC2G34DBVR", "Package_TO_SOT_SMD:SOT-23-6",
    {"1": "RST_IN", "2": "GND", "3": "DISP_IN", "4": "PANEL_STBYB", "5": "LCD_VDD", "6": "PANEL_RESET"}, S, "C347589",
    note="Ioff buffer on the switched panel rail")
C("C22", "100n", "LCD_VDD", "GND", S)
R("R12", "10k", "LCD_VDD", "PANEL_RL", S)
add("JP2", "Connector_Generic:Conn_01x02", "RL (shunt = low)", HDR2, {"1": "PANEL_RL", "2": "GND"}, S, "C492401")
R("R13", "10k", "LCD_VDD", "PANEL_TB", S)
add("JP3", "Connector_Generic:Conn_01x02", "TB (shunt = low)", HDR2, {"1": "PANEL_TB", "2": "GND"}, S, "C492401")
R("R14", "10k", "LCD_VDD", "PANEL_SELB", S)
for i, pair in enumerate(("Y0", "Y1", "Y2", "Y3", "CLK")):   # DNP: only if the panel has no internal 100 ohm
    R(f"R{15 + i}", "100R", f"LVDS_{pair}_P", f"LVDS_{pair}_N", S, dnp=True)
C("C23", "10u/25V", "LCD_VDD", "GND", S)
C("C24", "100n", "LCD_VDD", "GND", S)
for ref, net in (("TP11", "PANEL_RESET"), ("TP12", "PANEL_STBYB"), ("TP13", "PANEL_FAIL_DET"), ("TP14", "PANEL_NTC1"),
                 ("TP15", "PANEL_NTC2")):
    TPt(ref, net, S)

# ======================================= sheet: backlight =====================================================
S = "backlight"
add("JP1", "Connector_Generic:Conn_01x02", "BL power (fit shunt)", HDR2, {"1": "VIN_PROT", "2": "VIN_BL"}, S, "C492401",
    note="staged bring-up: leave open for the first power-up")
# TPS61194 (PWP): 1 VIN, 2 LDO, 3 FSET, 4 VDDIO/EN, 5 FAULT, 6 SYNC, 7 PWM, 8 NC, 9 GND, 10 ISET, 11 GND,
# 12 OUT4, 13 OUT3, 14 OUT2, 15 OUT1, 16 FB, 17 PGND, 18 SW, 19 NC, 20 VIN, 21 thermal pad  [S7 table 5-1]
add("U2", "lcd_adapter:TPS61194", "TPS61194PWPR", "Package_SO:HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_ThermalVias",
    {"1": "VIN_BL", "2": "BL_LDO", "3": "BL_FSET", "4": "LCD_VDD", "5": "BL_FAULT_N", "6": "LCD_VDD", "7": "BL_PWM",
     "8": None, "9": "GND", "10": "BL_ISET", "11": "GND", "12": "LED_K4", "13": "LED_K3", "14": "LED_K2",
     "15": "LED_K1", "16": "BL_FB", "17": "GND", "18": "BL_SW", "19": None, "20": "VIN_BL", "21": "GND"}, S, "C2678565",
    note="alt TPS61194PWPRQ1 C485994")
C("C25", "10u/50V", "VIN_BL", "GND", S)
C("C26", "10u/50V", "VIN_BL", "GND", S)
C("C27", "10u/50V", "VIN_BL", "GND", S)
C("C28", "100n", "VIN_BL", "GND", S)
add("L1", "Device:L", "4.7uH", "lcd_adapter:L_Sunlord_SWPA6045S", {"1": "VIN_BL", "2": "BL_SW"}, S, "C78804")
add("D4", "Device:D_Schottky", "SS56", SMA, {"1": "VBOOST", "2": "BL_SW"}, S, "C65009", note="boost diode")
C("C29", "10u/50V", "VBOOST", "GND", S)
C("C30", "10u/50V", "VBOOST", "GND", S)
C("C31", "10u/50V", "VBOOST", "GND", S)
R("R20", "604k", "VBOOST", "BL_FB", S)
C("C32", "4.7p", "VBOOST", "BL_FB", S)
R("R21", "130k", "BL_FB", "GND", S)
R("R22", "32.4k", "BL_ISET", "GND", S)
R("R23", "24.9k", "BL_FSET", "GND", S)
C("C33", "1u", "BL_LDO", "GND", S)
add("Q1", "Transistor_FET:2N7002", "2N7002", "Package_TO_SOT_SMD:SOT-23", {"1": "BL_PWM_N", "2": "GND", "3": "BL_PWM"}, S,
    "C8545", note="inverts PD12: PD12 high (or MCU in reset) = backlight off")
R("R24", "10k", "LCD_VDD", "BL_PWM", S)
for ref, net in (("TP16", "VIN_BL"), ("TP17", "VBOOST"), ("TP18", "BL_PWM"), ("TP19", "BL_FAULT_N"), ("TP20", "GND")):
    TPt(ref, net, S)

# power flags: nets whose only source is a passive pin (connector, inductor, jumper)
PWR_FLAGS = {"power": ["VIN_PROT", "GND", "3V3_BUCK"], "video": ["DISCO_3V3"], "backlight": ["VIN_BL"]}

SHEETS = [("power", "Power input, 3.3 V and panel switch"), ("video", "Discovery interface and LVDS serializer"),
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

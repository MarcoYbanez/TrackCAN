"""TCAN-35 Dash carrier shield for the STM32H745I-DISCO: the single source of truth for parts and connections.

Arduino Uno V3 shield that plugs into the Discovery's Arduino connectors (CN2/CN3/CN6/CN7, on the Discovery's BOTTOM side,
UM2488 Rev 10 figure 5). It connects to the Discovery through those headers ONLY at 3V3 (CN3 pin 4), GND and D5/D6:
  * the Discovery is powered with 5 V through a USB cable into its USB PWR connector CN15 (JP8 = USBPWR), a documented
    5 V input (UM2488 6.4). Car 12 V never touches the Discovery's own VIN (7-12 V only; a running car is 13.8-14.5 V).
  * RPM and speed come in through two H11L1 Schmitt optocouplers to D5 (PA8, TIM1_CH1) and D6 (PE6, TIM15_CH2) (UM2488 table 8).
  * CAN H/L go to a 3-pin header that is wired to the Discovery's own CAN connector (its transceivers U21/U22 are on board).
  * The LCD adapter's 12 V comes from here too (J3, separately fused), so the dash + LCD need one trunk tap.
"""

KK2 = "Connector_Molex:Molex_KK-254_AE-6410-02A_1x02_P2.54mm_Vertical"
KK3 = "Connector_Molex:Molex_KK-254_AE-6410-03A_1x03_P2.54mm_Vertical"
KK4 = "Connector_Molex:Molex_KK-254_AE-6410-04A_1x04_P2.54mm_Vertical"
HDR2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
HDR3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
RES = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
SCH = "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"
ZEN = "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"
TVS = "Diode_THT:D_DO-201AD_P15.24mm_Horizontal"
CDISC = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
CP100 = "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm"
CP10 = "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm"
TO220 = "Package_TO_SOT_THT:TO-220-3_Vertical"
FUSEH = "Fuse:Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open"
OKI = "Converter_DCDC:Converter_DCDC_Murata_OKI-78SR_Vertical"
DIP6 = "Package_DIP:DIP-6_W7.62mm"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
USBA = "Connector_USB:USB_A_Molex_105057_Vertical"
LED = "LED_THT:LED_D3.0mm"
ARD = "Module:Arduino_UNO_R3_WithMountingHoles"
TO92 = "Package_TO_SOT_THT:TO-92_Inline"
TP = "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm"

parts = []


def add(ref, sym, value, fp, pins, sheet, mpn="", own="", dnp=False, note="", lcsc=""):
    parts.append(dict(ref=ref, sym=sym, value=value, fp=fp, pins=pins, sheet=sheet, mpn=mpn, own=own, dnp=dnp, note=note, lcsc=lcsc))


def R(ref, value, a, b, sheet, note="", own="have", mpn=""):
    add(ref, "Device:R", value, RES, {"1": a, "2": b}, sheet, mpn or f"1/4 W metal film {value}", own, False, note)


def C(ref, value, a, b, sheet, own="have"):
    add(ref, "Device:C", value, CDISC, {"1": a, "2": b}, sheet, f"{value} 50 V disc/ceramic", own)


def D(ref, value, k, a, sheet, mpn="1N5819", own="have", fp=SCH, sym="Device:D_Schottky", note=""):
    add(ref, sym, value, fp, {"1": k, "2": a}, sheet, mpn, own, False, note)


# ======================================= sheet: power =========================================================
S = "power"
add("J1", "Connector_Generic:Conn_01x04", "12V_CAN", KK4, {"1": "VBAT_RAW", "2": "GND", "3": "CANH", "4": "CANL"}, S,
    "Molex 22-27-2041", "buy", note="trunk tap, same pin order as every TrackCAN node: 1 = 12 V, 2 = GND, 3 = CAN H, 4 = CAN L")
add("F1", "Device:Fuse", "1 A slow-blow 5x20", FUSEH, {"1": "VBAT_RAW", "2": "VIN_F"}, S,
    "Schurter 0031.8201 holder + 1 A T 5x20 fuse (e.g. Schurter 0034.3117)", "buy", note="Discovery branch: about 0.25 A at 12 V; the fan branch (F3, TCAN-38) is also fed through F1, so F1 carries up to about 0.36 A")
add("Q1", "Transistor_FET:Q_PMOS_GDS", "FQP47P06", TO220, {"1": "GATE", "2": "VIN_F", "3": "+12V"}, S, "onsemi FQP47P06", "have",
    note="reverse polarity (as the Datalogger and Ethanol carrier)")
R("R1", "10k", "GATE", "GND", S)
D("D2", "1N5245B 15V", "+12V", "GATE", S, mpn="1N5245B", fp=ZEN, sym="Device:D_Zener")
D("D3", "1.5KE24A TVS", "+12V", "GND", S, mpn="Littelfuse 1.5KE24A", own="buy", fp=TVS, sym="Device:D_Zener")
add("C1", "Device:C_Polarized", "100uF 50V", CP100, {"1": "+12V", "2": "GND"}, S, "Rubycon 50YXJ100MTA8X11.5 (DigiKey 1189-50YXJ100MTA8X11.5CT-ND, 8 x 11.5 mm)", "have",
    note="owned since the 2026-11 DigiKey order (10 pcs); TCAN-38 moved it from the buy list")
C("C2", "100nF", "+12V", "GND", S)
add("U1", "Converter_DCDC:OKI-78SR-5_1.5-W36-C", "OKI-78SR-5/1.5-W36-C", OKI, {"1": "+12V", "2": "GND", "3": "+5V"}, S,
    "Murata OKI-78SR-5/1.5-W36-C", "have", note="5 V 1.5 A for the Discovery (USB limit 500 mA per UM2488 6.4)")
add("C3", "Device:C_Polarized", "10uF 50V", CP10, {"1": "+5V", "2": "GND"}, S, "Rubycon 50YXM10MEFRTA5X11 (DigiKey 1189-50YXM10MEFRTA5X11CT-ND, 5 x 11 mm)", "have",
    note="owned (10 pcs); a 50 V part where 25 V was asked; TCAN-38 moved it from the buy list")
C("C4", "100nF", "+5V", "GND", S)
add("J4", "Connector:USB_A", "5V to DISCO CN15", USBA, {"1": "+5V", "2": None, "3": None, "4": "GND", "SH": "GND"}, S,
    "Molex 105057-0001 (USB-A receptacle, vertical, through-hole)", "buy",
    note="short USB-A to Micro-B cable into the Discovery's USB PWR connector CN15, jumper JP8 on USBPWR. Data pins not connected")
add("LED1", "Device:LED", "5V", LED, {"1": "GND", "2": "LED_A"}, S, "3 mm LED", "buy")
R("R2", "1k", "+5V", "LED_A", S)
add("F2", "Device:Fuse", "2 A slow-blow 5x20", FUSEH, {"1": "VBAT_RAW", "2": "LCD_12V"}, S,
    "Schurter 0031.8201 holder + 2 A T 5x20 fuse (e.g. Schurter 0034.3120)", "buy",
    note="LCD adapter branch: 0.69 A at 12 V, 0.92 A at 9 V (LCD adapter design notes); replaces the LCD's inline harness fuse")
add("J3", "Connector_Generic:Conn_01x02", "LCD 12V OUT", KK2, {"1": "LCD_12V", "2": "GND"}, S, "Molex 22-27-2021", "buy",
    note="to the LCD adapter's J3 (KK254 2-pin, pin 1 = +12 V); the adapter has its own reverse diode and TVS")

# ======================================= sheet: io (Discovery headers, CAN, RPM/speed) =========================
S = "io"
ard = {str(n): None for n in range(1, 33)}
ard.update({"4": "+3V3", "6": "GND", "7": "GND", "29": "GND", "20": "RPM_OUT", "21": "SPEED_OUT",
            # TCAN-38 fan: D3 = PA6 (TIM13_CH1 AF9), D10 = PB4 (TIM3_CH1 AF2), A0 = PC0, A1 = PF8 (all DS12923 Rev 3 pin tables)
            "18": "PWM_DRV", "25": "TACH_PIN", "9": "NTC_IN_ADC", "10": "NTC_LCD_ADC"})
add("A1", "MCU_Module:Arduino_UNO_R3", "DISCO Arduino headers", ARD, ard, S,
    "Sullins PRPC040SAAN-RC 1x40 male header (DigiKey S1011EC-40-ND, owned x10): snap to 1x8 + 1x6 + 1x10 + 1x8, 2.54 mm", "have",
    note="used: 3V3 (CN3 pin 4), GND, D5 (PA8 TIM1_CH1), D6 (PE6 TIM15_CH2), and for the fan (TCAN-38) D3 (PA6) PWM, D10 (PB4) tach, A0 (PC0) inlet NTC, A1 (PF8) LCD NTC; 5V and VIN are deliberately NOT connected")
add("J5", "Connector_Generic:Conn_01x03", "CAN to DISCO", HDR3, {"1": "CANH", "2": "GND", "3": "CANL"}, S, "2.54 mm 1x3 header", "have",
    note="wire to the Discovery's own CAN connector (FDCAN1, see the TCAN-6 journal): H, GND, L")
add("JP1", "Connector_Generic:Conn_01x02", "CAN_TERM", HDR2, {"1": "CANH", "2": "CAN_TERM"}, S, "2.54 mm 1x2 header + shunt", "have",
    note="fit only if the dash is at a physical end of the bus (and the Discovery does not terminate it already)")
R("R3", "120", "CAN_TERM", "CANL", S)
add("D4", "trackcan:PESD1CAN", "PESD1CAN", SOT23, {"1": "CANH", "2": "CANL", "3": "GND"}, S, "Nexperia PESD1CAN,215 (SOT-23)", "jlc",
    note="the only SMD part: placed by JLCPCB assembly, LCSC C15771 (extended library, 2249 in stock, JLC API 2026-12-17); no hand soldering", lcsc="C15771")
add("J6", "Connector_Generic:Conn_01x03", "RPM SPEED GND", KK3, {"1": "RPM_IN", "2": "SPEED_IN", "3": "GND"}, S, "Molex 22-23-2031 (DigiKey WM4201-ND)", "buy",
    note="tach and vehicle-speed signals from the car, referenced to car ground. TCAN-61: 22-23-2031 (friction lock, body 8.18 mm) replaces 22-27-2031 (0 DigiKey stock, body 11.70 mm); same 2.54 mm pitch, 1.02 mm hole, mates the same 22-01-3037 housing")
for ref, rin, dz, rpu, cap, sig in (("U2", "R4", "D5", "R5", "C5", "RPM"), ("U3", "R6", "D6", "R7", "C6", "SPEED")):
    R(rin, "1.82k", f"{sig}_IN", f"{sig}_A", S, own="buy", mpn="Yageo MFR-25FRF52-1K82 (1/4 W 1 % metal film 1.82k, DigiKey 13-MFR-25FRF52-1K82CT-ND)",
      note="LED current 2.09 mA at 5 V, 5.9 mA at 12 V, 7.3 mA at 14.5 V (VF 1.2 V; worst case 1.90 mA at 5 V, 7.5 mA at 14.5 V) vs H11L1M turn-on 1.6 mA max at VCC 5 V, continuous IF max 30 mA (onsemi datasheet; see verify_independent.py). 1.82k is NOT on any of your DigiKey invoices (audit B1): buy it. TCAN-61: 1.8k (out of stock) replaced by 1.82k")
    D(dz, "1N5819", f"{sig}_A", "GND", S, note="reverse protection across the LED (H11L1 LED reverse voltage max 6 V)")
    add(ref, "Isolator:H11L1", "H11L1", DIP6, {"1": f"{sig}_A", "2": "GND", "3": None, "4": f"{sig}_OUT", "5": "GND", "6": "+3V3"}, S,
        "onsemi H11L1M (you have 4)", "have", note="Schmitt-trigger output, open collector, LOW while the input LED is on")
    R(rpu, "4.7k", f"{sig}_OUT", "+3V3", S)
    C(cap, "100nF", "+3V3", "GND", S)

# ======================================= sheet: fan (TCAN-38) ==================================================
S = "fan"
add("F3", "Device:Fuse", "0.315 A slow-blow 5x20", FUSEH, {"1": "+12V", "2": "FAN_IN"}, S,
    "Schurter 0031.8201 holder + Schurter 0034.3112 plain cartridge (0.315 A T, FST 5x20; NOT the .PT pigtail version)", "buy",
    note="own current limit for the fan branch, after Q1 and D3 (reverse and surge protected), separate from F2 and below F1; 0.315 A so a regulator short (1.6 A min) is 5 x In and clears in 3 s or less (Schurter FST 5x20 pre-arcing table)")
add("U4", "trackcan:LM2940T-12", "LM2940T-12.0", TO220, {"1": "FAN_IN", "2": "GND", "3": "FAN_12V"}, S,
    "TI LM2940T-12.0/NOPB (TO-220, LM2940-N, -40 to 125 C)", "buy",
    note="needs the Aavid 576802B00000G clip-on heat sink (27.3 C/W) on its body, see design notes 4.1; 12 V low-dropout regulator: 11.4-12.6 V out over temperature, 60 V / 100 ms line transient, short-circuit current at least 1.6 A (TI SNVS769J)")
add("C7", "Device:C", "1uF 50V X7R", CDISC, {"1": "FAN_IN", "2": "GND"}, S, "TDK FK16X7R1H105K (DigiKey 445-8356-ND)", "have",
    note="LM2940 input capacitor (datasheet: 0.47 uF if far from the supply filter)")
add("C8", "Device:C_Polarized", "47uF 50V", CP100, {"1": "FAN_12V", "2": "GND"}, S, "Nichicon UPV1H470MGD1TA (DigiKey 493-UPV1H470MGD1TACT-ND)", "have",
    note="LM2940 output capacitor: at least 22 uF, ESR 0.1-1 ohm at light load (TI SNVS769J fig. 27); close to U4")
C("C9", "100nF", "FAN_12V", "GND", S)
add("J7", "Connector_Generic:Conn_01x04", "FAN", KK4, {"1": "FAN_12V", "2": "GND", "3": "TACH_F", "4": "PWM_FAN"}, S,
    "Molex 22-23-2041 (KK 254, 4 circuits, friction lock, vertical)", "buy",
    note="1 red +12 V, 2 black GND, 3 yellow tach, 4 blue PWM (Same Sky CFM-60BG68 p5); mates Molex 22-01-3047")
add("Q2", "trackcan:2N3904", "2N3904", TO92, {"1": "GND", "2": "PWM_B", "3": "PWM_C"}, S, "onsemi 2N3904BU (TO-92)", "buy",
    note="open-collector PWM stage: MCU high = fan PWM line low (firmware inverts the timer output)")
R("R10", "4.7k", "PWM_DRV", "PWM_B", S, note="base drive about 0.5 mA from the 3.3 V pin")
R("R11", "100k", "PWM_B", "GND", S, note="holds Q2 off while PA6 is high-Z in reset: line pulled high")
R("R8", "4.7k", "+5V", "PWM_C", S, note="PWM line pull-up to the shield 5 V (fan VIH 2.5-6 V): the safe default level when the MCU does not drive")
R("R9", "120", "PWM_C", "PWM_FAN", S, note="series damping, the spec's about 100 ohm (120 ohm is the value you own)")
R("R12", "4.7k", "+3V3", "TACH_F", S, note="tach pull-up to 3.3 V: 0.70 mA, spec limit 5 mA")
R("R13", "4.7k", "TACH_F", "TACH_PIN", S, note="series: limits fault current into the zener and the pin")
add("C10", "Device:C", "10nF", CDISC, {"1": "TACH_PIN", "2": "GND"}, S, "Kyocera AVX SR075C103KAR (DigiKey 478-7658-ND)", "have",
    note="tach filter, corner about 1.7 kHz with R13 + R12")
D("D7", "1N5231B 5.1V", "TACH_PIN", "GND", S, mpn="onsemi 1N5231B (DO-35)", own="buy", fp=ZEN, sym="Device:D_Zener",
  note="clamps a harness short to 12-14.5 V at 5.36 V max: PB4 FT limit is VDD+4 V up to 6 V (DS12923 table 10)")
for n, (ra, rs, cap, j, sig, lab) in enumerate((("R14", "R15", "C11", "J8", "NTC_IN", "inlet NTC"), ("R16", "R17", "C12", "J9", "NTC_LCD", "LCD panel NTC"))):
    R(ra, "10k", "+3V3", f"{sig}_A", S, note=f"{lab} divider pull-up (10k NTC: sense current 0.17 mA max)")
    R(rs, "47k", f"{sig}_A", f"{sig}_ADC", S, note="series: limits a mis-mated 12-14.8 V lead (J3 is also a 2-pin KK) to 0.3 mA into the ADC pin")
    C(cap, "100nF", f"{sig}_ADC", "GND", S)
    add(j, "Connector_Generic:Conn_01x02", lab.upper(), KK2, {"1": f"{sig}_A", "2": "GND"}, S, "Molex 22-27-2021", "buy",
        note=("remote 10k NTC (Vishay NTCLE100E3103JB0) at the fan inlet" if sig == "NTC_IN" else
              "two wires from the LCD adapter's TP14/TP15 (panel CN1 pins 40/42 NTC): needs a new 2-wire lead, OPEN"))
for n, (ref, net, lab) in enumerate((("TP1", "FAN_12V", "fan rail"), ("TP2", "GND", "GND"), ("TP3", "PWM_FAN", "PWM at the fan pin"),
                                     ("TP4", "TACH_F", "tach at the connector"))):
    add(ref, "Connector:TestPoint", lab, TP, {"1": net}, S, "", "", False, f"test point: {lab}")

PWR_FLAGS = {"power": ["+12V", "GND"]}   # +12V and GND come in through J1/F1/Q1; +5V (U1) and +3V3 (Discovery) are driven
SHEETS = [("power", "12 V input, fuses, protection, 5 V to the Discovery, 12 V to the LCD adapter"),
          ("io", "Discovery Arduino headers, CAN pass-through, RPM and speed inputs"),
          ("fan", "Exhaust fan: fused 12 V regulator, PWM and tach interface, inlet and LCD NTC inputs")]

if __name__ == "__main__":
    refs = [p["ref"] for p in parts]
    assert len(refs) == len(set(refs)), "duplicate reference"
    nets = {}
    for p in parts:
        for pin, net in p["pins"].items():
            if net:
                nets.setdefault(net, []).append(f'{p["ref"]}.{pin}')
    print(len(parts), "parts,", len(nets), "nets")
    print("single-pin nets:", {n: v for n, v in nets.items() if len(v) < 2})

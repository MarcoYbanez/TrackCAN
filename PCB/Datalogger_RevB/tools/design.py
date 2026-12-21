"""TCAN-36 Datalogger carrier Rev B: the single source of truth for parts and connections.

Rev B = the v1 board (PCB/Datalogger, TCAN-26/27, every v1 net kept with the same name and the same references) plus:
  1. F1, a 1 A slow-blow 5x20 fuse between J1 pin 1 and the reverse-polarity FET Q1 (J1 -> F1 -> Q1 -> TVS);
  2. 12 dash-lamp inputs through twelve LTV-814 / EL814 AC-input optocouplers (the quad LTV-844 was out of stock), each with a jumper that
     selects whether the lamp wire is switched to 12 V (high side) or to ground (low side);
  3. MCP3208 channels 5-8 brought out with the same divider, filter and clamp as channels 1-4 (J4);
  4. D8 PESD1CAN ESD clamp on CAN H/L (the owner has 10; same part as the Ethanol carrier).
gen_schematic.py turns this into the KiCad schematic; gen_pcb.py builds the board from the schematic's netlist.
"""

# ---- footprints (KiCad stock, plus the Teensy socket footprint from the v1 project) ------------------------------
RES = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"       # 1/4 W metal film (as v1)
SCH = "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"                            # 1N5819
ZEN = "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"                             # 1N5245B
TVS = "Diode_THT:D_DO-201AD_P15.24mm_Horizontal"                               # 1.5KE24A
CDISC = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
CP100 = "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm"
CP10 = "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm"
KK4 = "Connector_Molex:Molex_KK-254_AE-6410-04A_1x04_P2.54mm_Vertical"
KK6 = "Connector_Molex:Molex_KK-254_AE-6410-06A_1x06_P2.54mm_Vertical"
HDR2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
HDR3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
TO220 = "Package_TO_SOT_THT:TO-220-3_Vertical"
FUSEH = "Fuse:Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open"
OKI = "Converter_DCDC:Converter_DCDC_Murata_OKI-78SR_Vertical"
DIP8 = "Package_DIP:DIP-8_W7.62mm"
DIP16 = "Package_DIP:DIP-16_W7.62mm"
SIP7 = "Resistor_THT:R_Array_SIP7"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
TEENSY = "Teensy41:Teensy_4.1_Sockets_2x24_P2.54mm_W15.24mm"
TP = "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm"
SOCK = "Connector_PinSocket_2.54mm:PinSocket_1x%02d_P2.54mm_Vertical"          # female headers for the GNSS/IMU modules (TCAN-45)

parts = []


def add(ref, sym, value, fp, pins, sheet, mpn="", own="", dnp=False, note="", lcsc=""):
    """own: 'have' (in the owner's DigiKey invoices / v1 stock), 'buy', 'jlc' (SMD placed by JLC assembly, needs lcsc) or '' (nothing to buy)."""
    parts.append(dict(ref=ref, sym=sym, value=value, fp=fp, pins=pins, sheet=sheet, mpn=mpn, own=own, dnp=dnp, note=note, lcsc=lcsc))


def R(ref, value, a, b, sheet, note="", own="have", mpn=None):
    add(ref, "Device:R", value, RES, {"1": a, "2": b}, sheet,
        mpn or f"1/4 W metal film {value}", own, False, note)


def C(ref, value, a, b, sheet, fp=CDISC, mpn="", own="have", note=""):
    add(ref, "Device:C", value, fp, {"1": a, "2": b}, sheet, mpn or f"{value} 50 V disc/ceramic", own, False, note)


def D(ref, value, k, a, sheet, mpn="1N5819", own="have", fp=SCH, sym="Device:D_Schottky", note=""):
    add(ref, sym, value, fp, {"1": k, "2": a}, sheet, mpn, own, False, note)       # KiCad: pin 1 = cathode, pin 2 = anode


def TPt(ref, net, sheet):
    add(ref, "Connector:TestPoint", net, TP, {"1": net}, sheet)


# ======================================= sheet: power (v1 + F1) ===============================================
S = "power"
add("J1", "Connector_Generic:Conn_01x04", "12V_CAN", KK4, {"1": "VBAT_RAW", "2": "GND", "3": "CANH", "4": "CANL"}, S,
    "Molex 22-27-2041", "buy", note="same as v1 and the Ethanol carrier: 1 = 12 V, 2 = GND, 3 = CAN H, 4 = CAN L")
add("F1", "Device:Fuse", "1 A slow-blow 5x20", FUSEH, {"1": "VBAT_RAW", "2": "VIN_F"}, S,
    "Schurter 0031.8201 holder + 1 A T 5x20 fuse (e.g. Schurter 0034.3117)", "buy",
    note="NEW in Rev B: right at J1, so no unfused 12 V copper crosses the board. Same holder and fuse as the Ethanol carrier F1")
add("Q1", "Transistor_FET:Q_PMOS_GDS", "FQP47P06", TO220, {"1": "GATE", "2": "VIN_F", "3": "+12V"}, S, "onsemi FQP47P06", "have",
    note="reverse polarity: drain at the input, source at the load (as v1)")
R("R1", "10k", "GATE", "GND", S)
D("D2", "1N5245B 15V", "+12V", "GATE", S, mpn="1N5245B", fp=ZEN, sym="Device:D_Zener", note="gate-source clamp, cathode at the source (as v1)")
D("D3", "1.5KE24A TVS", "+12V", "GND", S, mpn="Littelfuse 1.5KE24A", own="buy", fp=TVS, sym="Device:D_Zener",
  note="after the FET (a unidirectional TVS before it would short a reversed battery); clamp current now passes F1")
add("C1", "Device:C_Polarized", "100uF 50V", CP100, {"1": "+12V", "2": "GND"}, S, "100 uF 50 V radial 8 mm", "have")
add("C2", "Device:C_Polarized", "10uF 50V", CP10, {"1": "+12V", "2": "GND"}, S, "10 uF 50 V radial 5 mm", "have")
C("C4", "100nF", "+12V", "GND", S)
add("U4", "Converter_DCDC:OKI-78SR-5_1.5-W36-C", "OKI-78SR-5/1.5-W36-C", OKI, {"1": "+12V", "2": "GND", "3": "VREG5"}, S,
    "Murata OKI-78SR-5/1.5-W36-C", "have")
add("C3", "Device:C_Polarized", "10uF 50V", CP10, {"1": "VREG5", "2": "GND"}, S, "10 uF 50 V radial 5 mm", "have")
D("D1", "1N5819", "+5V", "VREG5", S, note="regulator -> Teensy VIN (as v1)")
C("C7", "100nF", "VREG5", "GND", S, note="TCAN-36 audit B3: decouples the CAN transceiver supply (U3 pin 3), now on VREG5")
for ref, net in (("TP1", "+12V"), ("TP2", "+5V"), ("TP3", "GND")):
    TPt(ref, net, S)

# ======================================= sheet: mcu (Teensy, ADC, CAN, console) ===============================
S = "mcu"
OPT_PINS = ["28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "40"]     # Teensy pins 2..12 and 24
teensy = {str(n): None for n in range(1, 49)}
teensy.update({"5": "GPS_RST", "6": "GPS_TXO", "7": "GPS_TXD", "12": "IMU_INT1", "17": "GPS_PPS", "20": "IMU_CS"})   # TCAN-45: Teensy pins 22, 21, 20, 15, 40, 37
teensy.update({"1": "+5V", "2": "GND", "3": "+3V3", "15": "GND", "25": "GND", "18": "MISO", "19": "CS_ADC", "42": "MOSI",
               "43": "SCK", "46": "CAN_RX", "47": "CAN_TX", "26": "CON_RX", "27": "CON_TX"})
for i, pad in enumerate(OPT_PINS):
    teensy[pad] = f"OPT{i + 1}"
add("U1", "Teensy41:Teensy_4.1", "Teensy_4.1", TEENSY, teensy, S, "PJRC Teensy 4.1 + 2x Sullins 1x24 female headers", "have",
    note="lamp inputs OPT1-OPT11 = Teensy pins 2-12, OPT12 = pin 24 (all on the socket row next to the optocouplers)")
add("U2", "Analog_ADC:MCP3208", "MCP3208-CI/P", DIP16,
    {"1": "AIN1", "2": "AIN2", "3": "AIN3", "4": "AIN4", "5": "AIN5", "6": "AIN6", "7": "AIN7", "8": "AIN8", "9": "GND",
     "10": "CS_ADC", "11": "MOSI", "12": "MISO", "13": "SCK", "14": "GND", "15": "+3V3", "16": "+3V3"}, S, "Microchip MCP3208-CI/P", "have",
    note="Rev B: CH4-CH7 (pins 5-8) now AIN5-AIN8 instead of ground")
C("C5", "100nF", "+3V3", "GND", S)
C("C6", "1uF", "+3V3", "GND", S)
add("U3", "Interface_CAN_LIN:MCP2562-E-P", "MCP2562FD-E/P", DIP8,
    {"1": "CAN_TX", "2": "GND", "3": "VREG5", "4": "CAN_RX", "5": "+3V3", "6": "CANL", "7": "CANH", "8": "GND"}, S,
    "Microchip MCP2562FD-E/P", "buy",
    note="VDD (pin 3) on VREG5, the OKI output before D1 (audit B3: behind D1 it can fall to about 4.35 V, below the 4.5 V minimum). "
         "CAN has no power when only USB powers the board. Pins: 1 TXD, 2 VSS, 3 VDD, 4 RXD, 5 VIO, 6 CANL, 7 CANH, 8 STBY [verified DS20005284A p.4]")
C("C8", "100nF", "+3V3", "GND", S)
add("JP1", "Connector_Generic:Conn_01x02", "CAN_TERM", HDR2, {"1": "CANH", "2": "CAN_TERM"}, S, "2.54 mm 1x2 header + shunt", "have",
    note="fit the shunt only if this node is at an end of the bus")
R("R14", "120", "CAN_TERM", "CANL", S)
add("D8", "trackcan:PESD1CAN", "PESD1CAN", SOT23, {"1": "CANH", "2": "CANL", "3": "GND"}, S, "Nexperia PESD1CAN,215 (SOT-23)", "jlc",
    note="NEW in Rev B: CAN ESD clamp (pin 1/2 lines, pin 3 common). Only SMD part: placed by JLC assembly (LCSC C15771), owner decision 2026-12-19. "
         "Pinout not confirmed from a datasheet: diode-test the owned parts and check the rotation in JLC's preview", lcsc="C15771")
add("J3", "Connector_Generic:Conn_01x03", "CONSOLE", HDR3, {"1": "GND", "2": "CON_RX", "3": "CON_TX"}, S, "2.54 mm 1x3 header", "have",
    note="LPUART6 115200 baud, 3.3 V logic only")

# ======================================= sheet: analog (8 sensor channels) ====================================
S = "analog"
add("J2", "Connector_Generic:Conn_01x06", "SENSORS 1-4", KK6, {"1": "SEN1", "2": "SEN2", "3": "SEN3", "4": "SEN4", "5": "GND", "6": "GND"},
    S, "Molex 22-27-2061", "buy", note="as v1")
add("J4", "Connector_Generic:Conn_01x06", "SENSORS 5-8", KK6, {"1": "SEN5", "2": "SEN6", "3": "SEN7", "4": "SEN8", "5": "GND", "6": "GND"},
    S, "Molex 22-27-2061", "buy", note="NEW in Rev B: same pin order as J2")
#            ch: (2.2k, 470, 4.7k, 100n, clamp)   v1 refs for 1-4, new refs for 5-8
CH = {1: ("R2", "R6", "R10", "C9", "D4"), 2: ("R3", "R7", "R11", "C10", "D5"), 3: ("R4", "R8", "R12", "C11", "D6"),
      4: ("R5", "R9", "R13", "C12", "D7"), 5: ("R15", "R19", "R23", "C13", "D9"), 6: ("R16", "R20", "R24", "C14", "D10"),
      7: ("R17", "R21", "R25", "C15", "D11"), 8: ("R18", "R22", "R26", "C16", "D12")}
for n, (ra, rb, rc, c, d) in CH.items():
    R(ra, "2.2k", f"SEN{n}", f"SEN{n}_M", S)
    R(rb, "470", f"SEN{n}_M", f"AIN{n}", S)
    R(rc, "4.7k", f"AIN{n}", "GND", S, note="(2.2k + 470) / 4.7k: 5 V in -> 3.19 V at the ADC")
    C(c, "100nF", f"AIN{n}", "GND", S)
    D(d, "1N5819", "+3V3", f"AIN{n}", S, note="clamp: a sensor wire shorted to 12 V cannot push the ADC pin far above 3.3 V")

# ======================================= sheet: lamps (12 opto inputs) ========================================
S = "lamps"
add("J5", "Connector_Generic:Conn_01x06", "LAMPS 1-6", KK6, {str(i): f"LAMP{i}" for i in range(1, 7)}, S, "Molex 22-27-2061", "buy",
    note="one dash-lamp tap wire per pin; ground comes through J1")
add("J6", "Connector_Generic:Conn_01x06", "LAMPS 7-12", KK6, {str(i): f"LAMP{i + 6}" for i in range(1, 7)}, S, "Molex 22-27-2061", "buy")
for n in range(1, 13):
    add(f"U{4 + n}", "Isolator:LTV-814", "LTV-814", "Package_DIP:DIP-4_W7.62mm",
        {"1": f"LAMP{n}_R", "2": f"LAMP{n}_REF", "3": "GND", "4": f"OPT{n}"}, S,
        "Lite-On LTV-814 or Everlight EL814 (pin-compatible; EL814 = LCSC C71046)", "buy",
        note="AC-input single optocoupler (LTV-8x4 series): 1/2 = LED pair (either polarity), 3 = emitter, 4 = collector")
for n in range(1, 13):
    R(f"R{26 + n}", "3.3k", f"LAMP{n}", f"LAMP{n}_R", S, own="buy", mpn="1/4 W metal film 3.3k",
      note="LED current 2.4 mA at 9 V, 4 mA at 14.5 V (LTV-814/EL814 IF max 50-60 mA); 54 mW at 14.5 V")
    add(f"JP{n + 1}", "Connector_Generic:Conn_01x03", f"L{n} HI/LO", HDR3, {"1": "GND", "2": f"LAMP{n}_REF", "3": "+12V"}, S,
        "2.54 mm 1x3 header + shunt", "buy",
        note="shunt 1-2 (GND): lamp wire goes to +12 V when the lamp is on (high-side switched, e.g. turn signals, high beam). "
             "Shunt 2-3 (+12V): lamp wire is pulled to ground when on (low-side, e.g. check engine, oil, charge)")
add("RN1", "Device:R_Network06", "10k x6 bussed", SIP7, {"1": "+3V3", **{str(i + 2): f"OPT{i + 1}" for i in range(6)}}, S,
    "Bourns 4607X-101-103LF", "buy", note="pull-ups for OPT1-6: output reads LOW when the lamp is on")
add("RN2", "Device:R_Network06", "10k x6 bussed", SIP7, {"1": "+3V3", **{str(i + 2): f"OPT{i + 7}" for i in range(6)}}, S,
    "Bourns 4607X-101-103LF", "buy", note="pull-ups for OPT7-12")

# ======================================= sheet: modules (TCAN-45: GNSS and IMU plug in on female headers) ======
S = "modules"
add("J7", "Connector_Generic:Conn_01x07", "GPS-17285 top row", SOCK % 7,
    {"1": "GND", "2": "+5V", "3": None, "4": None, "5": "GPS_RXI", "6": "GPS_TXO", "7": None}, S,
    "Sullins PPPC071LFBN-RC 1x7 female header (DigiKey S7040-ND)", "buy",
    note="SparkFun GPS-17285 J1, pin 1 = GND ... pin 7 = SCL/SCK [Eagle brd]. 5V feeds the module's own 3.3 V LDO. Pin 3 (3V3, the LDO OUTPUT) and "
         "pins 4 and 7 (I2C/SPI, unused) stay open: never feed 3V3 and 5V together")
add("J8", "Connector_Generic:Conn_01x08", "GPS-17285 bottom row", SOCK % 8,
    {"1": "GPS_PPS", "2": "GPS_RST", "3": None, "4": None, "5": "GND", "6": None, "7": None, "8": None}, S,
    "Sullins PPPC081LFBN-RC 1x8 female header (DigiKey S7041-ND)", "buy",
    note="GPS-17285 bottom row by rising x: 1 PPS, 2 !RESET, 3 !SAFE, 4 INT, 5 GND, 6 3V3, 7 SDA/!CS, 8 SCL/SCK [Eagle brd]")
add("J9", "Connector_Generic:Conn_01x06", "SEN-19764 JP1", SOCK % 6,
    {"1": "IMU_MISO_M", "2": "IMU_CS_M", "3": "IMU_SCK_M", "4": "IMU_MOSI_M", "5": "IMU_3V3", "6": "GND"}, S,
    "Sullins PPPC061LFBN-RC 1x6 female header (DigiKey S7039-ND)", "buy",
    note="SparkFun SEN-19764 JP1 copper order: 1 POCI/SA0, 2 CS, 3 SCL(SCK), 4 SDA/PICO(MOSI), 5 3.3V, 6 GND [Eagle brd]. Silkscreen on the module "
         "labels pins 1 and 2 the other way round: meter them before the first power-up")
add("J10", "Connector_Generic:Conn_01x02", "SEN-19764 JP3 pins 1-2", SOCK % 2,
    {"1": None, "2": "IMU_INT1"}, S, "Sullins PPPC021LFBN-RC 1x2 female header (DigiKey S7035-ND)", "buy",
    note="SEN-19764 JP3 pin 1 INT2 (open), pin 2 INT1 (push-pull, no pull-up). Only JP3 pins 1-2 have sockets: fit male pins on JP3 pads 1-2 only (keying, see design notes)")
add("R39", "Device:R", "22", RES, {"1": "+3V3", "2": "IMU_3V3"}, S, "1/4 W metal film 22 ohm (DigiKey 13-MFR-25FRF52-22RCT-ND)", "buy",
    note="IMU supply filter with C17: fc = 724 Hz; the IMU draws about 3 mA so the drop is about 66 mV")
add("C17", "Device:C_Polarized", "10uF 50V", CP10, {"1": "IMU_3V3", "2": "GND"}, S, "10 uF 50 V radial 5 mm", "have",
    note="IMU supply filter, next to R39. Keep it outside the module outline: it is 11 mm tall")
add("R40", "Device:R", "1k", RES, {"1": "GPS_TXD", "2": "GPS_RXI"}, S, "1/4 W metal film 1k", "have",
    note="Teensy TX (pin 20) to GNSS RXI. Series protection; also limits the back-feed into an unpowered GNSS (about 2 mA) if the Teensy VIN/VUSB pads are cut and the GNSS has no 5 V")
add("C18", "Device:C_Polarized", "10uF 50V", CP10, {"1": "+5V", "2": "GND"}, S, "10 uF 50 V radial 5 mm", "have",
    note="local bulk for the GNSS 5 V (receiver acquisition steps)")
C("C19", "100nF", "+5V", "GND", S, note="GNSS 5 V bypass, next to J7 pin 2")
for ref, a, b, nm in (("R41", "SCK", "IMU_SCK_M", "SCK"), ("R42", "MOSI", "IMU_MOSI_M", "MOSI"), ("R43", "MISO", "IMU_MISO_M", "MISO"),
                      ("R44", "IMU_CS", "IMU_CS_M", "CS")):
    R(ref, "120", a, b, S, note=f"series resistor in the IMU {nm} line (owned 120 ohm): limits the fault current if the module is plugged in wrongly or shorted "
      f"(3.3 V / 120 ohm = 27.5 mA at most) and the contention current while the ISM330DHCX still has I2C enabled (firmware has not yet written I2C_disable)")
for ref, net, nm in (("TP4", "+5V", "GNSS 5 V"), ("TP5", "+3V3", "Teensy 3V3"), ("TP6", "IMU_3V3", "IMU 3V3 after the filter"),
                     ("TP7", "GPS_PPS", "GNSS PPS"), ("TP8", "IMU_INT1", "IMU INT1"), ("TP9", "IMU_CS", "IMU CS")):
    TPt(ref, net, S)

PWR_FLAGS = {"power": ["+12V", "GND", "+5V"]}   # rails fed through J1/F1/Q1 and D1 (no power-output pin drives them)
SHEETS = [("power", "12 V input, fuse, protection and 5 V"), ("mcu", "Teensy 4.1, MCP3208 ADC, CAN, console"),
          ("analog", "Sensor inputs 1-8"), ("lamps", "Dash-lamp inputs 1-12 (optocouplers)"),
          ("modules", "GNSS and IMU module headers")]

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

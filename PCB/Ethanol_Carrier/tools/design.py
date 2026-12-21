"""TCAN-31 Ethanol node carrier: the single source of truth for parts and connections.

Through-hole, hand-built board (like PCB/Datalogger): Adafruit RP2040 CAN Bus Feather (5724) on female headers, DFRobot
DFR0971 DAC module beside it, Continental flex-fuel sensor and ECU on KK 254 plugs.
Every pin number below was checked against a primary source; see docs/design-notes.md section 2.
gen_schematic.py turns this into the KiCad schematic; gen_pcb.py builds the board from the schematic's netlist.
"""

# ---- footprints (all KiCad stock) ------------------------------------------------------------------------------
RES = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"      # 1/4 W metal film
DIO = "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"                          # 1N5819 / 1N5245B
TVS = "Diode_THT:D_DO-201AD_P15.24mm_Horizontal"                             # 1.5KE24A
CDISC = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
CP100 = "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm"
CP10 = "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm"
KK3 = "Connector_Molex:Molex_KK-254_AE-6410-03A_1x03_P2.54mm_Vertical"
KK4 = "Connector_Molex:Molex_KK-254_AE-6410-04A_1x04_P2.54mm_Vertical"
HDR1 = "Connector_PinHeader_2.54mm:PinHeader_1x01_P2.54mm_Vertical"
HDR3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
HDR4 = "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"
SOCK12 = "Connector_PinSocket_2.54mm:PinSocket_1x12_P2.54mm_Vertical"
SOCK16 = "Connector_PinSocket_2.54mm:PinSocket_1x16_P2.54mm_Vertical"
TO220 = "Package_TO_SOT_THT:TO-220-3_Vertical"
FUSEH = "Fuse:Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open"
PTC = "Fuse:Fuse_Bourns_MF-RHT050"
OKI = "Converter_DCDC:Converter_DCDC_Murata_OKI-78SR_Vertical"
RES3W = "Resistor_THT:R_Axial_DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal"      # R12: Yageo RSF3WSJT 15.5 x 5.0 mm, 3 W (re-audit)
LED = "LED_THT:LED_D3.0mm"
TP = "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm"

parts = []


def add(ref, sym, value, fp, pins, sheet, mpn="", own="", dnp=False, note=""):
    """own: 'have' (in the owner's DigiKey invoices), 'buy', or '' (nothing to buy: footprint only / board feature)."""
    parts.append(dict(ref=ref, sym=sym, value=value, fp=fp, pins=pins, sheet=sheet, mpn=mpn, own=own, dnp=dnp, note=note))


def R(ref, value, a, b, sheet, dnp=False, note="", own="have", mpn=None):
    add(ref, "Device:R", value, RES, {"1": a, "2": b}, sheet, mpn or f"Yageo MFR-25FRF52-{value.replace(' ', '').replace('k', 'K').replace('Ω', 'R')}", own, dnp, note)


def C(ref, value, a, b, sheet, fp=CDISC, mpn="", own="buy", note=""):
    add(ref, "Device:C", value, fp, {"1": a, "2": b}, sheet, mpn, own, False, note)


def D(ref, value, k, a, sheet, mpn="1N5819", own="have", dnp=False, fp=DIO, sym="Device:D_Schottky", note=""):
    add(ref, sym, value, fp, {"1": k, "2": a}, sheet, mpn, own, dnp, note)       # KiCad: pin 1 = cathode, pin 2 = anode


def TPt(ref, net, sheet):
    add(ref, "Connector:TestPoint", net, TP, {"1": net}, sheet)


# ======================================= sheet: power =========================================================
S = "power"
add("J1", "Connector_Generic:Conn_01x04", "12V + CAN (KK254)", KK4, {"1": "VIN_12V", "2": "GND", "3": "CAN_H_BUS", "4": "CAN_L_BUS"}, S,
    "Molex 22-27-2041", "buy", note="same pin order as the Data Logger J1: 12 V, GND, CAN H, CAN L")
add("F1", "Device:Fuse", "1 A slow-blow 5x20", FUSEH, {"1": "VIN_12V", "2": "VIN_F"}, S, "Schurter 0031.8201 holder + 1 A T 5x20 fuse", "buy")
add("Q1", "Transistor_FET:Q_PMOS_GDS", "FQP47P06", TO220, {"1": "Q1_G", "2": "VIN_F", "3": "VIN_P"}, S, "onsemi FQP47P06", "have",
    note="reverse polarity: drain at the input, source at the load (as the Data Logger)")
R("R1", "10k", "Q1_G", "GND", S)
D("D2", "1N5245B 15 V", "VIN_P", "Q1_G", S, mpn="1N5245B", sym="Device:D_Zener", note="gate-source clamp, cathode at the source")
D("D3", "1.5KE24A", "VIN_P", "GND", S, mpn="Littelfuse 1.5KE24A", own="buy", fp=TVS, sym="Device:D_Zener",
  note="breakdown 22.8-25.2 V, clamp 33.2 V at 45.2 A [verified: Vishay 15KE and Comchip 1.5KE tables, same JEDEC type]; OKI-78SR abs max is 36 V")
add("C1", "Device:C_Polarized", "100uF 50V", CP100, {"1": "VIN_P", "2": "GND"}, S, "100 uF 50 V radial 8 mm", "buy")
C("C2", "100nF", "VIN_P", "GND", S, mpn="100 nF 50 V disc/ceramic")
add("U1", "ethanol_carrier:OKI78SR", "OKI-78SR-5/1.5-W36-C", OKI, {"1": "VIN_P", "2": "GND", "3": "V5"}, S,
    "Murata OKI-78SR-5/1.5-W36-C", "have", note="pins 1 in, 2 GND, 3 out (Murata datasheet p3); abs max in 36 V; operating input 7-36 V (datasheet p.7); below 7 V the 5 V rail is not guaranteed")
add("C3", "Device:C_Polarized", "10uF 25V", CP10, {"1": "V5", "2": "GND"}, S, "10 uF 25 V radial 5 mm", "buy")
C("C4", "100nF", "V5", "GND", S, mpn="100 nF 50 V disc/ceramic")
D("D1", "1N5819", "FEATHER_USB", "V5", S, note="5 V -> Feather USB pin: keeps a plugged-in laptop and this board from feeding each other")
add("LED1", "Device:LED", "5V ok", LED, {"1": "GND", "2": "LED_A"}, S, "3 mm LED", "buy")
R("R2", "1k", "V5", "LED_A", S)
for ref, net in (("TP1", "VIN_P"), ("TP2", "V5"), ("TP3", "GND")):
    TPt(ref, net, S)

# ======================================= sheet: io (Feather, sensor, DAC, ECU) ================================
S = "io"
# Adafruit RP2040 CAN Bus Feather header pads, from Adafruit's own board file (JP1 16-pin, JP3 12-pin)
add("J7", "ethanol_carrier:Feather_16", "Feather 16-pin socket", SOCK16,
    {"1": None, "2": None, "3": None, "4": None, "5": None, "6": None, "7": None, "8": None, "9": None, "10": None,
     "11": "DAC_RB", "12": "SENSE_A0", "13": "GND", "14": "V3V3", "15": "V3V3", "16": None}, S, "Sullins PPPC161LFBN-RC", "buy",
    note="pad n = Adafruit JP1 pad n: 16 RST, 15/14 3V3, 13 GND, 12 A0, 11 A1, 10 A2, 9 A3, 8 D24, 7 D25, 6 SCK, 5 MO, 4 MI, 3 RX, 2 TX, 1 D4")
add("J8", "ethanol_carrier:Feather_12", "Feather 12-pin socket", SOCK12,
    {"1": None, "2": None, "3": "FEATHER_USB", "4": None, "5": None, "6": None, "7": None, "8": None, "9": None,
     "10": "SENSE_D5", "11": "I2C_SCL", "12": "I2C_SDA"}, S, "Sullins PPPC121LFBN-RC", "buy",
    note="pad n = Adafruit JP3 pad n: 1 VBAT, 2 EN, 3 USB, 4 D13, 5 D12, 6 D11, 7 D10, 8 D9, 9 D6, 10 D5, 11 SCL, 12 SDA")
# Continental flex-fuel sensor: VCC, GND, open-collector output; pull-up 1.2-3 kohm to 3.3-18 V (sensor sheet, assets/FFS01 (3).jpg)
# R12 (audit B2): series resistor in the sensor 12 V lead. Fitted as a WIRE LINK by default = identical to the audited design.
# A forgotten link leaves the sensor UNPOWERED: the link is a BOM line and a pre-power-up check.
# Fit 100 ohm / 3 W (Yageo RSF3WSJT-73-100R) only if the bench short test (design-notes 6.2) shows F1 opening before F2.
add("R12", "Device:R", "wire link (100R 3W if needed)", RES3W, {"1": "SENSOR_12V_F", "2": "SENSOR_12V"}, S, "0.8 mm tinned wire link (default); fit-if-needed: Yageo RSF3WSJT-73-100R (13-RSF3WSJT-73-100RCT-ND)", "",
    note="B2: default = wire link (must be fitted, else J2 has no 12 V). 100 ohm in a hard short = 14.8 V^2/100 = 2.2 W [derived]: 3 W part, body 15.5 x 5.0 mm [verified: DigiKey], 20.32 mm pitch")
add("J2", "Connector_Generic:Conn_01x03", "Continental sensor (KK254)", KK3, {"1": "SENSOR_12V", "2": "GND", "3": "SENSE_NODE"}, S,
    "Molex 22-27-2031", "buy", note="pin 1 12 V supply, 2 GND, 3 signal (open collector). Check your sensor connector's own pinout.")
add("F2", "Device:Polyfuse", "0.5 A hold PTC", PTC, {"1": "VIN_P", "2": "SENSOR_12V_F"}, S, "Bourns MF-RHT050", "buy",
    note="sensor supply: a shorted sensor wire opens this, not the main fuse (a dead node would send E0 to the ECU)")
R("R3", "2.2k", "V3V3", "SENSE_NODE", S, note="pull-up to 3.3 V (sensor sheet: 1.2-3 kohm, 3.3-18 V)")
R("R4", "1k", "SENSE_NODE", "SENSE_A0", S, note="series resistor: limits clamp current when the line is shorted to 12 V")
D("D4", "1N5819", "V3V3", "SENSE_A0", S, note="upper clamp: pin cannot exceed 3.3 V + 0.4 V (RP2040 abs max 3.6 V)")
D("D5", "1N5819", "SENSE_A0", "GND", S, note="lower clamp")
C("C5", "1nF", "SENSE_A0", "GND", S, mpn="1 nF 50 V disc", note="small edge filter")
# optional second sensor tap (redundancy R5): footprints only
R("R5", "1k", "SENSE_NODE", "SENSE_D5", S, dnp=True, note="R5 second tap on D5 (PWM2 B): not populated, firmware not built")
D("D6", "1N5819", "V3V3", "SENSE_D5", S, dnp=True)
D("D7", "1N5819", "SENSE_D5", "GND", S, dnp=True)
# DAC module (DFRobot DFR0971): I2C header in Gravity order + - C D, output cable in terminal order VOUT1 GND VOUT0
add("J4", "Connector_Generic:Conn_01x04", "DAC I2C (+ - C D)", HDR4, {"1": "V3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"}, S,
    "2.54 mm 1x4 header", "have", note="Gravity order + - C D = VCC, GND, SCL, SDA. The module's SDA/SCL have 4.7 k pull-ups to ITS supply: power it from 3.3 V only")
add("J5", "Connector_Generic:Conn_01x03", "DAC out (KK254)", KK3, {"1": "DAC_VOUT1", "2": "GND", "3": "DAC_VOUT0"}, S,
    "Molex 22-27-2031", "buy", note="order = the module's screw terminal VOUT1, GND, VOUT0")
R("R6", "47R", "DAC_VOUT0", "ECU_OUT", S, mpn="Yageo MFR-25FRF52-47R", own="buy",
  note="series resistor on the ECU line; 47 ohm into a 10 kohm ECU input = 0.5 % (about 1 ethanol point)")
R("R7", "47R", "DAC_VOUT1", "ECU_OUT1", S, mpn="Yageo MFR-25FRF52-47R", own="buy", note="spare second channel (e.g. fuel temperature), see TCAN-2 open question")
R("R8", "22k", "ECU_OUT", "DAC_RB", S, note="readback divider (redundancy R2): 5 V -> 1.56 V, 10 V -> 3.13 V: safe for the RP2040 pin either range")
R("R9", "10k", "DAC_RB", "GND", S)
C("C6", "100nF", "DAC_RB", "GND", S, mpn="100 nF 50 V disc/ceramic")
# ECU line protection options (redundancy R3/R4): footprints only until the ECU input and the DAC power-on output are measured
D("D8", "1N5819 clamp to 5 V", "V5", "ECU_OUT", S, dnp=True, note="option R3a: Schottky clamp to the 5 V rail")
D("ZD1", "5.1 V zener", "ECU_OUT", "GND", S, dnp=True, mpn="1N5231B", own="buy", sym="Device:D_Zener", note="option R3b: 5.1 V zener to GND")
R("R10", "bias to GND", "ECU_OUT", "GND", S, dnp=True, own="", note="option R4: value after the ECU pin is measured (hardware-todo C1/D1)")
R("R11", "bias to ECU 5 V ref", "ECU_5V_REF", "ECU_OUT", S, dnp=True, own="", note="option R4: NOT fitted. Top end is the ECU 5 V reference pad J9 (not the dead-when-off V5 rail). Value after bench D1/C1. D8 must stay DNP whenever R11 is fitted")
add("J3", "Connector_Generic:Conn_01x03", "ECU out (KK254)", KK3, {"1": "ECU_OUT", "2": "GND", "3": "ECU_OUT1"}, S,
    "Molex 22-27-2031", "buy", note="1 ethanol signal, 2 ground (do NOT connect to the car until measured), 3 spare channel (leave unconnected)")
add("J9", "Connector_Generic:Conn_01x01", "ECU 5 V ref (1-pin pad)", HDR1, {"1": "ECU_5V_REF"}, S, "2.54 mm 1x1 header (cut from a strip)", "have",
    note="footprint for R11 only. Separate 1-pin pad so a 4-pin KK housing cannot fit. NOT connected to the car until bench D1/C1")
for ref, net in (("TP4", "V3V3"), ("TP5", "SENSE_NODE"), ("TP6", "SENSE_A0"), ("TP7", "ECU_OUT"), ("TP8", "DAC_RB"), ("TP9", "DAC_VOUT0")):
    TPt(ref, net, S)

# ======================================= sheet: can ===========================================================
S = "can"
add("J6", "Connector_Generic:Conn_01x03", "CAN to Feather (L GND H)", HDR3, {"1": "CAN_L_BUS", "2": "GND", "3": "CAN_H_BUS"}, S,
    "2.54 mm 1x3 header", "have", note="3 short wires to the Feather's CANBUS terminal block, same order L, GND, H")

PWR_FLAGS = {}
SHEETS = [("power", "12 V input, protection and 5 V"), ("io", "Feather, sensor, DAC and ECU output"), ("can", "CAN link to the Feather")]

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

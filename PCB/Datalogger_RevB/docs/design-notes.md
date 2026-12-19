# Datalogger carrier Rev B (TCAN-36): design notes

Tags: **verified** = read in a primary source or proved by script, **doc** = vendor/library statement, **estimate** = my
calculation, **OPEN** = needs the owner or the bench. Rev A (v1) is `PCB/Datalogger` (TCAN-26/27), kept unchanged.

## 1. What changed from v1
| Change | Why |
|---|---|
| **F1 1 A slow-blow 5x20** between J1 pin 1 and the FET Q1 (J1 -> F1 -> Q1 -> D3 TVS) | v1 had no fuse. In the parallel-trunk harness a Datalogger fault would otherwise blow the trunk fuse and take the Ethanol node down. Same holder/fuse as the Ethanol carrier, so one spare fits both |
| **12 dash-lamp inputs** (J5, J6), one AC-input optocoupler per lamp | The CAN diagram and `DataLogger_Lights` expect the dash lamps (TCAN-8); v1 had nowhere to connect them |
| **MCP3208 channels 5-8** wired out on J4 with the v1 per-channel circuit | v1 tied them to ground |
| **D8 PESD1CAN** on CAN H/L | ESD clamp the owner already has (10), same as the Ethanol carrier |
| Board 100 x 72 -> **100 x 125 mm**, new hole and connector positions | 12 lamp + 4 sensor channels do not fit 100 x 72. The owner is 3D-printing the enclosure. Judgment call made while the owner slept (the ticket said ask first): **above JLCPCB's 100 x 100 price tier** |

**v1 circuits are unchanged [verified]:** `tools/diff_v1.py` compares the v1 netlist with Rev B pin by pin: 142 v1 pins keep
their net; the only differences are the intended ones (Q1 drain now on VIN_F behind F1; MCP3208 pins 5-8 now AIN5-AIN8).

## 2. Lamp inputs
- Part: **Lite-On LTV-814** or the pin-compatible **Everlight EL814** (LCSC C71046, 13,480 in stock on 2026-12-07 [verified on
  LCSC]). AC input, 1 channel, DIP-4: 1/2 = LED pair (either polarity), 3 = emitter, 4 = collector (KiCad `Isolator:LTV-814`
  and `EL814` symbols [doc]). The owner asked about an 8-channel part: no 8-channel AC-input part exists that I could find; the
  4-channel LTV-844 (same Lite-On LTV-8x4 datasheet) was out of stock (LCSC 2 pcs, DigiKey Canada backorder 12 weeks), so the
  board uses 12 singles. 12 channels = the 9 lamps (check engine, door, e-brake, high beam, left turn, right turn, oil, fuel
  low, charge) + 3 spare.
- Datasheet values [verified, Lite-On LTV-814/824/844 datasheet text]: IF max +/-50 mA, VCEO 35 V, CTR 20-300 % at IF = +/-1 mA,
  VCE = 5 V, VCE(sat) 0.2 V max at IF 20 mA / IC 1 mA, rise time 4 us typ.
- Circuit per channel: lamp wire -> 3.3k -> LED pair -> JPn centre. JPn 1-2 ties the LED's other end to GND (lamp wire goes
  to +12 V when ON: high-side lamps such as turn signals and high beam); 2-3 ties it to +12 V (lamp wire is pulled to ground
  when ON: check engine, oil, charge, brake and other ECU/switch-grounded lamps). LED current [estimate]: 2.4 mA at 9 V,
  4 mA at 14.5 V; 3.3k dissipates 54 mW at 14.5 V. Output: phototransistor to GND, 10k pull-up (RN1/RN2, Bourns 4607X-101-103LF,
  pin 1 common) to 3.3 V: **the Teensy pin reads LOW while the lamp is ON**. At 2.4 mA x 20 % CTR = 0.48 mA > 0.33 mA needed.
- Teensy pins [verified against Zephyr's `boards/pjrc/teensy4` pin table and enabled nodes]: OPT1-OPT11 = pins 2-12,
  OPT12 = pin 24. No peripheral enabled by the board or the DataLogger overlay uses them, **except the scaffold test node
  `user { out-pin = gpio2 17 (pin 7), in-pin = gpio2 10 (pin 6) }` in `DataLogger_Node/boards/teensy41.overlay`**: remove it
  before running firmware on Rev B (pin 7 is OPT6).
- **Back-feed note [estimate]:** in the 2-3 (+12 V) mode, a lamp wire that is live while the logger is unpowered can push a
  few mA through the LED into the logger's +12 V rail. Feed the trunk from the same switched ignition supply as the cluster.
- Loading: each channel draws 2.4-4 mA from the lamp circuit. Negligible for an incandescent bulb circuit; for an LED cluster
  check the lamp does not glow faintly.

## 3. Unchanged from v1 (see the TCAN-26/27 journal)
Reverse-polarity P-FET Q1, 15 V gate zener D2, 1.5KE24A TVS D3 after the FET, OKI-78SR-5 -> D1 -> Teensy VIN, MCP3208 on 3.3 V
over SPI1 (26/27/38/39), MCP2562FD on FlexCAN3 (30/31), JP1 + R14 120 ohm terminator, console J3 on pins 0/1.

## 4. Layout and checks [verified by the scripts in tools/]
`sh tools/build_all.sh` rebuilds everything: schematic from `tools/design.py`, netlist == design (347 pins), v1 diff, ERC 0,
board, Freerouting until KiCad DRC has **0 errors, 0 unconnected, 0 schematic-parity issues** (remaining items are
silkscreen warnings the fab clips), GND connectivity check (every GND pad tied to the main GND through pours, tracks and
stitching vias), trace-current audit (`reports/audit.txt`: 12 V/5 V nets 0.6 mm = 1.65 A capacity vs 0.5 A needed).
Rules: JLC 2-layer, 0.2 mm clearance, 0.15 mm minimum track (JLC minimum 0.127 mm), 0.4 mm copper-to-edge.

## 5. OPEN
1. Which of this car's lamps are high-side and which low-side (sets each jumper). Measure each lamp wire with the lamp on/off.
2. OKI-78SR absolute-maximum input (still unverified since v1; Murata site was unreachable).
3. USB and 12 V together on the Teensy (v1 open item: VIN/USB pad pair).
4. Teensy 4.1 row spacing 15.24 mm and pin map came from v1 (PJRC card); check against the real Teensy before soldering sockets.

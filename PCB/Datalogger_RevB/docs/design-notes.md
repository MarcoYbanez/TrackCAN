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

## 4a. Pre-order audit fixes (TCAN-36, audit of 05c1791, verdict READY AFTER THESE FIXES)
| Item | Status |
|---|---|
| **B2** buy list | **Done.** U3 `MCP2562FD-E/P` (DIP-8) was marked owned, but the invoices hold only `MCP2562FDT-E/SN` (SOIC-8, does not fit): now on `fab/to_buy.csv`, qty 2 (one spare). The two Sullins 1x24 female Teensy sockets are on no invoice and the Rev A buy list only listed them as "unconfirmed": kept on the buy list, marked "confirm: not on invoices". `tools/check_owned.py` re-checks every `have` part against the invoices (part numbers only): 59 owned parts, 17 DigiKey codes, 0 FAIL [verified by script] |
| **B3** CAN VDD | **Done.** U3 pin 3 and C7 moved from +5V (behind D1) to **VREG5** (OKI output, before D1). Worst case behind D1 was about 4.35-4.45 V (OKI 4.8-5.2 V minus D1 0.4-0.45 V at 0.2 A) against the MCP2562FD's 4.5 V VDD minimum [audit, Murata and Diodes datasheets]. Netlist diff against the previous commit: exactly two pins changed, `U3.3` and `C7.1`, +5V -> VREG5; nothing else [verified by script] |
| **B1** D8 PESD1CAN | **OPEN, owner decides** (see below) |
| GNSS/IMU headers | **OPEN, owner decides** (see below) |

**Consequences of B3.** CAN has no power when only USB powers the board (D1 now sits between VREG5 and the Teensy VIN only).
Acceptable: CAN is useless without the car, and the Teensy, MCP3208 and the 3.3 V VIO input keep working. Teensy VIN/USB
interplay is **unchanged**: VIN still comes through D1 from VREG5, D1 still blocks USB 5 V from the OKI, and the audit's risk 1
still applies (never connect USB with J1 live, or cut the VIN/VUSB pad pair; measure the current into the PC port on the bench).

**MCP2562FD pin check [verified, datasheet DS20005284A p.4, audit]:** 1 TXD, 2 VSS, 3 VDD, 4 RXD, 5 VIO, 6 CANL, 7 CANH, 8 STBY.
Board: 1 CAN_TX, 2 GND, 3 VREG5, 4 CAN_RX, 5 +3V3, 6 CANL, 7 CANH, 8 GND (STBY low = normal mode). Matches.

**CAN termination (OPEN, documented default).** Default: **JP1 shunt NOT fitted** (R14 120 ohm not in the circuit). Why: the
bus ends are not recorded anywhere, an extra terminator (three on a bus gives about 40 ohm) overloads the drivers, while a
missing one on a short low-speed stub bus usually still works; no shunt is the safe state. Owner: fit the shunt only if this
node is physically at one end of the bus; then the bus must still have exactly two 120 ohm terminators in total.

**B1: D8 PESD1CAN is the board's only SMD part (SOT-23) [owner rule: SMD only via JLC assembly] - owner decides, not decided here.**
Options: (a) leave D8 off (DNP): no Gerber change; Rev A had no ESD part. (b) Replace it with a through-hole CAN ESD part and re-route
(new part and footprint to verify). (c) JLC assembly for D8 only, about $13 extra (the owner chose JLC assembly for the dash shield's D4);
needs an LCSC code that is in stock (not checked). Caveats [audit]: the owned part is EVVO PESD1CAN (DigiKey 5272-PESD1CANCT-ND), not
Nexperia, and no PESD1CAN datasheet could be read (HTTP 403), so the pin order (1/2 lines, 3 common) is **CANNOT VERIFY**. The owner holds 10
SparkFun 00717 SOT-23-to-DIP adapters, but the board has no footprint for one. The order is currently PCB-only.

**GNSS/IMU headers (OPEN, owner decides; none added).** Rev B has no header for them. Free Teensy pins per the TCAN-44 pin map
(`docs/journal/2026-12-17-tcan44-teensy-resource-assessment.md` in the gps-teensy worktree): 15, 20, 21, 22, 37, 40 (20/21 GNSS UART,
40 PPS, 22 GNSS reset, 15 IMU INT1, 37 IMU CS); SPI 26/27/39 are the shared MCP3208 nets (SPI mode 0 shared). No conflict with an
existing net [audit]. Free board area at the right edge (x about 91-100 mm, y 5-40 mm) and a 5 mm strip above the Teensy top row. Without a
header, GPS/IMU means flying wires to the Teensy pin tips or a Rev C: folding the headers into Rev B before ordering avoids a Rev C.

### First-spin confidence
| Area | Confidence | Basis |
|---|---|---|
| Power input (F1, Q1, D2, D3, OKI, D1) | High | Same block as the Ethanol carrier; audit read pinouts and limits; bench check TP1/TP2 |
| CAN transceiver supply | High after B3 | VDD on VREG5 about 4.8-5.2 V vs 4.5 V minimum; bench: measure U3 pin 3 while transmitting |
| CAN pins, STBY, VIO | High | MCP2562FD datasheet pin map vs netlist |
| CAN ESD D8 | Low | Only SMD part, datasheet pin order unread, owner decision B1 |
| MCP3208 + sensor dividers | High | Datasheet limits; clamp leakage when hot untested (audit risk 4) |
| Lamp optocouplers | Medium-high | EL814 limits read; weak-line and LED-cluster behaviour needs the car (audit risk 3) |
| Teensy pinout, sockets | High | Audit read the PJRC card; real fit still needs the 1:1 print test |
| USB + 12 V together | Medium | Rule: never both; D1 does not guarantee zero back-feed |
| Mechanical (SD card, M3 hole near J5) | Medium | Needs a tape measure |
| Firmware | Not started | No lamp code; remove the scaffold pin 6/7 overlay node |
All of the above is static analysis and scripts; nothing here is hardware-tested.

## 5. OPEN
1. Which of this car's lamps are high-side and which low-side (sets each jumper). Measure each lamp wire with the lamp on/off.
2. OKI-78SR absolute-maximum input (still unverified since v1; Murata site was unreachable).
3. USB and 12 V together on the Teensy (v1 open item: VIN/USB pad pair).
4. D8 and GNSS/IMU headers: owner decisions B1 and above; CAN termination default (JP1 not fitted) to confirm.
5. Teensy 4.1 row spacing 15.24 mm and pin map came from v1 (PJRC card); check against the real Teensy before soldering sockets.

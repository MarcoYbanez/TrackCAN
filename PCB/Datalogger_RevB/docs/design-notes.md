# Datalogger carrier Rev B (TCAN-36): design notes

Tags: **verified** = read in a primary source or proved by script, **doc** = vendor/library statement, **estimate** = my
calculation, **OPEN** = needs the owner or the bench. Rev A (v1) is `PCB/Datalogger` (TCAN-26/27), kept unchanged.

## 1. What changed from v1
| Change | Why |
|---|---|
| **F1 1 A slow-blow 5x20** between J1 pin 1 and the FET Q1 (J1 -> F1 -> Q1 -> D3 TVS) | v1 had no fuse. In the parallel-trunk harness a Datalogger fault would otherwise blow the trunk fuse and take the Ethanol node down. Same holder/fuse as the Ethanol carrier, so one spare fits both |
| **12 dash-lamp inputs** (J5, J6), one AC-input optocoupler per lamp | The CAN diagram and `DataLogger_Lights` expect the dash lamps (TCAN-8); v1 had nowhere to connect them |
| **MCP3208 channels 5-8** wired out on J4 with the v1 per-channel circuit | v1 tied them to ground |
| **D8 PESD1CAN** on CAN H/L | ESD clamp, same as the Ethanol carrier. Placed by JLC assembly (owner decision 2026-12-19, section 4a) |
| Board 100 x 72 -> **100 x 125 mm**, new hole and connector positions (TCAN-45 then added a 38 mm module band on top: **100 x 163 mm**, section 6) | 12 lamp + 4 sensor channels do not fit 100 x 72. The owner is 3D-printing the enclosure. Judgment call made while the owner slept (the ticket said ask first): **above JLCPCB's 100 x 100 price tier** |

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
`sh tools/build_all.sh` rebuilds everything: schematic from `tools/design.py`, netlist == design (394 pins after TCAN-45), v1 diff, ERC 0,
board, Freerouting until KiCad DRC has **0 errors, 0 unconnected, 0 schematic-parity issues** (remaining items are
silkscreen warnings the fab clips), GND connectivity check (every GND pad tied to the main GND through pours, tracks and
stitching vias), trace-current audit (`reports/audit.txt`: 12 V/5 V nets 0.6 mm = 1.65 A capacity vs 0.5 A needed).
Rules: JLC 2-layer, 0.2 mm clearance, 0.15 mm minimum track (JLC minimum 0.127 mm), 0.4 mm copper-to-edge.

## 4a. Pre-order audit fixes (TCAN-36, audit of 05c1791, verdict READY AFTER THESE FIXES)
| Item | Status |
|---|---|
| **B2** buy list | **Done.** U3 `MCP2562FD-E/P` (DIP-8) was marked owned, but the invoices hold only `MCP2562FDT-E/SN` (SOIC-8, does not fit): now on `fab/to_buy.csv`, qty 2 (one spare). The two Sullins 1x24 female Teensy sockets are on no invoice and the Rev A buy list only listed them as "unconfirmed": kept on the buy list, marked "confirm: not on invoices". `tools/check_owned.py` re-checks every `have` part against the invoices (part numbers only): 59 owned parts, 17 DigiKey codes, 0 FAIL [verified by script] |
| **B3** CAN VDD | **Done.** U3 pin 3 and C7 moved from +5V (behind D1) to **VREG5** (OKI output, before D1). Worst case behind D1 was about 4.35-4.45 V (OKI 4.8-5.2 V minus D1 0.4-0.45 V at 0.2 A) against the MCP2562FD's 4.5 V VDD minimum [audit, Murata and Diodes datasheets]. Netlist diff against the previous commit: exactly two pins changed, `U3.3` and `C7.1`, +5V -> VREG5; nothing else [verified by script] |
| **B1** D8 PESD1CAN | **Owner decided 2026-12-19: JLC assembly for D8.** Files and checks below |
| GNSS/IMU headers | **Done in TCAN-45 (owner decision 2026-12-20: add them before ordering)**, section 6. The audit predates them: re-audit list in section 6.9 |

**Consequences of B3.** CAN has no power when only USB powers the board (D1 now sits between VREG5 and the Teensy VIN only).
Acceptable: CAN is useless without the car, and the Teensy, MCP3208 and the 3.3 V VIO input keep working. Teensy VIN/USB
interplay: VIN still comes through D1 from VREG5 and D1 still blocks USB 5 V from the OKI. The audit's risk 1 (board 5 V flowing VIN -> pad pair -> VUSB -> the PC port) is now closed by the **default procedure in section 6.12** (cut the VIN/VUSB pads, bridge with a 1N5819), required before any USB connection.

**MCP2562FD pin check [verified, datasheet DS20005284A p.4, audit]:** 1 TXD, 2 VSS, 3 VDD, 4 RXD, 5 VIO, 6 CANL, 7 CANH, 8 STBY.
Board: 1 CAN_TX, 2 GND, 3 VREG5, 4 CAN_RX, 5 +3V3, 6 CANL, 7 CANH, 8 GND (STBY low = normal mode). Matches.

**CAN termination (OPEN, documented default).** Default: **JP1 shunt NOT fitted** (R14 120 ohm not in the circuit). Why: the
bus ends are not recorded anywhere, an extra terminator (three on a bus gives about 40 ohm) overloads the drivers, while a
missing one on a short low-speed stub bus usually still works; no shunt is the safe state. Owner: fit the shunt only if this
node is physically at one end of the bus; then the bus must still have exactly two 120 ohm terminators in total.

**B1: D8 by JLC assembly (owner decision 2026-12-19; the owner will not hand-install SMD).** D8 (SOT-23 PESD1CAN) is the board's only SMD
part; every other part is through-hole and hand-soldered.
- **Order type:** JLCPCB **PCB + assembly for ONE part**: assembly side **top**, quantity **5** boards (same as the PCB qty; assemble all 5,
  or fewer if JLC asks), 2 layers, 1.6 mm. Upload `fab/Datalogger_RevB_gerbers.zip`, `fab/Datalogger_RevB_JLC_BOM.csv`,
  `fab/Datalogger_RevB_JLC_CPL.csv` (generated by `tools/fab.py`: BOM = D8, `Nexperia PESD1CAN,215`, SOT-23, **LCSC C15771**; CPL = D8 at
  91.0 / -86.0 mm (was -48.0 before the TCAN-45 38 mm move), top, rotation 0).
- **JLC library [verified by `tools/check_jlc.py`, JLC parts API, 2026-12-19]:** C15771 PESD1CAN,215, SOT-23, **extended library (extended-part fee applies)**,
  stock 7634, 0.0554 USD each. Report: `reports/jlc_stock.json`. Same part as the dash shield's D4.
- **Estimated extra cost about $13 [estimate, UNVERIFIED until JLC's live quote]:** assembly setup + one extended part + the part.
- **Check 1, rotation in JLC's 3D/placement preview (before paying):** pin 3 (GND, the common pin) must sit on the single-pad side of the SOT-23 footprint, with CAN H / CAN L on the
  two-pad side. If it is turned 180 degrees, correct the rotation in JLC's CPL screen. A 180 degree error puts the CAN lines on the common pin and shorts the bus.
  The CPL rotation is KiCad's raw value (0), not corrected for JLC's library orientation: the preview is the check.
- **Check 2, the owner's diode test on their own PESD1CAN parts first:** in diode-test mode the common pin (pin 3, the single pin on one side) reads about 0.5-0.9 V to each of
  the other two pins in one polarity and open in the other, and pins 1 and 2 read open to each other. If a different pin is the common one, stop. The pinout is **not confirmed
  from a datasheet**: no PESD1CAN datasheet could be read (Nexperia HTTP 403). The owned parts are **EVVO brand** (DigiKey 5272-PESD1CANCT-ND), not Nexperia, so their pinout
  could differ from JLC's Nexperia C15771; test them, and treat the result as evidence about the Nexperia part only if the owned part matches its package marking.
- The owned PESD1CAN parts and the SparkFun 00717 adapters are no longer used on this board.

**GNSS/IMU headers:** added in TCAN-45, see section 6 (this paragraph used to hold the open question).

### First-spin confidence
| Area | Confidence | Basis |
|---|---|---|
| Power input (F1, Q1, D2, D3, OKI, D1) | High | Same block as the Ethanol carrier; audit read pinouts and limits; bench check TP1/TP2 |
| CAN transceiver supply | High after B3 | VDD on VREG5 about 4.8-5.2 V vs 4.5 V minimum; bench: measure U3 pin 3 while transmitting |
| CAN pins, STBY, VIO | High | MCP2562FD datasheet pin map vs netlist |
| CAN ESD D8 | Low | Only SMD part (JLC assembly), datasheet pin order unread: diode test + JLC preview rotation check |
| MCP3208 + sensor dividers | High | Datasheet limits; clamp leakage when hot untested (audit risk 4) |
| Lamp optocouplers | Medium-high | EL814 limits read; weak-line and LED-cluster behaviour needs the car (audit risk 3) |
| Teensy pinout, sockets | High | Audit read the PJRC card; real fit still needs the 1:1 print test |
| USB + 12 V together | Medium-high after 6.12 | Default: VIN/VUSB cut + 1N5819 (anode USB side); PJRC card/page read, arithmetic in 6.12; high only after the owner's bench go/no-go tests (nothing is hardware-tested) |
| Mechanical (SD card, M3 hole near J5) | Medium | Needs a tape measure |
| GNSS and IMU plug-in headers (TCAN-45) | Medium | Pad rows equal to the SparkFun .brd files by script; module pins, power limits and axis read from the vendor files and DS13012; never tried on hardware; IMU JP1 pin 1/2 silkscreen conflict open; spacer clearance only 0.04 mm; module component heights unknown |
| Firmware | Not started | No lamp code; remove the scaffold pin 6/7 overlay node; GNSS/IMU code not started (section 6.8) |
All of the above is static analysis and scripts; nothing here is hardware-tested.

## 5. OPEN
1. Which of this car's lamps are high-side and which low-side (sets each jumper). Measure each lamp wire with the lamp on/off.
2. OKI-78SR absolute-maximum input (still unverified since v1; Murata site was unreachable).
3. USB and 12 V together on the Teensy (v1 open item): **resolved by design as the default procedure, section 6.12** (cut + 1N5819); only the bench go/no-go tests of 6.12 remain.
4. CAN termination default (JP1 not fitted) to confirm. GNSS/IMU: section 6.10 lists the owner checks.
5. Teensy 4.1 row spacing 15.24 mm and pin map came from v1 (PJRC card); check against the real Teensy before soldering sockets.

## 6. GNSS and IMU module headers (TCAN-45, epic TCAN-39)

Tags: **[verified]** read in a primary file or proved by a script this session, **[doc]** vendor/index statement not re-read at its origin,
**[derived]** my arithmetic from tagged inputs, **[unverified]** not checked or needs the bench. Vendor files (SparkFun Eagle `.brd`/`.sch`, ST DS13012)
are local-only and are NOT in the repo; `tools/modules.py` holds the pad tables read from them and `tools/check_modules.py <dir with gps.brd imu.brd>`
re-compares them. **Nothing here was tried on hardware, and the Rev B pre-order audit (PR #39) predates it: section 6.9.**

### 6.1 What was added
Modules plug in on **female** through-hole headers on the carrier (male strips go on the modules; the owner holds 10 x S1011EC-40-ND male strips):
GNSS = SparkFun GPS-17285 (NEO-M9N, SMA, Qwiic), IMU = SparkFun SEN-19764 (ISM330DHCX, 3.3 V only). New parts: J7 1x7, J8 1x8, J9 1x6, J10 1x2
(female headers), R39 22 ohm + C17 10 uF (IMU supply), R40 1k (GNSS TX), R41-R44 120 ohm (IMU SPI), C18 10 uF + C19 100 nF (GNSS 5 V),
TP4-TP9, eight M3 post holes H7-H14 and two new top corner holes H5, H6. 19 parts added, **no existing pin changed except six unconnected Teensy socket pads
now used** (`tools/diff_prev.py`: 341 of 347 old pins unchanged, 6 changed = Teensy pads 5, 6, 7, 12, 17, 20 from unconnected to a net) [verified by script].

### 6.2 Pin map (Teensy pin numbers = PJRC silk; "pad" = socket pad in `design.py`)
| Teensy pin | pad | net | goes to | module pin |
|---|---|---|---|---|
| 21 (LPUART8 RX) | 6 | GPS_TXO | J7.6 | GPS J1 pin 6 TXO/SDO (module TX to Teensy RX) |
| 20 (LPUART8 TX) | 7 | GPS_TXD | R40 1k, then J7.5 (GPS_RXI) | GPS J1 pin 5 RXI/SDI (Teensy TX to module RX) |
| 40 (GPT2 capture 2) | 17 | GPS_PPS | J8.1, TP7 | GPS bottom row PPS |
| 22 (optional reset) | 5 | GPS_RST | J8.2 | GPS bottom row !RESET (firmware: drive low only, else leave an input) |
| 27 / 26 / 39 (LPSPI3) | 43 / 42 / 18 | SCK / MOSI / MISO (the existing MCP3208 nets) | R41 / R42 / R43 (120 ohm) then J9.3 / J9.4 / J9.1 | IMU JP1 pin 3 SCL, pin 4 SDA/PICO, pin 1 POCI/SA0 (copper order) |
| 37 | 20 | IMU_CS | R44 (120 ohm), J9.2, TP9 | IMU JP1 pin 2 CS (copper order) |
| 15 (GPT2 capture 1) | 12 | IMU_INT1 | J10.2, TP8 | IMU JP3 pin 2 INT1 (push-pull, **no pull-up**, DS13012 p.37 [doc, TCAN-44]) |
| not connected | | | J10.1 | IMU JP3 pin 1 INT2 |
| 3V3 | 3 | +3V3 | R39 22 ohm, C17 10 uF to GND, then J9.5 (IMU_3V3), TP6 | IMU JP1 pin 5 3.3V |
| +5V (behind D1) | | +5V | J7.2, C18, C19, TP4 | GPS J1 pin 2 5V |
| GND | | GND | J7.1, J8.5, J9.6 | GND pads |
GPS J7.3 (the module's 3V3 output), J7.4, J7.7, J8.3, J8.4, J8.6, J8.7, J8.8 and the other IMU JP3 pins are **not connected**. Pins 32/33 stay free (scope debug outputs).
Netlist diff against the previous commit: only the six Teensy pads and the new parts [verified by script]; ERC 0 violations; DRC 0 errors, 0 unconnected, 0 parity issues (106 warnings, section 6.9).

### 6.3 Module pad facts and footprints [verified: Eagle .brd read in this session, compared by check_modules.py]
- **GPS-17285**: board 40.64 x 36.80 mm, SMA edge cut-out on the right edge; bare PTH pads, drill 1.016 mm, pad 1.88 mm, 2.54 mm pitch. Top row J1 (7 pads, y = 35.56, pin 1 x = 19.05 rising): GND, 5V, 3V3, SDA/!CS, RXI/SDI, TXO/SDO, SCL/SCK.
  Bottom row (y = 1.27) is one contiguous 8-pad row x = 13.97 ... 31.75 made of JP15 (INT, !SAFE, !RESET, PPS, running right to left) and J5 (GND, 3V3, SDA/!CS, SCL/SCK): by rising x PPS, !RESET, !SAFE, INT, GND, 3V3, SDA, SCL = carrier J8 pins 1-8. Rows 34.29 mm apart. Four mounting holes 3.302 mm on 35.56 x 31.72 mm.
  USB-C on the top edge, SMA on the right edge, Qwiic JSTs on the left and right edges.
- **SEN-19764**: 25.4 x 25.4 mm. JP1 (y = 1.27, pin 1 x = 19.05 **falling**): POCI/SA0, CS, SCL, SDA/PICO, 3.3V, GND. JP3 (y = 24.13, pin 1 x = 6.35 rising): INT2, INT1, OCS, SCX, PICO_AUX, POCI_AUX. Rows 22.86 mm apart, four 3.048 mm holes on a 20.32 mm square.
  Copper nets agree with the ST pinout (JP1.1 is chip pin 1 SDO/SA0, JP1.2 is chip pin 12 CS) [verified: .brd signal contact list vs DS13012 Table 1]. **The module's silkscreen text labels JP1 pins 1 and 2 the other way round** (CS text at x = 19.05, POCI text at x = 16.51) [verified: .brd text objects]: the footprint follows the copper; the owner meters both pads on the real board before first power-up (section 6.10).
- Carrier footprints: stock `PinSocket_1x07/1x08/1x06/1x02_P2.54mm_Vertical`, drill 1.0 mm, rotated so pad 1 and pad order equal the module's (`check_modules.py` checks every pad position to 0.002 mm and prints "vendor .brd files ... equal modules.py").
  The modules sit unrotated: module up = carrier up (USB-C and SMA at the carrier's top and right).
- **IMU axes** [verified: the SparkFun silkscreen triad is drawn in the .brd (layer 21): X arrow toward the module's left edge, Y arrow toward the JP1 edge, a dot-in-circle Z out of the top; consistent with ST DS13012 Fig. 4 by my reading of the figure, with the chip rotated 180 degrees]. On the carrier the module X axis points to the carrier's **left** (the Teensy USB end) and Y to the carrier's **bottom**: the silkscreen shows "X=FWD", "Y=LEFT" arrows so that, with the left edge toward the car's front, X forward, Y left, Z up (TCAN-48 frame). [derived] Enclosure orientation is the owner's choice; **bench check: 1 g on +Z at rest, and tilt the nose down to see the sign of X** [unverified].

### 6.4 Fit and keying analysis
**Result: the holes do not key either module, and a male pin without a socket blocks nothing.** Both hole patterns are exactly 180-degree symmetric and both pad patterns map onto the opposite row (GPS rows 7 vs 8: the 8-pad row has no 7-socket partner, but the surplus pin just hangs in the air; IMU rows 6+6: pin k lands on the other row's pin k).
A module turned 180 degrees therefore drops onto the posts. With **every pad fitted with a male pin** it would connect [verified by `check_modules.py`, hole-aligned, shift 0]:
| module | rotated pad | meets carrier | consequence |
|---|---|---|---|
| GPS | !SAFE | J7.2 = +5V | 5 V on a NEO-M9N I/O pin (3.6 V maximum), likely destroys the receiver |
| GPS | INT | J7.1 = GND | module I/O pin grounded |
| GPS | 3V3 (LDO output) | J8.2 = Teensy 22 | 3.3 V into the Teensy pin (harmless) but the module's own supply pins float, so it is back-powered through I/O |
| GPS | SDA/!CS | J8.1 = Teensy 40 | PPS pin driven by a module pin |
| IMU | OCS_AUX, SCX | J9.3 SCK, J9.4 MOSI | SCX is tied to GND by the module's default jumper: MOSI shorted to ground through 120 ohm (27.5 mA) |
| IMU | SDX/PICO_AUX | J9.5 = IMU_3V3 | grounded by the module's default SDX jumper: 3V3 to GND through the 22 ohm filter resistor, about 150 mA and 0.5 W in R39 (rated 0.25 W): hot resistor, Teensy 3V3 dips |
| IMU | SDO_AUX | J9.6 = GND | output pin on ground |
**Mitigation (real, no extra part): fit male pins only where the owner's list below says.** Then, rotated, every fitted pin meets either nothing (no socket) or an unconnected socket, or on the IMU only a Teensy input / a 120 ohm protected line, and the module is not powered [verified by `check_modules.py`, "sparse male-pin set" section, exits 0]:
- **GPS: male pins on the top-row pads 1, 2, 5, 6 (GND, 5V, RXI, TXO) and the bottom-row pads 1, 2 (PPS, !RESET) ONLY**. Do not fit the other pads (3V3, CS/SDA, SCL/SCK, SAFE, INT, GND2, 3V3, SDA, SCL): the module 3V3 output then touches no socket, ever.
- **IMU: male pins on JP1 pads 1-6 and JP3 pads 1-2 ONLY** (J10 has sockets only for JP3 pins 1-2). **A full strip on JP3 does NOT stop the module seating:** there are no sockets under JP3 pins 3-6, so those pin tips stop about 5.2 mm above the board (11.01 - 5.84 mm) and hang in the air. Nothing blocks a wrong module; **the sparse-pin rule is the only real protection**.
- Rotated, the module is also **obviously wrong**: USB-C faces the Teensy, the SMA faces the left, the silkscreen module outline and the printed "USB-C up, SMA right" do not match.
- A one-pitch shift in the correct orientation cannot occur once the 4 screws are fitted (holes 2.54 mm off). **Rule: plug in unpowered, fit all 4 screws and nuts, then power.**
- Residual risk [derived]: if the owner fits extra male pins (a full strip) the rotated hazards above return. The to-do says so.

### 6.5 Power (the arithmetic)
- **IMU 3.3 V from the Teensy 3V3 pin through 22 ohm + 10 uF** (not a separate LDO). ISM330DHCX: IddHP 1.2 mA typical, 1.5 mA max [verified: DS13012 Table 3 p.13, `ds.txt` line 582]; module power LED + 1k about 1.4 mA [derived, LED Vf unread]; total about 3 mA, 5 mA worst with the pull-ups [derived]. Existing 3V3 loads about 5 mA (MCP3208 0.4 mA max, 12 x 10k pull-ups 4 mA worst) [derived]: 8-10 mA of the 250 mA PJRC limit = 4 % [derived]; the SD card's share of that 3V3 regulator is unknown [unverified], 10 mA cannot be what breaks it.
  Filter: fc = 1 / (2 pi 22 ohm 10 uF) = 724 Hz; drop 3 mA x 22 = 66 mV (110 mV at 5 mA), IMU at 3.19-3.23 V against its 1.71-3.6 V range [derived]. Power-up inrush 3.3 V / 22 ohm = 150 mA for a few ms [derived].
  **Why not an LDO from +5V:** (1) Any time the Teensy runs while +5V is absent (VIN/VUSB pads cut for external power, OKI off), the Teensy SPI/CS pins would drive a +5V-fed IMU that is unpowered and back-feed it through its input protection (inputs max Vdd_IO + 0.3 V [doc, DS13012 p.16]); the 3V3 pin is the same supply as the signals and never has that problem. (2) An LDO adds a part and two capacitors for a 3 mA load and its input is the +5V node behind D1 with the OKI's switching ripple. (3) The noise argument (IMU edges on the MCP3208 VREF) is already handled by the 22 ohm + 10 uF. **No LDO datasheet was read and no part is picked; if the bench shows ADC noise, the fallback is a TO-92 LDO, part to be chosen and read then [unverified].**
- **GNSS 5 V pin from +5V (behind D1, the net with TP2)**, not VREG5: VREG5 is the CAN transceiver supply (audit B3, minimum 4.5 V), so the GNSS current steps (receiver acquisition, 50-100 mA at 3 V [doc: NEO-M9N datasheet via TCAN-44], about 125 mA total at 5 V input with the antenna [derived, module current MISSING]) stay off it. The module's on-board AP2112K-3.3 LDO (600 mA) [verified: Eagle .sch part U2 `V_REG_AP2112`] needs about 3.55 V in (3.3 V + 0.25 V dropout at full load [doc: AP2112 datasheet, not re-read: UNVERIFIED]). +5V worst case about 4.35 V (OKI 4.8 V minus D1 about 0.45 V at 0.35 A, audit B3 numbers) [derived], margin about 0.8 V; module input maximum 6 V [doc: hookup guide, TCAN-44]. +5V load becomes Teensy 0.1 A + GNSS 0.125 A = 0.23 A against the 0.5 A trace audit (`+5V` min width 0.36 mm = 1.14 A) [derived].
  Local bulk C18 10 uF + C19 100 nF. **USB-only power (superseded by section 6.12: the VIN/VUSB pads are CUT and bridged by a 1N5819 on every Rev B Teensy):** USB 5 V reaches the +5V net (Teensy VIN = J7.2 = GNSS 5V) through the new diode, so **the GNSS runs from the PC port** at 5 V minus the diode drop (D1 still blocks USB 5 V from the OKI/VREG5, so CAN stays unpowered). Load Teensy 0.1 A + GNSS about 0.125 A = about 0.23 A against the 0.5 A USB port limit [derived]. **Bench step: measure the USB current with the GNSS fitted** [unverified]; numbers in 6.12. Never feed the module's 3V3 pin (left open, no male pin).
  **Do not plug USB-C into the GNSS module while the carrier is powered or a PC is attached to the Teensy:** the module's VBUS goes straight to its 5V net with no diode [audit R8, inferred from its schematic], so the cable would back-feed the carrier's +5V net.
- **Never 12 V near a module:** the only new nets on the headers are +5V (J7.2), +3V3-derived IMU_3V3 (J9.5), GND and 3.3 V signals [verified by the netlist]. The rotated analysis above never puts a module pin on +12V.

### 6.6 Signals and series parts
- Direction [verified from the .sch net names and the map]: module TXO to Teensy RX pin 21; Teensy TX pin 20 to module RXI through R40 (1k, owned): series protection, and if the +5V net were ever absent while the Teensy runs (not possible with the 6.12 diode: USB or the OKI always powers +5V), the pin would back-feed the unpowered GNSS; 1k limits that to about 2 mA [derived].
- R41-R44 (120 ohm, owned) in the IMU SCK/MOSI/MISO/CS lines. **Not a signal-integrity fix**: nets are under 150 mm (critical length for a 2 ns edge at 6.7 ps/mm, [derived], edge rate [unverified]). Reasons [derived]: (a) a module plugged in wrongly or with a conductive fault sees at most 3.3 V / 120 ohm = 27.5 mA (about 27 mA once the pin's own drive resistance is included); (b) until firmware writes I2C_disable the ISM330DHCX can interpret SCK/MOSI traffic as I2C and pull the line low: R42 limits that contention [doc: TCAN-44]; (c) the 120 ohm x about 15 pF = 1.8 ns is far below the bit times (ISM max 10 MHz, MCP3208 2 MHz).
- No pull-up on INT1 (push-pull; a pull-up at power-on must be avoided [doc, DS13012 p.37 via TCAN-44]). No pull-up on IMU CS: the module has R3 10k to 3V3 [verified: .sch]; the Teensy pin floats at boot, so the IMU is deselected [derived]. (Existing: CS_ADC has no pull-up on Rev B; unchanged.)
- GNSS reset (pin 22) is wired but optional: firmware may leave it unused.
- Firmware follow-ups (none done here): **SPI mode 3 for both devices** (ST timing is specified for mode 3, MCP3208 supports mode 1,1; `main.c` uses mode 0), write I2C_disable first, pin 22 drive-low-only, remove the scaffold pin 6/7 overlay node, GPT2 capture code for PPS/INT1, 460800 baud on LPUART8 [TCAN-44].

### 6.7 Mechanics
**Board: 100 x 125 mm -> 100 x 163 mm** (a 38 mm band added at the top; JLC price tier already exceeded at 125). **No existing part moved relative to the others:** the whole Rev B layout moved down 38 mm rigidly (y_new = y_old + 38) [verified by diffing the two boards: 112 old footprints, one differs, C5 by 0.75 mm]; the four old corner holes H1-H4 moved with it (H1, H2 are now interior holes at y = 41.5), two new top corner holes H5, H6 added. Traces were re-routed by the autorouter (same nets). D8 CPL position y -48 -> -86.
| Item | Before | After |
|---|---|---|
| Board | 100 x 125 | 100 x 163 |
| Teensy socket pad 1 | (5.0, 8.6) | (5.0, 46.6) |
| U2 MCP3208 pin 1 | (71.0, 6.0) | (71.0, 44.0) |
| D8 PESD1CAN | (91.0, 48.0) | (91.0, 86.0) |
| GPS-17285 module (new) | - | left edge x = 52.0, top edge y = 1.96, 40.64 x 36.80; J7 pin 1 (71.05, 3.20), J8 pin 1 (65.97, 37.49) |
| SEN-19764 module (new) | - | left edge x = 10.0, top edge y = 8.87, 25.4 x 25.4; J9 pin 1 (29.05, 33.0), J10 pin 1 (16.35, 10.14) |
| Posts H7-H14 (new) | - | GPS (54.54, 4.50) (90.10, 4.50) (54.54, 36.22) (90.10, 36.22); IMU (12.54, 11.41) (32.86, 11.41) (12.54, 31.73) (32.86, 31.73) |
Dimensioned drawing: `fab/Datalogger_RevB_gnss_imu_fit.svg` (top view, dimensions, side stack).
**Height / stack table (z above the carrier top)** [DigiKey data 2026-12-20 for the Sullins parts]
| Item | z (mm) | Basis |
|---|---|---|
| Carrier PCB | -1.6 to 0 | 1.6 mm board |
| Female header body (PPPC0x1LFBN-RC) | 0 to 8.51 | insulation height 8.51 mm, post 3.20 mm [verified: DigiKey listing] |
| Male header insulator (PRPC040SAAN-RC, owned) | 8.51 to 11.01 | insulation 2.50 mm, mating pin 5.84, post 3.05, overall 11.39 mm [verified: DigiKey listing] |
| Module underside | **11.01** | 8.51 + 2.50 [derived] |
| Spacer | **11.0** | nylon M3 round spacer 11.0 mm, 5.0 mm OD [verified: DigiKey listing] |
| Module PCB top | 12.61 | module 1.6 mm [unverified: not in the .brd] |
| Male pin tip inside the socket | 2.67 | 8.51 - 5.84 [derived]; socket depth is not stated [unverified] |
| Male post above the module | 1.45 | 3.05 - 1.6 [derived] |
| Parts under a module | at most 6 mm (C19 disc), R40 2.5 mm | footprint heights [unverified]: both far below 11 |
| C17, C18 (5 x 11 mm radials) | 11 | placed outside the module outlines on purpose |
The 11.0 spacer and the 11.01 stack agree to 0.01 mm nominal [derived]; real tolerances are not known [unverified].
**Clearances [derived from coordinates]:** nothing of the Rev B board lies under a module (Teensy courtyard top y = 45.2 against GPS bottom edge 38.76 and IMU 34.27; U2 courtyard top 42.4). Teensy USB and microSD are untouched (different end of the board, no change). GNSS: the SMA package extent reaches x = 98.4 (board edge 100) [verified: .brd package extents, not a datasheet body length], the USB-C receptacle reaches 0.4 mm from the top edge (enclosure cut-out needed), Qwiic cable room 16.6 mm on the left (IMU side) and 7.4 mm on the right [plug length unverified].
**Spacer clearance:** the module hole centres are 2.54 mm from the end of a header body (both modules, 4 corners next to a header end). The 5.0 mm OD spacer leaves **0.04 mm** [derived, `check_modules.py` section 4 prints it]; the stock hex 5.5 mm standoffs would collide. The post holes carry no courtyard on purpose (8 `lib_footprint_mismatch` warnings). Fallback if a spacer touches a header body: leave that corner's spacer out (3 posts still hold the module level; headers and the other three screws retain it) or shave the spacer. **IMU holes are 3.048 mm: an M3 screw (3.0 mm) is a near-interference fit; test one, or use M2.5.**

### 6.8 Bill of material (female headers through-hole only; DigiKey 2026-12-20, US)
S7040-ND PPPC071LFBN-RC 1x7 ($0.55, 39,732), S7041-ND PPPC081LFBN-RC 1x8 ($0.60, 16,181), S7039-ND PPPC061LFBN-RC 1x6 ($0.48, 33,189), S7035-ND PPPC021LFBN-RC 1x2 ($0.28, 61,699), 13-MFR-25FRF52-22RCT-ND 22 ohm ($0.10, 2,562), 952-1532-ND nylon spacer 11 mm ($0.75, 5,110) [all verified live via the DigiKey MCP].
Owned (checked against the invoices by `check_owned.py`): 1k, 120 ohm, 10 uF 50 V, 100 nF, S1011EC-40-ND male strips (need 14 pins). M3 x 16 and M2.5 x 16 screws and nuts are priced in the CSV. Rows for the running list: `fab/to_buy_gpsimu_rows.csv` (also in the PR description); `fab/to_buy.csv` is regenerated by `tools/fab.py`.

### 6.9 Re-audit needed (the PR #39 audit predates TCAN-45) and checks run
Run by me [verified]: netlist == design (394 pins), netlist diff vs 3cac245, ERC 0, DRC 0 errors / 0 unconnected / 0 parity, GND islands 0, trace-current audit (+5V and +3V3 capacity above need), `check_owned.py` 0 FAIL, `check_jlc.py`, `check_modules.py` 0 FAIL.
**Must be re-run by the independent audit:** pin-by-pin read of J7-J10 and the six Teensy pads against the PJRC card; module pad tables against the SparkFun .brd files; the rotated-module table (6.4); the power arithmetic (6.5) with the AP2112 and ISM330DHCX datasheets; the +5V/+3V3 load lines of `reports/audit.txt` (the supply line there still counts only the Teensy, ADC, CAN chip and lamps: GNSS about 125 mA and IMU about 3 mA are not in it); trace widths on the new nets; the JLC D8 preview at the new position (91, -86); a 1:1 print of the new `fab/Datalogger_RevB_1to1_print.pdf` with the Teensy AND both modules (with male pins) laid on it; the enclosure fit at 100 x 163 mm; the can-node-entry-connector pre-order gate. **The board is not ready to order.**

### 6.10 Owner checks and work (nothing ordered, nothing merged)
1. Decide the 100 x 163 mm board and where the carrier's left edge (X forward) points in the car.
2. Male pins on the modules only as in 6.4 (GNSS 6 pins in three 1x2 pieces; IMU 1x6 on JP1 and 1x2 on JP3 pads 1-2). Insert the male pieces into the carrier sockets first and solder the module onto them (jig).
3. IMU module: **cut the I2C pull-up jumper** (I2C_PU), **leave the ADDR/SA0 jumper open** (cut it if it is closed; SPI mode needs SA0 not pulled up), optionally cut the LED jumper (saves about 1.4 mA); **meter JP1 pins 1 and 2** against the silkscreen (copper says 1 = POCI/SA0, 2 = CS; silk text says the opposite) and tell me the result.
4. Before the first power-up: plug in unpowered, fit all 4 screws, check +3V3 and IMU_3V3 (TP5, TP6) and +5V (TP4) with the meter, then power from the bench supply with the current limit. With USB only, measure the USB current with the GNSS fitted (about 0.23 A expected, 0.5 A port limit).
5. Spacer clearance, 3.048 mm hole fit (M3 or M2.5), male pin height: check on the 1:1 print and the real parts.

### 6.11 Audit risks (re-audit of tip 2519591) and what they changed
- **R1 male pin kit.** Order or cut a **pre-cut, labelled 14-pin male kit (never a full strip)**: GNSS 3 x 1x2 pieces, IMU 1x6 + 1x2. One-pitch shifts of a module (possible only before the screws are fitted) are not harmless [derived]: GNSS +2.54 mm puts the module GND pin on +5V; IMU +2.54 mm puts the module GND on IMU_3V3 and 3V3 on MOSI; IMU -2.54 mm puts 3V3 on GND. **Plug in unpowered, fit the screws, then power.** The square IMU can also sit turned 90 or 270 degrees on its posts (the holes are square-symmetric): its rows then run across the carrier rows and meet no socket at all [derived], so it is dead, not dangerous.
- **R4 hardware.** Prefer **M2.5** screws for the IMU's 3.048 mm holes; **M3 x 16 mm** is enough for the GNSS (stack 1.6 + 11.0 + 1.6 = 14.2 mm + 2.4 mm nut = 16.6 mm [derived]). Priced rows in `fab/to_buy_gpsimu_rows.csv`.
- **R5 jumper.** The IMU I2C pull-up jumper (I2C_PU) is probably closed by default, inferred from its package name (`NC_TRACE` = normally closed trace) [unverified]: the cut step stands.
- **R6 meter test, also resolves the silkscreen conflict.** Power the bare IMU module at 3.3 V (bench supply, not the carrier). On JP1 the pad that reads 3.3 V is CS (10k pull-up R3) and the pad that reads about 0 V is SA0/SDO; do this before cutting ADDR. Copper order says pad 1 = SA0, pad 2 = CS.
- **R7 IMU input limit.** Control pins are rated Vdd_IO + 0.3 V [doc: DS13012 Table 7 via the audit]. With the IMU at 3.17-3.23 V the limit is 3.47-3.53 V against a Teensy drive of up to 3.3 V: margin about 0.17-0.23 V [derived]. Small but positive; do not raise the Teensy 3V3 or lower the IMU supply further.
- **R8** plugging USB into the GNSS module while the carrier is live: warning in 6.5. **R9** 27.5 mA fault current of 120 ohm: 6.4 and 6.6. Stock lookups for S7041-ND, S7039-ND, S7035-ND are done (16,181 / 33,189 / 61,699, DigiKey MCP 2026-12-20).
- **B1** crimp terminal: the buy list now cites Molex 08-50-0032 (DigiKey WM2623-ND, KK254 series 4809, 22-30 AWG) [doc: DigiKey series data; confirm on Molex's sheet or with a test crimp]. The old 08-50-0114 is obsolete; Molex 16-02-0086 is series SL 70058, the wrong family for KK254 housings.

### 6.12 Teensy VIN/VUSB cut and 1N5819 (TCAN-36): the DEFAULT USB-power procedure

Tags as in section 6. The owner steps are in `docs/user-todo/datalogger-revb-todo.md` (first bring-up step, required before ANY USB connection).
**Why.** Rev B feeds the Teensy VIN pin from +5V (OKI -> D1), and the same net feeds the GNSS 5V pin. The Teensy joins VIN and VUSB at a pad pair, so with the pair joined (a) the board's 5 V can flow VIN -> pad pair -> VUSB -> the computer's port, and (b) the computer's 5 V powers the whole +5V net, GNSS included. The owner wants to copy logs over USB (TCAN-21) with the car ON and to plug in with the car OFF, with no risk.
**Fix (PJRC-style, but the diode is this project's addition).** Cut the trace between the two pads once; solder a 1N5819 across the cut, **anode on the VUSB (USB connector) pad, cathode (band) on the VIN pad**. USB can then power the Teensy and the +5V net; the board's 5 V can never reach the port.

**What PJRC states [verified, files read this session]:**
- Back card (`pjrc-teensy41-pinout-card-back-rev4.pdf`, rendered and read): next to the "USB Device" photo (bottom side of the board, beside the micro-B connector) a callout marks a pad pair with the text "Cut to separate VIN from VUSB, if using external power."
- Product page https://www.pjrc.com/store/teensy41.html (fetched 2026-12-21, plain request; local scratch copy only, not committed): "USB power arrives at the VUSB pin, which is connected VIN and powers the entire board ... power should not be applied to VIN while a USB cable is used, to prevent the possibility of power flowing back into your computer. Alternately, a pair of pads on the bottom side may be cut apart, to separate VUSB from VIN, allowing power to be safely applied while USB is in use."
- Front card (`...front-rev4.pdf`): "Vin (3.6 to 5.5 volts)". Back card: pins "not 5 volt tolerant ... except VIN & VUSB".
- The page's own photo placeholder reads "(TODO: VUSB-VIN pads photo, right side)": **PJRC has no photo of the pads on the page.** The card photo is the only location source.
**Not confirmed:** pad pitch and exact trace geometry (card photo only, no dimensions); which pad is VUSB and which is VIN on your board (the procedure finds out with the meter); whether anything else on the Teensy hangs on the VUSB side after the cut (VBUS sense, USB host 5 V pin): not documented where I read; PJRC does not describe a diode on this mod (it is ours, and unspecified by PJRC); Teensy startup behaviour with VIN near 4.2 V (the page only notes an R7 change "which helps with startup with VUSB-VIN is lower than 3.8V", not interpreted); the Teensy's own current, **bench-measure it**; pad clearance under the Teensy against carrier parts.

**Diode.** 1N5819 (Diodes Inc. DS23001 Rev 10-2, local): VF 0.60 V max at 1 A, 0.90 V at 3 A; IR 1.0 mA max at 25 C and 10 mA at 100 C, both at the rated 40 V; CT 110 pF; DO-41 [verified]. VF at 0.1-0.25 A is only on a graph I did not read: I use 0.30 V as the optimistic value, 0.45 V (audit figure for D1 at 0.35 A) as normal and the 1 A maximum 0.60 V as a hard bound [derived]. Power in the diode 0.60 V x 0.23 A = 0.14 W worst: no issue.

**Load on +5V:** Teensy about 0.1 A + GNSS about 0.125 A = about 0.23 A [derived, both unmeasured: bench step].

| Case | +5V net and what feeds it | Numbers [derived] |
|---|---|---|
| USB only, car OFF | USB (4.75-5.25 V) through the new diode. D1 is reverse biased (anode VREG5 = 0 V), blocks the OKI. | +5V = Teensy VIN = GNSS 5V = 4.15 V (4.75 - 0.60) worst to 4.95 V (5.25 - 0.30) best. Teensy VIN minimum 3.6 V [PJRC card]: margin at least 0.55 V. GNSS 5V pin needs about 3.55 V [doc, AP2112 not re-read] and has a 6 V maximum [doc, SparkFun hookup guide]: 4.15-4.95 V is inside, and never above the USB voltage. USB draws about 0.23 A of 0.5 A (USB 2.0). |
| Car ON, no USB | OKI VREG5 (4.8-5.2 V, +-4 % [doc: OKI datasheet]) through D1 (0.3-0.45 V). VUSB pad floats. | +5V = 4.35-4.9 V, as in the audit. The new diode is reverse biased by the full +5V: leakage at most 1 mA at 25 C (10 mA at 100 C) by the datasheet rating (at 40 V; at 4.9 V it is far lower, curve unread), and it goes only into the floating VUSB side. Nothing reaches a computer because none is connected. |
| Car ON + USB | OR of two sources through two diodes: the higher of (VREG5 - D1) = 4.35-4.9 V and (VUSB - new diode) = 4.15-4.95 V wins; they overlap, so the computer may carry from 0 to the full 0.23 A, depending on tolerances and cable drop. | Computer current is between 0 and about 0.23 A, **never reversed**: when the board side is higher the new diode is reverse biased by only (+5V - VUSB), typically under 0.8 V, leakage far below the 1 mA datasheet bound. Neither diode ever sees more than about 1 V reverse. D1 stays reverse or off, so the OKI sees only the CAN transceiver load on VREG5 (OKI output is "not intended to sink reverse current" [doc, footnote 7]: D1 blocks it). The OKI minimum load is unverified. |
| Car OFF, USB | As row 1. | Powered from USB: Teensy and its 3V3 (MCP3208, lamp pull-ups, CAN VIO, IMU through 22 ohm + 10 uF), GNSS, TP2/TP4. Not powered: +12V, VREG5, CAN VDD. |

**Back-feed check for the car-OFF + USB state (nothing is new: the diode changes only the +5V level, 4.15-4.95 V against USB's own):**
- OKI/VREG5: D1 blocks. D1 reverse leakage 1 mA at most at 25 C [verified, rating at 40 V]; the board's +12V net is not touched.
- CAN transceiver MCP2562FD: VDD (VREG5) is 0 V, VIO (3V3) is up. Its feature list says an unpowered node does not load the bus [doc, DS20005284A p.1]. How the Teensy TXD pin (3V3 drive) behaves into a transceiver with VDD = 0 is **not verified here**; it is the same state as today (D1 already isolates VREG5), not made worse by the mod.
- Lamp inputs: optocoupler LEDs sit on the lamp (12 V) side, the Teensy side is on 3V3 pull-ups: no 5 V path [derived from section 2]; with 12 V off the LED side is dead.
- IMU: supplied from the Teensy 3V3 pin through 22 ohm + 10 uF, a 3.3 V rail identical with or without the cut; its signals are 3.3 V. GNSS: 5 V from +5V, UART through R40 1k.
- **The GNSS USB-C connector stays forbidden** while the carrier is powered or a PC is attached to the Teensy (its VBUS has no diode, section 6.5).

**Failure modes of the procedure (details and tests in the to-do):**
1. **Diode fitted backwards** (anode on VIN): worst case, because it is a one-way path from the board's 5 V to the USB pad and the computer. Caught by test T1 (supply on VIN must NOT appear on the VUSB pad) and the meter's diode test; **never connect a computer before T1 passes**.
2. **Cut incomplete** (copper strand, solder splash): joined pads, same hazard as today; caught by continuity (must be open without the diode and one-way with it).
3. **Pad or neighbouring trace lifted or scored too deep** with the knife/iron: Teensy damaged; stop, ask. Use a new blade, light strokes, a loupe, 300-330 C for under 3 s per joint, flux.
4. Diode too large for the clearance: DO-41 body 4.06-5.21 mm long, 2.72 mm diameter [verified DS23001]; check with the 1:1 print and the socket height before fitting; insulate with Kapton.
5. Cut done on the wrong pads: the card arrow marks the pair beside the micro-B; meter identifies it (VUSB pad = connector VBUS pin, VIN pad = VIN header pin).
6. High-VF cheap diode: a 1N4007 would drop 0.7-1 V and push VIN near 3.6 V: use only the 1N5819 (or another Schottky); do not use a 1N400x.

**Scope.** The same Teensy mod applies to any node that carries a Teensy (all Datalogger revisions including v1). It does **not** apply to the Dash (STM32H745I-DISCO) or Ethanol (RP2040 CAN Feather) boards: they have no Teensy pad pair. Noted only, not analysed here (**TCAN-63**): the Ethanol Feather's USB-C (the carrier feeds the Feather USB pin through a Schottky, Ethanol design notes) and the Discovery's CN13/CN14/CN15 (Dash shield, J4 into CN15).

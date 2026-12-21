# Ethanol node carrier (TCAN-31): design notes

2-layer through-hole board, 108 x 76 mm, 1.6 mm, hand-built. The Adafruit RP2040 CAN Bus Feather (product 5724) plugs into
two female headers; a DFRobot DFR0971 (GP8403) DAC module is bolted on beside it. Tags: **verified** = read from a primary
source or measured by script, **doc** = a vendor statement, **estimate** = my calculation, **OPEN** = needs the owner or the bench.

## 1. What it does
12 V in (fused, reverse-protected, TVS) -> 5 V (OKI-78SR) feeds the Feather's USB pin through a Schottky. Continental flex-fuel
sensor connects at J2 (12 V from a PTC-protected branch, GND, signal) and its open-collector output is pulled up to 3.3 V,
clamped, and wired to the Feather's A0 (D5 spare tap fitted as footprint only). The Feather's I2C drives the DAC module;
the DAC output goes through 47 ohm to J3 (ECU) and is read back on A1 through a 22k/10k divider. CAN goes from J1 to J6 (3 short wires to the Feather's own terminal block). There is no ESD part on the carrier: the Feather
carries its own PESD1CAN on CAN_H/CAN_L at its terminal block [verified: Adafruit board file, part D1] (audit B1: the carrier's D9 was removed).

## 2. Sources (verified)
- Feather geometry/pinout: Adafruit's Eagle board file, extracted by `tools/extract_feather.py` into `docs/feather_pads.json`
  (sha256 in the file). `tools/check_feather.py` checks every socket pad name/net and position: worst deviation 0.064 mm.
- DFR0971: DFRobot dimension drawing (35 x 27 mm, two 3.1 mm holes 20 mm apart) and schematic; GP8403 datasheet.
- OKI-78SR-5/1.5-W36-C: Murata datasheet (LCSC-hosted copy rev C07): operating input 7-36 V, abs max 36 V (p.7) [verified]. The earlier note "starts at 6.5-7.5 V" is NOT in the datasheet and was removed.
- D3 1.5KE24A: breakdown 22.8-25.2 V at 1 mA, standoff 20.5 V, clamp 33.2 V at 45.2 A [verified: Vishay 15KE and Comchip 1.5KE tables, same JEDEC type; the Littelfuse PDF itself was not read]. The earlier "38.9 V at 38.6 A" was wrong (in the safe direction).
- RP2040 absolute maximum on GPIO/ADC pins is IOVDD + 0.5 V = 3.8 V (datasheet Table 643); +0.3 V is only the VIH maximum (Table 646). The earlier "p.616, IOVDD+0.3" was wrong.
- Independent pre-order audit (2026-12-20, agent report): the board is clean on ERC/DRC/parity/netlist, verdict READY AFTER THESE FIXES (B1-B4); applied in this revision, see section 6.

## 3. Decisions
| Decision | Why |
|---|---|
| DAC module powered from the Feather 3V3, not 5 V | its I2C pull-ups go to module VCC; 5 V would push 5 V into the RP2040 pins (doc) |
| 5 V rail only feeds the Feather USB pin through D1 | Feather's USB pin is also USB-C VBUS; the diode stops back-feed |
| Separate PTC F2 for the sensor | a shorted sensor lead should not blow the main fuse (estimate; a hard short may still blow F1 first: unproven, see 5.2) |
| R12 footprint in the sensor 12 V lead, fitted as a wire link | audit B2: lets a 100 ohm / 2 W resistor be fitted after the bench short test without a respin; default behaviour unchanged |
| J3 has a 4th contact "ECU 5 V reference" (R11's top end), R11 NOT fitted | audit B3: a bias resistor to the board's own V5 is dead exactly when the node is dead. Nothing connects to the ECU through this pin by default |
| D9 PESD1CAN deleted | audit B1: hand-soldered SMD (owner rule), the owned part is an EVVO part with unverified pinout, and the Feather already has its own PESD1CAN |
| Per-pin silkscreen on J1-J6 | audit B4: pin number + name; J5 reads VOUT1 / GND / VOUT0 so a swap is visible |
| 47 ohm in series with the ECU output | limits fault current into the ECU pin; value is an estimate |
| Clamp/bias parts (D8, ZD1, R10, R11, second tap R5/D6/D7) are footprints only | not populated until the ECU pin and DAC power-on output are measured |
| Single GND, ECU sensor ground on J3 pin 2 | OPEN: unverified for this ECU |
| Safety firmware is unchanged | ethanol send rate and fail-safe behaviour are not touched by this board |

## 4. Layout and checks
Router: Freerouting 60 passes, 0 unrouted. GND pours on both layers, solid pad connections, tracks sized by `tools/audit_pcb.py`
(IPC-2221, 10 C rise: 12 V/5 V nets 0.6-0.8 mm, about 1.6-2 A capacity vs 0.3 A needed). KiCad: ERC 0, DRC 0 errors,
0 unconnected, 0 schematic-parity issues. Remaining DRC items are silkscreen warnings only (silk overlap / silk over pads, fab clips them).
`sh tools/build_all.sh` rebuilds everything.

## 5. OPEN items (need you or the bench)
1. **GP8403 power-on output.** The datasheet does not state it. Bench test A1 in `docs/user-todo/hardware-todo.md`: what
   voltage does the ECU line show during boot? A node that powers up reading "E0" is the dangerous direction.
2. **CAN bus position: end of the bus (owner, 2026-12-06).** Keep the Feather's 120 ohm; do NOT cut its TERM jumper. Check the bus has exactly one other 120 ohm at its far end (about 60 ohm between CAN_H and CAN_L with power off).
3. **Sensor supply current:** 20 mA max continuous (Link ECU spec for the genuine Continental sensor, verified 2026-12-07); F2 MF-RHT050 holds 0.28 A at 85 C, 14x margin. Sensor max input is 18 V, below the D3 clamp (open).
4. **ECU input impedance and ground tie** (J3 pin 2), and whether the clamp/bias parts are needed.
5. (closed: D9 removed, the Feather's own PESD1CAN is the only CAN clamp.)
6. OKI-78SR behaviour during engine cranking: below its 7 V minimum operating input the 5 V rail is not guaranteed, the Feather and the DAC lose power and the ECU line goes to about 0 V (E0) until reboot. Bench D3.
7. Deutsch housings/wedges/contacts are OWNED (invoice 125791760). The crimp tool for the STAMPED Amphenol AT60/AT62-20-0222 contacts is UNVERIFIED (HDT-48-00 not confirmed to fit them): open question, do not buy blindly. One 4-way DTM only carries 12 V/GND/CAN; sensor and ECU use their own KK pigtails.
8. Case dimensions unknown: board size may need to change.

## 6. Pre-order audit fixes (TCAN-31, 2026-12-20) and what they change
Tags: [verified] read in a primary source, [doc] vendor statement, [derived] my calculation, [unverified] not established.

**Default fitted configuration = electrically identical to the audited design.** Netlist diff vs the previous commit is exactly: D9 removed; F2.2 moves to a new net SENSOR_12V_F with R12 (link) to SENSOR_12V; J3 gets pin 4 ECU_5V_REF; R11's top end moves from V5 to ECU_5V_REF (R11 still DNP). Nothing new connects to the ECU or to anything powered.

### 6.1 B1: D9 deleted
The board is now PCB-only with NO SMD part, everything is hand-soldered through-hole. [verified] the Feather has its own PESD1CAN on CAN_H/CAN_L (Adafruit .sch part D1). The owned SOT-23 PESD1CAN is an EVVO part (invoice line 44), its pinout is [unverified]; the 10 SOT23-to-DIP adapters still mean hand-soldered SMD.

### 6.2 B2: R12 series resistor footprint (axial, 12.7 mm pitch)
Between F2 pin 2 and J2 pin 1. Fitted as a WIRE LINK by default (zero change). Why: [doc] Bourns MF-RHT p.5 curve: MF-RHT050 trips in about 0.03 s at 10 A, under 0.01 s beyond 12-15 A. A hard short on the sensor 12 V lead is [derived] 14.8 V / (PTC 0.48-1.10 ohm + track + wire) = 9-25 A, so the PTC trips in roughly 10-30 ms, let-through about 2-3 A2s, the same size as F1's melting I2t of about 3.3 A2s [unverified: distributor table; the Schurter datasheet gave HTTP 403]. Which opens first is a coin flip until measured. If F1 wins, the node is dead, DAC 0 V, ECU sees E0 (lean). Fuse values are unchanged.
Bench decision (to-do): 14.5 V supply with a 5 A limit, short J2 pin 1 to pin 2, scope VIN_P and the DAC output. If F1 opens, fit 100 ohm / 2 W: hard short then limited to 14.8/100 = 0.15 A [derived], below F1 and below F2's 0.28 A hot hold; the sensor sees about 10 V at 12 V in (inside Link's 9-18 V) at its 20 mA [derived].
**Flag found while documenting this (not in the audit): in that hard-short case the resistor dissipates 14.8^2/100 = 2.2 W [derived], above a 2 W rating, and the PTC never trips (0.15 A < 0.5 A hold) so it would sit there until the fault is cleared. Fit a 3 W or larger part (the 12.7 mm footprint is for ~10 mm bodies: a bigger body means bent leads or a standing mounting).** Not verified: a specific part number.

### 6.3 B3: J3 4th contact "ECU 5 V reference"
J3 is now a 4-pin KK: 1 ECU_OUT, 2 GND, 3 ECU_OUT1 (spare), 4 ECU_5V_REF. R11 (bias to the ECU's own 5 V reference) hangs from pin 4 to ECU_OUT; R11 is NOT fitted. Why not V5: [doc] DFR0971 schematic: with no power the DAC output is about 0 V, R11 to the board's own V5 is dead exactly then, and D8 (anode ECU_OUT, cathode V5) would forward-conduct into a dead V5 rail and drag any bias down and back-feed the board. **D8 must stay DNP whenever R11 is fitted.** Any bias must also beat the always-present path to GND (R8 22k + R9 10k, the unpowered module output), so it must be well below about 30 k; the value and whether to fit it at all wait for bench D1/C1 (ECU pin with the node off, ECU input impedance, the ECU reference pin).
**Leave J3 pin 2 (GND tie, Risk 8) and pin 4 UNCONNECTED to the car until bench D1/C1 is measured**; pin 3 stays unconnected (channel 1 is not driven by firmware, Risk 9). Pin 4 not connected means R11 has no effect even if fitted.
**A dead node reads E0 (lean) to the ECU unless the bench shows a safe bias value.** Rely on the dash alert (node-lost warning) in the meantime. Hardware cannot fix this today.
Node-entry rule check: J1 is still the only connector bringing 12 V or CAN in, in the order 12 V, GND, CAN H, CAN L [verified: design.py]. J3 pin 4 would bring in at most the ECU's ~5 V reference, not 12 V. The Deutsch plan is unchanged (Deutsch carries only the J1 four wires; J3 has its own KK pigtail). New risk: J1 and J3 are both 4-pin KK 254, so the J1 pigtail (12 V, CAN) can be mis-plugged into J3, which would put 12 V on the ECU signal line through R6. Mitigation, no board change: label the pigtails, use different wire colours and lengths (J1 is at the left, J3 at the right of the bottom edge, 60 mm apart), keep J3's pigtail short. Hardware keying is NOT provided: if you want it, J3 should be a different connector family; tell me.

### 6.4 B4: silkscreen
Pin number and name next to every pad of J1 (+12V GND CANH CANL), J2 (+12V GND SIG), J3 (ECU GND SP 5VREF), J4 (+3V3 GND SCL SDA), J5 (VOUT1 GND VOUT0), J6 (CANL GND CANH). Pin 1 is also the square pad. The three bottom-edge connectors moved 2.5 mm up and F1/D3 moved to make room for the vertical labels; all other placement is unchanged and re-routed (0 unrouted).

### 6.5 What this is and is not
Checked by script: netlist == design.py (124 pins), ERC 0 errors, DRC 0 errors / 0 unconnected / 0 parity issues (silkscreen warnings only), Feather pad names/positions, regenerated Gerbers. Not hardware-tested. **A fresh independent re-audit of the changed files is still recommended before ordering** (the node-entry gate requires an auditor other than the author).

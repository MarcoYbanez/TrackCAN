# Ethanol node carrier (TCAN-31): design notes

2-layer through-hole board, 108 x 76 mm, 1.6 mm, hand-built. The Adafruit RP2040 CAN Bus Feather (product 5724) plugs into
two female headers; a DFRobot DFR0971 (GP8403) DAC module is bolted on beside it. Tags: **verified** = read from a primary
source or measured by script, **doc** = a vendor statement, **estimate** = my calculation, **OPEN** = needs the owner or the bench.

## 1. What it does
12 V in (fused, reverse-protected, TVS) -> 5 V (OKI-78SR) feeds the Feather's USB pin through a Schottky. Continental flex-fuel
sensor connects at J2 (12 V from a PTC-protected branch, GND, signal) and its open-collector output is pulled up to 3.3 V,
clamped, and wired to the Feather's A0 (D5 spare tap fitted as footprint only). The Feather's I2C drives the DAC module;
the DAC output goes through 47 ohm to J3 (ECU) and is read back on A1 through a 22k/10k divider. CAN goes through J1 to a
PESD1CAN clamp and then J6 (3 short wires to the Feather's own terminal block).

## 2. Sources (verified)
- Feather geometry/pinout: Adafruit's Eagle board file, extracted by `tools/extract_feather.py` into `docs/feather_pads.json`
  (sha256 in the file). `tools/check_feather.py` checks every socket pad name/net and position: worst deviation 0.064 mm.
- DFR0971: DFRobot dimension drawing (35 x 27 mm, two 3.1 mm holes 20 mm apart) and schematic; GP8403 datasheet.
- OKI-78SR-5/1.5-W36-C: Murata datasheet (via DigiKey copy). PESD1CAN: Nexperia datasheet (JLC-hosted copy).

## 3. Decisions
| Decision | Why |
|---|---|
| DAC module powered from the Feather 3V3, not 5 V | its I2C pull-ups go to module VCC; 5 V would push 5 V into the RP2040 pins (doc) |
| 5 V rail only feeds the Feather USB pin through D1 | Feather's USB pin is also USB-C VBUS; the diode stops back-feed |
| Separate PTC F2 for the sensor | a shorted sensor lead should not blow the main fuse (estimate; a hard short may still blow F1 first) |
| 47 ohm in series with the ECU output | limits fault current into the ECU pin; value is an estimate |
| Clamp/bias parts (D8, ZD1, R10, R11, second tap R5/D6/D7) are footprints only | not populated until the ECU pin and DAC power-on output are measured |
| Single GND, ECU sensor ground on J3 pin 2 | OPEN: unverified for this ECU |
| Safety firmware is unchanged | ethanol send rate and fail-safe behaviour are not touched by this board |

## 4. Layout and checks
Router: Freerouting 60 passes, 0 unrouted. GND pours on both layers, solid pad connections, tracks sized by `tools/audit_pcb.py`
(IPC-2221, 10 C rise: 12 V/5 V nets 0.6-0.8 mm, about 1.6-2 A capacity vs 0.3 A needed). KiCad: ERC 0, DRC 0 errors,
0 unconnected, 0 schematic-parity issues. Remaining DRC items are 33 silkscreen warnings (silk over pads, fab clips them).
`sh tools/build_all.sh` rebuilds everything.

## 5. OPEN items (need you or the bench)
1. **GP8403 power-on output.** The datasheet does not state it. Bench test A1 in `docs/user-todo/hardware-todo.md`: what
   voltage does the ECU line show during boot? A node that powers up reading "E0" is the dangerous direction.
2. **CAN bus position: end of the bus (owner, 2026-12-06).** Keep the Feather's 120 ohm; do NOT cut its TERM jumper. Check the bus has exactly one other 120 ohm at its far end (about 60 ohm between CAN_H and CAN_L with power off).
3. **Sensor supply current:** 20 mA max continuous (Link ECU spec for the genuine Continental sensor, verified 2026-12-07); F2 MF-RHT050 holds 0.28 A at 85 C, 14x margin. Sensor max input is 18 V, below the D3 clamp (open).
4. **ECU input impedance and ground tie** (J3 pin 2), and whether the clamp/bias parts are needed.
5. PESD1CAN is flagged by Nexperia as not for new design; a pin-compatible alternative may be better.
6. OKI-78SR behaviour during engine cranking (input sag below its 6.5-7.5 V start voltage).
7. Deutsch DT/DTM contacts need their own crimp tool; one 4-way DTM only carries 12 V/GND/CAN, so sensor and ECU need another connector.
8. Case dimensions unknown: board size may need to change.

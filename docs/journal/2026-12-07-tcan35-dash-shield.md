# 2026-12-07 TCAN-35: Dash shield for the STM32H745I-DISCO

Done overnight on the owner's instruction. Result in `PCB/Dash_Shield/`; design record `PCB/Dash_Shield/docs/design-notes.md`.

## What was built
Arduino Uno V3 shield: trunk tap J1 (12 V, GND, CAN H, CAN L), fused (F1 1 A T) and protected 5 V for the Discovery out of
a USB-A socket (cable to CN15, JP8 = USBPWR), separately fused (F2 2 A T) 12 V for the LCD adapter, CAN pass-through with
PESD1CAN and an optional terminator, two H11L1 inputs for RPM (D5/PA8/TIM1_CH1) and speed (D6/PE6/TIM15_CH2).

## Decisions made without the owner (flag these)
- **Discovery powered by 5 V into CN15, not 9 V into the Arduino VIN pin.** UM2488 6.4 limits VIN to 7-12 V and does not name
  the regulator behind it; no source found. CN15 is a documented 5 V input.
- **LCD adapter fed from the shield** through its own 2 A fuse, so the dash needs one trunk tap.
- The shield touches the Discovery only at 3V3/GND/D5/D6, so a header-pattern mistake cannot put 5 V or 12 V on a wrong pin.

## Sources read [verified]
UM2488 Rev 10 (local copy): 6.4 power inputs and JP8, figures 4/5 (Arduino connectors on the bottom side), table 8 (Arduino
pin map), table 17 (I/O assignment: PA8 = ARD_D5, PE6 = ARD_D6 only). onsemi H11L1M/L2M/L3M datasheet (VCC 3-15 V, IF(on)
max 1.6 mA, IF max 30 mA, VR 6 V). KiCad library: `MCU_Module:Arduino_UNO_R3` symbol and `Module:Arduino_UNO_R3_WithMountingHoles`
footprint (pin numbers match), `Isolator:H11L1`.

## Checks [verified]
Netlist == design, ERC 0, DRC 0 errors / 0 unconnected / 0 parity, GND connectivity 0 isolated groups.

## Open
Paper fit test, Discovery CAN connector pinout and termination, car tach/speed signal levels, Discovery current with the LCD.
Owner checklist: `docs/user-todo/dash-shield-todo.md`.

## Standard 12 V input block (owner rule, 2026-12-07)
Owner rule: every carrier and shield uses the Ethanol carrier's power block (J1 KK254 4-pin 12 V/GND/CAN H/CAN L -> F1 1 A T
5x20 in a Schurter 0031.8201 -> Q1 FQP47P06, drain in / source out, R1 10k gate-GND, D2 1N5245B gate-source -> D3 1.5KE24A ->
C1 100 uF 50 V + 100 nF -> regulator). Checked by script against `PCB/Ethanol_Carrier/tools/design.py`: same parts, MPNs and
connections on this board [verified]. Two footprints differ from the Ethanol carrier, not the parts: R1 at 7.62 mm lead pitch
(Ethanol 10.16 mm) and D2 on a DO-35 pad (Ethanol DO-41 pad); both kept from the v1 Datalogger, and DO-35 is the 1N5245B's
real package. Spares are interchangeable.
The shield adds one thing beside the block, not inside it: F2 (2 A T, same holder) taps J1's 12 V for the LCD adapter.

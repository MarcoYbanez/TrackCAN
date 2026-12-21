# 2026-12-07 TCAN-36: Datalogger carrier Rev B

Done overnight on the owner's instruction ("use your best judgment ... run all your tests ... place all the files I need to
submit to JLCPCB in a neat folder"). Result in `PCB/Datalogger_RevB/`; v1 (`PCB/Datalogger`) untouched.

## What was built
Rev B = v1 + input fuse F1 (1 A T 5x20 at J1) + 12 dash-lamp inputs (AC-input optocouplers, per-channel HI/LO jumper) +
MCP3208 channels 5-8 on J4 + PESD1CAN on CAN. Generated with the Ethanol-carrier toolchain (Python netlist -> KiCad 10
schematic -> board -> Freerouting -> DRC -> fab). Details: `PCB/Datalogger_RevB/docs/design-notes.md`.

## Decisions made without the owner (flag these)
- **Board grew to 100 x 125 mm** with new hole/connector positions; the ticket said to ask first. Reason: 16 new channels;
  the owner now plans a 3D-printed enclosure. Costs more at JLC than <= 100 x 100.
- **12 single LTV-814/EL814 instead of an "8-channel" part:** no 8-channel AC-input optocoupler found; the quad LTV-844 was
  out of stock (LCSC 2 pcs, DigiKey Canada 12-week backorder); EL814 13,480 in stock at LCSC. 12 = 9 lamps + 3 spares.
- AC-input parts + a 3-pin jumper per channel so each lamp can be high-side or low-side switched (unknown per lamp).

## Checks run [verified]
Netlist == design (347 pins), v1 diff (142 v1 pins unchanged, only intended changes), ERC 0, DRC 0 errors / 0 unconnected /
0 parity, GND connectivity 0 isolated groups, trace audit. DigiKey product pages could not be read (bot check), so DigiKey
stock is unverified; LCSC stock was read on 2026-12-07.

## Dead ends and fixes along the way
- v1's Teensy symbol marks unused pins as electrical type `no_connect`, so KiCad refused to net them: Rev B's library copy
  makes them bidirectional.
- Freerouting hugged the board edge (0.37 mm < 0.4 mm rule): fixed with a 1 mm no-track strip around the edge.
- GND-only-by-pour left two pads on isolated islands: Rev B routes GND as tracks too and adds stitching vias.
- Freerouting necks tracks to 0.125 mm at some pads; a post-step widens anything below 0.15 mm and the build re-routes
  with another pass count until KiCad's own DRC is clean (`tools/route_until_clean.sh`).
- Scaffold firmware overlay drives Teensy pin 7 (now lamp input 6) as an output: firmware to-do, not a board change.

## Open
Lamp high/low-side per lamp, OKI-78SR max input, USB + VIN on the Teensy, enclosure size. Owner checklist:
`docs/user-todo/datalogger-revb-todo.md`.

## Standard 12 V input block (owner rule, 2026-12-07)
Owner rule: every carrier and shield uses the Ethanol carrier's power block (J1 KK254 4-pin 12 V/GND/CAN H/CAN L -> F1 1 A T
5x20 in a Schurter 0031.8201 -> Q1 FQP47P06, drain in / source out, R1 10k gate-GND, D2 1N5245B gate-source -> D3 1.5KE24A ->
C1 100 uF 50 V + 100 nF -> regulator). Checked by script against `PCB/Ethanol_Carrier/tools/design.py`: same parts, MPNs and
connections on this board [verified]. Two footprints differ from the Ethanol carrier, not the parts: R1 at 7.62 mm lead pitch
(Ethanol 10.16 mm) and D2 on a DO-35 pad (Ethanol DO-41 pad); both kept from the v1 Datalogger, and DO-35 is the 1N5245B's
real package. Spares are interchangeable.

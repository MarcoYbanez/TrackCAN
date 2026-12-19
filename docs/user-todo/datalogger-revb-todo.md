# Datalogger Rev B to-do (TCAN-36)

Files: `PCB/Datalogger_RevB/fab/` (and a copy in `~/Documents/TrackCAN-JLCPCB-Orders/1_Datalogger_RevB/`).
Design record: `PCB/Datalogger_RevB/docs/design-notes.md`. Nothing has been ordered.

## Before ordering
- [ ] Print `Datalogger_RevB_1to1_print.pdf` at 100 % (no "fit to page") and lay your Teensy 4.1 on the socket rows: pins
      must line up (row spacing 15.24 mm). The board is 100 x 125 mm now (v1 was 100 x 72): check your enclosure plan.
- [ ] Upload `Datalogger_RevB_gerbers.zip` to JLCPCB: 2 layers, 1.6 mm, qty 5, any colour, HASL (lead-free) or ENIG,
      **PCB + assembly for ONE part (D8)**: assembly side top, upload the gerbers zip + `Datalogger_RevB_JLC_BOM.csv` + `Datalogger_RevB_JLC_CPL.csv`; extra cost about $13 (estimate, confirm in JLC's live quote). Check their Gerber viewer shows the outline, 4 corner holes and the silkscreen; then approve.
- [ ] Buy `fab/to_buy.csv`. Optocouplers: 12 x LTV-814 (DigiKey) or EL814 (LCSC C71046); either fits.

## Decide before ordering (audit TCAN-36)
- [ ] **D8 PESD1CAN (decided: JLC assembles it, LCSC C15771, extended part, stock 7634 on 2026-12-19):** before paying, (1) diode-test your own PESD1CAN parts (EVVO brand, not Nexperia):
      the common pin reads about 0.5-0.9 V to each of the other two pins in one polarity, open in the other, and pins 1-2 read open to each other; stop if another pin is the common one.
      (2) In JLC's 3D preview pin 3 (GND) must be on the single-pad side, CAN H/CAN L on the two-pad side; fix a 180 degree turn in JLC's CPL screen. See design notes 4a.
- [ ] **GNSS/IMU headers (owner decision pending, none added):** add to Rev B now (pins 15, 20, 21, 22, 37, 40) or accept flying wires / a Rev C. See design notes 4a.
- [ ] **CAN termination:** default is JP1 shunt NOT fitted; fit it only if this node is at a bus end.
- [ ] Buy list: 2 x MCP2562FD-E/P (DIP-8; the SOIC ones you own do not fit) and the 2 Sullins 1x24 female sockets (not on any invoice; skip only if you really hold them).

## Build and bring-up (bench supply, current limit 200 mA)
- [ ] Solder low parts first, then sockets, connectors, fuse holder, big capacitors. Teensy NOT in its sockets yet.
- [ ] 12 V on J1 (pin 1 = +12 V): about 10-20 mA. TP1 (+12V) about 11.9 V, TP2 (+5V) about 4.7 V (after D1). CAN VDD (U3 pin 3) is on VREG5 (before D1), about 5 V; repeat with CAN transmitting. CAN has no power on USB alone.
- [ ] Reverse the leads briefly: no current (Q1 blocks). Pull the fuse: nothing powers up.
- [ ] Firmware first: remove the scaffold `user { out-pin; in-pin; }` node from `DataLogger_Node/boards/teensy41.overlay`
      (it drives pin 7 = lamp input 6). Then fit the Teensy.

## Lamp inputs (one at a time, car ignition on)
- [ ] For each lamp: find the wire between the bulb and whatever switches it. Measure it with the lamp OFF and ON:
      - OFF about 0 V, ON about 12 V -> **high-side**: jumper on **1-2**.
      - OFF about 12 V, ON about 0 V -> **low-side**: jumper on **2-3**.
- [ ] Each Teensy input should read LOW only while its lamp is on. If the cluster is LED-based and a lamp glows faintly
      when it should be off, tell me (the 2.4-4 mA tap may be too much for that circuit).
- [ ] Wire the trunk from the same ignition-switched feed as the cluster (see the back-feed note in the design notes).

# Ethanol carrier to-do (TCAN-31)

Nothing has been ordered. Files: `PCB/Ethanol_Carrier/fab/` (gerbers zip, BOM, `to_buy.csv`). Details: `PCB/Ethanol_Carrier/docs/design-notes.md`.

- [x] CAN position: end of the bus, so leave the Feather TERM jumper alone. Check about 60 ohm between CAN_H and CAN_L, power off.
- [ ] Measure the case/space available; tell me if 108 x 76 mm will not fit.
- [ ] Bare boards: upload `Ethanol_Carrier_gerbers.zip` to JLCPCB as "PCB only" (no assembly), 2 layers, 1.6 mm. Check their viewer, then approve. (I do not place orders.)
- [ ] Buy what is on `fab/to_buy.csv` (search each MPN on DigiKey; none were verified in stock). Check the Verified/Owned column.
- [ ] Hand-solder, in this order: low parts, then J7/J8 sockets, then connectors, fuse holder, big capacitors.
- [ ] **Before the Feather or DAC are plugged in:** 12 V on J1 pin 1 (limit 100 mA): TP for 5 V reads 4.9-5.1 V, 3V3 test point 0 V. Reverse the leads briefly: no current.
- [ ] Bench tests A1-A8 in `hardware-todo.md`, especially **A1: DAC output voltage at power-on** (before any firmware runs). Do not connect J3 to the ECU until this is known.
- [ ] Continental sensor: confirm its pinout and supply current on the bench, then check the A0 waveform (50-150 Hz).
- [ ] Decide on populating the clamp/bias footprints after measuring the ECU pin.

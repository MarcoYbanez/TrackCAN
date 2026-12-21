# Ethanol carrier to-do (TCAN-31)

Nothing has been ordered. Files: `PCB/Ethanol_Carrier/fab/` (gerbers zip, BOM, `to_buy.csv`). Details: `PCB/Ethanol_Carrier/docs/design-notes.md`.

- [x] CAN position: end of the bus, so leave the Feather TERM jumper alone. Check about 60 ohm between CAN_H and CAN_L, power off.
- [ ] Measure the case/space available; tell me if 108 x 76 mm will not fit.
- [ ] Bare boards: upload `Ethanol_Carrier_gerbers.zip` to JLCPCB as "PCB only" (no assembly; the board has no SMD part), 2 layers, 1.6 mm. Check their viewer, then approve. (I do not place orders.)
- [ ] Buy what is on `fab/to_buy.csv` (search each MPN on DigiKey; the KK parts were checked on DigiKey on 2026-12-20, the rest were not). Lines with quantity 0 are not purchases (owned, confirm, optional). Capacitors C1/C2/C3/C4/C6 may already be owned (invoice 125791760): check the lead pitch first.
- [ ] Hand-solder (everything is through-hole), in this order: low parts, R12 link wire, then J7/J8 sockets, then connectors, fuse holder, big capacitors.
- [ ] **Before the Feather or DAC are plugged in:** 12 V on J1 pin 1 (limit 100 mA): TP for 5 V reads 4.9-5.1 V, 3V3 test point 0 V. Reverse the leads briefly: no current.
- [ ] Bench tests A1-A8 in `hardware-todo.md`, especially **A1: DAC output voltage at power-on** (before any firmware runs). Do not connect J3 to the ECU until this is known.
- [ ] **Continental sensor current (sizes F2, the 0.5 A PTC):** no published figure exists (journal 2026-12-06). Bench supply
      12.0 V, limit 200 mA, multimeter (mA) in series with sensor pin 1, pin 2 to ground, 2.2 kOhm pull-up from pin 3 to 5 V.
      Note the current at power-on and after 1 minute, then at 14.5 V. Send me the numbers.
- [ ] Continental sensor: confirm its pinout on the bench, then check the A0 waveform (50-150 Hz).
- [ ] Decide on populating the clamp/bias footprints after measuring the ECU pin.

## Pre-order audit fixes (2026-12-20): what changed and what you must do
The independent audit (READY AFTER FIXES) was applied: D9 deleted (board is now PCB-only, no SMD), R12 footprint added (fitted as a wire link, MUST be fitted), a 1-pin pad J9 "ECU 5 V reference" (R11 footprint only; J3 is still 3-pin), per-pin silkscreen. Details: `design-notes.md` section 6. **A fresh independent re-audit of the fixed files is still recommended before ordering.**

- [ ] Re-audit: ask for a fresh independent audit of this PR's files before you order (the fixes are checked by scripts only, not hardware-tested).
- [ ] Confirm you own the **Adafruit RP2040 CAN Feather (5724)** and a **Gravity 4-pin I2C cable** (or dupont wires) for the DFR0971: neither is on any invoice or on `to_buy.csv`.
- [ ] Deutsch housings, wedges and AT60/AT62-20-0222 contacts are already owned (invoice 125791760): do not re-buy. **Open question (unverified): which crimp tool fits the STAMPED Amphenol AT60/AT62 contacts.** Do not buy the HDT-48-00 until that is checked.
- [ ] J2, J3 and J5 are the same 3-pin KK family (J1 is 4-pin, so it cannot be mis-plugged into them): colour-code and tag the sensor, ECU and DAC pigtails so they are not swapped.
- [ ] **Before first power-up: check the R12 link wire is fitted** (a forgotten link leaves the sensor, J2 pin 1, without 12 V).
- [ ] Do NOT connect J3 pin 2 (GND tie), J3 pin 3 (spare channel) or J9 (ECU 5 V reference pad) to the car until bench D1/C1 is measured. R11 stays out; D8 stays out whenever R11 is fitted.
- [ ] Firmware for this carrier: build with `-DETH_DAC_READBACK=ON` (default is OFF). The carrier fits the readback divider; the readback is what catches a J5 swap (VOUT1 vs VOUT0) or a dead DAC.
- [ ] Before the first plug-in: check the pigtails against the silkscreen (J5 reads VOUT1 / GND / VOUT0; firmware writes VOUT0 = J5 pin 3). J2: identify your sensor pigtail's pins by measurement (sources disagree).

Bench steps from the audit (static checks are not hardware tests):
- [ ] **A1** DAC output at power-up, scope, ECU unconnected (J3 open). **A5** DAC I2C idle level. **A8** DAC output through a Feather reset (the "holds through reset" claim is [unverified]).
- [ ] Scope **TP4 (3V3)** during DAC module power-up: a dip would reset the RP2040 (MT3608 start-up current from 3.3 V not verified).
- [ ] **Sensor 12 V short test (decides R12):** 14.5 V bench supply, 5 A limit, short J2 pin 1 to pin 2, scope VIN_P and the DAC output (TP9). If F1 opens before F2: replace the link in R12 with a 100 ohm 3 W resistor, Yageo RSF3WSJT-73-100R (DigiKey 13-RSF3WSJT-73-100RCT-ND, 5.0 x 15.5 mm, in stock 2026-12-20; a hard short is 2.2 W, derived), then repeat the test. If F2 trips first and the node stays up: leave the link.
- [ ] **Hot A0 level:** heat the board to 60-75 C, check the SENSE_A0 high level stays above 2.0 V (1N5819 D4/D5 leakage, audit Risk 4). If it sags, do not fit D5.
- [ ] **D1** ECU pin with the node off; **C1** ECU input impedance and reference pin; decide R11 value (or none). **D3** cranking: capture the 12 V rail at the node (an E0 dip at every crank is expected below 7 V).
- [ ] CAN: about 60 ohm between CAN_H and CAN_L, power off.
- [ ] Sensor pigtail pinout by measurement, then the A0 waveform (50-150 Hz).
- [ ] 24 V jump start decision: the 1.5KE24A conducts in a sustained 24 V and the sensor's maximum input is 18 V: acceptable for a 12 V car (audit Risk 5), your call.
- [ ] Paper-print the PCB at 100% and compare with the real fuse holder (Schurter 0031.8201), KK housings and Sullins sockets (their footprints were not compared to datasheet drawings).
- [ ] Feather retention: it is held only by header friction. Add standoffs or a pad before it goes in the car (audit Risk 10).

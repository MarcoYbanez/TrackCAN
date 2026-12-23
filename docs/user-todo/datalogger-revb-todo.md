# Datalogger Rev B to-do (TCAN-36)

Files: `PCB/Datalogger_RevB/fab/` (and a copy in `~/Documents/TrackCAN-JLCPCB-Orders/1_Datalogger_RevB/`).
Design record: `PCB/Datalogger_RevB/docs/design-notes.md`. Nothing has been ordered.

## Before ordering
- [ ] Print `Datalogger_RevB_1to1_print.pdf` at 100 % (no "fit to page") and lay your Teensy 4.1 on the socket rows: pins
      must line up (row spacing 15.24 mm). The board is 100 x 163 mm now (v1 was 100 x 72; TCAN-45 added a 38 mm GNSS/IMU band): check your enclosure plan. With the Teensy, also lay your two modules (male pins fitted) on the print: spacer and header clearances.
- [ ] Upload `Datalogger_RevB_gerbers.zip` to JLCPCB: 2 layers, 1.6 mm, qty 5, any colour, HASL (lead-free) or ENIG,
      **PCB + assembly for ONE part (D8)**: assembly side top, upload the gerbers zip + `Datalogger_RevB_JLC_BOM.csv` + `Datalogger_RevB_JLC_CPL.csv`; extra cost about $13 (estimate, confirm in JLC's live quote). Check their Gerber viewer shows the outline, 4 corner holes and the silkscreen; then approve.
- [ ] Buy `fab/to_buy.csv`. Optocouplers: 12 x LTV-814 (DigiKey) or EL814 (LCSC C71046); either fits.

## Decide before ordering (audit TCAN-36)
- [ ] **D8 PESD1CAN (decided: JLC assembles it, LCSC C15771, extended part, stock 7634 on 2026-12-19):** before paying, (1) diode-test your own PESD1CAN parts (EVVO brand, not Nexperia):
      the common pin reads about 0.5-0.9 V to each of the other two pins in one polarity, open in the other, and pins 1-2 read open to each other; stop if another pin is the common one.
      (2) In JLC's 3D preview pin 3 (GND) must be on the single-pad side, CAN H/CAN L on the two-pad side; fix a 180 degree turn in JLC's CPL screen. See design notes 4a.
- [x] **GNSS/IMU headers:** added (TCAN-45): GNSS = SparkFun GPS-17285 on J7/J8, IMU = SparkFun SEN-19764 on J9/J10. **Not yet re-audited; not ready to order**: design notes section 6.9 lists the checks.
- [ ] **CAN termination:** default is JP1 shunt NOT fitted; fit it only if this node is at a bus end.
- [ ] Buy list: 2 x MCP2562FD-E/P (DIP-8; the SOIC ones you own do not fit) and the 2 Sullins 1x24 female sockets (not on any invoice; skip only if you really hold them).

## Build and bring-up (bench supply, current limit 200 mA)

### Step 0 (REQUIRED before any USB connection and before the Teensy goes in a socket): cut VIN/VUSB and fit a 1N5819
Why: with the two Teensy pads joined, the board's 5 V can flow into your computer and the computer's 5 V powers the GNSS and the whole +5V net. PJRC says to cut the pads ("Cut to separate VIN from VUSB, if using external power"); the **diode is our addition**. Result: USB can power the Teensy, the board's 5 V can never reach the computer. Analysis, numbers and failure modes: design notes section 6.12. Never plug a computer into the Teensy until T1 and T2 below have passed.
Tools: Teensy on its own on the bench (out of the carrier), multimeter with continuity and diode-test modes, fine hobby knife with a NEW blade, loupe or phone macro camera, soldering iron 300-330 C with a fine tip, 0.5 mm solder, flux, tweezers, Kapton tape, isopropyl alcohol, bench supply (KA3005DE). Part: 1x 1N5819 (you own 10 from DigiKey 125791760; Rev B itself uses 9, so this is the 10th: buy more if other boards need them). A USB power meter is optional: the bench supply's current display is enough.
- [ ] **A. Find the pads.** Flip the Teensy to the bottom side (SD card side). The pad pair is beside the micro-B connector, the spot marked "Cut to separate VIN from VUSB" on the PJRC back card (`TrackCAN-datasheets-local/pjrc-teensy41-pinout-card-back-rev4.pdf`). The PJRC page has no photo of it; the card photo is the only picture.
- [ ] **B. Identify each pad with the meter (nothing connected, continuity mode).** One pad beeps to the VIN header pin (and reads 0 ohm to it); the other beeps to the VBUS (+5 V) pin of the micro-B connector (pin 1 of the 5-pin micro-B; the card labels the line `VUSB`, with D- and D+ below it). Probe the connector's solder pin, not the shell. Mark with a pen dot: VUSB = anode side, VIN = cathode side. If they do not beep as described, STOP and ask.
- [ ] **C. Cut once.** Light strokes with the knife across the thin trace between the two pads, under the loupe, until you see bare board across the whole width. Do not touch the pads or neighbouring traces; stop the moment the gap shows. Clean the dust.
- [ ] **D. Check the cut.** Continuity between the two pads: **must NOT beep, and read open (OL) in both directions in ohms mode**. If it still beeps, cut again (a copper strand). Do not solder anything until it is open.
- [ ] **E. Solder the diode.** The **band (cathode) goes to the VIN pad, the plain end (anode) to the VUSB pad**. Pre-tin each pad, bend and trim the leads to the pad spacing (DO-41 body 4.1-5.2 mm long), lay it flat, solder each lead under 3 s, flux. Check the body does not touch other pads. Do NOT bridge the cut with solder.
- [ ] **F. Orientation check with the meter (diode-test mode).** Red lead on the VUSB pad (anode), black on the VIN pad: reads about 0.15-0.4 V. Swapped: OL. If it is the other way round, the diode is backwards: unsolder it, turn it, and repeat F. Look at the band against your pen dots again.
- [ ] **G. Insulate.** Kapton over the diode and pads (keep the pins clear), so it cannot touch the carrier's parts or socket pins. Do the 1:1 print check first that the diode clears everything under the Teensy.
- [ ] **T1 (bench supply, nothing connected to the micro-B): the key safety test.** Set 5.0 V, current limit 150 mA. Plus to the Teensy VIN pin, minus to a GND pin. Teensy lights. **Measure the VUSB pad (the diode's anode) to GND: must read about 0 V (a few mV, at most 0.1 V).** If it reads about 4.5-5 V the diode is backwards or the cut is still joined: **NO-GO, switch off, fix.** Supply current at this point: write it down (Teensy alone; I expect about 0.1 A, unmeasured).
- [ ] **T2 (still on the bench, supply off first).** Move plus to the VUSB pad (the diode's anode lead), minus to GND, set 4.75 V (worst-case USB), limit 150 mA. The Teensy must start (LED on). VIN pin reads about 4.1-4.5 V; limit 3.6 V. **If the Teensy does not start, NO-GO.** Then 5.25 V: VIN rises about 0.3-0.45 V below it, Teensy fine.
- [ ] **T3 (Teensy in the carrier, GNSS fitted, unpowered 12 V).** First power with a **5 V USB charger or the bench supply on USB with limit 400 mA**, not your computer: TP4 (+5V) 4.1-4.95 V, TP5 (+3V3) 3.3 V, TP6 about 3.2 V, current about 0.23 A (above 0.35 A: stop and tell me). U3 pin 3 (CAN VDD) reads about 0 V (expected: CAN has no power on USB alone).
- [ ] **T4 (car-ON case, bench 12 V instead of the car, limit 200 mA, with T3's USB source still connected).** Both on: TP4 stays 4.15-4.95 V, the USB source current is between 0 and 0.23 A, and the **USB source voltage must not rise above its set value** (with a charger/bench supply that cannot sink, a rise means current is flowing back into it: NO-GO). Switch 12 V off and on, USB stays up. Then USB off, 12 V only: TP4 4.35-4.9 V, as before.
- [ ] **Only now connect the computer**, first with the car's 12 V off, then with it on, watching TP4.

| Check | Go | No-go |
|---|---|---|
| D (cut open, no diode) | OL both ways, no beep | any beep or reading |
| F (diode test) | VUSB pad (+) to VIN pad (-) 0.15-0.4 V; reverse OL | reverse conducts, or both OL |
| T1 supply on VIN | VUSB pad about 0 V | VUSB pad above 0.5 V |
| T2 supply on VUSB at 4.75 V | Teensy starts, VIN about 4.1-4.5 V | no start, or VIN below 3.6 V |
| T3 USB only | TP4 4.1-4.95 V, about 0.23 A | above 0.35 A, or TP4 below 3.6 V |
| T4 both | USB voltage does not rise, USB current 0 to 0.23 A | USB voltage rises, or TP4 above 5.3 V or below 4.1 V |
Same mod for any Teensy on any node (all Datalogger revisions). It does not apply to the Dash and Ethanol boards (no Teensy); their USB paths are TCAN-63, not analysed here.

### Bring-up proper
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
- [ ] **OPT10 = parking lights (dims the dash, TCAN-83).** Tap the wire that feeds the parking/tail lamps: 0 V with the lights
      off, a steady 12 V with them on. Do NOT use the cluster illumination wire: the car's dimmer knob changes its
      voltage. I have not looked up the wire colour. Find it with the meter. Jumper as above (12 V when on = 1-2).
- [ ] Wire the trunk from the same ignition-switched feed as the cluster (see the back-feed note in the design notes).

## GNSS and IMU modules (TCAN-45; design notes section 6)
- [ ] Buy (rows in `PCB/Datalogger_RevB/fab/to_buy_gpsimu_rows.csv`): 1x7, 1x8, 1x6, 1x2 female headers (Sullins PPPC...LFBN-RC, S7040/S7041/S7039/S7035-ND), 2 x 22 ohm, 8 nylon spacers 952-1532-ND (M3, 11.0 mm); 4 x M3 x 16 screws + nuts (GNSS), 4 x M2.5 x 16 screws + nuts (IMU), priced in the CSV. Male pins come from your S1011EC-40-ND strips.
- [ ] **Order or cut a labelled 14-pin male kit, never a full strip** (a full strip on the IMU JP3 row does NOT stop the module seating: the extra pins hang in air). One-pitch shift before the screws: GNSS +2.54 puts module GND on +5V; IMU +2.54 puts GND on IMU 3V3 and 3V3 on MOSI; IMU -2.54 puts 3V3 on GND. Plug in unpowered, fit screws, then power.
- [ ] **Male pins ONLY where listed (this is the key: a module turned 180 degrees would otherwise connect +5 V to a GNSS I/O pin or short the IMU supply):**
      GNSS top row pads 1, 2, 5, 6 (GND, 5V, RXI, TXO) and bottom row pads 1, 2 (PPS, RESET); nothing else. IMU: JP1 pads 1-6 and JP3 pads 1-2.
      Put the male pieces in the carrier sockets and solder the module onto them (the carrier is the jig).
- [ ] **IMU module jumpers:** cut the I2C pull-up jumper (probably closed by default), leave the ADDR (SA0) jumper open, optional: cut the LED jumper. Meter test first: power the bare module at 3.3 V; CS pad reads 3.3 V, SA0 pad about 0 V (this also settles the JP1 silkscreen conflict).
- [ ] **IMU pad check (open conflict):** with a meter, find which JP1 pad (top view with the JP1 row at the bottom edge: pad 1 is the right-most pad, pad 6 = GND the left-most; copper order) is CS and which is POCI/SDO. The copper says pad 1 = POCI/SA0, pad 2 = CS; the silk text says the opposite. Report the result before powering.
- [ ] Spacers: the 5.0 mm spacers clear the header bodies by only 0.04 mm. Test-fit on the 1:1 print. Use M2.5 screws for the IMU (3.048 mm holes), M3 x 16 for the GNSS.
- [ ] Assembly order: plug the modules in UNPOWERED, fit all 4 screws and nuts per module, then check TP4 (+5V), TP5 (+3V3) and TP6 (IMU 3V3, about 3.2 V) before and after plugging in. With USB only the GNSS runs from the PC port through the Step 0 diode (the Teensy VIN/VUSB pads are cut and bridged by the 1N5819): measure the USB current with the GNSS fitted (about 0.23 A expected; T3 already does this). **Never plug USB-C into the GNSS module while the carrier or a PC is connected** (its VBUS has no diode and back-feeds +5V).
- [ ] Enclosure: USB-C cut-out at the GNSS top edge, SMA at the right edge (SMA reaches x = 98.4 mm), Qwiic cables left and right; the IMU arrows show X = front, Y = left, Z = up when the carrier's left (Teensy USB) edge points at the car's front. At bring-up: 1 g on +Z at rest.
- [ ] Firmware follow-ups (not in this PR): SPI mode 3 for both ISM330DHCX and MCP3208 (main.c uses mode 0), write I2C_disable first, GNSS UART 460800 on pins 21/20, PPS pin 40 and INT1 pin 15 capture, reset pin 22 drive-low only.

# Dash service port: owner bench checklist (TCAN-63, design only)

Nothing here is built. Full reasoning and go/no-go table: `docs/journal/2026-12-21-tcan63-dash-service-port.md` section 6. Use the KA3005DE with a 1.5 A limit on the shield's J1 for every dash power-up.

- [ ] Read the JP8 silkscreen on the Discovery (the names of its five positions) and say whether JP6 exists. UM2488 lists CN15 as "USBPWR" but its JP8 figure has no such label.
- [ ] Step 0, dash unpowered: for each JP8 position, meter continuity from CN15, CN14 and CN13 VBUS (pin 1) to the +5 V net. Write the table in the journal. Stop if CN13 VBUS reaches +5 V at the CN15 position.
- [ ] Decide to buy the Olimex USB-ISO (DigiKey 1188-1019-ND) and a second Cvilux DH-20M50057 cable (2987-DH-20M50057-ND). Never wire anything to the Olimex DC jack.
- [ ] Make the data cable: cut the VBUS (red) wire of the second Cvilux cable, insulate both ends, meter that A-plug VBUS to micro-B VBUS is open and D+/D-/GND are continuous. Label it.
- [ ] Isolator alone: barrier open (megohms) between laptop side and device side; DC jack not reachable.
- [ ] Laptop unplugged, dongle plugged into CN13: measure CN13 D+ voltage and current (back-drive into the isolator).
- [ ] Laptop unplugged, dongle plugged into CN13: measure CN13 D+ voltage and current (back-drive into the isolator).
- [ ] Also meter shell-to-shell across the isolator (device-side to laptop-side): must be open.
- [ ] Dash on its own 12 V: record baseline current and rails; plug the dongle into CN13: supply current and 5 V rail must not change; CN13 VBUS about 0 V.
- [ ] Hot-plug 50 times, a 13.8 V to 6 V dip while plugged, short D+/D- for 10 s: no reset, no flicker.
- [ ] Ground current in the cable with the laptop on its charger (about 0 expected).
- [ ] Repeat in the car, engine off, running, and a start, only after all of the above pass.
- [ ] Never connect CN14 (ST-LINK) in the car.

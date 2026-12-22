# Dash service port: owner bench checklist (TCAN-63; firmware tickets TCAN-65 to TCAN-71)

Nothing here is built. Full reasoning and go/no-go table: `docs/journal/2026-12-21-tcan63-dash-service-port.md` section 6. Use the KA3005DE with a 1.5 A limit on the shield's J1 for every dash power-up.

- [ ] Find JP8 and read its silkscreen (TCAN-64). **What JP8 is:** a jumper header on the STM32H745I-DISCO that selects where the board's 5 V comes from (UM2488 Table 4, page 13, draws it with five positions: CHGR, E5V, POE5V, USBFS, STLK; section 6.4 on page 11 says "USBPWR" for CN15, which is not one of those labels, hence the open question). It is a row of pins with one black jumper cap sitting on one position, next to the printed text "JP8" on the board. **How to find it:** dash unpowered, board face up, slowly sweep a phone flashlight and look for the text "JP8" (zoom the phone camera; the text is small and may be under the LCD cable or the shield). Then take two photos: one wide shot of the whole board with the shield removed or lifted if needed, and one close-up of JP8 straight from above showing the printed labels and which pin pair the jumper cap covers. Compare with the Table 4 figure in `assets/documentation/um2488-stm32h745.pdf` page 13. Send both photos and write down the label next to each position; do not guess a name. Also say whether JP6 exists.
- [ ] Check the Samsung laptop charger: two prongs or three (earthed)? Photo of the brick label is enough. It decides the ground-loop scenario (journal section 3.2); the isolator is used either way.
- [ ] Step 0, dash unpowered: for each JP8 position, meter continuity from CN15, CN14 and CN13 VBUS (pin 1) to the +5 V net. Write the table in the journal. Stop if CN13 VBUS reaches +5 V at the CN15 position.
- [ ] Buy approved 2026-12-21 (on `to-buy.csv`, upload via `~/Documents/TrackCAN-DigiKey-Orders/digikey_order_upload.csv`): Olimex USB-ISO (1188-1019-ND, full speed 12 Mbit/s, fine for CDC and the CAN gateway) and a second Cvilux DH-20M50057 cable (2987-DH-20M50057-ND). Never wire anything to the Olimex DC jack. Claude does not place orders.
- [ ] Make the data cable: cut the VBUS (red) wire of the second Cvilux cable, insulate both ends, meter that A-plug VBUS to micro-B VBUS is open and D+/D-/GND are continuous. Label it.
- [ ] Isolator alone: barrier open (megohms) between laptop side and device side; DC jack not reachable.
- [ ] Laptop unplugged, dongle plugged into CN13: measure CN13 D+ voltage and current (back-drive into the isolator).
- [ ] Also meter shell-to-shell across the isolator (device-side to laptop-side): must be open.
- [ ] Dash on its own 12 V: record baseline current and rails; plug the dongle into CN13: supply current and 5 V rail must not change; CN13 VBUS about 0 V.
- [ ] Hot-plug 50 times, a 13.8 V to 6 V dip while plugged, short D+/D- for 10 s: no reset, no flicker.
- [ ] Ground current in the cable with the laptop on its charger (about 0 expected).
- [ ] Repeat in the car, engine off, running, and a start, only after all of the above pass.
- [ ] Never connect CN14 (ST-LINK) in the car.

Decisions 2026-12-21: no physical arming switch (plug and play, CAN-data interlocks), whole system off with the key off, VBUS never wired, in-car update wanted: journal section 9.

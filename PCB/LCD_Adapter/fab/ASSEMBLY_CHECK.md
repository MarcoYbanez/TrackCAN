# Assembly check: compare with JLC's preview before paying

JLC's preview draws a pin-1 dot (ICs, connectors) or a polarity mark (diodes, the electrolytic) on each part.
Every row below must match it. If one is wrong, rotate that part in JLC's editor (90/180/270) until it matches.
A reversed **D1** (reverse-polarity diode) or **D2** (TVS) is the costly one: check those two first.

Position: board coordinates in mm, origin = top-left corner of the board, +x right, +y down (top view).

| Part | Value | LCSC | Position (x, y) | KiCad rot | JLC rot (CPL) | What must match |
|---|---|---|---|---|---|---|
| C1 | 47uF 50V | C72523 | (20.5, 50.6) | 0 | 180 | electrolytic: PLUS (pad 1) on the **left** side of the part |
| D1 | SS56 | C65009 | (12.6, 41.6) | 180 | 180 | diode: CATHODE (pad 1, the bar side) on the **right** side of the part |
| D2 | SMCJ24A | C151903 | (10.8, 48.8) | 90 | 90 | diode: CATHODE (pad 1, the bar side) on the **bottom** side of the part |
| D3 | SS56 | C65009 | (20.6, 45.0) | 0 | 0 | diode: CATHODE (pad 1, the bar side) on the **left** side of the part |
| D4 | SS56 | C65009 | (10.0, 13.0) | 90 | 90 | diode: CATHODE (pad 1, the bar side) on the **bottom** side of the part |
| J1 | DISCO U33 (40P 0.5mm) | C262674 | (44.0, 48.8) | 0 | 0 | FPC: pin 1 at the **left** end of the contact row; the cable enters from the board **bottom** edge, contacts down |
| J2 | ET088BA01-GL (60P 0.5mm) | C262678 | (43.0, 7.2) | 180 | 180 | FPC: pin 1 at the **right** end of the contact row; the cable enters from the board **top** edge, contacts down |
| Q1 | 2N7002 | C8545 | (7.8, 28.0) | 0 | 270 | transistor: pin 1 (gate) at the **top** of the part |
| U1 | SN65LVDS93ADGGR | C131728 | (48.0, 27.0) | 90 | 0 | IC: pin 1 at the **bottom-left corner** of the part |
| U2 | TPS61194PWPR | C2678565 | (17.0, 19.0) | 90 | 0 | IC: pin 1 at the **bottom-left corner** of the part |
| U3 | LMR16006XDDCR | C87080 | (22.2, 38.5) | 0 | 180 | IC: pin 1 at the **top-left corner** of the part |
| U4 | TPS22918DBVR | C131941 | (15.8, 33.0) | 0 | 270 | IC: pin 1 at the **top-left corner** of the part |
| U5 | SN74LVC2G34DBVR | C347589 | (34.0, 15.6) | 0 | 270 | IC: pin 1 at the **top-left corner** of the part |

Hand-soldered (not in the JLC order, see HAND_SOLDER.csv): J3 (12 V in: pin 1 = +12 V, marked on the board),
JP1, JP2, JP3 (2-pin headers, no polarity).

Non-polarised, no check needed: all resistors and ceramic capacitors, L1, L2.

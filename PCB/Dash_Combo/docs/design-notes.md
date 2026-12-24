# Dash combo board (TCAN-86)

One 96 x 88 mm, 4-layer board that replaces the LCD adapter (TCAN-59/62) and the Dash shield (TCAN-35/38/85), so that the Discovery and
everything else lie side by side behind the 8.8" screen. Box depth 36.6 mm instead of 58 mm (`assets/3D Prints/dash_thin.py`). 36.6 mm is a
lower bound until the heights in section 7 are measured. **Not ordered, not built, not independently audited.** Do not call it ready to order
before the gate in the can-node-entry-connector skill has passed.

`tools/design.py` is the source: parts, nets, sheets. References below 100 come from the shield, 101 and up from the LCD adapter (+100).

## 1. Power

| Branch | Path | Limit |
|---|---|---|
| Car | J1 -> F1 1 A -> Q1 (reverse) -> +12V, D3 clamp | Discovery + fan + J11 |
| Discovery | U1 LMR16010, 7.27 V -> J2 pin 9 -> CN3 pin 8 (VIN), JP8 on E5V | no USB power cable |
| Fan | F3 0.5 A resettable -> U4 LMR16010, 12.0 V -> J7 pin 1 | a shorted fan cannot take the board down |
| Screen | J1 -> F2 2 A -> D101 -> D102 -> 3.3 V buck and backlight boost | own fuse, as before |

- VIN must be 7-12 V and stays under 11.5 V [UM2488]. 7.27 V keeps the Discovery's own linear 5 V regulator as cool as possible.
- The linear 12 V fan regulator and its heat sink are gone. Below about 13 V battery the fan rail follows the battery.
- U1 and U4 share one layout cell; `tools/audit_pcb.py` fails if a switching or feedback part drifts away from its chip.

## 2. Plugs

One car plug only: J1 = 12 V, GND, CAN H, CAN L (KK, to the flying Deutsch). JP1 = CAN termination, open.
**J1 and J7 are both 4-pin KK: read the label before plugging.** J7 pin 1 is 12 V too, so a swap feeds 12 V into the fan output: use a different housing colour.

J2 to the Discovery (16-pin Micro-Fit, about 100 mm of wire):

| Pin | Net | Discovery | Pin | Net | Discovery |
|---|---|---|---|---|---|
| 1 | 3.3 V | 3V3 | 9 | 7.3 V | VIN |
| 2 | GND | GND | 10 | GND | GND |
| 3 | fan PWM | D3 | 11 | CAN H | FDCAN1 header |
| 4 | RPM | D5 | 12 | CAN L | FDCAN1 header |
| 5 | speed | D6 | 13 | board temperature | A0 |
| 6 | fan tach | D10 | 14 | panel temperature | A1 |
| 7 | spare | A2 | 15 | spare | D0 |
| 8 | spare | A3 | 16 | spare | D1 |

## 3. Expansion

- J10 (empty holes, through-hole): 3.3 V, GND, A2, A3, D0, D1. Two analog-capable pins plus one UART or four digital pins. **3.3 V only, no protection.**
- J11 (empty holes): fused and protected 12 V, 0.3 A at most; it shares F1 with the Discovery and the fan.
- Both are outside the fan area and have about 15 mm of height. More nodes go on the CAN trunk, not on this board.

## 4. Screen signals

- Flex U33 -> J101: L shape in one plane, longest conductor 110 mm (`tools/gen_flex.py`, checks its own pin order against the board).
- `tools/sim_rgb_link.py`: no false clock edges and data settles in 9 ns of 12.3 ns at 111 mm. **R111/C121 must be fitted** (they are).
- The simulation shows up to 2.5 V overshoot on the data lines without the chip's clamp diodes (same on the 80 mm design). Firmware: set the LCD
  pins to medium speed (tr 2.8 ns at 10 pF, 4.2 ns at 30 pF, DS12923 table 62), then look at LCD_CLK (TP108) with the scope.
- J102 pad n = panel pin 61 - n because panel pin 1 is on the left seen from the back (datasheet 6.1/6.2) and J102 pad 1 is on
  the right. `tools/check_mech.py` derives this from positions, `tools/check_pinmaps.py` checks all 60 nets.
- U33 is on the screen side of the Discovery, pin 1 at the STMod+ end [UM2488 figures 4, 5, 9], which is the left end in the box.
- LVDS pairs are laid by `tools/route.py` before the router starts: top layer, no vias, over a whole ground plane (In1).

## 5. Air

Air enters at the end far from the fan, crosses the Discovery, then this board, and leaves through the fan in the back. A second path runs behind the
screen and rises between the two boards. `dash_thin.py` prints an **estimate** (typical loss factors, a weak 60 x 10 mm fan, not a simulation): 3.8 CFM,
7 C warmer at the outlet with 13 W. Seal the Deutsch cable window with a grommet or foam: it is next to the fan and would short-cut the air.
With no PWM signal the fan runs at full speed.

## 6. Checks (all in `tools/`, run on the final files)

`tools/build.sh` runs them: netlist, ERC, DRC with parity, pin maps against the datasheets, circuit limits, layout audit, mechanics, signal
simulation, supply sequence, invoices, JLC stock.

## 7. Not verified

1. Discovery heights: screen side assumed 4 mm (solder stubs, JP8, CN5), Ethernet jack 13.5 mm.
2. U33 pads: 40 contacts, 0.8 mm pitch, 31.80 mm over the outside [owner, calipers 2026-12-24]. Pad about 0.50 mm wide, 0.30 mm gap, 2.5 mm showing, 0.7 mm of it past
   the old ribbon [scaled from the owner's close-up by the 0.8 mm pitch, +-0.05 mm]; any part under the old film is unseen. Flex fingers are 0.40 x 2.0 mm to suit.
   U33 position on the board is scaled from UM2488 figure 4 (+-0.5 mm).
3. Right-angle KK plugs: checked against Molex SDA-7478 and 26950000-SD (2026-12-24). Holes match; gaps between the seated plugs are only 0.3-0.5 mm.
4. The panel ribbon fold: 1-2 mm of slack by calculation. Try it with a paper strip before ordering.
5. Discovery 5 V regulator temperature at 7.27 V: estimated 108 C at 60 C box air and 0.35 A, 128 C at 0.5 A (limit 125 C). Measure the current first.
6. XUNPU connectors are rated from -25 C. The LM/LMR parts and capacitors are not automotive grade.
7. 4-wire 60 x 60 x 10 mm 12 V fan: none found in stock. A 2-wire fan works on J7 pins 1 and 2 at full speed, without speed control.
8. JLC part rotations: compare `fab/ASSEMBLY_CHECK.md` with the preview.

Low stock at JLC on 2026-12-24, with same-footprint fallbacks from the JLC catalogue: U102 TPS61194PWPR C2678565 (39 left), fallback
TPS61194PWPRQ1 C485994 (15 left); D3 1.5SMC24A Littelfuse C1975264 (73 left), fallback Vishay 1.5SMC24A-E3/57T C1983063 (124 left).

## 8. Bench, in this order

1. Bench supply 12 V, 0.2 A limit, nothing connected but J1: TP2 7.3 V, TP4 12 V, then reverse the leads: nothing may flow.
2. Same at 9 V and 14.8 V.
3. Discovery on J2, JP8 on E5V: current and the temperature of its 5 V regulator after 20 minutes.
4. Fan: full speed with the MCU held in reset; tach reading.
5. Flex and panel last. Scope on TP108.
6. In the box: both temperature readings at a fixed fan duty, with and without the cable window sealed.

## 9. Box and outside plugs

Mock-up in `assets/3D Prints/dash_thin.py` (picture `Mockups/dash_thin_layout.png`), nothing printed yet. Box 234.7 x 104.9 x 36.6 mm; 259.4 x 126.3 mm with both plugs.

| Plug | Pins | Board | Place |
|---|---|---|---|
| DTM04-4P | 1 12 V, 2 GND, 3 CAN H, 4 CAN L | J1 | right end |
| DTM04-3P (mates DTM06-3S) | 1 RPM, 2 speed, 3 GND | J6 | top, beside J6 |

- The 3-pin cradle's grip (16.4 x 18.9 mm) is scaled from TE drawing DTM04-3P rev A, not a printed size: measure the real plug before printing.
- **Open: pigtail wire.** The TE drawing gives 16-20 AWG and 1.35-3.05 mm insulation; the KK contacts take 22-30 AWG and at most 1.57 mm. No single gauge is listed for both, on J1 as well as J6. Settle the contacts before buying wire.
- Close both cable windows with a grommet or foam, or the fan pulls air through them.
- The assembled STEP is not in git because it contains TE's connector model. To rebuild it, get DTM04-4P from te.com, export the board with
  `kicad-cli pcb export step --subst-models --no-dnp`, then run `python dash_thin.py dtm04-4p.step Dash_Combo.step` from `assets/3D Prints`.

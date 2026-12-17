# Dash shield for the STM32H745I-DISCO (TCAN-35): design notes

Tags: **verified** = read in a primary source or proved by script, **doc** = vendor/library statement, **estimate** = my
calculation, **OPEN** = needs the owner or the bench.

## 1. What it does
Arduino Uno V3 shield (68.58 x 53.34 mm, Uno mounting holes) that plugs into the Discovery's Arduino connectors CN2/CN3/CN6/CN7.
Those connectors are on the Discovery's **bottom** side [verified, UM2488 Rev 10 figure 5]; the shield sits behind the
Discovery, components facing away from it.
- **J1 trunk tap** (KK 4-pin, same order as every node: 12 V, GND, CAN H, CAN L).
- **Discovery power:** F1 1 A T -> Q1 reverse-polarity P-FET -> D3 1.5KE24A -> U1 OKI-78SR-5 (owned) -> **J4 USB-A** -> short
  USB-A to Micro-B cable -> the Discovery's **USB PWR connector CN15, jumper JP8 on USBPWR** [verified, UM2488 6.4: one of the
  five documented 5 V inputs, "supplying up to 500 mA"]. Why not the Arduino VIN pin: UM2488 6.4 allows **7-12 V** there (a
  running car is 13.8-14.5 V), and the regulator behind VIN is not named in the manual or any source I could read, so its heat
  at 9 V in is unknown. The shield's header connects to the Discovery **only** at 3V3, GND, D5, D6; 5V and VIN are deliberately
  not connected.
- **LCD adapter power:** F2 2 A T straight from J1 -> J3 (KK 2-pin, pin 1 = +12 V), the same connector as the LCD adapter's J3.
  The LCD adapter draws 0.69 A at 12 V / 0.92 A at 9 V and has its own reverse diode and TVS (LCD adapter design notes). F2
  replaces the inline 2 A fuse the LCD adapter notes asked for, so dash + LCD need one trunk tap.
- **CAN:** H/L pass through to J5 (H, GND, L) which you wire to the Discovery's own CAN connector (FDCAN1; the Discovery has
  on-board transceivers U21/U22, TCAN-6 journal). D4 PESD1CAN, JP1 + R3 optional 120 ohm terminator.
- **RPM and speed:** J6 (RPM, SPEED, GND) -> 1.8k -> H11L1 Schmitt optocoupler (owned, 4) with a 1N5819 across the LED for
  reverse input; output open collector with 4.7k to 3.3 V -> **D5 = PA8 (TIM1_CH1)** and **D6 = PE6 (TIM15_CH2)**
  [verified, UM2488 table 8; table 17 lists PA8 and PE6 only as ARD_D5 / ARD_D6]. Output is LOW while the input is high.

## 2. Numbers
- H11L1M [verified, onsemi H11L1M/H11L2M/H11L3M datasheet]: VCC 3-15 V (3.3 V used), IF(on) max 1.6 mA (at VCC 5 V),
  continuous IF max 30 mA, LED reverse voltage max 6 V. With 1.8k [estimate]: 2.1 mA at a 5 V signal, 6 mA at 12 V, 7.4 mA at
  14.5 V. The 1.6 mA threshold is specified at VCC 5 V; at 3.3 V check on the bench with the real 5 V signal (to-do).
- Power budget [estimate]: Discovery <= 0.5 A at 5 V -> about 0.25 A at 12 V through F1; LCD 0.69-0.92 A through F2;
  J1/VBAT_RAW carries both (about 1.2 A), on 0.6 mm tracks (1.65 A by IPC-2221) and the GND pour on both layers.

## 3. Checks [verified by the scripts in tools/]
`sh tools/build_all.sh`: netlist == design (112 pins), ERC 0, DRC 0 errors / 0 unconnected / 0 parity (silkscreen warnings
only, plus one expected `lib_footprint_mismatch` because the Arduino module's whole-board courtyard was replaced by courtyards
around its header rows and holes), GND connectivity 0 isolated groups, trace audit. The audit flags the thinnest GND *track*;
GND is a solid pour on both layers with stitching vias, which carries the LCD return current.

## 4. OPEN (needs the owner)
1. **Fit:** the header pattern is the standard Uno layout; ST says these connectors are Uno V3 compatible. Paper-test the 1:1
   print against the Discovery's bottom side before ordering, and check nothing tall on the Discovery's underside hits the
   shield. A wrong pattern simply will not plug in; the shield only touches 3V3/GND/D5/D6.
2. The Discovery's CAN connector pinout and whether it already terminates the bus (UM2488 has no CAN section).
3. The tach and speed signals on the car: voltage (5 V or 12 V), open-collector or driven, frequency. A weakly pulled-up
   tach line may not like a 2-7 mA load: check the dash tach still works with the shield connected.
4. Discovery current with the LCD adapter attached (should stay under the 500 mA USB input).

# Bench checklist: parts order to first test (TCAN-74)

Work top to bottom. Each step has **OK** (expected) and **NO** (if it fails). Where the source gives no fix,
NO means: stop, do not power on, tell Claude. Bench only: nothing here connects a node to the car.
Claude does not place orders. You solder through-hole only (no hot air, no microscope).

Short names for the detail docs: [HW](hardware-todo.md), [ETH](ethanol-carrier-todo.md),
[DL](datalogger-revb-todo.md), [SHIELD](dash-shield-todo.md), [LCD](lcd-adapter-todo.md),
[PORT](dash-service-port-todo.md), [DASH](dash-todo.md).

## 0. Looks and decisions (no parts needed)

- [ ] **JP8 photos** (one wide, one close-up with labels; say if JP6 exists). OK: every position's label written down ([PORT](dash-service-port-todo.md)). NO: do not guess a name; "USBPWR" is not a label in UM2488 Table 4.
- [ ] **Samsung charger**: 2 or 3 prongs, photo of the label ([PORT](dash-service-port-todo.md)).
- [ ] **LCD 2-pin connector**: look for the separate 138 mm wire on the panel, photograph it and its plug ([LCD 0](lcd-adapter-todo.md)). Missing: the repo defines no electrical test for it.
- [ ] **Panel ribbon side and LVDS termination** (ohms, panel unpowered). OK: gold contacts on the metal-back side; report about 100 ohm or open ([LCD 0](lcd-adapter-todo.md)). NO: J2 or R15-R19 changes first.
- [ ] **LCD speed test F0** (1280x480, 40.5 MHz). OK: no FIFO underrun over 10 min ([firmware-integration](../../PCB/LCD_Adapter/docs/firmware-integration.md)). NO: order nothing for the LCD. Run `scripts/dash_build_flash.sh all demo speedtest` ([how to read it](lcd-adapter-todo.md), section 0). Missing: the F1 build; ask Claude for it.
- [ ] **Flex [PR #47](https://github.com/MarcoYbanez/TrackCAN/pull/47) (open).** Use its version of [LCD](lcd-adapter-todo.md): `main` still says 40 pads at 0.5 mm, you measured 0.8 mm. Still to measure on U33: pad width, pad length, room for the 34 mm wide end.
- [ ] **Flex rework route**: hand-soldering 38 pads breaks your through-hole-only rule. Pick an option in the PR's section 2.
- [ ] **ECU and tune questions** C1-C3 ([HW](hardware-todo.md)). Not needed to build; needed before any car wiring.

## 1. Order parts

- [ ] Bulk-add `~/Documents/TrackCAN-DigiKey-Orders/digikey_order_upload.csv` on DigiKey (44 lines; [to-buy.csv](to-buy.csv)). The optional file (3 lines: J9, 47 ohm) only if you want them. OK: every line in stock. NO: ask Claude for a substitute; do not swap by yourself.
- [ ] **Also buy 1N5819GOS-ND (1N5819), not in the upload file**: 5 minimum, 10 for spares. You own 10; the builds need 15 (Datalogger 9, Teensy mod 1, Ethanol D1/D4/D5, shield D5/D6).
- [ ] Confirm you own the Adafruit RP2040 CAN Feather (5724) and a Gravity 4-pin I2C cable or dupont wires: neither is on an invoice or in to-buy ([ETH](ethanol-carrier-todo.md)).
- [ ] Buy elsewhere: M3x16 screws and nuts, 22 AWG stranded wire, M3 standoffs, female-female jumpers ([to-buy.csv](to-buy.csv)).
- [ ] **Crimpers**: KK contacts 08-50-0032 need an open-barrel 22-30 AWG, 2.54 mm crimper. None is on your invoices; missing: no model number in the repo. The crimper for the AT60/AT62 contacts is unverified: do not buy HDT-48-00 yet ([ETH](ethanol-carrier-todo.md)).
- [ ] LCSC (LCD adapter hand-solder parts): J3 C293316, JP1-JP3 C492401, 3 shunts, 2 A inline fuse ([LCD 1](lcd-adapter-todo.md)).

## 2. PCB orders (after parts arrive, so you can fit them on paper)

- [ ] **PESD1CAN diode test** (your loose parts). OK: pin 3 (the single pin) reads about 0.5-0.9 V to each other pin in one polarity, open in the other; pins 1-2 open. NO: stop, do not order the Dash shield or Datalogger.
- [ ] **JLC rotation preview** (shield D4, Datalogger D8, LCSC C15771). OK: pin 3 (GND) on the single-pad side. NO: rotate in JLC's CPL screen.
- [ ] **1:1 prints** at 100 % with real parts ([DL](datalogger-revb-todo.md), [SHIELD](dash-shield-todo.md), [ETH](ethanol-carrier-todo.md)). OK: every pin and hole lines up (Teensy rows 15.24 mm). NO: do not order. Missing: the Ethanol `fab/` has no 1:1 print PDF; ask Claude for one.
- [ ] **Standoff height** (open): measure the mated J4 USB-A plug with cable bend; heat sink is about 19 mm ([SHIELD](dash-shield-todo.md)). OK: standoffs taller than everything. NO: right-angle cable or J4 change.
- [ ] **GATE, Datalogger Rev B: do not order. The GNSS/IMU re-audit has not been done** ([DL](datalogger-revb-todo.md), design notes 6.9). Ask Claude for it. OK: the audit says ready to order and its fixes are in; only then PCB + assembly of D8 only. NO: no order.
- [ ] **Dash shield**: order only from repo `PCB/Dash_Shield/fab/`, never the old board in `~/Documents/TrackCAN-JLCPCB-Orders/2_Dash_Shield/`. PCB + assembly of D4.
- [ ] **Ethanol carrier**: ask for a fresh audit, then PCB only, 2 layers, 1.6 mm ([ETH](ethanol-carrier-todo.md)).
- [ ] **LCD adapter** (only if F0 passed): PCB + assembly; check D1/D2 first against `fab/ASSEMBLY_CHECK.md` ([LCD 1](lcd-adapter-todo.md)). **Flex**: only after the PR #47 measurements.

## 3. Before soldering

- [ ] Compare boards with the fab files; check capacitor lead pitch if you reuse owned ones. OK: match. NO: stop.
- [ ] GNSS/IMU male pins **only** on GNSS top 1,2,5,6 and bottom 1,2; IMU JP1 1-6 and JP3 1-2. A wrong pin can put 5 V on an I/O ([DL](datalogger-revb-todo.md)).
- [ ] IMU module: cut the I2C pull-up jumper, leave SA0 open, find which JP1 pad is CS (copper and silk disagree). Never 5 V on the IMU. NO: report before powering.
- [ ] **Teensy VIN/VUSB mod**, DL Step 0 A-G, **before any USB connection** ([DL](datalogger-revb-todo.md)). OK: cut reads open; diode (band to VIN) 0.15-0.4 V, reverse open. NO: recut or turn the diode.

## 4. Solder, then unpowered checks

Solder order: low parts, links, sockets, connectors, fuse holder, big capacitors. No modules fitted.
**Tag every pigtail.** Ethanol J2 (12 V sensor), J3 (ECU) and J5 (DAC) are the same 3-pin KK; shield J1/J7 are the same 4-pin and J3/J8/J9 the same 2-pin. A swap can put 12 V where it must never go.

- [ ] **Ethanol**: R12 link wire fitted; R11 out. NO: without R12 the sensor gets no 12 V.
- [ ] **Ethanol wiring to prepare** (plug nothing in yet): 3 short wires J6 (CANL, GND, CANH) to the Feather CAN terminal; DFR0971 DIP A0=A1=A2=1 (address 0x5F). OK: each wire beeps end to end, no shorts.
- [ ] **Shield** (male headers, plugged into the unpowered Discovery): 3V3, GND, D3, D10, A0, A1 beep to the matching pins and nothing else. NO: stop.
- [ ] **Discovery rework** (only after F0 passed, the route is chosen and the flex is here; [LCD 2](lcd-adapter-todo.md), PR #47 version). Discovery unpowered. **First beep U33 pad 3 to ground** (must beep; pad 38 must not), then remove the old ribbon and solder the flex; pads 1 and 2 stay bare. NO: remove nothing.
- [ ] **LCD adapter with flex**: run every beep test in [LCD 3](lcd-adapter-todo.md) (use the PR #47 pad numbers). NO: power nothing, photograph both flex ends.
- [ ] **Each node's CAN_H to CAN_L**, only two 120 ohm ends in the final bus (about 60 ohm together). Ethanol is an end: leave its TERM jumper. Datalogger and shield JP1: shunt off unless that node is the other end. Missing: the repo does not record which node that is. NO: recount terminators.

## 5. First power, bench supply (set the limit BEFORE connecting)

On the carrier boards' 12 V input only (Ethanol, Datalogger without Teensy, shield, LCD adapter), then reverse the leads briefly: **OK is no current**. NO: power off.
**Never reverse the leads on the Teensy, the Feather, the Discovery or a module.**

- [ ] **Teensy alone** (not in carrier), DL T1 then T2, 150 mA. OK: 5.0 V on VIN gives VUSB pad at most 0.1 V; 4.75 V on VUSB starts it, VIN 4.1-4.5 V. NO: diode or cut is wrong; no computer on it.
- [ ] **Ethanol carrier**, no Feather or DAC: 12 V on J1 pin 1, 100 mA. OK: 5 V TP 4.9-5.1 V, 3V3 TP 0 V. NO: stop.
- [ ] **DAC A1 and A5, before any firmware runs** (bare DAC, powered at 3.3 V as on the carrier, SDA/SCL not connected to the Feather; 10 k load on VOUT0 for A1; [HW A](hardware-todo.md)). OK: power-on at or below 5 V, range and settle time written down; SDA/SCL idle not above 3.3 V. NO: above 5 V do not connect onward (try A6); above 3.3 V idle needs a level shifter. Missing: no current limit stated for this step.
- [ ] **Datalogger carrier**, no Teensy: 12 V J1 pin 1, 200 mA. OK: 10-20 mA, TP1 about 11.9 V, TP2 about 4.7 V, U3 pin 3 about 5 V; fuse pulled, nothing powers. NO: stop.
- [ ] **Fit the GNSS and IMU, unpowered**, after the carrier check above and T1/T2 ([DL](datalogger-revb-todo.md), GNSS/IMU): all 4 screws and nuts per module; TP4, TP5, TP6 checked before and after plugging in. NO: do not power.
- [ ] **Datalogger with Teensy**, DL T3 then T4 ([DL](datalogger-revb-todo.md)): USB charger or supply at 400 mA, not the computer. OK: TP4 4.1-4.95 V, TP5 3.3 V, TP6 about 3.2 V, U3 pin 3 about 0 V, about 0.23 A; with 12 V added (200 mA) the USB voltage does not rise. NO: above 0.35 A or a rise: power off.
- [ ] **Shield alone**, F3 out, 300 mA: 12 V J1. OK: LED1 on, J4 4.9-5.1 V, J3 12 V. NO: stop.
- [ ] **PORT step 0** (dash unpowered): continuity CN15/CN14/CN13 VBUS to +5V for each JP8 position. NO: stop if CN13 VBUS reaches +5V at the CN15 position.
- [ ] **Shield + Discovery**, JP8 as your photos show (the doc says USBPWR), J4 to CN15, shield J1 limit **1.5 A**. OK: LD4 on. NO: power off, send the JP8 photo.
- [ ] **LCD adapter**, JP1 open, no panel: 12 V J3 pin 1, 100 mA. OK: 5-15 mA, TP1 about 11.5 V, TP2 3.27-3.34 V, TP3 0 V; with Discovery USB, TP7 3.3 V ([LCD 4](lcd-adapter-todo.md)). NO: stop.

## 6. Flash (all nodes from the same commit: a 3-byte/4-byte ethanol mismatch is ignored)

- [ ] **Dash** (ST-LINK USB, after the board is powered): `scripts/dash_build_flash.sh all` ([script](../../scripts/dash_build_flash.sh); needs STM32_Programmer_CLI). OK: both cores flash; M7 console at 115200. NO: check CubeProgrammer and the cable.
- [ ] **DataLogger** (only after T1/T2): `scripts/datalogger_build_flash.sh all`, press PROGRAM when asked ([script](../../scripts/datalogger_build_flash.sh)). OK: LED slow blink with a FAT32 card. NO: fast = no card, steady = card or file system.
- [ ] **Ethanol** (only after DAC A1/A5): build with `-DETH_DAC_READBACK=ON` only with the readback divider fitted ([ETH](ethanol-carrier-todo.md)), copy `ethanol_node.uf2` to the Feather. Build commands: [journal TCAN-25](../journal/2026-12-17-tcan25-ethanol-rebuild.md). Missing: the BOOTSEL button procedure is not written in the repo.

## 7. Per-node tests

### Ethanol (ECU disconnected, J3 open; details [HW A](hardware-todo.md), [ETH](ethanol-carrier-todo.md))

- [ ] Power off, check DIP = 0x5F, plug in Feather and DAC, then power; scope TP4 during DAC power-up. OK: 3V3 does not dip. NO: stop.
- [ ] A2, A3, A8 (I2C lost, full range, reset). OK: never above 5.0 V; record hold/drop. NO: report before going further.
- [ ] Readback: 5 V out reads at most about 1.6 V on GPIO27; disconnect the DAC. OK: Critical within about 1 s. NO: check J5 (VOUT1/GND/VOUT0; VOUT0 = pin 3).
- [ ] **Sensor current**: 12.0 V, 200 mA limit, mA meter in pin 1, pin 2 GND, 2.2 k pull-up pin 3 to 5 V; read at power-on, 1 min, then 14.5 V. Confirm the pinout by measuring. OK: numbers sent to Claude (expected 20 mA or less, Link ECU spec, design notes 5.3).
- [ ] A7 and waveform (HW B2 pull-up 2.2 k to 3.3 V). OK: 50-150 Hz, at most 3.3 V at the pin, valid within 2 s. NO: report the start time.
- [ ] LED: solid = OK, 1 Hz booting, 2 Hz holding, 10 Hz critical. OK: no sensor at power-up gives critical in about 2 s; unplug while running gives 2 Hz at 2 s, critical at 10 s.
- [ ] **12 V short test** ([ETH](ethanol-carrier-todo.md)): 14.5 V, 5 A limit, short J2 pin 1 to 2, scope VIN_P and TP9. OK: F2 trips first, node stays up. NO: F1 first means replace the R12 link with 100 ohm 3 W (13-RSF3WSJT-73-100RCT-ND) and retest.
- [ ] Hot A0 at 60-75 C. OK: high stays above 2.0 V. NO: do not fit D5.

### DataLogger

- [ ] SD card ([HW](hardware-todo.md), SD section). OK: `LOG0001.CSV` survives a power cut, next boot makes `LOG0002.CSV`, card pull gives fast blink and recovers. NO: send the card contents and LED state.
- [ ] GPS/IMU: `scripts/datalogger_build_flash.sh all gpsimu`, bare bench wiring at 3.3 V only (the Rev B headers feed the GNSS 5 V by design), then [journal TCAN-49 section 6](../journal/2026-12-21-tcan49-gpsimu-firmware.md). OK: `imu_init=0`, gnss `cfg=1`, pvt 10/s, pps 1/s, imu_int 833/s. NO: send the console log. Console: J3, adapter TX to pin 2, RX to pin 3, 3.3 V, 115200.
- [ ] Never plug USB-C into the GNSS module while the carrier or a PC is connected.

### Dash

- [ ] Reset the M4. OK: red NO DATA / CAN CORE LOST within about 250 ms. NO: report.
- [ ] RPM input on the shield: 100 Hz signal. OK: 1500 rpm (4 pulses/rev). Use a 5 V or 12 V square wave ([shield design notes](../../PCB/Dash_Shield/docs/design-notes.md) section 2).
- [ ] LCD panel: F1 full sequence, then JP1, 1.2 A limit, 10 % first ([LCD 5](lcd-adapter-todo.md)). OK: current rises 0.05-0.1 A at logic power-up; 0.6-0.7 A at 100 %; TP17 21-24 V, never above 30.2 V; TP19 high. NO: no rise means ribbon not seated; TP19 low means LED string fault.
- [ ] Fan A0-A11 ([SHIELD](dash-shield-todo.md)). A1 first (before A0): F3 out, 12 V on J7 pins 1-2, 0.2 A limit. OK: spins, at most 0.09 A. NO: check polarity and wire colours.
- [ ] Service port isolator steps ([PORT](dash-service-port-todo.md)).

## 8. Bus together (bench, two 120 ohm ends)

- [ ] CAN connector on the Discovery. Missing: connector pins are unverified ([DASH](dash-todo.md), "CAN on the board"); confirm before wiring J5.
- [ ] Unpowered H-L. OK: about 60 ohm.
- [ ] Power all three, scope CAN_H/L. OK: 2.0 us bit, sample point near 87.5 %. NO: report timing; check Feather GPIO16 low (STANDBY).
- [ ] Dash console `can`. OK: ACTIVE, tx_err falls to 0, frames rising, `fresh: analog 1`. NO: check termination and H/L swap.
- [ ] Unplug the Ethanol node. OK: Dash lamp STALE in about 0.3 s, box shows `--`, ethanol alert; 0x703 byte 0 is 0x00 when healthy. NO: check all nodes run the same commit.
- [ ] Flood and logging checks: [TCAN-57 rx filter](../journal/2026-12-21-tcan57-ethanol-rx-filter.md), [TCAN-49 SD log](../journal/2026-12-21-tcan49-sd-log-and-can-tx.md).

## Stop here

Car wiring is [HW D](hardware-todo.md), only after A and B pass and C is answered. Do not connect the Ethanol J3
to the ECU before A1 is known, and do not connect J3 pin 2, J3 pin 3 or J9 to the car before D1/C1 is measured.
The 12 V TVS is **1.5KE24A** on all three boards. You also own 1.5KE36A parts: do not fit them.

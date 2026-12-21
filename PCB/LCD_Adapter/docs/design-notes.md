# TCAN-33 LCD adapter: STM32H745I-DISCO to Youritech ET088BA01-GL

Engineering record for the adapter PCB. Status: **schematic, layout and flex done and checked (ERC/DRC/parity clean, see section 12). Not ordered.**
Nothing here is cleared for fabrication. See "Open items" at the end.

Tags: **[verified]** = read in the primary document (page given); **[doc-inferred]** = read from a drawing
or figure where the text is silent; **[calc]** = my calculation from verified numbers; **[estimate]** =
engineering judgement, not from a document; **[OPEN]** = unresolved, needs the action stated.

## 1. Sources (all read in this session)

| Ref | Document | Where | SHA-256 (first 16) |
|---|---|---|---|
| S1 | Youritech ET088BA01-GL Product Specification, 21 pp, rev 10 (2025-04-25) | youritech-online.com/cdn/shop/files/ET088BA01-GL.pdf; copy in `assets/documentation/ET088BA01-GL.pdf` | 5e8374d952a18db1 |
| S2 | ST UM2488 Rev 10 (2025) | `assets/documentation/um2488-stm32h745.pdf` | b02394aa68dc4289 |
| S3 | ST UM2488 Rev 3 (May 2019), includes MB1381 B-01 schematics | data.electronshik.ru/z/Datasheet/E/en.DM00547983.pdf (mirror of ST DM00547983) | 019005fd1ff9ee85 |
| S4 | ST DS12923 Rev 3 (Jan 2026), STM32H745xI/G datasheet | st.com/resource/en/datasheet/stm32h745xi.pdf | 0ec31e736f6c94e1 |
| S5 | TI SN65LVDS93A, SLLS992B | ti.com/lit/ds/symlink/sn65lvds93a.pdf | e0ac10d1b4acebc1 |
| S6 | TI SN75LVDS83B, SLLS846C | ti.com/lit/ds/symlink/sn75lvds83b.pdf | 09ed76de19a6dfb7 |
| S7 | TI TPS61194, SNVSAF5D | ti.com/lit/ds/symlink/tps61194.pdf | 281af3c93427b268 |
| S8 | TI LMR16006, SNVSA24 | ti.com/lit/ds/symlink/lmr16006.pdf | 6a7945205357cafb |
| S9 | TI TPS22918, SLVSD76C | ti.com/lit/ds/symlink/tps22918.pdf | 1b28eb58003d28b1 |
| S10 | JUSHUO AFC01-S**F**-00 customer drawing (40P and 60P) | JLC part pages C262674 / C262678 | 3941136e / 0c917d2d |
| S11 | Zephyr board DTS `stm32h745i_disco_stm32h745xx_m7.dts` and ST pinctrl `stm32h745xihx-pinctrl.dtsi` | local Zephyr install | - |
| S12 | JLCPCB parts API (official), queried 2026-12-02 | jlcpcb.com | - |

The earlier AI-written spec (`~/Downloads/TrackCAN_LCD_Adapter_RevA_Design_Spec.md`) was used **only** to find
the S1 download link. None of its values are used; every value below was re-read from the source.

## 2. Verified facts

### 2.1 Panel ET088BA01-GL (S1)
- 8.8", 1280 x 480, RGB vertical stripe, 16.7M colours (8 bit), single-channel LVDS (4 data pairs + clock),
  60-pin FPC, 0.5 mm pitch, 0.30 mm contacts, 29.50 mm first-to-last contact. [verified p5, p8-9, p13]
- Logic supply VCC (DVDD) 3.0 / 3.3 / 3.6 V; IDD max 232 mA; inrush max 1 A. Abs max VDD 3.0-3.6 V. [verified p6-7]
- No external bias rails: the connector carries only VCC (7 pins), GND, LVDS, RESET, STBYB, RL, TB, SELB,
  FAIL_DET, NTC1/2, LED pins. The VGH/VCOM "notes" on p7 refer to nothing on the connector. [verified p7-9]
- Timing: DCLK 40.5 MHz typ (no min/max given); Th 1342/1346/1398 DCLK; Tv 498/502/504 lines; 60 Hz. [verified p10]
- LVDS bit map (Fig. 5.2): IN0 = R0-R5, G0; IN1 = G1-G5, B0, B1; IN2 = B2-B5, HS, VS, DE; IN3 = R6, R7, G6, G7,
  B6, B7, (spare). This is the standard "VESA / MSBs on lane 3" 24-bit map. [verified p10]
- LVDS receiver: |VID| 0.1-0.6 V, VCM 1.0-1.2 (typ)-(1.7-|VID|/2) V, thresholds ±0.1 V. [verified p11]
- Backlight: 4 cathodes (LEDK1-4, pins 46-49), common anode (LEDA, pins 51-52). Table: IL = 300 mA typ, VL = 21 V
  typ, 6.3 W, all "at each serial = 90 mA". **Conflict:** 4 x 90 = 360 mA, not 300 mA. [verified p7]
- Power sequence (all values are in brackets in the PDF, i.e. "reference"): T1 VDD rise 0.5-20 ms; T2 VDD to
  RESETB high >= 100 us; T3 RESETB to STBYB high >= 14 ms; T4 VDD to data 0-50 ms; T5 data to STBYB >= 1 ms
  (typ 10); T6 STBYB low to VDD off typ 33, max 83 ms; T7 VDD off time >= 500 ms; T8 STBYB low to data off
  33-50 ms; T9 VDD fall 0.5-30 ms. No backlight timing is given. [verified p14]
- SELB: H = 8 bit, L = 6 bit. RL / TB = horizontal / vertical scan direction, default level not stated. [verified p9]
- Operating -30 to +85 C. Vibration spec is non-operating only. [verified p6, p17]

### 2.2 Discovery board (S2, S3)
- LCD connector U33, 40 positions, single row, pin 1 on the left in Fig. 9. [verified S2 Table 11, S3 Fig. 9]
- Pin map (Table 11, unchanged Rev 3 to Rev 10): 1 LCD_BL_K, 2 LCD_BL_A, 3 GND, 4 VDD, 5-12 R0-R7, 13-20 G0-G7,
  21-28 B0-B7, 29 GND, 30 CLK (PI14), 31 DISP (PD7), 32 HSYNC (PI12), 33 VSYNC (PI9), 34 DE (PK7), 35-36 GND,
  37 LCD_RST, 38 LCD_INT (PG2), 39 LCD_SCL (PD12), 40 LCD_SDA (PD13). [verified]
- LCD_RST = **PB12** (S3 MCU I/O sheet and Rev 3 pin table; S11 board DTS uses `gpiob 12`). [verified]
- Pin 4 VDD = the board's 3V3 rail directly (C104 100 nF, C98 4.7 uF). [verified S3 Fig. 25]
- Pins 1/2 = output of the on-board STLD40D backlight boost (VH node and Rset/FB node). STLD40D EN is pulled up to
  BLVDD by R192 4k7 and driven by PK0 through R190 0R: with no panel load this boost can run open-loop.
  **Pins 1 and 2 must not connect to anything on the adapter, and firmware must hold PK0 low.** [verified S3 Fig. 25]
- DISP (PD7) has R142 4k7 pull-down on the Discovery. [verified S3 Fig. 25]
- I2C4 (PD12/PD13) is shared with the audio codec, Arduino D14/D15 and the touch controller. [verified S2 Table 8, S11]
- HSE = 25 MHz; Zephyr runs PLL3 at M=8, N=60, R=20 (9.375 MHz pixel clock) and the LTDC in RGB888 from SDRAM. [verified S11]

### 2.3 STM32H745 (S4, S11)
- LTDC clock output up to 133 MHz (2.7-3.6 V); data valid <= 0.5 ns after the clock edge, hold >= 0. [verified S4 Table 102]
- PLL: input 2-16 MHz, VCO 192-960 MHz (wide) / 150-420 MHz (medium). [verified S4 Tables 49-50]
- FMC_SDCLK max 110 MHz at 2.7-3.6 V. [verified S4 p.~190]
- PD12 alternate function AF2 = TIM4_CH1 (hardware PWM). PB12, PD7, PG2 have no timer output. [verified S11 pinctrl]

## 3. Approaches considered

| Option | Verdict |
|---|---|
| **A. RGB888 -> single-channel LVDS serializer (SN65LVDS93A) on the adapter, own 3.3 V and LED driver** | **Chosen.** The Discovery already outputs exactly 24 bit RGB + HS/VS/DE + CLK = the 28 inputs of a standard FPD-Link transmitter. One IC, no firmware protocol, no FPGA. |
| B. Ready-made "RGB to LVDS" Chinese adapter + separate LED driver board | Rejected: unknown pin maps and sequencing, extra cables, no 60-pin panel connector, no control of power order. |
| C. HDMI/VGA scaler board (RTD2662 type) | Rejected: the STM32H745 has no HDMI/VGA output. |
| D. MIPI DSI | Rejected: STM32H745 has no DSI host (that is the H747/H757). |
| E. FPGA / bridge IC | Rejected: overkill for a fixed 40.5 MHz single-link panel. |

Backlight sub-options: a 4-channel boost + current-sink driver (TPS61194, chosen: per-string regulation, open/short
fault handling, PWM input); one single-string boost with the four cathodes tied (rejected: no current balancing
between strings); MP3394SGS-Z (kept as fallback, different footprint).

3.3 V sub-options: buck + load switch (chosen); LDO from 12 V (rejected: (12 - 3.3) x 0.25 A = 2.2 W); power the
panel from Discovery pin 4 (rejected: 232 mA + 1 A inrush through one FPC contact and the Discovery LDO, and it
removes our control of T1/T9).

## 4. Architecture

```
12V in (KK254 2-pin, inline 2 A fuse in the harness)
  -> D1 SS56 (reverse polarity) -> D2 SMBJ24A TVS -> VIN_PROT (bulk 47 uF + ceramics)
       |-> U3 LMR16006X buck -> 3V3_BUCK -> U4 TPS22918 load switch (ON = PG2) -> LCD_VDD (panel VCC x7)
       |-> JP1 (BL power jumper, for staged bring-up) -> U2 TPS61194 boost -> VBOOST -> LEDA; OUT1-4 <- LEDK1-4
Discovery pin 4 (DISCO_3V3) -> U1 SN65LVDS93A (all supply pins) ; RGB/HS/VS/DE/CLK -> U1 -> 5 LVDS pairs -> panel
PB12 (RST)  -> U5 74LVC2G34 (VCC = LCD_VDD) -> panel RESET
PD7 (DISP)  -> U5                           -> panel STBYB
PG2 (INT)   -> U4 ON (100k pull-down)
PD12 (SCL)  -> Q1 2N7002 gate (100k pull-up to DISCO_3V3) ; drain pulls U2 PWM low ; PWM pull-up 10k to LCD_VDD
PD13 (SDA)  <- U2 FAULT (open drain, read as GPIO)
LCD_VDD     -> U2 VDDIO/EN, U1 SHTDN (10k + 220 nF RC), SELB/RL/TB pull-ups
```

Why each control path is built this way:
- **Serializer on the Discovery's own 3V3.** Its inputs are rated -0.5 to IOVCC + 0.5 V [S5 7.1]. Powered from the
  same rail as the STM32 that drives it, it can never be back-fed by the 28 LTDC lines in any power state. TI allows
  any supply order [S5 10.1.1]. Load on pin 4: about 52 mA at 75 MHz grayscale [S5 7.5], less at 40.5 MHz. **Rail checked [verified, UM2488 Rev 3 power sheet + ST1L05 datasheet]:** the Discovery's 3V3 comes from U20 ST1L05APU33R, current limit 1.3 A, fed from the board's 5 V; the old 4.3" panel's logic drew from the same pin, and with the Discovery's own backlight off (PK0 low) its 5 V load goes down overall. The
  original 4.3" panel drew from the same pin. [estimate: within the Discovery 3V3 budget]
- **SHTDN from LCD_VDD through an RC.** LVDS outputs are high-impedance while SHTDN is low [S5 pin table], so the
  pairs only drive once the panel is powered. 10k with the internal 100k pull-down gives 3.0 V high (VIH 2.15 V at
  IOVCC 3.3 V) and limits current into U1 to 0.33 mA if LCD_VDD is up while DISCO_3V3 is down. [calc]
- **Panel RESET/STBYB through an Ioff buffer on LCD_VDD.** When the panel is off the buffer is unpowered and its
  outputs are high-Z, so a high GPIO cannot feed the unpowered panel. The panel pins default low. [design; Ioff to
  be confirmed in the SN74LVC2G34 datasheet before schematic sign-off]
- **Backlight can only run while the panel is powered.** VDDIO/EN of the TPS61194 is LCD_VDD; PWM must stay below
  VDDIO/EN [S7 6.3], so its pull-up is also on LCD_VDD.
- **Backlight off during MCU reset.** H7 pins are high-Z in reset. PD12 is pulled high (adapter 100k, plus the I2C4
  pull-ups on the Discovery), so Q1 is on and PWM is held low. Firmware drives TIM4_CH1 with inverted polarity.
- **Pull-downs on PB12 and PG2** (100k) so the panel stays unpowered and in reset during MCU reset. PD7 already has
  R142.
- **GPIO count:** 5 available (PB12, PD7, PG2, PD12, PD13), 5 used. SHTDN and BL enable need no GPIO.

## 5. Signal maps

### 5.1 Serializer bit assignment [calc from S1 p10 and S5 7.7]
TI gives the serial slot of each D input (slot 0 = first bit after CLKOUT rises). The panel figure gives the bit in
each slot of each lane. Matching slot by slot:

| Discovery | Signal | U1 input | U1 pin | | Discovery | Signal | U1 input | U1 pin |
|---|---|---|---|---|---|---|---|---|
| 5 | R0 | D0 | 51 | | 21 | B0 | D15 | 15 |
| 6 | R1 | D1 | 52 | | 22 | B1 | D18 | 19 |
| 7 | R2 | D2 | 54 | | 23 | B2 | D19 | 20 |
| 8 | R3 | D3 | 55 | | 24 | B3 | D20 | 22 |
| 9 | R4 | D4 | 56 | | 25 | B4 | D21 | 23 |
| 10 | R5 | D6 | 3 | | 26 | B5 | D22 | 24 |
| 11 | R6 | D27 | 50 | | 27 | B6 | D16 | 16 |
| 12 | R7 | D5 | 2 | | 28 | B7 | D17 | 18 |
| 13 | G0 | D7 | 4 | | 32 | HSYNC | D24 | 27 |
| 14 | G1 | D8 | 6 | | 33 | VSYNC | D25 | 28 |
| 15 | G2 | D9 | 7 | | 34 | DE | D26 | 30 |
| 16 | G3 | D12 | 11 | | 30 | CLK | CLKIN | 31 |
| 17 | G4 | D13 | 12 | | - | spare | D23 | 25 -> GND |
| 18 | G5 | D14 | 14 | | | | | |
| 19 | G6 | D10 | 8 | | | | | |
| 20 | G7 | D11 | 10 | | | | | |

Cross-check: TI lists D5, D10, D11, D16, D17, D23, D27 as the lane-3 inputs to ground in 18-bit mode [S5 pin
table]. With this map those are exactly R7, G6, G7, B6, B7, spare, R6 = the panel's lane 3. [verified]
U1 outputs: Y0 -> panel IN0 (30/31), Y1 -> IN1 (27/28), Y2 -> IN2 (24/25), Y3 -> IN3 (18/19), CLKOUT -> CLKIN (21/22).

**CLKSEL** (pin 17) tied high = sample on CLKIN rising edge. LTDC data changes within 0.5 ns of its launch edge
[S4]; at 40.5 MHz the opposite edge is 12.3 ns later, giving about 11.8 ns setup (2 ns needed) and 12.3 ns hold
(0.8 ns needed) [calc]. Which LTDC edge launches data is set by its PCPOL bit, so firmware picks the polarity that
puts the launch on the falling edge; a scope check on the bench confirms it. No hardware option is needed.

### 5.2 J1, Discovery side (40P), adapter net names
1 NC (DISCO BL_K, no copper), 2 NC (DISCO BL_A, no copper), 3/29/35/36 GND, 4 DISCO_3V3, 5-28 RGB per 5.1,
30 LTDC_CLK, 31 DISP_STBYB_IN (PD7), 32-34 HS/VS/DE, 37 RST_IN (PB12, 100k pd), 38 PANEL_PWR_EN (PG2, 100k pd),
39 BL_PWM_N (PD12, 100k pu to DISCO_3V3), 40 BL_FAULT_N (PD13).

### 5.3 J2, panel side (60P) [S1 p8-9]
VCC pins 3, 6, 16, 37, 44, 54, 57 -> LCD_VDD. GND 1, 4, 7, 15, 17, 20, 23, 26, 29, 32, 33, 39, 43, 45, 53, 59.
NC 2, 5, 9-14, 41, 50, 56, 58, 60 (left unconnected). LVDS 18/19 IN3, 21/22 CLK, 24/25 IN2, 27/28 IN1, 30/31 IN0.
34 RESET <- U5, 35 STBYB <- U5. 36 RL and 38 TB: 10k pull-up to LCD_VDD + 2-pin header to GND (owner sets the
image orientation with a shunt). 55 SELB: 10k to LCD_VDD (8-bit). 8 FAIL_DET, 40 NTC1, 42 NTC2: test pads only.
46-49 LEDK1-4 -> U2 OUT1-4. 51, 52 LEDA -> VBOOST.
Contact current: 0.5 A per contact (AFC01 S10); LEDA carries 0.3 A over 2 contacts, LCD_VDD 0.232 A over 7. [calc]

## 6. Calculations

### 6.1 Backlight, TPS61194 [S7]
- **Current:** design for **75 mA per string, 300 mA total**. This meets both readings of the conflicting
  table (<= 90 mA per string and <= 300 mA total). RISET = 2342 / (IOUT - 2.5) = 2342 / 72.5 = 32.3k -> **32.4k 1%**,
  giving 74.8 mA (range 24-129k OK). [calc, S7 eq. 3]
- **Maximum boost voltage:** Vmax = 1.2 x (1 + R1/R2) + 0.0387 x R1 (kOhm). This reading of the garbled eq. 1
  reproduces TI's own example (750k/130k -> 37 V). Target about 30 V = 1.3 x a 23 V worst-case string
  (21 V typ + cold Vf rise, estimate) per TI's "about 30% higher". R2 = 130k, R1 = **604k** -> 30.2 V max,
  6.8 V min, 27.3 V initial. [calc]
- **Frequency:** fSW = 67600 / (RFSET + 6.4). RFSET = **24.9k** -> 2.16 MHz (range 4: 1650-2200 kHz), above the AM
  band, so all-ceramic capacitors and a 4.7 uH inductor per Table 7-2; CFB = 4.7 pF across R1. [calc]
- **Inductor:** 4.7 uH, Isat >= 2.5 A (TI recommendation), DCR < 300 mOhm. Check at VIN = 9 V, VOUT = 24 V,
  0.3 A: input current about 0.94 A, ripple about 0.55 A p-p, peak about 1.22 A < 2 A switch limit. [calc]
- **Capacitors:** input 3 x 10 uF / 50 V, output 3 x 10 uF / 50 V (>= 2 x VMAX), LDO 1 uF / 10 V. [S7 8.2]
- **Diode:** SS56 (60 V, 5 A) > 48 V internal limit comparator and > 3 A peak. [S7 8.2.1.2.5]
- **PWM:** 100 Hz to 20 kHz input [S7 6.9]. Use 20 kHz or below; about 1 kHz suggested to avoid audible noise from
  ceramics while staying well above flicker. [estimate]
- **SYNC** tied to VDDIO/EN = spread spectrum on (lower EMI).
- **Thermal:** about 0.7 W in the IC (boost losses + 1 V headroom x 0.3 A) x 44.2 C/W = about 31 C rise.
  [estimate] With 85 C ambient, Tj about 116 C < 150 C.

### 6.2 3.3 V buck, LMR16006X [S8]
- VOUT = 0.765 x (1 + R1/R2): R2 = 10k, R1 = **33.2k** -> 3.305 V. [calc]
- L min = (16 - 3.3) x 3.3 / (16 x 0.4 x 0.6 A x 700 kHz) = 15.6 uH -> **22 uH, >= 1.6 A** (TI's sizing so current limit does
  not saturate it). [calc] Ripple at the 38.9 V TVS clamp = 0.20 A p-p.
- Minimum on-time: at 38.9 V, D = 0.085 -> 121 ns at 700 kHz > 80 ns. [calc] (The Y / 2.1 MHz part would be 40 ns,
  below the limit, so X is chosen.)
- Load: panel 232 mA max + buffers. 0.6 A rating gives 2.5x margin. Inrush is set by U4, below.
- Catch diode SS56; Cboot 100 nF; Cin 10 uF / 50 V + 100 nF; Cout 2 x 10 uF.

### 6.3 Panel switch, TPS22918 [S9]
- **Rise:** SR = 0.55 x CT + 30 us/V. CT = **1.5 nF** -> 855 us/V -> about 2.8 ms to 3.3 V. T1 window 0.5-20 ms. [calc]
  Inrush = C x dV/dt = 100 uF x 1.17 V/ms = 117 mA for a 100 uF panel load (unknown, assumed). [calc]
- **Fall:** QOD with REXT = **47 Ohm** (R4; RPD 24-30 Ohm) -> RQOD about 74 Ohm. Board capacitance 14-21 uF (C9, C23 plus
  small caps, derated): 90-10 % fall 2.2 ms with no panel capacitance, 30 ms at 155 uF of panel capacitance; T9 window
  0.5-30 ms. 100 Ohm would only tolerate 83 uF of unknown panel capacitance, so it was changed (tools/sim_power_sequence.py). [calc]
  Internal-only QOD would give about 0.7 ms on 10 uF, too close to the 0.5 ms minimum.
- ON pin: VIH 1 V, 5.5 V max regardless of VIN, so a 3.3 V GPIO can drive it with the adapter unpowered. [verified S9]

### 6.4 Input protection [read: BORN SMCJ datasheet p2-3, S5, S7, S8]
- Lowest absolute maximum downstream: TPS61194 VIN 50 V (recommended <= 40 V for the boost, OVP trips at 41-44 V);
  LMR16006 65 V; all input capacitors 50 V.
- **D2 = SMCJ24A** (1500 W, 10/1000 us): VR 24 V (survives a 24 V jump start), VBR 26.7-29.5 V, **VC 38.9 V at
  38.6 A** [verified]. 38.9 V stays below the TPS61194's 41 V OVP and the 50 V capacitor rating.
- **A full unsuppressed alternator load dump (tens of volts for hundreds of ms) can exceed even 1500 W.** For a
  2002 WRX this is a rare event (battery disconnected while charging). Accepted hobby risk. [estimate]
- Reverse polarity: series SS56 (simplest; 0.75 A x about 0.55 V = 0.4 W). TVS after the diode, so it never sees a
  reversed battery.
- Input power: backlight 6.3 W / 0.85 + panel 0.77 W / 0.85 = about 8.3 W -> 0.69 A at 12 V, 0.92 A at 9 V. Fuse
  2 A in the harness (protects the wire). [calc/estimate]

## 7. Power and control sequence (firmware owns the timing)

Full procedure with times: `docs/firmware-integration.md`. Summary: VDD (PG2) -> SHTDN follows by RC -> RESET (PB12)
>= 100 us -> STBYB (PD7) >= 14 ms -> frames -> backlight PWM (PD12). Off: PWM off -> STBYB low -> 40 ms -> VDD off.
**Key-off (12 V lost) skips this sequence.** The panel spec does not say what happens; this is normal for this class
of panel and no hold-up hardware is added. [OPEN risk O7]

## 8. Parts and JLCPCB stock (official API, 2026-12-02; every code re-verified by tools/check_bom.py)

| Ref | Part | LCSC | Stock | Type | Note |
|---|---|---|---|---|---|
| U1 | SN65LVDS93ADGGR (TSSOP-56) | C131728 | 374 | ext | -40/85 C |
| U1 alt | SN75LVDS83BDGGR | C35164 | 5164 | ext | same pinout (S5/S6 pin lists identical); -10/70 C, bench only |
| U2 | TPS61194PWPR (HTSSOP-20) | C2678565 | 25 (2026-12-19; was 47) | ext | alt TPS61194PWPRQ1 C485994 (same footprint); MP3394SGS-Z C134270 = different footprint |
| U3 | LMR16006XDDCR (TSOT-23-6) | C87080 | 67343 | ext | |
| U4 | TPS22918DBVR (SOT-23-6) | C131941 | 41603 | ext | |
| U5 | SN74LVC2G34DBVR (SOT-23-6) | C347589 | 26201 | ext | **Ioff verified** (VCC = 0, VI/VO up to 5.5 V, +-10 uA; SCES359K). 1A=1, GND=2, 2A=3, 2Y=4, VCC=5, 1Y=6 |
| Q1 | 2N7002 (SOT-23) | C8545 | 5.4M | basic | G=1, S=2, D=3 |
| D1, D3, D4 | SS56 (SMA, 60 V 5 A) | C65009 | 133712 | ext | reverse, buck catch, boost diodes |
| D2 | SMCJ24A (SMC, 1500 W), BORN | C151903 | 3086 | ext | VC 38.9 V @ 38.6 A |
| L1 (boost) | Sunlord SWPA6045S4R7MT | C78804 | 19219 | ext | 4.7 uH, DCR 0.034 max, Isat 4.97 A, Irms 3.30 A (catalog p13); land 2 x 1.7 x 5.7, gap 2.8 (p2) |
| L2 (buck) | Sunlord SWPA6045S220MT | C83454 | 14496 | ext | 22 uH, DCR 0.116 max, Isat 2.05 A, Irms 1.80 A |
| C1 | Rubycon RVT1H470M0607 (47 uF 50 V) | C72523 | 275002 | ext | |
| 10 uF 50 V | Samsung CL32B106KBJNNNE (1210 X7R) | C138687 | 64415 | ext | boost in/out, buck in (x7) |
| J1 | JUSHUO AFC01-S40FCA-00 (40P 0.5 mm, bottom contact, flip lock) | C262674 | 48052 | ext | 0.3 mm cable, 0.5 A/contact, -45/85 C |
| J2 | JUSHUO AFC01-S60FCA-00 (60P) | C262678 | 5944 | ext | |
| J3 | Molex 22-27-2021 KK254 2-pin (THT) | C293316 | 18928 | ext | could be hand-soldered by the owner |
| JP1-JP3 | 2.54 mm 1x2 header PZ254V-11-02P (THT) | C492401 | 785842 | ext | could be hand-soldered by the owner |
| passives | 0603 1 %: 32.4k C13187, 24.9k C25962, 604k C23216, 130k C22795, 33.2k C23003, 10k C25804, 100k C25803, 100R C22775, 47R C23182; 100 nF 50 V C14663, 10 nF C1589, 1 uF C15849, 1.5 nF C37788, 220 nF C21120, 4.7 pF C0G C1669, 22 pF C0G C1653, 10 uF 25 V 0805 C15850 | | all in stock | 10 basic | |

DNP (footprints only): R15-R19 (LVDS 100 R, only if the panel has no internal termination). Test points are bare pads.
R11 (100 R) + C21 (22 pF) are fitted: AC termination of LCD_CLK at the serializer (section 13).
Through-hole parts J3, JP1-JP3 are not in the JLC order: hand-soldered (fab/HAND_SOLDER.csv).
Component cost about **$13.7 per board** at JLC unit prices (23 extended + 10 basic part types).

Footprints: TPS61194 uses KiCad `HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_ThermalVias` (pads 1.45 x 0.45 at
5.9 mm row pitch vs TI's 1.5 x 0.45 at 5.8 mm: within 0.05 mm per side; 15 x 0.3 mm thermal vias). J1/J2 and the
inductors use generated footprints (`tools/gen_footprints.py`) from the JUSHUO and Sunlord drawings.

## 9. Firmware integration

`docs/firmware-integration.md`: pin table, devicetree overlay, sequence and test builds. **Compile-verified** against
this Zephyr tree (scratch build, firmware untouched): FLASH 74.8 %, SDRAM2 1200 KB = one RGB565 frame buffer.
Two corrections found by doing it: the Zephyr LTDC `pixel-format` must stay RGB_888 (panel-side format; the frame
buffer format is Kconfig), and `de-active` must be 0 (RM0399 Rev 5 33.7.5: DEPOL is the polarity of NOT-DE).

## 10. Open items and risks

| # | Item | Why it matters | Status / minimum action |
|---|---|---|---|
| O1 | U33 is 40 bare pads with the 4.3" panel's flex soldered on (owner photos; board MB1381-H745XI-B03, panel RK043FN88H-CT661C). | No plug: the adapter cannot attach without rework. | **Decided (owner): option A.** One-time rework: desolder the 4.3" flex, solder the JLC flex (section 11) to U33. Removable at J1. Pin 1 check: U33 pad 3 beeps to GND. **Open (TCAN-59): the rework is hand-soldering 40 SMD pads at 0.5 mm pitch, which conflicts with the owner's no-hot-air / no-microscope / through-hole-only rule; see O14. U33 pad pitch, width and length are not in UM2488 [verified absent, audit]; the owner measured the row at about 1.25 in = 0.8 mm pitch (TCAN-62) and the flex (rev B) now has 40 fingers at 0.8 mm; finger width/length (placeholder 0.45 x 3.0) and the pin-1 end are still to be measured (to-do section 0).** |
| O2 | Panel FPC contact side | J2 is single-sided: contacts on the wrong face would make the order mirror (pin 1 <-> 60). | **Resolved from S1 [doc-inferred, strong]:** front view p12 draws the fingers dashed (hidden) and carries the pull-tab stiffener; rear view p13 draws them solid and dimensions them (0.30 / 0.50 / 29.50). Contacts are on the **rear** face. With contacts toward the adapter, J2 pin k = panel pin k (derived in the journal). Bench check before power: TP14-TP15 reads the panel thermistor (kOhm). Owner: glance at the ribbon to confirm. |
| O3 | Backlight 300 mA vs 4 x 90 mA conflict | Overdriving cuts LED life. | Designed at 74.8 mA/string (safe for both). Ask Youritech; raise RISET only if they confirm 90 mA. |
| O4 | Panel LVDS termination | If the panel has no internal 100 Ohm, pairs are unterminated. | DNP 100 R footprints R15-R19 near J2. Most LVDS panels terminate internally [unverified for this panel]. If the panel has no internal 100 Ohm the pairs are unterminated; if it has one and R15-R19 were fitted the load is 50 Ohm and VOD (about 125-225 mV) is near the 100 mV receiver threshold. No 0603 can be added later without JLC. Owner check: to-do section 0. Bench: VOD about 350 mV p-p differential when terminated. |
| O5 | RL/TB default orientation | Image may be mirrored/flipped. | JP2/JP3 shunts; set at first power-up. |
| O6 | FAIL_DET and NTC behaviour | Not described. | Test pads only. NTC used for the orientation check. |
| O7 | Key-off without sequence | Possible image retention artefacts; unspecified by the panel. | Accept; bench-test power cuts. |
| O8 | SDRAM bandwidth at 1280 x 480 | Could limit frame rate or cause LTDC underruns. | Test build F0 before ordering (firmware-integration.md). |
| O9 | LED driver stock is thin (25 on 2026-12-19, was 47 on 2026-12-02) | Could be gone at order time. | Re-check; Q1 variant C485994 has the same footprint. |
| O10 | Full load dump | Can exceed the TVS. | Accepted hobby risk. |
| O11 | LTDC sampling edge (PCPOL vs CLKSEL high) | Wrong edge = data sampled while changing. | Same setting as the working 4.3" panel (rising-edge latch); scope check at bring-up; flip PCPOL in firmware if needed, no hardware change. |
| O12 | JLC part rotations in the CPL | JLC's library zero angle differs for some packages. | CPL carries the community rotation corrections (tools/fab.py). Check every IC, diode, the electrolytic and both FPC connectors against fab/ASSEMBLY_CHECK.md in JLC's preview before paying. |
| O13 | RGB link over the flex (unterminated, 40 MHz) | Ringing can make a false clock edge or leave data unsettled. | Simulated (section 13): OK up to 100 mm worst case; flex is 80 mm and LCD_CLK has an RC termination. Scope TP8 at bring-up; if ringing, populate nothing else: shorten the flex. |
| O14 | U33 hand-soldering vs owner rule (TCAN-59) | 40 pads at 0.8 mm pitch by hand, no hot air, no microscope (0.5 mm assumed before TCAN-62). | Owner decision, options in `docs/user-todo/lcd-adapter-todo.md` section 2. Not decided here. |
| O15 | Unexplained 138 +-5 mm wire with a 2-pin connector on the panel rear (S1 p13) [doc, audit] | Not in the CN1 table or these notes; the adapter has no mating connector. | Owner: inspect the panel (to-do section 0). |
| O16 | RL and TB default | Unknown; the adapter pulls both to 3.3 V through 10k with a shunt to GND (JP2/JP3); the panel's internal pulls are unknown. | Set by shunts at first power-up. |

## 11. Layout, stack-up and the flex

- **Board:** 80 x 56 mm, 4 layers, 1.6 mm (JLC 4-layer). F.Cu signals + GND pour, In1 = solid GND plane,
  In2 = DISCO_3V3 plane, B.Cu signals + GND pour. All SMT parts on top (single-sided assembly); 4 x M3 holes.
- **Placement by function:** J2 (panel) top edge, J1 (flex) bottom edge, serializer between them with its LVDS pins
  under J2's LVDS pins (same left-to-right pair order, no crossings); backlight driver top-left beside J2's LED pins
  (46-52); 12 V input, buck and panel switch bottom-left; panel control (U5, RL/TB) under J2's control pins.
- **Routing:** Freerouting 2.5.0 on F/B after fanning every GND pad to In1 (and DISCO_3V3 pads to In2) with short
  stubs and vias (`tools/route.py`). Net classes: 12 V input 0.8 mm, boost/buck 0.4 mm, LCD_VDD/DISCO_3V3 0.3 mm,
  LED cathodes 0.3 mm, signals 0.2 mm / 0.15 mm clearance; vias 0.45/0.25 (JLC multilayer minimum 0.25/0.15).
  LVDS pairs are routed as single traces, short, over the solid In1 GND plane (no impedance-controlled differential
  routing; see the audit numbers in section 12). [estimate: acceptable at 283 Mbit/s over a few cm]
- **LVDS trace impedance [calc]:** JLC04161H-7628 (jlcpcb.com/impedance): L1-L2 prepreg 7628, 0.2104 mm, Dk 4.4,
  outer copper 0.035 mm. IPC-2141 microstrip: Z0 = 87/sqrt(4.4 + 1.41) x ln(5.98 h / (0.8 w + t)). w = 0.2 mm -> 67 Ohm
  (loosely coupled pair about 135 Ohm diff); **w = 0.3 mm -> 55 Ohm (about 110 Ohm diff, less where the pair runs
  close)**, so the LVDS class is 0.3 mm. SN65LVDS93A is specified into 90-132 Ohm [S5 7.3]. Lines are about 2 cm
  (about 130 ps), shorter than the 225-500 ps edges, so residual mismatch is small. No impedance control ordered.
- **Flex (`flex/LCD_Flex.kicad_pcb`, rev B, TCAN-62):** 1-layer 25 um PI, **0.5 oz Cu (finished 0.07 mm)**, ENIG, 80 mm long
  (section 13: 80 mm, not 150 mm), 40 conductors 0.25 mm. **Discovery end: 40 fingers on 0.8 mm pitch, 31.2 mm span**
  (owner measured the U33 row at about 1.25 in = 31.75 mm end to end [verified, Jira TCAN-62]; Rocktech RK043FN48H-CT672B
  spec p.16: 40 fingers, "P 0.8*39 = 31.20", FPC width 38.40 +-0.2 [verified, drawing read at 600 dpi]); finger
  **0.45 x 3.0 mm is a placeholder** (`FD_W`, `FD_L` in `tools/gen_flex.py`): the spec drawing does not dimension the finger
  width, and its finger length reads about 1.0 mm on a low-resolution raster [inferred]; the real U33 pad width, length
  and pin-1 end are not measured yet. 34 mm wide at that end (`WD`, parametric: check the free space around U33 on the
  real board). J1 end: 0.35 x 3.0 mm fingers on 0.5 mm (JUSHUO recommended FPC), 20.5 mm wide, **0.25 mm PI stiffener**
  on the back, unchanged. Between them a 45-degree fan-in (6.0 mm straight behind the fingers, then jogs of 0.15-5.85 mm
  at 45 degrees, parallel on each side, all finishing by y = 11.9 mm) and the outline tapers 34 -> 20.5 mm at 45 degrees.
  Copper side faces down at both ends; laid flat, conductor k = U33 pin k = J1 pin k. Pin 1 and "THIS SIDE DOWN" printed
  at both ends. **Pin-1 check against the owner's photos [verified, 2026-12-21]:** original flex on U33 seen top face up, fingers toward the
  viewer, board edge below, copper down: "1" at the LEFT, "40" at the RIGHT. The generator draws the copper-side view with the U33 end
  at the top and pin 1 at the left; turning it over about the horizontal axis (U33 end now at the bottom, cable running away from
  the viewer) keeps pin 1 at the left, so rev B matches with no change (checked by coordinates: XD(k) increases with k). The stiffener is one filled polygon alone on User.1 (x 6.75-27.25, y 74-80, no text); material,
  thickness and side are in `fab/LCD_Flex_ORDER_NOTES.md`, preview checks in `fab/LCD_Flex_JLC_CHECKLIST.md`.
- **Flex 0.8 mm rules and numbers (TCAN-62).** JLC flex capabilities (jlcpcb.com/capabilities/flex-pcb-capabilities, fetched
  2026-12-21 with a plain request [verified]): 1 layer 0.5 oz: **3.5/3.5 mil (0.089 mm) trace/space**, 1 oz 4/4 mil; coverlay
  opening to trace >= 0.15 mm; gold finger pad to board edge 0.2 mm; laser outline copper to edge >= 0.3 mm; coverlay bridge
  minimum not stated on that page (the older checklist assumption was 0.5 mm). Used here: trace 0.25 mm (2.8 x the limit),
  trace gap 0.25 mm at J1, 0.37 mm in the 45-degree jogs, 0.35 mm between Discovery fingers; widest-finger-to-edge 1.2 mm,
  outer copper to outline 0.325 mm at the J1 end (>= 0.3, asserted in the generator). **Length spread [derived]:** a
  45-degree jog of dx adds 0.414 dx to the straight length; dx runs 0.15 to 5.85 mm, so the longest conductor is **2.4 mm longer**
  than the shortest (about 13 ps at 5.5 ps/mm), far below the 25 ns clock period and the 225-500 ps edges; no length matching
  is needed. **Coverlay [derived]:** at 0.45 mm fingers the gap is 0.35 mm; JLC's page states a minimum solder bridge of
  0.5 mm, so I expect JLC to drop the bridges and open ONE window per end (fingers plus the gaps between them). For hand
  soldering one window is fine and even helpful (flux and solder do not need to climb a 0.35 mm coverlay wall); the risk is only
  solder bridges between fingers, which the 0.35 mm gap and the pad on U33 limit. The window ends 0.0 mm behind the finger roots
  (mask opening = pad outline), the trace beyond stays covered. **Discovery-end stiffener [derived]: none.** The iron heats the
  fingers through the 25 um PI from the top; a stiffener there would insulate and shield them. Strain relief comes from Kapton
  tape across the cable close to the fingers (to-do section 2). A JLC PI stiffener 0.1 mm could be added behind the fan if the
  cable proves floppy to handle, away from the fingers [unverified, not ordered]. **Impedance and J1-end claims are unchanged**
  (0.07 + 0.25 gold-finger area 0.2925 mm below).
- **Flex thickness at the J1 end (TCAN-59) [doc/derived].** Connector: JUSHUO AFC01-S40FCA-00 takes 0.30 +-0.03 mm FFC
  (0.3 mm [verified, datasheet text]; the +-0.03 [doc, from the pre-order audit's reading of the drawing]). JLC
  (jlcpcb.com/capabilities/flex-pcb-capabilities and /gold-fingers-pi-thickness-calculator, read 2026-12-19 [verified]):
  1-layer finished options 0.07 / 0.11 mm; PI stiffener 0.1 / 0.15 / 0.20 / 0.225 / 0.25 mm; gold-finger area tolerance +-0.03 mm.
  The calculator's table: 0.07 = PI 0.025 + Cu 0.018 (0.5 oz) + coverlay 0.0275; 0.11 = PI 0.025 + Cu 0.035 (1 oz) +
  coverlay 0.05. **The 0.07 stack is 0.5 oz copper, not 1 oz.** The fingers have no coverlay, so the finger area is
  FPC thickness minus one coverlay layer (calculator rule 1) plus the stiffener (the calculator takes the stiffener
  thickness as-is; its adhesive is not stated [unverified]):

  | Stack | Finger area | vs 0.27-0.33 | Worst case (+-0.03) |
  |---|---|---|---|
  | 0.11 + 0.225 (earlier design) | 0.06 + 0.225 = 0.285 | inside | 0.255-0.315, 0.015 under |
  | 0.11 + 0.25 | 0.06 + 0.25 = 0.310 | inside | 0.280-0.340, 0.010 over |
  | **0.07 + 0.25 (chosen)** | 0.0425 + 0.25 = **0.2925** | inside, 0.0075 from nominal | 0.2625-0.3225, 0.0075 under |
  | 0.07 + 0.225 (audit suggestion) | 0.0425 + 0.225 = 0.2675 | **outside** (0.0025 under) | worse |
  | 0.11 + 0.20 (audit suggestion) | 0.06 + 0.20 = 0.260 | **outside** | worse |

  The audit's 0.335 figure (0.11 + 0.225) added the coverlay that is not present at the fingers, so that stack was
  inside the window (0.285), not above it; but 0.07 + 0.25 centres better (0.2925 vs 0.285) and is the choice here.
  A worst case of exactly +-0.03 on a nominal that is not exactly 0.30 cannot fit the connector window completely with
  any option JLC offers. **Owner: confirm in JLC's order form/preview (or with support) that 0.07 mm with 0.5 oz and a
  0.25 mm PI stiffener are selectable together and that they quote about 0.29-0.30 mm in the finger area.**
- Reproducible build: `sh tools/build_all.sh` (schematic -> netlist check -> ERC -> board -> route -> DRC);
  manufacturing files: `python3 tools/fab.py`.

## 12. Verification results (final build, 2026-12-06, TCAN-34)

| Check | Tool | Result |
|---|---|---|
| Netlist = design.py (every pin, net, footprint) | `tools/check_netlist.py` on KiCad's exported netlist | **OK**: 354 pins, 95 parts |
| J2 vs panel CN1 table, J1 vs UM2488 Table 11, serializer bit map vs panel lane diagram + TI slot table, and the whole D-input map vs **TI's own reference wiring (SN65LVDS93A Fig. 15, FORMAT1)** | `tools/check_pinmaps.py` (parses the PDFs in `assets/documentation`) | **ALL OK**: 60 + 40 pins, 28 + 28 bits |
| ERC | kicad-cli `sch erc` | **0 violations** (`reports/erc.rpt`) |
| Schematic <-> board parity | kicad-cli `pcb drc --schematic-parity` | **0 issues** |
| DRC (adapter) | kicad-cli `pcb drc`, zones refilled | **0 errors, 0 unconnected**. 390 warnings, all silkscreen (silk over pads / overlapping silk on the dense 0603 area): JLC clips silk on pads and the Gerbers are plotted with "subtract soldermask"; no copper or assembly effect. Intentional, not fixed. |
| DRC (flex) | kicad-cli `pcb drc` | **0 violations, 0 unconnected** |
| Courtyard overlap | `tools/gen_pcb.py` | 0 clashes |
| JLC stock / part identity | `tools/check_bom.py` (official API) | all 33 codes found, value/MPN match, in stock (TPS61194PWPR: 47 then, 25 on 2026-12-19) |
| Firmware overlay | Zephyr build in a scratch dir | compiles; devicetree values checked (section 9) |

Post-route audit (`tools/audit_pcb.py`, `reports/audit.txt`):
- LVDS pairs U1 -> J2: 18-27 mm; intra-pair skew 0.1-4.9 mm (1-33 ps) against a 3.53 ns bit; 0-3 vias per line.
- Power nets: routed at class width except short necks where Freerouting enters fine-pitch pads (min 0.375 mm on
  VIN_PROT, 0.3 mm on VBOOST/BUCK_SW/3V3_BUCK, 0.225 mm on LCD_VDD/DISCO_3V3/one LED and the CLK pair).
  IPC-2221 (outer, 1 oz, 10 C rise): 0.225 mm carries about 0.8 A, i.e. 3x the 0.232 A LCD_VDD worst case;
  0.375 mm about 1.2 A vs 0.92 A worst-case input. [calc, acceptable]
- RGB bus J1 -> U1: 18.9-41.7 mm, spread 152 ps against about 11.8 ns setup margin.
- TPS61194 GND pins 9, 11, 17 have no room for a via between the pin row and the thermal pad; they are tied to the
  thermal pad (15 vias to In1) with 0.3 mm stubs, as TI's package expects.

Manufacturing outputs (`python3 tools/fab.py`, folder `fab/`): `LCD_Adapter_gerbers.zip` (4 copper layers, masks,
paste, silk, outline, PTH/NPTH drill + maps), `LCD_Adapter_BOM_JLC.csv` (33 lines), `LCD_Adapter_CPL_JLC.csv`
(66 placed SMT parts; DNP, test pads and the 4 hand-soldered through-hole parts excluded; JLC rotations include the community package corrections), `LCD_Flex_gerbers.zip` (stiffener on User.1), schematic and
assembly PDFs.

### Cost estimate [estimate, JLC public pricing as I know it; get the real quote before ordering]
| Item | Estimate |
|---|---|
| Parts, 2 boards (+ attrition) | about $30 ($13.56 per board at JLC unit prices) |
| PCBA setup + stencil | about $10-15 |
| Extended-part loading fees (23 types x about $3) | about $70 (owner hand-soldering J3/JP1-JP3 saves 2 types + THT fee) |
| 4-layer PCB, 5 pcs, 80 x 56 mm | about $10-25 |
| Flex, 5 pcs, 34 / 20.5 x 80 mm, PI stiffener | about $20-40 |
| Shipping | about $20-30 |
| **Total** | **about $160-230** for 2 assembled adapters + 5 flex cables |

## 13. Pre-order verification round (TCAN-34, 2026-12-06)

The owner will order and asked for more certainty. What was checked, what it found, what changed. Simulations are
first-order models with estimated inputs (they bracket the unknowns); they are not measurements.

**13.1 Video bit order [verified].** The whole 28-input map equals TI's own reference wiring for the dominant panel
format (SN65LVDS93A Fig. 15, FORMAT1: two MSBs of each colour on Y3), and the panel's lane diagram agrees
(`tools/check_pinmaps.py` parses TI's figure from the datasheet text in `assets/documentation/sn65lvds93a.pdf`).

**13.2 Discovery 3V3 rail [verified].** U20 ST1L05APU33R, 1.3 A limit (ST1L05 datasheet), feeds the whole board from
5 V; the serializer adds about 50 mA, similar to the 4.3" panel's logic it replaces.

**13.3 RGB link over the flex [simulated; tools/sim_rgb_link.py].** One line modelled as driver (Rs 20-50 ohm, edge
1-2 ns) -> 40 mm Discovery trace (60 ohm) -> flex (90-140 ohm, 5.5 ps/mm) -> adapter trace 18-42 mm (67 ohm) -> U1
input (4 pF); lossless transmission lines, validated against four analytic cases (matched: no ringing; Rs = 10 into
50 ohm open: 5.50 V first peak; arrival time; 50 -> 100 ohm step: 4.40 V). Worst case over the sweep:

| Flex | Overshoot above 3.3 V | False clock edges | Data settling (budget about 10 ns) | Result |
|---|---|---|---|---|
| 50 mm | 2.17 V | 0 | 5.8 ns | OK |
| 80 mm | 2.34 V | 0 | 7.0 ns | OK |
| 83 mm (80 + the 2.4 mm longest-conductor excess of the 0.8 mm fan-in, TCAN-62) | 2.36 V | 0 | 7.2 ns | OK |
| 100 mm | 2.44 V | 0 | 7.9 ns | OK |
| 150 mm (the original design) | 2.72 V | **2** | 9.6 ns | **FAIL** |

The overshoot would be clamped by the input's ESD diodes (not modelled); the pass/fail criteria are false clock
edges and data settling before the serializer samples (12.3 ns after launch, 2 ns setup). With R11 + C21 (100 ohm +
22 pF to ground at CLKIN, fitted) the clock has 0 false edges and 3.4-3.8 ns settling even at 150 mm. **Changes:**
flex default 150 -> 80 mm; R11/C21 fitted instead of DNP. Not modelled: crosstalk between the 24 parallel lines.

**13.4 Panel power timing [calculated; tools/sim_power_sequence.py].** Rise T1 1.7-4.2 ms (limit 0.5-20); LVDS starts
at most 7.4 ms after VDD (limit 50); data stops about 44.7 ms after STBYB (limit 33-50). Fall T9 depends on the
panel's unknown input capacitance: R4 = 100 ohm tolerated only up to 83 uF, **R4 = 47 ohm tolerates 155 uF** while
the fastest case stays at 2.2 ms (limit 0.5). **Change:** R4 100 -> 47 ohm (C23182, basic).

**13.5 Flex contents.** The flex carries no conductors for U33 pins 1 and 2 (the Discovery's own backlight boost
output, high voltage once the 4.3" panel is gone). Flex geometry audit: laid flat with copper down at both ends,
conductor k = U33 pin k = J1 pin k; a fold or twist mirrors the order, so the checklist has an UNPOWERED continuity
matrix (U33 pads 3, 4, 30, 38, 40 against TP4/TP7/TP8/TP6/TP19) before anything is powered with the flex connected.
Panel side: panel lying screen-up, ribbon straight into J2: pin 1 on the right (front view, S1 p12; contacts on the
rear face, S1 p13).

**13.6 JLC assembly.** The JLC API field `assemblyComponentFlag` reads False for every part including basic resistors, so
it carries no information. The CPL now carries the community rotation corrections for SOT-23, TSOT-23, TSSOP,
HTSSOP and the radial can (JLCKicadTools database; advice, not JLC data), the four through-hole parts are not in the
JLC order (hand-soldered), and `fab/ASSEMBLY_CHECK.md` lists where pin 1 / the cathode / the plus must be on each
IC, diode, the electrolytic and both connectors, to compare with JLC's preview.

**13.7 Still not verified (needs hardware or the owner).** SDRAM bandwidth at 1280 x 480; the panel ribbon's contact
side (inferred from drawings); whether the panel terminates its LVDS pairs itself (DNP footprints R15-R19); LTDC
clock-edge polarity; the real panel input capacitance; key-off behaviour; JLC's actual rotations for the custom FPC
connectors; whether JLC reads the flex stiffener drawing as intended; crosstalk on the flex; the unmodelled
parts of the backlight boost (taken from TI's reference design, not simulated).


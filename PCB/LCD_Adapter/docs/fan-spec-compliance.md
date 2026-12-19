# TCAN-37 LCD adapter vs. fan electrical spec: compliance review

Report only. No schematic, layout or fab file was changed. Spec: `fan-electrical-goal.md` (Rev A, sections 3-8).
Design reviewed: `PCB/LCD_Adapter/` at origin/main (TCAN-33/34, "schematic, layout and flex done, not ordered").

Tags: **[verified]** = I read the primary source this session (page/file given). **[doc]** = stated in a repo document or
vendor text I did not re-derive (design-notes, TCAN-35 notes). **[unverified]** = from memory or inference, not read.
**[calc]** = my arithmetic from tagged numbers. Anything marked **MISSING** is a number I could not find; none was guessed.

Sources read: Same Sky CFM-60BG68 datasheet (saved as `assets/documentation/cfm-60bg68.pdf`, sha256 7b428209ddb224d7;
pages 1-8, pages 6-7 also viewed as images) and the Same Sky part page for CFM-6025BG68-135-253-22 (fetched 2026-12-17);
Youritech ET088BA01-GL rev 10 (all 21 pages searched as text; pp 6-9 read); ST UM2488 Rev 10 (Tables 8, 11, 12, 17, section 6.4);
`tools/design.py` (the generator for all four .kicad_sch sheets), `docs/design-notes.md`, `docs/firmware-integration.md`,
`docs/user-todo/lcd-adapter-todo.md`, `reports/audit.txt`, `LCD_Adapter.kicad_pcb` footprint positions, and, read only, the
TCAN-35 shield notes (`TrackCAN-dash-shield/PCB/Dash_Shield/docs/design-notes.md`, `tools/design.py`; branch not merged, folder
untracked). **Not read: the STM32H745 datasheet DS12923** (not in `assets/documentation/`), so every MCU pin voltage/current
limit and alternate-function claim beyond UM2488 is MISSING or [unverified].

## 1. Owner questions (answer these first)

1. **Hold the adapter order for a fan revision, or order as-is?** Today the adapter cannot carry fan signals: J1 (the 40-way flex
   to U33) has all 40 conductors spoken for (pins 1-2 must stay unconnected; 3-40 are GND, 3V3, RGB, sync, clock, PB12/PG2/PD7/
   PD12/PD13) [verified: design.py `j1`; UM2488 Table 11]. A fan with PWM + tach needs 2 more MCU wires plus 1-2 ADC wires.
   Options: (a) add the fan connector and driver to the TCAN-35 shield, which plugs into the Discovery's Arduino headers (but it
   today wires only 3V3, GND, D5, D6 [doc]); (b) wires from Discovery headers to a new header on the adapter; (c) a separate
   small fan board. Which one? Nothing is ordered yet, so a respin of the adapter is cheap now and expensive later.
2. **What input voltage window must the fan survive and run in?** Fan allows 10.8-13.2 V [verified, datasheet p1-2]; the
   adapter's rail is battery minus a diode, about 13.3-14.0 V with the engine running [calc, see C1]. Either regulate to 12 V (a buck
   cannot regulate below its input, so cranking dips pass through; fan start voltage is 7 V, datasheet p2 [verified]) or write down
   that the fan is allowed to see up to about 14 V, which is above the datasheet maximum.
3. **What is "the project's defined transient test profile"** (spec section 4)? None exists in the repo; the adapter accepts
   a full load dump as a hobby risk (design-notes O10) [doc]. Also: is the fan's survival at the TVS clamp (38.9 V, [doc])
   required? The fan datasheet gives no absolute maximum voltage [verified: pp 1-2, 6-7 give operating range only].
4. **Which core and timers own fan PWM and tach** (M7 or M4)? Arduino D5/D6 (PA8 TIM1_CH1, PE6 TIM15_CH2) are already taken
   by RPM/VSS on the shield [doc]; D3, D10, D9, D11 are the free timer pins on the headers (section 5).
5. **Fan connector:** which 4-pin keyed/locking family, and where does it live (adapter, shield, bulkhead)? The fan's own leads
   are 26 AWG bare wires, no connector listed [verified, datasheet p5].
6. **Panel thermistor:** will you ask Youritech for R25/Beta/table and self-heating limit, or accept bench calibration
   (ice bath / room / hot plate with a reference thermometer) with the panel unpowered? The datasheet has no R/T data (T2).
7. **Fan-fault behaviour you accept:** if the fan rail is lost or shorted, may the LCD (backlight) go down with it, or must
   LCD logic survive (spec section 4 says it must)? This decides whether the fan needs its own current-limited switch.
8. **Do you want me to fetch DS12923** (STM32H745 datasheet) into `assets/documentation/` so the pin limits can be read, not
   guessed? Needed for I4, I8, I9 and section 5.

## 2. Result count

Counted by script from the Status column of section 3, using the first-listed status when a cell has two
(P2, I3, I8 count as Not met; P9 as N/A). 43 rows: **Met 4, Partly 4, Not met 14, Cannot tell 6, N/A 15**
(of which 10 N/A and 1 Not met are the section 8 acceptance-test rows A1-A11, none of which can be run yet).
Section 3 requirement rows only (P, I, T, F = 32): Met 4, Partly 4, Not met 13, Cannot tell 6, N/A 5.
Headline: the board as designed has no fan circuit and no path to carry fan signals; the spec's "regulated 12 V rail" does not exist.

## 3. Requirement table (spec sections 3-8)

Status: Met / Partly / Not met / N/A / Cannot tell. "Change" is a proposal; owner decides.

### Power (spec sections 3-4)

| # | Requirement | Status | Evidence | Change needed |
|---|---|---|---|---|
| P1 | Fan on a protected, regulated 12 V rail, not raw battery (s3, s4) | Not met | `power` sheet: J3 `VIN_12V` -> D1 SS56 -> D2 SMCJ24A -> `VIN_PROT` (TP1, C1 47 uF, C2, C3) -> U3 (3.3 V buck) and JP1 (backlight). No 12 V regulator exists [verified: design.py]. `VIN_PROT` is the battery less one diode drop; design-notes puts D1 at about 0.55 V at 0.75 A [doc]. | Add a fan-rail regulator/limiter, or record that the fan runs from `VIN_PROT` (see P2). Resolve Q2. |
| P2 | Rail stays 10.8-13.2 V in specified operation | Not met (high end), Cannot tell (low end) | Running car 13.8-14.5 V per TCAN-35 notes [doc], minus D1 about 0.5 V gives about 13.3-14.0 V [calc], above 13.2 V [verified: datasheet p1, p2]. Low end: cranking voltage is not defined anywhere in the repo; fan starting voltage 7 V [verified p2]. | Define the window (Q2). A 12 V buck sets the high end but follows the battery below about 12 V plus dropout; only a buck-boost holds 10.8 V through a crank dip. |
| P3 | At least 0.2 A continuous for the fan branch | Partly | Fan 0.06 A typ, 0.09 A max, 0.72/0.86 W, "after 3 minutes at rated voltage" [verified: datasheet p1 and part page]. No fan branch exists. Upstream: adapter 0.69 A at 12 V / 0.92 A at 9 V [doc]; plus 0.2 A = 1.12 A at 9 V [calc]. TCAN-35 F2 is 2 A slow-blow [doc]; D1 SS56 is 5 A [doc]. Narrowest copper: `VIN_PROT` neck 0.375 mm, about 1.2 A at 10 C rise [doc: audit.txt, design-notes s12] leaves about 0.08 A margin [calc]. | Route the fan branch from the J3/C1 end, not through the 0.375 mm neck; re-run `audit_pcb.py` after adding it. |
| P4 | Characterize startup/transient current before final limit | Cannot tell | Datasheet: soft start, current ramps over about 15 s; no inrush or locked-rotor current figure [verified p6-7, p1]. Auto-restart on locked rotor [verified p6] means periodic restart pulses, magnitude MISSING. | Bench: scope the fan current at 10.8/12/13.2 V, cold and locked. Pick the branch limit after. |
| P5 | Reverse battery | Met | D1 SS56 in series with the supply, TVS after it [verified: design.py]. Fan itself tolerates 10 min reverse [verified p6]. Holds only if the fan branch taps after D1. | Tap `VIN_PROT` only. |
| P6 | Transients: charging, cranking, load dump, conducted | Partly | D2 SMCJ24A, VC 38.9 V at 38.6 A [doc: design-notes s6.4, BORN datasheet read there]. Load dump above 1500 W accepted as hobby risk (O10) [doc]. No project test profile exists (grep of `docs`, `PCB`: only hardware-todo.md line 117 and O10 mention it) [verified]. Fan survival at 38.9 V: MISSING (no abs-max voltage in datasheet). | Q3. If the fan must survive the clamp, add a branch limiter/regulator rated for it; otherwise document the risk. |
| P7 | Fan failure or short must not collapse the LCD logic rail or reset the MCU | Not met | A fan short on `VIN_PROT` pulls the same node that feeds U3 (-> `LCD_VDD`) and the backlight. Only protection is the 2 A slow-blow F2 on the shield [doc], which will not blow quickly at 1-2 A. MCU is separate (shield F1 -> 5 V -> CN15 [doc]) so reset risk is lower, LCD loss is not. | Fan branch current limit (eFuse, current-limited switch, or PTC) with a rating chosen from P4 measurements. Part rating: not chosen here. |
| P8 | Local bypass near the fan connector | Not met | No fan connector or local capacitor. Existing bulk is at the J3 end (C1 47 uF 50 V, C2 10 uF, C3 100 nF) [verified: design.py]. | Add C at the fan connector, value from P4/harness length. ESR note: C1 is the only electrolytic. |
| P9 | If a load switch is used: sequencing, signal isolation when unpowered | N/A (no switch), requirements stay open | The only switch is U4 TPS22918 on `3V3_BUCK` -> `LCD_VDD`, driven by PG2 [verified: design.py]. It is a 3.3 V panel switch; do not reuse for 12 V (its 12 V rating was not read; MISSING). All 5 J1 GPIOs are used, so an enable for a fan switch has no pin either. | If a switch is chosen, enable from a spare pin (see section 5) with a pull-down so the fan is off in reset. Interacts with P10. |
| P10 | Fan must not back-power the STM32; signals isolated when fan unpowered | Cannot tell | Not designed yet. Datasheet describes no internal pull-up, clamp or input structure for PWM or tach [verified: pp 6-7], so behaviour with VCC absent is MISSING. Tach is open collector (sink only) [verified p6], so a tach pull-up to the MCU 3.3 V cannot back-power from the fan. PWM driven by an MCU into an unpowered fan is the risk. Real case: ST-LINK USB powers the MCU with 12 V off [verified: UM2488 s6.4 lists USB inputs]. | Use a buffer with Ioff (as U5 does for panel RESET/STBYB [verified: design.py]) on a rail that exists only when the fan is powered, or series R and a bench test of leakage with the fan unpowered. |
| P11 | Fan ripple/noise must not contaminate LCD logic, LVDS, analog grounds; continuous reference plane; intentional return paths | Partly | In1 is a solid GND plane, In2 DISCO_3V3, 4 layers [doc: design-notes s11]. Footprint positions: J3 at (3.8, 44) mm, U1 at (48, 27), J2 at (43, 7.2), J1 at (44, 48.8), board 80 x 56 mm [verified: pcb]. The right strip x > 56 mm holds only test pads (TP5, 8, 9, 10, 13, 7) [verified: pcb positions; courtyards not checked]. Discovery ground reaches the adapter only through flex GND pins 3, 29, 35, 36 [verified: design.py]. | Put the fan connector near J3 or in the right strip away from the LVDS corridor (U1 to J2); star the fan return at J3/C1; keep it off the flex GND path so fan current does not flow through the flex (analog sensor ground). Check in KiCad after placement. |

### Fan interface (spec section 5)

| # | Requirement | Status | Evidence | Change needed |
|---|---|---|---|---|
| I1 | Four-wire interface, colours Red +V, Black GND, Blue PWM, Yellow TACH | Met (spec text) | Datasheet p5: Red +Vin, Black -Vin, Yellow tach, Blue PWM [verified]. Spec s5 table matches. | Check on the real fan before energizing, as spec says. |
| I2 | Keyed, locking 4-position connector, strain relief, labelled signals | Not met | Only J3 (KK254, 2-pin, 12 V in) [verified: design.py]. | Add connector (Q5), silkscreen labels. |
| I3 | PWM from a hardware timer, 25 kHz | Not met (design), Met (numbers) | No PWM net or timer pin exists. Datasheet: model table 10-60 kHz (p7); generic notes 20-30 kHz (p6) [verified]. 25 kHz is inside both. | Pin choice, section 5. |
| I4 | PWM levels: 3.3 V logic compatible (VIH 2.5-6 V, VIL 0-0.7 V) | Cannot tell | VIH 2.5-6 V, VIL 0-0.7 V for this model (p7); generic p6 says VIL 0-0.6 V [verified; see C4]. MCU VOH/VOL at the load: MISSING (DS12923 not read). Fan internal pull-up and its voltage: MISSING (datasheet silent). | Design to VIL 0.6 V (the stricter number). Scope at the fan pin. |
| I5 | Series damping resistor footprint (about 100 ohm) and test point | Not met | None [verified: design.py]. | Add footprint and TP. |
| I6 | Verified reset/default PWM state that gives full speed when cooling needed | Not met | Nothing in design. H7 pins are high-Z in reset [doc: design-notes s4]. Datasheet: no statement of fan behaviour with PWM floating, 0 % duty, or minimum duty; text and Figure 3 define only duty = T1/T [verified p6-7]. Even "higher duty = faster" is not written. | Bench first: float, 0 %, 100 % and low duty on the real fan. Then choose a pull-up/pull-down. Note the backlight PWM uses the opposite idea (idle high = off, via Q1) [doc]; do not copy it blindly. |
| I7 | Do not PWM-switch the main supply | N/A | Nothing in the design switches the 12 V at all. | Keep when a switch is added. |
| I8 | Tach: open-collector output, pull up to MCU 3.3 V, about 4.7 kohm gives about 0.7 mA, max 5 mA | Not met (circuit), Partly (numbers) | No tach circuit. Datasheet p6: open collector, Vs 3.3-15 V for a 12 V fan, Ic max 5 mA, R at least Vs/Ic, VCE(sat) max 0.5 V [verified]. 3.3 V / 4.7 k = 0.70 mA; minimum R = 3.3 V / 5 mA = 660 ohm [calc]. 3.3 V is the bottom edge of the allowed Vs range; the Discovery 3V3 tolerance was not read (MISSING; design-notes only gives U20 current limit 1.3 A [doc]), so a 3.1 V rail is outside the stated Vs range. | Confirm 3V3 actual on the bench; if low, pull up to a rail at or above 3.3 V and level-limit at the pin, or ask Same Sky. |
| I9 | Keep MCU tach input within its allowed voltage at all times | Cannot tell | Pin absolute max/FT status: MISSING (DS12923 not read). Hazard: a harness short between yellow and red puts battery-level voltage on the pin. | Read DS12923 for the chosen pin; add series resistor plus clamp, sized to that limit. |
| I10 | Timer input capture, filter, ESD | Not met | None. Pins exist (section 5). | Add RC filter and ESD part at the connector. |
| I11 | 2 pulses/rev; RPM = 30 x f; 3500 RPM = 116.7 Hz | Met (spec text) | Datasheet p6: FG = 1/T x 2, N = FG x 30 [verified]. 3500 x 2 / 60 = 116.7 Hz, 8.57 ms [calc]. | Firmware. Note locked rotor gives a steady high or low level, not zero edges [verified p6 Fig. 2], so a stall appears as "no edges"; timeout logic must handle both levels. |
| I12 | Accessible PWM, tach, 12 V and GND test points | Partly | `TP1` VIN_PROT, `TP4/TP5/TP10/TP20` GND exist, all bare 1.5 mm pads [verified: design.py]. No PWM, tach, or fan-rail TP. | Add three TPs (and a fan-rail TP if a switch/regulator is added). |

### Temperature measurement (spec section 6, electrical parts)

| # | Requirement | Status | Evidence | Change needed |
|---|---|---|---|---|
| T1 | Read LCD NTC on CN1 pins 40/42 via an ADC divider | Not met | J2 pins 40 `PANEL_NTC1`, 42 `PANEL_NTC2` go only to test pads `TP14`, `TP15` (design-notes O6: "test pads only") [verified: design.py]. No divider, no route to an ADC. All J1 conductors used (Q1). | Divider off the ADC reference to a spare ADC pin (section 5). Wiring route per Q1. |
| T2 | Obtain R25, Beta/table, wiring, self-heating limit from Youritech | Cannot tell (data missing) | Datasheet p9 lists 40 NTC1 and 42 NTC2 as "Thermistor" only; text search of all 21 pages finds no R/T, R25, Beta, rated current, or whether one terminal is tied to panel ground [verified; image-only content not inspected]. Design-notes expects "kOhm" when measured (O2) [doc, not from the datasheet]. | Ask Youritech, or calibrate on the bench. First measure unpowered, with a high-impedance meter, to see if either pin is tied to GND or loads other panel circuits. Keep sense current low until the self-heating limit is known (limit MISSING). |
| T3 | Calibrate; detect sensor open/short | Not met | No circuit. | Divider ranges that make open and short distinguishable from real temperatures. |
| T4 | Independent fan-inlet/enclosure temperature sensor | Not met | None. | Needs its own connector pins and ADC channel; remote sensor wiring noise. |
| T5 | Backlight derating available | Met (hardware) | TIM4_CH1 on PD12 drives TPS61194 PWM through Q1; firmware not written [doc: firmware-integration.md, design-notes s4]. | Firmware only. |
| T6 | Fan outside -10 to +70 C: inhibit; display rated -30 to +85 C | N/A (policy/thermal) | Fan -10 to 70 C [verified: datasheet p2, part page]; panel -30 to +85 C ambient [verified: Youritech p6]. Panel figure is ambient, not panel surface. | Enclosure thermal test (spec s8). |
| T7 | Firmware thresholds, hysteresis, soft-start window | N/A (firmware) | No thermal/PWM/ADC code in `DigitalDash_Node` [verified: grep, only `app.overlay` and `main.c` with no timer/ADC use]. Soft start about 15 s [verified p6]. | Firmware ticket. |

### Firmware / telemetry (spec section 7)

| # | Requirement | Status | Evidence | Change needed |
|---|---|---|---|---|
| F1 | Non-blocking task, hardware timer PWM/capture, M7/M4 untouched | Cannot tell | Core ownership TBD in spec; M4 owns FDCAN1 (PH13/PH14) [doc: m4 `app.overlay`]; M7 owns LTDC, PLL3 [doc]. Pin and timer choice is in section 5. | Q4. |
| F2 | Tach-fault detection, sensor-fail conservative mode, CAN telemetry | N/A (firmware) | CAN IDs and rates TBD in spec. | Firmware ticket. |

### Acceptance tests (spec section 8)

All are bench or vehicle tests on a fan that has not been wired; none has been run. Status "N/A" means "not assessable from
the design"; the last column says what the PCB must provide so the test can be run.

| # | Test | Status | What the PCB must provide |
|---|---|---|---|
| A1 | Confirm pinout, polarity, operating current | N/A | Current-limited bench lead; a fan connector with labelled pins. |
| A2 | Rail 10.8-13.2 V incl. startup | N/A | Fan-rail TP and a rail that exists (P1, P2). |
| A3 | Scope PWM 25 kHz, levels, reset behaviour | N/A | PWM TP and series-R footprint (I5, I12). |
| A4 | Tach vs independent RPM reference | N/A | Tach TP (I12). |
| A5 | Startup, minimum duty, stop/restart, duty-to-RPM | N/A | None beyond A3. |
| A6 | Obstruction, unplugged fan, tach disconnect, signal shorts, sensor faults on a current-limited bench | N/A | Fan branch current limit (P7), clamp/series R on tach (I9), sensor open/short detect (T3). |
| A7 | Noise does not cause display corruption, resets, CAN errors | N/A | Return-path placement (P11). |
| A8 | Installed airflow/noise/temperatures | N/A | Enclosure and inlet sensor (T4). |
| A9 | Heat soak, cold start, vibration | N/A | Fan not rated below -10 C [verified datasheet p2]; panel/adapter ratings not reviewed here. |
| A10 | Review protection, sequencing, DRC/ERC before ordering | Not met | This document is the review; ERC/DRC on the current board are clean (0/0) but do not include any fan circuit [doc: design-notes s12]. Re-run after the fan change. |
| A11 | Driver warnings in degraded cooling | N/A | Firmware/policy (full-screen alert policy is undecided in project memory notes). |

## 4. Spec contradictions with datasheets or the existing design

| # | Spec says | Source says | Effect |
|---|---|---|---|
| C1 | s3 diagram: "Protected, regulated 12 V rail" feeds the fan | Design has no regulated 12 V rail; `VIN_PROT` = battery less diode [verified: design.py], about 13.3-14.0 V running [calc] vs fan max 13.2 V [verified] | P1, P2. The spec describes an architecture that is not on the board. |
| C2 | s1/s3: fan integrated into the adapter PCB, STM32 timer drives PWM, timer captures tach, ADC reads NTC | Adapter reaches the MCU only through the 40-pin flex, fully allocated [verified: design.py, UM2488 Table 11] | Q1. No path for 2 timer and 1-2 ADC signals as designed. |
| C3 | s4: fused/protected input, "do not connect directly to raw battery" | Fuse is not on the adapter: it is F2 on the TCAN-35 shield, 2 A, sized for the LCD adapter alone (0.92 A) [doc] | The fan adds load to a fuse that was sized without it; fine at 1.12 A [calc] but it cannot protect the fan branch (P7). |
| C4 | s5: PWM VIL 0-0.7 V, "also within the generic guidance on page 6" | Datasheet disagrees with itself: model table p7 VIL 0-0.7 V and 10-60 kHz; generic p6 VIL 0-0.6 V and 20-30 kHz [verified] | 25 kHz satisfies both. Use 0.6 V as the design limit. |
| C5 | s5: tach "pull up to MCU 3.3 V" | Datasheet Vs range is 3.3-15 V for a 12 V fan [verified p6]: 3.3 V nominal is on the boundary | I8. A 5 % low 3V3 rail falls outside the stated range. |
| C6 | s5: "Confirm ... behavior at stall" (implies stall = no pulses) | Stall output is a steady VFG or VCE level, which one depends on rotor position [verified p6] | Tach-fault logic must not rely on "low = stalled". |
| C7 | s2/s4 omit the fan's starting voltage | 7 V minimum to start [verified p2] | Relevant to cranking window (P2). |
| C8 | s6: LCD temperature from CN1 NTC pins | Panel datasheet gives only the pin names [verified p9]; adapter wires them to test pads [verified: design.py] | T1, T2. |
| C9 | s3: "optional load switch" | The only switch on the board is 3.3 V and uses the only spare-looking GPIO (PG2); all 5 J1 GPIOs used [verified: design.py] | P9. |

Things that match: current 0.06/0.09 A, power 0.72 W, 3500 RPM, 14.7 CFM, 0.15 in H2O, 25.3 dBA, -10 to 70 C, 10.8-13.2 V,
tach 5 mA, 2 pulses/rev, soft start about 15 s [all verified: datasheet pp 1-2, 5-7 and part page]. The 37.3 Pa figure is
0.15 x 249.09 Pa [calc], consistent.

## 5. Pin availability on the STM32H745I-DISCO headers (UM2488 Rev 10)

Source: Table 8 (Arduino CN2/CN3/CN6/CN7), Table 12 (STMod+ P1), Table 17 (I/O assignment), Table 11 (LCD connector) [verified].
Alternate-function lists in Table 8 show **one** timer function per pin; other timers on the same pin are not listed
there, so a "no timer" claim would be [unverified] (DS12923 not read).

| Pin | Header | Function in UM2488 | Fit for | Conflicts |
|---|---|---|---|---|
| PA8 | D5 | TIM1_CH1 | tach capture | **Taken**: RPM input on the TCAN-35 shield [doc] |
| PE6 | D6 | TIM15_CH2 | tach/PWM | **Taken**: VSS input on the shield [doc] |
| PA6 | D3 | TIM3_CH1 | PWM or tach | none found in UM2488 (Table 17: ARD_D3 only) |
| PB4 | D10 | TIM3_CH1 (also SPI2_NSS) | PWM or tach | same timer channel as PA6: use one of PA6/PB4, not both. Table 17: ARD_D10 |
| PB15 | D11 | TIM12_CH2 (also SPI2_MOSI) | tach capture | none found |
| PH15 | D9 | TIM8_CH3N | PWM (complementary channel, needs BKIN/MOE setup) | none found |
| PC0 | A0 | ADC123_IN10 | NTC / inlet sensor | Table 17: ARD_A0 only |
| PF8 | A1 | ADC3_IN7 | NTC / inlet sensor | Table 17: ARD_A1 only |
| PA0_C, PA1_C | A2, A3 | ADC12_IN0 / IN1, analog only | ADC only | footnote: analog input only, 1 mA limit as digital. Tach/PWM not allowed. PA1 is also MII_RX_CLK (Ethernet) on the digital pad |
| PC2_C/PD13, PC3_C/PD12 | A4, A5 | ADC3_IN0/IN1 **or** I2C4 | avoid | PD12/PD13 are the adapter's backlight PWM (TIM4_CH1) and FAULT [doc]; the Arduino pin shares them |
| PA3 / PA4 | STMod+ P1 pins 14 / 13 | "PWM" / "ADC" | PWM / ADC | not wired to the shield; PA3, PA4 timer/ADC channel numbers [unverified] |

LTDC conflict check: LCD connector pins map to PI15, PJ0-15, PH9, PI0, PI1, PK2-7, PI14, PI12, PI9, PD7, PG2, PD12, PD13
[verified: Table 11]; none of the candidate pins above is in that list. Used by the adapter design but not LTDC: PB12 (panel RESET,
also LCD_RST per design-notes [doc]), PD7, PG2, PD12, PD13.
Other timers already claimed in the repo: TIM4 (backlight, PD12) [doc: firmware-integration.md]; TIM1 and TIM15 (RPM/VSS)
[doc: TCAN-35]. Zephyr's own use of timers (tick, LVGL) was not checked [unverified].
No signal reaches the adapter from any header today; the shield wires only 3V3, GND, D5, D6 [doc].

## 6. Suggested minimum change set (if the owner wants spec compliance)

1. Decide Q1 and Q2 first; the rest follows from where the fan connector lives.
2. Add a 12 V fan branch off the J3 end of `VIN_PROT` with: current limit/short protection, local bypass, fan-rail TP.
3. PWM: MCU pin (e.g. D3/PA6) -> series R footprint -> fan blue, buffer/Ioff and default state chosen after the bench test (I6, P10).
4. Tach: pull-up to a verified 3.3 V rail, series R, filter, clamp, TP -> capture pin (e.g. D11/PB15).
5. NTC: divider(s) to A0/A1 for the panel NTC and an inlet sensor; ranges for open/short; Youritech data or bench calibration.
6. Re-run `tools/build_all.sh` (ERC/DRC/parity, `audit_pcb.py`) and update the BOM/CPL; this review changed none of these.

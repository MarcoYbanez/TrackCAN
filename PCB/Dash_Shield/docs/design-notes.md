# Dash shield for the STM32H745I-DISCO (TCAN-35, fan and mounting tail TCAN-38): design notes

Tags: **[verified]** = read in a primary source this session, or proved by a script in `tools/`; **[doc]** = a repo or vendor
statement I did not re-derive; **[estimate]** = my arithmetic or a guess with the assumption stated; **[unverified]** = not read;
**OPEN** = needs the owner or the bench. Datasheets read are saved in `assets/documentation/` (list in section 12).

**Order type changed in TCAN-38 (read this first):** the shield is no longer a pure hand-built "PCB only" order. It has exactly one
SMD part, **D4 (SOT-23 PESD1CAN, existing since TCAN-35)**. The owner has no hot-air gun and no microscope, so D4 goes through
**JLCPCB PCB + assembly** (LCSC C15771, Nexperia PESD1CAN,215, extended library, 2249 in stock on 2026-12-17 [verified, JLC API,
`tools/check_jlc.py`]); files: `fab/Dash_Shield_JLC_BOM.csv`, `fab/Dash_Shield_JLC_CPL.csv` (check the part rotation in JLC's preview).
Everything else is through-hole and hand-soldered. All parts added by TCAN-38 are through-hole.

**D4 in detail (audit B2/B3, decision: the part is not changed):**
- **Pinout is not confirmed from a primary source** (the Nexperia SOT-23 datasheet could not be fetched). Before trusting it, diode-test the 10 PESD1CAN parts you own
  (DigiKey 5272-PESD1CANCT-ND): in diode-test mode the common pin (pin 3, the single pin on one side of the SOT-23) must read about 0.5-0.9 V to each of the other two pins in one
  polarity and open in the other (a bidirectional array: two back-to-back diode pairs share the common pin), and pins 1 and 2 must read open to each other. If a different pin is the common one, stop.
- **Rotation in JLC's preview:** upload gerbers + BOM + CPL; in the 3D/placement preview the SOT-23 must sit with its single pin (pin 3, GND) on the single-pad side of the footprint,
  the two-pad side carrying CAN H and CAN L. If it is turned 180 degrees, fix the rotation in the JLC CPL screen. A 180 degree error puts the CAN lines on the common pin and shorts the bus.
- **Status:** Nexperia lists the SOT-23 PESD1CAN as **"Not for Design In"** (nexperia.com/product/PESD1CAN, seen in a web search 2026-12-17, the page itself not opened by me); the
  production family it lists, PESD1CANFD24L-Q, was not read. JLC still stocks C15771.
- **Options** (owner decides; the owner prefers JLC for SMD): (1) keep JLC assembly after the preview check (default); (2) PCB-only and hand-solder one owned PESD1CAN with flux, or on the
  owned SparkFun SOT-23-to-DIP adapter (1568-00717-ND) only if you accept a SOT-23 joint: that needs a new footprint (design change); (3) omit D4, which breaks the node rule (ESD diode on the pair).
- **Through-hole alternative: none found.** I searched for an axial/DIP CAN ESD array: every CAN-specific part found (TI ESD2CAN24/ESD2CANFD24, Littelfuse SM24CANB, Bourns CDSOT23-T24CAN, Nexperia
  PESD2CAN) is SOT-23 or smaller, and an axial TVS (1.5KE/P6KE class) has far too much capacitance for CAN edges (no datasheet read for a through-hole CAN part: none found).
## 1. What it does
Arduino Uno V3 shield (68.58 x 53.34 mm body, Uno mounting holes) that plugs into the Discovery's Arduino connectors CN2/CN3/CN6/CN7.
Those connectors are on the Discovery's **bottom** side [verified, UM2488 Rev 10 figure 5]; the shield sits behind the Discovery,
components facing away from it. TCAN-38 adds a **tail**: the outline grows to 80 x 82.3 mm (section 8) for four M3 holes that carry the
LCD adapter and for the fan circuit. The Uno body (header pattern, its four holes, every TCAN-35 part) is unchanged
(`tools/check_mech.py`: 32 of 32 parts at the identical position and rotation [verified]).
- **J1 trunk tap** (KK 4-pin, same order as every node: 12 V, GND, CAN H, CAN L).
- **Discovery power:** F1 1 A T -> Q1 reverse-polarity P-FET -> D3 1.5KE24A -> U1 OKI-78SR-5 (owned) -> **J4 USB-A** -> short
  USB-A to Micro-B cable -> the Discovery's **USB PWR connector CN15, jumper JP8 on USBPWR** [verified, UM2488 6.4: one of the
  five documented 5 V inputs, "supplying up to 500 mA"]. Not the Arduino VIN pin: UM2488 6.4 allows **7-12 V** there (a running
  car is 13.8-14.5 V) and the regulator behind it is not named. The shield's header connects to the Discovery **only** at 3V3, GND,
  D5, D6 and, since TCAN-38, D3, D10, A0, A1 (signals only; 5V and VIN stay unconnected).
- **LCD adapter power:** F2 2 A T straight from J1 -> J3 (KK 2-pin, pin 1 = +12 V), the adapter's own J3. Adapter draws 0.69 A at
  12 V / 0.92 A at 9 V [doc], has its own reverse diode and TVS.
- **CAN:** H/L pass through to J5 (H, GND, L) wired to the Discovery's own CAN connector; D4 PESD1CAN, JP1 + R3 optional 120 ohm.
- **RPM and speed:** J6 -> 1.82k -> H11L1 optocoupler -> **D5 = PA8 (TIM1_CH1)** and **D6 = PE6 (TIM15_CH2)** [verified, UM2488 table 8].
- **Exhaust fan (TCAN-38):** F3 -> U4 LM2940T-12.0 -> J7, PWM on D3 (PA6), tach on D10 (PB4), two NTC inputs on A0/A1 (section 4).

## 2. Numbers (TCAN-35, unchanged)
- H11L1M [verified, onsemi datasheet]: VCC 3-15 V (3.3 V used), IF(on) max 1.6 mA (at VCC 5 V), IF max 30 mA, LED reverse 6 V.
  **TCAN-61: R4/R6 are 1.82k (Yageo MFR-25FRF52-1K82; the 1.8k was out of stock).** LED current [derived, `verify_independent.py`; VF 1.2 V typ, 1.5 V / 1.0 V max/min are
  assumptions, the datasheet was not re-fetched; IF(on) 1.6 mA, IF 30 mA, VR 6 V are the datasheet values quoted above]:

  | signal | nominal (1.82k, VF 1.2) | worst case (1.01 x R, VF 1.5 / 0.99 x R, VF 1.0) | limit | margin |
  |---|---|---|---|---|
  | 5 V | 2.09 mA (1.8k was 2.11 mA) | 1.90 mA | turn-on 1.6 mA max at VCC 5 V | +0.30 mA, 19 % |
  | 12 V | 5.93 mA | 5.71 .. 6.11 mA | 30 mA continuous | x4.9 |
  | 14.5 V | 7.31 mA | 7.07 .. 7.49 mA, R dissipates 0.10 W (0.25 W rating) | 30 mA continuous | x4.0 |
  | reverse (-14.5 V) | 7.8 mA through D5/D6 | LED sees the 1N5819 drop, 0.6 V max at 1 A, far less at 8 mA | VR 6 V | >= 10 x |

  Turn-on margin falls from about 20 % (1.8k at the same worst case: 1.93 mA) to 19 %: still above the threshold. Check on the bench with the real signal (to-do).
- Power budget [estimate]: Discovery <= 0.5 A at 5 V -> about 0.25 A at 12 V through F1; LCD 0.69-0.92 A through F2; fan branch
  up to about 0.14 A through F3 and F1 (section 4; **this 0.14 A is an ESTIMATE**: 0.09 A fan + a guessed 0.045 A regulator ground current). J1 / VBAT_RAW carries about 1.3 A on 0.6 mm tracks (1.65 A, IPC-2221 [estimate]).

## 3. Checks (all run by `sh tools/build_all.sh`, from PCB/Dash_Shield)
Result of the last run [verified]: netlist == design (166 pins, 59 components), **ERC 0**, **DRC 0 errors / 0 unconnected / 0 schematic
parity**, GND connectivity 0 isolated groups, trace audit, `check_fan.py` 0 FAIL (8 WARN), `check_owned.py` 0 FAIL, `check_mech.py` 0 FAIL,
`verify_independent.py` 0 FAIL, `check_jlc.py` D4 found. Silkscreen DRC warnings only, plus five expected `lib_footprint_mismatch`
warnings: A1 (its whole-board courtyard replaced by courtyards around the header rows and holes) and H1-H4 (the 3.45 mm courtyard of
the tail holes removed so it does not clash with the Uno hole keep-out). The audit still flags the thinnest GND *track*: GND is a
solid pour on both layers with stitching vias, which carries the return current (unchanged since TCAN-35).

| script | what it proves |
|---|---|
| `check_netlist.py`, ERC, DRC | KiCad netlist == `design.py`; electrical and layout rules |
| `check_fan.py` | every datasheet number it uses is looked up in the saved PDF text first; fan rail window, regulator heat, fuse and current-limit coordination, PWM levels and reset default, tach current and levels, NTC ranges, MCU pin limits, isolation graph |
| `verify_independent.py` | second path: reads KiCad's own netlist (not `design.py`), checks spec sections 4-5 item by item, re-derives the rail window by corner enumeration and a closed form |
| `check_mech.py` | tail holes vs the adapter's holes read from `LCD_Adapter.kicad_pcb` (73 x 49 mm, rigid fit), existing parts unmoved against commit 9c2a6d9, standoff clearance, J7 footprint vs the Molex drawing, C9 distance to J7, fan copper at least 3 mm from the RPM/SPEED/CAN copper (measured 6.6 mm) |
| `check_owned.py` | every part marked owned is on the owner's DigiKey invoices in sufficient quantity (part numbers only; private folder read-only) |
| `check_jlc.py` | D4's LCSC code exists in the JLC library with stock (needs network) |

## 4. Fan circuit (TCAN-38)
Spec: `PCB/LCD_Adapter/docs/fan-electrical-goal.md` Rev A, sections 4-6. Fan: Same Sky CFM-6025BG68-135-253-22 (10.8-13.2 V, 0.06 A
typ / 0.09 A max, starts at 7 V, 3500 RPM +-10 %, PWM 10-60 kHz, tach open collector) [verified, `cfm-60bg68.pdf` pp 1-2, 5-7].

### 4.1 Power: topology and why
Battery (J1) -> F1 -> Q1 (reverse polarity) -> D3 (TVS) -> **F3 0.315 A T** -> **U4 LM2940T-12.0** (TO-220) -> J7 pin 1. The fan branch
taps the `+12V` node *after* Q1 and D3, so it has reverse-battery and surge protection from the standard input block, and it has its
own fuse, separate from F2 (F2 is on the raw `VBAT_RAW` node and feeds only J3).
- **Why a low-dropout linear regulator and not a buck:** a buck cannot regulate below its input, and a 12 V output from a 12-14.8 V
  battery needs a low-dropout part. LM2940: output **11.40-12.60 V** over temperature (fan window 10.8-13.2 V), dropout 0.2 V max at
  100 mA, input 6-26 V operating, **60 V / 100 ms survival (LM2940-N, the orderable T grade)**, short-circuit current 1.6 A min, reverse
  input -15 V DC, thermal shutdown, -40 to 125 C [verified, TI SNVS769J tables 6.1, 6.3, 6.7, orderable table]. The TO-220 is
  hand-solderable. Rejected: L4940V12 (the 12 V version is D2PAK only; 17 V max operating input and 30 V absolute max, below the TVS clamp
  [verified, ST DocID2141 Rev 14]); a 12 V buck module (the OKI-78SR 12 V parts need an input above the battery's low end [unverified]).
- **Rail window [verified by `check_fan.py` and `verify_independent.py`, two methods agree]:**

| battery | fan rail (worst case) | in 10.8-13.2 V? |
|---|---|---|
| 14.8 V (charging, worst) | 12.60 V max | yes |
| 12.0 V (engine off) | 11.19 V min | yes |
| 11.61 V | 10.80 V | edge of the window |
| 7.81 V | 7.0 V (fan starting voltage) | fan can still start, outside the window |
| below about 7.8 V (cranking) | follows the battery | no |

  Series drop 0.61 V = F3 3.5 ohm max (1100 mV at In, Schurter) x 0.135 A + (F1 0.15 ohm max + 0.2 ohm Q1/tracks allowance) x 0.385 A.
  **OPEN:** below 11.6 V (cranking, a flat battery) the window is not held: the fan slows or stops and auto-restarts when the rail returns
  [verified: fan "auto restart", p6]. Accepted by default because the thermal time constant is minutes; a buck-boost would be needed to hold it.
- **Fault isolation (spec 4: a fan short must not drop the LCD rail or reset the MCU):** F3 0.315 A T opens on a regulator short:
  the LM2940 delivers at least 1.6 A = 5.1 x In, where the FST table gives 0.15-3 s at 4 x In and 0.02-0.3 s at 10 x In, so F3 clears
  within 3 s at the latest [verified, Schurter FST 5x20 pre-arcing table]. The regulator's own current limit and thermal shutdown act
  first [doc: TI]. During the fault the `+12V` node sags at most 0.65 V [estimate], far above the OKI-78SR input floor [unverified: OKI
  datasheet not read], so the Discovery stays up; the LCD feed `LCD_12V` is only F2 and J3, on the battery side [verified: netlist check].
  Not proved: that F3 opens before F1 for worst-case tolerances (F1 at 1.85 x In: minimum time not tabulated, about 10 s read by eye
  from the curve). The MCU does not depend on it.
- **Heat (ESTIMATE, audit R1/R2):** the LM2940's ground current is in its high "dropout mode" for the whole 12-14.8 V battery range (Vin - Vout < 3 V, TI p1). The 12 V table gives
  no number for that region; fig. 5 (a **5 V part**, read by eye) shows about 40-48 mA at 100 mA load, so **0.045 A is an estimate** and so are the 0.14 A branch current and 0.89 W
  (14.8 V in, 12 V out, 0.09 A). **Without a heat sink** the free-air TO-220 (62.5 C/W, onsemi FQP47P06 sheet, same package, reported by the audit: LM2940's own 23.3 C/W assumes a heat
  sink) gives Tj 126 C at 70 C ambient: above the 125 C recommended limit. **So U4 gets a clip-on heat sink: Aavid/Boyd 576802B00000G**, plug-in style with four spring clips, 27.3 C/W,
  19.05 mm high, 14.48 x 12.70 mm plan [verified, its datasheet, saved]. With TI's 1.1 C/W junction-to-case (bottom) and a guessed 2 C/W dry contact: Tj 97 C at 70 C ambient [estimate].
  The sink is at the tab potential = GND (TI pin table: tab = GND), clear of Q1 (whose tab is the live drain, 50 mm away) and the adapter standoffs; `check_mech.py` proves the sink's footprint
  touches no other part (U4 and C7 were moved to make room). Orientation of the 14.48 x 12.70 box is my reading of the drawing: confirm with the part.
  **The first bench step (A0) measures the real branch current and ground current**, then `check_fan.py`'s ASSUME is updated.
- **Part status (audit R8):** the audit reported a TI end-of-life / last-time-buy flag on LM2940T-12.0/NOPB. My own search (2026-12-17) found Octopart "LIFEBUY" on the sibling LM2940T-12.0 (stale,
  two years old), "Production/Active" on the NOPB part and no TI or DigiKey notice: **unconfirmed**. Buy 2 now. **Fallback:** LM2940CT-12/NOPB, same TO-220 pinout, same datasheet (C grade: 45 V / 1 ms
  instead of 60 V / 100 ms, 0 to 125 C instead of -40 to 125 C [verified, SNVS769J 6.1, orderable table]): still above the 33 V clamp for short pulses, weaker for a long load dump.
- **Output capacitor:** C8 47 uF 50 V Nichicon UPV1H470 (owned). TI requires >= 22 uF and ESR 0.1-1 ohm (about 0.1-1.8 ohm at this light
  load, fig. 27) [verified]. The UPV's ESR (0.42 ohm max at 100 kHz, 20 C) is from a distributor listing [unverified], and
  aluminium ESR rises sharply when cold (TI: about 30 x from 25 to -40 C): **OPEN, bench step A-LDO.** C7 1 uF input capacitor (TI: 0.47 uF
  if far from the supply filter), C9 100 nF at J7.

### 4.2 PWM (D3 = PA6)
PA6 -> R10 4.7k -> **Q2 2N3904** base; R11 100k base to GND; collector = the line, pulled up by R8 4.7k to the shield **+5 V**, R9 120 ohm series, J7 pin 4.
- Fan input: 10-60 kHz, VIH 2.5-6 V, VIL 0-0.7 V (this model; the generic note p6 says 2.5-5.0 V and 0-0.6 V; design to the stricter) [verified, p6-7].
  Line high = 4.75-5.25 V ([estimate]: 5 V +-5 %, OKI-78SR-5 accuracy not read), low <= 0.2 V (VCE(sat) max [verified, 2N3904/D]).
- **Safe default state:** with PA6 high-Z (reset, boot, M4 not yet running) R11 holds Q2 off (pin leakage 250 nA [verified, DS12923 table 59] x 100k = 25 mV), so the line sits
  at 5 V = **full speed, if "high" means full speed**: the fan datasheet defines duty = T1/T only and says nothing about a floating or
  0 % input [verified]. **OPEN, bench test A3.** The interface is inverted: MCU high = line low; firmware sets the timer output polarity.
- **Why not the owned 2N7000:** VGS(th) is 0.8-3.0 V and RDS(on) is only specified at VGS = 4.5 V [verified, onsemi 2N7000/D Rev 8]; the PA6
  high level is 3.135-3.3 V, so the on-resistance at 3.3 V is not guaranteed. The 2N3904 saturates with a forced beta of 2.8 (hFE >= 70 at 1 mA).
- **Isolation:** no resistive path joins the fan lines to PA6; only Q2's junctions do [verified, graph check]. PA6 sources about 0.4 mA.
- Test point TP3 at the fan pin. Edge: 10-90 % about 5 us with a guessed 470 pF load; duty above about 25 % is clean (the thermal table
  never goes below 35 %).

### 4.3 Tach (D10 = PB4)
Yellow -> TP4 / R12 4.7k pull-up to **+3V3** (spec) -> R13 4.7k -> **PB4**, with C10 10 nF and **D7 1N5231B 5.1 V** from the pin to GND.
- Open collector, Ic <= 5 mA, R >= Vs/Ic; 3.3 V / 4.7k = 0.70 mA (0.74 mA at 3.47 V) [verified numbers, p6]. The fan's Vs range starts
  at 3.3 V, so a 3V3 rail 5 % low is outside it (spec contradiction C5 of TCAN-37): **OPEN**, measure the Discovery 3V3.
- Levels at the pin: low 0.5 V (VCE(sat) max) loaded by PB4's internal pull-up (30 k worst) through R13 = 0.86 V < VIL 0.3 VDD = 0.94 V; high 3.11 V > 0.7 VDD
  [verified, DS12923 table 59]. The margin is thin with the pull-up on: **disable it in firmware.**
- Harness short of the yellow wire to 12-24 V: D7 holds the pin at <= 5.355 V (1N5231B max [verified]); PB4 is an FT pin with absolute max
  min(VDD + 4 V, 6 V), and the pull-up/pull-down must be off above 4 V [verified, DS12923 table 10 and its note 4]; D7 current 1.9-4 mA.
- 2 pulses per revolution: **RPM = 30 x tach Hz** (3500 RPM = 116.7 Hz, 8.57 ms; 3850 RPM = 128 Hz) [verified, p6]. A stalled
  rotor gives a **steady level (high or low)**, not zero edges [verified, p6].
- Filter: tau 94 us; the 25 kHz PWM pickup is attenuated 23 dB.

### 4.4 Temperature inputs
Both: 10k from +3V3, **47k + 100 nF** into the ADC pin, 2-pin KK connector (pin 1 sense, pin 2 GND).
- **J8 inlet NTC -> A0 = PC0**, remote **Vishay NTCLE100E3103JB0** (10 k, B25/85 3977 K, -40 to 125 C, radial; dissipation factor 7 mW/K) [verified, Vishay
  29049]. Voltage 3.22 V at -40 C, 1.65 V at 25 C, 0.49 V at 70 C, 0.11 V at 125 C; open (3.30 V) and short (0 V) are separate from the
  ends of the range. Self-heating 0.04 K.
- **J9 LCD panel NTC -> A1 = PF8.** The panel NTC (CN1 pins 40/42) is on the **LCD adapter**, whose J2 pins 40/42 go only to test pads
  TP14/TP15 [doc: TCAN-37 review]. **How it reaches an ADC:** a new 2-wire lead from the adapter's TP14/TP15 pads to J9. **OPEN
  (owner): it needs this new cable.** R25/Beta are unknown (the Youritech datasheet has no R/T table [doc, TCAN-37]); first measure the
  panel NTC unpowered with a high-impedance meter to see whether one pin is tied to panel ground, then calibrate on the bench. J9's pin 2 = GND
  assumes one terminal may be grounded: confirm that before connecting.
- **47 k series** (an improvement made while checking: 4.7k would inject 2.3 mA if a 12-14.8 V lead is plugged in by mistake; 47k limits it to
  0.23 mA at 14.8 V). DS12923 table 58 lists positive injection on these pins as NA: residual risk, and there is **no mechanical keying** between J3, J8, J9.
- ADC pins: PC0 FT_a, PF8 FT_ha, 4 V maximum when used by the ADC [verified, DS12923 table 10 note 5]; normal level <= 3.3 V.

### 4.5 Connector, test points, noise
- **J7 = Molex 22-23-2041**, KK 254, 4 circuits, vertical, **friction lock** (Lock to Mating Part: yes, Polarized to Mating Part: yes, 4.0 A per contact),
  mates the housing 22-01-3047 (2695 series) and the KK crimps you already use [verified: Molex 6373 product page and drawing SD-6373-001
  (pitch 2.54, hole 1.02 mm recommended); that 22-01-3047 is a 2695-series housing is a distributor listing [doc]].
  Pin order = the fan's wire list: 1 red +12 V, 2 black GND, 3 yellow tach, 4 blue PWM [verified, fan p5; check the colours on the
  delivered fan before energising]. **A friction lock is a retention ramp, not a positive latch: OPEN, connector choice for the owner;**
  **J1 and J7 are both 4-pin KK with the same housing: nothing stops a mis-mate** (the trunk harness in J7 would put battery voltage on the regulator output and CAN H/L on the tach and
  PWM lines); likewise J3 (fused 12 V out), J8 and J9 are all 2-pin KK. **Design fix evaluated (audit R3), not applied:** a different through-hole family for J7 (Molex Micro-Fit 3.0, 4-position,
  positive latch, physically incompatible with KK) and different pin counts for J8/J9 would remove the mis-mate. Not applied because: no Micro-Fit datasheet or footprint was read, it needs a new
  crimp tool and terminals you do not own (no crimp tool is on your invoices), the tail has no room for 5- and 6-pin NTC headers beside the heat sink, and every change re-routes the board.
  **Recommendation (owner decision):** before ordering, change **J7 only** to Micro-Fit 3.0 if you will buy the crimper; keep J8/J9 KK, 47 k protected, and colour-code and label all
  KK leads (J1 red, J7 white with a "FAN" sleeve, J3/J8/J9 different colours).
- Test points (2 mm THT pads): TP1 fan rail, TP2 GND, TP3 PWM at the fan pin, TP4 tach at the connector, grouped beside J7.
- Noise: the fan circuit lives in the tail; its copper stays at least 6.6 mm from the RPM/SPEED opto and CAN copper (rule 3 mm) [verified, `check_mech.py`].
  The fan runs from its own regulator output, and its return current goes straight to the GND pour.

### 4.6 Back-power
The only DC paths from the fan connector to an MCU pin are the tach resistor (pull-up and clamp keep it at <= 5.36 V) and Q2's collector.
The fan lines are pulled up only to the shield's own 5 V and the Discovery 3V3, never to 12 V [verified, graph check]. Double fault (yellow
to 12-14.8 V with the Discovery 3V3 absent) pushes 2.4 mA through R12 into the 3V3 net: harmless with the Discovery running, untested
otherwise. The fan's internal PWM/tach pin structure is not in its datasheet: **bench test A6.**

## 5. Pin map [verified]
| Discovery pin | MCU | use | source |
|---|---|---|---|
| D3 (A1 pin 18) | **PA6** | fan PWM out. AF9 = **TIM13_CH1** (use this). AF2 = TIM3_CH1 | DS12923 Rev 3 AF and pin tables; UM2488 table 8 |
| D10 (A1 pin 25) | **PB4** | fan tach in, **TIM3_CH1** (AF2). Reset function NJTRST | same |
| A0 (pin 9) | **PC0** | inlet NTC, ADC123_INP10 | same |
| A1 (pin 10) | **PF8** | LCD NTC, ADC3_INP7 | same |
| D5 / D6 | PA8 / PE6 | RPM TIM1_CH1 / speed TIM15_CH2 (unchanged) | UM2488 table 8 |

UM2488 table 8 lists **TIM3_CH1 on both PA6 and PB4**, so the manual alone allows only one of them as a timer. DS12923 shows PA6 also has
TIM13_CH1 (AF9), so PWM uses **TIM13_CH1 on PA6** and the tach uses **TIM3_CH1 on PB4**: no conflict [verified]. UM2488 table 17: all four pins are
only the Arduino signal (no Ethernet, LCD, SDMMC or other use). Pin limits [verified, DS12923]: PA6 FT_a, PB4 FT, PC0 FT_a, PF8 FT_ha; absolute VIN
max min(VDD + 4, 6) V (4 V on an ADC pin); sink 20 mA per pin; VIL 0.3 VDD, VIH 0.7 VDD; injection -5/+0 mA.
**Still not confirmed:** PA6's reset state (analog/floating by ST convention, RM0399 not read; R11 makes it moot), M4 access to TIM13/TIM3/ADC
(peripheral allocation, RM0399), and Zephyr's own use of TIM3/TIM13.

## 6. Thermal table, from spec section 6 (initial tuning values, not manufacturer limits)
| LCD temperature | cooling request |
|---|---|
| below 40 C | off or lowest verified stable speed |
| 40-50 C | 35 % duty or verified minimum |
| 50-60 C | ramp 35 % to 80 % |
| 60 C and above | 100 % duty, within the fan limits |

About 3 C hysteresis; full speed for the first ~15 s (soft start [verified, fan p6]); start with the line high (the default). Backlight derating when the
inlet sensor nears 65 C; inhibit the fan outside -10 to +70 C [verified, fan p2; spec 6]. Duty is the fan's **line** duty; the timer output is inverted (4.2).

## 7. Parts: JLC assembly and hand soldering
| | parts |
|---|---|
| **JLC assembles** (SMD, LCSC code, in stock) | D4 PESD1CAN,215 = C15771 |
| **You hand-solder** (all through-hole) | everything else; new in TCAN-38: F3 holder, U4 TO-220, C7 C8 C9, J7 J8 J9, Q2 TO-92, D7, R8-R17, C10-C12, TP1-TP4 |

Why each added part exists: F3 fan fuse (spec 4); U4 12 V rail (owner decision 3); C7/C8/C9 regulator stability and local bypass (TI, spec 4); J7 fan
connector (spec 5); Q2 + R10 + R11 + R8 + R9 open-collector PWM with safe default and isolation (spec 5, "must not back-power"); R12 + R13 + C10 + D7 tach
pull-up, filter, clamp (spec 5); R14-R17 + C11/C12 + J8/J9 the two NTC inputs (spec 6); TP1-TP4 (spec 5). Owned (from the owner's DigiKey invoices, part
numbers only): resistors 120 R, 4k7, 10k, 47k, 100k (13-MFR-25FRF52), 1 uF 445-8356-ND, 100 nF 56-1C10X7R104K050R, 10 nF 478-7658-ND,
47 uF 493-UPV1H470MGD1TACT-ND. **To buy** (`fab/to_buy.csv`): LM2940T-12.0/NOPB, 2N3904BU, 1N5231B, Schurter 0031.8201 holder + 0034.3112, Molex
22-23-2041, 22-23-2031 (J6, WM4201-ND) and two more 22-27-2021, 1.82k R4/R6 (13-MFR-25FRF52-1K82CT-ND), plus the NTC, fan, housings, crimps (08-50-0032, WM2623CT-ND), standoffs.
DigiKey codes marked "API 2026-12-20" in `to_buy.csv` (R4/R6, J6, and the crimp terminal here) were read live with the DigiKey product API; the rest are not verified.

**TCAN-61 substitutions (owner approved 2026-12-19/20; stock from the DigiKey API on 2026-12-20):**
- **R4/R6 1.8k -> 1.82k** (Yageo MFR-25FRF52-1K82, 1805 in stock, 0.10 USD at 1, 0.042 at 10; the 1.8k had no stock). LED current analysis in section 2.
- **J6 Molex 22-27-2031 -> 22-23-2031** (WM4201-ND, 79873 in stock, 0.23 USD; the 22-27-2031 had no stock). Footprint check against the Molex SD-6373-001 series drawing
  (the sheet that lists A-6373-03A222 = 22-23-2031) [verified, drawing read]: pitch 2.54 +-0.05 mm, hole 1.02 +-0.05 mm recommended, 3 circuits = 5.08 mm first-to-last pin,
  body 7.47 mm long (A) x 6.35 mm wide, pin 14.22 mm long with 3.56 mm tail. The KiCad footprint `Molex_KK-254_AE-6410-03A_1x03_P2.54mm_Vertical` (pads 1.74 x 2.19, drill 1.19 mm,
  courtyard -1.77..6.85 x -3.42..3.38 mm) is the same one J7 (22-23-2041) already uses: drill 1.19 >= 1.02 + 0.05, pitch equal, and the courtyard contains the 7.47 x 6.35 body:
  **footprint unchanged, the board needs no layout change.** The 22-23 series is the friction-lock type (DigiKey "Friction Lock"); it mates the same 22-01-3037 housing.
- **Height of J6 above the board [verified, drawing + DigiKey "Insulation Height 0.322 in"]:** wall 8.18 mm (the 22-27-2031 was 11.70 mm), pin tips about 10.7 mm
  (14.22 - 3.56). The KiCad 3D model (STEP, 11.9 mm) is the taller 22-27 style: it only affects renders, not the gerbers. With the mated 22-01-3037 housing the connector stays
  about 12 mm (estimate, below), so the stack-up numbers below do not change; J6 is simply no longer one of the tallest bare headers.
- **Crimp terminal: use Molex 08-50-0032** (WM2623-ND, KK254 series 4809, 22-30 AWG, 192,289 in stock, 0.109 USD each at 100). TCAN-61 first substituted the obsolete 08-50-0114 with 16-02-0086 (WM2510CT-ND) but DigiKey lists that part as series SL 70058, a different connector family than the KK254 2695 housings (22-01-30x7): corrected 2026-12-20. The pairing is from DigiKey series data [doc]; confirm it in Molex's terminal-housing sheet. The 22-30 AWG range covers the fan's 26 AWG leads.


## 8. Mounting tail and what stands on it
Outline: 80.0 x 82.34 mm = the Uno body, a 6.3 mm ear on the left and a 5.1 mm ear on the right (the adapter's 80 mm width) and 29 mm below for the fan circuit.
Four **3.2 mm M3 holes at (-2.8, 3.5), (70.2, 3.5), (-2.8, 52.5), (70.2, 52.5)**: 73.00 x 49.00 mm apart, 3.5 mm in from the adapter-sized outline,
a rigid fit with the adapter's holes (3.5/3.5, 76.5/3.5, 3.5/52.5, 76.5/52.5) read from its PCB file [verified, `check_mech.py`]. The pattern is shifted 0.7 mm
from corner alignment so a standoff stays 5.85 mm from the shield's own Uno hole at (66.04, 7.62). The adapter's J3 lands 19 mm from the shield's J3, so
the existing KK 2-pin lead is about 60-80 mm with the standoff height.

**Stack-up (OPEN, owner must measure): the adapter stands over the original Uno body**, i.e. over J1, F1, F2, Q1, U1, C1, the OKI, and **J4's USB-A socket with its mated
plug and cable**, which point straight up. Heights above the board [estimate, library models and body sizes, not measured]: TO-220 Q1/U4 about 15-19 mm, KK housings
and fuse holders about 12 mm, C1 11.5 mm (invoice "8x11.5"), J4 socket plus plug plus cable bend: unknown (no library model). The standoff must be taller than the
mated USB-A plug unless a right-angle plug is used: **standoff height is OPEN**; the adapter's own tallest bottom-side part is not checked. Fuses F1/F2/F3 cannot be
changed without lifting the adapter. If this is impractical the holes cannot simply move onto the tail (a 73 x 49 pattern needs about 80 x 56 mm of board): the alternative
is to feed the Discovery's 5 V by wires from U1 instead of J4 (owner decision). Not yet checked: fit to the Discovery's underside, the panel ribbon, the fan, the enclosure.

## 9. Improvements made to the existing design while checking (and why)
1. C1 (100 uF) and C3 (10 uF) were on the buy list although the owner's invoice has 10 of each (Rubycon 50YXJ100MTA8X11.5, 50YXM10MEFRTA5X11): marked owned. The male
   headers (A1) are also owned (Sullins PRPC040SAAN-RC, S1011EC-40-ND x10): marked owned.
2. D4 is the one SMD part on a board the owner cannot reflow: moved to JLC assembly (top of this file). Alternative left open: hand-solder with flux.
3. F1's note said 0.2 A; the fan branch now also runs through F1 (about 0.36 A in total): corrected.
4. The 1:1 print is generated by the build now (it was a manual file) and includes the tail.
5. The fan nets are routed away from RPM/SPEED/CAN with a scripted 3 mm rule; the netlist-to-design, ERC and DRC checks are unchanged.

## 10. Firmware integration note for the M4 (no code)
- **Owner:** M4 owns the fan (owner decision). M7 keeps LVGL/LTDC. Check in RM0399 (not read) that the M4 can use TIM13, TIM3 and the ADCs (peripheral allocation to cores);
  the M4 `app.overlay` already has FDCAN1 [doc].
- **PWM:** PA6, **TIM13_CH1, AF9**, 25 kHz (40 us period). TIM13 is a 16-bit general timer; the ARR for 25 kHz depends on its clock (not read: check the RCC tree). 3.3 V push-pull
  into R10; **inverted**: output high drives Q2 on and pulls the fan line low, so **line duty D = 1 - timer duty** (set the compare polarity or write 1 - D). Never PWM the fan supply.
- **Reset and failsafe:** the pin must be high-Z or low, so Q2 is off and the line sits high (full speed, **if** bench test A3 confirms high = full speed). Failsafe =
  release the pin (analog/input) or force the timer output low; the hardware default is the same. Do not rely on 0 % duty or a floating input being "off": undefined in the fan datasheet.
  Start with the line high for 15 s, then control.
- **Tach:** PB4, **TIM3_CH1, AF2**, input capture with the digital filter on (the RC passes about 1.7 kHz); count rising edges, **RPM = 30 x Hz**. PB4 comes out of reset as **NJTRST with its internal pull-up on** (RM0399 12.3.1: MODER B reset 0xFFFFFEBF, PUPDR B reset 0x00000100; read by the audit, not by me): **at the very start
  of boot, before anything else, set PB4 to AF2 (TIM3_CH1) with no pull.** Consequence if late: the 30-50 k pull-up is on, the tach low level rises toward the 0.94 V limit (0.86 V worst case) and a
  yellow-wire short to 12 V violates DS12923 table 10 note 4 (clamped by D7 at 5.1 V, small, but out of spec). SWD debugging is unaffected. Remap it to TIM3_CH1 and **disable the internal pull-up/pull-down** (DS12923 table 10 note 4 and the 0.86 V margin in 4.3). A stall is a steady level: detect it with an
  **edge timeout** (no edge for about 2 s while commanded above the minimum duty, allowing the 15 s start-up), never by reading the level. Missing tach while commanded -> report the fault.
- **ADC:** PC0 (A0) and PF8 (A1), input <= 3.3 V (3.22 V at -40 C). Source impedance about 57 k with 100 nF at the pin: long sampling time, average 16+ samples. Open circuit reads
  3.30 V and a short 0 V (fault detection). Convert with Beta 3977 K, R25 10 k for J8; J9 needs the panel's own calibration.
- **Not verified:** all of this is documentation; no firmware was written or run.

## 11. First-spin confidence: what is verified, what is not, and the step that retires each risk
Verified by script or datasheet: netlist = design; ERC/DRC clean; pin map (four pins, two manuals); fan rail window by two methods; fuse ratings and the F3 clearing band; PWM levels and
saturation arithmetic; tach levels and clamp; NTC ranges; hole pattern fit; existing parts unmoved; no SMD except D4; footprint J7 vs the Molex drawing.
**Not verified (each is a first-spin risk), with the bench step that closes it** (ids are in `docs/user-todo/dash-shield-todo.md`):

| risk | step |
|---|---|
| **Branch current and LM2940 ground current are ESTIMATES (0.045 A guessed from the 5 V part)** | **A0 (first step): measure the F3-branch input current with the fan connected and with it unplugged; update `check_fan.py`** |
| U4 runs hot without a heat sink (126 C estimate at 70 C ambient; 97 C with the 27.3 C/W clip-on) | A-HEAT with the sink fitted |
| PB4 pull-up on between reset and firmware setup (NJTRST) | A4: probe TP4 with the Discovery held in reset, then after boot; confirm AF2 no-pull is set first thing in main |
| D4 pinout and JLC rotation not confirmed | diode-test the 10 owned parts; check JLC's preview before paying |
| LM2940 oscillates with the electrolytic's ESR, worse cold | A-LDO: scope TP1 at no load and 90 mA, then cold |
| High line = full speed; floating = full speed (fan datasheet silent) | A3: 0 %, 100 %, floating at the PWM pin on the real fan |
| Fan pin / tach pin structure; back-feed with the shield off | A6 |
| Tach VOL margin (0.86 V vs 0.94 V worst case) and the Discovery 3V3 value | A4: scope TP4 with firmware pulls off; measure 3V3 |
| OKI 5 V accuracy vs the fan's VIH | measure the PWM high level |
| F3 vs F1 ordering at a regulator short; nuisance trips at locked-rotor restart | A6: short TP1 to GND on a current-limited supply |
| 1.5KE24A clamp is [doc] 33 V (not read) | read the Littelfuse datasheet before trusting the 60 V margin |
| OKI-78SR input floor during a fan short | watch the Discovery during A6 |
| Adapter / standoff / USB-A plug clearance; fit on the Discovery | 1:1 paper test, then a standoff mock-up |
| Panel NTC R/T and grounding | measure unpowered, then calibrate |
| Mis-mating J3/J8/J9 and J1/J7 | colour-code the housings |
| Firmware: timers, NJTRST, M4 ownership | RM0399 and a bring-up test |

Limits of this work: no SPICE; the fan's start-up and locked-rotor current are MISSING; the project's transient test profile does not exist.

## 11b. Independent audit of PR #27 (verdict READY AFTER FIXES) and what was done
Fixed in this revision: B1 (R4/R6 1.8 k not owned: now on the buy list; `check_owned.py` checks every "owned" line against the invoices, 18 codes, 0 FAIL); R1 (heat sink, section 4.1);
R2 (current numbers labelled ESTIMATE, bench A0); R4 (PB4 early-boot rule, section 10); R8 (LM2940 status and fallback); B2/B3 (D4 procedure, top); R10 (to-do warns about the old order folder);
a silent failure in `route_until_clean.sh` (a failing `gen_pcb.py` left a stale board that still passed DRC) now stops the build. Evaluated and left open: R3 (section 4.5). Unchanged and open:
R5 (F3 vs F1 and thermal-shutdown cycling, bench A6), R6 (load-dump profile), R7 and the fit tests, R9 (fan PWM behaviour).

## 12. Sources read this session [verified] and missing
Read: Same Sky CFM-60BG68 datasheet; TI LM2940 SNVS769J (incl. figs 5, 27); ST DS12923 Rev 3 (tables 10, 11, 13, 58, 59, 87, AF and pin tables); ST UM2488 Rev 10 (tables 8, 17);
onsemi 2N3904/D Rev 3, 2N7000/D Rev 8, 1N52xxB; ST L4940 DocID2141 Rev 14; Schurter FST 5x20; Aavid 576802B00000G; Vishay NTCLE100E3; Molex 22112042 product page and SD-6373-001; JLC parts API.
**Missing (owner or a later session):** RM0399 (reset states, core/peripheral allocation); Littelfuse 1.5KE24A; Murata OKI-78SR (input range, 5 V accuracy); onsemi FQP47P06 (Rds(on));
Nichicon UPV ESR curve; the Molex 22-01-3047 housing datasheet; Youritech NTC R/T; the project's transient test profile; DigiKey codes for the new parts.

## 13. OPEN (needs the owner or the bench)
0. **Buy 1.82 k resistors** (MFR-25FRF52-1K82) for R4/R6 (not owned), the clip-on heat sink, a spare LM2940 (sections 4.1, to_buy.csv).
1. **Order type:** PCB + JLC assembly for D4 after the diode test and the JLC rotation check (top of this file); or hand-solder D4 and order PCB only; or omit it.
2. **Standoff height and the J4 USB-A plug** under the adapter (section 8): right-angle plug or wires; measure.
3. **Cranking window:** default = the fan rail follows the battery below 11.6 V (fan stops below about 7.8 V, restarts).
4. **Connector:** friction-lock KK 22-23-2041 (default) vs Micro-Fit 3.0 for J7 (recommended, needs a crimper); J1/J7 and J3/J8/J9 mis-mating stays a risk until then (4.5).
5. **Panel NTC:** new 2-wire lead to J9, and a Youritech table or bench calibration.
6. **Transient test profile** for the fan branch (none exists); the 1.5KE24A clamp from its datasheet.
7. Fan behaviour with the line floating / high / 0 % (A3); regulator stability and heat (A-LDO, A-HEAT); tach margin (A4).
8. Discovery 3V3 value (the tach pull-up range starts at 3.3 V); OKI 5 V accuracy (PWM high level).
9. Fit: the tail against the Discovery's underside, the panel ribbon, the enclosure (never checked).
10. Discovery CAN connector pinout and termination; car tach/speed levels; Discovery current with the LCD (unchanged from TCAN-35).

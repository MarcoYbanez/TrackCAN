# Dash shield to-do (TCAN-35, fan support and mounting tail TCAN-38)

Files: `PCB/Dash_Shield/fab/` in the repo. **`~/Documents/TrackCAN-JLCPCB-Orders/2_Dash_Shield/` still holds the OLD 68 x 53 mm board (no tail, no fan, no JLC BOM/CPL): do not order from
it. Order only from the repo's `fab/` (new gerber zip + JLC BOM + CPL).**
Design record: `PCB/Dash_Shield/docs/design-notes.md`. Nothing has been ordered. Parts marked **[STILL TO CHECK]** have a datasheet gap listed in
the design notes section 12.

## What JLC does and what you do (changed in TCAN-38)
- **The shield is now a PCB + assembly order, for ONE part:** D4 (SOT-23 PESD1CAN) is the only SMD part and you have no hot air or microscope. JLC places it:
  Nexperia PESD1CAN,215, **LCSC C15771**, extended library, 2249 in stock on 2026-12-17 (the extended-part fee applies).
  Upload `Dash_Shield_gerbers.zip`, `Dash_Shield_JLC_BOM.csv`, `Dash_Shield_JLC_CPL.csv`. Assembly side: top. 2 layers, 1.6 mm, qty 5.
  **Before paying, two checks on D4 (details in design-notes top):**
  1. *Pinout* (the Nexperia datasheet could not be fetched): diode-test your 10 owned PESD1CAN parts: the common pin (pin 3, the single pin on one side) reads about 0.5-0.9 V to each
     of the other two pins in one polarity, open in the other; pins 1 and 2 are open to each other. If not, stop.
  2. *Rotation* in JLC's 3D/placement preview: pin 3 (GND) on the single-pad side of the footprint, CAN H / CAN L on the two-pad side. If it is turned 180 degrees, correct it in JLC's CPL screen.
  Nexperia lists the SOT-23 PESD1CAN as "Not for Design In" (the part is still sold). Options: keep JLC assembly after those checks (default, your preference for SMD); PCB only and hand-solder
  a SOT-23 joint with flux (or on your SparkFun SOT23-to-DIP adapter, which needs a new footprint); or omit D4 (breaks the node rule). No through-hole CAN ESD part was found.
  Alternative (your choice): order PCB only and hand-solder D4 with flux; then the JLC files are not used. **[OPEN]**
- **You hand-solder everything else: all through-hole** (iron is enough).

## Before ordering (do this first)
- [ ] Print `Dash_Shield_1to1_print.pdf` at 100 % (no "fit to page"; A4 landscape; component side, silk and copper). Turn the Discovery LCD-side down and lay the
      print on its Arduino sockets (CN2, CN3, CN6, CN7): every header pad must sit over a socket hole. The tail (80 x 82 mm in all) reaches past the Uno
      outline: check it does not sit on anything tall on the Discovery's underside (Ethernet jack, USB, jumpers). Also lay the LCD adapter on the print:
      its four holes must line up with the four 3.2 mm holes at the left and right edges.
- [ ] **Standoff height (OPEN):** the adapter stands over the Uno body. Measure the tallest things under it: the mated USB-A plug in J4 and its cable bend
      (nothing in the repo knows this), the TO-220 parts Q1/U4 (about 15-19 mm), fuse holders and KK housings (about 12 mm), C1 (11.5 mm). Pick standoffs
      taller than all of them and check the adapter's own bottom-side parts. If the USB-A plug does not fit, use a right-angle USB cable or feed the
      Discovery's 5 V by wires (tell me and I change J4).
- [ ] Upload `Dash_Shield_gerbers.zip` to JLCPCB (see above) and check the viewer. Order after the fit tests.
- [ ] Buy the through-hole parts in `fab/to_buy.csv` (parts you already own are not listed). New for TCAN-38 (check the owned list first):
      - LM2940T-12.0/NOPB (TI, TO-220) x2 (one spare; a TI end-of-life flag was reported and not confirmed; fallback LM2940CT-12/NOPB), reason: 12 V fan rail
      - Aavid/Boyd 576802B00000G clip-on TO-220 heat sink x1 (27.3 C/W), reason: U4 would be about 126 C at 70 C ambient without it
      - **1/4 W 1 % metal film 1.82k resistors x5 (Yageo MFR-25FRF52-1K82, DigiKey 13-MFR-25FRF52-1K82CT-ND, 1805 in stock on 2026-12-20, 0.10 USD each at 1, 0.042 at 10 so ten costs less than five), reason: R4 and R6 (RPM/speed opto LEDs): not on any of your invoices (audit B1); TCAN-61: replaces the out-of-stock 1.8k (worst-case LED current at 5 V 1.90 mA vs the 1.6 mA turn-on limit, margin 19 %)**
      - **Molex 22-23-2031 x1 (WM4201-ND, 79873 in stock, 0.23 USD), reason: J6 (RPM/speed); TCAN-61: replaces 22-27-2031 (0 stock); same footprint, 8.18 mm tall, mates housing 22-01-3037**
      - 2N3904BU (onsemi, TO-92) x1, reason: PWM stage (your 2N7000 is not used: its gate threshold can reach 3.0 V, the pin gives 3.3 V)
      - 1N5231B 5.1 V zener (onsemi, DO-35) x1, reason: tach pin clamp
      - Schurter 0031.8201 fuse holder x1 + 0034.3112 (0.315 A T, FST 5x20) x3, reason: F3, own fan fuse (+2 spares)
      - Molex 22-23-2041 x1 (fan connector), 22-27-2021 x2 more (J8, J9); housings 22-01-3047 x1 more, 22-01-3027 x3 more; crimp terminals **16-02-0086 (WM2510CT-ND, 22-24 AWG, cut tape minimum 100 = 6.57 USD; replaces the obsolete 08-50-0114; you confirmed the crimper)**.
        **Check the fan leads: they are 26 AWG, below the 22-24 AWG range of the 16-02-0086.** Crimp the fan's four leads with a terminal rated for 26 AWG or with 08-50-0114 you already own, or tell me and I pick one.
      - Vishay NTCLE100E3103JB0 x2 (inlet NTC + spare), same fan as in the spec: Same Sky CFM-6025BG68-135-253-22 (DigiKey 2223-CFM-6025BG68-135-253-22-ND)
      - 4 more M3 standoffs + screws for the adapter (height above)
      DigiKey codes for the new parts are not looked up (DigiKey blocks automated lookups): search the MPN.
      Already owned (invoices, part numbers only): 120 R / 4k7 / 10k / 47k / 100k resistors, 1 uF (445-8356-ND), 100 nF, 10 nF (478-7658-ND), 47 uF
      (493-UPV1H470MGD1TACT-ND), C1 and C3 (1189-50YXJ100MTA8X11.5CT-ND, 1189-50YXM10MEFRTA5X11CT-ND), the male headers (S1011EC-40-ND).
- [ ] Decide the owner questions in `design-notes.md` section 13 (cranking window, connector, panel NTC lead, transient profile).

## Build and bring-up (shield, unchanged from TCAN-35 unless stated)
- [ ] Solder the male Arduino headers (cut from your 1x40 strips) so they plug into the Discovery's sockets with the parts facing away from the Discovery.
- [ ] **Unpowered continuity, shield plugged in:** shield 3V3 pad (power header pin 4) beeps to the Discovery's 3V3, shield GND beeps to the Discovery's GND.
      New: D3, D10, A0, A1 on the shield must beep to the matching Discovery pins and to nothing else. If not, stop.
- [ ] Shield alone on the bench supply (limit 300 mA): 12 V on J1 -> LED1 on, J4 USB-A reads 4.9-5.1 V, J3 reads 12 V. Reverse the leads briefly: no current.
      Leave F3 out for this step.
- [ ] Discovery: set **JP8 to USBPWR**, plug the USB cable J4 -> CN15. LD4 on. Connect the ST-LINK USB for flashing only after the board is powered.
- [ ] CAN: find the Discovery CAN connector's H/GND/L pins and wire J5. Fit JP1 only at a bus end (about 60 ohm H-L with everything off).
- [ ] RPM/speed (TCAN-7): measure the car's tach and speed wires first. With the shield connected, the car's own tach still reads correctly.
- [ ] **Fan jumper leads:** crimp KK terminals on the fan's four 26 AWG leads (red, black, yellow, blue; verify the colours on the delivered fan against the
      datasheet before energising); housing 22-01-3047 on J7, colour-code it so it can never go on J1 (trunk, also 4-pin). Colour-code J3, J8, J9 (all 2-pin) the same way.

## Fan bench acceptance tests (spec section 8 on this board; none can be run yet)
Use the bench supply with a current limit and a scope on TP1 (fan rail), TP2 (GND), TP3 (PWM at the fan pin), TP4 (tach).
- [ ] **A0 branch and ground current (first step, the numbers in the notes are ESTIMATES):** F3 in, 12-14.5 V supply with an ammeter: current with the fan connected and spinning (expected about 0.14 A: fan 0.09 A max
      + about 0.045 A guessed LM2940 ground current) and with the fan unplugged (that is the regulator's own ground current). Tell me the numbers; I update `check_fan.py` and the heat estimate.
- [ ] **A1 pinout and current:** with F3 out and a bench supply limited to 0.2 A, 12 V directly on J7 pins 1-2: confirm polarity, spin, current (datasheet 0.06 A typ, 0.09 A max).
- [ ] **A-LDO regulator stability (new):** F3 in, 12 V battery supply. Scope TP1 (AC coupled, 20 MHz limit): no oscillation at no load, with the fan (90 mA), at room temperature and
      again after the shield has been in a freezer for 30 min. LM2940 needs ESR 0.1-1 ohm; if it rings, add a 0.47-1 ohm resistor in series with C8 or swap C8 for a tantalum.
- [ ] **A2 rail window:** battery supply swept 11.0 -> 14.8 V: TP1 reads 10.8-12.6 V at and above 11.6 V (expected 11.19 V min at 12 V, 12.6 V max). Record the battery value at which it
      leaves 10.8 V and confirm the fan still starts at 8 V. Crank dip test (supply to 6 V and back): the fan restarts by itself.
- [ ] **A-HEAT regulator heat (new):** clip-on heat sink fitted, 14.5 V in, fan running, thermocouple on U4's tab, warm enclosure: report the tab temperature (estimate: junction 97 C at 70 C ambient with the
      sink, 126 C without; both rest on a guessed ground current, see A0).
- [ ] **A3 PWM:** firmware 25 kHz: TP3 shows 25 kHz, high 4.75-5.25 V, low < 0.3 V. **With the Discovery held in reset or unprogrammed, the line must be high: check what the fan does with the line high,
      floating (unplug TP3 side) and 0 % low.** Which one is full speed? Write it in the design notes (firmware inverts the timer). Duty-to-RPM table at 10 % steps. Minimum stable duty.
- [ ] **A4 tach:** TP4 shows a 3.3 V square wave, low < 0.6 V. Frequency x 30 = RPM, compare with an optical or other RPM reference. Measure the Discovery 3V3 (the tach pull-up range starts at 3.3 V).
      Check the low level with the firmware's internal pull on PB4 off (0.86 V worst case vs the 0.94 V limit). **Also probe TP4 with the Discovery held in reset, and right after boot:** PB4 powers
      up as NJTRST with its pull-up ON, so the firmware must set PB4 to AF2 (TIM3_CH1) with no pull as the very first thing; if that is late, the tach low level creeps toward the limit and a yellow-wire short to 12 V
      would exceed the pin's rating while the pull-up is on (clamped at 5.1 V, small, still out of spec).
- [ ] **A5 start-up:** time to full speed (datasheet: soft start about 15 s), stop and restart, minimum duty that keeps it spinning.
- [ ] **A6 faults, current-limited supply first:** rotor blocked (auto restart, current), fan unplugged, tach wire disconnected and shorted to GND and to 12 V (D7 must hold the pin <= 5.4 V),
      PWM wire shorted to GND and open, **a short from TP1 to GND: F3 must open, and the Discovery and the LCD must keep running** (watch the 5 V LED and the Discovery). Fan powered with the shield's 5 V
      and 3V3 off: no back-feed. Keep the fan lead away from J1.
- [ ] **A7 noise:** fan running at several speeds with the dash and LCD on: no display corruption, resets or CAN errors; RPM and speed inputs unaffected.
- [ ] **A8 airflow, noise, temperature** in the real enclosure with the LCD at full brightness; the inlet NTC (J8) in the inlet; the panel NTC calibrated (below).
- [ ] **A9 heat soak, cold start, vibration** (fan rating -10 to +70 C).
- [ ] **A10 protection review before ordering:** run `sh tools/build_all.sh` (ERC, DRC, the new checks) and re-read design-notes section 11.
- [ ] **A11 degraded cooling:** the required warnings stay visible when the fan fails.
- [ ] **Panel NTC (J9):** first measure CN1 pins 40/42 (the adapter's TP14/TP15) unpowered with a high-impedance meter: is one pin tied to ground? Then make the 2-wire lead to J9 (pin 1 sense, pin 2 GND)
      and calibrate against a reference thermometer, or ask Youritech for the R/T table.
- [ ] **Mis-mating (open, audit R3):** J1 and J7 are both 4-pin KK, and J3, J8, J9 are all 2-pin KK: nothing stops a swap. Recommendation: change J7 to Molex Micro-Fit 3.0 (positive latch, not
      compatible with KK) before ordering if you will buy that crimper; otherwise colour-code and sleeve every KK lead and label it. A trunk harness in J7 puts 12-14.8 V on the regulator output and CAN on the tach/PWM lines.

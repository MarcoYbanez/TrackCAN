# LCD adapter to-do (TCAN-33, TCAN-34)

Things only you can do: ordering, rework, measuring and looking at the hardware. Each step says why and what
"good" looks like. Engineering record: `PCB/LCD_Adapter/docs/design-notes.md`. Nothing has been ordered.

> **DECISION NEEDED BEFORE ORDERING THE FLEX (TCAN-59): the Discovery rework is hand-soldering 38 SMD pads at 0.8 mm
> pitch onto U33 (0.5 mm was assumed before; you measured 0.8, TCAN-62).** That conflicts with your rule (no hot air, no microscope, hand-solder only through-hole parts).
> The design notes recorded "option A, rework" as your decision; please confirm it knowingly or pick another route.
> Options are listed in section 2. I have not chosen one.

Tags: [verified] read in a source this session, [doc] stated in a document I did not re-read fully, [derived] my
arithmetic, [unverified] not checked.

## 0. Before ordering (no hardware needed)

- [ ] **Speed test on the current board (most important).** Flash the test build from the firmware ticket (see
      `PCB/LCD_Adapter/docs/firmware-integration.md`, step F0). It drives the LTDC at 1280 x 480, RGB565, 40.5 MHz
      with the 4.3" screen left in standby. Good: no "LTDC FIFO underrun" in the log and a frame rate you are happy
      with. If it underruns, stop and tell me before ordering anything.
- [ ] **Panel ribbon check (1 minute).** Look at the 8.8" panel's ribbon end (the 60 gold fingers). The datasheet
      drawing says the gold contacts are on the **back** of the panel side (same side as the metal back cover).
      Confirm that, or send a photo. If they are on the screen side, tell me: J2 would need a different footprint.
      (The connector is single-sided: a ribbon the wrong way up simply makes no contact, nothing gets damaged.)
- [ ] Re-check JLCPCB stock of the TPS61194PWPR (C2678565): **25** in stock on 2026-12-19 (47 on 2026-12-02), falling.
      Enough for 2 boards. Fallback C485994 (PWPRQ1, same footprint per the notes [unverified]).
- [ ] **Measure U33 on the Discovery before ordering the flex (TCAN-62).** Done: pad row about 1.25 in (31.75 mm) =
      **0.8 mm pitch** (Rocktech spec p.16: 40 fingers, 31.2 mm span [verified]). The flex (rev B) now has 0.8 mm fingers at
      that end. **Still needed** (the flex's 0.45 mm x 3.0 mm fingers are a placeholder; pad size is not in UM2488 or the
      Rocktech drawing [verified absent]). Calipers or a macro photo next to a ruler, old ribbon is a good guide:
      (a) pad **width** (flex fingers 0.45 mm; a pad of about 0.4-0.5 mm is expected, [unverified]);
      (b) pad **length** along the ribbon direction (flex 3.0 mm; the Rocktech drawing shows the old ribbon's fingers about
      1.0 mm long [inferred, low-resolution raster]; fingers longer than the pad can be trimmed with scissors);
      (c) pin 1 is **known** (your photos, 2026-12-21: printed "1" at the LEFT end and "40" at the RIGHT end of the row, flex top face up,
      finger row toward you, board edge below, copper face down): the flex is built for exactly that, pin 1 at the left; the beep test
      in section 2 stays as a confirmation only;
      (d) free space beside U33: the flex is **34 mm wide** at that end (finger span 31.2 mm + 1.4 mm each side) and its
      tail leaves the pads for 6 mm before it narrows; check nothing (standoff, connector, screw) is in the way, and the
      distance from the pad ends to the board edge or the nearest part (finger tips are 0.2 mm from the flex end).
      Send me the numbers or a photo; I change `FD_W`, `FD_L`, `WD` in the generator and re-export.
- [ ] **Panel LVDS termination (R15-R19 are not fitted).** Not stated in the panel datasheet [unverified]. If the panel has
      no internal 100 ohm and nothing is fitted, the pairs are unterminated; if it has one and the resistors were
      fitted, the load would be 50 ohm. DNP is the safer default, but 0603 parts cannot be added later without JLC.
      Check, panel unpowered, multimeter on ohms across a pair of the panel's LVDS pins on the ribbon fingers (for
      example pins of one clock or data pair per the CN1 table in the design notes): about 100 ohm = internal
      termination present; open (megohms) = none. Or ask Youritech. Tell me the result before ordering.
- [ ] **Unexplained wire on the panel.** The panel's rear drawing (datasheet p13) shows a separate 138 +-5 mm wire with a
      small 2-pin connector leaving the panel; nothing in my notes explains it (thermistor? something else?). Look at the
      panel: if it exists, photograph it and its connector. The adapter has no mating connector for it.
- [ ] RL and TB (flip/mirror pins) have no stated default. The adapter pulls both to 3.3 V (10k) with a shunt to GND
      (JP2/JP3); the panel's own pulls are unknown. Nothing to do now; you set them at first power-up (section 5).

## 1. Ordering (all files are in `PCB/LCD_Adapter/fab/`)

**Adapter board, JLCPCB "PCB + Assembly" (one order):**
- [ ] Upload `LCD_Adapter_gerbers.zip`. 4 layers, 1.6 mm, 5 pcs, ENIG, outer copper 1 oz, no impedance control.
- [ ] Assembly: **top side only**, quantity 2. Upload `LCD_Adapter_BOM_JLC.csv` and `LCD_Adapter_CPL_JLC.csv`.
- [ ] Every line must match its LCSC code (I verified all codes against JLC's parts API; they were in stock).
- [ ] **Check every part's orientation in JLC's assembly preview against `fab/ASSEMBLY_CHECK.md`** (pin 1 dot on the
      ICs, the bar on diodes, the plus on the big capacitor, the connectors' pin 1). Check **D1 and D2** first: a
      reversed reverse-polarity diode or TVS kills the board on first power-up. If a part is wrong, rotate it in JLC's
      editor until it matches the table. The CPL rotations already include the community corrections for JLC's
      packages, but those are advice, not JLC's own data.
- [ ] Look at the quote, then approve. (I do not place orders.)

**The four through-hole parts are NOT in the JLC order: you solder them** (`fab/HAND_SOLDER.csv`):
J3 (Molex 22-27-2021 KK254, 2-pin, LCSC C293316) and three 2-pin 2.54 mm headers JP1-JP3 (LCSC C492401). Order them
from LCSC with the rest, or use your own stock. You also need the mating KK housing and crimps for the 12 V lead
(you already use KK crimps; check the housing number for 2 positions), three jumper shunts, and a 2 A inline fuse.

**Flex cable, JLCPCB "Flex PCB" (separate order):**
- [ ] **Only after the U33 measurements above.** Upload `LCD_Flex_gerbers.zip`. 1 layer, 25 um polyimide, **0.5 oz copper, finished thickness 0.07 mm**, ENIG,
      5 pcs. (Changed in TCAN-59: the old 1 oz / 0.11 mm choice left the finger area at 0.285 mm; 0.07 mm + 0.25 mm
      stiffener gives 0.2925 mm against the connector's 0.30 +-0.03. Arithmetic: design-notes section 11. The 0.07 mm
      stack is the 0.5 oz one [doc: JLC calculator]. **You must confirm in JLC's form that 0.07 mm and a 0.25 mm PI
      stiffener can be chosen together**; fallback 0.11 mm + 0.25 mm = 0.310 mm.)
- [ ] **Stiffener:** PI, **0.25 mm**, on the back of the **J1 end** (the 6 mm tab at the narrow, 20.5 mm end). The 34 mm wide U33 end gets **no stiffener**: you heat the fingers through the polyimide. It is one filled polygon alone on
      the User.1 layer of the zip. JLC does not read stiffener options from Gerbers for non-EasyEDA files [doc]: set
      them by hand in the form and paste the remarks from `fab/LCD_Flex_ORDER_NOTES.md`.
- [ ] Go through `fab/LCD_Flex_JLC_CHECKLIST.md` in JLC's preview before paying.
- [ ] The flex is **80 mm** long (not 150): a simulation showed the video clock can double-edge on a 150 mm flex.
      Re-simulated with the 0.8 mm fan-in (longest conductor 2.4 mm longer): 83 mm worst case still OK. Longer than 100 mm is not recommended; if your mounting needs it, ask me first.

## 2. The Discovery rework (one time)

You need: the flex cable, flux (gel or pen type), a fine chisel tip (about 1-1.5 mm) iron, leaded solder 0.3-0.5 mm,
solder wick, Kapton tape, isopropyl alcohol, a loupe or your phone camera on macro, a multimeter. **This is hand-soldering
38 SMD pads at 0.8 mm pitch; no hot air or microscope is needed for this pitch, but it still breaks your through-hole-only
rule. 0.8 mm is about 60 % easier than 0.5 mm (gap between pads about 0.35-0.4 mm instead of 0.2 mm) [derived].
Decide the route first.** None of these options is chosen; the pros and cons are my assessment, not tested,
[unverified] unless marked:

| Option | Pros | Cons |
|---|---|---|
| A. Phone/electronics repair shop does the U33 rework | Has the tools (hot bar, hot air, microscope) [derived]; you keep your rule | Cost and trust: your Discovery is the thing at risk; ask first whether they have done 0.8 mm FPC pads; a lifted pad is hard to repair |
| B. Skip the custom flex: solder a 0.8 mm FFC cable or a 0.8 mm pad adapter to the freed pads (Adafruit 1436 multi-pitch 40-pin FPC adapter, lists 0.8 mm [doc, search summary]; Chip Quik FPC080P040 [doc]) | Standard parts; the adapter gives 0.1 in pins | You must still free the pads first (U33 has the old ribbon on it, so the same desolder step) and the new tail has to reach the adapter board J1 (J1 is 0.5 mm 40-pin FFC: you would need a 0.8 to 0.5 mm part anyway); more height and loose wires |
| C. JLC or another party does it | None for the Discovery: JLC assembles only boards in its own order [derived] | Would mean sending them the Discovery, not offered as far as I know |
| D. A 0.8 mm FPC connector soldered on U33 and the flex plugged in | Plug-in, repeatable | U33 has bare pads, soldering a 40-pin connector there is the same job and the flex would need a different end; not designed |
| E. **Hand-solder the new flex to U33 yourself (the design target)** | No outside party; the fingers are 3 mm long and bare; one window per end shows the whole row | Breaks your rule; a bridge or lifted pad on the Discovery is possible; you can trim the finger length to the real pad |

I am not recommending one. If you pick A, ask the shop to do the pad measurement and continuity test below too.

**Hand-soldering procedure for E (0.8 mm pitch, 38 fingers; the realistic method) [unverified, general practice, not tested on this board]**
1. Practise first: tin-and-drag a few mm of the spare flex (there are 5) onto a scrap board with the same iron and flux.
2. Remove the old ribbon (wick + flux, low temperature, 300-320 C; polyimide scorches) and clean the pads with flux remover and
   alcohol. Inspect: no bridges, no lifted pads. Pre-tin each pad lightly (a thin film, not a ball).
3. Alignment jig: tape the Discovery down; lay the flex face-down (copper to the pads, "THIS SIDE DOWN" printed side toward
   the board) with the "1" mark at pad 1 and the pins 1-2 positions over pads 1-2. Use two strips of Kapton tape over the cable
   behind the fingers (not over them) to fix it, then check the fingers sit on the pad centres with the loupe/phone camera from
   straight above and from the side. 0.8 mm pitch with a 0.45 mm finger leaves +-0.17 mm of slack before a finger touches the
   neighbouring pad [derived]; if it is off, lift the tape and re-lay.
4. Tack: flux the row, put a tiny amount of solder on the chisel tip and tack the **two end fingers** (pads 3 and 40), through the
   polyimide from the top. Re-check alignment.
5. Drag-solder in one pass per few fingers: flux again, chisel tip at about 320-340 C (leaded), lay it on the fingers at a
   shallow angle and draw it along the row toward the free end of the pad; a bridge is normal at this stage. Do not hold
   the tip on for more than 2-3 s per spot (polyimide and pad adhesive).
6. Bridges: add flux, wipe the tip clean, drag back along the bridge, or use wick with flux. Clean with alcohol.
7. Inspect with the loupe or phone macro at an angle: every finger shows a small bright fillet on the pad edge, no solder between
   neighbours, no finger shifted onto a neighbouring pad.
8. Strain relief: Kapton tape the cable to the board 10-20 mm behind the fingers so the joint sees no pull.
9. **Continuity before power** (section 3): finger to its J1 pin, and neighbour-to-neighbour for shorts.
10. Alternatives if it will not work: the Adafruit 1436 / FFC route (option B) or a repair shop (A).

- [ ] Before touching it: with the Discovery unpowered, beep U33 **pad 3** to ground (USB shield): it must beep
      (GND). Pad 38 must not. Pin 1 is already known from your photos (left end, section 0); this beep is the confirmation before anything is removed.
- [ ] Remove the 4.3" panel's ribbon from the 40 pads and clean the pads: steps 1-3 of the procedure above. Keep the panel; it can be soldered back.
- [ ] Solder the flex (steps 3-8 above), **printed side "U33 END: THIS SIDE DOWN" facing the board**, the flex leaving the pads in the
      same direction the old ribbon did, the "1" mark at U33 pad 1.
- [ ] The flex has **no copper for pins 1 and 2** (the Discovery's old backlight boost output): U33 pads 1 and 2 stay bare
      on purpose, the first finger is pin 3.
- [ ] Lay the flex **flat, untwisted and unfolded** to the adapter: the adapter sits parts-up, like the Discovery, with
      the flex's copper side down at both ends. A fold or a twist mirrors the pin order.

## 3. UNPOWERED continuity check, before anything is powered with the flex connected

Flex soldered to U33, plugged into J1 (contacts down, latch closed). Also check **adjacent** U33 pads against each other for shorts (a bridge between neighbours at 0.8 mm is the likely fault) and every connected U33 pad to its J1 pin (pin k to pin k). **Discovery and adapter both unpowered.**
Use the multimeter's beep (continuity) range. A mirrored or shifted flex is caught here, before it can short an
STM32 output to ground.

- [ ] TP4 (GND) to U33 **pad 3** beeps. TP4 to U33 **pad 29** beeps.
- [ ] TP7 (DISCO_3V3) to U33 **pad 4** beeps. TP7 to U33 pad 3 / 29 / 35 / 36 does **not** beep. TP7 to TP4 does not
      beep (a rising resistance from the capacitors charging is fine, a steady beep is not).
- [ ] TP8 (LCD_CLK) to U33 **pad 30** beeps. TP6 (PANEL_PWR_EN) to U33 **pad 38** beeps.
      TP19 (BL_FAULT_N) to U33 **pad 40** beeps.
- [ ] If **any** of these fails: stop, do not power anything, send me a photo of the flex at both ends.

## 4. Bench bring-up of the adapter (bench supply, current limit set as listed)

Leave **JP1 open** (backlight off) and RL/TB without shunts for the first power-up. Panel not connected yet.

- [ ] 12 V on J3 (pin 1 = +12 V), limit 100 mA. Good: about 5-15 mA. TP1 (VIN_PROT) about 11.5 V; TP2 (3V3_BUCK)
      3.27-3.34 V; TP3 (LCD_VDD) 0 V (switch off).
- [ ] Reverse the leads briefly (limit 100 mA): no current flows (D1 blocks). Put them back.
- [ ] Power the Discovery by USB. TP7 (DISCO_3V3) = 3.3 V.
- [ ] Flash the bring-up firmware (step F1). It toggles PG2: TP3 (LCD_VDD) must rise to 3.3 V in about 2-4 ms
      (scope on TP3, 1 ms/div) and fall to 0 within about 3-10 ms when PG2 goes low. TP9 (SER_SHTDN) follows LCD_VDD
      about 2-3 ms later.
- [ ] Scope TP8 (LCD_CLK) next to U1: 40.5 MHz, clean edges, no extra bumps through the middle of the edge. R11/C21
      (an RC termination) are already fitted. If it still rings, tell me (the fix is a shorter flex).

## 5. Panel first light

- [ ] Everything unpowered. Insert the panel ribbon into J2 (**gold contacts facing the adapter board**, latch
      closed).
      Geometry that works: panel lying screen-up, adapter parts-up, ribbon straight into J2: pin 1 is on the right
      as seen from above.
- [ ] Power up with JP1 still open and run F1 with the full panel sequence. **Seating check:** the 12 V supply
      current rises by about 0.05-0.1 A when the panel logic powers up (0.232 A max at 3.3 V). No rise = the ribbon is
      not making contact (wrong way up or not pushed in). Without backlight the image is very dark but faintly
      visible with a torch at an angle.
- [ ] Fit the JP1 shunt. Limit 1.2 A at 12 V. Start with 10 % brightness. Good: image visible, input current
      rises with brightness, about 0.6-0.7 A at 100 % (6.3 W backlight).
- [ ] TP17 (VBOOST): about 21-24 V at full brightness (TPS61194 adapts it), never above 30.2 V.
- [ ] TP19 (BL_FAULT_N) stays high (3.3 V). Low = open/short LED string fault.
- [ ] Image mirrored or upside-down? Fit the RL and/or TB shunt (JP2/JP3) and power-cycle.
- [ ] Colours wrong or noisy picture? Tell me which; the video bit order was verified against TI's reference wiring,
      so look first at the scope check in step 4 and at the LTDC clock edge setting (PCPOL).
- [ ] After 30 min at full brightness: U2 and L1 should be warm, not too hot to touch (below about 70 C).

## 6. Car

- [ ] 12 V from a fused (2 A) switched supply, ground to the same point as the Discovery's supply.
- [ ] Mount the flex and panel ribbon so they cannot flap or rub (tape or a clamp); keep them away from heater ducts.

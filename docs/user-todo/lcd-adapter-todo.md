# LCD adapter to-do (TCAN-33, TCAN-34)

Things only you can do: ordering, rework, measuring and looking at the hardware. Each step says why and what
"good" looks like. Engineering record: `PCB/LCD_Adapter/docs/design-notes.md`. Nothing has been ordered.

## 0. Before ordering (no hardware needed)

- [ ] **Speed test on the current board (most important).** Flash the test build from the firmware ticket (see
      `PCB/LCD_Adapter/docs/firmware-integration.md`, step F0). It drives the LTDC at 1280 x 480, RGB565, 40.5 MHz
      with the 4.3" screen left in standby. Good: no "LTDC FIFO underrun" in the log and a frame rate you are happy
      with. If it underruns, stop and tell me before ordering anything.
- [ ] **Panel ribbon check (1 minute).** Look at the 8.8" panel's ribbon end (the 60 gold fingers). The datasheet
      drawing says the gold contacts are on the **back** of the panel side (same side as the metal back cover).
      Confirm that, or send a photo. If they are on the screen side, tell me: J2 would need a different footprint.
      (The connector is single-sided: a ribbon the wrong way up simply makes no contact, nothing gets damaged.)
- [ ] Re-check JLCPCB stock of the TPS61194PWPR (C2678565): only 47 were in stock on 2026-12-02.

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
- [ ] Upload `LCD_Flex_gerbers.zip`. 1 layer, 25 um polyimide, 1 oz copper, ENIG, finished thickness 0.11 mm, 5 pcs.
- [ ] **Stiffener:** 0.225 mm PI on the back of the **J1 end** (the 6 mm tab; its outline is on the User.1 layer of
      the zip). I could not confirm how JLC reads that drawing: check their preview shows it, and write it in the
      order notes. If it is missing or wrong, ask their support before paying.
- [ ] The flex is **80 mm** long (not 150): a simulation showed the video clock can double-edge on a 150 mm flex.
      Longer than 100 mm is not recommended; if your mounting needs it, ask me first.

## 2. The Discovery rework (one time)

You need: the flex cable, flux, a fine iron tip or hot air, solder wick, magnifier. A phone repair shop can do this.

- [ ] Before touching it: with the Discovery unpowered, beep U33 **pad 3** to ground (USB shield): it must beep
      (GND). Pad 38 must not. This confirms which end is pin 1 before anything is removed.
- [ ] Remove the 4.3" panel's ribbon from the 40 pads (wick + flux). Keep the panel; it can be soldered back.
- [ ] Clean the pads (flux remover, check no bridges with the magnifier).
- [ ] Solder the flex, **printed side "U33 END: THIS SIDE DOWN" facing the board**, the flex leaving the pads in the
      same direction the old ribbon did, the "1" mark at U33 pad 1.
- [ ] The flex has **no copper for pins 1 and 2** (the Discovery's old backlight boost output): U33 pads 1 and 2 stay bare
      on purpose, the first finger is pin 3.
- [ ] Lay the flex **flat, untwisted and unfolded** to the adapter: the adapter sits parts-up, like the Discovery, with
      the flex's copper side down at both ends. A fold or a twist mirrors the pin order.

## 3. UNPOWERED continuity check, before anything is powered with the flex connected

Flex soldered to U33, plugged into J1 (contacts down, latch closed). **Discovery and adapter both unpowered.**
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

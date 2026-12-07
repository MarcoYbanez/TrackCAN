# LCD adapter to-do (TCAN-33)

Things only you can do: ordering, rework, measuring and looking at the hardware. Each step says why and what
"good" looks like. Engineering record: `PCB/LCD_Adapter/docs/design-notes.md`. Nothing has been ordered.

## 0. Before ordering (no hardware needed)

- [ ] **Speed test on the current board (most important).** Flash the test build from the firmware ticket (see
      `PCB/LCD_Adapter/docs/firmware-integration.md`, step F0). It drives the LTDC at 1280 x 480, RGB565, 40.5 MHz
      with the 4.3" screen left in standby. Good: no "LTDC FIFO underrun" in the log and a frame rate you are happy
      with. If it underruns, stop and tell me before ordering anything.
- [ ] **Panel ribbon check (1 minute).** Look at the 8.8" panel's ribbon end (the 60 gold fingers). The datasheet
      drawing says the gold contacts are on the **back** of the panel side (same side as the metal back cover).
      Confirm that, or send a photo. If they are on the screen side, tell me: J2 would need a mirrored pin order.
- [ ] Re-check JLCPCB stock of the TPS61194PWPR (C2678565): only 47 were in stock on 2026-12-02.
- [ ] Approve the order (I do not place orders).

## 1. The Discovery rework (one time)

You need: the flex cable (`PCB/LCD_Adapter/flex`, made by JLCPCB), flux, a fine iron tip or hot air, solder wick,
magnifier. A phone repair shop can do this if you prefer.

- [ ] Before touching it: with the Discovery unpowered, beep U33 **pad 3** to ground (USB shield): it must beep
      (GND). Pad 38 must not. This confirms which end is pin 1 before anything is removed.
- [ ] Remove the 4.3" panel's ribbon from the 40 pads (wick + flux). Keep the panel; it can be soldered back.
- [ ] Clean the pads (flux remover, check no bridges with the magnifier).
- [ ] Solder the flex, **printed side "U33 END: THIS SIDE DOWN" facing the board**, the flex leaving the pads in the
      same direction the old ribbon did, the "1" mark at U33 pad 1.
- [ ] Beep check, Discovery unpowered: each flex finger at the J1 end to its U33 pad (spot check 1, 3, 4, 20,
      37, 40), and no two neighbours shorted (spot check 5-6, 29-30, 39-40).

## 2. Bench bring-up of the adapter (bench supply, current limit set as listed)

Leave **JP1 open** (backlight off) and RL/TB without shunts for the first power-up. Panel and Discovery not
connected yet.

- [ ] 12 V on J3 (pin 1 = +12 V), limit 100 mA. Good: about 5-15 mA. TP1 (VIN_PROT) about 11.5 V; TP2 (3V3_BUCK)
      3.27-3.34 V; TP3 (LCD_VDD) 0 V (switch off).
- [ ] Reverse the leads briefly (limit 100 mA): no current flows (D1 blocks). Put them back.
- [ ] Connect the flex to J1 (contacts down, latch closed). Power the Discovery by USB. TP7 (DISCO_3V3) = 3.3 V.
- [ ] Flash the bring-up firmware (step F1). It toggles PG2: TP3 (LCD_VDD) must rise to 3.3 V in about 3 ms
      (scope on TP3, 1 ms/div) and fall to 0 within about 3 ms when PG2 goes low. TP9 (SER_SHTDN) follows LCD_VDD
      about 2 ms later.
- [ ] Scope TP8 (LCD_CLK): 40.5 MHz, clean edges. If it rings badly (overshoot more than about 1 V), tell me:
      the board has footprints R11/C21 for an RC termination.

## 3. Panel first light

- [ ] Everything unpowered. Insert the panel ribbon into J2 (**gold contacts facing the adapter board**, latch
      closed). **Orientation check:** measure resistance TP14 to TP15. Good: a kilo-ohm reading (the panel's
      thermistor) that changes when you hold the panel corner. Open circuit = ribbon in the wrong way: stop.
- [ ] Power up (JP1 still open). Run F1 with the full panel sequence. Without backlight the image is very dark but
      should be faintly visible with a torch at an angle.
- [ ] Fit the JP1 shunt. Limit 1.2 A at 12 V. Start with 10 % brightness. Good: image visible, input current
      rises with brightness, about 0.6-0.7 A at 100 % (6.3 W backlight).
- [ ] TP17 (VBOOST): about 21-24 V at full brightness (TPS61194 adapts it), never above 30.2 V.
- [ ] TP19 (BL_FAULT_N) stays high (3.3 V). Low = open/short LED string fault.
- [ ] Image mirrored or upside-down? Fit the RL and/or TB shunt (JP2/JP3) and power-cycle.
- [ ] After 30 min at full brightness: U2 and L1 should be warm, not too hot to touch (below about 70 C).

## 4. Car

- [ ] 12 V from a fused (2 A) switched supply, ground to the same point as the Discovery's supply.
- [ ] Mount the flex and panel ribbon so they cannot flap or rub (tape or a clamp); keep them away from heater ducts.

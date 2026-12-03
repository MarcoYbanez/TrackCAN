# 2026-12-02 TCAN-33: LCD adapter PCB (STM32H745I-DISCO -> Youritech ET088BA01-GL)

Detailed record (sources, calculations, pin maps, open items): `PCB/LCD_Adapter/docs/design-notes.md`.
Firmware requirements: `PCB/LCD_Adapter/docs/firmware-integration.md`. Owner checklist: `docs/user-todo/lcd-adapter-todo.md`.

## What the panel is (from its datasheet, now in `assets/documentation/ET088BA01-GL.pdf`) [verified]
1280 x 480, single-channel 8-bit LVDS (VESA map, MSBs on lane 3), 40.5 MHz, 60 Hz; 60-pin 0.5 mm FPC; 3.3 V logic
(232 mA max, 1 A inrush); 4 LED strings, common anode, about 21 V; full power on/off sequence (T1-T9).

## Decisions
- **Architecture:** RGB888 from the Discovery LTDC -> TI SN65LVDS93A serializer -> panel. Own 12 V input (SS56
  reverse diode, SMCJ24A TVS), LMR16006 3.3 V buck + TPS22918 panel switch (controlled rise/fall for T1/T9),
  TPS61194 4-string LED driver at 74.8 mA/string (meets both readings of the panel's 300 mA / 90 mA conflict).
- **No back-feeding by construction:** serializer runs from the Discovery's own 3V3 (U33 pin 4); panel RESET/STBYB
  through an Ioff buffer on the switched panel rail; serializer SHTDN and LED driver enable follow the panel rail;
  every control line has a pull-down/up so MCU reset = panel off, backlight off.
- **The Discovery's U33 is soldered, not a connector** (owner photos; board MB1381-H745XI-B03). Owner chose
  option A: one-time rework, a JLC-made 40-way flex soldered to U33, plugging into J1 on the adapter.
  Options B (STM32H747I-DISCO + DSI bridge) and C (custom main board, TCAN-30) were declined for now.
- **Panel ribbon contact side** inferred from the datasheet drawings (rear face). Bench check before power: the
  panel thermistor reads across TP14-TP15 only when the ribbon is in the right way.
- **Firmware:** overlay compile-verified against this Zephyr tree; two traps found and fixed in the document
  (`pixel-format` must stay RGB_888; `de-active` must be 0 because LTDC DEPOL is "NOT data enable" polarity).

## Tooling found the hard way (for the next PCB)
- Freerouting drops wires it routes on "power" plane layers from the .ses: fan out plane nets yourself and route on
  F/B only. Net-less copper is not exported to the router: give fan-outs temporary nets and lock them.
- KiCad's SES import replaces all tracks, can leave a corrupt `tertiary_drill ... UNDEFINED` block on a via, and
  gives router vias their net-class drill (0.45 mm pad, 0.30 mm drill). `tools/route.py` repairs all three.
- Python handles to KiCad objects freed by the import point at reused memory: copy coordinates as plain ints.

## Status
Schematic, board and flex generated and checked (see design-notes section 12 for the final numbers).
**Nothing ordered.** Before ordering: firmware speed test F0, glance at the panel ribbon, re-check TPS61194 stock.

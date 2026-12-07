# 2026-12-06 TCAN-34: LCD adapter, pre-order verification

Follow-up to `2026-12-02-tcan33-lcd-adapter.md`. The owner will order and asked for more certainty. Everything here is
detailed in `PCB/LCD_Adapter/docs/design-notes.md` section 13; this entry records the decisions.

## Found and fixed (all without hardware)
- **The 150 mm flex was too long.** A transmission-line simulation (tools/sim_rgb_link.py, validated against four
  analytic cases) showed the video clock can get false edges on a 150 mm unterminated flex in the worst case; every
  swept case passes at 100 mm or less. Default is now **80 mm**, and the clock's RC termination **R11 + C21** is fitted.
- **Power-down margin depended on an unknown.** The panel's input capacitance is not in its datasheet. With the 100 ohm
  discharge resistor the fall time met the panel's limit only up to 83 uF; **R4 is now 47 ohm** (155 uF).
- **Flex pins 1 and 2 removed.** They are the Discovery's own backlight boost output; no conductor now carries it.
- **JLC assembly risk reduced:** SMT-only order (four through-hole parts hand-soldered), community rotation
  corrections in the CPL, and `fab/ASSEMBLY_CHECK.md` to compare with JLC's preview (D1 and D2 first).
- **Safer first power-up:** an unpowered continuity matrix before the flex is connected to a powered Discovery
  catches a mirrored or shifted flex.

## Confirmed
- Video bit order = TI's own reference wiring (SN65LVDS93A Fig. 15, FORMAT1), parsed from the datasheet by script.
- The Discovery's 3V3 LDO (ST1L05, 1.3 A) can feed the serializer.
- Panel power timing windows hold over tolerance (rise 1.7-4.2 ms, LVDS start <= 7.4 ms, data stop 44.7 ms).

## Dead ends
- JLC's API flag `assemblyComponentFlag` is False for every part, even basic resistors: not a usable signal.
- My first pass/fail rule for the video simulation (overshoot above the absolute maximum) was too crude: overshoot is
  clamped by the input diodes. The meaningful criteria are false clock edges and data settling before sampling.

## Still needs the owner or hardware
Firmware speed test (SDRAM bandwidth), the panel ribbon's contact side, ordering, JLC's preview checks, the flex
stiffener drawing in JLC's flex order, bench bring-up. Checklist: `docs/user-todo/lcd-adapter-todo.md`.

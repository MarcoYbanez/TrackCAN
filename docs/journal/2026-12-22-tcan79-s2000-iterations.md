# TCAN-79: S2000-style iterations of layout B

Owner feedback on B: good start, but the sensor numbers look scattered and distracting, and the space
could be used better. Three variants to pick from, in `UI/DigitalDash_1280x480/layout_s2k.c`. Not in
the firmware. Renders: `docs/images/dash-1280-s2k/`.

| | Idea | Sensor digit height (px) |
|---|---|---|
| C columns | 8 values, 4 per side, one size, one right edge per side | about 44 |
| D bottom row (owner's pick) | fuel bar left of the speed, boost bar right; below: battery, ethanol, AFR, oil pressure, oil temp, coolant | about 55 (fuel, boost 44) |
| E big four | oil pressure, oil temp, boost, ethanol large; the rest small along the bottom | about 70 (the rest 32) |

Changed from B in all three:

- Segment digits only for the speed. Sensors use upright Barlow digits, all the same width
  (`fonts/tabular.py`), so a value does not shift sideways as it changes.
- No box outlines and no ghost "888". Healthy lamps are quiet text; only an active lamp is filled.
- A warning fills the whole cell red with white text. The ethanol accent is unchanged in meaning.
- The tach arc is flatter (56 px drop, was 100), which frees height for the numbers.
- Ethanol shows `72 %` instead of `E72`.

The arc tach moved to `arc_tach.c`, shared with B. A and B render byte-identical to before.

`-14.7` psi boost wrapped in the first version of D and read as `-14.`. Fixed, and the host render
now fails if any single-line label wraps.

Host counts, nothing timed on the board: LVGL heap C 147 KB, D 184 KB, E 172 KB (B 205 KB). Mean
redrawn pixels per update C 91k, D 89k, E 101k (B 77k). The firmware pool is still 64 KB, so it has to
grow for any of them. No night colours in these three yet.

## Owner's pick: D, rearranged

The owner chose D and asked for fuel on the left, boost with the bar on the right, and the bottom row
in the order battery, ethanol, AFR, oil pressure, oil temp, coolant. The boost bar uses the existing
`dash_boost_fill_px()` scale. Coolant has no bar now; its cell still turns red at the limit.

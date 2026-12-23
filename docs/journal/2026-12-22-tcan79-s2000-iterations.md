# TCAN-79: S2000-style iterations of layout B

**Final (owner, 2026-12-22):** D is the default screen and the blue layout (A from TCAN-76) is the second. The
choice is made when building:

- `dash1280.h` maps `dash1280_create()` and `dash1280_update()` to one of the two. Default: D
  (`layout_s2k.c`). With `DASH1280_BLUE` defined: blue (`layout_blue.c`).
- Host render: add `-DDASH1280_BLUE=ON`. `selected-normal.png` shows which one the build picked.
- B, C and E are removed; see git history. Pictures of the two that stay: `docs/images/dash-1280/`
  (`s2k-*`, `blue-*`). The S2000 ones are pixel-identical to the
  ones the owner approved.
- Both screens show the same lamps from the same code, `lamps.c` (TCAN-81). On blue, the shift lights are
  narrower to make room for the arrows and the rpm bar is 14 px shorter.
- In the firmware as a build option since TCAN-80; the default is still the 480x272 screen. LVGL heap needed: D 189 KB, blue
  166 KB (host count).

The rest of this page is how the design got there.

Owner feedback on B: good start, but the sensor numbers look scattered and distracting, and the space
could be used better. Three variants to pick from, in `UI/DigitalDash_1280x480/layout_s2k.c`. Not in
the firmware.

| | Idea | Sensor digit height (px) |
|---|---|---|
| C columns | 8 values, 4 per side, one size, one right edge per side | about 44 |
| D bottom row (owner's pick) | fuel bar left of the speed, boost bar right; below: battery, ethanol, AFR, oil pressure, oil temp, coolant | about 55 (fuel, boost 44) |
| E big four | oil pressure, oil temp, boost, ethanol large; the rest small along the bottom | about 70 (the rest 32) |

Changed from B in all three:

- Segment digits only for the speed. Sensors use upright Barlow digits, all the same width
  (`fonts/tabular.py`), so a value does not shift sideways as it changes.
- No box outlines and no ghost "888". Lamps: see the last section.
- A warning fills the whole cell red with white text. The ethanol accent is unchanged in meaning.
- The tach arc is flatter (56 px drop, was 100), which frees height for the numbers.
- Ethanol shows `72 %` instead of `E72`.

The arc tach moved to `arc_tach.c`, shared with B. A and B render byte-identical to before.

`-14.7` psi boost wrapped in the first version of D and read as `-14.`. Fixed, and the host render
now fails if any single-line label wraps.

Host counts, nothing timed on the board: LVGL heap C 152 KB, D 189 KB, E 177 KB (B 205 KB). Mean
redrawn pixels per update C 91k, D 89k, E 101k (B 77k). The firmware pool is still 64 KB, so it has to
grow for any of them. No night colours in these three yet.

## Owner's pick: D, rearranged

The owner chose D and asked for fuel on the left, boost with the bar on the right, and the bottom row
in the order battery, ethanol, AFR, oil pressure, oil temp, coolant. The boost bar uses the existing
`dash_boost_fill_px()` scale. Coolant has no bar now; its cell still turns red at the limit.

## Lamps cleaned up, turn signals and high beam added

- TMP and TC are gone: no data source. The strip is ENGINE, OIL, CAN and GPS, hidden while healthy,
  red when active, and a grey outline when there is no data.
- The charge warning turns the battery cell red instead of having its own lamp.
- Green turn arrows sit in the top corners (owner approved), 10 px from the top and 16 px from the
  sides: check that the bezel does not cover them. The blue high beam symbol is left of the speed.
  Hidden when off, grey when there is no data. The same changes apply to C and E.
- Source: `DataLogger_Lights` (0x201), left 0x04, right 0x08, high beam 0x80, sent every 100 ms. The
  Datalogger code that reads the lamp inputs exists (`DataLogger_Node/src/lamps/`) but has not run on
  hardware, and its input-to-lamp order is assumed. It needs the Rev B board wired to the lamp wires.
- Keep the factory turn and high beam indicators visible until this works in the car.
- The same message also carries door open and e-brake. Neither is drawn yet.

## GPS light

Source: `DataLogger_GpsImuStatus` (0x5E0), field GnssState, sent once a second. The dash now decodes it
(`can/dash.c`) and passes it to the display in the snapshot (layout version 8: flash both cores).

| GnssState | Light |
|---|---|
| Ok | hidden |
| Starting, NoFix | amber |
| Absent, Stale, CommError, ConfigError | red |
| no message for 3 s, or never | grey outline |

A and B already had a GPS lamp, so theirs now works too, in their own colours (lit when OK, red for
everything else). The Datalogger only sends this message when built with `DATALOGGER_GPSIMU`, which is
off by default and has never run on hardware. The loopback build does not simulate it, so it shows grey.

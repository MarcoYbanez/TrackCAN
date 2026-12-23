# TrackCAN Dash Node (STM32H745I-DISCO, Zephyr)

Two Zephyr images, one per core, sharing a snapshot through SRAM4:

| Core | Folder | Job |
|------|--------|-----|
| **M7** | `m7/` | Owns the clocks and the display. Reads the snapshot and draws it with LVGL on the board's built-in 4.3" 480x272 LCD, or on the 8.8" 1280x480 panel (see Screens). |
| **M4** | `m4/` | Owns CAN (FDCAN). Runs the shared TrackCAN Dash logic (`can/dash.c`) and writes the snapshot. |

`shared/dash_shared.*` is the hardware-independent exchange (sequence counter, heartbeat, link
supervision) and is host tested. `common/dash_xcore.h` has the target-specific parts: the SRAM4 bus
clock and a hardware-semaphore (HSEM) lock. The M4 signals the M7 through the Zephyr HSEM mailbox
(`ipm_send`) after each write; the M7 treats that only as a hint and always checks the heartbeat.

**Fail closed:** if the M4 is missing at start-up (2 s grace) or its heartbeat stops (250 ms), the M7
shows a full-screen "NO DATA / CAN CORE LOST" alert. It never keeps showing old numbers as live.

## Status

M1 (this folder): both images build, the exchange is host tested. The M4 publishes **test values**,
not CAN data yet. **Nothing here has run on hardware.**

## Build

Needs Zephyr (`ZEPHYR_BASE`), the Zephyr virtualenv and the ARM GNU toolchain, as used for the
DataLogger. From the repository root:

```
export PATH=$HOME/zephyrproject/.venv/bin:$PATH ZEPHYR_TOOLCHAIN_VARIANT=gnuarmemb GNUARMEMB_TOOLCHAIN_PATH=/opt/homebrew
cmake -S DigitalDash_Node/m4 -B build/dash_m4 -GNinja -DBOARD=stm32h745i_disco/stm32h745xx/m4 -DTRACKCAN_PATH=$PWD
cmake -S DigitalDash_Node/m7 -B build/dash_m7 -GNinja -DBOARD=stm32h745i_disco/stm32h745xx/m7 -DTRACKCAN_PATH=$PWD
ninja -C build/dash_m4 && ninja -C build/dash_m7
```

Host tests for the exchange:

```
cmake -S DigitalDash_Node/tests -B build/dash_tests && cmake --build build/dash_tests && ./build/dash_tests/test_dash_shared
```

## Demo drive (until real CAN data arrives)

The demo M4 image runs `shared/dash_sim.c`: a repeating ~44 s loop of idle, full-throttle pulls through 1st to 5th gear,
cruising and braking, with boost, AFR, battery, temperatures, oil pressure, fuel and lamps that go with it. Loop 2
(about 90 s in) injects an oil pressure sag, loop 3 a charging fault and a check engine lamp; the pattern repeats
every 3 loops. The values are a plausible model, not measurements. Boost, battery, AFR and gear have no CAN source
yet (TCAN-4): only the demo marks them valid, so with real data they show "--". The M7 console (ST-LINK USB serial,
115200 baud) prints the gear, rpm, speed and boost once a second to compare with the screen. The design has no gear
indicator, so gear is only in that log.

## Flashing

Zephyr's default runner for this board is STM32CubeProgrammer, which is not installed here. The board
documentation also allows OpenOCD. Each core is flashed separately (M7 at 0x08000000, M4 at
0x08100000). **Both images must be flashed**: the M7 starts the M4, and without the M4 image the screen
shows "waiting for M4" and then the "CAN CORE LOST" alert.

**How the M4 starts (read from this Zephyr tree, `soc/st/stm32/stm32h7x/soc_m7.c`):** if the option byte
BCM4 already started the M4, the M7 releases it through a hardware semaphore; otherwise the default
`CONFIG_STM32H7_BOOT_M4_AT_INIT=y` (resolved in both builds) makes the M7 start the M4 itself. The board
documentation's `STM32H7_BOOT_CM4_CM7` name no longer exists in this tree.

If the two images were built from different snapshot layouts (for example only one core was reflashed
after `dash_snapshot_t` changed), the M7 shows "REFLASH BOTH CORES" and draws nothing from the M4.

See `docs/user-todo/dash-todo.md` for the bench test.

## Known risks (see docs/journal/2026-11-21-tcan3-digital-dash.md)

- FDCAN on the M4 (M2): the kernel clock source is chosen by the M7; whether the M4 driver can use it
  as configured is unproven.
- The 1024x600 Winstar panel is a memory-bandwidth stretch on this board (16-bit SDRAM).

## Screens (TCAN-80)

Third argument of `scripts/dash_build_flash.sh build|all live|loopback|demo <screen>`. **The 1280 builds and the speed test
have not run on hardware.** `m7/src/main.c` is shared; the drawing is in `screen_480x272.c` or `screen_1280x480.c`.

| Screen | What | CMake option (M7) |
|---|---|---|
| `480` (default) | the board's 4.3" LCD | none |
| `1280` | 8.8" panel, S2000 style | `-DDASH_1280=ON` |
| `1280-blue` | 8.8" panel, blue | also `-DDASH1280_BLUE=ON` |
| `speedtest` | F0: 1280x480 timing on the unmodified board, LCD dark, result on the console | `-DDASH_SPEED_TEST=ON` |

- `1280` and `1280-blue` are only for a board with the LCD adapter: they drive PG2 and PD12, which belong to the touch
  chip on an unmodified board.
- `m7/src/panel_power.c` runs the panel's power-up sequence once, before the watchdog starts. The backlight is fixed at 100 %.
  There is no power-down sequence and no F1 bring-up command yet.
- A full redraw must stay below about 200 ms or the watchdog resets the chip. The speed test measures it.
- Reading the speed test: `docs/user-todo/lcd-adapter-todo.md`, section 0.

## Build modes, the DEMO marker and the watchdogs (TCAN-10)

**Three M4 images** (`scripts/dash_build_flash.sh build|all live|loopback|demo`, live is the default):

- `live`: the M4 runs the real FDCAN controller (FDCAN1, classic CAN, 500 kbit/s) and publishes only what it received.
  RPM and speed come from timer input capture on the M4 (TCAN-7, `shared/dash_pulse.c`, `m4/src/dash_capture.c`, TIM1 CH1 on D5 and TIM15 CH2 on D6, host tested only); they show `--` with no pulses, a lost signal or unset speed constants. Boost, battery, AFR and gear have no source yet, so they show `--` (the snapshot carries a validity bit for each). See `docs/journal/2026-12-17-tcan7-rpm-speed.md`.
  With nothing on the bus the controller goes error-passive (the CAN lamp turns red) and the ethanol alert comes on 2 s after start.
- `loopback`: bench, no wiring. The controller runs in internal loopback and simulated DataLogger and Ethanol Nodes send real
  TrackCAN frames through it. The data is simulated, so the DEMO marker is shown.
- `demo`: bench. Fake values straight into the snapshot, no CAN. DEMO marker shown.

The demo flag (`DASH_FLAG_DEMO`) is a compile-time constant of the loopback and demo images, and the M7 then draws a **red frame
round the whole screen and a red DEMO badge** on every frame, so simulated data can never be mistaken for real readings.
There is no runtime switch: a live image cannot set the flag.

**CAN on the M4** (`can/dash_port_stm32h7.c`, `m4/app.overlay`): the M7 owns the clocks, so the M4 selects the FDCAN kernel clock
itself (HSE, 25 MHz) and declares HSE enabled in its devicetree (the M4's clock driver compiles out all oscillator and PLL setup).
The M7 console prints the controller state, error counters, frame counters, the clock and bit timing, and a failing start step with
its errno, once a second. Details and measurements: `docs/journal/2026-11-22-tcan6-dash-m4-fdcan.md`.

**Watchdogs.** Each core has its own independent hardware watchdog and a monitor thread that feeds it only while the core's
tasks keep checking in (`shared/dash_health.c`, the same design as the Ethanol Node's AUTOSAR-style alive supervision:
too few check-ins is a failure, so is a runaway loop; two failed 100 ms periods stop the feed for good; the 300 ms
hardware timeout then resets the chip).

- M7: IWDG1, supervising the render loop and the snapshot read.
- M4: IWDG2, supervising the publish loop. Zephyr only describes IWDG1, so `m4/app.overlay` adds a node for IWDG2 at
  0x58004C00 (`IWDG2_BASE` in `stm32h745xx.h`); the Zephyr driver uses the first enabled watchdog node.
- Measured on the board (console over the ST-LINK USB serial): a hung M7 is reset in about 0.6 s, a hung M4 in about 0.4 s,
  and **either reset restarts the whole chip**, both cores (the demo restarts from the beginning). The console prints
  `boot: last reset cause 0x11 (WATCHDOG)` after one.
- What the screen does: LTDC keeps scanning the last frame while the M7 is stalled, so a frozen picture is on screen for
  at most about 0.6 s before the reset; after it every value shows `--` until live data arrives. A dead M4 is shown as the
  "NO DATA CAN CORE LOST" alert after 250 ms.
- Bench test: build with `-DDASH_TEST_HANG_AFTER_MS=5000` (a CMake variable of either core's project) to make that core busy-loop
  after 5 s. Never set it in a car build.

The M7 console also prints the link state changes and, once a second, the flags (`demo`, `engine`, `alert`).

## Alerts: what gets the full screen

The full-screen error is reserved for riskier data. An ethanol problem is shown on the **ethanol box itself** (TCAN-73), drawn by
the M7 in code (`m7/src/dash_eth_box.c`): a 4 px top bar and a faint 1 px border. None for normal or no data yet, steady **amber** =
degraded, flashing **red** = fault, flashing **violet** = the Node is silent (stale, value `--`). Flashing is 512 ms on / off; the
value stays white; no icon, no extra text. Colours and the flash come from `dash_view.c` (host tested).
`docs/images/ethanol-box-states.png` shows all states rendered by the real LVGL (`DigitalDash_Node/tests/box_render`, host build,
not hardware).

The full screen is used for:

- the dash's own failures: the M4 link lost (NO DATA CAN CORE LOST), mismatched core images (REFLASH BOTH CORES), a watchdog that
  could not start;
- **LOW OIL PRESSURE** (the owner's choice): oil pressure at or below **10 psi** while the engine is really running (a real RPM
  measurement of 500 or more), held for 1 s, clearing above 11 psi. That is under the factory minimum of 14 psi at idle and above
  the car's own oil pressure warning switch (2.1 psi). It needs fresh analog data and a real RPM measurement, so key-on with the
  engine off never raises it, and with no RPM source (a live image before TCAN-7) it cannot fire at all. The RPM minimum, the hold
  time and the clear level are my choices; all four values are variables in `shared/dash_thresholds.h`. The red oil pressure box
  (15 psi) is a separate, milder level. On the car, watch that a cold engine gets above 10 psi within 1 s of passing 500 rpm, or it
  fires at every start.

Which other data, if any, deserves the full screen is still the owner's decision.

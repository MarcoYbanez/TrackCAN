# Digital dash to-do (TCAN-3)

Things only you can do. Claude cannot run SquareLine Studio, flash the board or look at it.

## 1. Re-export the UI for the built-in display (480x272, LVGL 9)

The design is `UI/DigitalDash/DigitalDash.spj` in THIS repository. `DashProject` (in Documents) is your old
working copy: the repo's `DigitalDash.slp` file still stores absolute paths into it, which is why the export
paths looked strange and the export failed (the saved Project Export Root,
`DashProject/DigitalDash_480x272/SquareLine_Project`, does not exist). The folder
`UI/DigitalDash_480x272/SquareLine_Project` is only an OLD export (LVGL 8.3.11, for the STM32H7B3I-DK).

In SquareLine: Project Settings, **File Export**:

- [ ] **Project Export Root:** `/Users/openinvite/Documents/TrackCAN/UI/DigitalDash_480x272/lvgl9_project`
      (an empty folder, only used by "Export Project". Do NOT point it at `SquareLine_Project`, it would
      overwrite the old export.)
- [ ] **UI Files Export Path:** `/Users/openinvite/Documents/TrackCAN/UI/DigitalDash_480x272/lvgl9_export`
- [ ] **LVGL Include Path:** `lvgl.h` (not `lvgl/lvgl.h`: Zephyr's LVGL provides `<lvgl.h>`; there is no
      `lvgl/` subfolder in its include path).
- [ ] **Image export mode:** leave "Source code" for now (see the size warning below).

In the project settings (not the File Export page):

- [ ] **LVGL version 9.5** (Zephyr here ships exactly 9.5.0). The export you made today in
      `DashProject/UI/DigitalDash_LVGL9` is still **LVGL 8.3.11** (its `ui.h` says so), so the version
      was not applied. Re-export and check that `ui.h` now says `LVGL version: 9.5.x`.
- [ ] Resolution **480 x 272**, colour depth **16 bit**, no board profile (or any profile: only the generated
      starter project changes, not the UI files).
- [ ] Use **Export UI Files**, then send me the exact error text if one still appears.
- [ ] Saving the project rewrites `UI/DigitalDash/DigitalDash.slp` with the new paths: that is expected.

### Size warning: the design does not fit in flash as exported

The 480x272 design as exported today holds **3.9 MB** of image and font data (94 images = 3.79 MB, 3 fonts
= 0.10 MB), but each core's internal flash bank is **1 MB**, and the M7 image already uses about 0.4 MB
for LVGL and the app. The cause is one animation: **61 frames of a 461x39 tachometer strip (3.3 MB)**, plus a
full-screen 480x272 background with alpha (392 KB). The design needs to change (use LVGL's own bar or
arc widgets for the tachometer, an opaque or gradient background) or the images must live in external flash.
Decide with Claude before spending time on the export.

## 2. Bench test of M1 (needs the board)

Build per `DigitalDash_Node/README.md`, then flash the M4 and M7 images.

- [ ] Flash both images and reset the board. Expected on the LCD: "waiting for M4", then "M4 link up"
      with the heartbeat counter and signal counter rising, and the rpm and speed test values changing.
- [ ] Reset only the M4 (or stop it in the debugger). Expected: within about 250 ms a full-screen red
      **"NO DATA / CAN CORE LOST"**, and recovery when the M4 runs again.
- [ ] Note which flashing method worked (STM32CubeProgrammer or OpenOCD) and any error text.

## 3. CAN on the board

- [ ] The two CAN connectors: you read them as **CN10 for FDCAN2 and CN11 for FDCAN1**. ST's manual
      (UM2488 Rev 10) lists the CAN FD parts as **U21 and U22** but its text does not name the
      connectors, so please re-read the silkscreen and send me the exact labels.
- [ ] Which connector do you want on the car bus? FDCAN1 uses PH13 (TX) and PH14 (RX); FDCAN2 uses
      PB13 (TX) and PB5 (RX), from the manual's pin table.
- [ ] Keep the bus classic CAN at 500 kbit/s with exactly two 120 ohm terminators (see
      `hardware-redundancy.md`, `hardware-todo.md` B6). Check whether the board has a terminator on
      the connector.

## 4. The future display

- [ ] You are buying the Winstar WF101JSYAHDNN0 later and do not have it yet. When you have time, download
      its datasheet in a browser and put it in `assets/documentation/` (Winstar's site and the reseller
      mirror both refuse automated downloads). I need the pixel clock, the timing table and the backlight
      current.

## Connect the Dash to the CAN bus (TCAN-6, step 2)

The no-wiring loopback test passes. The next step needs your hardware; Claude cannot do it.

- [ ] **Find the CAN connector and its CANH / CANL pins for FDCAN1.** UM2488 has no CAN pinout. Use the schematic pack on the STM32H745I-DISCO
      page on st.com (check FDCAN1 TX = PH13, RX = PH14 and the transceiver U21 or U22) or the board silkscreen. Your note says "CN1 = FDCAN1";
      it is unverified. Write what you find in `docs/journal/2026-11-22-tcan6-dash-m4-fdcan.md`.
- [ ] **Check whether the board's transceiver needs anything** (power, a standby or slope jumper). An ST forum reply says the DISCO has two
      MCP2562FD on board and needs no external one; that is not a source, so confirm it in the schematic. If you do add an external
      transceiver, check its VIO level against 3.3 V.
- [ ] **Termination:** 120 ohm at each end of the bus only, with a common ground. Check whether the board has a termination jumper.
- [ ] **Connect a node** (the DataLogger, or the Ethanol Node) and flash the live image: `! scripts/dash_build_flash.sh all live`.
- [ ] **What to look for** on the M7 console (ST-LINK USB serial, 115200 baud): `can: ACTIVE`, `tx_err` falling back to 0, the `frames` counter
      rising, and `fresh: analog 1` once the DataLogger is sending. A bit-rate mismatch shows as rising `rx_err` and no frames.
- [ ] **Then unplug the node:** the boxes must show `--` within three message cycles and the ethanol alert must come on.

## RPM and speed capture (TCAN-7)

Host tested only; nothing has run on the board. Needs your car and a signal generator.

- [ ] **Tach pulses per crank revolution on this car.** The service manual lead says 4; it is not confirmed on this JDM EJ205 with the
      reflashed ECU. Check with a scope on the tach wire against a known RPM (or a handheld tach). If different, build with
      `-DDASH_RPM_PULSES_PER_REV=n`.
- [ ] **Speed signal:** pulses per turn of the shaft the sensor reads, shaft turns per wheel turn (final drive, x1000: 3.9 is 3900;
      1000 if the sensor is at the wheel), and the tyre rolling circumference in mm. Until set (all three default to 0) the speed
      shows `--`. Set them with `-DDASH_SPEED_PULSES_PER_SHAFT_REV=`, `-DDASH_SPEED_SHAFT_PER_WHEEL_X1000=`, `-DDASH_TYRE_CIRCUMFERENCE_MM=`.
- [ ] **Bench with a signal generator** on the shield's RPM input (live image): 100 Hz must show 1500 rpm at 4 pulses per rev
      (rpm = Hz * 60 / ppr). Try 33 Hz (500 rpm), 133 Hz (2000), 467 Hz (7000). If every value is off by the same factor, the
      M4 reads the wrong timer clock (the M7 owns the clock tree): tell me the factor.
- [ ] **Remove the generator:** the RPM and speed must show `--` within about 0.3 s (250 ms timeout plus one 20 ms frame), not 0.
- [ ] **Check the levels:** the shield input voltage of the car's tach and speed signals (5 V or 12 V, open collector or driven) and
      the optocoupler output on a scope; the M4 console prints `capture N failed: errno` if a timer did not start.
- [ ] **Decide:** show `--` (current) or `0` for a stopped engine and a stopped car. `0` is only safe with a second source (ignition on).
- [ ] **Decide:** should the Dash stay silent on `Dash_Engine` (0x100) until RPM is real, and move it to 10 ms for 100 Hz logging?

# 2026-12-17: TCAN-50 GPS/IMU CAN schema (classic CAN)

Designs and implements the CAN messaging schema for the GPS/IMU data (brief section 6.1, GPSIMU-08): 13 new messages in `can/trackcan.dbc`, generated bindings, pure encode/decode helpers, tests, and a bus-load calculation.
**No firmware behaviour changed.** Nothing transmits or consumes these messages yet. No GPS or IMU hardware was used: **every hardware statement is [doc] or [unverified], and the bench bus-load measurement is NOT RUN.**

Tags: **[repo]** read in this repository. **[doc]** a manufacturer fact I know but did not read in an archived datasheet (none is archived yet, GPSIMU-19). **[derived]** my arithmetic, shown. **[unverified]** a need or guess nothing confirms. **[decision]** a choice made here that the owner may change.

Reference: `docs/can-gpsimu-schema.md` (every field). ID rules: `docs/can-id-registry.md`.

## Inputs read

* TCAN-50 and its comment (owner: classic CAN, 8-byte frames, the existing 500 kbit/s bus, no FD) [Jira]. TCAN-39 comments: classic, PPS by CAN time sync, modules on the Rev B board. TCAN-47 comment: PPS shared by a CAN time-sync scheme, sync frame plus follow-up with the exact capture timestamp; measure the cross-node error, do not assume it [Jira]. Brief section 6.1 [`TrackCAN-gpsimu-docs/docs/requirements/gps-imu-goals-and-work-outline.md`].
* TCAN-32 research (read only): classic 500 kbit/s, the 135-bit worst-case frame, "a flash ID range has to be chosen" [repo, worktree `TrackCAN-canfd-research`].
* Repo: `can/trackcan.dbc`, `can/common/trackcan_core.*`, `can/datalogger.c`, `can/dash.c`, `can/ethanol.c`, `DataLogger_Node/src/logger/*`, `scripts/check_datalogger_log.py`, `docs/logging-rates.md`.
* The gpsimu-docs worktree has no archived datasheets (`docs/hardware` does not exist there), so sensor ranges and rates below are [doc]/[unverified].

## Baseline before any change

| Suite | Result |
|---|---|
| `can/` host tests (`test_trackcan`) | 199 checks, 0 failures |
| `DataLogger_Node/tests` (3 suites) | pass |
| `scripts/test_check_datalogger_log.py`, `scripts/test_datalogger_pull.py` | 47/47 and 17/17 as expected (`python3 -m unittest` runs 0 tests: they are plain scripts) |

## Decisions

| # | Decision | Why |
|---|---|---|
| 1 | **Classic CAN, DLC 8, 500 kbit/s, no FD.** | Owner decision; MCP25625 classic-only [repo]. Every message is 8 bytes; multi-frame groups use sequence counters, no ISO-TP. |
| 2 | **New block 0x500 to 0x5FF**, sender DataLogger. 0x500 sync, 0x510 GNSS, 0x520 IMU, 0x5E0 diagnostics. | The project had no registry file; I wrote one (`docs/can-id-registry.md`) from the IDs in use [repo] and ask the owner to confirm it. 0x7F0 and 0x7FF are bench IDs and are never used. |
| 3 | **Priority: below every existing message, above the heartbeats.** | A lower ID wins. IDs under 0x300 would beat `Ethanol_Data` 0x300, the safety-relevant stale-alert message; 0x400 is the logging button. Experimental GPS/IMU data must not delay them (brief section 8). Worst delay it can cause to a higher-priority frame is one frame in progress, 270 us [derived]. |
| 4 | **Sync ID lowest in the new block, but accuracy does not rely on it.** | The follow-up carries the real transmit timestamp, so arbitration delay does not bias the offset [derived]. The low ID only keeps a 9-frame burst from queuing in front of it. |
| 5 | **One message per page, fixed DLC, shared sequence counter. No DBC multiplexer.** | `tcan_poll` keeps one latest buffer per ID and counts a wrong length as bad [repo]; a multiplexer's pages would overwrite each other. |
| 6 | **GNSS epoch = 5 frames, `NavSeq` in each, 0x514 last as the commit marker.** | Latitude and longitude alone fill 8 bytes at 1e-7 deg; with the other fields an epoch needs 5 frames. The helper never merges different `NavSeq`. |
| 7 | **IMU sample = accel + gyro with the same `ImuSeq`; a time anchor every 10th sample; roll and pitch separately at 20 Hz.** | 16-bit x 3 axes fill a frame, so a per-sample timestamp does not fit. The anchor adds 1 frame per 10 samples. |
| 8 | **Invalid codes: INT_MIN for signed, all ones for unsigned, plus validity bits.** | The existing `FuelTemp` convention [repo]. A real 0 (lat 0, course 0 = north, speed 0) stays valid. |
| 9 | **No yaw or heading signal. `GyroZ` is the yaw rate.** | Brief and guardrails: a 6-axis IMU has no absolute heading. A test fails if a signal name contains yaw or heading. |
| 10 | **GNSS speed is `DataLogger_GnssMotion.GnssSpeed`, never the `Dash_Engine.Speed` path.** | Brief section 6: supplemental source, not VSS. Same unit and scale for comparison only. `dash.c` and `dash_display` are untouched. |
| 11 | **Rates: GNSS 10 Hz nominal (DBC cycle 100 ms), 20 Hz maximum; IMU 100 Hz nominal (10 ms), 200 Hz maximum.** | The low end of the owner's table and of the brief, as `docs/logging-rates.md` did for oil pressure. The DataLogger CAN thread runs every 5 ms [repo], so 200 Hz equals the thread period and is a firmware decision, not assumed. |
| 12 | **Time sync is layout only, marked PROVISIONAL (TCAN-47).** | Sync frame + follow-up with the transmit timestamp and the PPS lag. The algorithm, thresholds and error budget are TCAN-47's. |
| 13 | **Versioning: `SchemaMajor.SchemaMinor` in 0x5E0; minor = reserved bits only; major = new IDs.** | Old receivers count a frame of another length as bad [repo]. |
| 14 | **Core table gets 13 new rows; no `tcan_tx_due` call exists for them.** | So producer/consumer code can use the existing `tcan_tx`, `tcan_poll`, `tcan_rx_get`. The cost is 13 x 18 bytes (8 data + 4 + 4 + 1 + 1) of RAM per `tcan_t`, about 240 bytes, on every node, [derived]; no transmit or receive behaviour of an existing message changes. |

## Rates and bus load (ESTIMATED, not measured)

Frame model (the TCAN-32 one [repo]): worst-case bits = 47 + 8n + floor((34 + 8n - 1) / 4), n data bytes. For n = 8: 47 + 64 + floor(97 / 4) = 47 + 64 + 24 = **135 bits = 270 us at 500 kbit/s**. For n = 2: 47 + 16 + 12 = 75. The 47 includes 3 bits of intermission. Every new frame is 8 bytes.

Frames per second, new messages:

| Group | Frames | Nominal | Maximum |
|---|---|---|---|
| Time sync (0x500, 0x501) | 2 | 1 Hz x 2 = 2 | 2 |
| GNSS epoch (0x510 to 0x514) | 5 | 10 Hz x 5 = 50 | 20 Hz x 5 = 100 |
| IMU accel + gyro (0x520, 0x521) | 2 | 100 Hz x 2 = 200 | 200 Hz x 2 = 400 |
| Roll and pitch (0x522) | 1 | 20 Hz = 20 | 20 |
| IMU time anchor (0x523) | 1 | every 10th sample: 10 | 20 |
| Diagnostics (0x5E0, 0x5E1) | 2 | 1 Hz x 2 = 2 | 2 (one more status frame per state change, negligible) |
| **Total** | | **284 frames/s** | **544 frames/s** |

Load = frames/s x 135 bits / 500 000 bit/s:

* new, maximum: 544 x 135 = 73 440 bit/s = **14.7 %**; nominal: 284 x 135 = 38 340 bit/s = 7.7 %.
* existing messages as built (DBC cycle times, real lengths): 148 frames/s, 12 550 bit/s = **2.5 %**.
* planned other traffic: the table in `docs/logging-rates.md` at its top high-res rates, as 8-byte frames, **without** the GPS (20 Hz) and accelerometer (200 Hz) rows that this schema replaces: RPM 100 + boost 100 + throttle 100 + AFR 100 + oil pressure 100 + fuel pressure 100 + coolant 10 + oil temp 10 + ethanol 5 + DCCD 50 = 675 frames/s x 135 = 91 125 bit/s = **18.2 %**. (That file's own 900 frames/s, 23 %, included GPS and accelerometer as 220 frames/s; mine is 544 frames/s for the same two channels. The planned figure overlaps the as-built messages, so the total is on the safe side.)

| Traffic | frames/s | bit/s, worst-case stuffing | load |
|---|---|---|---|
| Existing messages, as built | 148 | 12 550 | 2.5 % |
| Planned other channels (TCAN-7 and later) | 675 | 91 125 | 18.2 % |
| GPS/IMU schema, nominal | 284 | 38 340 | 7.7 % |
| GPS/IMU schema, maximum | 544 | 73 440 | 14.7 % |
| **Total: as built + planned + GPS/IMU maximum** | **1 367** | **177 115** | **35.4 %** |

**Budget [decision]: total at most 50 % of the bus, GPS/IMU alone at most 20 %, both with worst-case stuffing.** Both hold (35.4 % and 14.7 %). The 50 % figure is my engineering margin, not a standard; the owner can change it. Reproduce: `python3 -I scripts/can_bus_load.py --check` (exit 1 when over budget).
**What is estimated:** every number above (frame model, assumed rates, assumed planned traffic). **Not measured:** actual load, actual stuffing, actual jitter. Bench measurement: **NOT RUN** (needs the hardware and TCAN-11).

### Receive capacity of the other nodes (an effect of the load, [derived] from the repo, no firmware changed)

| Node | Fact [repo] | Effect |
|---|---|---|
| Dash (STM32H7 M4) | 32-frame receive queue, 20 ms loop, `TCAN_POLL_MAX_FRAMES` 32 | At the full maximum plus planned traffic: 1 367 frames/s x 20 ms = 27 frames per loop on average, against 32. Little margin, and bursts (an epoch is 5 back-to-back frames, the IMU 2 every 5 ms) make it tighter. At the nominal rate with planned traffic it is 22 per loop. **Risk of dropped frames at the Dash; owner question 4.** |
| DataLogger (Teensy) | 32-frame queue, CAN thread every 5 ms | 1 367 x 5 ms = 7 per pass, fine. |
| **Ethanol (RP2040 + MCP25625)** | The MCP25625 accepts **every** frame into 2 receive buffers, read by polling every 5 ms (`ethanol.c`: `RXB0CTRL 0x64`, `RXB1CTRL 0x60`, `CAN_TASK_PERIOD_MS 5`) | New traffic alone is 544 x 5 ms = 2.7 frames per poll interval, and the existing traffic adds to it: **more than 2 frames can arrive between two polls, so receive overruns are expected** (frames lost, silently). The ECU output does not depend on CAN [repo, TCAN-1 decisions], but the heartbeats and anything the Ethanol node reads can be lost. Fixing it needs an RX filter or interrupts on the Ethanol node, a firmware change this ticket does not make. **Owner question 3. Not verified on hardware.** |

## Tests

| Suite | Checks | What |
|---|---|---|
| `can/` `test_trackcan` | **277** (was 199; the 13 new table rows add 78) | all existing checks pass unchanged; the message table now has literal rows for the 13 new messages |
| `can/` `test_gpsimu` (new) | **211** | hand-computed bytes for every message; invalid and boundary values (lat -90/+90, lon +180, altitude +-8191.75, a real 0 vs invalid); saturating fields; GNSS epoch in order, reordered, missing frame, newer epoch while incomplete, late frame, duplicate, 255 to 0 wrap, wrong length and foreign ID; IMU pairing, gap counting, wrap; anchor interpolation and its +-60 limit; 32-bit time rollover (diff and unwrap); sync pack, pairing, reordered follow-up, stale follow-up, epoch-tag mismatch, epoch change, holdover and NoTime frames, **sync loss at exactly 3000 ms and its recovery**, ms-clock wrap; status and counters; version compatibility; the core integration (sender rule, poll, stale at 30 and 31 ms, wrong length) |
| `DataLogger_Node/tests` 4 suites (3 existing + `logger_gpsimu`, 18 checks) | all pass | the logger's own CSV writer to a decoded epoch, and the daily 1 Hz thinning cutting an epoch (reported incomplete, not merged) |
| `scripts/test_check_datalogger_log.py`, `test_datalogger_pull.py` | 47/47, 17/17 | unchanged |
| `scripts/test_can_bus_load.py` (new) | 16/16 | the frame model by hand, DBC reader, the budgets, and that the check can fail |
| `scripts/test_trackcan_dbc.py` (new, needs cantools) | 27/27 | **an independent decoder (cantools)** reads the same hand-computed bytes: it agrees with the C tests, so the hand math and the generated C are not checking each other only; registry agrees with the DBC; no yaw signal |

Mutation checks (`scripts/mutation_check_gpsimu.py`, on a temporary copy): **11 of 11 killed**: late-frame comparison, sequence wrap compare, sync-loss limit `>` to `>=`, time unwrap direction, invalid latitude sent as a real number, wrong-length frame accepted, lost-sample count off by one, anchor limit 60 to 61, follow-up without the epoch-tag check, a big-endian Roll in the DBC, and a Lat scale of 1e-6. One survived the first run (the epoch-tag check): a test was missing and was added. The Lat scale cannot be seen by the C tests (they work on raw values), only by the independent decoder, and is killed there.

**NOT RUN:** any test on hardware, bench bus load, captured bus traces (brief 6.1 asks for them: none exist), the Ethanol (Pico SDK) and Dash (STM32) firmware builds (not built; run them before merging). **Built:** the DataLogger `full` variant (`scripts/datalogger_build_flash.sh build full`, Zephyr, teensy41) compiles and links with the grown tables: FLASH 175 832 B, RAM 128 400 B (49 %); not flashed, not run. **Checked by search:** nothing outside `trackcan_core.c` iterates over `TCAN_MSG_COUNT` or the message table (grep over `can`, `DataLogger_Node`, `Ethanol_Node`, `DigitalDash_Node`), so no node's behaviour changes; the only effects are that `tcan_poll` now accepts and stores 0x5xx frames of the right length (counted in `rx_frames`) and counts a wrong-length one in `rx_bad_frames`, and that `tcan_msg_from_id` scans 23 entries instead of 10.

## Not done, on purpose

* No transmit or receive code in any node, no dash display of GNSS speed, no change to `seg_daily_interval_ms` (the daily logs would thin GPS/IMU at 1 Hz and cut epochs; a logger change, a follow-up).
* No time-sync algorithm or error budget (TCAN-47), no calibration or axis definition (GPSIMU-06), no estimator (GPSIMU-07/14).
* Hardware facts (sensor full scale, FIFO behaviour, whether the Teensy can timestamp a CAN transmit, retained RAM for `ResetCount` and `ClockEpoch`) are [unverified].

## Open questions for the owner

1. **ID registry.** I wrote `docs/can-id-registry.md` from the IDs already in use. Is the 0x5xx block for GPS/IMU/time and the proposed reservation of 0x600 to 0x6FF for flashing (TCAN-29) right?
2. **Rates.** GNSS 10 Hz nominal and 20 Hz maximum, IMU 100 and 200 Hz, roll/pitch 20 Hz: keep? Is 50 % total (35 % computed) the budget you want? 200 Hz equals the 5 ms CAN thread period; do you want it at all, or cap at 100 Hz?
3. **Ethanol node.** Its CAN controller accepts every frame into 2 buffers polled every 5 ms, so the new traffic will overrun it. Add an acceptance filter (or interrupt-driven receive) to the Ethanol firmware as a separate ticket before GPS/IMU frames go on the bus?
4. **Dash receive margin.** 27 of 32 frames per 20 ms loop at the full planned maximum. Deepen the queue, filter at the FDCAN, or have the Dash ignore the high-rate IMU frames (it only needs GNSS speed and a few signals)? Which GPS/IMU signals does the Dash actually show?
5. **GNSS speed on the dash.** The schema carries it as `GnssSpeed`, a separate source. Should the dash show it at all, as a labelled extra (not replacing VSS)? I left `dash.c` untouched.
6. **Daily logging.** Should daily logs keep or drop whole GNSS epochs (a logger change), or are partial epochs in daily files acceptable? At what daily rate (1 Hz default today)?
7. **Time-sync layout (TCAN-47).** Is "sync frame + follow-up with the transmit timestamp and a 16-bit PPS lag" the layout TCAN-47 should start from? The follow-up needs a CAN transmit timestamp from the Teensy controller: unverified.
8. **Vehicle axes and signs.** X forward, Y left, Z up, positive Z rotation = left turn, roll positive right side down, pitch positive nose up: are these the axes you want (GPSIMU-06 will fix them)? Is gravity left in the acceleration (Z about +1 g when level)?
9. **Resolution.** Acceleration 0.001 g, rate 0.1 deg/s, roll/pitch 0.01 deg, latitude 1e-7 deg: enough, or do you want finer rate resolution for stationary bias checks (0.1 deg/s is coarse for that)?
10. **`ClockEpoch` and `ResetCount`** need a value that survives a reboot or is random each boot. Is a retained value on the Teensy acceptable, or random per boot?

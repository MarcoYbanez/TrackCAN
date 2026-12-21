# GPS/IMU CAN schema v1.0 (reference)

TCAN-50, 2026-12-17. The canonical definition is `can/trackcan.dbc` (messages 0x500 to 0x5E1); this page explains it. Every table row is also in the DBC with its comment.
Decisions and open questions: `docs/journal/2026-12-17-tcan50-gps-imu-can-schema.md`. ID rules: `docs/can-id-registry.md`. Helpers: `can/common/trackcan_gpsimu.{h,c}`.

Tags: **[repo]** read in this repository. **[doc]** from a manufacturer name or number I know but did not read in an archived datasheet (none is archived yet, GPSIMU-19). **[unverified]** a guess or a need that nothing confirms. **[derived]** my arithmetic.
**Nothing here is measured on hardware.** No GPS or IMU module existed on a bench when this was written.

## 1. Frame rules (all messages)

| Item | Rule |
|---|---|
| Frame | Classic CAN 2.0, 11-bit ID, **DLC 8 on every message**, no FD, no remote frames. Owner decision, TCAN-50 comment 2026-12-17; the Ethanol MCP25625 is classic-only [repo, TCAN-32]. |
| Bus | The existing 500 kbit/s bus. |
| Byte order | **Little-endian** (DBC `@1`), as every existing message. Bit numbering as the DBC: start bit = least significant bit of the signal. |
| Signedness | Stated per signal. Signed values are two's complement. |
| Values | Scaled integers in the DBC's units. The C helpers keep the raw integers, so they never round. |
| Reserved bits | Written as 0 by the sender, ignored by receivers. They are how a minor version adds fields. |
| Wrong length | A frame whose DLC differs from the table is counted bad by `tcan_poll` and never decoded [repo]. A layout change therefore needs a new ID. |
| Stale | A receiver treats a message as stale after 3 missed cycles of its declared cycle time [repo, `TCAN_STALE_CYCLES`]. |
| Direction | Everything is sent by the DataLogger node. The Dash receives; nothing else sends in this block. |

### Invalid, unknown and stale values (the FuelTemp convention, extended)

An invalid value must never look like a real value, and a real 0 must never look invalid. Each field has an invalid code, and where a validity bit exists it is cleared too.

| Field kind | Invalid code | Notes |
|---|---|---|
| Signed 32-bit (Lat, Lon) | `0x80000000` (INT32_MIN) | the valid range stops one step short, so the code is never a real value |
| Signed 16-bit (Alt, Accel, Gyro, Roll, Pitch) | `0x8000` (INT16_MIN) | same as `Ethanol_Data.FuelTemp` [repo] |
| Unsigned 32-bit (UnixSec) | `0xFFFFFFFF` | |
| Unsigned 16-bit (speed, course, accuracies, UtcMs, lag, period) | `0xFFFF` | |
| Unsigned 8-bit (NumSv, CourseAcc, TimeUncertainty, HoldoverAge, PpsJitter) | `0xFF` | |
| Accuracy and uncertainty fields | `max-1` means "this or more" (saturated), `max` means unknown | a producer never sends the invalid code as a real value |
| Timestamps (`*TimeUs`, `SyncTxUs`) | none: any 32-bit value is real | their validity comes from a flag in another field (`NavTimeValid`, `TimeValid`, `PpsValid`) |
| Counters and sequence numbers | none | wrap |

**Stale** is not a value on the wire. Two things mean stale: the message's own cycle passed 3 times without a frame (receiver rule), and the producer's own flags (`Repeated`, `GnssStale`, `ImuStale`, `GnssState`/`ImuState` = Stale).

## 2. Rates and priority

| Group | IDs | Nominal (DBC cycle) | Supported maximum | Payload per second at the maximum |
|---|---|---|---|---|
| Time sync | 0x500, 0x501 | 1 Hz | 1 Hz | 2 frames |
| GNSS epoch | 0x510 to 0x514 | 10 Hz (100 ms) | 20 Hz | 5 frames x 20 Hz = 100 |
| IMU sample | 0x520, 0x521 | 100 Hz (10 ms) | 200 Hz | 2 frames x 200 Hz = 400 |
| Roll and pitch | 0x522 | 20 Hz (50 ms) | 20 Hz | 20 |
| IMU time anchor | 0x523 | 10 Hz (every 10th sample at 100 Hz) | 20 Hz | 20 |
| Diagnostics | 0x5E0, 0x5E1 | 1 Hz | 1 Hz (plus one extra status frame on a state change) | 2 |

Totals 284 frames/s nominal and 544 frames/s at the maximum [derived]. Bus load: the journal. The DBC cycle is the nominal rate because the stale limit follows it (and because the DataLogger CAN thread runs every 5 ms, `CAN_THREAD_PERIOD_MS` in `can/datalogger.c` [repo]: 200 Hz equals the thread period and needs a firmware decision before it is used).

**Dash polling.** The Dash M4 loop runs every 20 ms [repo, `docs/logging-rates.md`]. An IMU cycle of 10 ms means "stale after 30 ms", shorter than 2 Dash loops, so a Dash that tests staleness the generic way would show false stale on a late loop. A consumer on the Dash must use its own limit (at least 60 ms, 3 Dash loops), not the 30 ms the generic rule gives. Nothing in the Dash does this yet (nothing reads these messages).

**Priority (ID).** All IDs are in 0x5xx, numerically above every existing safety, engine and control message, so they never win arbitration against them: engine 0x100, DataLogger analog 0x200 to 0x203, ethanol safety data 0x300, button 0x400. The heartbeats (0x701 to 0x703) are lower priority still. Inside the block: time sync first, then GNSS, then IMU, then diagnostics. An in-progress frame is never interrupted, so a higher-priority frame waits at most one frame of the new traffic, 270 us at 500 kbit/s in the worst case (135 bits x 2 us) [derived, same figure as TCAN-32]. The sync ID is lowest in the block so a burst of 9 GNSS and IMU frames cannot queue in front of it; timing accuracy does **not** depend on that, because the follow-up carries the real transmit timestamp (section 5).

## 3. GNSS navigation epoch (0x510 to 0x514)

One navigation solution = five frames with the same `NavSeq`. **0x514 is sent last and commits the epoch.** A receiver may collect them in any order, must not combine frames with different `NavSeq`, and treats an epoch that lost a frame as incomplete (all fields of a half epoch are unusable together: do not show a latitude from one epoch with a speed from the next).
`NavSeq` is +1 per solution and wraps 255 to 0; "newer" is a signed 8-bit difference, so it holds until the receiver has been away for more than 127 epochs (6.4 s at 20 Hz).

| ID | Message | Bytes and bits | Signals |
|---|---|---|---|
| 0x510 | GnssFix | 0-3 | `Lat` int32, 1e-7 deg, [-90, 90]. Invalid 0x80000000 |
| | | 4-5 | `Alt` int16, 0.25 m, [-8191.75, 8191.75], MSL. Invalid 0x8000 |
| | | 6 | `NavSeq` uint8 |
| | | 7 bits 0-2 | `FixType` 0 NoFix, 1 DeadReckoning, 2 Fix2D, 3 Fix3D, 4 GnssPlusDR, 5 TimeOnly (u-blox numbering [doc]) |
| | | 7 bit 3, 4, 5, 6 | `PosValid`, `AltValid`, `TimeAnchored` (NavTimeUs came from a PPS capture), `NavTimeValid` |
| 0x511 | GnssLon | 0-3 | `Lon` int32, 1e-7 deg, [-180, 180]. Invalid 0x80000000 |
| | | 4-5 | `HAcc` uint16, 0.01 m, [0, 654.34] saturating, 0xFFFF unknown |
| | | 6 | `NavSeq` |
| | | 7 | `NumSv` uint8, [0, 254], 0xFF unknown |
| 0x512 | GnssMotion | 0-1 | `GnssSpeed` uint16, 0.01 km/h, [0, 654.34], 0xFFFF invalid |
| | | 2-3 | `Course` uint16, 0.01 deg, [0, 359.99], 0xFFFF invalid. Sent invalid when speed is too low or the fix too poor for a course |
| | | 4-5 | `SpeedAcc` uint16, 0.01 km/h, saturating, 0xFFFF unknown |
| | | 6 | `CourseAcc` uint8, 1 deg, [0, 254] saturating, 0xFF unknown |
| | | 7 | `NavSeq` |
| 0x513 | GnssTime | 0-3 | `UnixSec` uint32, UTC seconds since 1970-01-01 (leap seconds not counted), 0xFFFFFFFF invalid |
| | | 4-5 | `UtcMs` uint16, [0, 999], 0xFFFF invalid |
| | | 6 | `NavSeq` |
| | | 7 bits 0-2 | `DateValid`, `UtcTimeValid`, `FullyResolved` (u-blox validity flags [doc]). Use `UnixSec` only when all three are 1 |
| 0x514 | GnssTiming | 0-3 | `NavTimeUs` uint32, producer clock, microseconds, wraps (section 5) |
| | | 4-5 | `VAcc` uint16, 0.01 m, saturating, 0xFFFF unknown |
| | | 6 | `NavSeq` |
| | | 7 | `ClockEpoch` uint8 (section 5) |

**Precision.** Latitude and longitude at 1e-7 deg are 1.1 cm in latitude (the receiver's own resolution, UBX-NAV-PVT [doc]); altitude 0.25 m; speed 0.01 km/h; course 0.01 deg. The receiver's real accuracy (metres) is far coarser than this resolution [doc, not verified]. The resolution is kept so no precision is thrown away before the logger.

**GNSS speed is a separate, supplemental source.** `GnssSpeed` is in the same unit and scale as `Dash_Engine.Speed` so the two can be compared, but it is a different message with a different meaning. It does not replace the VSS path, and nothing in the Dash reads it. `gi_supplemental_gnss_speed()` returns it only with a 2D, 3D or GNSS+DR fix and a valid position and speed.

**Course is not heading.** Course over ground is the direction of motion. The schema has no vehicle heading and no yaw angle (section 4).

## 4. IMU (0x520 to 0x523)

Processed, calibrated samples in the **vehicle frame**. Axes are PROVISIONAL until GPSIMU-06 fixes the frame and the mounting (proposal, math and owner questions: `docs/journal/2026-12-17-tcan48-imu-calibration.md`): X forward, Y left, Z up, right-handed, so a positive rotation about Z is a left turn. Gravity is not removed: a level, stationary car reads about +1.000 g on Z. `CalApplied` says whether a calibration was applied; `CalVersion` and `MountId` in 0x5E0 say which.

| ID | Message | Bytes | Signals |
|---|---|---|---|
| 0x520 | ImuAccel | 0-1, 2-3, 4-5 | `AccelX`, `AccelY`, `AccelZ` int16, 0.001 g, [-32.767, 32.767], 0x8000 invalid. Sensor full scale is smaller [doc: the ISM330DHCX (SparkFun SEN-19764, from 2026-12-19) offers +-2/4/8/16 g, DS13012; its 0.488 mg/LSB at +-16 g fits the 0.001 g scale. Its gyro range +-4000 dps exceeds the GyroX/Y/Z range (+-3276.7 dps): select +-2000 dps or lower] |
| | | 6 | `ImuSeq` uint8 |
| | | 7 bit 0-3 | `SampleValid`, `Saturated` (an axis is clipped), `CalApplied`, `Repeated` (old value sent again: stale) |
| 0x521 | ImuGyro | 0-1, 2-3, 4-5 | `GyroX`, `GyroY`, `GyroZ` int16, 0.1 deg/s, [-3276.7, 3276.7], 0x8000 invalid. `GyroZ` is the yaw **rate** |
| | | 6, 7 | `ImuSeq`; the same four flags |
| 0x522 | ImuAttitude | 0-1, 2-3 | `Roll`, `Pitch` int16, 0.01 deg, 0x8000 invalid. Roll and pitch only |
| | | 4 | `ImuSeq` |
| | | 5 bit 0, 1 | `RollPitchValid`, `Converging` |
| | | 6-7 | `AttUncertainty` uint16, 0.01 deg, saturating, 0xFFFF unknown |
| 0x523 | ImuTime | 0, 1 | `ImuSeq`, `ClockEpoch` |
| | | 2-5 | `SampleTimeUs` uint32, producer clock at the acquisition of sample `ImuSeq` |
| | | 6-7 | `SamplePeriodUs` uint16, [0, 65534] us, 0xFFFF unknown |

* One sample = ImuAccel + ImuGyro with the same `ImuSeq`; ImuGyro (higher ID, sent after) completes it. Samples arrive in order of `ImuSeq`; a gap in `ImuSeq` between delivered samples is a lost sample (the helper counts it in `samples_lost`).
* **Time of a sample.** Only every 10th sample has a timestamp (the anchor, 0x523). Time of sample n = `SampleTimeUs + d x SamplePeriodUs`, d = signed 8-bit difference n - `ImuSeq`, valid for |d| <= 60 (`gi_imu_sample_time_us`). A timestamp in every frame would take 4 bytes the frames do not have. Interpolation assumes a steady sample period; the anchors bound the error by re-anchoring every 10 samples. The error that this adds is [unverified], to be measured on a bench (GPSIMU-05).
* **There is no absolute yaw or heading anywhere in the schema.** A six-axis IMU cannot provide it. `ImuAttitude` is roll and pitch only, with explicit validity. Test: `scripts/test_trackcan_dbc.py` fails if any signal named yaw or heading appears.

## 5. Time base, sync and epochs

**Origin.** Every `*TimeUs` is the **producer's own free-running 32-bit microsecond counter** (the DataLogger's clock; hardware source is a firmware decision, GPSIMU-05/07). It is NOT UTC and NOT the time the frame was sent or received. Measurement time is carried separately from CAN transmit and receive time.

**Rollover.** 2^32 us = 4294.967296 s = **71.58 minutes**. A receiver compares two stamps with `gi_us_diff` (signed 32-bit difference), which is exact while the two are less than 2^31 us (35.8 min) apart, and extends them to 64 bits with `gi_us_unwrap` given the previous extended value. A restart sets the counter back to 0.

**`ClockEpoch` (the epoch tag).** One byte that the producer changes on every boot and every step of its clock, carried in 0x500, 0x501, 0x514 and 0x523. Equality is the only meaningful test. It lets a receiver tell "the counter wrapped" (same epoch tag) from "the node rebooted" (new tag), and it ties timestamps of different frames to one time base. How the producer chooses the initial value without an RTC is firmware work [unverified: whether retained memory exists on the Teensy to keep a counter].

**Association across frames.** `NavSeq` (GNSS), `ImuSeq` (IMU) and `SyncSeq` (sync) are the sequence counters. Frames of one acquisition epoch are matched by that counter and, for time, by `ClockEpoch`.

**Time sync (layout unchanged by TCAN-47; still PROVISIONAL until the bench).** The protocol, algorithm, error budget and bench plan are in `docs/journal/2026-12-17-tcan47-time-sync.md`; the logic is in `trackcan_gpsimu.{h,c}` (`gi_clk_est`, `gi_tb`, `gi_net_clk`, `gi_fifo_ts`). TCAN-47 keeps the layout below, with two precisions: the wire uncertainty rounds up, and `SyncTxUs` is the start of frame.

| ID | Message | Bytes | Signals |
|---|---|---|---|
| 0x500 | TimeSync | 0, 1 | `SyncSeq`, `ClockEpoch` |
| | | 2 bits 0-2 | `SyncState` 0 NoTime, 1 Locked, 2 Holdover, 3 HoldoverExpired |
| | | 2 bit 3, 4 | `PpsValid`, `TimeValid` |
| | | 3 | `TimeUncertainty` uint8, 10 us per bit, 254 = 2540 us or more, 255 unknown |
| | | 4-7 | `UnixSec` uint32, the UTC second the PPS edge stamps, 0xFFFFFFFF invalid |
| 0x501 | TimeSyncFollowUp | 0, 1 | `SyncSeq`, `ClockEpoch` (must equal the sync's) |
| | | 2-5 | `SyncTxUs` uint32, producer clock at the start of the 0x500 frame, from the controller's transmit timestamp |
| | | 6-7 | `PpsLagUs` uint16, [0, 65534] us, 0xFFFF = no PPS capture. PPS capture time = `SyncTxUs - PpsLagUs` |

Intended use, one sentence each (not a specified algorithm): a receiver timestamps the arrival of 0x500 on its own clock, reads `SyncTxUs` from the follow-up, and the difference is the offset between its clock and the producer's; `UnixSec` with the PPS capture time ties the producer's clock to UTC; drift is the change of the offset over successive pairs. Because the follow-up carries the real transmit timestamp, queueing delay of the sync frame does not bias the result [derived]; whether the Teensy's CAN controller and driver can provide a transmit timestamp is **[unverified]** (to check in TCAN-47). The assumed lag of the PPS capture behind the sync frame is at most 65 ms (the 16-bit field); a larger lag is sent as "no PPS" (`PpsLagUs` 0xFFFF, `PpsValid` 0).

**Holdover.** `SyncState` Holdover = the PPS or GNSS time was lost and the producer runs on its local clock; `TimeValid` stays 1 with a growing `TimeUncertainty` until the producer declares HoldoverExpired (limit: TCAN-47). `HoldoverAgeS` in 0x5E0 counts the seconds. **Sync loss at a receiver:** no complete (sync + follow-up) pair for 3 cycles (3 s) = lost (`gi_sync_rx_status`). A new `ClockEpoch` throws away the receiver's offset model.

## 6. Diagnostics (0x5E0, 0x5E1)

| ID | Message | Bytes | Signals |
|---|---|---|---|
| 0x5E0 | GpsImuStatus | 0 | `SchemaMajor` (bits 0-3), `SchemaMinor` (bits 4-7): now 1 and 0 |
| | | 1 | `GnssState` bits 0-3: 0 Absent, 1 Starting, 2 NoFix, 3 Ok, 4 Stale, 5 CommError, 6 ConfigError; `ImuState` bits 4-7: 0 Absent, 1 Starting, 2 Ok, 3 Stale, 4 CommError, 5 BadIdentity |
| | | 2 bits 0-3 | `ResetRecent`, `CalValid`, `GnssStale`, `ImuStale` |
| | | 3, 4 | `CalVersion` (0 none), `MountId` (0 unknown) |
| | | 5 | `HoldoverAgeS` [0, 254] s, 255 = never locked |
| | | 6 | `PpsJitterUs` [0, 254] us, 255 unknown (measured, once there is a bench) |
| 0x5E1 | GpsImuCounters | 0-1 | `ImuDropped` uint16 |
| | | 2, 3, 4, 5, 6, 7 | `FifoOverflow`, `QueueOverflow`, `GnssCommErr`, `ImuCommErr`, `CanTxDropped`, `ResetCount` (uint8 each) |

Counters are free-running since the node started (`ResetCount` since power-up) and wrap. A receiver uses the difference modulo the field width between two frames (`gi_counter_delta8/16`); a counter that goes down means the node restarted. A counter that wraps between two frames loses information (for an 8-bit counter, 256 events in one second).

## 7. Version compatibility

* The schema version is in 0x5E0 (`SchemaMajor.SchemaMinor`, now 1.0). A receiver accepts any 1.y (`gi_schema_compatible`).
* **Minor step:** only reserved bits and bytes get a meaning (they are 0 today). Old receivers ignore them. No ID or DLC changes.
* **Major step:** any layout change of an existing signal, or any DLC change. It uses new IDs (rule 5 of the registry), because an old receiver counts a frame of a different length as bad.
* The DBC `VERSION` string is "2" (TCAN-50). It counts DBC file revisions; it is not the schema version.
* Logs written before this schema have no 0x5xx frames; a logger reading them simply finds none.

## 8. Logger records and export mapping

**Superseded by TCAN-51: `docs/log-format-gpsimu.md` (log format 2).** Locally acquired GNSS and IMU data are written as record lines (`t_ms,REC,type,len,hex`) in the same file as the CAN lines, with their own measurement time and the TCAN-47 sync fields; this node's own 0x5xx frames are not logged as CAN lines. The paragraphs below describe the raw-frame logging that TCAN-50 assumed, which still applies to frames of these IDs received from another producer.

The SD logger stores **raw frames** `t_ms,dir,id,dlc,data` (`DataLogger_Node/src/logger/logger_core.h`) and the signals are decoded offline with the DBC [repo]. So the log needs no new format: each GPS/IMU frame is one line, exactly as every existing message. `t_ms` is the logger's receive/transmit time (uptime ms, no RTC); **measurement time is inside the payload** (`NavTimeUs`, `SampleTimeUs`, `UnixSec`) and must be used for analysis, not `t_ms`.

Export mapping for the later analysis tool (GPSIMU-09, not built here):

| Export record | Built from | Key |
|---|---|---|
| GNSS epoch | 0x510 to 0x514 | `NavSeq` + `ClockEpoch` |
| IMU sample | 0x520 + 0x521 (+ time from the nearest 0x523 anchor, + 0x522) | `ImuSeq` + `ClockEpoch` |
| Time model | 0x500 + 0x501 | `SyncSeq` + `ClockEpoch` |
| Health and gaps | 0x5E0, 0x5E1, `ImuSeq` gaps, incomplete epochs | counters and sequence gaps |

**Known limitation, fixed by TCAN-51 (`seg_daily_keep_frame`, `docs/log-format-gpsimu.md` section 6; not yet called by `sd_logger.c`):** the daily log mode thins each ID independently to 1 Hz (the default of `seg_daily_interval_ms`, because these IDs are not in its table), so a daily file can hold frames of different epochs. The decoder reports such an epoch as incomplete and never merges it (`test_logger_gpsimu`). The fix is a logger change (keep or drop a whole epoch, decided by `NavSeq`), which this ticket does not make. High-res logging stores every frame and is not affected.

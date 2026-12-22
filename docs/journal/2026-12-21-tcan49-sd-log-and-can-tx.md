# 2026-12-21: TCAN-49 remainder: GPS/IMU into the SD log and onto the CAN bus

Follows `2026-12-21-tcan49-gpsimu-firmware.md` (sensor layer, PR #51). **Compiled and host-tested only. Nothing here ran on hardware.** Tags: **[derived]** my arithmetic, **[unverified]** a guess or an allowance, **[decision]** the owner may change it.

## What was built

`DataLogger_Node/src/gpsimu/gpsimu_out.{h,c}`: portable output side (host tested, `tests/gpsimu/test_gpsimu_out.c`, 400 checks, hand-computed expectations; `scripts/mutation_check_gpsimu_out.py`: 111 of 111 mutations killed). The Zephyr glue is in `gpsimu_zephyr.c` (sensor thread), `sd_logger.c` (SD thread) and `can/datalogger.c` (CAN thread).

Data flow, one consumer per ring: sensor thread polls the IMU and GNSS, then empties the item and epoch rings into the output side, which makes (a) `go_rec` records into a 1024-entry ring for the SD thread and (b) `tcan_frame_t` into a 64-entry ring for the CAN thread. Both rings drop the newest and count when full. A slow card therefore never delays a sensor read, and a missing card or bus never touches the other side. The item ring is emptied every 5 ms by the sensor thread itself, so a card stall cannot overflow the FIFO path; only the record ring (about 1 s of high-res output) absorbs it.

| Item | Where | State |
|---|---|---|
| Raw IMU 0x02, 833 Hz, paired by FIFO time | high-res files only (log format section 4) | done |
| Processed IMU 0x03 + CAN 0x520/0x521, 104.17 Hz = mean of 8 raw pairs, time = centre of the group, period measured | log (high-res every sample, daily at most every 100 ms) and CAN always | done, **axes are sensor axes, CalApplied 0** |
| ImuTime 0x523 every 10th processed sample | CAN | done |
| GNSS epoch 0x01 + 0x510-0x514 (all five or none) | log (daily: at most one per 1000 ms of the record's t_ms, so a jittered 10th epoch at 996 ms is skipped for the next, about 0.95 Hz) and CAN | done |
| Time 0x04 and health 0x07 records, 0x5E0/0x5E1 | 1 Hz | done |
| Markers: `imu_gap`, `imu_fifo_overflow`, `gnss_missing`, `log_dropped` (per source, first sequence and count) | log | done |
| Header, calibration, time records at the start of every file (also rotation and mode change) | log | done |
| Time sync 0x500 + 0x501 | CAN | done, see below |
| Roll and pitch 0x522 | CAN | **not sent**: no attitude estimator exists |
| Calibration (TCAN-48) applied | | **not done** |
| This node's own 0x5xx TX frames not logged as CAN lines | `sd_logger.c` tap | done (`lr_can_tx_suppressed`) |
| Gyro start-up mask | raw bit 3 `GyroSettling`; processed gyro invalid | done: 70 ms x 833 Hz = 58.3, 59 samples **[derived]** |
| IMU range as one parameter | cmake `DATALOGGER_IMU_ACCEL_FS_G` (16) and `DATALOGGER_IMU_GYRO_FS_DPS` (2000) feed the IMU registers, the conversions and the calibration record; unsupported values refuse to start | done; hand check 16 g: 2048 x 488 ug = 999 mg, 8 g: 4096 x 244 ug = 999 mg, 2000 dps: 1000 counts = 70 dps = 700 |

Rotation and mode change: the old file gets every record made so far, the mode follows the new family at once and records made during the gap follow the new file's three start records, so nothing is lost without a marker. The layer starts after the SD logger (main.c): a file opened before it ran gets its header in the middle of the file once it is up (the checker accepts that; test case added). A daily file drops raw records that were made just before a switch.

Log order: the SD thread writes records and CAN lines merged by `t_ms` (a record carries the uptime of its creation), so the checker's "time never goes backwards" holds. Test: a log written through `lr_format_line` with forced drops passes `check_datalogger_log.py` and `export_gpsimu_log.py` (ctest `gpsimu_out_log_check`).

## Time sync (0x500 / 0x501): kept and now sent

0x500 is started on a new accepted PPS edge (at least 0.5 s after the previous pair), so the PPS lag stays far under the 65 ms the 16-bit `PpsLagUs` can carry; with no PPS for 1.1 s a pair goes out anyway as NoTime, PpsValid 0. The transmit stamp: Zephyr's FlexCAN driver has an RX timestamp only, **no TX timestamp** (`can_frame.timestamp`, `drivers/can/can_mcux_flexcan.c`). The glue stamps the GPT2 counter in the `can_send` completion callback and `SyncTxUs` = stamp - 240 us (the middle of the 216 to 264 us frame time, TCAN-47 journal) **[derived; the interrupt latency adds an unknown, positive, [unverified] bias: bench B4]**. The 0x500 content is built at queue time; the 0x501 is rebuilt with the real stamp, so the lag in it is the real one. A pair with no stamp after 0.5 s is given up and counted. The sync broadcast was not removed or changed in meaning.

## Frame count and bus load

CAN thread: at most 4 extra frames per 5 ms pass (800 per second available), a frame the controller refuses (mailboxes full) is retried for 20 passes then dropped and counted in `CanTxDropped`. Frames per second at nominal: GNSS 10 x 5 = 50, IMU 104 x 2 = 208, anchors 10.4, health 2, sync 2: **272 frames/s**, about 7.3 % of 500 kbit/s at 135 bits per frame **[derived, same method as the TCAN-50 journal; it said 284 nominal for 100 Hz IMU plus the 0x522 that is not sent]**. The IMU at 104 Hz is inside the schema's 200 Hz maximum; the DBC cycle (10 ms) gives a receiver stale limit of 30 ms, which the Dash must not use (schema section 2).

## Provisional: sample time on the producer clock (TCAN-47 B9 NOT done)

Nothing matches INT1 captures to FIFO words yet (the journal says that needs a decision). Until then `sample_us` is placed by the same `gi_clk_est` fed with (sensor time of a timestamp word, producer clock at the start of the poll that read it minus 2.5 ms), one observation per 100 ms. **The error is the read delay: 0 to 5 ms plus SPI time, not the tens of microseconds B9 gives. [unverified]** Samples before the first observation are `Untimed` (raw) and produce no processed sample. The log has no flag that says "provisional" (a proposed header bit is in `docs/log-format-gpsimu.md` 3.3); that page and this one are the statement. Replace `place_observe` when B9 exists.

## Remaining (owner or later)

* B9: INT1 capture to FIFO word mapping, group delay, residual ODR error.
* Roll/pitch (0x522), calibration and vehicle axes (TCAN-48 / GPSIMU-06).
* GnssState CommError (5) is never set (no input for it); ResetCount is always 0; the raw temperature field is 0 (not batched).
* The record ring is 1024 entries (about 1 s of high-res output). Longer card stalls lose records, counted and marked. RAM of the gpsimu build is 201 296 B of the 256 KB region (OCRAM2, 512 KB, is unused).
* The Dash must use its own staleness limit for 0x520/0x521 before it reads them.

## Bench steps (none done)

1. `scripts/datalogger_build_flash.sh build gpsimu`; with a card, daily mode: the file starts with REC 000, 006, 004; GNSS records 1 per second; `gpsimu records written` in the 10 s status line rises.
2. Press the log button: high-res file with raw records at 833/s (about 1000 lines/s); `imu_gap`, `log_dropped` markers absent on a good card. Run `check_datalogger_log.py` and `export_gpsimu_log.py` on the file.
3. Pull the card or use a slow one: markers `log_dropped`, health record `LogDropped` rises, IMU `words` and `ovf` on the bench line stay as before (no sensor stall).
4. CAN: scope or analyser on the bus: 0x520/0x521 at 104 per second, 0x510-0x514 together 10 per second, 0x500 then 0x501 about once per PPS; `CanTxDropped` in 0x5E1 stays 0. Compare the 0x500 start of frame with `SyncTxUs` (bench B4) to find the real bias of the 240 us assumption.
5. Range: rebuild with `-DDATALOGGER_IMU_ACCEL_FS_G=8`; the calibration record in the log must say 8 and 1 g must read about 1000 mg on the right axis (sensor axes until calibrated).

## Independent verification, 2026-12-21 (PR #54 review)

One defect fixed: the 0x5E0 `PpsJitterUs` and the time record's `PpsJitterUs` were 0 ("no jitter") before the first PPS edge, because the estimator's sigma starts at 0; they are now 255 (unknown) until time is valid (`jitter_us()` in `gpsimu_out.c`, test added). Tests added for the 0x5E0 DLC and bytes 2, 5, 6, the calibration record's "gyro bias unknown", the raw record's clock epoch and temperature, and the start-up mask armed by `go_init`. Not tested on the host, only compiled: `extra_tx` in `can/datalogger.c`, `write_recs` and the rotation glue in `sd_logger.c`, and the Zephyr glue; they need the bench steps above.

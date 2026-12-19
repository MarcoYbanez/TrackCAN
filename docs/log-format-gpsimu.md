# DataLogger log format 2: GPS/IMU records (TCAN-51)

TCAN-51, 2026-12-17. Code: `DataLogger_Node/src/logger/logger_records.{h,c}` (encode, decode, line format), `logger_segments.{h,c}` (daily thinning). Reader and exporter: `scripts/export_gpsimu_log.py`, `scripts/check_datalogger_log.py`.
Decisions, arithmetic and owner questions: `docs/journal/2026-12-17-tcan51-logger-export.md`. Signal meanings and units: `docs/can-gpsimu-schema.md`. Time model: `docs/journal/2026-12-17-tcan47-time-sync.md`.

Tags: **[repo]** read in this repository. **[derived]** my arithmetic. **[decision]** a choice the owner may change. **[unverified]** nothing confirms it. **No GNSS or IMU module has run. Nothing here is measured on hardware; the firmware does not write these records yet** (the code is pure and host-tested only).

## 1. What changed, and what did not

* The CSV header line `t_ms,dir,id,dlc,data`, the CAN lines `t_ms,RX|TX,id,dlc,data`, the `NOTE` lines, the file names (`LOGnnnn`, `Dnnnnnnn`, `Mnnnnnnn`), rotation, quotas and the USB copy protocol are **unchanged** [repo]. A format-1 log (CAN only) is still valid and is read by every tool. [decision]
* Format 2 adds **one kind of line** to the same file, so engine, ethanol, analog and button frames stay in the same stream and the same order as the new records:

      t_ms,REC,<type: 3 hex digits>,<payload length: decimal bytes>,<payload: hex, 2 digits per byte>
      4010,REC,001,38,095AFB7F07...

* Why not CAN frames: the log line holds `data[8]` and a 1 ms stamp [repo, TCAN-44 item G]. A GNSS epoch is 38 bytes, a raw IMU sample must carry a microsecond time, and a 1 kHz raw stream exists on no CAN bus. Locally acquired GNSS and IMU data therefore go **straight to the log as records** and are not looped through CAN. The GPS/IMU frames this node transmits for the Dash (0x500 to 0x5E1) are **not** logged as CAN lines (`lr_can_tx_suppressed`), because the same data is in the records; the same IDs received from another producer are still logged as CAN lines.
* Hex text keeps every existing tool and the "no formatting" rule: the logger converts bytes to hex digits, with no decimal or floating-point formatting of measurements. The cost is 2x the bytes (section 7). [decision]

## 2. Two clocks and how they are tied

| Field | Clock | Meaning |
|---|---|---|
| `t_ms` of any line | logger uptime, ms | when the line was **queued for writing**. For CAN lines this is the receive/transmit time (whole ms, 5 ms thread) [repo]. Never use it as a measurement time of a record. |
| `sample_us`, `nav_time_us`, `pps_capture_us`, `write_us` | the producer's 32-bit microsecond counter (TCAN-47) | the **measurement** time. Wraps every 4294.967296 s (71.58 min). Tagged by `clock_epoch`. |

* **Unwrapping.** A reader extends each stamp to 64 bits per `clock_epoch` with the signed 32-bit difference to the last one (exact while consecutive stamps are under 35.8 min apart) (`gi_us_diff`). A new `clock_epoch` means a reboot or clock step: the two time bases are never merged, the exporter reports `clock_epoch_change` and gives UTC only from time records of the same epoch.
* **UTC of a stamp** `x` (the time-sync records, section 3.4): from the latest record at or before `x` (the first one when `x` is earlier), `UTC_us = unix_sec * 1e6 + (x - pps_capture_us) + floor((x - pps_capture_us) * skew_ppb / 1e9)`. The skew comes from `gi_clk_est` (`y = y0 + dx + dx * skew`). The exporter writes the time state, the uncertainty of that record and the age of the anchor next to every row, so the figure can be judged and redone offline. It never invents a UTC: with no valid time record the cell is empty and `utc_method` is `none`.
* **CAN lines on the producer clock.** A time record carries `write_us` (producer clock when it was made) and its own line `t_ms` (uptime): that pair ties the uptime of the CAN lines to the producer clock, `us ~ write_us + (t_ms - t_ms_record) * 1000`. Its accuracy is the CAN line's own: whole ms plus the 5 ms thread, **not** microseconds. [derived from TCAN-47 journal] Time records are written every second, so the tie is refreshed every second.

## 3. Records (payload layouts; little-endian; byte offsets from 0)

Invalid values are the schema's sentinels with the validity flag cleared (`INT32_MIN`, `INT16_MIN`, `0xFFFF`, `0xFF`, `0xFFFFFFFF`), as in `docs/can-gpsimu-schema.md` section 1. Units are the bus units of that schema. Reserved bytes are written 0 and ignored by readers; a new minor step may give them meaning.

### 3.1 Type 0x00 header, 24 bytes (first record of every file; the file is self-describing)

| Bytes | Field | Notes |
|---|---|---|
| 0 | `FormatVersion` | **2**. Format 1 = a log without records. A reader refuses a version it does not know. |
| 1 | `SchemaMajor` bits 0-3, `SchemaMinor` bits 4-7 | the CAN schema the units follow (now 1.0) |
| 2 | `ClockEpoch` | the producer clock tag at the time of writing |
| 3 | `SyncState` bits 0-2 (0 NoTime, 1 Locked, 2 Holdover, 3 Expired), `PpsValid` bit 3, `TimeValid` bit 4 | |
| 4 | `TimeUncertainty` | 10 us per bit, 254 = 2540 us or more, 255 unknown |
| 5, 6 | `CalVersion`, `MountId` | 0 = none / unknown |
| 7 | flags: bit 0 raw IMU is logged, bit 1 thinned (daily) file, bit 2 continued file (rotation) | |
| 8-11 | `WriteUs` u32 | producer clock when written |
| 12-15 | `UnixSec` u32 | the UTC second containing `WriteUs`, 0xFFFFFFFF unknown |
| 16-19 | `UsInSec` u32 | 0xFFFFFFFF unknown |
| 20-21 | `ImuOdrHz` u16 | configured raw rate |
| 22, 23 | `GnssRateHz`, `ImuProcRateHz` | configured producer rates |

The header is followed at once by a calibration record (3.7) and a time record (3.4), so the first lines of a file carry schema version, clock epoch, time-sync state and the sensor configuration. The `NOTE` lines (`start`, `continues=`, `mode=`) stay as they are.

### 3.2 Type 0x01 GNSS epoch, 38 bytes (one whole epoch per line)

| Bytes | Field |
|---|---|
| 0, 1 | `NavSeq`, `ClockEpoch` |
| 2-3 | flags u16: bits 0-2 `FixType`; 3 `PosValid`; 4 `AltValid`; 5 `TimeAnchored`; 6 `NavTimeValid`; 7 `SpeedValid`; 8 `CourseValid`; 9 `HAccValid`; 10 `VAccValid`; 11 `NumSvValid`; 12 `SpeedAccValid`; 13 `CourseAccValid`; 14 `UtcValid`; **15 `Incomplete`** |
| 4 | bit 0 `DateValid`, 1 `UtcTimeValid`, 2 `FullyResolved` |
| 5 | `NumSv` |
| 6-9 | `NavTimeUs` u32 (the epoch's measurement time on the producer clock) |
| 10-13, 14-17 | `Lat`, `Lon` i32, 1e-7 deg |
| 18-19 | `Alt` i16, 0.25 m |
| 20-21, 22-23 | `HAcc`, `VAcc` u16, 0.01 m |
| 24-25, 26-27 | `GnssSpeed` u16 0.01 km/h, `Course` u16 0.01 deg |
| 28-29, 30 | `SpeedAcc` u16 0.01 km/h, `CourseAcc` u8 deg |
| 32-35, 36-37 | `UnixSec` u32, `UtcMs` u16 |

**Incomplete epochs.** A local epoch is written whole in one line, so it cannot be cut by thinning or by a partial write. If the producer could not fill all groups of an epoch it sets `Incomplete` (bit 15) and writes the missing fields as invalid; **a reader exports an incomplete epoch with every measurement blank** and an `incomplete` event, never a merge with a neighbour. `GnssSpeed` stays a supplemental source, not VSS (schema section 3).

### 3.3 Types 0x02 and 0x03 IMU samples

**0x02 raw, 22 bytes** (sensor frame, sensor counts; high-resolution logs only):

| Bytes | Field |
|---|---|
| 0-1 | `RawSeq` u16 (counts FIFO packets, wraps at 65536) |
| 2 | `ClockEpoch` |
| 3 | bit 0 `Saturated`, bit 1 `OverflowBefore` (the FIFO overflowed before this sample), bit 2 `TimeEstimated` (no usable FIFO time stamp: time = previous + period) |
| 4-7 | `SampleUs` u32: **measurement time** (the TCAN-47 reconstructed FIFO time, group delay already subtracted), not read time or write time |
| 8-13, 14-19 | accel x y z, gyro x y z, i16 counts |
| 20-21 | temperature i16 counts |

Counts convert with the full scale in the calibration record: `g = counts * AccelFsG / 32768`, `dps = counts * GyroFsDps / 32768` [derived; assumes the sensor's counts span the full scale symmetrically, to be confirmed from the datasheet when the sensor runs, unverified]. The temperature scale is left to the datasheet.

**0x03 processed, 30 bytes** (what the CAN schema calls 0x520 to 0x523, the vehicle frame, in schema units):

| Bytes | Field |
|---|---|
| 0, 1 | `ImuSeq`, `ClockEpoch` |
| 2 | bits 0-7: accel valid, gyro valid, accel saturated, gyro saturated, accel calibrated, gyro calibrated, accel repeated, gyro repeated |
| 3 | bit 0 `RollPitchValid`, bit 1 `Converging`, bit 2 `AttUncertainty` valid |
| 4 | `CalVersion` used for this sample |
| 6-9 | `SampleUs` u32 (**the sample's own time**, not interpolated from the 10-sample anchor of the CAN schema) |
| 10-11 | `SamplePeriodUs` u16 (the **measured** period), 0xFFFF unknown |
| 12-17 | accel x y z i16, 0.001 g |
| 18-23 | gyro x y z i16, 0.1 deg/s |
| 24-25, 26-27 | `Roll`, `Pitch` i16 0.01 deg (no yaw or heading anywhere) |
| 28-29 | `AttUncertainty` u16 0.01 deg |

Axes are the schema's provisional vehicle frame (X forward, Y left, Z up) until GPSIMU-06.

### 3.4 Type 0x04 time-sync state, 22 bytes (every second, and at once on any state change)

| Bytes | Field |
|---|---|
| 0 | `ClockEpoch` |
| 1 | `SyncState` bits 0-2, `PpsValid` bit 3, `TimeValid` bit 4 |
| 2 | `TimeUncertainty` (10 us per bit, 255 unknown), 3 `HoldoverAgeS`, 4 `PpsJitterUs`, 5 `SyncSeq` |
| 6-9 | `PpsCaptureUs` u32 (producer clock at the PPS edge) |
| 10-13 | `UnixSec` u32 (the UTC second that edge stamps), 0xFFFFFFFF none |
| 14-17 | `WriteUs` u32 |
| 18-21 | `SkewPpb` i32 (INT32_MIN unknown) |

These are the `gi_tb_status` / `gi_tb_fill_pair` outputs of TCAN-47, so every synchronisation fact needed to redo the UTC time offline is in the log. **A time record is written even in holdover or after expiry** (with `TimeValid` 0 when expired), so a reader sees exactly when time was lost.

### 3.5 Type 0x05 marker, 14 bytes (gaps, overflows, clock steps)

| Bytes | Field |
|---|---|
| 0 | kind: 1 `imu_gap`, 2 `imu_fifo_overflow`, 3 `gnss_missing`, 4 `gnss_incomplete`, 5 `log_dropped`, 6 `clock_step`, 7 `sensor_state` |
| 1 | source: 0 GNSS, 1 raw IMU, 2 processed IMU, 3 logger |
| 2 | `ClockEpoch` |
| 4-5 | first missing sequence number (kind 7: new `GnssState` | `ImuState` << 8) |
| 6-9 | count lost (u32) |
| 10-13 | `AtUs` u32 (producer clock at the first loss or at the detection) |

A producer writes a marker **when it knows**: the IMU driver counts a sequence jump with `lr_seq_observe` (the TCAN-47 FIFO reconstruction counts missing packets too), and the logger's own queue overflow is counted with `lr_drop_note` and written by `lr_drop_take` before the next record that fits: **a drop is never silent**. Independently, every reader detects sequence jumps in the data itself (a marker is not trusted to exist), and `check_datalogger_log.py` fails a non-thinned file with a jump and no marker and no `dropped=` note.

### 3.6 Type 0x07 health, 16 bytes (1 Hz)

0x5E0 and 0x5E1 of the CAN schema plus the logger's own counter: byte 0 `GnssState` (bits 0-3) and `ImuState` (4-7); byte 1 `ResetRecent`, `CalValid`, `GnssStale`, `ImuStale` (bits 0-3); 2-3 `ImuDropped` u16; 4-9 `FifoOverflow`, `QueueOverflow`, `GnssCommErr`, `ImuCommErr`, `CanTxDropped`, `ResetCount` (u8 each); 10-13 `LogDropped` u32 (records the logger's queue dropped since start).

### 3.7 Type 0x06 calibration and sensor configuration slot, 16 bytes (file start and on every change)

| Bytes | Field |
|---|---|
| 0, 1 | `CalVersion`, `MountId` (0 = none) |
| 2 | bit 0 `CalValid`, bit 1 `CalApplied` (the processed records carry calibrated values) |
| 3 | `AccelFsG` u8 |
| 4-5 | `GyroFsDps` u16 |
| 6-7 | `OdrHz` u16 |
| 8 | `FilterId` (the bandwidth setting, by the sensor's own code) |
| 10-11 | `GroupDelayUs` u16: the digital-filter delay already subtracted from `SampleUs` (TCAN-47 decision) |
| 12-15 | `ParamsCrc` u32: a CRC-32 of the calibration parameter set. **TCAN-48 defines the maths and the parameters; this slot only names which set was applied.** The parameter set itself is stored with the calibration tool, not in the log. |

## 4. Rates in the log (the owner's table, `docs/logging-rates.md`)

| Channel | High-res (logged) | Daily (logged) |
|---|---|---|
| GNSS epoch (0x01) | every epoch the producer makes: 10 Hz nominal, 20 Hz maximum (table: 10 to 20 Hz) | **1 Hz** (table: 1 to 10 Hz; the low end, see the journal) |
| IMU processed (0x03) | 100 Hz nominal, 200 Hz maximum (table: 100 to 200 Hz) | 10 Hz (table: 10 Hz) |
| IMU raw (0x02) | 500 to 1000 Hz (brief section 5); the brief says "retain raw data where practical" | **not written** in daily logs [decision] |
| Time state (0x04), health (0x07) | 1 Hz and on change | all (they are 1 Hz already) |
| Header, calibration, marker | always | always, never thinned |
| Existing CAN channels | unchanged (every frame) | unchanged (`seg_daily_interval_ms`) |

## 5. Rules of the SD logger that apply, and how this format honours them

* Quotas, rotation, ring deletion of the oldest file of the family, the USB copy: unchanged and file-based, so unaffected [repo]. Each rotated file starts with its own header, calibration and time records (a file is decodable alone); the `continues=` note stays.
* The SD driver, the queue of CAN records and every node's transmit behaviour are **not changed**. The firmware needs a second, wider queue for records (follow-up F1 in the journal).
* **Power cut.** A cut ends the file mid-line. A reader accepts only a line whose length field matches its type and whose hex is complete: the test cuts a line at every byte and no prefix reads as a (shorter) record. A cut line is the last line of the file and is reported (`truncated_tail`), not treated as damage. Anything damaged earlier in a file is an error.
* **Daily thinning is epoch-aware** (section 6).

## 6. Epoch-aware daily thinning (the TCAN-50 finding, implemented)

TCAN-50 showed that the daily rule, which keeps one frame per CAN ID per interval, can keep the 0x512 of one epoch and drop its 0x511 (frames of one epoch are a few ms apart and the interval test is per ID). The fix is small and is in `logger_segments`:

* Frames that share a sequence counter form a **group**: GNSS epoch (0x510-0x514, `NavSeq`), IMU sample (0x520, 0x521, `ImuSeq`), sync pair (0x500, 0x501, `SyncSeq`). The sequence byte positions come from the DBC (byte 6; `GnssMotion` 7; sync 0) and a test checks them against the producer helpers.
* `seg_daily_keep_frame` decides **once per sequence number**, on the first frame of that number to arrive: keep the epoch if at least the group's interval has passed since the first frame of the last kept epoch (GNSS 1000 ms, IMU 100 ms, sync every pair), then keeps or drops every frame of that number alike. It remembers the current and the previous epoch, so a late frame of the previous epoch (reordered) gets its own epoch's decision.
* Any other ID, or a frame shorter than 8 bytes, uses the old per-ID rule unchanged. TX and RX are separate.
* Checker rule: a daily log may not hold a GNSS or IMU group among its CAN lines that is not whole, except the last group of a file.
* With local acquisition this matters only for received frames of these IDs (another producer), because local records are whole by construction and this node's own TX frames are not logged. The fix is implemented anyway so the rule cannot be bypassed.
* Thinned logs: sequence numbers of kept records jump by design (daily GNSS keeps about 1 in 10). The header flag "thinned" tells a reader not to report those as gaps; markers are still reported.

## 7. Bytes per line (t_ms of 8 digits)

`overhead = 8 (t_ms) + 1 + 3 (REC) + 1 + 3 (type) + 1 + 2 (length) + 1 + 1 (newline) = 21`, plus 2 bytes per payload byte.

| Record | Payload | Line |
|---|---|---|
| header | 24 | 69 |
| GNSS | 38 | 97 |
| raw IMU | 22 | 65 |
| processed IMU | 30 | 81 |
| time state | 22 | 65 |
| marker | 14 | 49 |
| health / calibration | 16 | 53 |

Rates and the quota arithmetic are in the journal.

## 8. Export (`scripts/export_gpsimu_log.py`)

`python3 -I scripts/export_gpsimu_log.py OUTDIR LOG0001.CSV [LOG0002.CSV ...]` writes `gnss.csv`, `imu_proc.csv`, `imu_raw.csv`, `time.csv`, `can.csv`, `events.csv`. Every sample row carries `sample_us` (64-bit, producer clock), `clock_epoch`, `utc_unix_us`, `time_state`, `time_unc_us` (of the anchor), `anchor_age_s`, `utc_method` (`ok`, `before_first_anchor`, `none`), and `t_write_ms`, file and line. Empty cell = invalid or unknown, never 0. `can.csv` has the CAN lines with `t_us_est`, `utc_unix_us`, and `rpm` and `speed_kmh` decoded from the DBC (`Dash_Engine`, 0x100). `events.csv` lists markers, notes, detected sequence gaps (also when no marker exists), clock-epoch changes, headers, calibration records, health, incomplete epochs, a truncated tail, and a CAN GNSS epoch received in pieces (`can_gnss_epoch_incomplete`).

## 9. Column mapping the two offline tools need (follow-ups; those tools are on unmerged branches and were not edited)

### 9.1 TCAN-52 track analysis (`scripts/track_analysis.py read_log`, spec `gpsimu-log-v0-PROVISIONAL`, PR #29)

Input to the adapter: `imu_proc.csv`, `gnss.csv`, `can.csv` of one export. One output row per **processed IMU sample** (100 Hz):

| Tool column | From | Conversion / rule |
|---|---|---|
| `t_s` | `imu_proc.sample_us` | `(sample_us - first sample_us of the clock_epoch) / 1e6`; or `(utc_unix_us - first) / 1e6` when every row has `utc_method = ok` (a lap time needs only differences, so the producer clock is enough and does not depend on UTC). One clock_epoch per run; refuse a log with a `clock_epoch_change` between used rows. |
| `ax_g`, `ay_g`, `az_g` | `imu_proc.ax_g` ... | already in g, vehicle frame X forward, Y left, Z up (matches the tool: forward positive, left positive) |
| `gx_dps`, `gy_dps`, `gz_dps` | `imu_proc.gx_dps` ... | already deg/s; gz positive = left turn (matches the tool) |
| `lat_deg`, `lon_deg`, `course_deg` | latest **complete** `gnss.csv` row with `nav_time_us <= sample_us` | **hold**, never interpolate across a gap. Blank cell = no position. |
| `speed_mps` | `gnss.csv.speed_kmh` | `/ 3.6` (supplemental GNSS speed, not VSS) |
| `fix_quality` | `gnss.csv.fix_type` | `NoFix` 0, `DR` 0 (dead reckoning only is not a position fix: **owner/tool decision**), `2D` 1, `3D` 2, `GNSS+DR` 2, `TimeOnly` 0 |
| `gnss_valid` | `gnss.csv` | 1 only if the held row is complete, `pos_valid`, fix 2D or better, and its age `sample_us - nav_time_us` is under 3 GNSS periods (300 ms at 10 Hz); else 0 |
| `imu_valid` | `imu_proc.csv` | 1 only if `accel_valid`, `gyro_valid`, not `accel_sat`/`gyro_sat`, not `repeated` |
| `rpm` | `can.csv` rows with `id = 100` | the latest at or before `t_us_est` (hold up to 100 ms, else blank) |
| `seq` | `imu_proc.imu_seq` | **8 bit, wraps at 256** in this format; the tool's check assumes 65536. The tool's wrap must be changed to 256 (or `raw_seq` used with the raw stream). Missing-sample detection must also read `events.csv` (`detected_gap`, markers). |
| line 1 | | `#spec=` of the real format name, e.g. `gpsimu-log-v2` |

Also: the adapter must refuse (as it refuses today) when `events.csv` has `log_dropped`, `imu_fifo_overflow` or `truncated_tail` events inside the analysed span, and it should treat `time_state` Holdover/Expired rows as time-uncertain if it ever uses UTC.

### 9.2 TCAN-42 power and torque (`scripts/estimate_power_torque.py read_log`, spec `trackcan-power-torque-csv v1`, PR #28)

Input: `can.csv` (and `imu_proc.csv` for the optional acceleration). One row per Dash_Engine frame (every 20 ms):

| Tool column | From | Rule |
|---|---|---|
| `t_s` | `can.csv.t_us_est` | `(t_us_est - first) / 1e6`. **Accuracy is the CAN line's whole millisecond with a 5 ms thread (section 2)**: fine for a pull of seconds, not for sub-ms work. Time must strictly increase: de-duplicate equal `t_us_est` (two frames in one ms) by `t_ms` order. |
| `speed_kmh`, `rpm` | `can.csv.speed_kmh`, `can.csv.rpm` | already decoded from the DBC. **Caution:** today the live Dash image transmits RPM 0 and speed 0 [docs/logging-rates.md]; the tool must refuse such a log (it rejects frozen values already). |
| `accel_long_ms2` (optional) | `imu_proc.ax_g` | `* 9.80665` of the latest sample at or before the row (hold up to 20 ms), blank otherwise. Only meaningful with the calibrated frame (`cal_applied`), gravity is not removed (schema), so the slope term of the tool applies. |
| `valid` | | 0 where the row lies within 50 ms of a `detected_gap`, `log_dropped` or `clock_epoch_change` event, else 1 |
| line 1 | | `# trackcan-power-torque-csv v1` replaced by the real format name |

## 10. Compatibility and versions

* `FormatVersion` 2 is this document. A reader refuses a higher version; a **minor** addition gives reserved bytes a meaning (payload lengths do not change); a layout change of a record is a new type number or a new format version.
* The CAN-line format and the CSV header never change in format 2, so `check_datalogger_log.py`, `datalogger_pull.py` and every earlier log keep working. A format-1 log has no REC lines.
* Hex digits are upper-case, as for CAN data. The length field repeats the record length so a reader can reject a damaged line without knowing the type.

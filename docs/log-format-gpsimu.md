# DataLogger log format 2: GPS/IMU records (TCAN-51)

TCAN-51, 2026-12-17, revised 2026-12-20 for the ST ISM330DHCX (SparkFun SEN-19764), which the owner approved on 2026-12-19 in place of the ICM-42688-P. Code: `DataLogger_Node/src/logger/logger_records.{h,c}` (encode, decode, line format), `logger_segments.{h,c}` (daily thinning). Reader and exporter: `scripts/export_gpsimu_log.py`, `scripts/check_datalogger_log.py`.
Decisions, arithmetic and owner questions: `docs/journal/2026-12-17-tcan51-logger-export.md`. Signal meanings and units: `docs/can-gpsimu-schema.md`. Time model: `docs/journal/2026-12-17-tcan47-time-sync.md`.

Tags: **[repo]** read in this repository. **[derived]** my arithmetic. **[decision]** a choice the owner may change. **[unverified]** nothing confirms it. **No GNSS or IMU module has run. Nothing here is measured on hardware. The DataLogger gpsimu build writes these records since TCAN-49 (`docs/journal/2026-12-21-tcan49-sd-log-and-can-tx.md`; compiled and host-tested only). Raw IMU (0x02) is written in high-res files only, as section 4 says.**

## 1. What changed, and what did not

* The CSV header line `t_ms,dir,id,dlc,data`, the CAN lines `t_ms,RX|TX,id,dlc,data`, the `NOTE` lines, the file names (`LOGnnnn`, `Dnnnnnnn`, `Mnnnnnnn`), rotation, quotas and the USB copy protocol are **unchanged** [repo]. A format-1 log (CAN only) is still valid and is read by every tool. [decision]
* Format 2 adds **one kind of line** to the same file, so engine, ethanol, analog and button frames stay in the same stream and the same order as the new records:

      t_ms,REC,<type: 3 hex digits>,<payload length: decimal bytes>,<payload: hex, 2 digits per byte>
      4010,REC,001,38,095AFB7F07...

* Why not CAN frames: the log line holds `data[8]` and a 1 ms stamp [repo, TCAN-44 item G]. A GNSS epoch is 38 bytes, a raw IMU sample must carry a microsecond time, and a raw stream of 833 or 1667 samples/s exists on no CAN bus. Locally acquired GNSS and IMU data therefore go **straight to the log as records** and are not looped through CAN. The GPS/IMU frames this node transmits for the Dash (0x500 to 0x5E1) are **not** logged as CAN lines (`lr_can_tx_suppressed`), because the same data is in the records; the same IDs received from another producer are still logged as CAN lines.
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

### 3.1 Type 0x00 header, 26 bytes (first record of every file; the file is self-describing)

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
| 20-21 | `ImuOdrHz` u16 | nominal raw rate: **833 or 1667** (the ISM330DHCX has no 1 kHz; the exact period is `PeriodMticks` in the calibration record), 0 = no IMU |
| 22, 23 | `GnssRateHz`, `ImuProcRateHz` | configured producer rates. The processed rate is the raw rate divided by an integer: 833 / 8 = 104.2 Hz (period 9 600 us), 1667 / 16 = 104.2 Hz; an exact 100 Hz does not divide either rate, the measured `SamplePeriodUs` of every processed sample says what it really is |
| 24 | `ImuModel` | 0 none, 1 ISM330DHCX |
| 25 | reserved | 0 |

The header is followed at once by a calibration record (3.7, which also says the key-on re-zero quality) and a time record (3.4), so the first lines of a file carry schema version, clock epoch, time-sync state and the sensor configuration. The `NOTE` lines (`start`, `continues=`, `mode=`) stay as they are.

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

**0x02 raw, 22 bytes** (sensor axes, ST 16-bit counts at the selected range; high-resolution logs only). One record is one accelerometer word and one gyroscope word of the sensor FIFO paired by their count since the last timestamp word:

| Bytes | Field |
|---|---|
| 0-1 | `RawSeq` u16 (counts samples, wraps at 65536) |
| 2 | `ClockEpoch` |
| 3 | bit 0 `Saturated`, bit 1 `OverflowBefore` (the FIFO overflowed before this sample: words were lost and the timestamp counting restarted), bit 2 `Untimed` (no timestamp word had been seen: `SampleUs` is written 0 and is not valid), bit 3 `GyroSettling` (the sensor's gyro-settling flag was set) |
| 4-7 | `SampleUs` u32: **measurement time on the producer clock**, from the TCAN-47 decoder: `gi_st_fifo_word` gives the time of each word in 1/1000 timestamp tick (timestamp word + words counted since it x the sample period, minus the group delay), `gi_st_mticks_to_us` turns it into sensor microseconds with the `INTERNAL_FREQ_FINE` correction, and `gi_clk_est` places it on the producer clock. It is not the read time or the write time. |
| 8-13, 14-19 | accel x y z, gyro x y z, i16 counts |
| 20-21 | temperature i16 counts |

**Provisional sample time (TCAN-49, until TCAN-47 B9).** In files written by the gpsimu build `SampleUs` is NOT yet the acquisition time to the microsecond: nothing matches the INT1 captures to FIFO words, so the sensor clock is placed on the producer clock from the time the FIFO poll read a timestamp word (minus 2.5 ms). The error is the read delay, 0 to 5 ms plus SPI time, and it changes from one 100 ms placement observation to the next (smoothed by the estimator, not measured). The 1 us resolution of the field is not its accuracy, and the file carries no flag that says so (a reader must treat sample times of this build as +-5 ms). Differences between samples of one file should be much better than that (the sensor's own clock counts them) [unverified]; the offset to the GNSS epochs and to UTC is the part that is uncertain. Proposed when B9 is done or if an offline tool needs to know: header flags byte 7, bit 3 `SampleTimeProvisional` (a minor step, reserved bits only), set by the producer until B9, and refused by an analysis that needs better than 1 ms. See `docs/journal/2026-12-21-tcan49-sd-log-and-can-tx.md`.

The ICM-specific fields of the first draft (FIFO 16-bit time stamp, "time estimated") are gone: an ST sample carries no stamp of its own (the time is counted), so there is nothing per sample to log except whether a timestamp word was seen. Counts convert with the sensitivity of the range in the calibration record (3.7): `g = counts x AccelUgPerLsb / 1e6`, `dps = counts x GyroMdps8PerLsb x 0.000125`. **The gyro does not use `fs / 32768`**: at +-2000 dps one count is 70 mdps (full range +-2293 dps), not 61 mdps. [doc: DS13012 table 2, as quoted in the TCAN-48 journal]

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

### 3.7 Type 0x06 calibration and sensor configuration slot, 30 bytes (file start and on every change)

| Bytes | Field |
|---|---|
| 0, 1 | `CalVersion`, `MountId` (0 = none) |
| 2 | bit 0 `CalValid`, bit 1 `CalApplied` (processed records carry calibrated values), **bits 2-3 `Quality`: 0 NONE, 1 STORED, 2 REZERO_IMU, 3 REZERO_SPEED** (the TCAN-48 `ic_quality_t` of the automatic gyro re-zero at key-on), **bit 4 `RezeroPending`** (the key-on window is still collecting; quality is still the earlier one) |
| 3 | `AccelFsG`: 2, 4, 8 or 16 |
| 4-5 | `GyroFsDps`: 125, 250, 500, 1000 or 2000. **+-4000 is not allowed**: it exceeds the CAN schema's +-3276.7 deg/s (`GyroX..Z` int16 at 0.1 deg/s). The encoder refuses to write it, the decoder refuses to read it, the checker fails a file that has it and the exporter reports `illegal_range` and does not convert the counts. |
| 6-7 | `OdrHz` u16: nominal 833 or 1667 |
| 8 | `FilterId` (the sensor's own bandwidth code) |
| 10-11 | `GroupDelayUs` u16: the filter delay already subtracted from `SampleUs`. **[unverified] DS13012 does not publish one for this chain** (TCAN-47 journal), so it is 0 until a bench measurement |
| 12-15 | `ParamsCrc` u32: the CRC-32 of the TCAN-48 calibration record (`imucal_t.crc`), which names the set that was applied. The parameters themselves live with the calibration tool, not in the log. |
| 16-21 | `GyroBias` x y z i16, 0.01 deg/s, sensor axes: the bias the processed records subtracted (the re-zero result, or the stored one); INT16_MIN unknown. With it the processed gyro can be re-derived from the raw counts. |
| 22-25 | `RezeroUs` u32: producer clock when the fresh re-zero window completed; 0 = none this power cycle |
| 26-29 | `PeriodMticks` u32: the exact sample period in 1/1000 timestamp tick (`gi_st_period_mticks`: **47 998 at 833 Hz, 23 999 at 1667 Hz**; 1 mtick = 25 us / 1000 at `INTERNAL_FREQ_FINE` 0), 0 unknown |

Sensitivities (not stored, fixed by the range, DS13012 table 2 [doc]): accel 61 / 122 / 244 / 488 ug per LSB for 2 / 4 / 8 / 16 g; gyro 4.375 / 8.75 / 17.5 / 35 / 70 mdps per LSB for 125 / 250 / 500 / 1000 / 2000 dps (+-2 % initial tolerance). A new record is written when the range, the calibration, the quality or the re-zero state changes, so the quality change at the end of the key-on window shows up in the log with its time.

## 4. Rates in the log (the owner's table, `docs/logging-rates.md`)

| Channel | High-res (logged) | Daily (logged) |
|---|---|---|
| GNSS epoch (0x01) | every epoch the producer makes: 10 Hz nominal, 20 Hz maximum (table: 10 to 20 Hz) | **1 Hz** (table: 1 to 10 Hz; the low end, see the journal) |
| IMU processed (0x03) | 100 Hz nominal, 200 Hz maximum (table: 100 to 200 Hz) | 10 Hz (table: 10 Hz) |
| IMU raw (0x02) | **833 Hz recommended** (1667 Hz possible, see the journal); the brief's 500 to 1000 Hz target has no exact match on the ISM330DHCX (it offers 833 and 1667) | **not written** in daily logs [decision] |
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
| header | 26 | 73 |
| GNSS | 38 | 97 |
| raw IMU | 22 | 65 |
| processed IMU | 30 | 81 |
| calibration | 30 | 81 |
| time state | 22 | 65 |
| marker | 14 | 49 |
| health | 16 | 53 |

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
| `seq` | `imu_proc.imu_seq` | **8 bit, wraps at 256** in this format (every 2.5 s at 104 Hz); the tool's check assumes 65536. The tool's wrap must be changed to 256 (or `raw_seq` used with the raw stream, 16 bit). Missing-sample detection must also read `events.csv` (`detected_gap`, markers). The sample rate is about 104 Hz, not 100: use the logged `period_us` or the time differences, never a nominal 0.01 s. |
| gyro validity | `imu_proc.cal_quality` | **TCAN-48 re-zero quality.** With `NONE` the gyro offset of the part (up to +-3 dps zero-rate [doc, DS13012 via the TCAN-48 journal]) is not removed: the tool must not trust `gz_dps` for yaw-rate features (`imu_valid` 0 for yaw-based results, or report the quality in `summary.csv`); `STORED` is usable with a warning, `REZERO_IMU` and `REZERO_SPEED` are fresh. A `cal` event in `events.csv` marks every change. |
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
| `accel_long_ms2` note | `imu_proc.cal_quality` | the accelerometer has no re-zero (only the gyro does): the longitudinal accel is usable at any quality as long as `cal_applied` is 1; with no applied calibration the sensor frame is not the vehicle frame and the column must stay blank |
| line 1 | | `# trackcan-power-torque-csv v1` replaced by the real format name |

## 10. Compatibility and versions

* `FormatVersion` 2 is this document. A reader refuses a higher version; a **minor** addition gives reserved bytes a meaning (payload lengths do not change); a layout change of a record is a new type number or a new format version.
* The CAN-line format and the CSV header never change in format 2, so `check_datalogger_log.py`, `datalogger_pull.py` and every earlier log keep working. A format-1 log has no REC lines.
* Hex digits are upper-case, as for CAN data. The length field repeats the record length so a reader can reject a damaged line without knowing the type.

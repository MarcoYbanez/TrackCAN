# 2026-12-17: TCAN-51 Logger records and export for GPS/IMU

Log format 2 for the DataLogger (GNSS epochs, raw and processed IMU, time-sync state, markers, calibration slot, health), pure host-tested logger code, epoch-aware daily thinning, an export script, and the column mapping for the two offline tools.
Spec: `docs/log-format-gpsimu.md`. Inputs: TCAN-51, epic TCAN-39 and its comments (classic CAN, modules never get 12 V, PPS via CAN time sync), the owner's brief sections 4, 6 and 6.1, `docs/can-gpsimu-schema.md`, the TCAN-50 and TCAN-47 journals, the TCAN-44 resource assessment (read-only, other worktree), `docs/logging-rates.md`, the SD logger sources and journals TCAN-17 to 22.
Base: the unmerged TCAN-47 branch (it contains the TCAN-50 schema, PR #31, the TCAN-43 library, PR #30, and the TCAN-47 time logic, PR #33). None of these is merged; this PR targets `TCAN-47-time-sync`.

Tags: **[verified]** read in a file here, or a test result of this ticket. **[doc]** from a document I read, not re-checked. **[derived]** my arithmetic. **[decision]** a choice the owner may change. **[unverified]** nothing confirms it. **No GNSS or IMU module has run and the firmware does not call any of this code. Every rate and byte count below is arithmetic, not a measurement of this format on the card.**

## 1. Decisions

| # | Decision | Why | Tag |
|---|---|---|---|
| 1 | **Minimum change: one new kind of line, `t_ms,REC,type,len,hex`, in the same file.** CSV header, CAN lines, NOTE lines, file names, rotation, quotas, the USB copy and `datalogger_pull.py` are untouched. | The CAN line is `data[8]` and a 1 ms stamp; a GNSS epoch is 38 bytes and a raw IMU sample needs a microsecond time (TCAN-44 item G). A separate file family would break the single synchronized stream, the quota rings and the pull tool. | [decision] |
| 2 | Payload = fixed binary layout as hex, decoded offline. | Same philosophy as the CAN lines (raw, decode offline with a published layout); no decimal or float formatting in the logger; lossless. Cost: 2x bytes. | [decision] |
| 3 | Local GPS/IMU data go **straight to the log**; this node's own TX of 0x500 to 0x5E1 is **not** written as CAN lines (`lr_can_tx_suppressed`). | The owner's rule (no CAN loopback), and the same data would otherwise be stored twice (544 frames/s at the maximum, about 19 KB/s [derived: 544 x 35 B]). Received frames of those IDs are still logged. | [decision] |
| 4 | Measurement time lives in the payload (producer 32-bit microsecond clock + `ClockEpoch`); the line's `t_ms` stays the logger uptime at queuing. A time record (1 Hz) carries `write_us` and so ties the uptime of CAN lines to the producer clock. | brief section 6: keep measurement time apart from reception and write time. Existing channels keep their whole-ms, 5 ms-thread time stamps (TCAN-47 owner question 1 is still open). | [decision] |
| 5 | Each file starts with a header record (format version, schema version, clock epoch, time-sync state, flags) then calibration and time records, so every rotated file decodes alone. | Rotation (30 MB or 600 s, daily 1 h) can start a file at any time [repo `sd_logger.c`]. | [decision] |
| 6 | Raw IMU is written only in high-res files, **833 Hz recommended**. Processed IMU 104 Hz (833 / 8) nominal in high-res, 10 Hz daily. GNSS every epoch in high-res, **1 Hz daily**. | The owner's table: GPS 1 to 10 Hz daily, 10 to 20 high-res; accelerometer 10 Hz daily, 100 to 200 high-res. Raw 500 to 1000 Hz is the brief's target (section 5); the ISM330DHCX offers 833 and 1667 Hz (section 3). | [decision] |
| 7 | Daily thinning of CAN frames in a sequence group is decided **once per sequence number** (`seg_daily_keep_frame`). Implemented, small (about 60 lines of C). | TCAN-50 found per-ID thinning cuts epochs. | [verified: tests, mutants] |
| 8 | A reader never trusts the producer's markers: it detects sequence jumps in the data and reports them separately; the checker fails a non-thinned file with a jump and no marker and no `dropped=` note. | A silent loss is the worst case; same philosophy as the heartbeat-counter rule in `check_datalogger_log.py`. | [decision] |
| 9 | The calibration slot carries only `CalVersion`, `MountId`, the sensor configuration and an opaque `ParamsCrc`. | TCAN-48 defines the maths; this ticket only has to name which set was applied. | [decision] |

## 2. What is verified

* DataLogger host ctest: **5 of 5** (the old 4 and the new `logger_records`: **71 299 checks, 0 failures** including a 1 200-epoch flood at 20 Hz, a 70 000-sample raw IMU flood across the 16-bit counter wrap with 8 samples lost, an overflow marker of 42 dropped records, a line cut at every byte). CAN suites 3 of 3 (`test_trackcan`, `test_gpsimu`, `test_timesync`). `test_check_datalogger_log.py` **73 of 73** (the old 47 plus 26 new cases), `test_datalogger_pull.py` 17 of 17, `test_export_gpsimu_log.py` 17 of 17.
* Hand-computed expectations: the eight record payloads were packed independently with Python `struct.pack` and the same hex strings are in the C and the Python tests; UTC arithmetic by hand (for example 1 000 000 us before a PPS anchor with skew -99 990 ppb: 1765000009 s x 1e6 - 1e6 + floor(1e6 x -99 990 / 1e9) = 1765000008000099 us).
* Mutation check `scripts/mutation_check_logger_records.py`: **51 of 51 killed** (29 C, 22 Python; 35 before the ST change, 16 added for it: the 4000 dps range, quality bits, re-zero flag, untimed time, both sensitivity tables, decoder range rule, header model, gyro scale, unwrapping of an untimed sample, quality names, checker range and header length). The first run of the 35 had 4 survivors (a 16-bit tracker masked as 8-bit, shared TX/RX epoch state, a missing 16-bit wrap in the exporter's gap rule, an invalid latitude exported as a number); tests were added and the second run killed all.
* The GPS/IMU CAN suites and `scripts/mutation_check_gpsimu.py` were not changed.
* **Not verified (no hardware):** that the firmware can queue and write these records at these rates, the SD behaviour under this load, a real log, and the accuracy of any UTC time derived.

## 3. Rates and storage arithmetic [derived]

**Revised 2026-12-20 for the ISM330DHCX** (the owner replaced the ICM-42688-P on 2026-12-19). The sensor has no 1 kHz and no 500 Hz: the raw choices are **833 Hz (period 1 200 us, 47 998 mticks) and 1667 Hz (600 us, 23 999 mticks)** [doc: DS13012, TCAN-47 journal]. The first draft's 500 Hz and 1 kHz rows are replaced.

Line sizes with an 8-digit `t_ms` (a day of uptime): CAN line `19 + 2 x dlc` bytes; record line `21 + 2 x payload`: GNSS 97, processed IMU 81, raw IMU 65, time 65, health 53 (spec section 7). Existing channels at their DBC cycle times (without 0x5xx): 3 694 B/s high-res, 692 B/s daily (from `can/trackcan.dbc`). The processed stream is the raw rate divided by an integer, so it is 833 / 8 = **104.17 Hz** (not exactly 100; the owner's "divided 100 Hz on CAN" means this), 8 438 B/s; at the maximum 833 / 4 = 208.3 Hz or 1667 / 8 = 208.3 Hz, 16 875 B/s. Raw is 833.33 x 65 = 54 167 B/s or 1666.67 x 65 = 108 333 B/s.

| Case (high-res) | GNSS | Processed | Raw | Time+health | Existing | Total | Per hour | 8 GiB quota lasts | 600 s session | 30 MiB file full after |
|---|---|---|---|---|---|---|---|---|---|---|
| **A: 833 Hz raw, 10 Hz GNSS, 104 Hz processed (recommended)** | 970 | 8 438 | 54 167 | 118 | 3 694 | **67 386 B/s** (65.8 KiB/s) | 243 MB | **35.4 h** | 40.4 MB, 212 sessions | 467 s |
| A-max: 833 Hz raw, GNSS 20 Hz, processed 208 Hz | 1 940 | 16 875 | 54 167 | 118 | 3 694 | 76 794 B/s (75.0 KiB/s) | 276 MB | 31.1 h | 46.1 MB, 186 sessions | 410 s |
| B: 1667 Hz raw, 10 Hz GNSS, 104 Hz processed | 970 | 8 438 | 108 333 | 118 | 3 694 | **121 553 B/s** (118.7 KiB/s) | 438 MB | 19.6 h | 72.9 MB, 117 sessions | 259 s |
| C-max: 1667 Hz raw, GNSS 20 Hz, processed 208 Hz | 1 940 | 16 875 | 108 333 | 118 | 3 694 | 130 960 B/s (127.9 KiB/s) | 471 MB | 18.2 h | 78.6 MB, 109 sessions | 240 s |
| Daily, nominal | 97 | 810 | 0 | 118 | 692 | **1 717 B/s** | 6.2 MB | **4 GiB lasts 29 days** | | |

* A worst-case bus (4 000 frames/s x about 35 B = 140 000 B/s of CAN) on top: A 203.7 KB/s, B 257.9 KB/s. The bench sustained 208 KB/s once [verified, journal 17]; A is at that edge on the worst bus, B is above it.
* **SD write speed, from the earlier tickets [verified: journals 17, 19, 22]:** sustained 8 000 frames/s (about 208 KB/s of text) with no loss; single 8 KB writes take 100 to 200 ms in clusters; one stretch of about 5 s ran at only 60 to 80 KB/s and dropped 12 635 frames at 8 000 frames/s (queue 2 048). Card: SanDisk Extreme 128 GB.
* **Stall risk over a 5 s stall at 60 to 80 KB/s** (backlog = (inflow - card rate) x 5 s [derived]): A: 37 KB at 60 KB/s, none at 80 KB/s; A-max: 84 KB at 60, none at 80; **B: 308 KB at 60 and 208 KB at 80; C-max: 355 and 255 KB.** The existing buffering (32 KB of queue plus 16 KB of write buffer) is shared with the CAN stream and sized for 16-byte CAN records. A 200 ms write queues 13.5 KB in A and 24.3 KB in B.
* **Recommendation: log raw at 833 Hz (case A) and give the records their own queue of at least 64 KB (about 1 s of case A, 85 % of the 5 s worst stall at 60 KB/s)** [derived]. 1667 Hz would need a backlog of 200 to 350 KB to survive the measured stall, 4 to 7 times the existing buffering, and it doubles the storage; it is the only case that needs the binary side file (22 bytes + 2 framing = about 24 B per sample: 20 KB/s at 833 Hz, 40 KB/s at 1667 Hz, a third of the text). With 833 Hz the gyro Nyquist is 416 Hz, above the 50 to 100 Hz of vehicle dynamics; whether anything above that (engine or suspension vibration) matters is an owner question.
* The overflow marker (`log_dropped`) counts every record the queue drops, so even case B degrades visibly, not silently.
* The 4 GiB daily quota is a non-issue (29 days); the 8 GiB high-res quota holds 212 ten-minute sessions at 833 Hz.
* Rotation: 30 MiB or 600 s [repo `sd_logger.c`]; a 600 s session is 40 MB, so at 833 Hz a session is two files (a size rotation at 467 s) and at 1667 Hz three.

## 3a. What the ST IMU changed in the log format [2026-12-20]

| Item | Before (ICM-42688-P draft) | Now (ISM330DHCX) |
|---|---|---|
| Raw record flags | saturated, overflow, "time estimated" | saturated, overflow, **untimed** (no timestamp word yet; time written 0), **gyro settling** |
| Raw sample time | from the 16-bit FIFO stamp | **counted** by the TCAN-47 decoder (timestamp word + words since it x period - group delay), then placed on the producer clock; the record stores that `SampleUs` |
| Raw conversion | `fs / 32768` for accel and gyro | datasheet sensitivity per range: accel 61/122/244/488 ug/LSB, gyro 4.375 ... 70 mdps/LSB (**not** `fs/32768`: at +-2000 dps 70 vs 61 mdps, 15 % apart) |
| Header | ODR only | ODR (833/1667), **IMU model**, processed rate 104 |
| Calibration slot | 16 bytes: version, mount, flags, ranges, ODR, filter, group delay, CRC | **30 bytes**: adds **quality** (NONE/STORED/REZERO_IMU/REZERO_SPEED), **re-zero pending**, **applied gyro bias**, **re-zero time**, **exact period in mticks** |
| Ranges | any | accel 2/4/8/16 g; gyro 125 to 2000 dps; **4000 dps refused everywhere** (encoder, decoder, checker, exporter): the schema stops at +-3276.7 dps |

* Format version stays 2: nothing wrote a format-2 log yet (no firmware calls the code, no log exists), so the layouts were changed in place rather than renumbered. If a log is ever written with the first draft, it has the 24-byte header and is refused by length.
* `ParamsCrc` is now defined: the CRC-32 of `imucal_t` (`imucal_t.crc`) of the TCAN-48 calibration (PR #34, not in this branch; `ic_quality_t` numbers 0 to 3 are copied as `lr_cal_quality`).
* `gi_st_fifo_word` returns the sample time relative to the first timestamp word; the conversion `gi_st_mticks_to_us` + `gi_clk_est` is the producer's job (F2). `test_st_decoder_to_records` runs the real TCAN-47 decoder at 833 Hz and shows the record carries 3 500 000, 3 501 200, 3 502 400 us (hand arithmetic in the test).

## 4. Follow-ups (not done here)

| # | Item | Why not here |
|---|---|---|
| F1 | `sd_logger.c`: a second queue for records (about 40-byte entries, sized by the table above), formatting through `lr_format_line`, call `lr_can_tx_suppressed` and `seg_daily_keep_frame` / `seg_rec_keep` in `frame_wanted`, write header/calibration/time records after `start_file` | The task forbids changing the SD driver; it needs the hardware and TCAN-44's acquisition threads. |
| F2 | Producers: fill `lr_*` structs from `gi_tb_status`, the UBX parser and the FIFO reconstruction; call `lr_seq_observe` and `lr_drop_*` | Needs the acquisition firmware (TCAN-44, TCAN-47). |
| F3 | TCAN-52 `read_log` adapter to this format (mapping in the spec section 9.1) | On unmerged branch of PR #29; not edited from this worktree. |
| F4 | TCAN-42 `read_log` adapter (spec section 9.2) | PR #28, same. |
| F5 | `check_datalogger_log.py` does not check REC time ordering or gaps across a file boundary (a rotated pair); only per file | Small; do it with the first real log. |
| F6 | `datalogger_pull.py` needs no change (it copies files by name), only its `--check` runs the updated checker | |

## 5. Owner questions

1. **Raw IMU rate and where to keep it.** 500 Hz or 1 kHz in the high-res log? 1 kHz is 65 KB/s of the 77 to 87 KB/s total and is near the 60 to 80 KB/s card stall rate measured earlier. Is a 600 s session of raw data per press enough, and is a binary side file (a third of the bytes) wanted if the text log is too heavy?
2. **GNSS rate in the daily log.** The table says 1 to 10 Hz. I used 1 Hz (97 B/s). 10 Hz would add 0.9 KB/s (still 1.7 -> 2.6 KB/s, 4 GiB lasts 19 days). Which do you want for daily lap/route review?
3. **Processed IMU in the daily log at 10 Hz** (the table) is too coarse for any lap analysis; is "daily = overview only, use high-res for laps" the intent?
4. **The first log line of every file** is a header record. Do you want a human-readable `NOTE` with the schema version and clock state as well (for people who read the CSV with a text editor)?
5. **`fix_quality` for the track tool:** is dead-reckoning only (no GNSS fix) a usable position for lap timing? I mapped it to "not usable".
6. **CAN TX of the GPS/IMU block is not logged.** If you want it logged as well (to check what the Dash was given), it costs about 19 KB/s at the maximum rate; one boolean in `frame_wanted`.
7. **Time of the existing channels** (engine, ethanol, analog): they stay at whole-ms uptime with a 5 ms thread, tied to the producer clock only at 1 Hz. Is a few milliseconds enough for power/torque and lap analysis, or do they need hardware stamps (TCAN-47 question 1)?
8. **Retention.** The checker already refuses a log with a silent gap. After a gap or clock step the exporter marks the data but does not repair it; should the track tool refuse the whole run or only the affected lap (it currently invalidates the lap)?

## 6. Risks I could not remove

* The format is tested against my own encoder and an independent Python decoder (same hex vectors), but not against a real sensor: `[unverified]` the sensitivities are the datasheet's with +-2 % initial tolerance (not measured), that a group delay exists and is known for every ODR/filter setting (DS13012 does not publish one for this chain, so `GroupDelayUs` is 0 until the bench), that the sample offset inside a timestamp batch is as TCAN-47 assumes, and that the producer can fill `Incomplete` meaningfully for a UBX epoch.
* The exporter holds a whole log in memory (30 MB file about 400 000 lines); fine for a file, slow for a whole card.
* `t_ms` of record lines is the queuing time from another thread: lines may be out of order by a few ms like CAN lines (the checker tolerates 2 ms for CAN lines; it does not check REC order).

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
| 6 | Raw IMU is written only in high-res files. Processed IMU 100 Hz nominal in high-res, 10 Hz daily. GNSS every epoch in high-res, **1 Hz daily**. | The owner's table: GPS 1 to 10 Hz daily, 10 to 20 high-res; accelerometer 10 Hz daily, 100 to 200 high-res. Raw 500 to 1000 Hz is the brief's target (section 5), "retain raw data where practical". | [decision] |
| 7 | Daily thinning of CAN frames in a sequence group is decided **once per sequence number** (`seg_daily_keep_frame`). Implemented, small (about 60 lines of C). | TCAN-50 found per-ID thinning cuts epochs. | [verified: tests, mutants] |
| 8 | A reader never trusts the producer's markers: it detects sequence jumps in the data and reports them separately; the checker fails a non-thinned file with a jump and no marker and no `dropped=` note. | A silent loss is the worst case; same philosophy as the heartbeat-counter rule in `check_datalogger_log.py`. | [decision] |
| 9 | The calibration slot carries only `CalVersion`, `MountId`, the sensor configuration and an opaque `ParamsCrc`. | TCAN-48 defines the maths; this ticket only has to name which set was applied. | [decision] |

## 2. What is verified

* DataLogger host ctest: **5 of 5** (the old 4 and the new `logger_records`: **71 265 checks, 0 failures** including a 1 200-epoch flood at 20 Hz, a 70 000-sample raw IMU flood across the 16-bit counter wrap with 8 samples lost, an overflow marker of 42 dropped records, a line cut at every byte). CAN suites 3 of 3 (`test_trackcan`, `test_gpsimu`, `test_timesync`). `test_check_datalogger_log.py` **66 of 66** (the old 47 plus 19 new cases), `test_datalogger_pull.py` 17 of 17, `test_export_gpsimu_log.py` 13 of 13.
* Hand-computed expectations: the eight record payloads were packed independently with Python `struct.pack` and the same hex strings are in the C and the Python tests; UTC arithmetic by hand (for example 1 000 000 us before a PPS anchor with skew -99 990 ppb: 1765000009 s x 1e6 - 1e6 + floor(1e6 x -99 990 / 1e9) = 1765000008000099 us).
* Mutation check `scripts/mutation_check_logger_records.py`: **35 of 35 killed** (20 C, 15 Python). The first run had 4 survivors (a 16-bit tracker masked as 8-bit, shared TX/RX epoch state, a missing 16-bit wrap in the exporter's gap rule, an invalid latitude exported as a number); tests were added and the second run killed all.
* The GPS/IMU CAN suites and `scripts/mutation_check_gpsimu.py` were not changed.
* **Not verified (no hardware):** that the firmware can queue and write these records at these rates, the SD behaviour under this load, a real log, and the accuracy of any UTC time derived.

## 3. Rates and storage arithmetic [derived]

Line sizes with an 8-digit `t_ms` (a day of uptime): CAN line `19 + 2 x dlc` bytes; record line `21 + 2 x payload`: GNSS 97, processed IMU 81, raw IMU 65, time and health 65 and 53 (spec section 7). The existing channels at their DBC cycle times (without 0x5xx): 3 694 B/s high-res, 692 B/s daily (computed from `can/trackcan.dbc`; engine 50 Hz is 1 350 B/s).

| Case (high-res) | GNSS | Proc IMU | Raw IMU | Time+health | Existing | Total | Per hour | 8 GiB quota lasts | 600 s session |
|---|---|---|---|---|---|---|---|---|---|
| A nominal: 10 Hz, 100 Hz, raw 500 Hz | 970 | 8 100 | 32 500 | 118 | 3 694 | **45 382 B/s** (44.3 KiB/s) | 163 MB | 52.6 h | 27.2 MB, 315 sessions |
| B nominal with raw 1 kHz | 970 | 8 100 | 65 000 | 118 | 3 694 | **77 882 B/s** (76.1 KiB/s) | 280 MB | 30.6 h | 46.7 MB, 183 sessions |
| C maximum: 20 Hz, 200 Hz, raw 1 kHz | 1 940 | 16 200 | 65 000 | 118 | 3 694 | **86 952 B/s** (84.9 KiB/s) | 313 MB | 27.4 h | 52.2 MB, 164 sessions |
| D = C on a worst-case bus (4 000 frames/s x about 35 B = 140 000 B/s of CAN) | | | | | 140 000 | **223 258 B/s** | 804 MB | 10.7 h | 134 MB |
| Daily, nominal | 97 | 810 | 0 | 118 | 692 | **1 717 B/s** | 6.2 MB | **4 GiB lasts 29 days** | |

* Rotation: 30 MiB per file or 600 s. In case C a file is full after 362 s and a 600 s session is 2 files; case A rotates by age at 27 MB. [derived from `ROTATE_*` in `sd_logger.c`]
* **SD write speed, from the earlier tickets [verified: journals 17, 19, 22]:** the card sustained 8 000 frames/s (about 208 KB/s of text) with no loss; single 8 KB writes take 100 to 200 ms in clusters; one stretch of about 5 s ran at only 60 to 80 KB/s, which dropped 12 635 frames at 8 000 frames/s (queue 2 048 records). Card: SanDisk Extreme 128 GB.
* Against that: cases A, B and C (45 to 87 KB/s) are inside the sustained figure but case C touches the 60 to 80 KB/s stall rate. Over a 5 s stall at 60 to 80 KB/s, case A has no deficit (inflow below the stall rate), case C builds 35 to 135 KB of backlog [derived: (86.9 - 80 or 60) KB/s x 5 s]. The existing buffering (32 KB of queue plus 16 KB of write buffer) is shared with the CAN stream and sized for 16-byte CAN records, not for these; **a stall like that would overflow at the maximum rate, and the overflow marker (`log_dropped`) exists so it is counted, not silent.** Case D exceeds the sustained rate measured on the bench and is the corner that needs the real bus and real sensors.
* A 200 ms write at case C queues 17 KB of records. The TCAN-44 table estimated about 52 KB for the log path at 5 100 text lines/s; the record queue is additional [TCAN-44, derived there; here unverified].
* The 4 GiB daily quota is a non-issue (29 days); the 8 GiB high-res quota holds 164 to 315 ten-minute sessions.
* If the bench shows the card cannot keep up, in order of cost: raw IMU at 500 Hz (case A) instead of 1 kHz saves 32.5 KB/s; log raw IMU as a binary side file (22 bytes instead of 65 per sample, saves two thirds, but needs its own file family, quota and copy protocol); drop-on-overflow is already counted by the marker.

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

* The format is tested against my own encoder and an independent Python decoder (same hex vectors), but not against a real sensor: `[unverified]` that the sensor counts span the full scale symmetrically (the raw-to-g conversion), that a group delay value exists for every ODR/filter setting, and that the producer can fill `Incomplete` meaningfully for a UBX epoch.
* The exporter holds a whole log in memory (30 MB file about 400 000 lines); fine for a file, slow for a whole card.
* `t_ms` of record lines is the queuing time from another thread: lines may be out of order by a few ms like CAN lines (the checker tolerates 2 ms for CAN lines; it does not check REC order).

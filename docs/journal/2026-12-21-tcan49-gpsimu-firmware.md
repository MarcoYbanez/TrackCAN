# 2026-12-21: TCAN-49 DataLogger GPS/IMU firmware layer (host-tested logic, compiled port, bench plan)

Firmware layer for the Teensy 4.1 DataLogger: UBX parser for the NEO-M9N, ISM330DHCX driver logic, GPT2 capture of the PPS and of INT1, bounded rings. The logic is portable C behind small interfaces and is tested on the Mac. The Zephyr port compiles; **nothing in this page has run on hardware**.

Tags: **[doc]** read in a datasheet or manual I opened (local copy, not committed; page given). **[derived]** my arithmetic. **[unverified]** a guess, an allowance or something no document I read confirms. **[decision]** a choice the owner may change.
Sources: ST DS13012 Rev 7 and AN5398 Rev 4 (ISM330DHCX), u-blox UBX-21022436 R02 (M9 SPG 4.04 interface description) and UBX-19014285 R08 (NEO-M9N data sheet), NXP i.MX RT1060 RM Rev 3. Jira: the work is **TCAN-49** (GPSIMU-07, acquisition, buffering, processing on the Teensy); TCAN-40 and TCAN-41 are the user-facing GPS and IMU stories and were not used as the key.

## 1. What is where (`DataLogger_Node/src/gpsimu/`)

| File | Does | Hardware behind |
|---|---|---|
| `spsc_ring.{h,c}` | bounded single-producer single-consumer ring, newest item dropped when full, overflow counter | none |
| `gnss_ubx.{h,c}` | UBX frame scanner, checksum, frame and CFG-VALSET builders, NAV-PVT to `gi_gnss_epoch` | none |
| `gnss_pipe.{h,c}` | UART chunks to parser; TIM-TP and PPS edges into the TCAN-47 time base in time order; NAV-PVT epochs stamped on the producer clock | none |
| `imu_ism330.{h,c}` | start-up sequence, FIFO reader, WHO_AM_I check, on top of `gi_st_fifo_word` | `struct imu_bus` (read, write, delay) |
| `gpt_capture.{h,c}` | GPT2 set-up, capture ISR | a `struct gpt_regs *` (real base 0x401F0000 or a struct in memory) |
| `gpsimu_zephyr.c`, `gpsimu.h`, `gpsimu_spi_mode.h` | LPSPI3, LPUART8, GPIO, IRQ, one thread; the SPI mode macro | Zephyr, HAL |

Build: `-DDATALOGGER_GPSIMU=ON` (default OFF), `scripts/datalogger_build_flash.sh build gpsimu` (also prints one status line per second, `DATALOGGER_GPSIMU_BENCH`). The default build still compiles. The overlay now enables LPUART8, adds the IMU as device 1 on LPSPI3 (CS pin 37, `gpio2 19`) and the GNSS reset line (pin 22, `gpio1 24`).

## 2. Facts used, with sources

**ISM330DHCX** (register map DS13012 Table 19, p.39-41):
* WHO_AM_I (0Fh) = **0x6B**, "fixed at 6Bh" (9.11, p.48) [doc]. A different value stops the start-up before any register is written.
* SPI: read = bit 7 of the command set, address auto-increment on (CTRL3_C IF_INC, default 1) (5.1.2, p.21-22) [doc]. Timing is specified in mode 3 (Table 5, p.14).
* SPI procedure: `I2C_disable = 1` in CTRL4_C and `DEVICE_CONF = 1` in CTRL9_XL (p.37); CTRL9_XL resets to E0h, so the driver sets bit 1 and keeps the rest [doc]. The soft reset comes first because it clears both.
* Turn-on time 35 ms max (Table 3, p.13) [doc]; the driver waits that long before the first read. Gyro start-up up to 70 ms (AN5398 p.93) [doc]: samples in that time are not trustworthy, the driver does not mask them yet (`ISM_GYRO_STARTUP_MS` is defined, not used).
* Register values written, all derived from the bit tables: CTRL3_C 0x44 (BDU, IF_INC), CTRL4_C 0x04, CTRL9_XL 0xE2, FIFO_CTRL2 0x10 (ODRCHG_EN), FIFO_CTRL3 0x77 (833 Hz both), CTRL10_C 0x20 (timestamp), COUNTER_BDR_REG1 0x80 (data-ready pulsed, 75 us pulses, p.46), INT1_CTRL 0x01 (accelerometer data-ready), CTRL1_XL 0x74 (833 Hz, +-16 g), CTRL2_G 0x7C (833 Hz, +-2000 dps), FIFO_CTRL4 0x86 (timestamp every 8 events, continuous mode). FS_XL is **not** in range order: 00 = 2 g, 01 = 16 g, 10 = 4 g, 11 = 8 g (p.48).
* FIFO word = 7 bytes: tag plus 6 data bytes. Timestamp word: TIMESTAMP[7:0] in X_L up to [31:24] in Y_H (AN5398 Table 80, p.92) [doc] **(this closes the "timestamp byte order [unverified]" item of TCAN-47; the decoder was already little-endian)**. The Z bytes of that word carry the batch rates and are ignored.
* **Tag parity**: count the 1 bits of the whole tag byte; an even count means reliable (AN5398 9.2.9, p.90) [doc]. The driver drops a word that fails and counts it; the next timestamp word shows the gap as lost words.
* **Multi-word FIFO read wraps from 7Eh back to 78h** (AN5398 4.7.1, p.29) [doc]: one SPI transfer of up to 8 words (56 bytes). The datasheet text alone does not say this.
* INTERNAL_FREQ_FINE (63h) is read once and kept for `gi_st_mticks_to_us`.

**GNSS** (UBX-21022436): frame B5 62 class id len(U2) payload CK_A CK_B, Fletcher over class..payload (3.2, 3.4, p.45-46); NAV-PVT 92 bytes with the offsets of p.141-143; TIM-TP 16 bytes (p.163); CFG-VALSET version 0 = version, layers, 2 reserved, then key and value (p.89); key size from bits 30..28 (p.192). Keys used: CFG-UART1OUTPROT-NMEA 0x10740002, -UBX 0x10740001, CFG-RATE-MEAS 0x30210001, CFG-RATE-NAV 0x30210002, CFG-MSGOUT-UBX_NAV_PVT_UART1 0x20910007, **CFG-MSGOUT-UBX_TIM_TP_UART1 0x2091017e** (0x2091017f is UART2: I had it wrong from memory and the table caught it). UART1 defaults to 38400 baud (default table). Configuration goes to the RAM layer only, so it is re-sent at every start.

**GPT2** (RM chapter 52): base 401F_0000h; CR 00h, PR 04h, SR 08h (write 1 to clear), IR 0Ch, ICR1 1Ch, ICR2 20h, CNT 24h (p.3023). CR: EN bit 0, ENMOD 1, DBGEN 2, CLKSRC 8..6 (101b = the 24 MHz oscillator), FRR 9, EN_24M 10, SWR 15, IM1 17..16, IM2 19..18 (01b = rising). PR: PRESCALER 11..0 divides by value + 1, PRESCALER24M 15..12 (4 bits, 1 to 16) divides the oscillator by value + 1; **a first version wrote 23 into PRESCALER24M, which does not fit (verifier, TCAN-49 review); now PRESCALER = 23, PRESCALER24M = 0, from the NXP SDK header; that the two dividers act in series is [unverified], bench: PPS capture spacing must read 1 000 000 counts**. SR: IF1 bit 3, IF2 bit 4. IR: IF1IE bit 3, IF2IE bit 4 [doc]. Pads: GPIO_AD_B1_03 (pin 15) = GPT2_CAPTURE1 and GPIO_AD_B1_04 (pin 40) = GPT2_CAPTURE2, ALT8 (table 10-1, p.303). IOMUXC_GPR5 bits 23/24 stay 0 (pad source).
**[decision] Clock**: 24 MHz oscillator, prescaler 24, so CNT counts **microseconds** in a free-running 32-bit register: it is the schema's producer clock (wraps at 71.58 min), `gi_us_diff` and `gi_tb_on_edge` take captures unchanged, and the TCAN-44 doubt about the real IPG/PERCLK frequency does not matter. Cost: 1 us resolution (a finer 24 MHz count was possible); the capture is synchronised to the counter clock with up to one clock of uncertainty (p.3019-3020) [doc].

## 3. Behaviour and decisions

* **Ordering of PPS and TIM-TP.** A TIM-TP labels the NEXT pulse. The UART ISR and the capture ISR fill two rings; `gnss_pipe_service` merges them by their producer-clock stamps (capture first on a tie), each ring being time-ordered. Test: with the merge broken the labels go wrong.
* **NavTimeUs.** When the time base is Locked or Holdover and the receiver gave a fully resolved UTC time, the epoch's UTC time is mapped back to the local clock through the time base's estimator (`TimeAnchored` and `NavTimeValid` set); otherwise `NavTimeUs` is only the arrival time and both flags are 0. The UTC time comes in whole milliseconds (the epoch struct), so the mapping is quantised to 1 ms on top of the estimator's error.
* **Course.** Sent invalid below 0.5 m/s ground speed (`GNSS_COURSE_MIN_SPEED_MM_S`) **[unverified allowance]**.
* **Leap second** (second 60) is sent as UTC invalid; no Unix time exists for it.
* **FIFO overrun** (FIFO_STATUS2 OVR_IA or the latched flag): counted, decoder restarted (`gi_st_fifo_reset`, which drops the timestamp base: sample times after it are untimed until the next timestamp word and the item carries `IMU_ITEM_AFTER_OVERFLOW`).
* **A stalled SD never blocks a sensor read**: every hand-off is a ring; a full ring drops the newest item and counts it (`items_dropped`, ring `overflow`, `epochs_dropped`, `pps/imu_edge` ring counters). `spsc_overflow_take` gives the count since the last report for a log marker.
* **IMU ranges** default to +-16 g (0.488 mg/LSB fits the schema's 0.001 g) and +-2000 dps (the schema's stated upper bound); +-4000 dps is refused. **The owner has not decided the ranges**: they are parameters of `imu_config`.
* **SPI mode 3** for both devices on LPSPI3, set in one place (`gpsimu_spi_mode.h`, ORed into every `spi_dt_spec`). `main.c` used mode 0 for the ADC and now uses it. **Conflict in the repo**: the TCAN-47 journal says "SPI mode 0" for the IMU; DS13012 (p.14, p.21), TCAN-44 and the task say mode 3. Mode 3 was used. The MCP3204/3208 supports 0,0 and 1,1 (TCAN-44 cites DS21298E p.1) [doc, not re-read here].
* **TIM-TP rate.** The u-blox text recommends 1 Hz measurement and 1 Hz pulse for TIM-TP; TCAN-50 wants 10 Hz navigation. This layer asks for a 10 Hz measurement rate, NAV-PVT every solution and TIM-TP **every 10th solution**. Whether the receiver then labels the pulse correctly is the open question 7 of TCAN-47 and stays **[unverified]** until bench B2. If it does not, the fallback is the NAV-PVT time of the pulse's epoch.
* **GNSS reset**: RESET_N has an internal pull-up of 10 kOhm (data sheet), so the firmware drives it low for 100 ms and then lets go (input). The minimum low time and the time until the receiver accepts commands (500 ms used) are not in the text I read **[unverified]**.
* **Clock epoch tag** (changes every boot, schema section 5): one byte of the TRNG, else the low byte of the cycle counter **[unverified, 1 boot in 256 repeats]**.
* **Interrupt priority**: GPT2 at 0, like every other interrupt in the SoC file; the capture value is taken in hardware, only reading it waits (TCAN-44).

## 4. Tests (host, `cmake -S DataLogger_Node/tests -B build/datalogger_tests`)

`test_gnss_ubx` (hand checksums 98 C1 for the ACK-ACK of CFG-VALSET and 20 B7 for a NMEA-off VALSET, confirmed by a separate Python Fletcher sum; garbage, `B5 B5 62`, false header hiding a real frame, over-long header, 96/97-byte payloads, 100 000 bytes of noise with bounded memory, every two-way split of a frame; NAV-PVT with Unix times from `date -u`, negative nano, leap second, rounding at the ties, saturation, no fix, 2D, wrong length), `test_imu_ism330` (simulated chip: register values and write order, every range encoding, wrong identity writes nothing, bus error, ignored write caught by the read-back, hand-built FIFO words with parity, lost words, parity error, overflow, 8+3 word bursts with the 7Eh to 78h wrap, a full output ring), `test_capture_pipe` (ring wrap across 2^32, GPT register values 0x50747 / 0x17 / 0x18, channel mix-up, merge order, NavTimeUs within 2 us of the hand value 14 100 000). All with ASan and UBSan.
`scripts/mutation_check_gpsimu_fw.py` breaks the code in one known way per run (checksum sum, length byte order, FS encoding, WHO_AM_I, parity, ICR index, prescaler, merge order, ...) and requires the tests to fail; result: 78 of 78 mutations killed (the 78th, 23 put in the wrong prescaler field, was added after the independent review found that bug) (a first run found 2 survivors, the overrun flag bit and the decoder restart after a failed FIFO read, and a hang that now counts as a failure through a timeout).
The Zephyr build compiles with and without `DATALOGGER_GPSIMU` (`teensy41`, arm-none-eabi-gcc from `/opt/homebrew`).

## 5. Not done

* Nothing takes items out of the rings for the SD log yet: `gpsimu_pop_epoch`/`gpsimu_pop_imu_item` are the interface for the TCAN-51 record writer, and `lr_*` records are not written.
* The 0x5xx CAN frames are not sent (needs a CAN transmit timestamp, TCAN-47 open question).
* INT1 capture values are counted and discarded. Mapping the sensor's FIFO clock to the host clock (`gi_clk_est` fed with INT1 captures, TCAN-47 B9) needs a decision on how edges are matched to FIFO words; the measurement time of a sample is therefore only `sensor mticks`, not yet the producer clock.
* Calibration (TCAN-48), the gyro start-up mask, runtime ODR changes.

## 6. Bench steps (all needed, none done)

1. Power only the Teensy with the modules on 3.3 V (never 12 V). Flash `build gpsimu`. The status line must show `imu_init=0` (IMU_OK) and a non-zero `fine`; `-3` is a read-back mismatch, `-2` a wrong WHO_AM_I, `-1` a bus error. If nothing appears, scope CS (pin 37), SCK (27) and MISO (39) during start-up; SPI is 2 MHz.
2. Check SPI mode 3 on the scope (SCK idles high) and that the ADC channels still read (mode change in `main.c`).
3. GNSS: `gnss cfg=1` (an ACK arrived), `pvt` counting at 10 per second, `tp` at 1 per second, no `badck`. No ACK: check TX through the 1 k resistor and the baud rate.
4. PPS: `pps` counting once per second; scope pin 40 against it. After two labelled edges `ts=1` (Locked). If `incons` rises the TIM-TP label is wrong: bench B2 (TIM-TP arrival time at 10 Hz).
5. IMU INT1: `imu_int` should count 833 per second (+-ODR error). Scope pin 15: pulses 75 us wide.
6. FIFO: `words` rises at about 1770 per second (833 x 2 + about 104 timestamp words), `ovf` and `parity` stay 0, `drop` 0 while the bench build drains the rings.
7. Timestamp: record 60 s of the FIFO timestamp word against INT1 captures to get the real ODR error (with and without INTERNAL_FREQ_FINE); this is TCAN-47 B9 and decides `max_ppm`.
8. Stall test: stop draining the rings for 2 s; the counters rise, the sensor thread keeps running, no FIFO overflow.
9. Measure the longest interrupt-off section against the 1.2 ms spacing of INT1 captures (a second capture before the first is read is lost without any flag).

# 2026-12-17 TCAN-44: Teensy 4.1 resource and pin assessment for the GNSS and IMU modules

Epic TCAN-39, brief sections 3 and 4 (GPSIMU-01 and 02). Built on the unmerged TCAN-43 reference library (PR #30): every file under
`assets/documentation/` is cited by its name there; the i.MX RT1062 reference manual (RM) is the LOCAL-ONLY copy indexed in
`docs/hardware/reference-index.md` (`assets/documentation/local/pjrc-imxrt1060-reference-manual-rev3-annotated.pdf`, SHA-256
`83f00978...7028440`, re-checked this session). "PDF p." means the page of the PDF file, not the printed number.

**Tags.** [verified] = read in a primary source this session (file and page, or file and line). [doc] = a vendor or index statement I
did not re-read at its origin. [derived] = my arithmetic or inference from [verified] inputs (shown). [unverified] = not
checked, or needs the bench. "MISSING" = the references do not say; no guess is made.

**Scope limits.** No PCB or firmware file was edited. Rev B (`TrackCAN-datalogger-revb/PCB/Datalogger_RevB`, uncommitted) was copied
for reading only. **A pre-order audit of Rev B is NOT done: nothing here treats Rev B as verified.** TCAN-47 (time sync) is done
elsewhere; this note only says which pins and timer it would need.

---

## 1. One-page summary

1. **Everything fits on the Teensy 4.1 with no MCU change.** Free, non-conflicting resources exist for a GNSS UART (LPUART8), a
   hardware PPS timestamp (GPT2 input capture), the IMU data-ready timestamp (same GPT2 counter) and the IMU bus (shared LPSPI3).
   Every *new* pin in the map below (UART 20/21, PPS 40, INT1 15, IMU CS 37, GNSS reset 22) is unconnected on the Rev B socket [verified: `design.py` pin table]; the SPI pins 26/27/39 are the existing MCP3208 nets, so the Rev B change is
   additive: **no existing net has to move.** [derived]
2. **GNSS UART: 460800 baud recommended, 115200 is enough.** At 25 Hz, UBX-NAV-PVT + EOE + 1 Hz extras is 3,370 B/s = 29 % of
   115200 baud, 7 % of 460800 (arithmetic in 4.1). The receiver's default 38400 baud and NMEA output are not enough. [derived]
3. **PPS timestamp: hardware capture on GPT2, not QTMR PWM capture.** This corrects a TCAN-43 finding: in the Zephyr tree the
   builds against (4.4.99), the QTMR PWM-capture driver is not instantiated for RT10xx at all, and it measures a period, not a
   time of arrival (4.2). GPT2 has two 32-bit capture channels on two free Teensy pins (15 and 40). Zephyr has no capture API for
   it, so small custom register code is needed. A GPIO interrupt plus a counter read is the fallback and still meets
   "sub-millisecond" on paper (4.2). [verified/derived]
4. **IMU bus: share LPSPI3 with the MCP3208 (SPI mode 0 for both, separate chip select).** The only other LPSPI whose pins reach
   the socket (LPSPI4, pins 10-13) is taken by Rev B's lamp inputs. Bus load is about 1.6 % (IMU at 1 kHz) plus 1.9 % (ADC at
   8 channels x 100 Hz); the worst wait one device imposes on the other is one 24 us ADC conversion (4.3). [derived]
5. **Power: take both modules from the +5 V rail, not from the Teensy 3V3 pin.** The 3V3 net is also the MCP3208's VREF
   [verified: `design.py` U2 pins 15 and 16 = +3V3], so GNSS current steps would modulate the ADC reference. PJRC gives the pin 250 mA
   [verified]. Modules are never on 12 V.
6. **Three hazards need an owner action before first power-up:** the IMU board's JP1/JP2 jumpers (wrong position can overstress
   the chip, 6.2), the GPS board's 3V3 pin (must not be tied to a second 3.3 V source), and the IMU's default open-drain INT output
   (needs a pull-up or a register change, 5.2).
7. **Blockers:** IMU board outline does not exist in any document (owner must measure); Rev B pre-order audit is not done; the
   firmware scaffold in `DataLogger_Node` uses two Rev B lamp pins (7 and 6) and must be cleaned before it runs on Rev B.

### 1.1 Proposed pin map (Teensy pin to function to module pin)

Teensy pin numbers are the PJRC silkscreen/socket numbers. "Pad" is the i.MX RT1062 pad from the Zephyr board doc table
(`zephyr-4.4.99/boards-pjrc-teensy4-doc-index.rst`) [verified]. Zephyr names come from
`boards-pjrc-teensy4-teensy4-pinctrl.dtsi` and, where that file has no group, the SoC pinctrl list
`modules/hal/nxp/dts/nxp/nxp_imx/rt/mimxrt1062dvj6b-pinctrl.dtsi` of the same tree [verified]. PJRC labels are the Arduino names on the
pinout card (`pjrc-teensy41-pinout-card-front-rev4.pdf`), which differ from Zephyr's (card "RX5/TX5" = LPUART8, "SPI1" = LPSPI3).

| Teensy pin | Pad | Zephyr node / pinctrl | PJRC card label | Function | Module pin | Free on Rev B? |
|---|---|---|---|---|---|---|
| **21** | AD_B1_11 | `lpuart8` rx, `pinmux_lpuart8` | RX5 | GNSS to Teensy (UART RX) | GPS-17285 J1 pin 6 TXO/SDO | yes |
| **20** | AD_B1_10 | `lpuart8` tx, `pinmux_lpuart8` | TX5 | Teensy to GNSS (UART TX) | GPS-17285 J1 pin 5 RXI/SDI | yes |
| **40** | AD_B1_04 | `iomuxc_gpio_ad_b1_04_gpt2_capture2` (no board group: custom pinctrl) | A16 | GNSS PPS, hardware capture | GPS-17285 JP15 pin 4 PPS | yes |
| **22** | AD_B1_08 | GPIO1_24 (the board's FlexCAN1 TX pin; overlay disables flexcan1) | A8 / CTX1 | GNSS reset, optional, drive low only | GPS-17285 JP15 pin 3 !RESET | yes |
| **27** | AD_B1_15 | `lpspi3` sck, `pinmux_lpspi3` | SCK1 | IMU SCLK (shared with MCP3208) | EV_ICM-42688-P CN1 pin 16 | already used (MCP3208) |
| **26** | AD_B1_14 | `lpspi3` sdo, `pinmux_lpspi3` | MOSI1 | IMU SDI (shared) | CN1 pin 18 | already used |
| **39** | AD_B1_13 | `lpspi3` sdi, `pinmux_lpspi3` | MISO1 | IMU SDO (shared) | CN1 pin 20 | already used |
| **37** | B1_03 | GPIO2_19, a `cs-gpios` entry (index 1) | CS | IMU chip select | CN1 pin 4 AP_CS | yes |
| **15** | AD_B1_03 | `iomuxc_gpio_ad_b1_03_gpt2_capture1` (custom pinctrl) | A1 / RX3 | IMU INT1 (data ready), hardware capture | CN1 pin 3 INT1 | yes |
| not connected | | | | IMU INT2/FSYNC | CN1 pins 5 and 6 | leave open (the owner's rule: PPS goes only to the DataLogger; FSYNC from PPS is not wanted) |
| not connected | | | | GPS SAFEBOOT, INT (EXTINT), SDA/SCL, CS/SCK | JP15 pins 2 and 1, J1 pins 4 and 7, J5 | leave open; keep the SPI solder jumper open |
| power | | | | GNSS supply | GPS-17285 J1 pin 2 "5V" from the +5V net; J1 pin 3 "3V3" **left open** | |
| power | | | | IMU supply | CN1 pin 19 VIN from the +5V net (see 6.1) | |
| ground | | | | both | GPS J1 pin 1 (and J5 pin 1); CN1 pins 11 and 13 | |

Rev B pins already used (so excluded): 0/1 console (LPUART6), 2-12 and 24 lamp inputs OPT1-12, 26/27/38/39 MCP3208 on
LPSPI3, 30/31 CAN (FlexCAN3), 13 is unconnected on Rev B (socket pad 14) and drives the Teensy's on-board LED, which the SD logger uses [verified, section 2]. **Free on the Rev B
socket:** 14-23, 25, 28, 29, 32-37, 40, 41.

**Alternatives** (each is also free on Rev B):
- GNSS UART: LPUART3 pins 16 (RX) / 17 (TX); LPUART7 pins 28 (RX) / 29 (TX); LPUART5 pins 34 (RX) / 35 (TX). Avoid LPUART2 (14/15): pin 15 is the
  GPT2 capture 1 pin. LPUART1 (24/25) and LPUART4 (7/8) are taken by Rev B lamps.
- PPS and IMU INT1 may be swapped between pins 40 and 15 (the two GPT2 capture pins). With a GPIO-interrupt fallback, any free pin works.
- IMU chip select: any free GPIO (14, 16-19, 22, 23, 25, 28, 29, 32-36, 41). Pins 36 and 37 sit next to the SPI1 pins 38/39 on the socket.
- Reserve pins 32 and 33 as scope debug outputs for the benchmark (section 8) (free, GPIO2_12 and GPIO4_7).

**Where Rev B must change** (all additive; the Rev B netlist is unverified, so this is a request, not a fixed design):
1. Add the GNSS header(s): GPS-17285 has two unconnected-by-default pad rows 34.29 mm apart [verified: Eagle `.brd`, section 7]; the
   signals above need J1 pins 1, 2, 5, 6 (top row) and JP15 pins 3, 4 (bottom row) plus a ground. A 1x7 and a 1x4 female header, or a
   short flex/wire, is the owner's mechanical choice.
2. Add a 2x10 (20 pin) female socket for the IMU board's right-angle male CN1, or the signals pins 3, 4, 11, 13, 16, 18, 19, 20.
3. Add a 10 k pull-up from IMU INT1 to +3V3 (or accept configuring INT1 push-pull, 5.2).
4. Add test points for PPS (pin 40), IMU INT1 (pin 15), the two module supply pins, and the two debug pins 32/33.
5. Update the 3V3 and 5 V current figures in `reports/audit.txt` (it only counts the Teensy, ADC, CAN chip and 12 lamp LEDs).
6. Optional: footprint for series resistors (100-330 ohm) on the IMU signal branches, to limit current if the jumper hazard in 6.2 is hit.

---

## 2. Blockers and owner questions

**Blockers (nothing downstream can be finished without these):**
- B1. **IMU board outline is MISSING from every document** (TCAN-43 index: AN-000488 has an unscaled picture only). Owner must measure outline,
  holes H1-H4 and CN1 position and height with calipers, or ask TDK sales. The header is right-angle (my inference: the board stands edge-on in
  a straight socket; unconfirmed).
- B2. **Rev B pre-order audit not done** and the Rev B files are uncommitted. This map is valid only against the Rev B pin table read here.
- B3. **Firmware scaffold conflicts with Rev B** (section 3, item F): `boards/teensy41.overlay` and `src/main.c` use Teensy pin 7 as an
  output and pin 6 as an input; those are Rev B lamp inputs OPT6 and OPT5.

**Owner questions:**
- Q1. Is the GNSS target 10 Hz or up to 25 Hz? (Changes the UART choice only slightly: 460800 baud covers both.)
- Q2. Power from +5 V (my recommendation) or the Teensy 3V3 pin? If 3V3, the GPS-17285 would be fed on its 3V3 pin and the IMU board's
  3.0 V LDO headroom is unknown (6.1).
- Q3. What are the IMU board's JP1 and JP2 positions as shipped? Verify with a meter before power; both must be on pins 1-2 (VDD = 3.0 V,
  VDDIO = VDD) (6.2).
- Q4. Is a Rev B change for the lamp pins acceptable if a separate IMU bus is wanted? (Not recommended: sharing LPSPI3 works, 4.3.)
- Q5. Should GNSS RESET (pin 22) be wired, or left out to save a pin and a header position?
- Q6. Which silicon revision is the Teensy (before or after July 2021; the TCAN-43 index row for the pinout card says MIMXRT1062DVJ6B after July 2021 [doc: index]; the Zephyr board doc says DVJ6A [verified: `boards-pjrc-teensy4-doc-index.rst`])? It
  selects errata rev A or B (`nxp-imxrt1060-errata-rev-A-rev13.pdf` / `-rev-B-rev11.pdf`).
- Q7. Are vendor PDFs in the public repo acceptable (TCAN-43 question, repeated because it blocks this PR's sources)?
- Q8. Coordination with TCAN-47: GPT2 and its two capture pins are claimed here for PPS and IMU INT1. **Real conflict:** the SoC `gpt2` node has no `status` property, so it is enabled by default; as soon as anyone sets `CONFIG_COUNTER=y` (for example TCAN-47), `counter_mcux_gpt` claims GPT2 and IRQ 101. Recommend `&gpt2 { status = "disabled"; };` in the overlay once the custom capture code exists, and that TCAN-47 uses the same captured counter (one 32-bit counter wraps in 28.6 s at 150 MHz, 57.3 s at 75 MHz, 179 s at 24 MHz [derived: 2^32 / f]) rather than its own timer.

---

## 3. Inventory: confirmed versus assumed

| Item | Status | Evidence |
|---|---|---|
| Zephyr 4.4.99 (`VERSION` 4.4.99, git ae3a7de3e4f), board `teensy41`, newlib libc | [verified] | `/opt/toolchains/zephyr_support/zephyr/VERSION`; `DataLogger_Node/prj.conf` |
| Console = LPUART6, 115200, Teensy pins 0 (RX) / 1 (TX) | [verified] | `boards/teensy41.overlay` (`zephyr,console = &lpuart6`); `teensy40.dts` line 74-77 (`current-speed = <115200>`); pin table in `boards-pjrc-teensy4-doc-index.rst` |
| CAN = FlexCAN3, pins 31 (TX) / 30 (RX), classic CAN 500 kbit/s, external MCP2562FD transceiver; FlexCAN1 disabled to free pins 22/23 | [verified] | overlay; pin table; `design.py` U3 |
| MCP3208 on LPSPI3 = Teensy "SPI1": SCK 27, MOSI 26, MISO 39, CS 38 (software CS `cs-gpios = <&gpio1 28>`, pad AD_B1_12 = pin 38), SPI mode 0, 8-bit, MSB first, 1 MHz | [verified] | overlay (`&lpspi3`, `spi-max-frequency = <1000000>`); `main.c` line 29 (`SPI_WORD_SET(8) \| SPI_OP_MODE_MASTER \| SPI_TRANSFER_MSB`, no CPOL/CPHA flags); pin table |
| MCP3208 acquisition in firmware | **scaffold only**: `main.c` reads 3 channels every 900 ms and prints them; no production ADC sampling code exists | `main.c` lines 172-195 [verified]. Brief calls it "bench-tested": the bench test is this scaffold. |
| SD card = USDHC1 (SDIO, pads SD_B0_xx, board disk "SD"), FAT, own thread prio 10, 16 KB write buffer, 2048-record queue of 16-byte CAN records | [verified] | `teensy41.dts` (`&usdhc1`); `pinmux_usdhc1` in pinctrl; `sd_logger.c` lines 34-37, 99, 117, `struct rec` |
| SD logging proven at >= 8,000 CAN frames/s, 0 lost (bench, loopback); CSV text lines about 25 bytes | [verified: journal] | `docs/journal/2026-11-22-tcan17-sd-logger-bench-results.md` "Throughput" (a journal result, not re-run) |
| CAN thread prio 7, 5 ms period, 2 KB stack; CAN RX via `can_add_rx_filter_msgq` accept-all | [verified] | `can/datalogger.c` lines 24-26, 144 |
| Status LED = Teensy LED pin 13 (alias `led0`, GPIO2_3) | [verified] | `sd_logger.c` line 97; pin table |
| USB = `usb1` device (CDC-ACM console and log copy, bootloader request); no header pins | [verified] | overlay `&zephyr_udc0`; `teensy40.dts` line 70-72; `prj.conf` |
| Bootloader button: the Teensy's own Program pad and MKL02 chip, no host pins | [verified] | `pjrc-teensy41-schematic.png` (MKL02ZA32VFG4, "Prog" pad) |
| Scaffold test GPIOs: `out-pin` = gpio2 17 = **pin 7**, `in-pin` = gpio2 10 = **pin 6** | [verified] | overlay `user {}`; pin table (B1_01 = GPIO2_17, B0_10 = GPIO2_10) |
| Lamp inputs on Rev B (new): OPT1-OPT11 = pins 2-12, OPT12 = pin 24 | [verified] | Rev B `tools/design.py` (`OPT_PINS` = socket pads 28-38, 40) mapped through the symbol in `lib/Teensy41.kicad_sym` (pad 28 = pin 2 ... pad 38 = pin 12, pad 40 = pin 24) |
| Rev B other Teensy pads: 18 = MISO (pin 39), 19 = CS_ADC (pin 38), 42 = MOSI (pin 26), 43 = SCK (pin 27), 46/47 = CAN RX/TX (pins 30/31), 26/27 = console RX/TX (pins 0/1); VIN pad 1 = +5V, 3V3 pad 3 = +3V3; pad 39 (3V3_B) unused | [verified] | `design.py` lines 85-92; `Teensy41.kicad_sym` |
| Rev B MCP3208 channels 1-8 all wired; VDD and VREF both on +3V3 (pins 15, 16) | [verified] | `design.py` U2 |
| Rev B socket footprint is the two outer 1x24 rows only (`Teensy_4.1_Sockets_2x24`), so the bottom pads 42-54 are not reachable | [verified] | `design.py` line 31 |
| Rev A (`PCB/Datalogger`) uses the same six functions, no lamps | [doc] | Rev B `docs/design-notes.md` section 3 says "unchanged from v1"; Rev A `Datalogger.kicad_sch` net labels (MISO, MOSI, SCK, CS_ADC, CAN_RX, CAN_TX, CON_RX, CON_TX, AIN1-4) read. I did not re-parse Rev A pad numbers. |
| 12 V rail never goes to a module | owner rule | TCAN-39 comment 10054 |
| Rev B audit status | **not audited** | task statement |

**Firmware items that conflict with the new work (not edited, per instructions):**
- F. `overlay user{}` nodes and `main.c` lines 20-21, 142-182 drive pin 7 as an output (Rev B OPT6) and read pin 6 (OPT5). Remove before running on Rev B.
- G. The logger record (`struct rec`: `t_ms` uint32, id, dlc, `data[8]`) is CAN-shaped and has 1 ms time resolution: a 1 kHz IMU stream or a
  microsecond PPS time does not fit it. New record types are needed (TCAN-47/-48 territory). [derived]
- H. `prj.conf` has no `CONFIG_UART_ASYNC_API`, `CONFIG_DMA`, `CONFIG_COUNTER`, `CONFIG_PWM`: the DMA UART path and any timer are not enabled yet.
- I. Existing eDMA use: none (no `dmas` in the overlay, no DMA config) [derived from I-H]; the SD card uses USDHC1's own ADMA option
  (`imx_usdhc.c`, `CONFIG_IMX_USDHC_DMA_SUPPORT`, not set in `prj.conf`), not eDMA [verified: source].

---

## 4. Resource analysis

### 4.1 GNSS UART and rate

- Receiver: NEO-M9N-00B, one UART, baud 4800 to 921600, Tx accuracy -1/+1 %, Rx tolerance -2.5/+2.5 % [verified: `ublox-neo-m9n-00b-datasheet-UBX-19014285-R08.pdf` p.12, section 5.1]. Default UART: 38400 baud, 8N1, NMEA GGA/GLL/GSA/GSV/RMC/VTG/TXT output (no UBX) [verified: same file, Table 19, p.15]; the datasheet warns the baud rate must suit the navigation rate (p.15).
- Max navigation update rate: PVT 25 Hz for every constellation combination listed [verified: same file p.4]. Measurement period minimum 25 ms in CFG-RATE-MEAS, default 1000 ms, baud default 38400 [verified: `ublox-m9-spg-4.04-interface-description-UBX-21022436-R02.pdf` p.223 and p.254]. (Firmware shipped: SPG 4.04 per the datasheet; confirm with UBX-MON-VER [doc, index].)
- Zephyr: `lpuart8` pins 20/21, clock "PLL3 80 M" per the code comment at `CLOCK_SetMux(kCLOCK_UartMux, 0)` in `soc/nxp/imxrt/imxrt10xx/soc.c`; the UART divider line was not read [doc: code comment]; async API needs `CONFIG_UART_ASYNC_API` and the node having `dmas`, which every `lpuart` node has in `nxp_rt10xx.dtsi` (lpuart8: `<&edma0 15 72>, <&edma0 16 73>`; DMA sources 72/73 = LPUART8 TX/RX in RM p.53) [verified]. `edma0` is enabled by `teensy40.dts` [verified].
- Baud accuracy: with an 80 MHz source, 460800 and 921600 are not exact divisions of 80 MHz (80e6 / 460800 = 173.6; /921600 = 86.8). The LPUART has a configurable oversampling ratio, so the achievable error is small, but **check the resulting baud error on the scope against the receiver's +-1 % Tx limit** [unverified]. 115200 has the same caveat (80e6 / 115200 = 694.4).

**Byte rate (UBX framing = 2 sync + class + id + 2 length + payload + 2 checksum = payload + 8 bytes).** Payload lengths are the "structure" lines of the interface description: NAV-PVT 92 (p.141), TIM-TP 16 (p.163), NAV-STATUS 16 (p.149), NAV-EOE 4 (p.137), NAV-DOP 18, NAV-TIMEUTC 20 (p.155), NAV-SAT 8 + 12 per satellite (`UBX-21022436-R02.pdf`) [verified].

| Message | Payload | On the wire | Rate | B/s |
|---|---|---|---|---|
| NAV-PVT | 92 | 100 | 25 Hz | 2,500 |
| NAV-EOE (marks end of epoch) | 4 | 12 | 25 Hz | 300 |
| TIM-TP (time of the next pulse, with qErr) | 16 | 24 | 1 Hz | 24 |
| NAV-STATUS | 16 | 24 | 1 Hz | 24 |
| NAV-DOP | 18 | 26 | 1 Hz | 26 |
| NAV-SAT, n = 40 | 8 + 480 = 488 | 496 | 1 Hz | 496 |
| **Total (all above)** | | | | **3,370** |
| Minimum useful set (PVT only, 25 Hz) | | | | 2,500 |

At 10 bits per byte (8N1) the full set is 33,700 bit/s:

| Baud | Capacity (B/s) | Load, full set | Load, PVT only | Time for one 100-byte PVT on the wire |
|---|---|---|---|---|
| 38400 (default) | 3,840 | **87.8 %** | 65.1 % | 26.0 ms |
| 115200 | 11,520 | 29.3 % | 21.7 % | 8.68 ms |
| 460800 | 46,080 | 7.3 % | 5.4 % | 2.17 ms |
| 921600 (receiver maximum) | 92,160 | 3.7 % | 2.7 % | 1.09 ms |

[derived: 33,700 / 38,400 etc.; time = 100 x 10 / baud.] The default NMEA messages must be turned off (they use the same link). **Recommendation:** 460800 baud, UBX only, async DMA reception with an idle-line or timeout flush. The wire time matters because the PVT frame is only complete 1-9 ms after the epoch; a PVT timestamp taken at the last byte is late by that amount and must be corrected with the TIM-TP / PPS pairing (the time-sync ticket).

Zephyr's interrupt-driven alternative: 3,370 interrupts per second (one per byte) if the FIFO is not used; the LPUART FIFO depth is read from the PARAM register and is MISSING from what I read (RM p.2938 shows only the encoding of the field) [unverified], so size the DMA path rather than rely on the FIFO.

### 4.2 PPS hardware timestamp

**TCAN-43's statement "PWM-capture on QTMR exists" is true of the driver source, but it does not work as shipped on teensy41 and does not give a timestamp.** Findings from `/opt/toolchains/zephyr_support/zephyr` (4.4.99):

1. `nxp,qtmr-pwm` nodes (the PWM driver with capture) are defined only in `dts/arm/nxp/imxrt/nxp_rt11xx.dtsi` (lines 159-183). The RT10xx file `nxp_rt10xx.dtsi` declares `qtmr1..qtmr4` as `nxp,imx-qtmr` (the counter driver). On Teensy 4.1 no PWM-capture instance exists until an overlay adds one. [verified]
2. The clock rate for `IMX_CCM_QTMR_CLK` is compiled only under `CONFIG_COUNTER_MCUX_QTMR` (`drivers/clock_control/clock_control_mcux_ccm.c`, case `IMX_CCM_QTMR_CLK`: `*rate = CLOCK_GetIpgFreq()`), and the PWM driver asks the clock controller for its rate. [verified]
3. `mcux_qtmr_configure_capture` calls `QTMR_SetupInputCapture(..., reloadOnCapture = true, rising edge)` and the ISR returns **period ticks** (or a pulse width) via a callback; it does not expose the counter value at the edge, so the absolute arrival time (the phase of PPS against the local clock) is not delivered. The counter is 16 bits wide, extended in software with an overflow counter (`mcux_qtmr_calc_ticks`, `overflows * 0xFFFF`), so a 1 s period at the QTMR clock needs the extension and the 16-bit prescaler. [verified: `drivers/pwm/pwm_mcux_qtmr.c` lines 154-210, 260-330]
4. `counter_mcux_gpt.c` (the `imx-gpt` counter) and `counter_mcux_qtmr.c` expose no capture. [verified: TCAN-43 index; `counter_mcux_gpt.c` has only get_value/set_top_value in its ops table, lines 65-270]

**Hardware options (pins from the SoC pinctrl list, mapped to Teensy pins by the Zephyr pin table):**

| Option | Teensy pins | Counter | Zephyr support | Free on Rev B |
|---|---|---|---|---|
| **GPT2 input capture 1 / 2** | 15 (AD_B1_03) / 40 (AD_B1_04) | one 32-bit counter, selectable clock (IPG, 24 MHz oscillator, external), two capture registers (RM p.3017; pinctrl `gpt2_capture1/2`) | none: custom HAL/register code, plus a pinctrl group not in the board file | yes (both) |
| QTMR3 channel input capture | 19 (ch0), 18 (ch1), 14 (ch2), 15 (ch3) | 16-bit counters, separate per channel (RM) | PWM-capture driver not instantiated on RT10xx; returns period only | yes |
| QTMR1/2/4 | 10, 12, 11 (QTMR1 ch0-2), 13 (QTMR2 ch0), 6 (QTMR4 ch1), 9 (QTMR4 ch2) | 16-bit | same | **no** (lamps OPT and the LED) |
| GPIO interrupt + counter read | any free pin; Zephyr `gpio` API works | the ARM core cycle counter or any running timer | full (`gpio_mcux_igpio.c`) | yes |

GPT2 input routing: IOMUXC_GPR5 bits 23 and 24 select the capture source; value 0 = the pad (`GPT2_CAPTURE1` / `GPT2_CAPTURE2`), value 1 = an ENET 1588 event (RM p.340) [verified]. Leave both at 0.
GPT1 is the Zephyr hardware-timer node (`gpt_hw_timer`, disabled by default; the Teensy build uses `CONFIG_SYS_CLOCK_HW_CYCLES_PER_SEC=600000000`, i.e. the core timer, in `teensy41_defconfig`) [verified]. The `gpt2` node is a plain counter node and has no `status = "disabled"` in the SoC file, but `CONFIG_COUNTER` is not set in `prj.conf`, so nothing claims it today [derived]. Claiming GPT2 also means owning IRQ 101 (`gpt2` interrupt in the dtsi, priority 0).

**Timing jitter sources, derived, not measured:**

| Source | GPT2 hardware capture | GPIO interrupt + counter read |
|---|---|---|
| Receiver time-pulse accuracy | RMS 30 ns, 99 % 60 ns [verified: datasheet R08 p.4]; quantisation error `qErr` is sent in TIM-TP [verified: interface description p.163] | same |
| Timer resolution | GPT clock source is chosen in GPT_CR[CLKSRC]: the peripheral clock `ipg_clk`, the high-frequency clock `ipg_clk_highfreq` (driven by IPG_PERCLK, or by an anatop 1 MHz clock if IOMUXC_GPR5 bit 29 is set), the 24 MHz oscillator, or the external clock (RM Table 52-3, p.3017; GPR5 p.339) [verified]. IPG_CLK_ROOT is 150 MHz and PERCLK_CLK_ROOT 75 MHz in run mode (RM p.1025) [verified]; the Zephyr dtsi for IPG gives 600 MHz / 4 = 150 MHz (`ipg-podf` 4 in `nxp_rt1060.dtsi`) [derived]. Which of those the peripheral-clock option actually runs at was **not confirmed** in the CCM chapter: 6.7 ns (150 MHz) or 13.3 ns (75 MHz) or 41.7 ns (24 MHz) [unverified]. The Zephyr `gpt2` node states `gptfreq = 25 MHz` (`nxp_rt10xx.dtsi`), which matches none of these: custom capture code must read the real frequency, not that property. 32-bit wrap: 28.6 s / 57.3 s / 179 s respectively [derived] | 1.7 ns at the 600 MHz core clock |
| Input synchroniser | about 1 to 2 timer clocks [unverified: RM not searched for the figure] | about 2 to 3 GPIO sync cycles [unverified] |
| Interrupt entry and dispatch | none for the timestamp: the hardware latches it; the ISR only has to read the value before the next edge (up to 1 s later for PPS) | Cortex-M7 exception entry of about 12 core cycles (20 ns) [unverified: ARM manual not archived]; the Zephyr GPIO port ISR (one of two combined interrupts per port: `gpio1` IRQ 80 for pins 0-15, 81 for 16-31, RM p.48) loops over the pending pins, then the callback: a few hundred cycles, about 0.3 to 1 us [unverified estimate] |
| Blocking by other interrupts | none for the timestamp | **dominant and unbounded in the analysis**: FlexCAN3 (priority 0), USDHC1 (0), LPUART (0), GPIO (0), GPT2 (0), eDMA (0), USB (1), LPSPI (3) all sit at or above the same level in `nxp_rt10xx.dtsi` [verified]; equal-priority interrupts do not preempt each other, so the PPS callback waits for the longest of them, and for every `irq_lock` / `k_spin_lock` section (`can/datalogger.c` uses `k_spin_lock` for shared state). Order of 10 to 100 us in the worst case [unverified: depends on the longest ISR, to be measured] |
| Total (typical / worst) | about 10 to 30 ns, set by the receiver | about 1 us typical, tens of us worst case |

Verdict: the GPIO fallback is enough for the brief's "sub-millisecond" cross-node target (even 100 us is 10 % of 1 ms) [derived], but hardware capture removes the dependence on every other ISR in the system and costs a few dozen lines of custom code. Moreover GPT2 gives the **IMU data-ready edge on the same counter**, which is where it matters: with INT1 pulses at 1 kHz, 50 us of interrupt jitter is 5 % of a sample period.

**Why capture the IMU INT1 too:** the IMU's own sample clock is not accurate. The datasheet states ODR uncertainty "as high as +-8 % in RCOSC mode and +-1 % in PLL mode" without an external clock (ICM-42688-P DS-000347 v1.7, section 12.5, PDF p.24: "from +-80,000 ppm ... to +-50 ppm in RCOSC mode, or from +-10,000 ppm ..." with CLKIN). **Rebuilding FIFO sample times from the nominal ODR is therefore up to 1 % wrong** [verified]; the FIFO packet carries a 16-bit timestamp (1 us or 16 us resolution, DS-000347 TMST_CONFIG register PDF p.62, resolution bit p.81) that is also in the IMU's own clock domain. Capturing INT1 on the host counter ties the IMU clock to the PPS-disciplined host clock. [derived]
INT1 can carry data-ready (`UI_DRDY_INT1_EN`) or FIFO-threshold (`FIFO_THS_INT1_EN`), both in INT_SOURCE0 (DS-000347 section 14.51, PDF p.85) [verified]; one pin means one choice at a time. With data-ready at 1 kHz, the GPT2 capture ISR runs 1,000 times per second storing `ICR1` (cost: one short ISR per sample, order of 1 us each = about 0.1 % CPU [unverified estimate]); with FIFO-threshold only every 4 to 8 ms, with a linear fit of the IMU timestamps to the captured edges. Start with data-ready; decide after the benchmark.

### 4.3 IMU bus: share LPSPI3 or use another LPSPI

**Which LPSPI buses reach pins that are free on Rev B:**

| LPSPI | Teensy pins | Zephyr pinctrl | Status on Rev B |
|---|---|---|---|
| LPSPI3 ("SPI1") | 26, 27, 38, 39 | `pinmux_lpspi3` | used by MCP3208 (shareable) |
| LPSPI4 ("SPI") | 10 (CS), 11 (MOSI), 12 (MISO), 13 (SCK) | `pinmux_lpspi4` | **blocked**: 10 = OPT9, 11 = OPT10, 12 = OPT11 (lamps), 13 = the LED |
| LPSPI1 ("SPI2" on the PJRC card, pins 43-45) | PJRC card shows them on the bottom pads (43-45) | no pinctrl group in the Teensy board file | the Rev B footprint has no bottom pads, so not reachable on Rev B [verified: footprint] |
| LPSPI2 | **MISSING**: no Teensy 4.1 pin is documented for it in the references read | no pinctrl group | unknown |

[verified: `teensy4-pinctrl.dtsi`; `design.py` OPT_PINS; the lpspi instances in `nxp_rt10xx.dtsi` at lines 496-540. The mapping of LPSPI2 to any Teensy pin is MISSING from the references read.] A separate IMU bus therefore needs Rev B to move three lamp inputs. **Recommendation: share LPSPI3.**

**Compatibility.**
- Modes: ICM-42688-P SPI mode 0 and mode 3 (`SPI_MODE` bit, default 0 = "Mode 0 and Mode 3", DS-000347 PDF p.64); MCP3208 modes 0,0 and 1,1 (`microchip-mcp3204-3208-DS21298E.pdf` p.1). The firmware uses mode 0 for the ADC; the IMU uses mode 0 too. Same mode means no SCK polarity change between devices. [verified]
- Clock: IMU up to 24 MHz (DS-000347 Table 6, p.16; "fSPC 24 MHz"); MCP3208 fCLK 2 MHz at 5 V and **1.0 MHz at 2.7 V, nothing stated for 3.3 V** (DS21298E p.3); keep the existing 1 MHz. Zephyr sets a per-device clock in each `spi_dt_spec`, so the two run at their own rates on one bus. The LPSPI input clock in this tree is "USB1 PFD0, divider 1" (`soc.c`); the resulting rate is [unverified]. Start the IMU at 8 MHz and raise it only after a scope check on the real board (shared MISO/SCK trace length unknown).
- Chip-select isolation: separate GPIO chip selects (`cs-gpios` list, one per device). Shared MISO is safe only if each device releases it fast: MCP3208 "CS rise to output disable" tDIS 100 ns max (DS21298E p.3); IMU SDO output disable 28 ns max (DS-000347 Table 6, p.16). Keep at least 100 ns between one CS rising and the next falling (the overlay already uses 100 ns CS setup/hold delays for the ADC). [verified/derived]
- **Shared-bus isolation on the IMU (bus-sharing hazard).** While the MCP3208 is selected, the IMU sees SCLK and MOSI toggle with its own CS high. On the ICM-42688-P those two pins are the same pads as the I2C/I3C SCL and SDA (CN1 pins 16 and 18; datasheet pin table p.14-15 [doc: lines 898-902]); the device always starts in SPI mode ("Upon bootup the device comes up in SPI mode", section 12.3, PDF p.58) and the datasheet gives an I2C/I3C-versus-SPI driver table there (SPI driver settings: `I3C_EN` = 1, `SPI_SLEW_RATE` = 5, `I3C_BUS_MODE` = 0, `DRIVE_CONFIG` register). **The datasheet does not mention bus sharing or say what the device does with clock edges while CS is high: that is MISSING.** It does provide a switch: `INTF_CONFIG0` bits 1:0 `UI_SIFS_CFG` = `10` disable SPI, **`11` disable I2C** (section 14.34, PDF p.75) [verified]. Firmware requirement (derived, the conservative reading): after reset and the WHO_AM_I check, write `UI_SIFS_CFG` = `11` so that the I2C/I3C decoder is off for the rest of the run, and confirm on the bench that ADC traffic never corrupts an IMU FIFO read (count FIFO_LOST_PKT_CNT and compare packet headers). If that shows any corruption the fallback is a separate IMU bus (Q4).
- Locking: Zephyr's SPI context lock is a `struct k_sem` (`drivers/spi/spi_context.h` lines 34-46, `k_sem_take(&ctx->lock, K_FOREVER)` line 137) [verified]. A semaphore has **no priority inheritance**, so a low-priority thread holding the bus can delay a high-priority one by its whole transfer. Rule: one thread owns LPSPI3 and issues both ADC and IMU transfers in order, or all users run at the same priority.

**Bandwidth arithmetic.**
- FIFO packet: 16 bytes = header + gyro 6 + accel 6 + temp 1 + timestamp 2 (accel and gyro enabled, no 20-bit mode); 20 bytes in 20-bit high-resolution mode; 8 bytes for one sensor only (DS-000347 Section 6.1, PDF p.37 and the packet-size table p.41; FIFO_COUNT description p.75) [verified].
- At 1 kHz ODR: 16 x 1,000 = 16,000 B/s (20,000 B/s in 20-bit mode); at 500 Hz, half. [derived]
- FIFO capacity: 2,048 bytes, with the driver told to allocate 2,080 (section 6.3, p.40): 2,048 / 16 = 128 packets = **128 ms at 1 kHz** (102 ms with 20-byte packets, 2,048 / 20 / 1,000). [derived]
- One burst read of N packets = 1 address byte + 16 N bytes. N = 8 (FIFO threshold every 8 ms): 129 bytes; at 8 MHz: 129 x 8 / 8e6 = 129 us. 125 bursts per second: 16.1 ms per second = **1.6 % of the bus** (plus per-transaction software overhead, unmeasured). N = 1 (one read per sample): 17 bytes = 17 us at 8 MHz x 1,000 = 1.7 %, but 1,000 driver calls per second instead of 125. [derived]
- LPSPI FIFO is 16 words (`rx-fifo-size = <16>`, `tx-fifo-size = <16>` in the dtsi; RM p.2854 "Command/transmit FIFO of 16 words, Receive FIFO of 16 words" for the LPSPI) [verified]: a 129-byte burst needs ceil(129 / 16) = 9 FIFO refill interrupts if the driver is interrupt-driven (the Zephyr LPSPI nodes have no `dmas`; DMA sources 15 (RX) and 16 (TX) exist for LPSPI3 in the RM, p.53) [verified/derived].
- MCP3208: one single-ended conversion = 3 bytes = 24 clocks = **24 us at 1 MHz** (datasheet: 12 clocks to convert, 1.5 to sample, fCLK = 20 x fSAMPLE, p.2); at the owner's high-resolution table the fastest analog channel is 100 Hz (`docs/logging-rates.md`): 8 channels x 100 Hz x 24 us = 19.2 ms per second = **1.9 % of the bus**; at 1 kHz per channel, 19.2 %. [derived]
- Worst wait imposed on the IMU = one ADC transaction (24 us), or 192 us if an 8-channel scan holds the lock; worst wait imposed on the ADC = one IMU burst (129 us at 8 MHz, N = 8). Both are small against a 1 ms sample period and a 128 ms FIFO. [derived]
- Combined shared-bus load: 1.6 % + 1.9 % = 3.5 % (21 % in the worst ADC case). [derived]

### 4.4 IMU data-ready and GPS control pins

- IMU INT1: pin 15, GPT2 capture 1. Polarity default active low, drive default **open drain**, mode pulsed (INT_CONFIG, DS-000347 section 14.3, PDF p.65: all three bits reset to 0) [verified]. The EVB's R10/R11 footprints are not populated (index) [doc], so **nothing pulls INT1 up**: either set INT1 push-pull and active high in firmware, or add a pull-up (Rev B change 3). Also, per DS-000347 section 12.6 (p.59), INT_ASYNC_RESET (INT_CONFIG1 bit 4) must be cleared to 0 from its default 1 for INT1/INT2 to work. [verified] Bring-up order for the shared bus: reset, WHO_AM_I over SPI, `UI_SIFS_CFG` = 11 (disable I2C, section 4.3), clear INT_ASYNC_RESET, set INT1 polarity/drive, enable the data-ready or FIFO source.
- IMU INT2/FSYNC (CN1 pins 5 and 6, joined) is not used; the EVB routes CLKIN on the same net [doc: index]. A 32 kHz CLKIN would fix the ODR error (+-50 ppm, p.24) but the EVB path for it is not documented here: MISSING.
- GPS-17285 PPS (JP15 pin 4): 3.3 V push-pull, default 1 Hz, TIMEPULSE has 4 mA drive (datasheet R08 p.11 note 11 [verified]); it also drives the on-board PPS LED through 1 kohm [doc: index/hookup guide].
- GPS-17285 RST (JP15 pin 3) and SAFEBOOT (pin 2), INT/EXTINT (pin 1) are pads [verified: Eagle `.sch` net list, section 7]. RST is a reset input (open-drain use only: drive low or release). The receiver has a backup battery on the board (V_BCKP) [doc]; that is outside this scope.

### 4.5 DMA channels, interrupt priorities, and what is already claimed

- eDMA: 32 channels, 128 request slots (`dma-channels = <32>`, `dma-requests = <128>` in `nxp_rt10xx.dtsi`), enabled by `teensy40.dts` [verified]. LPUART channels are fixed by the devicetree: LPUART8 = ch 15 (TX) / 16 (RX); LPUART3 = 5/6; LPUART7 = 13/14; LPUART5 = 9/10; LPUART2 = 3/4 [verified: dtsi lines `dmas`]. **Used today: none.** **Proposed:** GNSS RX on channel 16, TX on channel 15 (or TX interrupt-driven, since only a few configuration frames go out). Optional LPSPI3 DMA: RM slots 15 (RX) and 16 (TX) [verified: RM p.53], channels to be chosen free of 3-16 (for example 17 and 18) in an overlay `dmas` property (does not exist yet).
- Interrupt priorities in the SoC file (second cell, all `<irq prio>`): GPIO1-5 0, LPUART1-8 0, FlexCAN1/2 0 (FlexCAN3 IRQ 154, 0), USDHC1 0, GPT2 0, eDMA 0, USB1 1, LPSPI1-4 3 [verified: `nxp_rt10xx.dtsi`]. The number of implemented NVIC priority bits on the RT1062 is [unverified] (not found in the RM text). Equal priority means no preemption between GPIO/UART/CAN/SD/DMA interrupt handlers, and the SPI interrupts (3) are below all of them. Recommendation: keep the capture ISR minimal (read the capture register, push to a lock-free ring, return). Because GPT2, CAN, SD, UART and GPIO all sit at priority 0 in the SoC file, a GPT2 interrupt can only be ranked above them by moving the others to 1 or 2 with an overlay `interrupts` priority edit (not done here). With hardware capture this is not needed for the timestamp itself; it only bounds how long the value waits to be read (up to 1 s for PPS, one sample period for INT1).
- FlexCAN3 is on controller interrupt 154 and uses message buffers with the driver's ISR (no eDMA) [derived: `can_mcux_flexcan.c`, mailbox macros lines 1501-1529; the file contains the string "dma" in other contexts, not read in full].

### 4.6 CPU and RAM budget per stream (estimates; the benchmark replaces them)

Event counts come from the arithmetic above. **The microseconds per event are assumptions, not measurements** (no board time was available): each is a plausible
order of magnitude for a small Zephyr ISR or driver call at 600 MHz, and the CPU figure is events/s x assumed us / 1,000,000. All rows [derived] from the event counts,
[unverified] for the per-event cost. RAM is static buffers plus stacks from the sources above (unmeasured; the existing 32 KB queue and 16 KB SD buffer are from `sd_logger.c`).

| Stream | Events per second | Assumed us per event | CPU at 600 MHz | RAM |
|---|---|---|---|---|
| GNSS (UBX, DMA RX) | about 40 DMA/idle callbacks (25 PVT + EOE share the same frame boundary, plus 1 Hz messages) | 20 (callback, 100-byte checksum, queue put) | 0.08 % | about 7 KB (1 KB DMA, 4 KB queue, 2 KB stack) |
| IMU (shared SPI, INT1 capture) | 1,000 capture ISRs + 125 bursts x 9 FIFO refill IRQs = 1,125 SPI IRQs, so about 2,125 IRQs; 125 burst calls | 2 per ISR, 40 per burst call (driver, thread, copy of 129 bytes) | 0.2 % + 0.23 % + 0.5 % = about 0.9 % | about 16 KB (2.1 KB read buffer, 12 KB queue, 2 KB stack) |
| MCP3208 (8 ch x 100 Hz) | 800 transactions, 800 SPI IRQs | 20 (3-byte transfer, one ISR, wake-up) | 1.6 % (16 % at 8 x 1 kHz) | about 3 KB (stack, buffers) |
| CAN (RX, worst case 4,000 frames/s) | 4,000 FlexCAN RX ISRs + 4,000 logger-queue puts + 200 CAN-thread wakes | 5 (ISR + message queue) + 3 (tap) | about 3 % | existing: 2 KB stack plus the driver's message queue (depth not read) |
| SD logging (CSV) | about 5,100 text lines/s (4,000 CAN + 1,000 IMU + 25 GNSS + ADC) to the 16 KB buffer; about 10 card writes/s; USDHC1 IRQs per write unknown | 5 per line formatted | about 2.6 % plus the write calls (unknown) | about 52 KB (32 KB queue, 16 KB buffer, 4 KB stack), existing |
| **Total** | | | **about 8 % of one core** [derived from assumed costs] | **about 80 KB** of 1,024 KB |

The point of the benchmark (section 8) is to replace each assumed cost with a measured one and to look at the worst case, not the average: the SD driver may hold the CPU or a spinlock
for much longer than any figure above, and all of these interrupts share priority 0 (4.5).

---

## 5. Pin multiplexing and 3.3 V logic compatibility

1. Teensy 4.1 inputs are **not 5 V tolerant**: "Do not apply more than 3.3V to any pin, except VIN & VUSB" [verified: `pjrc-teensy41-pinout-card-back-rev4.pdf`]; absolute maximum Vin/Vout -0.5 to OVDD + 0.3 V [verified: `nxp-imxrt1060-datasheet-IMXRT1060CEC-rev4.pdf` Table 7, PDF p.24]. NVCC_GPIO range 3.0 to 3.6 V ("All digital I/O supplies", same file PDF p.26) [verified]. Input levels VIH 0.7 x NVCC, VIL 0.3 x NVCC (same datasheet, PDF p.37) = 2.31 V / 0.99 V at 3.3 V. [derived]
2. **GPS-17285**: all logic 3.3 V from its own LDO [doc: hookup guide]; NEO-M9N input pin voltage max 3.6 V with VCC > 3.1 V (datasheet R08 Table 10, p.10) [verified]; TIMEPULSE 3.3 V push-pull with 4 mA drive (p.11). Compatible with the Teensy without level shifting. [derived]
3. **EV_ICM-42688-P**: logic level is VDDIO, set by JP1/JP2 (AN-000488 Table 3, p.7); no default positions are stated [verified]. At VDDIO = 3.0 V: IMU VIH = 0.7 x 3.0 = 2.1 V (Teensy VOH about 3.15 V and above, `ipp_dse` conditions p.37) passes; IMU VOH >= 0.9 x 3.0 = 2.7 V (DS-000347 p.14) is above the Teensy VIH of 2.31 V, so MISO and INT1 pass. The IMU input absolute maximum is VDDIO + 0.5 V (DS-000347 p.19) = 3.5 V; the Teensy's 3.3 V (3.0-3.6 V range) leaves 0.2 V of margin. [derived]
4. **IMU VDDIO hazard:** with JP1 on 2-3 (VDDIO = 1.8 V), the same 3.3 V drive exceeds VDDIO + 0.5 V = 2.3 V (absolute maximum) and the IMU's VOH (1.62 V) is below the Teensy's VIH. See 6.2.
5. I2C/I3C pins and Qwiic are not used (SPI on the IMU, UART on the GNSS). GPS "SDA/CS" and "SCL/SCK" pads stay unconnected; the on-board 2.2 kohm I2C pull-ups to 3.3 V [doc: index] are harmless.
6. Pin 24 (OPT12, LPUART1_TX) and pin 25 are not used by the map.

---

## 6. Power

### 6.1 Budget and the supply choice

| Load | Figure | Source | Tag |
|---|---|---|---|
| Teensy 3.3 V pin limit | **250 mA max** | `pjrc-teensy41-pinout-card-front-rev4.pdf` ("3.3V (250 mA max)") | [verified] |
| Teensy 3.3 V regulator | TLV75733P (U4) feeding the 3.3 V rail, which also supplies the SD socket, flash and the MCU's own I/O rails; the share of the 250 mA left for external use after the SD card is **MISSING** (PJRC states no split; SD card current is not in any local reference) | `pjrc-teensy41-schematic.png` | [verified/unverified] |
| Rev B existing 3V3 loads | MCP3208 about 0.32 mA typical, 0.4 mA max (5 V figure, p.3); 12 lamp pull-ups of 10 kohm = 12 x 3.3 V / 10 kohm = 4 mA worst case (all lamps on); MCP2562FD VIO current not read | DS21298E p.3; `design.py` | [derived] about 5 mA |
| NEO-M9N supply (VCC 2.7 to 3.6 V) | acquisition 50 mA (GPS+GLO+GAL+BDS), peak 100 mA, tracking 36 mA, all measured at 3.0 V and **1 Hz** navigation rate; behaviour at 10 to 25 Hz not given | datasheet R08 Table 12, p.11 | [verified]; 25 Hz: [unverified] |
| Active antenna ANN-MB-00 | 15 mA typical, 3.0 to 5.0 V, through VCC_RF | `ublox-ann-mb-datasheet-UBX-18049862-R05.pdf` Table 2 | [doc: index] |
| GPS-17285 board (LDO, LEDs, Qwiic pull-ups) | not stated by SparkFun | hookup guide has no current figure | **MISSING**; assume 70 to 125 mA from 3.3 V in total [derived: 36-100 mA receiver + 15 mA antenna + a few mA LEDs] |
| ICM-42688-P | 0.88 mA, 6-axis, low-noise mode (DS-000347 Table 2, PDF p.13); the two EVB LDOs' own quiescent current is not documented | | [verified] 1 to 2 mA [derived] |

- **GNSS from the Teensy 3V3 pin:** 125 mA + 5 mA + 2 mA = about 132 mA against 250 mA is arithmetically possible [derived], but the SD card's draw on the same regulator is unknown, and the +3V3 net is the MCP3208 VREF (Rev B: pins 15 and 16 = +3V3). A GNSS draw that steps at each navigation epoch (up to 25 Hz) lands on the ADC reference. **Not recommended.**
- **GPS-17285 5V pin:** feeds its 3.3 V LDO; input must not exceed 6 V; the 3V3 pin "should only be provided a clean 3.3V" (hookup guide, hardware overview) [verified: `sparkfun-neo-m9n-hookup-guide.html` text]. Use J1 pin 2 "5V" from +5V and **leave J1 pin 3 (3V3) open** (no second regulator tied to its output).
- **IMU board VIN (CN1 pin 19):** feeds a 3.0 V LDO (Torex XC6210B302) and a 1.8 V LDO (TI TLV70218, VIN 2.0 to 5.5 V) [doc: index; TLV702xx datasheet saved]. The XC6210 datasheet was never retrieved, so its **dropout is MISSING**: feeding VIN from 3.3 V leaves at most 0.3 V headroom to the 3.0 V output (unverified if enough). From +5V the headroom is certain and the limit (5.5 V from the TLV70218) is met.
- +5V net voltage: the regulator output through the 1N5819 D1 to Teensy VIN (`design.py` line 78); the drop is [unverified] (about 0.2 to 0.4 V from the Schottky curve, not read here), so the rail is roughly 4.6 to 4.8 V [derived], inside the IMU board's 5.5 V and the GPS board's 6 V limits.
- Existing 5 V budget: the OKI-78SR-5/1.5 is a 1.5 A part [doc: part number, `murata-oki-78sr-datasheet-C05.pdf`]; Rev B audit assumes 0.5 A on 5 V nets (`reports/audit.txt`). The modules add about 0.15 A (the LDO input current equals the load current): well inside 1.5 A, but the 0.5 A trace-current audit must be rerun with the new loads. [derived]
- **Never 12 V on a module** (owner rule). Both module supply pins are on +5V; nothing else on the new headers carries a voltage above 3.3 V.

### 6.2 IMU board jumper hazard (VDDIO)

`JP1`: pins 1-2 = VDDIO = VDD, pins 2-3 = VDDIO = 1.8 V; `JP2`: pins 1-2 = VDD 3.0 V, pins 2-3 = VDD 1.8 V; shipped positions are not stated (AN-000488 p.7 Table 3) [verified]. DS-000347 absolute maximum on signal pins is VDDIO + 0.5 V and VDD/VDDIO 4 V (PDF p.19). With JP1 on 1.8 V a 3.3 V Teensy output is 1.0 V above the limit. **Both jumpers must be on 1-2 and checked with a meter before first power-up**; a series resistor on the three Teensy outputs (SCLK, MOSI, CS) is cheap insurance (Rev B change 6). Also: CN1 pin 19 is the VIN pin and is not in the text pin table (AN-000488 Table 2) but is wired to VIN_EVB in the schematic [doc: index; verify with a meter] -- a mis-count of the header by one pin would put the supply on a signal.

### 6.3 RF and noise

- The ANN-MB antenna is an active L1/L2 antenna; the NEO-M9N is L1 only (index, datasheet p.4); a cheaper L1 active antenna is enough [doc].
- Rev B's regulator is a switching converter (OKI-78SR); the integration manual (`ublox-neo-m9n-integration-manual-UBX-19014285-R10.pdf`) has the layout and supply-noise guidance for the GNSS. I did not extract its recommendations in this pass: **MISSING: supply-ripple and keep-out numbers.** Place the GPS header away from the OKI module and the Teensy USB corner, with a full ground return, until that is done.

---

## 7. Module pin facts used (from TCAN-43, spot-checked here)

- **GPS-17285 J1** (7 pins, 2.54 mm pitch, top row), nets read from the SparkFun Eagle schematic in `sparkfun-gps-17285-eagle-files.zip`: pin 1 GND, 2 5V, 3 3V3, 4 SDA/!CS, 5 RXI/SDI, 6 TXO/SDO, 7 SCL/SCK [verified]. **Bottom row** is two 1x4 groups: `J5` pins 1-4 = GND, 3V3, SDA/!CS, SCL/SCK; `JP15` pins 1-4 = INT, !SAFE, !RESET, PPS [verified]. Board coordinates (mm) from the `.brd`: J1 origin (19.05, 35.56), JP15 origin (21.59, 1.27), J5 origin (24.13, 1.27); the index lists the pads as one row x = 13.97 to 31.75 [doc]. Pads are bare (no header supplied) [doc]. The top and bottom rows are 34.29 mm apart.
- **EV_ICM-42688-P CN1** (2x10, 2.54 mm, right-angle, fitted by TDK): pin 3 INT1, 4 AP_CS, 5/6 INT2/FSYNC, 11/13 GND, 16 SCL/SCLK, 18 SDA/SDIO/SDI, 20 SDO/AD0; 1, 2, 7, 8, 9, 10, 12, 14, 15, 17 not connected (AN-000488 Table 2, p.7) [verified]; pin 19 VIN [doc]. Board outline: MISSING.

---

## 8. Concurrency benchmark plan

**Goal:** show that GNSS + IMU + MCP3208 + CAN + SD writes all active lose no sample, with bounded latency and no starvation of CAN or the dash traffic. Nothing below has been run: every threshold is a proposal for the owner to accept, and the RAM and CPU figures in this note are [derived]/[unverified] until measured.

**Streams under test (worst case):**

| Stream | Source | Rate | Size per unit | Rate in B/s |
|---|---|---|---|---|
| GNSS | LPUART8 DMA, UBX | 25 Hz PVT + extras | 100-byte frames | 3,370 |
| IMU | LPSPI3, FIFO bursts, INT1 capture | 1 kHz (also 500 Hz) | 16-byte packets (20 in hi-res) | 16,000 |
| MCP3208 | LPSPI3 | 8 ch x 100 Hz (worst 1 kHz) | 3 bytes per conversion | 2,400 (24,000) |
| CAN | FlexCAN3 | about 4,000 frames/s worst case classic CAN at 500 kbit/s | 16-byte record | 64,000 into the queue |
| SD | USDHC1 | the sum of the above as CSV | text lines (about 25-50 B) | about 150 kB/s to the card (4,000 CAN lines x 25 B = 100 kB/s, plus IMU 1,000 x 40 B = 40 kB/s, plus GNSS 25 x 120 B = 3 kB/s) [derived]; shown sustained: 8,000 CAN lines/s ~ 200 kB/s [journal, 2026-11-22] |

**Scenarios** (each 30 min plus one 8 h soak, plus power cycles):
- S0 baseline: the existing firmware only (CAN flood + SD), for the reference numbers.
- S1 add GNSS (25 Hz) alone; S2 add IMU (1 kHz) alone; S3 add MCP3208 at 8 x 100 Hz and at 8 x 1 kHz.
- S4 everything at once, CAN at the 8,000 frame/s flood step (the existing flood thread, `sd_logger.c` `flood_thread`; `DATALOGGER_CAN_LOOPBACK=ON` as the traffic source, so no second node is needed).
- S5 stress: SD removed and reinserted mid-run; a slow or fragmented card; USB log copy (`usb_transfer`) running while logging; GNSS cold start and the PPS lost/reacquired; IMU cable unplugged (SPI returns zeros / WHO_AM_I fails); CAN bus-off.

**What to measure (per scenario):**
- CPU: Zephyr thread runtime statistics (`CONFIG_THREAD_RUNTIME_STATS`, `k_thread_runtime_stats`) per thread and idle; ISR time via the cycle counter wrapped around each ISR body.
- RAM and stacks: `ram_report` from a build into the scratchpad (not the repo) for static use; `CONFIG_THREAD_ANALYZER` stack high-water marks. Budget [derived]: existing static about 32 KB queue + 16 KB SD buffer + about 22 KB stacks (4 KB SD, 2 KB CAN, 4 KB main, 4 KB ISR, 2+2+2 KB USB, 2 KB system work queue); new about 25 KB (GNSS DMA double buffer 2 x 512 B; GNSS sample queue 32 x 128 B = 4 KB; IMU read buffer 2,080 B per the datasheet; IMU sample queue 512 x 24 B = 12 KB for 0.5 s; two 2 KB stacks); out of 1,024 KB on-chip memory (`boards-pjrc-teensy4-doc-index.rst`). [derived; unmeasured]
- Queue depth: high-water mark of every queue (the existing `l_queue` plus the new ones: `k_msgq_num_used_get` sampled at every enqueue, keep the maximum).
- Latency: scope two debug outputs (pins 32 and 33): toggle at the PPS capture ISR and at the moment the sample is in the queue; measure PPS edge to the queue (target for review: p99.9 under 100 us, hardware capture path), IMU INT1 edge to the burst read start (target under 1 ms, i.e. one sample period), SD write call duration histogram (the largest stall the SD thread sees).
- Drops and errors: IMU `FIFO_LOST_PKT_CNT` (DS-000347 register description, PDF p.87), LPUART overrun/framing flags and the DMA RX buffer-lost count, FlexCAN error and RX-overflow counters, the queue-full counter that already writes `dropped=N` NOTE lines, the SPI transaction return codes.
- Sequence integrity: monotonic sequence counter in every IMU/GNSS record and a checker (extend `scripts/check_datalogger_log.py`, whose tests exist: 15 cases) that reports gaps.
- Capture jitter: PPS interval statistics (mean and standard deviation of the captured 1 s intervals, expecting a few tens of ns from the receiver, 4.2) and the IMU INT1 interval spread, using GPT2 itself, plus a scope comparison of the PPS pin against the debug pin.

**Proposed pass criteria (owner to confirm):** zero GNSS/IMU/ADC sample loss and zero FIFO lost packets in S1 to S4 over 30 min; IMU FIFO never above 50 % full; every queue high-water below 50 % of its depth; CAN frames lost equal to the S0 baseline (zero); PPS capture jitter within the receiver's 60 ns (99 %) plus the timer resolution; no thread starved (SD thread may stall but must recover within 2 s as in the TCAN-17 results).

**Instrument first, then optimise:** the first run only records; change interrupt priorities (4.5) or the batch size (4.3) after seeing the histograms.

---

## 9. Sources read this session

- Zephyr 4.4.99 tree: `boards/pjrc/teensy4/{teensy40,teensy41}.dts`, `teensy41_defconfig`, `dts/arm/nxp/imxrt/{nxp_rt10xx,nxp_rt1060,nxp_rt11xx}.dtsi`, `drivers/pwm/pwm_mcux_qtmr.c`, `drivers/counter/{counter_mcux_gpt,counter_mcux_qtmr}.c`, `drivers/serial/uart_mcux_lpuart.c`, `drivers/spi/spi_context.h`, `drivers/clock_control/clock_control_mcux_ccm.c`, `soc/nxp/imxrt/imxrt10xx/soc.c`, `drivers/gpio/gpio_mcux_igpio.c`, HAL pinctrl `mimxrt1062dvj6b-pinctrl.dtsi`.
- Archived references (TCAN-43): the PJRC pinout cards and schematic, `nxp-imxrt1060-datasheet-IMXRT1060CEC-rev4.pdf`, the RM (local copy), `ublox-neo-m9n-00b-datasheet-UBX-19014285-R08.pdf`, `ublox-m9-spg-4.04-interface-description-UBX-21022436-R02.pdf`, `tdk-icm-42688-p-datasheet-DS-000347-v1.7.pdf`, `tdk-ev-icm-42688-p-user-guide-AN-000488-v1.2.pdf`, `microchip-mcp3204-3208-DS21298E.pdf`, `sparkfun-gps-17285-eagle-files.zip`, `sparkfun-neo-m9n-hookup-guide.html`, `sparkfun-gps-17285-schematic-v10.pdf`.
- Project: `DataLogger_Node/{prj.conf,boards/teensy41.overlay,src/main.c,src/logger/sd_logger.c}`, `can/datalogger.c`, `docs/logging-rates.md`, the TCAN-17 journals, Rev B `tools/design.py`, `lib/Teensy41.kicad_sym`, `docs/design-notes.md`, `reports/audit.txt`.

**Not checked in this pass** (so not claimed): LPUART FIFO depth on the RT1062; NVIC priority-bit count; the SparkFun schematic's component values (it is a drawing; the net list was read from the Eagle `.sch`); the integration manual's layout rules; the Torex XC6210 dropout; the Rev A pad-number mapping; the SD card's current draw; the 1N5819 drop at the real load; a firmware build for a measured RAM figure; the INT/GPIO synchroniser delays in the RM.

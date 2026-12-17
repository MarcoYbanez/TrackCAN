# TCAN-32: will CAN FD fix the firmware flashing problem? (and a knock-sensor node note)

Date: 2026-12-17. Research only: no firmware, DBC or hardware changed. Also read: TCAN-29 (CAN bootloader, classic vs FD).

Tags: **[verified]** read in a primary source this session (URL and section given). **[doc]** stated by a page or a search-result summary that was not read in full or not cross-checked. **[derived]** my arithmetic from verified numbers (method shown). **[unverified]** not sourced. **[repo]** taken from an earlier journal entry or file in this repo.

## Recommendation (one page)

**Do not move the TrackCAN bus to CAN FD to fix flashing. Keep classic CAN 2.0 at 500 kbit/s. Define the flashing problem first.**

1. **The problem in TCAN-32 is not defined, and nothing flashes over CAN today.** TCAN-32's own text says so. Today every node is flashed by cable: Teensy over USB (works without the button, TCAN-18 [repo]), Dash over ST-LINK (`scripts/dash_build_flash.sh`), Ethanol by a UF2 file. TCAN-29 (CAN bootloader) is still To Do. So the bus speed cannot be today's bottleneck. CAN FD only helps if "put a new image on an installed node over the bus" is the goal AND the wire time is what hurts.
2. **Even for over-CAN flashing, wire time is small on classic CAN.** [derived] DataLogger about 175 kB: about 7 s. Dash M7 about 782 kB: about 30 s (TCAN-29 sizes, not measured). FD at 2 Mbit/s: 1 s and 5 s. Flash erase, write, verify and reboot (TCAN-29: unmeasured 5 to 15 s per node) are the same either way. Saving about 25 s on the largest image is not worth a bus change.
3. **FD on this bus is blocked by one node, by a hard fact.** The Ethanol Feather's MCP25625 is a CAN 2.0B controller with no FD mode [verified], and its transceiver is inside the same chip, so it cannot be fixed with a different transceiver. A classic-only node meeting an FD frame signals an error frame (see section 2), which destroys the frame for everyone. To go FD the Ethanol node needs a new controller board (MCP2518FD + MCP2562FD, or a different MCU board). That node is the safety-relevant one (TCAN-2), so it should not get a rework for a convenience feature.
4. **What to do instead, cheapest first.** (a) Write down the actual flashing pain (owner questions below). (b) If the pain is USB cable access, the cheap fix is a reachable USB or SWD connector per node (TCAN-27 already keeps USB reachable on the Datalogger PCB). (c) If over-CAN update is wanted anyway: classic CAN, ISO-TP, a maintenance mode with the vehicle off, 4 kB blocks each with a CRC, resumable by block number, per node. Start with the Teensy only. Keep Dash on ST-LINK/USB and Ethanol on UF2. Details in section 5.
5. **Knock sensor node: a separate decision, and it does not need FD.** The raw sensor signal needs about 100 to 200 ksample/s; that can never go on any CAN bus. The node would process it locally and send a few bytes per cylinder event, which fits classic CAN. It does need a crank-angle reference. Section 6. It should be its own ticket if the owner wants it.

**What it costs.** This recommendation: nothing now (this document). If FD were chosen anyway: new Ethanol controller board and firmware, all-node bit-timing and DBC/library changes and bench tests (3 nodes), a bus-wide wiring check at the data rate (section 4), and one more thing that can silently take the bus down. Over-CAN classic bootloader: new bootloader per node (MCUboot has no CAN transport in the docs I read [verified absence]), so a custom ISO-TP receiver plus test work on each node.

**What stays unknown.** The flashing problem itself; trunk length, stub lengths and terminator positions of the real harness; whether the Dash board's transceivers are MCP2562FD (UM2488 does not say); the FlexCAN FD limits on the Teensy (the NXP reference manual was not readable); real image sizes (TCAN-29 says 782 kB for the Dash M7 but `docs/user-todo/dash-todo.md` says about 0.4 MB, and that conflict is not resolved); real flash times.

## Open owner questions

1. What exactly is the flashing problem: which node, which path (USB cable, ST-LINK, CAN), and what hurts (reaching the connector in the car, the time, a failure)?
2. Is updating a node installed in the car, over the bus, a real wish, or is USB with the node on the bench enough?
3. Which sensors does the car already carry on the ECU? Is a knock node meant to replace the ECU's knock channel (not recommended) or only log knock?
4. Real harness: trunk length, where each node and the two terminators sit, and the stub length of each node.
5. Is the Ethanol Feather the Adafruit RP2040 CAN Bus Feather (MCP25625), as assumed? (`can/ethanol.c` header says MCP25625; the board silkscreen was never confirmed in the repo.)

---

# Evidence

## 0. The problem as written (TCAN-32, TCAN-29)

- TCAN-32 (Jira, read): "The flashing issue is not defined in this ticket. Write down exactly what the problem is ... before researching, because CAN FD only helps if the bottleneck is the bus bandwidth." [verified: ticket text]
- TCAN-29 (Jira, read): "Today nodes are flashed over USB. We want to update installed nodes over the CAN bus." Estimates: classic 500 kbit/s about 26 kB/s, DataLogger 175 kB about 7 s, Dash M7 782 kB about 31 s, FD at 2 Mbit/s about 155 kB/s, plus unmeasured 5 to 15 s for flash and reboot. Status To Do, no bootloader code. [verified: ticket text]
- Teensy path: USB, software reboot into HalfKay with no button, five cycles passed on hardware (2026-11-22). [repo: `2026-11-22-tcan18-teensy-usb-bootloader.md`]
- Dash path: ST-LINK, `scripts/dash_build_flash.sh` (M7 and M4 images). Ethanol: UF2 (`Ethanol_Node/CMakeLists.txt` copies `ethanol_node.uf2`). [repo]

## 1. What limits download speed and reliability over CAN today

| Factor | Fact | Tag |
|---|---|---|
| Payload | A classic frame carries 8 data bytes. ISO-TP puts a 1-byte header in each consecutive frame, so 7 bytes of image per frame. | [derived] from the CAN 2.0 frame; the ISO-TP header size is [doc] (Wikipedia/uds docs via search, not read) |
| Frame length | 11-bit ID, 8 data bytes: 111 bits unstuffed, 135 bits with worst-case bit stuffing. | [derived] (47 + 64 bits; worst stuffing = floor((34 + 64 - 1) / 4) = 24 bits) |
| Raw rate at 500 kbit/s | 3704 to 4505 frames/s. With 7 image bytes per frame: 25.9 to 31.5 kB/s on an empty bus. Matches TCAN-29's 26 kB/s. | [derived] |
| Wire time | DataLogger 175 kB: 6.8 s worst. Dash M7 782 kB: 30.2 s worst. | [derived], sizes are TCAN-29's unmeasured estimates |
| Bus share | The bus already carries about 23% (900 frames/s, worst-case length) at the top logging rates. A flasher limited to 25% share takes about 4 times longer (TCAN-29). | [repo: `docs/logging-rates.md`, estimate to be confirmed on the real bus, TCAN-11] |
| Arbitration | Lower ID wins. A bulk-transfer ID chosen below the telemetry priority (high ID number) cannot delay telemetry except by one frame (270 us worst) because arbitration does not interrupt a frame in progress. Heartbeats are 0x701 to 0x703 and the signals are 0x100 to 0x300 [repo], so a flash ID range has to be chosen. | [derived] |
| Flow control | ISO-TP adds a flow-control frame that sets the block size (frames before the receiver must answer) and STmin (minimum gap). A slow receiver (flash erase) throttles the sender with these. | [verified] Zephyr docs, https://docs.zephyrproject.org/latest/services/connectivity/canbus/isotp.html : "segments packets into small fragments depending on the payload size of the CAN frame", flow control frame sets "block size" and "STmin" |
| ISO-TP message size | Classic ISO-TP: a 12-bit length gives 4095 bytes per message; the 2016 edition adds a 32-bit length. Zephyr says "theoretically four gigabytes". An image therefore goes as many messages (blocks), which suits resume. | Zephyr 4 GB [verified]; the 4095 limit [doc] (Wikipedia ISO 15765-2 via search, not read) |
| Receiver side | Flash erase and write stall the receiving core. The Feather's MCP25625 has only two receive buffers and an SPI link (up to 10 MHz clock) between it and the RP2040. A stalled receiver loses frames, so the sender must wait on flow control and the receiver must pace itself. | MCP25625 two buffers and 10 MHz SPI [verified] DS20005282B p.1, https://datasheet.chipsmall.com/MCP25625-E-SS/249627.pdf (mirror of the Microchip datasheet; microchip.com returned 403); consequence [derived] |
| Error handling | CAN already retransmits a corrupted frame automatically and has a 15-bit CRC. That protects each frame, not the image: an image still needs its own CRC and a check after the last block, and a dropped block needs a retry path. | CRC/retransmission is general CAN knowledge: [unverified] in this session (not read in a source); the end-to-end CRC need is a design judgement |
| Dominant timeout | The MCP2562FD (and similar transceivers) cut the transmitter if TXD is held dominant too long; a stuck node during a flash can silence itself. | [verified] MCP2562FD DS20005284B, features: "Permanent Dominant Detection on TXD"; TI SLLA486C section 8 explains the dominant timeout |

Conclusion: reliability today is limited by the receivers' flash timing and by the lack of an end-to-end CRC and resume design, not by the 500 kbit/s rate. Wire time is 7 to 30 s per image on a quiet bus.

## 2. What CAN FD changes

| Claim | Source | Tag |
|---|---|---|
| Payload up to 64 bytes. | CiA, https://www.can-cia.org/can-knowledge/can-fd-the-basic-idea : "the payload (data field) is now up to 64 byte long and not limited to 8 byte anymore." Bosch/Hartwich iCC 2013, "Bit Time Requirements for CAN FD": "allows up to 64 data bytes in one frame" (https://www.bosch-semiconductors.com/media/ip_modules/pdf_2/papers/icc14_2013_paper_hartwich_1.pdf) | [verified] |
| Second bit rate in the data phase, switched at the BRS bit. The arbitration phase keeps the nominal bit rate (1 Mbit/s max per CiA). The data phase rate is limited by the transceivers. | CiA page above: "At the sample-point of the BRS bit, the bit rate switch is performed." Hartwich: the Data Phase "starts in the frame's control field and ends at its CRC delimiter". | [verified] |
| An FD frame is marked by a recessive FDF bit where a classic frame has the reserved bit. FDF dominant = classic frame. | STM32H7 RM0399 Rev 5, section 59.4.1 "CAN FD operation" (p.2618 to 2619): "FDF recessive signifies a CAN FD frame, while FDF dominant signifies a classic CAN frame." | [verified] |
| Classic and FD nodes can share a bus only if no FD frame is sent while the classic node is active. Three kinds of node exist: "FD enabled", "FD tolerant" (do not disturb FD frames) and legacy "which only understand the Classical Frame Format". | Hartwich: "Existing CAN implementations will be able to coexist with new implementations in the same network if only Classical Frames are used or if they are not active while frames in FD Format are transmitted." | [verified] |
| An FD-capable controller with FD turned off signals an error frame when it receives an FD frame. This is the behaviour of a classic-style receiver. | RM0399 section 59.4.1: "With FDCAN_CCCR.FDOE = 0, received frames are interpreted as classic CAN frames, which leads to the transmission of an error frame when receiving a CAN FD frame." | [verified] (for the STM32 FDCAN in classic mode) |
| A genuine classic controller (MCP2515/MCP25625 family) does the same: it reacts with an error frame. | An NXP community reply and a Vector e-learning page, as summarised by search results; both pages failed to load (403 / 404). The MCP25625 datasheet does not mention FD at all, so its behaviour on an FD frame is not documented there. | [doc] / [unverified] for the MCP25625 specifically |
| Consequence on a live bus. An error frame from one node corrupts the frame for all nodes, the transmitter's transmit error counter rises, and repeated errors take the transmitter toward error passive and bus-off. | General CAN fault-confinement rule, not read in a source this session. NXP reply (not loaded) says classic nodes "can go bus-off". | [unverified], high confidence; confirm on the bench before relying |
| Protocol exception handling lets an FD-capable node ignore a future frame type; it is not a way to make classic nodes tolerate FD. A user reported an NXP part still sending errors with it enabled. | RM0399 section 59.4.1 (PXHD, "integrating" state) for the mechanism; NXP thread via search summary | mechanism [verified]; the forum anecdote [doc] |
| Transmitter delay compensation (TDC): needed "for data bit times that are in the range of or even shorter than the transceiver loop delay". | Hartwich abstract. | [verified] |
| Every controller and every transceiver on the bus has to be FD capable, or at least the controllers FD-tolerant. | Hartwich (above); CiA page says only that the data-phase rate "is set by transceiver characteristics". | [verified] (CiA does not state the all-nodes rule; Hartwich does) |
| A classic ISO-TP receiver can use 63 bytes per consecutive frame on FD (first frame about 62). | The FD ISO-TP numbers are standard arithmetic (64 - 1 header); not read in a source. | [derived] |

### Transfer-time arithmetic (derived; all assume 11-bit ID, 64-byte frames, 500 kbit/s arbitration)

Frame length model: 16 nominal-rate bits (SOF to res) plus 14 nominal-rate tail bits (CRC delimiter, ACK, ACK delimiter, EOF, intermission), plus in the data phase ESI + DLC + 512 data bits + stuff count + CRC21 + fixed stuff bits, with dynamic stuffing added for the worst case. This is a model, not a tool measurement; a CAN analyser would confirm it. It reproduces TCAN-29's figures.

| Data rate | ISO-TP image rate (worst case stuffing, 63 B/frame) | Dash M7 782 kB | DataLogger 175 kB |
|---|---|---|---|
| Classic 500 kbit/s, 7 B/frame | 25.9 kB/s | 30.2 s | 6.8 s |
| FD 500k / 1 Mbit/s | 85 kB/s | 9.2 s | 2.1 s |
| FD 500k / 2 Mbit/s | 156 kB/s | 5.0 s | 1.1 s |
| FD 500k / 5 Mbit/s | 312 kB/s | 2.5 s | 0.6 s |

One FD 64-byte frame occupies the bus for about 405 us (2 Mbit/s data, worst stuffing) against 270 us for a worst-case classic frame; telemetry that is waiting would be delayed by at most one frame. Against 20 ms cycles and a 3-cycle stale rule (`docs/logging-rates.md`) that is negligible. Switching to FD would not by itself change the Dash's stale timeouts, because they are defined in message cycles, not bits. [derived / repo]

## 3. Can each existing node do FD?

| Node | Controller | FD? | Transceiver | Notes |
|---|---|---|---|---|
| **Ethanol** (RP2040 CAN Bus Feather) | MCP25625: external SPI controller with built-in transceiver | **No** | Inside the same chip, so it cannot be swapped | [verified] Adafruit guide, https://learn.adafruit.com/adafruit-rp2040-can-bus-feather : "The controller used is the MCP25625", "an MCP2515 with built-in transceiver", up to 1 Mbps, FD not mentioned. Datasheet DS20005282B (mirror), p.1 and section 3.0: "Stand-Alone CAN 2.0B Controller", "Implements CAN 2.0B (ISO11898-1)", "Up to 1 Mb/s"; section 3.0: "The CAN controller implements the CAN protocol Version 2.0B." The word FD does not appear anywhere in the datasheet text (searched). So: classic only [verified]; its transceiver is not specified for FD loop-delay symmetry (absence, [verified]). The repo already records "classic-only" (`2026-11-17-can-backbone-decisions.md`); that earlier note had the claim tagged [unverified]; it is now verified from the datasheet. |
| **DataLogger** (Teensy 4.1) | i.MX RT1062 FlexCAN: 3 controllers, only CAN3 (FlexCAN3, pins 30/31) is FD | **Yes on CAN3**, which is the one the schematic uses | MCP2562FD-E/P on the board (VIO pin, 3.3 V) | [verified] PJRC https://www.pjrc.com/store/teensy41.html : "3 CAN Bus (1 with CAN FD)", "A CAN transceiver chip must be added". Zephyr binding https://docs.zephyrproject.org/latest/build/dts/api/bindings/can/nxp,flexcan-fd.html : `nxp,flexcan-fd` is "a specialization of the NXP FlexCAN CAN controller with support for CAN FD", properties `bitrate-data`, `sample-point-data`; "CAN FD mode ... uses 64-byte sized MBs, resulting in fewer available MBs". The board really carries the FD part: `PCB/Datalogger/Datalogger.kicad_sch` property Value "MCP2562FD-E/P" (the KiCad library symbol is named MCP2562-E-P, but the part value and `PCB/Datalogger/to_buy.csv` say MCP2562FD) [verified: repo files]. FlexCAN maximum data rate and TDC limits: NXP RM not obtained; an NXP forum thread reports no communication at 8 Mbit/s on an RT1062 example [doc]. Firmware keeps CAN3 in classic mode (`can/datalogger.c`, backbone decisions) [repo]. |
| **Dash** (STM32H745I-DISCO, M4 runs CAN) | FDCAN1 on the M4 (TX PH13, RX PH14) | **Yes** | Not stated in UM2488 | [verified] RM0399 Rev 5 section 59.1 and 59.2: "compliant with ISO 11898-1: 2015 ... and CAN FD protocol specification version 1.0", "CAN FD with max. 64 data bytes supported". UM2488 has no CAN transceiver part number (`2026-11-22-tcan6-dash-m4-fdcan.md`); a forum lead says MCP2562FD, [unverified]. The FDCAN runs from the 25 MHz HSE (TCAN-6, measured) [repo]. With a 25 MHz kernel clock the data rates that come out as whole time quanta per bit are 5 Mbit/s (5 tq), 2.5 Mbit/s (10 tq), 1 Mbit/s (25 tq); exactly 2 Mbit/s is not available at prescaler 1, 2 or 4 (12.5, 6.25, 3.125 tq) [derived]. The M4's message RAM gives only 3 transmit buffers (TCAN-6 finding 5), a relevant limit for burst traffic [repo]. |
| **Future FD options for Ethanol** | MCP2518FD (external SPI controller) + a separate transceiver such as the MCP2562FD | Yes | The MCP2562FD, which is already in the repo and in the buy list | [verified] MCP2518FD datasheet DS20006027B, https://cdn.sparkfun.com/assets/8/a/c/b/5/MCP2518FD_datasheet.pdf : "Arbitration Bit Rate up to 1 Mbps", "Data Bit Rate up to 8 Mbps", "Conforms to ISO 11898-1:2015", "Up to 20 MHz SPI clock speed", modes "Mixed CAN 2.0B and CAN FD Mode" and "CAN 2.0B Mode". The Adafruit Feather M4 CAN (ATSAME51J19, built-in transceiver) page https://learn.adafruit.com/adafruit-feather-m4-can-express does not mention CAN FD, so whether its CAN block does FD is [unverified]. Each option is a board change on the safety node. |

MCP2562FD transceiver (DS20005284B, in `assets/datasheets/digital_dash/CANFD-MCP2562FDT.pdf`, read): "Optimized for CAN FD at 2, 5 and 8 Mbps Operation", "Maximum Propagation Delay: 120 ns", "Loop Delay Symmetry: -10%/+10% (2 Mbps)", guaranteed Loop Delay Symmetry "up to 5 Mbps" (description), table rows 8a to 8c for 2, 5 and 8 Mbps, "Implements ISO-11898-2 and ISO-11898-5". [verified] At 5 Mbit/s a bit is 200 ns against 120 ns maximum TXD-to-RXD delay, so the controller would need TDC; at 2 Mbit/s a bit is 500 ns [derived].

## 4. Cable, stub and termination limits at higher data-phase rates

What is documented:

- ISO 11898 as summarised by TI: maximum 1 Mbps, 40 m bus, 30 nodes, un-terminated stubs "recommended" at most 0.3 m, 120 ohm twisted pair terminated at both ends. SLLA270 (January 2008), https://www.ti.com/lit/an/slla270/slla270.pdf, section 4 and 4.1 (Table 1: 40 m at 1 Mbps, 100 m at 0.5 Mbps). [verified, but this is the 1993 classic standard]
- Stub rule of thumb: stub round-trip delay at most 1/3 of the transceiver's rise or fall time; 5 ns/m cable gives 1.33 m for a 40 ns edge, and slower edges allow longer stubs. SLLA270 section 4.8 ("1/3 of the line's critical length ... 5/3 m"), TI SLLA486C (May 2026), section 13, equation (3). [verified] "The ISO 11898-2 Standard specifies a maximum bus length of 40 meters, max speed of 1 Mbps, and maximum stub length of 0.3 meters" (SLLA486C, section 13).
- The data-phase limit is the bit-timing distortion of the transceivers and the controller's sample point, plus capacitance on the bus; the arbitration phase limit is loop delay plus twice the cable delay. SLLA486C section 8: "The maximum data rate during data-phase of CAN packet would be limited by the bit timing distortion introduced by the transceiver and by the controller's sampling point margin." [verified]
- The same note says the standard "places strict timing requirements on total loop delay and on pulse width distortion for FD data rates (2 Mbps and 5 Mbps)". [verified]
- The nominal 500 kbit/s arbitration phase is unchanged by FD, so the existing 500 kbit/s trunk rules keep applying, and FD adds only the data-phase constraint. [derived]

What is NOT documented here (do not guess): there is no number in the sources I read for the maximum stub length or trunk length at a 2 Mbit/s data phase. A CiA 2015 paper (Schreiner) and the Infineon white paper "The physical layer in the CAN FD world" were found by search but could not be read (404, certificate error, or compressed binary only), so any statement that ringing is the limit at 2 Mbit/s with multi-drop or star topologies is [doc] at best (search summary). CiA 601-4 (the FD signal-quality guideline) was not obtained. The car's actual trunk length, node count (3 now), stub lengths and terminator positions are not recorded anywhere in the repo (searched `docs/`). Hardware-todo items B5/B6 only say: exactly two 120 ohm terminators, cut the Feather's TERM jumper if it is not at an end [repo]. The measurable answer is a scope capture of the real bus at the proposed data rate, not a calculation.

## 5. Alternatives to FD for the flashing problem, and their cost

| Option | What it fixes | Cost / risk | Evidence |
|---|---|---|---|
| **Keep USB / ST-LINK / UF2 per node** (today) | Nothing is broken on the bus; the pain, if any, is physical access | Zero firmware work. Make the connector reachable (TCAN-27 keeps USB reachable). | [repo] TCAN-18 hardware-verified for the Teensy |
| **Bootloader over USB, one per node** | Same as above, no bus involvement | Teensy: done. Dash: ST-LINK already works. Ethanol: UF2 | [repo] |
| **Classic CAN ISO-TP bootloader, staged and resumable** | Updates installed nodes with no cable | Per node: custom receiver that stages blocks to a spare flash area, checks a CRC, then swaps. Dual slots need space: the Teensy has 8 MB flash [verified] PJRC, so A/B fits; the Dash M7 bank is 1 MB and the image is 0.4 to 0.8 MB (conflicting repo figures), so a second slot may not fit [derived/repo]; the Feather has 8 MB SPI flash [verified] Adafruit guide. A bad update of the Ethanol node removes the ethanol alert path, so its update must keep a recovery path (UF2 button) | Design below |
| **MCUboot + serial recovery** | Gives slot swap, image checks and a recovery mode | The Zephyr doc says serial recovery runs over UART or USB CDC ACM; "the page does not mention CAN at all". Swap: "swap-using-offset or swap-using-move are recommended"; "the two image slots must be contiguous"; scratch swap discouraged. So MCUboot would be used with USB/UART recovery, and a CAN transfer would still be custom code. [verified] https://docs.mcuboot.com/readme-zephyr.html . Whether MCUboot runs on the Teensy 4.1 (HalfKay boot flow) and on the RP2040 was not checked: [unverified] |
| **ST ROM bootloader over CAN (Dash)** | Ready-made CAN loader | AN3154 Rev 9 (Feb 2025) lists STM32F1, F2, F4, F7 and L4 in Table 1, not H7; classic CAN, starts at 125 kbps and can go to 1 Mbps with the speed command. H745 availability needs AN2606, which was not read. The dual-core M4/M7 layout makes it awkward anyway. [verified for AN3154; H745 support [unverified]] https://www.st.com/resource/en/application_note/an3154-can-protocol-used-in-the-stm32-bootloader-stmicroelectronics.pdf |
| **UDS-style flashing (ISO 14229 RequestDownload/TransferData) over ISO-TP** | Well-known procedure: session, erase, transfer in blocks, check, reset | Only the shape is borrowed (the standard text was not read), [unverified] details; ISO-TP itself is available in Zephyr (`isotp`) [verified] |
| **CAN FD** | Wire time only | Rework Ethanol, retime all nodes, retest. Saves about 25 s on the largest image | sections 1 to 3 |

Suggested staged-transfer design if the owner wants over-CAN update (design sketch only, nothing built):
- Maintenance mode: vehicle off (or a deliberate "update" command that only a single node accepts), bus otherwise quiet. Never during driving; the Ethanol ECU output never depends on CAN (backbone decisions [repo]), but the Dash alerts do.
- Dedicated high-numbered IDs (lower priority than telemetry and heartbeats), one request/response pair per node.
- 4 kB blocks, each one ISO-TP message; per-block CRC32; block number in the reply so a dropped block resumes at that block; an end-to-end CRC of the whole image; image flagged valid only after the check; old image kept until the new one boots and sends a heartbeat.
- Classic 500 kbit/s: Teensy image about 7 s plus erase and verify.

## 6. Knock sensor node (short note, not a design)

What it would measure: engine block vibration from a piezoelectric knock sensor, to report knock intensity per cylinder event.

Facts read:
- A Bosch Motorsport KS4-P knock sensor (datasheet, https://cdn.shopify.com/s/files/1/0057/7712/9587/files/Knock_Sensor_KS4-P_Datasheet_51_en_23176461835.pdf): "Measurement range 3 to 25 kHz", "Sensitivity at 5 kHz 26 +/- 8 mV/g", "Main resonance frequency 30 kHz", linearity within +/-10% from 5 to 15 kHz and 20 to 50% (rising) from 15 to 20 kHz. [verified; this is an example sensor, the car's sensor is unknown]
- TI TPIC8101 knock-sensor interface (datasheet SLIS110C, https://www.ti.com/lit/ds/symlink/tpic8101.pdf): dual channel, programmable gain, programmable band-pass filter, full-wave rectifier and integrator controlled by an INT/HOLD pin from the microcontroller; 10-bit ADC, sampling frequency 200 kHz (198 to 202 kHz); output readable over SPI or as an analog voltage; 3rd-order anti-alias filter with a cut-off of 35 to 55 kHz. [verified] This shows the standard architecture: analog band-pass, rectify, integrate in a crank-angle window, then read one number per window.
- Patent text summarised by search results gives 100 and 200 ksample/s DSP examples, a 4 to 22 kHz band and integration windows from before TDC to about 70 degrees after TDC. [doc] (patents are Tier 3 and were not read).

What follows:
- **Sample rate and DSP.** Resonance and signal content up to 25 to 30 kHz need a sampling rate well above 50 kHz; the sources use 100 to 200 kHz [verified: TPIC8101; doc: patents]. Done in firmware that means a fast ADC with DMA and a band-pass, rectifier and window integrator per cylinder (a DSP-style load). The alternative is to use a TPIC8101-class chip (or the ECU's own channel) and read one value per window. Which MCU: the Teensy 4.1 (600 MHz Cortex-M7, FPU) or the STM32H7 class have the headroom for firmware DSP; an RP2040 has no FPU. [unverified for any fit; no benchmark was run]
- **Data rate onto CAN.** Raw samples: 100 ksample/s at 2 bytes is 200 kB/s per sensor, which is more than the classic bus carries (about 26 to 36 kB/s) and more than FD at 2 Mbit/s carries (about 156 kB/s with ISO-TP) [derived]. So raw knock data can never go over TrackCAN, FD or not. A processed result (knock intensity per cylinder event, a few bytes) at four cylinders and 7000 rpm is 4 x 7000 / 120 = about 233 events/s, one classic frame each, which is under 7% of a classic bus (233 frames/s of 135 bits) [derived]. No FD needed. Logging raw waveform, if wanted, goes to an SD card on the node, not to the bus.
- **Needs a crank-angle reference.** The integration window is defined in crank degrees, so the node needs crank (and probably cam) position or the Dash_Engine RPM and a TDC reference. RPM capture is TCAN-7 and is not done. Without it the node can only report an RPM-blind vibration level.
- **Sharing the sensor with the ECU.** If the node taps the ECU's knock sensor wire, the same loading and voltage-shift risk applies as for the Defi gauge tap (open item in `2026-11-17-can-backbone-decisions.md`); a separate second sensor is the clean option. The ECU's own knock control is not replaced by this node. [repo / judgement]
- `docs/logging-rates.md` has no knock channel yet (the ticket says so). If it goes ahead it becomes its own ticket: sensor, node, PCB, CAN message, logging rate.

## 7. Absences and what I could not read

- Microchip's site returned 403 for the MCP25625 and MCP2515 datasheets; the MCP25625 text is a mirror (chipsmall) of DS20005282B, the MCP2518FD text is a SparkFun-hosted copy of DS20006027B.
- NXP i.MX RT1060 reference manual (FlexCAN chapter): not obtained. FlexCAN data-rate limits and TDC: not verified.
- Bosch CAN FD specification 1.0 itself: not fetched (Bosch's URL 404); the facts above come from Bosch's own iCC 2013 paper (read), CiA's page (read) and the STM32 RM (read). ISO 11898-1:2015, ISO 11898-2 and ISO 15765-2 texts are paywalled and were not read; for the physical layer only vendor application notes were read.
- Vector e-learning (404) and the NXP community reply (403) could not be loaded, so the claim that a classic controller sends an error frame for an FD frame is verified for the STM32 FDCAN in classic mode and only [doc] for the MCP25625.
- CiA 601-4, Schreiner 2015 and the Infineon FD physical-layer white paper: could not be read.
- UM2488 has no CAN transceiver part, connector pinout or termination (TCAN-6 finding). The Dash CAN connector pinout is still unverified.
- Real image sizes, real flash/erase times, real bus trunk and stubs: not measured.

## 8. Sources read this session

- Jira TCAN-32 and TCAN-29 (trackcan-ai.atlassian.net).
- Repo: `docs/journal/2026-11-17-can-backbone-decisions.md`, `2026-11-17-can-hardware-research.md`, `2026-11-22-tcan6-dash-m4-fdcan.md`, `2026-11-22-tcan18-teensy-usb-bootloader.md`, `docs/logging-rates.md`, `docs/user-todo/hardware-todo.md`, `can/ethanol.c` header, `PCB/Datalogger/Datalogger.kicad_sch`, `PCB/Datalogger/to_buy.csv`, `assets/datasheets/digital_dash/CANFD-MCP2562FDT.pdf` (DS20005284B).
- STMicroelectronics RM0399 Rev 5, section 59 (FDCAN), https://www.st.com/resource/en/reference_manual/rm0399-stm32h745755-and-stm32h747757-advanced-armbased-32bit-mcus-stmicroelectronics.pdf
- STMicroelectronics AN3154 Rev 9, https://www.st.com/resource/en/application_note/an3154-can-protocol-used-in-the-stm32-bootloader-stmicroelectronics.pdf
- Microchip MCP25625 DS20005282B (mirror), https://datasheet.chipsmall.com/MCP25625-E-SS/249627.pdf ; MCP2518FD DS20006027B (copy), https://cdn.sparkfun.com/assets/8/a/c/b/5/MCP2518FD_datasheet.pdf
- Bosch (Hartwich), "Bit Time Requirements for CAN FD", iCC 2013, https://www.bosch-semiconductors.com/media/ip_modules/pdf_2/papers/icc14_2013_paper_hartwich_1.pdf
- CiA, "CAN FD (flexible data rate) - The basic idea", https://www.can-cia.org/can-knowledge/can-fd-the-basic-idea
- TI SLLA270 (Jan 2008) https://www.ti.com/lit/an/slla270/slla270.pdf ; TI SLLA486C (May 2026) https://www.ti.com/document-viewer/lit/html/SLLA486A/GUID-66620DAB-AFC0-41A9-B934-92931CA2ED3D
- PJRC Teensy 4.1 https://www.pjrc.com/store/teensy41.html ; Zephyr `nxp,flexcan-fd` binding; Zephyr ISO-TP docs; MCUboot Zephyr readme https://docs.mcuboot.com/readme-zephyr.html
- Adafruit RP2040 CAN Bus Feather and Feather M4 CAN guides.
- Bosch Motorsport KS4-P datasheet; TI TPIC8101 datasheet SLIS110C.

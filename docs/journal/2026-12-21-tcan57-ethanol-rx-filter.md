# TCAN-57: Ethanol Node CAN receive acceptance filter (2026-12-21)

**Owner decision (2026-12-21):** keep the 0x500/0x501 PPS time sync on the bus (the Dash may use it), but the Ethanol Node ignores the whole 0x500-0x5FF block.
**Status:** firmware written, compiled (Pico SDK, Release, no warnings), host test passes. **Nothing is hardware-tested.** Not flashed.

Tags: `[verified]` read in the datasheet text this session, with section and page. `[derived]` worked out by hand from verified facts. `[unverified]` not sourced.

## Sources actually read

| Source | What it gave | Caveat |
|---|---|---|
| MCP25625 DS20005282B, full 90 pages, Wayback copy of ww1.microchip.com/downloads/en/DeviceDoc/20005282B.pdf (2019-03-02), real PDF, read in the TCAN-57 audit | Receive logic, RXM bits, rollover, overflow flow, config-mode rule, and the register chapter: Table 4-1 map, Registers 4-9/4-10 (RXB0CTRL/RXB1CTRL, p.37-38), 4-18 to 4-25 (RXFx and RXMx, p.43-45), 4-31 (EFLG), 4-34 (CANCTRL), WRITE = 0000 0010 | None for this change. The first mirror (datasheet.chipsmall.com/MCP25625-E-SS/249627.pdf) stops at page 25 and has no register chapter. |
| MCP2515 DS21801J (Microchip, 94 pages) | Cross-check of the same register layouts | Not the MCP25625; superseded by the row above. |

The register layouts used here are `[verified]` against the MCP25625 datasheet itself (audit 2026-12-21): RXFx addresses 00/04/08/10/14/18, RXMx 20/24, RXB0CTRL 60h (bits 6:5 RXM, bit 2 BUKT, bit 1 BUKT1 read-only copy, bit 0 FILHIT0), RXB1CTRL 70h (bits 6:5 RXM), RXFxSIDL EXIDE = bit 3, RXMxSIDL bits 4:2 unimplemented, filters POR "x", masks POR 0, Table 3-2 truth table (mask 0 = accept, mask 1 compares). Facts 1-8 below cite the MCP2515 pages; the MCP25625 text agrees (same register numbers 4-9..4-25, p.37-45; rollover MCP25625 §3.7.2.1 p.15; overflow §3.12.2.1 p.27 and Fig 3-7 flowchart p.18).

## Facts

1. `[verified]` Mask and filter registers can only be written in Configuration mode; they read back as all 0 in any other mode. MCP25625 §3.7.5.5 p.20; MCP2515 Registers 4-10 to 4-17 note 1 p.35-38. **Consequence: write and read back before switching to Normal mode.**
2. `[verified]` Messages are applied to RXB0's mask and filters first; only one filter match counts; RXB0 has priority. MCP25625 Fig 3-6 note p.17; MCP2515 §4.5.
3. `[verified]` RXM[1:0] = 00 receives "all valid messages ... that meet filter criteria"; "whether to receive standard or extended messages is determined by the EXIDE bit in the RXFxSIDL register". RXM = 11 turns masks and filters off. 01 and 10 are reserved / not recommended. MCP25625 §3.7.2.2 p.15; MCP2515 Register 4-1, §4.2.2 p.26-27.
4. `[verified]` RXFnSIDL bit 3 EXIDE: 1 = filter applies only to extended frames, 0 = only to standard frames. The mask registers have no EXIDE bit. MCP2515 Register 4-11, 4-15 p.35, 37.
5. `[verified]` With RXM = 00 and a standard-ID frame, the RXFnEID8/EID0 and RXMnEID8/EID0 bits are applied to **data bytes 0 and 1** of the frame. A mask EID of 0 makes them don't-care. MCP2515 Registers 4-12, 4-13, 4-16, 4-17 p.36-38. Both EID bytes of every slot are written 0.
6. `[verified]` **Power-on values: the filter registers RXFnSIDH/SIDL/EID are "R/W-x" (undefined). The mask registers RXMn are "R/W-0" (zero).** MCP2515 Registers 4-10 to 4-17 p.35-38. The task brief assumed unused filters default to 0. They do not: they are undefined until written, which is worse. A mask of 0 means "no bit is compared", so a mask left unwritten accepts every ID of its EXIDE type.
7. `[verified]` BUKT = 1 in RXB0CTRL: if RXB0 is full, the message "will roll over and be written to RXB1" "regardless of the acceptance criteria of RXB1" (it has already passed RXB0's). MCP25625 §3.7.2.1 p.15; MCP2515 Register 4-1 bit 2 p.27. RXB1CTRL has no BUKT bit.
8. `[verified]` Receive overflow: when a valid message passes the filters and its buffer still holds a message (RXnIF = 1) and (RXB0 only) BUKT = 0 or RXB1 is also full, the message is not stored and **RXnOVR (EFLG bit 7/6) is set**; "must be reset by MCU"; an interrupt on INT only if ERRIE = 1. MCP25625 Fig 3-7 p.18; MCP2515 §7.6.1 p.52, EFLG Register p.50,.
9. `[derived]` Overflow affects only the lost message and the flag. The datasheet text I read ties the error counters (REC/TEC), error frames and bus-off to protocol errors (§6, §7.6.2-7.6.6) and nowhere to RXnOVR. Report as an absence: **no verified statement that overflow cannot disturb transmit**; the datasheet just never links the two. Acknowledge: MCP25625 §2.4 p.7 (Normal mode "generates Acknowledge bits") and §3.7.1.1 p.15 (the MAB assembles every received message and filters only decide the transfer into RXBx) `[verified]` that filters sit after reception; no sentence ties ACK to buffer state, so ACK independent of overflow stays `[derived]`. Bench step 3 measures it.
10. `[repo]` Ethanol firmware polls every 5 ms (`CAN_TASK_PERIOD_MS`), nothing consumes received frames in `Ethanol_Node/` (no `tcan_rx_get`); `RXB0CTRL 0x64, RXB1CTRL 0x60` before this change (accept all). TCAN-50 journal: 544 new frames/s from GPS/IMU/sync.

## Which IDs the node may see

`can/trackcan.dbc` and `docs/can-id-registry.md`: 0x100 Dash_Engine, 0x200-0x203 DataLogger, 0x300 Ethanol_Data (own), 0x400 Logger_Control, **0x500-0x5E1 GPS/IMU/time (rejected)**, 0x600-0x6FF reserved for flashing (TCAN-71, kept accepted), 0x701-0x703 heartbeats, 0x7F0/0x7FF bench flood. Everything outside 0x500-0x5FF stays accepted, including IDs not assigned today.

## Design

Accept set = {0x000-0x4FF} + {0x600-0x7FF}. Look at SID10:8: values 0,1,2,3 (`0xx`), 4 (`100`), 6 (`110`), 7 (`111`) pass; 5 (`101`) is rejected. A whitelist cannot subtract a range, so cover the accept set with prefixes:

* RXB0, mask `0x400` (compare SID10 only): filter `0x000` -> `0xx` -> 0x000-0x3FF. RXF0 and RXF1 both = 0x000 (RXF1 is a duplicate; it exists in RXB0 and must not be left undefined).
* RXB1, mask `0x700` (compare SID10:8): RXF2 = 0x400 (0x400-0x4FF), RXF3 = 0x600 (0x600-0x6FF), RXF4 = 0x700 (0x700-0x7FF), RXF5 = 0x400 (duplicate).

Why one mask of `0x700` cannot do it alone: any single (mask, filter) pair accepts a block of 2^k IDs aligned on a prefix; the accept set is 7 of 8 eighths, which needs the three prefixes above (0xx, 100, 11x). Mask `0x600` for RXB1 would make `100` match 0x400-0x5FF (leak), which is why 0x400 needs the full 3-bit mask. `[derived]`

### Register values (hand computed; SIDH = ID>>3, SIDL = (ID&7)<<5, EXIDE = 0, EID8 = EID0 = 0)

| Reg | Address (SIDH, SIDL, EID8, EID0) | ID bits | SIDH | SIDL | Accepts |
|---|---|---|---|---|---|
| RXM0 | 0x20, 21, 22, 23 | 0x400 | 0x80 | 0x00 | mask for RXF0, RXF1 |
| RXM1 | 0x24, 25, 26, 27 | 0x700 | 0xE0 | 0x00 | mask for RXF2-5 |
| RXF0 | 0x00, 01, 02, 03 | 0x000 | 0x00 | 0x00 | 0x000-0x3FF (RXB0) |
| RXF1 | 0x04, 05, 06, 07 | 0x000 | 0x00 | 0x00 | duplicate of RXF0 |
| RXF2 | 0x08, 09, 0A, 0B | 0x400 | 0x80 | 0x00 | 0x400-0x4FF (RXB1) |
| RXF3 | 0x10, 11, 12, 13 | 0x600 | 0xC0 | 0x00 | 0x600-0x6FF |
| RXF4 | 0x14, 15, 16, 17 | 0x700 | 0xE0 | 0x00 | 0x700-0x7FF |
| RXF5 | 0x18, 19, 1A, 1B | 0x400 | 0x80 | 0x00 | duplicate of RXF2 |
| RXB0CTRL | 0x60 | RXM=00, BUKT=1 | 0x04 | | reads back 0x06 (BUKT1 copy, bit 1), checked with mask 0x64 |
| RXB1CTRL | 0x70 | RXM=00 | 0x00 | | checked with mask 0x60 |

Check of two bytes: 0x400 = 100 0000 0000b: ID[10:3] = 1000 0000 = 0x80, ID[2:0] = 000. 0x700 = 111 0000 0000b: ID[10:3] = 1110 0000 = 0xE0. 0x600: 1100 0000 = 0xC0.

### Boundary table (match = (ID xor filter) and mask = 0, filter EXIDE = 0 = frame is standard)

| ID | SID10:8 | RXB0 (mask 0x400, filter 0x000) | RXB1 (mask 0x700) | Result |
|---|---|---|---|---|
| 0x000 | 000 | (0x000^0x000)&0x400 = 0 match | | accepted RXB0 |
| 0x3FF | 011 | 0x3FF&0x400 = 0 match | | accepted RXB0 |
| 0x4FF | 100 | 0x4FF&0x400 = 0x400 no | 0x4FF^0x400 = 0x0FF, &0x700 = 0 match RXF2 | accepted RXB1 |
| 0x500 | 101 | 0x500&0x400 = 0x400 no | vs 0x400: 0x100 no; vs 0x600: 0x300 no; vs 0x700: 0x200 no | **rejected** |
| 0x501 | 101 | no | same as 0x500 (low bits masked, upper nibble decides) | **rejected** |
| 0x5FF | 101 | no | 0x5FF^0x400=0x1FF->0x100, ^0x600=0x1FF->0x100, ^0x700=0x2FF->0x200, none zero | **rejected** |
| 0x600 | 110 | 0x600&0x400 no | ^0x600 = 0 match RXF3 | accepted RXB1 |
| 0x7FF | 111 | no | ^0x700 = 0x0FF &0x700 = 0 match RXF4 | accepted RXB1 |
| extended, any | | filters have EXIDE = 0, frame is extended: no filter applies | | rejected |

Every standard ID 0x000-0x7FF is checked this way in the host test.

## The unused-filter trap

* RXF registers are undefined at power-on and RXM registers are 0 (fact 6). Left alone, RXM = 0 accepts every ID. So all 8 slots (2 masks + 6 filters, 32 registers) are written, and all are read back. No filter is "unused": RXF1 and RXF5 are deliberate duplicates of a valid pattern.
* A filter left at 0 matches only IDs whose masked bits are 0. Under RXM1 = 0x700 that is 0x000-0x0FF, inside the accept set, so harmless here, but only because of this mask. A stray nonzero value (for example 0x500) leaks the range. The host test checks both.
* EXIDE: set to 0 in every filter, so only standard frames match (the firmware drops extended frames anyway in `port_receive`). The mask registers have no EXIDE bit.

## Firmware change (`can/ethanol.c`, `can/ethanol_rx_filter.h`)

* All ID patterns, register addresses and CTRL values live in `can/ethanol_rx_filter.h`.
* Init order in `mcp_init` (unchanged, verified in the file): RESET, check CANSTAT = Configuration, write CNF, read back CNF2, `CANINTE = 0`, **new:** write and read back the 8 slots and both CTRL registers, then `CANCTRL = Normal`. The filters are therefore written and read in Configuration mode (fact 1). `mcp_init` is retried every 1 s on failure, so the filters are rewritten on a retry.
* Fail-safe on any readback mismatch: write RXM = 11 (`0x64`, `0x60`, the exact previous setup), keep going, **still enter Normal mode and transmit**. A bad filter costs only the old overflow risk, never the node's transmission and never the ECU output path (CAN code has no write path to the DAC; the filter touches only MCP receive registers). `ethanol_can_rx_filter_ok()` exposes the result; nothing calls it yet, because reporting it on the bus needs a DBC change (open item, below).
* Not changed: transmit path, polling rate, CNF, `CANINTE`, DAC/safety code, heartbeat content.

## Failure cases

| Case | Effect | Handled by |
|---|---|---|
| Filter write lost on SPI | Wrong accept set | readback (all 32 registers + 2 CTRL) -> accept-all fallback |
| Filter written in Normal mode by mistake | Writes ignored, reads 0 | order is fixed in `mcp_init`; readback would fail -> fallback |
| Mask unwritten (POR 0) | Accepts everything | all masks written and read back; host mutant covers it |
| A filter unwritten (POR undefined) | Can accept 0x500-0x5FF or lose IDs | all six written and read back; mutants cover it |
| EXIDE = 1 in a filter | Std frames lost, ext frames pass | host mutant |
| Mask bit dropped (0x600 vs 0x700) | 0x500 range leaks | host mutant |
| Chip reset at runtime (brown-out of the MCP only) | Filters back to undefined/0 | **not handled** (init runs once; same as CNF today) `[unverified]` |
| Rollover | RXB0-accepted frame lands in RXB1 | intended; filtered already |
| Overflow still possible | Accepted traffic > 2 frames per 5 ms | flag only (fact 8); the remaining existing traffic (about 100 frames/s) is below the 2 frames per 5 ms poll capacity `[derived from the registry cycle times]`; nothing in `Ethanol_Node/` reads the frames anyway |

## Tests

`can/tests/test_ethanol_rx_filter.c` (`ctest --test-dir build/can_tests`): an independent matcher written from the datasheet rule (knows nothing about the header), hand-literal register image, header constants compared against the literals, the boundary table, an exhaustive check of all 2048 standard IDs plus extended frames against "reject exactly 0x500-0x5FF", and mutants that must fail the exhaustive check: RXM1 = 0x600, RXM0 = 0, RXM1 unwritten, RXF5 = 0x500, RXF3 left 0, EXIDE on RXF3, EXIDE on RXF0/1, RXM0 = 0x100. Mutants detected: all 8. This tests the match model and the constants, **not the SPI path or the chip.**

## Not verified / open

1. (Closed in the audit) MCP25625 register chapter now read in the full datasheet.
2. Overflow does not affect transmission or ACK: not stated by the datasheet pages read (fact 9).
3. Nothing hardware-tested; the exact uf2 is not flashed.
4. A filter failure is only visible through `ethanol_can_rx_filter_ok()`, not on the bus. Adding a heartbeat bit means a DBC/registry change: owner decision.
5. MCP-only reset at runtime clears the filters (see failure cases).
6. The Dash and DataLogger still see the 0x500 traffic (TCAN-50 open question 4 is separate).

## Bench steps (owner)

1. Flash the Ethanol node. On a bench bus with a second node, send a normal frame, read back the filter registers over SWD or a debug print in Configuration mode, and compare with the table (this also verifies the MCP25625 register layout).
2. Flood 0x500 (and 0x501, 0x5E0, 0x5FF) at the full planned rate. Confirm: EFLG RX0OVR/RX1OVR stay 0, CANINTF RX0IF/RX1IF stay 0, `ethanol_can_rx_filter_ok()` is true, ethanol DAC output unchanged (scope on the ECU analog pin), heartbeat 0x703 and Ethanol_Data 0x300 keep their period.
3. Flood an accepted ID (0x7F0, 0x7FF bench flood) above 2 frames per 5 ms: confirm overflow is flag-only (heartbeats and DAC unaffected, no bus-off).
4. Send one frame each of 0x000, 0x4FF, 0x600, 0x6FF, 0x7FF and 0x400-0x401: confirm each sets RXnIF (arrives). Send 0x4FF, 0x600 at the same time as a 0x500 flood: confirm they still arrive.
5. Send an extended frame with 0x500 or 0x100 in the upper bits: confirm it does not arrive.
6. Force a mismatch (for example cut MISO briefly or temporarily corrupt one constant): confirm the node still transmits and falls back to accept-all.

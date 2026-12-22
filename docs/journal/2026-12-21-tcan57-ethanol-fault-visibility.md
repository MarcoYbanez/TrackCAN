# TCAN-57: Ethanol faults visible on the bus and on the Dash lamp (2026-12-21)

> Display part superseded by TCAN-73: no `ui_ETH_REG` lamp and no red box; see "Alerts" in `DigitalDash_Node/README.md`.

**Status:** firmware written and compiled (Ethanol, Dash M4 + M7, DataLogger), host tests and mutation check pass. **Nothing is hardware-tested, nothing flashed.**
Tags: `[verified]` read in the datasheet text (MCP25625 DS20005282B, Wayback copy of ww1.microchip.com/downloads/en/DeviceDoc/20005282B.pdf, fetched this session), `[derived]` worked out by hand, `[unverified]`.

## What was on the bus before

| Frame | Carried | Dash used |
|---|---|---|
| 0x300 Ethanol_Data (4 bytes, all 32 bits used) | content, fuel temp, State, Critical, OutputIsDefault, SignalValid, DacWarning, ResetRecent | content, State, Critical, OutputIsDefault, temp valid. **Not used: SignalValid, DacWarning, ResetRecent.** |
| 0x703 Heartbeat_Ethanol (2 bytes) | byte 0 = fault code 0..6 (whole byte), byte 1 = counter, 1 s | Decoded into `ethanol_fault_code` but **nothing displayed it**, and a stale heartbeat kept the old code |

The old Dash showed one red box for Critical, no frames, never seen, or output = default. It could not tell "no frames" from "node says fault", and the MCP receive state (filter fallback, overflow, controller reset) was invisible.

## Bus change (no new ID, byte compatible)

0x300 is full, so the free bits are in the heartbeat byte 0 (fault codes need only 4 bits):

| Bits | Signal | Meaning |
|---|---|---|
| 3:0 | FaultCode | was the whole `Status` byte, values 0..6 unchanged |
| 4 | RxFilterFault | acceptance filter could not be written and read back, node fell back to accept-all (TCAN-57) |
| 5 | RxOverflow | MCP25625 reported RX0OVR or RX1OVR; held 10 s after the last sighting |
| 6 | McpReinit | MCP25625 was found out of Normal mode and CAN init was re-run; held until power cycle |
| 7 | reserved, 0 | |

Compatibility: with no flag set the byte is identical to the old Status byte (fault code alone, bits 7:4 were always 0). The DBC signal `Status` is renamed `FaultCode`, so the generated C field `status` became `fault_code` (users updated: ethanol.c, dash.c, loopback source, tests). A Dash or logger that compares the whole byte would see 0x10/0x20/0x40 as an unknown code; the logger stores raw frames, so logs are unaffected. Length is still 2, so no length-mismatch rejection.

## Design: re-apply the filter after a controller reset

Facts `[verified]` from DS20005282B:
* RESET (pin or SPI instruction) "resets the internal registers to the default state, sets Configuration mode" (Table 5-1, section 3.14). CANSTAT OPMOD<2:0> = bits 7:5, 000 Normal, 100 Configuration (Register 4-35). Reset value of CANSTAT is 100-, of CANCTRL 1110 0111 (Table 4-2).
* Mask and filter registers can only be written in Configuration mode and read back as 0 otherwise (TCAN-57 journal fact 1). **So they cannot be verified periodically while running.** A periodic register compare was rejected for that reason.
* Therefore the runtime reset detector is CANSTAT: every 100 ms the CAN task reads CANSTAT; OPMOD != Normal means the controller lost its configuration (it is in Configuration mode, bit timing and filters gone, so it is also not transmitting). The task then runs the whole `mcp_init` again (RESET, CNF, filter write and readback, Normal mode), retrying every 1 s like at boot. `[derived]` that a chip-only reset or brown-out lands in this state, because the datasheet defines the reset result; brown-out behaviour of the VDD pins (section 6.5, undervoltage detection) was read but it does not say registers are cleared in every case, so the OPMOD check also catches a power glitch that leaves the chip in any non-Normal mode. A reset that leaves the chip in Normal mode with wrong filters cannot happen: every reset goes to Configuration mode.
* Overflow: EFLG (0x2D) bit 7 RX1OVR, bit 6 RX0OVR, set when a valid message arrives for a full buffer, "must be reset by MCU" (Register 4-31). The node reads EFLG every 100 ms and clears the two bits with BIT MODIFY mask 0xC0 value 0. Section 5.9 says a BIT MODIFY on a register that is not bit-modifiable forces mask FFh (a byte write); EFLG bits 5:0 are read-only so either way only bits 7:6 clear. Whether EFLG is shaded (bit-modifiable) in Table 4-1 could not be read from the text extraction `[unverified]`, the result is the same.
* Rule for the flag: seen in EFLG -> `RxOverflow` set; stays set for 10 s after the last sighting (`ETH_LINK_OVR_HOLD_MS`, ten heartbeats); a new sighting restarts the hold. 100 ms polling is far above what a flag that stays set until cleared needs, but means a flood is seen within 0.1 s. Counts are not carried (no free bits); the DataLogger records each heartbeat.

Cost: two 3-byte SPI reads per 100 ms in the low-priority CAN task (about 50 us of SPI at 1 MHz), nothing in the 5 ms poll, nothing in the safety/DAC tasks. `[derived]` There is no write path from this code to the DAC, the reader, or the ECU output.

Limits `[unverified]`: (1) the node does not know whether a chip reset happens during the 100 ms window with a frame in flight; (2) a stuck-in-fallback filter is only retried after a reset, not periodically (filters cannot be rewritten in Normal mode without leaving it, which would stop transmitting); (3) the datasheet still does not state that overflow leaves ACK and transmit alone (TCAN-57 fact 9); (4) a chip that stops answering in service is only caught if MISO reads high: the RP2040 pad default is pull-down enabled (`PADS_BANK0_GPIO0_PDE_RESET` = 1, `PUE_RESET` = 0, pico-sdk header, and `ethanol.c` sets no pull), so a dead or disconnected chip most likely reads 0x00 = OPMOD Normal and the runtime check does NOT see it. The boot check (expects Configuration mode) does. Either way a dead chip means no frames, which the Dash shows as STALE `[derived, unverified on hardware]`.

## Dash

State logic (`dash_ethanol_state`, `DigitalDash_Node/shared/dash_view.c`), priority STALE > FAULT > DEGRADED > NORMAL:

| State | Condition | Lamp user state |
|---|---|---|
| NO_DATA | no Ethanol_Data yet, inside the 2 s boot grace | dim |
| NORMAL | fresh data, none of the below | dim |
| DEGRADED | DacWarning, fault code 5 (watchdog reset since power-up), RxFilterFault, RxOverflow, McpReinit, or the heartbeat is stale or missing past the grace (status unknown) | 3 |
| FAULT | Critical, OutputIsDefault, SignalValid = 0, or fault code 1, 2, 3, 4, 6 (any other nonzero code too) | 2 (red, the existing "active") |
| STALE | Ethanol_Data stale, or never seen after the grace | 4 |

Owner direction (2026-12-21): the problem is shown on a **warning lamp** like the existing ones (hidden = the dim outline in the background, USER_1 cyan, USER_2 red), not in the box. The ethanol box now shows only the number, or `--` with no fresh data. Lamp states 3 and 4 need styles in SquareLine. No full-screen alert is added (policy still undecided).

**The SquareLine export has no ethanol lamp object.** The code hooks `ui_ETH_REG` as a weak symbol: absent = NULL. Until it exists, the old red box stands in for FAULT and STALE (so a fault is never invisible); once `ui_ETH_REG` is exported the box goes back to plain and the lamp takes over. Owner steps in SquareLine Studio:
1. Add an image object `ETH_REG` on Screen1 with an ethanol/fuel-drop icon, flag Hidden, same size and recolor setup as `CEL_REG` etc. (`UI/DigitalDash_480x272`, lamps 21x14 at y = -55).
2. Add its dim outline to the background image at that position (the other lamps' dim outlines are baked into `dash_bg2`).
3. On `ETH_REG` define recolor styles: USER_2 red (copy CEL_REG), **USER_3 (degraded)** and **USER_4 (stale)** in two other distinguishable colours (suggest amber and white or violet), each with recolor opa 255.
4. Re-export LVGL 9; the layout mismatch check (`dash_geometry`) may need its layout JSON regenerated.
`DASH_LAYOUT_VERSION` went 6 -> 7 (more fields in the snapshot): flash both Dash cores together.

## Tests

* `can/tests/test_ethanol_link.c`: EFLG latch, hold boundary, timer wrap, OPMOD rule, hand-computed values.
* `can/tests/test_trackcan.c`: heartbeat byte 0 values (0x03, 0x06, 0x10, 0x20, 0x40, 0x76); Dash decoding of every bit, reserved bit 7 ignored, stale/never heartbeat -> status lost with bits dropped, SignalValid/DacWarning decoded.
* `DigitalDash_Node/tests/test_dash_view.c`: state mapping for each input alone, all 15 fault codes, priorities, lamp user states.
* `scripts/test_trackcan_dbc.py` (independent cantools decoder): the four heartbeat bit patterns, 0x300 untouched.
* `scripts/mutation_check_eth_status.sh`: 29 deliberate bugs (masks, hold boundary, wrap, bit mapping, grace, every state condition, lamp numbers); all killed.
* Not covered by host tests: `ethanol.c` SPI path (`link_check`, reinit). It is compiled only.

## Bench steps (owner, nothing done)

1. Flash Ethanol, Dash (M4 and M7 together), DataLogger. Watch 0x703 on the bus: byte 0 = 0x00 normally.
2. Filter fallback: temporarily corrupt one `ETH_RX_*` constant (or cut MISO during init), reboot the node. Expect 0x703 byte 0 = 0x10, Dash lamp state 3 (DEGRADED), node still sends 0x300.
3. Overflow: flood 0x7F0 (accepted ID) above 2 frames per 5 ms. Expect byte 0 bit 5 (0x20) within 0.1 s, held 10 s after the flood stops, DAC output on the scope unchanged, 0x300 and 0x703 periods unchanged.
4. Controller reset: pulse the MCP RESET pin (GPIO18) with the node running. Expect a gap in 0x300 shorter than a second or two, then byte 0 bit 6 (0x40) set until power cycle, and (separately check) the filter works again: send 0x500 flood, RX0IF/RX1IF stay 0.
5. Unplug the Ethanol node: Dash lamp state 4 (STALE) after about 0.3 s (3 cycles of 100 ms), the box shows `--`.
6. Fault: unplug the flex-fuel sensor: Holding then Critical, FaultCode 1, SignalValid 0, lamp state 2.
7. Hold a recovered node: verify lamp goes dim once the flags clear (overflow after 10 s).

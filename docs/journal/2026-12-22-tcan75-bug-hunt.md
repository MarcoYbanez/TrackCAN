# 2026-12-22: TCAN-75 bug hunt on the 2026-12-21 firmware

Review by reading, plus host tests and builds. **Nothing ran on hardware.**

Scope: `DataLogger_Node/src/gpsimu/` and `src/lamps/`, the GPS/IMU additions to the SD logger and CAN TX, `can/ethanol.c` (RX filter, CANSTAT recovery, EFLG), the Dash ethanol state display.

## Fixed

**Time sync: a late 0x500 could stamp the next pair.** `go_sync_tx_done` accepted any 0x500 transmit report while a pair was waiting. With no ACK on the bus (other nodes unpowered) a 0x500 stays in a transmit mailbox or the CAN ring. After 0.5 s its pair is given up and about 1.1 s later the next starts; when the old frame finally leaves, its report stamped the new pair, so 0x501 carried the new `SyncSeq` with the transmit time of another frame. A receiver would take that as a valid time sync with an arbitrary error.
Fix: the CAN layer passes the sent frame's first data byte (`SyncSeq`) to `tx_done`, and `go_sync_tx_done` ignores a report whose sequence is not the waiting one. Host test in `test_gpsimu_out.c`; the new mutation in `mutation_check_gpsimu_out.py` is killed (112 of 112).

## Found, not changed

| Item | Why left |
|---|---|
| `sd_logger.c`: the stop path (`sd_logger_prepare_reboot`) does not write GPS/IMU records still in the ring | Deliberate reboot only; normally a few ms of data. Key-off loses up to the last sync anyway |
| Health counters in 0x5E1 / record 0x07 are truncated to u8, so 256 reads as 0 | The schema does not say wrap or saturate: owner or schema decision |
| The Dash ethanol box shows `--` for 100 % (two-digit box) | Display range: owner decision |
| A dead MCP25625 with MISO low reads as Normal mode and is not re-initialised | Already recorded in the TCAN-57 journal; the Dash shows STALE |

## Checked, no defect found

* GNSS UART overrun: the Zephyr LPUART interrupt handler clears the overrun flag after the callback, so reception does not stop.
* Lamp input on pin 24: `lpuart1`, which shares the pad, is disabled in the built devicetree.
* `ethanol.c`: CAN reinit runs in the low-priority CAN task and has no path to the DAC; register addresses and SPI commands match the TCAN-57 journal tables (datasheet not re-read here).
* Dash: state priority, heartbeat loss and boot grace match the TCAN-57 design.

## Not testable without hardware

* The changed glue (`can/datalogger.c` `tx_done`, `gpsimu_zephyr.c`) is compiled only. Bench: run with no other node for 10 s, connect one, and check that every 0x501 `SyncTxUs` follows its own 0x500.
* Thread timing and SPI sharing between the ADC and the IMU, SD stalls and power cuts, CAN bus-off recovery, the Ethanol reinit path and DAC output during it (scope).

## Checks run

Host tests: DataLogger 11/11, `can` 6/6, Ethanol 1/1, Dash 7/7, `scripts/test_*.py` all pass (DBC test with cantools in a temporary venv). Builds: DataLogger default and `gpsimu`, Dash M4 + M7 (live), Ethanol (Pico SDK).

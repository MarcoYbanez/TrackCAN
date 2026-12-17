# TrackCAN CAN ID registry

**Status:** written in TCAN-50 (2026-12-17). The project had no registry file: the rules below were **inferred** from the IDs already in
`can/trackcan.dbc`, `docs/journal/2026-11-17-can-backbone-decisions.md` and `scripts/check_datalogger_log.py` [repo]. They are not an owner decision
yet: **owner to confirm** (open question 1 in `docs/journal/2026-12-17-tcan50-gps-imu-can-schema.md`).
`scripts/test_trackcan_dbc.py` checks that this table and the DBC agree, so a new message cannot be added to one without the other.

## Rules

1. Standard 11-bit identifiers only (0x000 to 0x7FF), classic CAN, 8 bytes at most [repo: backbone decisions].
2. **A lower ID wins arbitration.** An ID's number is its priority. Order of importance used so far: engine data, then the DataLogger's own analog data,
   then the ethanol safety data, then control, then everything new, then heartbeats [repo].
3. The hundreds digit is the function block, not a node number alone. The blocks below are the existing practice.
4. A new message takes its ID from the free part of a block (or a new block, listed here), in the same commit that adds it to the DBC and to the table below.
5. IDs are never reused for a different layout. A layout change is a new ID (a receiver treats a frame of the wrong length as bad: `tcan_poll`).
6. 0x7F0 and 0x7FF belong to the bench flood generator and must never be assigned.

## Blocks

| Block | Use | Free |
|---|---|---|
| 0x100-0x1FF | Dash transmissions (0x100 engine) | 0x101-0x1FF |
| 0x200-0x2FF | DataLogger analog and status (0x200-0x203) | 0x204-0x2FF |
| 0x300-0x3FF | Ethanol Node (0x300) | 0x301-0x3FF |
| 0x400-0x4FF | control inputs (0x400 logging button) | 0x401-0x4FF |
| 0x500-0x5FF | **GPS/IMU and time (TCAN-50)**: 0x500 sync, 0x510 GNSS, 0x520 IMU, 0x5E0 diagnostics | 0x502-0x50F, 0x515-0x51F, 0x524-0x52F, 0x530-0x5DF, 0x5E2-0x5FF |
| 0x600-0x6FF | **reserved, not assigned**: bulk transfer and flashing (TCAN-29, proposed in TCAN-32 as "high IDs, lower priority than telemetry") | all |
| 0x700-0x7EF | heartbeats (0x701-0x703) | 0x700, 0x704-0x7EF |
| 0x7F0-0x7FF | bench tools only | none |

## Assigned IDs

| ID | Message | Sender | DLC | Cycle | Ticket |
|---|---|---|---|---|---|
| 0x100 | Dash_Engine | Dash | 4 | 20 ms | TCAN-1 |
| 0x200 | DataLogger_Analog | DataLogger | 6 | 100 ms | TCAN-1, TCAN-28 |
| 0x201 | DataLogger_Lights | DataLogger | 2 | 100 ms | TCAN-1 |
| 0x202 | DataLogger_Status | DataLogger | 1 | 200 ms | TCAN-20 |
| 0x203 | DataLogger_OilPressure | DataLogger | 2 | 20 ms | TCAN-28 |
| 0x300 | Ethanol_Data | Ethanol | 4 | 100 ms | TCAN-2 |
| 0x400 | Logger_Control | Controller | 1 | 100 ms | TCAN-20 |
| 0x500 | DataLogger_TimeSync | DataLogger | 8 | 1000 ms | TCAN-50 (layout provisional, TCAN-47) |
| 0x501 | DataLogger_TimeSyncFollowUp | DataLogger | 8 | 1000 ms | TCAN-50 (layout provisional, TCAN-47) |
| 0x510 | DataLogger_GnssFix | DataLogger | 8 | 100 ms | TCAN-50 |
| 0x511 | DataLogger_GnssLon | DataLogger | 8 | 100 ms | TCAN-50 |
| 0x512 | DataLogger_GnssMotion | DataLogger | 8 | 100 ms | TCAN-50 |
| 0x513 | DataLogger_GnssTime | DataLogger | 8 | 100 ms | TCAN-50 |
| 0x514 | DataLogger_GnssTiming | DataLogger | 8 | 100 ms | TCAN-50 |
| 0x520 | DataLogger_ImuAccel | DataLogger | 8 | 10 ms | TCAN-50 |
| 0x521 | DataLogger_ImuGyro | DataLogger | 8 | 10 ms | TCAN-50 |
| 0x522 | DataLogger_ImuAttitude | DataLogger | 8 | 50 ms | TCAN-50 |
| 0x523 | DataLogger_ImuTime | DataLogger | 8 | 100 ms | TCAN-50 |
| 0x5E0 | DataLogger_GpsImuStatus | DataLogger | 8 | 1000 ms | TCAN-50 |
| 0x5E1 | DataLogger_GpsImuCounters | DataLogger | 8 | 1000 ms | TCAN-50 |
| 0x701 | Heartbeat_Dash | Dash | 2 | 1000 ms | TCAN-1 |
| 0x702 | Heartbeat_DataLogger | DataLogger | 2 | 1000 ms | TCAN-1 |
| 0x703 | Heartbeat_Ethanol | Ethanol | 2 | 1000 ms | TCAN-1 |
| 0x7F0 | (bench) flood sequence | bench tool | - | - | TCAN-17 |
| 0x7FF | (bench) flood rate marker | bench tool | - | - | TCAN-17 |

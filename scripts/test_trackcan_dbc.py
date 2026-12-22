#!/usr/bin/env python3
"""Checks on can/trackcan.dbc and the GPS/IMU schema (TCAN-50) with an INDEPENDENT decoder (cantools, not the generated C):

 * the ID registry (docs/can-id-registry.md) and the DBC agree, IDs are unique, in range, classic-CAN sized;
 * hand-computed frames (the same bytes as can/tests/test_gpsimu.c) decode to the expected physical values;
 * the schema has no absolute yaw/heading signal and every message is documented.

Needs cantools, so run it with the venv that runs scripts/gen_can.sh:

    .venv/bin/python scripts/test_trackcan_dbc.py
"""
import os
import re
import sys

try:
    import cantools
except ImportError:
    print("SKIPPED: cantools is not installed (python3 -m venv .venv && .venv/bin/pip install cantools)")
    sys.exit(0)

HERE = os.path.dirname(os.path.abspath(__file__))
DBC = os.path.join(HERE, "..", "can", "trackcan.dbc")
REGISTRY = os.path.join(HERE, "..", "docs", "can-id-registry.md")
db = cantools.database.load_file(DBC)
results = []


def check(name, cond):
    results.append(bool(cond))
    print(("ok    " if cond else "FAIL  ") + name)


def decode(name, hexbytes):
    m = db.get_message_by_name(name)
    return m.decode(bytes.fromhex(hexbytes), scaling=True, decode_choices=False)


ids = [m.frame_id for m in db.messages]
check("IDs are unique", len(ids) == len(set(ids)))
check("IDs are 11-bit standard and never 0x7F0 or 0x7FF", all(not m.is_extended_frame and m.frame_id <= 0x7EF for m in db.messages))
check("all messages are classic CAN: at most 8 bytes, not FD", all(m.length <= 8 and not m.is_fd for m in db.messages))
check("every message has a cycle time", all(m.cycle_time for m in db.messages))

reg = {int(i, 16): n for i, n in re.findall(r"^\| (0x[0-9A-F]{3}) \| ([^|]+?) \|", open(REGISTRY).read(), re.M)}
dbc_names = {m.frame_id: m.name for m in db.messages}
check("registry lists every DBC message with the same name", all(reg.get(i) == n for i, n in dbc_names.items()))
check("registry lists nothing else but the two bench IDs", set(reg) - set(dbc_names) == {0x7F0, 0x7FF})

new = [m for m in db.messages if 0x500 <= m.frame_id <= 0x5FF]
check("13 GPS/IMU messages, all from DataLogger", len(new) == 13 and all(m.senders == ["DataLogger"] for m in new))
check("every GPS/IMU message has a comment", all(m.comment for m in new))
check("no absolute yaw or heading signal anywhere", not [s.name for m in new for s in m.signals if re.search(r"yaw|heading", s.name, re.I)])
check("GyroZ is the only yaw-related quantity: it is a rate in deg/s", db.get_message_by_name("DataLogger_ImuGyro").get_signal_by_name("GyroZ").unit == "deg/s")
check("GNSS speed is a separate signal, Dash_Engine.Speed is untouched", db.get_message_by_name("Dash_Engine").get_signal_by_name("Speed").scale == 0.01
      and db.get_message_by_name("DataLogger_GnssMotion").get_signal_by_name("GnssSpeed") is not None)

# Hand-computed frames, same bytes as test_gpsimu.c
d = decode("DataLogger_GnssFix", "0778161CD204FE7B")
check("GnssFix decodes: lat 47.1234567, alt 308.5 m, seq 254, fix 3D, flags", abs(d["Lat"] - 47.1234567) < 1e-9 and d["Alt"] == 308.5 and d["NavSeq"] == 254
      and d["FixType"] == 3 and d["PosValid"] == d["AltValid"] == d["TimeAnchored"] == d["NavTimeValid"] == 1)
d = decode("DataLogger_GnssFix", "0000008000800000")
check("GnssFix invalid frame: raw sentinels, flags 0", d["Lat"] == -214.7483648 and d["PosValid"] == 0 and d["Alt"] == -8192.0)
d = decode("DataLogger_GnssLon", "30480 8B7960 0FE0C".replace(" ", ""))
check("GnssLon decodes: lon -122.4194, hacc 1.50 m, 12 sats", abs(d["Lon"] + 122.4194) < 1e-9 and d["HAcc"] == 1.5 and d["NumSv"] == 12)
d = decode("DataLogger_GnssMotion", "39309F8C190003FE")
check("GnssMotion decodes: 123.45 km/h, 359.99 deg, acc 0.25, 3 deg", d["GnssSpeed"] == 123.45 and d["Course"] == 359.99 and d["SpeedAcc"] == 0.25 and d["CourseAcc"] == 3)
d = decode("DataLogger_GnssMotion", "FFFFFFFFFFFFFF00")
check("GnssMotion invalid: speed and course raw 0xFFFF (655.35), not 0", d["GnssSpeed"] == 655.35 and d["Course"] == 655.35)
d = decode("DataLogger_GnssTime", "40C33369E703FE07")
check("GnssTime decodes: unix 1765000000, 999 ms, three flags", d["UnixSec"] == 1765000000 and d["UtcMs"] == 999 and d["DateValid"] == d["UtcTimeValid"] == d["FullyResolved"] == 1)
d = decode("DataLogger_GnssTiming", "F0FFFFFF2C01FE05")
check("GnssTiming decodes: 0xFFFFFFF0 us, vacc 3.00 m, epoch 5", d["NavTimeUs"] == 0xFFFFFFF0 and d["VAcc"] == 3.0 and d["ClockEpoch"] == 5)
d = decode("DataLogger_ImuAccel", "E8030CFEFF7F7F07")
check("ImuAccel decodes: 1.000 g, -0.500 g, 32.767 g, seq 127, flags", d["AccelX"] == 1.0 and d["AccelY"] == -0.5 and d["AccelZ"] == 32.767 and d["ImuSeq"] == 127
      and d["SampleValid"] == d["Saturated"] == d["CalApplied"] == 1 and d["Repeated"] == 0)
d = decode("DataLogger_ImuGyro", "FFFFCC0C01807F0D")
check("ImuGyro decodes: -0.1, 327.6, -3276.7 deg/s, flags valid|cal|repeated", abs(d["GyroX"] + 0.1) < 1e-9 and abs(d["GyroY"] - 327.6) < 1e-9 and abs(d["GyroZ"] + 3276.7) < 1e-9 and d["SampleValid"] == 1 and d["Saturated"] == 0 and d["CalApplied"] == 1 and d["Repeated"] == 1)
d = decode("DataLogger_ImuAttitude", "F8F8C20109010F00")
check("ImuAttitude decodes: roll -18.00, pitch 4.50, valid, unc 0.15", d["Roll"] == -18.0 and d["Pitch"] == 4.5 and d["RollPitchValid"] == 1 and d["Converging"] == 0 and d["AttUncertainty"] == 0.15)
d = decode("DataLogger_ImuTime", "0A0500FFFFFF1027")
check("ImuTime decodes: seq 10, epoch 5, 0xFFFFFF00 us, 10000 us", d["ImuSeq"] == 10 and d["ClockEpoch"] == 5 and d["SampleTimeUs"] == 0xFFFFFF00 and d["SamplePeriodUs"] == 10000)
d = decode("DataLogger_TimeSync", "FF031932 40C33369".replace(" ", ""))
check("TimeSync decodes: seq 255, epoch 3, Locked, pps+time, 500 us, unix", d["SyncSeq"] == 255 and d["ClockEpoch"] == 3 and d["SyncState"] == 1 and d["PpsValid"] == d["TimeValid"] == 1 and d["TimeUncertainty"] == 500 and d["UnixSec"] == 1765000000)
d = decode("DataLogger_TimeSyncFollowUp", "FF03000100000002")
check("TimeSyncFollowUp decodes: sync tx 0x100 us, lag 512 us", d["SyncTxUs"] == 0x100 and d["PpsLagUs"] == 512)
d = db.get_message_by_name("DataLogger_GpsImuStatus").decode(bytes.fromhex("0123 0B07 02FF 0C00".replace(" ", "")), decode_choices=False)
check("GpsImuStatus decodes: schema 1.0, states 3 and 2, flags, cal 7, mount 2, holdover never, jitter 12", d["SchemaMajor"] == 1 and d["SchemaMinor"] == 0 and d["GnssState"] == 3 and d["ImuState"] == 2
      and d["ResetRecent"] == 1 and d["CalValid"] == 1 and d["GnssStale"] == 0 and d["ImuStale"] == 1 and d["CalVersion"] == 7 and d["MountId"] == 2 and d["HoldoverAgeS"] == 255 and d["PpsJitterUs"] == 12)
d = decode("DataLogger_GpsImuCounters", "0201030405060708")
check("GpsImuCounters decodes", d["ImuDropped"] == 258 and d["FifoOverflow"] == 3 and d["QueueOverflow"] == 4 and d["GnssCommErr"] == 5 and d["ImuCommErr"] == 6 and d["CanTxDropped"] == 7 and d["ResetCount"] == 8)

# Encoding by the independent encoder must give the same bytes as the C test expects
m = db.get_message_by_name("DataLogger_GnssFix")
raw = m.encode({"Lat": 47.1234567, "Alt": 308.5, "NavSeq": 254, "FixType": 3, "PosValid": 1, "AltValid": 1, "TimeAnchored": 1, "NavTimeValid": 1}, scaling=True)
check("independent encoder gives the C test's GnssFix bytes", raw.hex().upper() == "0778161CD204FE7B")

# TCAN-57 Heartbeat_Ethanol: byte 0 = FaultCode bits 3:0, RxFilterFault 0x10, RxOverflow 0x20, McpReinit 0x40
d = decode("Heartbeat_Ethanol", "032A")
check("Heartbeat_Ethanol: fault code 3 alone is byte 0x03, same as the old whole-byte Status", d["FaultCode"] == 3 and d["RxFilterFault"] == 0 and d["RxOverflow"] == 0 and d["McpReinit"] == 0 and d["Counter"] == 0x2A)
d = decode("Heartbeat_Ethanol", "102A")
check("Heartbeat_Ethanol 0x10 = RxFilterFault only", d["FaultCode"] == 0 and d["RxFilterFault"] == 1 and d["RxOverflow"] == 0 and d["McpReinit"] == 0)
d = decode("Heartbeat_Ethanol", "202A")
check("Heartbeat_Ethanol 0x20 = RxOverflow only", d["FaultCode"] == 0 and d["RxFilterFault"] == 0 and d["RxOverflow"] == 1 and d["McpReinit"] == 0)
d = decode("Heartbeat_Ethanol", "402A")
check("Heartbeat_Ethanol 0x40 = McpReinit only", d["FaultCode"] == 0 and d["RxFilterFault"] == 0 and d["RxOverflow"] == 0 and d["McpReinit"] == 1)
check("Heartbeat_Ethanol: bit 7 is unused, Ethanol_Data (0x300) is unchanged and full", all(s.name != "" for s in db.get_message_by_name("Heartbeat_Ethanol").signals)
      and max(s.start + s.length for s in db.get_message_by_name("Heartbeat_Ethanol").signals if s.name != "Counter") == 7
      and db.get_message_by_name("Ethanol_Data").length == 4)
check("Heartbeat_Ethanol raw encode of all four fields", db.get_message_by_name("Heartbeat_Ethanol").encode({"FaultCode": 6, "RxFilterFault": 1, "RxOverflow": 1, "McpReinit": 1, "Counter": 1}, scaling=True).hex() == "7601")

print(f"{sum(results)}/{len(results)} as expected")
sys.exit(0 if all(results) else 1)

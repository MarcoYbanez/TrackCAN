#!/usr/bin/env python3
"""Worst-case CAN bus load of the TrackCAN DBC plus the GPS/IMU schema (TCAN-50). ESTIMATE from a frame-length model, not a measurement.

    python3 -I scripts/can_bus_load.py            # print the tables
    python3 -I scripts/can_bus_load.py --check    # exit 1 if a budget is exceeded

Frame model (classic CAN, 11-bit ID), the same one docs/journal/2026-12-17-tcan32-can-fd-and-flashing.md uses:
    bits = 47 + 8n + floor((34 + 8n - 1) / 4)
47 = 44 fixed bits (SOF .. EOF) + 3 intermission, 8n data bits, and the last term is the worst-case stuff bits
over the 34 + 8n bits from SOF to the end of the CRC.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DBC = os.path.join(HERE, "..", "can", "trackcan.dbc")
BITRATE = 500_000
BUDGET_TOTAL = 0.50  # design budget for total worst-case load, an owner-changeable choice, not a standard
BUDGET_GPSIMU = 0.20  # the new schema alone
GPSIMU_IDS = range(0x500, 0x600)

# Rates the schema supports at most, Hz per frame ID. Anything not listed runs at its DBC cycle.
MAX_HZ = {
    0x510: 20, 0x511: 20, 0x512: 20, 0x513: 20, 0x514: 20,  # GNSS 20 Hz
    0x520: 200, 0x521: 200,  # processed IMU 200 Hz
    0x522: 20,  # roll/pitch
    0x523: 20,  # anchor with every 10th sample
}

# Planned traffic from docs/logging-rates.md: every channel of the owner's table at its top high-res rate, as its own 8-byte frame,
# WITHOUT the two rows this schema replaces (GPS 20 Hz and accelerometer 200 Hz). Hz.
PLANNED_OTHER_HZ = {
    "RPM": 100, "Boost/MAP": 100, "Throttle": 100, "AFR": 100, "Oil pressure": 100, "Fuel pressure": 100,
    "Coolant temp": 10, "Oil temp": 10, "Ethanol": 5, "DCCD lock command": 50,
}


def frame_bits(n):
    """Worst-case bits on the wire of one classic frame with n data bytes."""
    return 47 + 8 * n + (34 + 8 * n - 1) // 4


def read_dbc(path=DBC):
    """{id: (name, dlc, cycle_ms)} from the DBC text."""
    text = open(path).read()
    msgs = {int(i): (n, int(d)) for i, n, d in re.findall(r"^BO_ (\d+) (\w+): (\d+) ", text, re.M)}
    cyc = {int(i): int(c) for i, c in re.findall(r'^BA_ "GenMsgCycleTime" BO_ (\d+) (\d+);', text, re.M)}
    return {i: (n, d, cyc.get(i, 0)) for i, (n, d) in msgs.items()}


def load(rows):
    """rows: iterable of (frames_per_s, dlc). Returns (frames/s, bits/s, fraction of the bus)."""
    fps = sum(r for r, _ in rows)
    bps = sum(r * frame_bits(d) for r, d in rows)
    return fps, bps, bps / BITRATE


def scenario(msgs):
    """The four load figures. Messages with cycle 0 are not cyclic and are left out (none in the DBC today)."""
    old = [(1000 / c, d) for i, (n, d, c) in msgs.items() if i not in GPSIMU_IDS and c]
    nom = [(1000 / c, d) for i, (n, d, c) in msgs.items() if i in GPSIMU_IDS and c]
    mx = [(MAX_HZ.get(i, 1000 / c), d) for i, (n, d, c) in msgs.items() if i in GPSIMU_IDS and c]
    planned = [(hz, 8) for hz in PLANNED_OTHER_HZ.values()]
    return {"as_built": load(old), "new_nominal": load(nom), "new_max": load(mx), "planned_other": load(planned),
            "total": load(old + mx + planned)}


def report(msgs):
    s = scenario(msgs)
    out = ["| Traffic | frames/s | bits/s (worst case, stuffed) | load at 500 kbit/s |", "|---|---|---|---|"]
    for key, label in (("as_built", "Existing DBC messages, as built (DBC cycle times)"),
                       ("planned_other", "Planned: other channels of the logging table, 8-byte frames (TCAN-7 and later)"),
                       ("new_nominal", "GPS/IMU schema, nominal (GNSS 10 Hz, IMU 100 Hz)"),
                       ("new_max", "GPS/IMU schema, maximum (GNSS 20 Hz, IMU 200 Hz)"),
                       ("total", "TOTAL: as built + planned + GPS/IMU maximum")):
        fps, bps, frac = s[key]
        out.append(f"| {label} | {fps:.0f} | {bps:.0f} | {100 * frac:.1f} % |")
    return "\n".join(out), s


def main():
    msgs = read_dbc()
    text, s = report(msgs)
    print(text)
    print("\nPer new message (maximum rate):")
    for i in sorted(msgs):
        if i in GPSIMU_IDS:
            n, d, c = msgs[i]
            hz = MAX_HZ.get(i, 1000 / c)
            print(f"  0x{i:03X} {n:30s} dlc {d}  {hz:6.1f} Hz  {frame_bits(d)} bits  {hz * frame_bits(d):8.0f} bit/s  {100 * hz * frame_bits(d) / BITRATE:5.2f} %")
    ok = s["total"][2] <= BUDGET_TOTAL and s["new_max"][2] <= BUDGET_GPSIMU
    print(f"\nBudget: total <= {100 * BUDGET_TOTAL:.0f} %, GPS/IMU alone <= {100 * BUDGET_GPSIMU:.0f} %: {'OK' if ok else 'EXCEEDED'}")
    if "--check" in sys.argv and not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()

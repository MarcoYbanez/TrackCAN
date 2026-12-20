#!/usr/bin/env python3
"""Checks DataLogger SD logs (LOGnnnn.CSV) without trusting the firmware's own counters (TCAN-17, TCAN-19).

    python3 -I scripts/check_datalogger_log.py [--loopback] LOG0005.CSV [LOG0006.CSV ...]

One file is checked on its own. Several files are checked as ONE stream, in the order given (a rotated log): consecutive file numbers,
each later file says `continues=<previous file>`, and time, the heartbeat counter and the flood sequence carry on across each boundary.

Checks: the header; every line well formed; time never goes backwards by more than 2 ms (NOTE lines excepted: they are stamped when
written); the heartbeat counter (ID 0x702, second byte) never skips; in a loopback bench log every TX has its RX and every file says
it is bench data; a bench flood's sequence numbers have no gap. A gap is acceptable only if a `dropped=` NOTE says frames were dropped.
GPS/IMU record lines (`t_ms,REC,<type>,<len>,<hex>`, format 2, docs/log-format-gpsimu.md, TCAN-51) are accepted: every file that has one starts them with
a header record of format version 2, each has its type's length, a jump in the raw IMU or GNSS sequence needs a marker record (or a dropped= note), and a
daily file holds no raw IMU, the GNSS and processed IMU records at their intervals, and only whole GNSS epochs and IMU samples among raw CAN frames.
Exit code 0 = all checks passed. Standard library only.
"""
import os
import re
import sys
from collections import Counter

HEADER = "t_ms,dir,id,dlc,data"
FRAME = re.compile(r"^(\d+),(TX|RX),([0-9A-F]{3}),([0-8]),([0-9A-F]*)$")
NOTE = re.compile(r"^(\d+),NOTE,,,(.*)$")
FILE_NAME = re.compile(r"^(?:LOG(\d{4})|[DM](\d{7}))\.CSV$", re.IGNORECASE)  # old, daily, high-res
REC = re.compile(r"^(\d+),REC,([0-9A-F]{3}),(\d+),([0-9A-F]*)$")
REC_LEN = {0: 26, 1: 38, 2: 22, 3: 30, 4: 22, 5: 14, 6: 30, 7: 16}  # docs/log-format-gpsimu.md section 3
REC_DAILY_MS = {1: 1000, 3: 100}  # the daily interval of the GNSS epoch and processed IMU records; raw IMU (2) is not written in a daily log
ACCEL_FS_G = {2, 4, 8, 16}  # the ISM330DHCX ranges the log may carry; gyro +-4000 deg/s is NOT allowed: the CAN schema stops at +-3276.7 deg/s
GYRO_FS_DPS = {125, 250, 500, 1000, 2000}
IMU_MODELS = {0, 1}  # none, ISM330DHCX
# CAN frames that belong together share a sequence byte (can/trackcan.dbc): id -> byte. A daily log must keep or drop such a group whole.
GROUPS = {"gnss": {0x510: 6, 0x511: 6, 0x512: 7, 0x513: 6, 0x514: 6}, "imu": {0x520: 6, 0x521: 6}}
HEARTBEAT_ID = 0x702
# The daily mode's reduction, from docs/logging-rates.md (the owner's table), written out here independently of the firmware: 10 Hz for engine RPM
# (0x100) and oil pressure (0x203), 1 Hz for every other message. A daily log must never hold a message more densely than this.
DAILY_FAST_IDS = {0x100, 0x203}


def daily_interval_ms(fid):
    return 100 if fid in DAILY_FAST_IDS else 1000

JITTER_MS = 2  # two threads stamp a frame before queuing it: a step back of 1-2 ms is possible (bench flood only)
FLOOD_ID, FLOOD_MARK_ID = 0x7F0, 0x7FF  # bench flood generator: sequence number and rate-step marker
BENCH_PLAYER_IDS = {0x400, 0x100}  # the bench player writes Logger_Control and engine frames straight onto the bus: seen only as received


def parse(name, lines):
    """One file -> (records, notes, problems, recs). A record is (t, dir, id, dlc, data_hex); a note is (t, text); a rec is (t, type, payload bytes)."""
    records, notes, problems, recs = [], [], [], []
    if not lines or lines[0] != HEADER:
        problems.append(f"{name}: line 1 is not the header: {lines[0] if lines else '(empty file)'!r}")
    for n, line in enumerate(lines[1:], start=2):
        m = FRAME.match(line)
        if m:
            t, direction, fid, dlc, data = int(m[1]), m[2], int(m[3], 16), int(m[4]), m[5]
            if len(data) != 2 * dlc:
                problems.append(f"{name} line {n}: dlc {dlc} but {len(data) // 2} data bytes: {line!r}")
                continue
            records.append((t, direction, fid, dlc, data))
            continue
        m = NOTE.match(line)
        if m:
            notes.append((int(m[1]), m[2]))
            continue
        m = REC.match(line)
        if m:
            typ = int(m[2], 16)
            if REC_LEN.get(typ) != int(m[3]) or len(m[4]) != 2 * int(m[3]):
                problems.append(f"{name} line {n}: REC type {typ:03X} with length {m[3]} / {len(m[4]) // 2} data bytes: {line!r}")
                continue
            recs.append((int(m[1]), typ, bytes.fromhex(m[4])))
            continue
        problems.append(f"{name} line {n}: not a valid record (cut short?): {line!r}")
    return records, notes, problems, recs


def check_records(name, rec_lines, frames, notes):
    """The GPS/IMU record lines of ONE file. Gap rules across files are not checked (the first record of a file has no predecessor here)."""
    problems = []
    if not rec_lines:
        return problems
    daily = any(text.startswith("mode=daily") for _, text in notes)
    if rec_lines[0][1] != 0 or rec_lines[0][2][0] != 2:
        problems.append(f"{name}: the first GPS/IMU record is not a header record of format version 2")
    for _, typ, p in rec_lines:
        if typ == 6 and (p[3] not in ACCEL_FS_G or int.from_bytes(p[4:6], "little") not in GYRO_FS_DPS):
            problems.append(f"{name}: calibration record with sensor range accel {p[3]} g / gyro {int.from_bytes(p[4:6], 'little')} deg/s (gyro at most 2000 deg/s)")
            break
        if typ == 0 and p[24] not in IMU_MODELS:
            problems.append(f"{name}: header record with unknown IMU model {p[24]}")
            break
    explained = bool(rec_lines and any(typ == 5 and p[0] in (1, 2, 3, 5) for _, typ, p in rec_lines)) or any(t.startswith("dropped=") for _, t in notes)
    last_t, last_seq = {}, {}
    for t, typ, p in rec_lines:
        if daily:
            if typ == 2:
                problems.append(f"{name}: a daily log holds a raw IMU record (daily logs do not carry raw IMU)")
                break
            if typ in REC_DAILY_MS and typ in last_t and t - last_t[typ] < REC_DAILY_MS[typ] - JITTER_MS:
                problems.append(f"{name}: daily log has record type {typ:03X} twice within {t - last_t[typ]} ms (the reduction is {REC_DAILY_MS[typ]} ms)")
                break
            last_t[typ] = t
        else:
            key, seq, mod = (typ, int.from_bytes(p[0:2], "little"), 65536) if typ == 2 else (typ, p[0], 256) if typ == 1 else (None, 0, 1)
            if key is not None and key in last_seq and (seq - last_seq[key] - 1) % mod and not explained:
                problems.append(f"{name}: record type {typ:03X} sequence jumped {last_seq[key]} -> {seq} and the log has no marker or dropped= note (silent loss)")
                break
            if key is not None:
                last_seq[key] = seq
    if daily:  # whole epochs only: consecutive runs of one sequence number must hold every part, except the last run of the file (it may be cut)
        for grp, ids in GROUPS.items():
            runs, cur = [], None
            for t, direction, fid, dlc, data in frames:
                if fid in ids and dlc == 8:
                    seq = int(data[2 * ids[fid]:2 * ids[fid] + 2], 16)
                    if cur is None or cur[0] != seq:
                        cur = [seq, set()]
                        runs.append(cur)
                    cur[1].add(fid)
            for seq, parts in runs[:-1]:
                if parts != set(ids):
                    problems.append(f"{name}: daily log holds a partial {grp} epoch (sequence {seq}: {sorted(parts)}): an epoch must be kept or dropped whole")
                    break
    return problems


def check(files, loopback):
    """files: [(name, lines)] in stream order. Returns (problems, info)."""
    problems = []
    parsed = []
    for name, lines in files:
        recs, notes, probs, rec_lines = parse(name, lines)
        problems += probs
        parsed.append((name, recs, notes))
        problems += check_records(name, rec_lines, recs, notes)

    tx, rx = Counter(), Counter()
    heartbeat, seqs, marks, all_notes = [], [], [], []
    last_t, gaps_between = None, []
    for i, (name, recs, notes) in enumerate(parsed):
        all_notes += notes
        if loopback and not any("loopback" in text for _, text in notes):
            problems.append(f"{name}: a loopback log must say so in a NOTE line (every file)")
        if i > 0:
            previous = parsed[i - 1][0]
            want = f"continues={previous}"
            m_prev, m_cur = FILE_NAME.match(os.path.basename(previous)), FILE_NAME.match(os.path.basename(name))
            if m_prev and m_cur and int(m_cur[1] or m_cur[2]) != int(m_prev[1] or m_prev[2]) + 1:
                problems.append(f"{name}: not the next file after {previous}")
            if not any(text == want for _, text in notes):
                problems.append(f"{name}: no NOTE '{want}'")
            if recs and last_t is not None:
                gaps_between.append((previous, name, recs[0][0] - last_t))
        for t, direction, fid, dlc, data in recs:
            if last_t is not None and t + JITTER_MS < last_t:
                problems.append(f"{name}: time went backwards ({last_t} -> {t})")
            last_t = t if last_t is None else max(last_t, t)
            (tx if direction == "TX" else rx)[fid] += 1
            if direction == "TX" and fid == FLOOD_ID and dlc == 4:
                seqs.append((t, int(data, 16)))
            if direction == "TX" and fid == FLOOD_MARK_ID and dlc == 2:
                marks.append((t, int(data, 16)))
            if direction == "TX" and fid == HEARTBEAT_ID and dlc >= 2:
                heartbeat.append((t, int(data[2:4], 16)))

    dropped = [text for _, text in all_notes if text.startswith("dropped=")]
    # A daily file (NOTE mode=daily) is a reduced stream: about one frame per (direction, ID) per second. It is not expected to hold every frame, so
    # the continuity and pairing checks do not apply; what is checked instead is the reduction itself (no ID twice within a second).
    daily = any(text.startswith("mode=daily") for _, text in all_notes)
    if daily:
        seen_at = {}
        for name, recs, _ in parsed:
            for t, direction, fid, dlc, data in recs:
                key = (direction, fid)
                if key in seen_at and t - seen_at[key] < daily_interval_ms(fid) - JITTER_MS:
                    problems.append(f"{name}: daily log has {direction} {fid:03X} twice within {t - seen_at[key]} ms (the reduction is {daily_interval_ms(fid)} ms)")
                    break
                seen_at[key] = t
    info = {"tx": tx, "rx": rx, "notes": all_notes, "dropped": dropped, "last_t": last_t, "gaps": gaps_between, "seqs": seqs,
            "marks": marks, "lines": sum(len(lines) for _, lines in files)}

    hb_gaps = [(a, b) for (_, a), (_, b) in zip(heartbeat, heartbeat[1:]) if (b - a) % 256 != 1] if not daily else []
    if hb_gaps and not dropped:
        problems.append(f"heartbeat counter skipped {len(hb_gaps)} time(s), e.g. {hb_gaps[0][0]} -> {hb_gaps[0][1]}, "
                        "and the log never said frames were dropped (silent loss)")
    info["heartbeat_gaps_explained"] = len(hb_gaps) if dropped else 0
    if loopback and not daily:
        for fid in sorted(set(tx) | set(rx)):
            if fid in (FLOOD_ID, FLOOD_MARK_ID) or fid in BENCH_PLAYER_IDS:
                continue  # the bench flood is TX only by design, and the bench button RX only
            if abs(tx[fid] - rx[fid]) > 2 + (len(parsed) - 1) * 2:  # a rollover may split a TX from its RX
                problems.append(f"loopback ID {fid:03X}: {tx[fid]} TX but {rx[fid]} RX")
    if seqs and not daily:
        # Flood bench: every missing sequence number is a lost frame. It must have been counted (a dropped= NOTE), never silent. The
        # count starts from 0 only if the first file is the start of a run.
        starts_run = not any(text.startswith("continues=") for _, text in parsed[0][2])
        missing = sum(b - a - 1 for (_, a), (_, b) in zip(seqs, seqs[1:]) if b > a) + (seqs[0][1] if starts_run else 0)
        info["flood_missing"] = missing
        if missing and not dropped:
            problems.append(f"{missing} frames missing but the log never said frames were dropped (silent loss)")
    return problems, info


def read_lines(path):
    with open(path, newline="") as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()  # the final newline
    return lines


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    files = [(os.path.basename(p), read_lines(p)) for p in args]
    problems, info = check(files, "--loopback" in argv)

    print(f"{', '.join(n for n, _ in files)}: {info['lines']} lines in {len(files)} file(s), last t = {info['last_t']} ms")
    tx, rx = info["tx"], info["rx"]
    for fid in sorted(set(tx) | set(rx)):
        print(f"  ID {fid:03X}: {tx[fid]:6d} TX {rx[fid]:6d} RX")
    for t, text in info["notes"]:
        if not text.startswith(("start", "continues=", "mode=")):
            print(f"  NOTE at {t} ms: {text}")
    if info["gaps"]:
        worst = max(g for _, _, g in info["gaps"])
        print(f"  rollovers: {len(info['gaps'])}, time between the last record of a file and the first of the next: "
              f"min {min(g for _, _, g in info['gaps'])} ms, max {worst} ms")
    if info.get("heartbeat_gaps_explained"):
        print(f"  heartbeat gaps: {info['heartbeat_gaps_explained']}, explained by a dropped= note")
    if info["seqs"] and "flood_missing" in info:
        print(f"  flood: {len(info['seqs'])} frames, {info['flood_missing']} missing; rate steps: {[r for _, r in info['marks']]}")
    if info["dropped"]:
        print(f"  frames were dropped: {info['dropped'][-1]}")
    if problems:
        print(f"FAIL: {len(problems)} problem(s)")
        for p in problems[:15]:
            print("  -", p)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

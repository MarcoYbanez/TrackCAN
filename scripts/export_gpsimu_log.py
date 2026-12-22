#!/usr/bin/env python3
"""Exports a DataLogger log that holds GPS/IMU records (format 2, TCAN-51) to analysis-friendly CSV files. Standard library only.

    python3 -I scripts/export_gpsimu_log.py OUTDIR LOG0001.CSV [LOG0002.CSV ...] [--dbc can/trackcan.dbc]

Several files are read as ONE stream, in the order given (a rotated log). Writes into OUTDIR:
  gnss.csv, imu_proc.csv, imu_raw.csv   one row per record, with the MEASUREMENT time (sample_us on the producer clock, 64-bit unwrapped per
                                        clock_epoch), the UTC time derived from the time-sync records, and the sync metadata that produced it
  time.csv                              every time-sync record as written (PPS capture, UTC second, state, uncertainty, skew)
  can.csv                               the ordinary CAN lines, with the producer-clock time estimated from the nearest time record and the engine
                                        rpm and speed decoded from the DBC (Dash_Engine, 0x100)
  events.csv                            markers, notes, detected sequence gaps, clock-epoch changes, headers, incomplete epochs, truncated tails
Format: docs/log-format-gpsimu.md. A damaged line that is not the last line of its file makes the exit code 1 (the rows around it are still written).
A truncated LAST line (power cut) is reported as an event and is not an error. Exit 0 = clean, 1 = damaged, 2 = usage.
shortcut: the whole log is held in memory (30 MB file = about 400,000 lines), because UTC needs time records that may come after the sample; stream it
in two passes if a card of many files has to be exported at once.
"""
import csv
import os
import re
import struct
import sys

FMT = {  # type -> (name, struct format, length)
    0x00: ("header", "<BBBBBBBBIIIHBBBB"), 0x01: ("gnss", "<BBHBBIiihHHHHHBBIH"), 0x02: ("imu_raw", "<HBBIhhhhhhh"),
    0x03: ("imu_proc", "<BBBBBBIHhhhhhhhhH"), 0x04: ("time", "<BBBBBBIIIi"), 0x05: ("mark", "<BBBBHII"),
    0x06: ("cal", "<BBBBHHBBHIhhhII"), 0x07: ("health", "<BBHBBBBBBIH"),
}
LEN = {t: struct.calcsize(f) for t, (_, f) in FMT.items()}
HEADER = "t_ms,dir,id,dlc,data"
CAN = re.compile(r"^(\d+),(TX|RX),([0-9A-F]{3}),([0-8]),([0-9A-F]*)$")
NOTE = re.compile(r"^(\d+),NOTE,,,(.*)$")
REC = re.compile(r"^(\d+),REC,([0-9A-F]{3}),(\d+),([0-9A-F]*)$")
STATE = ["NoTime", "Locked", "Holdover", "Expired", "?", "?", "?", "?"]
MARK_KIND = {1: "imu_gap", 2: "imu_fifo_overflow", 3: "gnss_missing", 4: "gnss_incomplete", 5: "log_dropped", 6: "clock_step", 7: "sensor_state"}
SRC = {0: "gnss", 1: "imu_raw", 2: "imu_proc", 3: "logger"}
FIX = {0: "NoFix", 1: "DR", 2: "2D", 3: "3D", 4: "GNSS+DR", 5: "TimeOnly"}
QUALITY = ["NONE", "STORED", "REZERO_IMU", "REZERO_SPEED"]  # TCAN-48 ic_quality_t
IMU_MODEL = {0: "none", 1: "ISM330DHCX"}
ACCEL_UG = {2: 61, 4: 122, 8: 244, 16: 488}  # ug/LSB, DS13012 table 2 (as quoted in the TCAN-48 journal)
GYRO_MDPS8 = {125: 35, 250: 70, 500: 140, 1000: 280, 2000: 560}  # in units of 0.125 mdps/LSB: 4.375 ... 70 mdps. +-4000 is NOT allowed (the schema stops at +-3276.7)
I32, U32, I16, U16, U8 = -2 ** 31, 0xFFFFFFFF, -2 ** 15, 0xFFFF, 0xFF
SYNC_COLS = ["utc_unix_us", "time_state", "time_unc_us", "anchor_age_s", "utc_method"]


def parse_stream(files):
    """files: [(name, [lines])]. Returns (items, problems). item = dict(kind, file, line, t_ms, ...) in stream order."""
    items, problems = [], []
    for name, lines in files:
        if not lines or lines[0] != HEADER:
            problems.append(f"{name}: line 1 is not the header")
        last = len(lines)
        for n, line in enumerate(lines[1:], start=2):
            where = {"file": name, "line": n}
            m = CAN.match(line)
            if m and len(m[5]) == 2 * int(m[4]):
                items.append(dict(where, kind="can", t_ms=int(m[1]), dir=m[2], id=int(m[3], 16), dlc=int(m[4]), data=m[5]))
                continue
            m = NOTE.match(line)
            if m:
                items.append(dict(where, kind="note", t_ms=int(m[1]), text=m[2]))
                continue
            m = REC.match(line)
            if m and int(m[2], 16) in FMT and int(m[3]) == LEN[int(m[2], 16)] and len(m[4]) == 2 * LEN[int(m[2], 16)]:
                t = int(m[2], 16)
                items.append(dict(where, kind=FMT[t][0], t_ms=int(m[1]), v=struct.unpack(FMT[t][1], bytes.fromhex(m[4]))))
                continue
            if n == last:  # the last line of a file that was cut (power loss): not an error
                items.append(dict(where, kind="truncated", t_ms=None, text=line[:40]))
            else:
                problems.append(f"{name} line {n}: not a valid record: {line[:60]!r}")
    return items, problems


class Unwrap:
    """32-bit microsecond stamps to 64-bit, per clock_epoch (the epoch tag changes on a reboot or clock step, so the base is separate)."""

    def __init__(self):
        self.last = {}

    def __call__(self, epoch, x):
        if epoch not in self.last:
            self.last[epoch] = x
            return x
        prev = self.last[epoch]
        d = (x - (prev & U32) + 2 ** 31) % 2 ** 32 - 2 ** 31  # signed 32-bit difference
        ext = prev + d
        if ext > prev:
            self.last[epoch] = ext
        return ext


def build_anchors(items, unwrap):
    """epoch -> list of (pps_ext_us, unix_sec, skew_ppb, unc_us, state) sorted by pps_ext, from time records that say the time is valid."""
    anchors = {}
    for it in items:
        if it["kind"] != "time":
            continue
        epoch, sf, unc, hold, jit, sseq, pps, unix, wus, skew = it["v"]
        x = unwrap(epoch, pps)
        if (sf >> 4) & 1 and unix != U32:
            anchors.setdefault(epoch, []).append((x, unix, 0 if skew == I32 else skew, None if unc == U8 else unc * 10, sf & 7))
    for a in anchors.values():
        a.sort()
    return anchors


def sync_cols(anchors, epoch, x):
    """The UTC time of producer-clock x and the sync metadata behind it. Linear from the latest anchor at or before x (the first one when x is before
    them all): UTC = unix_sec + dx * (1 + skew_ppb * 1e-9), exact integer microseconds."""
    a = anchors.get(epoch)
    if not a:
        return {"utc_unix_us": "", "time_state": "none", "time_unc_us": "", "anchor_age_s": "", "utc_method": "none"}
    pick, method = a[0], "before_first_anchor"
    for cand in a:
        if cand[0] <= x:
            pick, method = cand, "ok"
        else:
            break
    px, unix, skew, unc, st = pick
    dx = x - px
    utc = unix * 1000000 + dx + (dx * skew) // 10 ** 9
    return {"utc_unix_us": utc, "time_state": STATE[st], "time_unc_us": "" if unc is None else unc, "anchor_age_s": round(abs(dx) / 1e6, 3),
            "utc_method": method}


def dbc_signals(path, frame_id):
    """[(name, start, length, signed, scale, offset)] of one message, little-endian only (every TrackCAN signal is)."""
    sigs, inside = [], False
    for line in open(path, errors="replace"):
        m = re.match(r"^BO_ (\d+) ", line)
        if m:
            inside = int(m[1]) == frame_id
            continue
        m = re.match(r"^\s*SG_ (\w+) : (\d+)\|(\d+)@1([+-]) \(([^,]+),([^)]+)\)", line)
        if inside and m:
            sigs.append((m[1], int(m[2]), int(m[3]), m[4] == "-", float(m[5]), float(m[6])))
    return sigs


def decode(sigs, data):
    raw = int.from_bytes(bytes.fromhex(data), "little")
    out = {}
    for name, start, ln, signed, scale, off in sigs:
        v = (raw >> start) & ((1 << ln) - 1)
        if signed and v >> (ln - 1):
            v -= 1 << ln
        out[name] = v * scale + off
    return out


def blank(v, bad):
    return "" if v == bad else v


def scaled(v, bad, k, nd):
    return "" if v == bad else round(v * k, nd)


def export(files, outdir, dbc):
    items, problems = parse_stream(files)
    unwrap = Unwrap()
    anchors = build_anchors(items, Unwrap())
    ev, rows = [], {"gnss": [], "imu_proc": [], "imu_raw": [], "time": [], "can": []}
    thinned, cal, last_epoch, last_seq, tmap = {}, {}, {}, {}, {}
    sigs = dbc_signals(dbc, 0x100) if dbc and os.path.exists(dbc) else []
    epoch_parts = {"seq": None, "parts": 0}
    uw_t = Unwrap()  # time-record unwrap for the can.csv mapping

    def event(it, name, source="", epoch="", seq="", count="", at_us="", detail=""):
        ev.append({"file": it["file"], "line": it["line"], "t_ms": it["t_ms"], "event": name, "source": source, "clock_epoch": epoch, "seq": seq,
                   "count": count, "at_us": at_us, "detail": detail})

    def seq_check(it, stream, epoch, seq, mod, source):
        """A sequence jump in a log that is not thinned is a lost record: reported (a marker record may explain it, they are separate rows)."""
        if epoch in (None,):
            return
        key = (stream, epoch)
        if key in last_seq and not thinned.get(it["file"], False):
            skipped = (seq - last_seq[key] - 1) % mod
            if skipped:
                event(it, "detected_gap", source, epoch, (last_seq[key] + 1) % mod, skipped)
        last_seq[key] = seq

    def epoch_check(it, stream, epoch):
        if stream in last_epoch and last_epoch[stream] != epoch:
            event(it, "clock_epoch_change", stream, epoch, detail=f"{last_epoch[stream]}->{epoch}")
        last_epoch[stream] = epoch

    for it in items:
        k, v = it["kind"], it.get("v")
        base = {"file": it["file"], "line": it["line"], "t_write_ms": it["t_ms"]}
        if k == "note":
            event(it, "note", detail=it["text"])
        elif k == "truncated":
            event(it, "truncated_tail", detail=it["text"])
        elif k == "header":
            fv, sch, epoch, sf, unc, calv, mount, fl, wus, unix, uis, odr, gr, pr, model, _r = v
            thinned[it["file"]] = bool(fl & 2)
            event(it, "header", epoch=epoch, detail=f"format={fv} schema={sch & 15}.{sch >> 4} state={STATE[sf & 7]} cal={calv} mount={mount} "
                  f"raw_imu={fl & 1} thinned_daily={(fl >> 1) & 1} continued={(fl >> 2) & 1} unix={blank(unix, U32)} imu={IMU_MODEL.get(model, model)} imu_odr={odr} gnss_hz={gr} imu_proc_hz={pr}")
            if fv != 2:
                problems.append(f"{it['file']} line {it['line']}: format version {fv}, this exporter reads 2")
        elif k == "cal":
            calv, mount, fl, afs, gfs, odr, filt, _r, gd, crc, b0, b1, b2, rz_us, per = v
            ok_range = afs in ACCEL_UG and gfs in GYRO_MDPS8
            cal = {"accel_ug": ACCEL_UG.get(afs) if ok_range else None, "gyro_mdps8": GYRO_MDPS8.get(gfs) if ok_range else None, "quality": QUALITY[(fl >> 2) & 3]}
            event(it, "cal", detail=f"cal_version={calv} mount={mount} valid={fl & 1} applied={(fl >> 1) & 1} quality={cal['quality']} rezero_pending={(fl >> 4) & 1} "
                  f"accel_fs_g={afs} gyro_fs_dps={gfs} odr_hz={odr} filter={filt} group_delay_us={gd} params_crc={crc:08X} "
                  f"gyro_bias_dps={'/'.join('?' if b == I16 else f'{b * 0.01:.2f}' for b in (b0, b1, b2))} rezero_us={rz_us} period_mticks={per}")
            if not ok_range:  # +-4000 deg/s or an unknown range: never converted, never silently scaled
                event(it, "illegal_range", detail=f"accel_fs_g={afs} gyro_fs_dps={gfs}")
                problems.append(f"{it['file']} line {it['line']}: sensor range accel {afs} g / gyro {gfs} deg/s is not allowed (gyro at most 2000 deg/s)")
        elif k == "health":
            gs, fl, imud, fifo, qo, gce, ice, ctd, rc, ld, _r = v
            event(it, "health", detail=f"gnss_state={gs & 15} imu_state={gs >> 4} flags={fl} imu_dropped={imud} fifo_overflow={fifo} queue_overflow={qo} "
                  f"gnss_comm_err={gce} imu_comm_err={ice} can_tx_dropped={ctd} reset_count={rc} log_dropped={ld}")
        elif k == "mark":
            kind, src, epoch, _r, fs, cnt, at = v
            event(it, MARK_KIND.get(kind, f"mark{kind}"), SRC.get(src, src), epoch, fs, cnt, at)
        elif k == "time":
            epoch, sf, unc, hold, jit, sseq, pps, unix, wus, skew = v
            xp, xw = uw_t(epoch, pps), uw_t(epoch, wus)
            tmap = {"file": it["file"], "epoch": epoch, "t_ms": it["t_ms"], "wus": xw}
            epoch_check(it, "time", epoch)
            rows["time"].append(dict(base, clock_epoch=epoch, sync_seq=sseq, state=STATE[sf & 7], pps_valid=(sf >> 3) & 1, time_valid=(sf >> 4) & 1,
                                     time_unc_us=blank(unc, U8) if unc == U8 else unc * 10, holdover_age_s=blank(hold, U8), pps_jitter_us=blank(jit, U8),
                                     pps_capture_us=xp, unix_sec=blank(unix, U32), write_us=xw, skew_ppb=blank(skew, I32)))
        elif k == "gnss":
            seq, epoch, fl, tf, nsv, nt, lat, lon, alt, hacc, vacc, spd, crs, sacc, cacc, _r, unix, utcms = v
            epoch_check(it, "gnss", epoch)
            seq_check(it, "gnss", epoch, seq, 256, "gnss")
            inc = (fl >> 15) & 1
            ok = lambda b: not inc and (fl >> b) & 1  # a partial epoch exports no measurement at all
            x = unwrap(epoch, nt)
            row = dict(base, clock_epoch=epoch, nav_seq=seq, fix_type=FIX.get(fl & 7, "?"), incomplete=inc, nav_time_us=x,
                       time_anchored=(fl >> 5) & 1, nav_time_valid=(fl >> 6) & 1,
                       lat_deg=round(lat * 1e-7, 7) if ok(3) and lat != I32 else "", lon_deg=round(lon * 1e-7, 7) if ok(3) and lon != I32 else "",
                       alt_m=round(alt * 0.25, 2) if ok(4) and alt != I16 else "", hacc_m=round(hacc * 0.01, 2) if ok(9) and hacc != U16 else "",
                       vacc_m=round(vacc * 0.01, 2) if ok(10) and vacc != U16 else "", num_sv=nsv if ok(11) and nsv != U8 else "",
                       speed_kmh=round(spd * 0.01, 2) if ok(7) and spd != U16 else "", course_deg=round(crs * 0.01, 2) if ok(8) and crs != U16 else "",
                       speed_acc_kmh=round(sacc * 0.01, 2) if ok(12) and sacc != U16 else "", course_acc_deg=cacc if ok(13) and cacc != U8 else "",
                       utc_valid=1 if ok(14) else 0, unix_sec=unix if ok(14) and unix != U32 else "", utc_ms=utcms if ok(14) and utcms != U16 else "",
                       date_valid=tf & 1, tod_valid=(tf >> 1) & 1, fully_resolved=(tf >> 2) & 1)
            row.update(sync_cols(anchors, epoch, x) if (fl >> 6) & 1 else {c: "" for c in SYNC_COLS})
            rows["gnss"].append(row)
            if inc:
                event(it, "gnss_incomplete_epoch", "gnss", epoch, seq)
        elif k == "imu_proc":
            seq, epoch, fl, af, calv, _r, st, per, ax, ay, az, gx, gy, gz, roll, pitch, unc = v
            epoch_check(it, "imu_proc", epoch)
            seq_check(it, "imu_proc", epoch, seq, 256, "imu_proc")
            x = unwrap(epoch, st)
            a_ok, g_ok = fl & 1, (fl >> 1) & 1
            row = dict(base, clock_epoch=epoch, imu_seq=seq, sample_us=x, period_us=blank(per, U16), cal_version=calv, cal_quality=cal.get("quality", ""),
                       accel_valid=a_ok, gyro_valid=g_ok, accel_sat=(fl >> 2) & 1, gyro_sat=(fl >> 3) & 1, cal_applied=(fl >> 4) & 1, repeated=(fl >> 6) & 1,
                       ax_g=scaled(ax, I16, 0.001, 3) if a_ok else "", ay_g=scaled(ay, I16, 0.001, 3) if a_ok else "", az_g=scaled(az, I16, 0.001, 3) if a_ok else "",
                       gx_dps=scaled(gx, I16, 0.1, 1) if g_ok else "", gy_dps=scaled(gy, I16, 0.1, 1) if g_ok else "", gz_dps=scaled(gz, I16, 0.1, 1) if g_ok else "",
                       att_valid=af & 1, converging=(af >> 1) & 1, roll_deg=scaled(roll, I16, 0.01, 2) if af & 1 else "",
                       pitch_deg=scaled(pitch, I16, 0.01, 2) if af & 1 else "", att_unc_deg=scaled(unc, U16, 0.01, 2) if af & 4 else "")
            row.update(sync_cols(anchors, epoch, x))
            rows["imu_proc"].append(row)
        elif k == "imu_raw":
            seq, epoch, fl, st, a0, a1, a2, g0, g1, g2, tmp = v
            epoch_check(it, "imu_raw", epoch)
            seq_check(it, "imu_raw", epoch, seq, 65536, "imu_raw")
            x = 0 if (fl >> 2) & 1 else unwrap(epoch, st)  # an untimed sample has no time: it must not move the unwrapping
            au, gm = cal.get("accel_ug"), cal.get("gyro_mdps8")
            untimed = (fl >> 2) & 1
            row = dict(base, clock_epoch=epoch, raw_seq=seq, sample_us="" if untimed else x, saturated=fl & 1, overflow_before=(fl >> 1) & 1,
                       untimed=untimed, gyro_settling=(fl >> 3) & 1, cal_quality=cal.get("quality", ""),
                       ax_raw=a0, ay_raw=a1, az_raw=a2, gx_raw=g0, gy_raw=g1, gz_raw=g2, temp_raw=tmp,
                       ax_g=round(a0 * au / 1e6, 6) if au else "", ay_g=round(a1 * au / 1e6, 6) if au else "", az_g=round(a2 * au / 1e6, 6) if au else "",
                       gx_dps=round(g0 * gm * 0.000125, 4) if gm else "", gy_dps=round(g1 * gm * 0.000125, 4) if gm else "", gz_dps=round(g2 * gm * 0.000125, 4) if gm else "")
            row.update({c: "" for c in SYNC_COLS} if untimed else sync_cols(anchors, epoch, x))
            rows["imu_raw"].append(row)
        elif k == "can":
            row = dict(base, dir=it["dir"], id=f"{it['id']:03X}", dlc=it["dlc"], data=it["data"], t_us_est="", utc_unix_us="", rpm="", speed_kmh="")
            if tmap.get("file") == it["file"]:  # t_ms restarts at boot, so never another file's record. Producer-clock time of a CAN line: the nearest earlier time record ties its t_ms (uptime) to the producer clock
                x = tmap["wus"] + (it["t_ms"] - tmap["t_ms"]) * 1000
                row["t_us_est"] = x
                row["utc_unix_us"] = sync_cols(anchors, tmap["epoch"], x)["utc_unix_us"]
            if it["id"] == 0x100 and sigs and it["dlc"] == 4:
                d = decode(sigs, it["data"])
                row["rpm"], row["speed_kmh"] = d.get("Rpm", ""), round(d.get("Speed", 0), 2)
            rows["can"].append(row)
            # a GNSS epoch seen as raw CAN frames (a received one): all five parts must carry the same NavSeq, or it is incomplete, never merged
            if 0x510 <= it["id"] <= 0x514 and it["dlc"] == 8:
                s = bytes.fromhex(it["data"])[7 if it["id"] == 0x512 else 6]
                if epoch_parts["seq"] != s:
                    if epoch_parts["seq"] is not None and epoch_parts["parts"] != 0x1F:
                        event(it, "can_gnss_epoch_incomplete", "can", "", epoch_parts["seq"], detail=f"parts=0x{epoch_parts['parts']:02X}")
                    epoch_parts = {"seq": s, "parts": 0}
                epoch_parts["parts"] |= 1 << (it["id"] - 0x510)
    os.makedirs(outdir, exist_ok=True)
    write = lambda name, cols, data: _write(os.path.join(outdir, name), cols, data)
    sc = SYNC_COLS
    b = ["file", "line", "t_write_ms"]
    write("gnss.csv", b + ["clock_epoch", "nav_seq", "fix_type", "incomplete", "nav_time_us", "time_anchored", "nav_time_valid", "lat_deg", "lon_deg", "alt_m",
                           "hacc_m", "vacc_m", "num_sv", "speed_kmh", "course_deg", "speed_acc_kmh", "course_acc_deg", "utc_valid", "unix_sec", "utc_ms",
                           "date_valid", "tod_valid", "fully_resolved"] + sc, rows["gnss"])
    write("imu_proc.csv", b + ["clock_epoch", "imu_seq", "sample_us", "period_us", "cal_version", "cal_quality", "accel_valid", "gyro_valid", "accel_sat", "gyro_sat", "cal_applied",
                               "repeated", "ax_g", "ay_g", "az_g", "gx_dps", "gy_dps", "gz_dps", "att_valid", "converging", "roll_deg", "pitch_deg", "att_unc_deg"] + sc,
          rows["imu_proc"])
    write("imu_raw.csv", b + ["clock_epoch", "raw_seq", "sample_us", "saturated", "overflow_before", "untimed", "gyro_settling", "cal_quality", "ax_raw", "ay_raw", "az_raw", "gx_raw",
                              "gy_raw", "gz_raw", "temp_raw", "ax_g", "ay_g", "az_g", "gx_dps", "gy_dps", "gz_dps"] + sc, rows["imu_raw"])
    write("time.csv", b + ["clock_epoch", "sync_seq", "state", "pps_valid", "time_valid", "time_unc_us", "holdover_age_s", "pps_jitter_us", "pps_capture_us",
                           "unix_sec", "write_us", "skew_ppb"], rows["time"])
    write("can.csv", b + ["dir", "id", "dlc", "data", "t_us_est", "utc_unix_us", "rpm", "speed_kmh"], rows["can"])
    write("events.csv", ["file", "line", "t_ms", "event", "source", "clock_epoch", "seq", "count", "at_us", "detail"], ev)
    return problems, {k: len(r) for k, r in rows.items()} | {"events": len(ev)}


def _write(path, cols, data):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(data)


def read_lines(path):
    with open(path, newline="", errors="replace") as f:  # a power cut can leave garbage bytes
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def main(argv):
    args = argv[1:]
    dbc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "can", "trackcan.dbc")
    if "--dbc" in args:
        i = args.index("--dbc")
        dbc = args[i + 1]
        del args[i:i + 2]
    if len(args) < 2:
        print(__doc__)
        return 2
    problems, counts = export([(os.path.basename(p), read_lines(p)) for p in args[1:]], args[0], dbc)
    print("rows: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    for p in problems[:15]:
        print("  -", p)
    print("PASS" if not problems else f"FAIL: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

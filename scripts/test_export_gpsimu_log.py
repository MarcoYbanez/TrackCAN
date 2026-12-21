#!/usr/bin/env python3
"""Tests for export_gpsimu_log.py (TCAN-51). Expected values were computed by hand (arithmetic in the comments); the record bytes are the same
vectors as DataLogger_Node/tests/test_logger_records.c.

    python3 -I scripts/test_export_gpsimu_log.py
"""
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EXPORT = os.path.join(HERE, "export_gpsimu_log.py")
DBC = os.path.join(HERE, "..", "can", "trackcan.dbc")
H = "t_ms,dir,id,dlc,data"
V_HDR = "02015A19030702057856341240C3336990D0030041030A680100"
V_GN = "095AFB7F070CC0C62D000778161C304808B7D2049600DC00F10350461900050049C33369F401"
V_RAW = "34125A0900093D00640038FF00200500FAFF0700C409"
V_PR = "4D5A33050400404B4C0010270C00DEFFE8030F00F0FF1100FA0083FF1E00"
V_TM = "5A190300022900093D0049C33369F40A3D006A79FEFF"
V_MK = "01015A0002014D000000808D5B00"
V_CAL = "07020F10D00741030500FC08EFBEADDE2300F4FF080060823B007EBB0000"


def rec(t, typ, hexs):
    return f"{t},REC,{typ:03X},{len(hexs) // 2},{hexs}"


def raw_hex(seq, sample_us, epoch=0x5A):  # V_RAW with another sequence number and sample time (little-endian patched)
    b = bytearray.fromhex(V_RAW)
    b[0:2] = seq.to_bytes(2, "little")
    b[2] = epoch
    b[4:8] = sample_us.to_bytes(4, "little")
    return b.hex().upper()


def run(files):
    """files: [(name, lines)] -> (exit code, {csv name: [rows]})"""
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for name, lines in files:
            p = os.path.join(d, name)
            open(p, "w").write("\n".join(lines) + "\n")
            paths.append(p)
        out = os.path.join(d, "out")
        rc = subprocess.run([sys.executable, "-I", EXPORT, out] + paths + ["--dbc", DBC], capture_output=True, text=True).returncode
        res = {}
        for n in ("gnss", "imu_proc", "imu_raw", "time", "can", "events"):
            p = os.path.join(out, n + ".csv")
            res[n] = list(csv.DictReader(open(p))) if os.path.exists(p) else []
        return rc, res


CASES = []


def case(f):
    CASES.append(f)
    return f


def base_log(extra=()):
    return [H, "0,NOTE,,,start", rec(1000, 0, V_HDR), rec(1001, 6, V_CAL), rec(4000, 4, V_TM)] + list(extra)


@case
def sync_metadata_and_values():
    rc, r = run([("LOG0001.CSV", base_log([rec(4010, 1, V_GN), rec(4020, 2, V_RAW), rec(4030, 3, V_PR), "4100,RX,100,4,B80BD204"]))])
    assert rc == 0, rc
    t = r["time"][0]
    assert (t["state"], t["time_unc_us"], t["pps_capture_us"], t["unix_sec"], t["skew_ppb"], t["write_us"]) == ("Locked", "30", "4000000", "1765000009", "-99990", "4000500"), t
    g = r["gnss"][0]
    # sample 3,000,000 us is 1,000,000 before the PPS anchor: UTC = 1765000009e6 - 1e6 + floor(-1e6 * -99990 / 1e9) = 1765000008000000 + 99
    assert g["utc_unix_us"] == "1765000008000099" and g["utc_method"] == "before_first_anchor" and g["time_unc_us"] == "30" and g["anchor_age_s"] == "1.0", g
    assert (g["lat_deg"], g["lon_deg"], g["alt_m"], g["hacc_m"], g["vacc_m"], g["num_sv"], g["speed_kmh"], g["course_deg"], g["unix_sec"], g["utc_ms"]) == \
        ("47.1234567", "-122.4194", "308.5", "1.5", "2.2", "12", "10.09", "180.0", "1765000009", "500"), g
    assert g["fix_type"] == "3D" and g["incomplete"] == "0" and g["t_write_ms"] == "4010" and g["line"] == "6"
    w = r["imu_raw"][0]  # sample at the anchor: exactly the anchor second. accel +-16 g = 488 ug/LSB: 100 -> 0.0488, -200 -> -0.0976, 8192 -> 3.997696
    assert w["utc_unix_us"] == "1765000009000000" and w["utc_method"] == "ok" and w["raw_seq"] == "4660" and w["ax_g"] == "0.0488" and w["az_g"] == "3.997696", w
    assert w["ay_g"] == "-0.0976" and w["saturated"] == "1" and w["gyro_settling"] == "1" and w["untimed"] == "0" and w["cal_quality"] == "REZERO_SPEED", w
    assert (w["gx_dps"], w["gy_dps"], w["gz_dps"]) == ("0.35", "-0.42", "0.49"), w  # gyro +-2000 dps = 70 mdps/LSB: 5, -6, 7
    ev = {e["event"]: e for e in r["events"]}
    assert "imu=ISM330DHCX imu_odr=833 gnss_hz=10 imu_proc_hz=104" in ev["header"]["detail"], ev["header"]
    d = ev["cal"]["detail"]
    assert "quality=REZERO_SPEED" in d and "gyro_bias_dps=0.35/-0.12/0.08" in d and "rezero_us=3900000" in d and "period_mticks=47998" in d and "gyro_fs_dps=2000" in d, d
    p = r["imu_proc"][0]  # 1,000,000 after the anchor: + 1e6 + floor(1e6 * -99990 / 1e9) = +1e6 - 100
    assert p["cal_quality"] == "REZERO_SPEED"
    assert p["utc_unix_us"] == "1765000009999900" and p["imu_seq"] == "77" and p["ax_g"] == "0.012" and p["ay_g"] == "-0.034" and p["az_g"] == "1.0", p
    assert (p["gx_dps"], p["gy_dps"], p["gz_dps"], p["roll_deg"], p["pitch_deg"], p["att_unc_deg"], p["period_us"], p["cal_version"]) == \
        ("1.5", "-1.6", "1.7", "2.5", "-1.25", "0.3", "10000", "4"), p
    c = r["can"][0]  # 4100 ms is 100 ms after the time record (t_ms 4000, write_us 4,000,500): 4,100,500 us; utc 1765000009e6 + 100500 + floor(100500 * -99990 / 1e9) = -11
    assert c["t_us_est"] == "4100500" and c["utc_unix_us"] == "1765000009100489" and c["rpm"] == "3000.0" and c["speed_kmh"] == "12.34", c


def cal_hex(**kw):
    b = bytearray.fromhex(V_CAL)
    if "flags" in kw:
        b[2] = kw["flags"]
    if "gyro_fs" in kw:
        b[4:6] = kw["gyro_fs"].to_bytes(2, "little")
    if "accel_fs" in kw:
        b[3] = kw["accel_fs"]
    return b.hex().upper()


@case
def gyro_4000_dps_range_is_refused():
    # +-4000 deg/s exceeds the schema (+-3276.7): the exporter reports it, exits 1 and does not convert the raw counts
    rc, r = run([("LOG0001.CSV", [H, rec(1000, 0, V_HDR), rec(1001, 6, cal_hex(gyro_fs=4000)), rec(4020, 2, V_RAW)])])
    assert rc == 1 and [e for e in r["events"] if e["event"] == "illegal_range"], r["events"]
    assert r["imu_raw"][0]["gx_dps"] == "" and r["imu_raw"][0]["ax_g"] == "", r["imu_raw"]


@case
def lower_ranges_scale_with_their_own_sensitivity():
    # accel +-2 g = 61 ug/LSB: 8192 -> 0.499712; gyro +-125 dps = 4.375 mdps/LSB: 5 -> 0.0219 (0.021875), -6 -> -0.0263 (-0.02625), 7 -> 0.0306 (0.030625)
    rc, r = run([("LOG0001.CSV", [H, rec(1000, 0, V_HDR), rec(1001, 6, cal_hex(accel_fs=2, gyro_fs=125)), rec(4020, 2, V_RAW)])])
    w = r["imu_raw"][0]
    assert rc == 0 and w["az_g"] == "0.499712" and (w["gx_dps"], w["gy_dps"], w["gz_dps"]) == ("0.0219", "-0.0262", "0.0306"), w


@case
def quality_levels_are_named():
    names = {0x01: "NONE", 0x05: "STORED", 0x09: "REZERO_IMU", 0x0D: "REZERO_SPEED"}  # valid bit 0 plus quality << 2
    for fl, name in names.items():
        rc, r = run([("LOG0001.CSV", [H, rec(1000, 0, V_HDR), rec(1001, 6, cal_hex(flags=fl)), rec(4020, 2, V_RAW)])])
        assert rc == 0 and r["imu_raw"][0]["cal_quality"] == name, (fl, r["imu_raw"])


@case
def untimed_raw_sample_has_no_time_and_does_not_move_the_clock():
    b = bytearray.fromhex(raw_hex(4660, 4000000000))  # a value far from the next one: if it moved the unwrapping the next time would be wrong
    b[3] |= 0x04  # untimed
    rc, r = run([("LOG0001.CSV", base_log([rec(4020, 2, b.hex().upper()), rec(4021, 2, raw_hex(4661, 4001000))]))])
    u, t = r["imu_raw"]
    assert rc == 0 and u["untimed"] == "1" and u["sample_us"] == "" and u["utc_unix_us"] == "" and u["utc_method"] == ""
    assert t["sample_us"] == "4001000" and t["utc_method"] == "ok" and not [e for e in r["events"] if e["event"] == "detected_gap"]


@case
def gap_is_detected_and_marker_is_listed():
    rc, r = run([("LOG0001.CSV", base_log([rec(4020, 2, V_RAW), rec(4021, 2, raw_hex(4663, 4003000)), rec(4022, 5, V_MK)]))])
    assert rc == 0
    gaps = [e for e in r["events"] if e["event"] == "detected_gap"]
    assert len(gaps) == 1 and gaps[0]["seq"] == "4661" and gaps[0]["count"] == "2" and gaps[0]["source"] == "imu_raw", gaps  # 4660 -> 4663 skips 4661, 4662
    m = [e for e in r["events"] if e["event"] == "imu_gap"]
    assert len(m) == 1 and m[0]["seq"] == "258" and m[0]["count"] == "77" and m[0]["at_us"] == "6000000" and m[0]["source"] == "imu_raw", m


@case
def sixteen_bit_wrap_is_not_a_gap():
    rc, r = run([("LOG0001.CSV", base_log([rec(4020, 2, raw_hex(65535, 4001000)), rec(4021, 2, raw_hex(0, 4002000))]))])
    assert rc == 0 and not [e for e in r["events"] if e["event"] == "detected_gap"], r["events"]


@case
def thinned_file_has_no_gap_rows():
    h = bytearray.fromhex(V_HDR)
    h[7] = 0x02  # thinned_daily
    lines = [H, rec(1000, 0, h.hex().upper()), rec(4000, 4, V_TM), rec(4020, 2, V_RAW), rec(4021, 2, raw_hex(4663, 4003000))]
    rc, r = run([("D0000001.CSV", lines)])
    assert rc == 0 and not [e for e in r["events"] if e["event"] == "detected_gap"]


@case
def overflow_marker():
    mk = bytearray.fromhex(V_MK)
    mk[0], mk[1] = 5, 3  # log_dropped from the logger, 42 records
    mk[4:6] = (108).to_bytes(2, "little")
    mk[6:10] = (42).to_bytes(4, "little")
    rc, r = run([("LOG0001.CSV", base_log([rec(5000, 5, mk.hex().upper())]))])
    e = [x for x in r["events"] if x["event"] == "log_dropped"]
    assert rc == 0 and len(e) == 1 and e[0]["count"] == "42" and e[0]["seq"] == "108" and e[0]["source"] == "logger", e


@case
def truncated_tail_is_reported_not_an_error():
    rc, r = run([("LOG0001.CSV", base_log([rec(4020, 2, V_RAW), rec(4021, 2, raw_hex(4661, 4001000))[:-9]]))])
    assert rc == 0 and [e for e in r["events"] if e["event"] == "truncated_tail"] and len(r["imu_raw"]) == 1


@case
def damaged_middle_line_is_an_error():
    rc, r = run([("LOG0001.CSV", base_log([rec(4020, 2, V_RAW)[:-9], rec(4030, 2, V_RAW)]))])
    assert rc == 1 and len(r["imu_raw"]) == 1


@case
def incomplete_gnss_epoch_exports_no_measurement():
    g = bytearray.fromhex(V_GN)
    g[3] |= 0x80  # incomplete flag
    rc, r = run([("LOG0001.CSV", base_log([rec(4010, 1, g.hex().upper())]))])
    row = r["gnss"][0]
    assert rc == 0 and row["incomplete"] == "1" and row["lat_deg"] == "" and row["speed_kmh"] == "" and row["utc_valid"] == "0"
    assert [e for e in r["events"] if e["event"] == "gnss_incomplete_epoch"]


@case
def invalid_values_are_blank_not_zero():
    g = bytearray.fromhex(V_GN)
    g[2:4] = (0x7FFB & ~(1 << 3) & ~(1 << 7)).to_bytes(2, "little")  # position and speed invalid
    g[10:14] = (0x80000000).to_bytes(4, "little")
    g[14:18] = (0x80000000).to_bytes(4, "little")
    g[24:26] = (0xFFFF).to_bytes(2, "little")
    rc, r = run([("LOG0001.CSV", base_log([rec(4010, 1, g.hex().upper())]))])
    row = r["gnss"][0]
    assert row["lat_deg"] == "" and row["lon_deg"] == "" and row["speed_kmh"] == "" and row["alt_m"] == "308.5"
    g[2:4] = (0x7FFB).to_bytes(2, "little")  # the flags say valid but the value is the sentinel: still blank, never a number
    rc, r = run([("LOG0001.CSV", base_log([rec(4010, 1, g.hex().upper())]))])
    assert r["gnss"][0]["lat_deg"] == "" and r["gnss"][0]["speed_kmh"] == ""


@case
def clock_wrap_and_rotation():
    # a rotated pair: the first file ends at 4294967000 us, the second continues at 100000 us after the 2^32 wrap (same clock_epoch)
    a = [H, rec(1000, 0, V_HDR), rec(4000, 4, V_TM), rec(4020, 2, raw_hex(10, 4294967000))]
    b = [H, "0,NOTE,,,continues=LOG0001.CSV", rec(1000, 0, V_HDR), rec(4021, 2, raw_hex(11, 100))]
    rc, r = run([("LOG0001.CSV", a), ("LOG0002.CSV", b)])
    assert rc == 0 and [x["sample_us"] for x in r["imu_raw"]] == ["4294967000", "4294967396"], r["imu_raw"]  # 100 - 4294967000 = +396 (signed 32-bit)
    assert not [e for e in r["events"] if e["event"] in ("detected_gap", "clock_epoch_change")]


@case
def clock_epoch_change_is_flagged_and_not_merged():
    a = [H, rec(1000, 0, V_HDR), rec(4020, 2, raw_hex(10, 4000000, 0x5A)), rec(4021, 2, raw_hex(11, 50, 0x77))]
    rc, r = run([("LOG0001.CSV", a)])
    ch = [e for e in r["events"] if e["event"] == "clock_epoch_change"]
    assert rc == 0 and len(ch) == 1 and ch[0]["detail"] == "90->119" and [x["sample_us"] for x in r["imu_raw"]] == ["4000000", "50"]
    assert [x["utc_method"] for x in r["imu_raw"]] == ["none", "none"]  # no time record: no UTC invented


@case
def raw_can_gnss_epoch_cut_apart_is_incomplete():
    f = ["5000,RX,510,8,0000000000000000", "5001,RX,511,8,0000000000000000", "5002,RX,512,8,0000000000000000"]
    f = [x[:-16] + ("00" * 6 + "07" + "00" if i != 2 else "00" * 7 + "07") for i, x in enumerate(f)]  # NavSeq 7, only parts 0..2
    f += ["5100,RX,510,8," + "00" * 6 + "08" + "00"]  # next epoch starts: epoch 7 had 3 of 5 parts
    rc, r = run([("LOG0001.CSV", [H] + f)])
    e = [x for x in r["events"] if x["event"] == "can_gnss_epoch_incomplete"]
    assert len(e) == 1 and e[0]["seq"] == "7" and e[0]["detail"] == "parts=0x07", e


@case
def old_can_only_log_exports_can_rows():
    rc, r = run([("LOG0001.CSV", [H, "1,NOTE,,,start", "10,TX,702,2,0001", "20,RX,100,4,B80BD204"])])
    assert rc == 0 and len(r["can"]) == 2 and r["can"][1]["rpm"] == "3000.0" and r["can"][1]["t_us_est"] == ""


if __name__ == "__main__":
    bad = 0
    for f in CASES:
        try:
            f()
            print("ok    " + f.__name__)
        except AssertionError as e:
            bad += 1
            print("WRONG " + f.__name__ + ": " + str(e)[:300])
    print(f"{len(CASES) - bad}/{len(CASES)} as expected")
    sys.exit(1 if bad else 0)

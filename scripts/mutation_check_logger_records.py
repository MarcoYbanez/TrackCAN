#!/usr/bin/env python3
"""Mutation check for the GPS/IMU log records (TCAN-51): break the code in one known way and require that the tests FAIL. A surviving mutation
means a test is missing. Works on temporary copies, never on the repo.

    python3 -I scripts/mutation_check_logger_records.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
R, S = "DataLogger_Node/src/logger/logger_records.c", "DataLogger_Node/src/logger/logger_segments.c"
E, C = "scripts/export_gpsimu_log.py", "scripts/check_datalogger_log.py"
MUTATIONS = [  # (name, file, old, new)
    ("C: GNSS latitude written big-endian-wrong (lon bytes swapped)", R, "w32(&w, (uint32_t)(e->pos_valid ? e->lat_e7 : GI_I32_INVALID));\n\tw32(&w, (uint32_t)(e->pos_valid ? e->lon_e7", "w32(&w, (uint32_t)(e->pos_valid ? e->lon_e7 : GI_I32_INVALID));\n\tw32(&w, (uint32_t)(e->pos_valid ? e->lat_e7"),
    ("C: invalid latitude not forced to its sentinel", R, "w32(&w, (uint32_t)(e->pos_valid ? e->lat_e7 : GI_I32_INVALID));", "w32(&w, (uint32_t)e->lat_e7);"),
    ("C: incomplete flag dropped", R, "bit(incomplete, 15)", "0u"),
    ("C: raw IMU sample time replaced by 0", R, "w32(&w, p->untimed ? 0u : p->sample_us);\n\tfor (int i = 0; i < 3; i++)\n\t\tw16(&w, (uint16_t)p->accel[i]);", "w32(&w, 0);\n\tfor (int i = 0; i < 3; i++)\n\t\tw16(&w, (uint16_t)p->accel[i]);"),
    ("C: time record skew sign lost", R, "w32(&w, (uint32_t)t->skew_ppb);", "w32(&w, (uint32_t)(t->skew_ppb < 0 ? -t->skew_ppb : t->skew_ppb));"),
    ("C: line parser accepts a short payload", R, "if (nd != declared || (*p", "if (nd == 0 || (*p"),
    ("C: line parser ignores trailing text", R, "(*p != '\\0' && !(*p == '\\n' && p[1] == '\\0'))", "false"),
    ("C: sequence tracker off by one", R, "(uint16_t)(seq - s->last - 1u)", "(uint16_t)(seq - s->last)"),
    ("C: 16-bit tracker masked as 8-bit", R, "wide ? 0xFFFFu : 0x00FFu", "0x00FFu"),
    ("C: overflow count not reset after take", R, "\td->count = 0u;\n\treturn true;", "\treturn true;"),
    ("C: overflow marker keeps the LAST dropped sequence", R, "if (d->count == 0u)\n\t{\n\t\td->first_seq = seq;", "if (true)\n\t{\n\t\td->first_seq = seq;"),
    ("C: received frames suppressed too", R, "return tx && (id ==", "return (id =="),
    ("C: suppression range ends before 0x514", R, "id <= TRACKCAN_DATA_LOGGER_GNSS_TIMING_FRAME_ID)", "id < TRACKCAN_DATA_LOGGER_GNSS_TIMING_FRAME_ID)"),
    ("C: epoch thinning decides per frame again", S, "if (s->have[0] && s->seq[0] == seq)\n\t\treturn s->keep[0];", ""),
    ("C: epoch thinning forgets the previous epoch", S, "if (s->have[1] && s->seq[1] == seq)\n\t\treturn s->keep[1];", ""),
    ("C: epoch thinning interval > instead of >=", S, "(uint32_t)(now_ms - s->last_kept_ms) >= interval", "(uint32_t)(now_ms - s->last_kept_ms) > interval"),
    ("C: both directions share one epoch state", S, "&groups->g[tx ? 1 : 0][grp]", "&groups->g[0][grp]"),
    ("C: NavSeq byte of GnssMotion wrong", S, "id == TRACKCAN_DATA_LOGGER_GNSS_MOTION_FRAME_ID ? 7u : 6u", "6u"),
    ("C: raw IMU written in the daily log", S, "case 0x02: return SEG_REC_NEVER;", "case 0x02: return SEG_DAILY_FAST_MS;"),
    ("C: processed IMU daily interval 1 s", S, "case 0x03: return SEG_DAILY_FAST_MS;", "case 0x03: return SEG_DAILY_SLOW_MS;"),
]
MUTATIONS += [  # TCAN-51 ST ISM330DHCX changes
    ("C: the 4000 deg/s gyro range accepted", R, "fs == 2000 ? 560u : 0u", "fs == 2000 ? 560u : fs == 4000 ? 1120u : 0u"),
    ("C: calibration quality shifted to the wrong bits", R, "((uint32_t)c->quality << 2)", "((uint32_t)c->quality << 3)"),
    ("C: re-zero pending flag dropped", R, " | bit(c->rezero_pending, 4)", ""),
    ("C: untimed sample keeps its time", R, "p->untimed ? 0u : p->sample_us", "p->sample_us"),
    ("C: gyro 1000 dps sensitivity wrong", R, "fs == 1000 ? 280u", "fs == 1000 ? 140u"),
    ("C: accel 16 g sensitivity wrong", R, "fs == 16 ? 488u", "fs == 16 ? 480u"),
    ("C: decoder accepts an illegal range", R, "return lr_range_ok(c->accel_fs_g, c->gyro_fs_dps); /* a range", "return true; /* a range"),
    ("C: header IMU model not written", R, "w8(&w, h->imu_model);", "w8(&w, 0);"),
    ("C: gyro settling flag dropped", R, " | bit(p->gyro_settling, 3)", ""),
]
PY_MUTATIONS = [
    ("PY export: the 4000 deg/s range accepted", E, "2000: 560}", "2000: 560, 4000: 1120}"),
    ("PY export: gyro scale factor wrong", E, "g0 * gm * 0.000125", "g0 * gm * 0.00125"),
    ("PY export: untimed sample moves the unwrapping", E, "x = 0 if (fl >> 2) & 1 else unwrap(epoch, st)", "x = unwrap(epoch, st)"),
    ("PY export: quality name table shifted", E, 'QUALITY = ["NONE", "STORED", "REZERO_IMU", "REZERO_SPEED"]', 'QUALITY = ["NONE", "REZERO_IMU", "STORED", "REZERO_SPEED"]'),
    ("PY check: the 4000 deg/s range accepted", C, "GYRO_FS_DPS = {125, 250, 500, 1000, 2000}", "GYRO_FS_DPS = {125, 250, 500, 1000, 2000, 4000}"),
    ("PY check: old header length accepted", C, "REC_LEN = {0: 26,", "REC_LEN = {0: 24,"),
    ("PY check: unknown IMU model accepted", C, "IMU_MODELS = {0, 1}", "IMU_MODELS = set(range(256))"),

    ("PY export: unwrap difference not signed", E, "% 2 ** 32 - 2 ** 31  # signed", "% 2 ** 32  # signed"),
    ("PY export: skew correction dropped", E, "utc = unix * 1000000 + dx + (dx * skew) // 10 ** 9", "utc = unix * 1000000 + dx"),
    ("PY export: skew sign flipped", E, "dx + (dx * skew) // 10 ** 9", "dx - (dx * skew) // 10 ** 9"),
    ("PY export: always the first anchor", E, "if cand[0] <= x:", "if False:"),
    ("PY export: write time used for CAN lines (no t_ms offset)", E, "(it[\"t_ms\"] - tmap[\"t_ms\"]) * 1000", "0"),
    ("PY export: gap check ignores the 16-bit wrap", E, "(seq - last_seq[key] - 1) % mod", "(seq - last_seq[key] - 1)"),
    ("PY export: thinned files get gap rows", E, "not thinned.get(it[\"file\"], False)", "True"),
    ("PY export: incomplete epoch keeps its values", E, "ok = lambda b: not inc and (fl >> b) & 1", "ok = lambda b: (fl >> b) & 1"),
    ("PY export: invalid latitude exported as a number", E, "if ok(3) and lat != I32 else \"\"", "if ok(3) else \"\""),
    ("PY export: truncated last line is an error", E, "if n == last:", "if False:"),
    ("PY export: clock epoch change not reported", E, "if stream in last_epoch and last_epoch[stream] != epoch:", "if False:"),
    ("PY check: silent raw gap accepted", C, "and (seq - last_seq[key] - 1) % mod and not explained", "and False"),
    ("PY check: raw IMU allowed in a daily log", C, "            if typ == 2:\n                problems.append", "            if False:\n                problems.append"),
    ("PY check: a cut epoch among CAN frames accepted", C, "if parts != set(ids):", "if False:"),
    ("PY check: wrong record length accepted", C, "if REC_LEN.get(typ) != int(m[3]) or", "if False and"),
]


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def main():
    survived = 0
    for name, path, old, new in MUTATIONS + PY_MUTATIONS:
        with tempfile.TemporaryDirectory() as tmp:
            for d in ("DataLogger_Node", "can", "scripts"):
                shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d), ignore=shutil.ignore_patterns("build*", "__pycache__", "*.zip"))
            f = os.path.join(tmp, path)
            text = open(f).read()
            if old not in text:
                print(f"BROKEN mutation (text not found): {name}")
                survived += 1
                continue
            open(f, "w").write(text.replace(old, new, 1))
            if path.endswith(".c"):
                b = os.path.join(tmp, "b")
                built = run(["cmake", "-S", "DataLogger_Node/tests", "-B", b], tmp).returncode == 0 and run(["cmake", "--build", b], tmp).returncode == 0
                killed = (not built) or run([os.path.join(b, "test_logger_records")], tmp).returncode != 0
            else:
                killed = any(run([sys.executable, "-I", t], tmp).returncode != 0 for t in ("scripts/test_export_gpsimu_log.py", "scripts/test_check_datalogger_log.py"))
            print(("killed    " if killed else "SURVIVED  ") + name)
            survived += 0 if killed else 1
    total = len(MUTATIONS) + len(PY_MUTATIONS)
    print(f"{total - survived}/{total} mutations killed")
    sys.exit(1 if survived else 0)


if __name__ == "__main__":
    main()

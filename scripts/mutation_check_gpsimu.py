#!/usr/bin/env python3
"""Mutation check for the GPS/IMU schema tests (TCAN-50): break the code or the DBC in one known way, rebuild, and require that the
tests FAIL. A mutation that survives means a test is missing. Works on a temporary copy of can/, never on the repo.

    CANTOOLS=.venv/bin/cantools python3 -I scripts/mutation_check_gpsimu.py

The C tests work on raw bus values, so a DBC mutation that only changes a scale is caught by scripts/test_trackcan_dbc.py (an independent
cantools decoder), which this script then runs too.
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
H = "can/common/trackcan_gpsimu.c"
MUTATIONS = [
    ("epoch compare: a late frame is treated as new", H, "        if (d < 0) {\n            a->late++;\n            return GI_FEED_LATE;\n        }\n        if (d == 0 && a->done) {\n            a->duplicate++;\n            return GI_FEED_LATE;\n        }\n        if (d > 0) {\n            if (!a->done) {\n                a->incomplete++; /* the epoch", "        if (d < -1) {\n            a->late++;\n            return GI_FEED_LATE;\n        }\n        if (d == 0 && a->done) {\n            a->duplicate++;\n            return GI_FEED_LATE;\n        }\n        if (d > 0) {\n            if (!a->done) {\n                a->incomplete++; /* the epoch"),
    ("sequence wrap compare uses an unsigned difference", H, "return (int8_t)(uint8_t)(a - b);", "return a > b ? 1 : (a < b ? -1 : 0);"),
    ("sync loss limit off by one (>= instead of >)", H, "> GI_SYNC_LOST_MS ? GI_SYNC_LOST", ">= GI_SYNC_LOST_MS ? GI_SYNC_LOST"),
    ("32-bit time unwrap uses the wrong direction", H, "gi_us_diff(now32, (uint32_t)prev)", "(int32_t)((uint32_t)prev - now32)"),
    ("invalid latitude is sent as the real number", H, ".lat = pos ? e->lat_e7 : GI_I32_INVALID,", ".lat = e->lat_e7,"),
    ("a wrong-length frame is accepted", H, "if (f->dlc != 8u || f->id < GNSS_ID_FIRST", "if (f->id < GNSS_ID_FIRST"),
    ("IMU lost-sample count off by one", H, "a->samples_lost += (uint8_t)(seq - a->last_seq - 1u);", "a->samples_lost += (uint8_t)(seq - a->last_seq);"),
    ("anchor interpolation limit off by one", "can/common/trackcan_gpsimu.h", "#define GI_IMU_ANCHOR_MAX_DIFF 60", "#define GI_IMU_ANCHOR_MAX_DIFF 61"),
    ("follow-up pairs without checking the epoch tag", H, " || u.clock_epoch != r->pending.clock_epoch", ""),
    ("DBC: Roll is big-endian", "can/trackcan.dbc", "SG_ Roll : 0|16@1-", "SG_ Roll : 7|16@0-"),
    ("DBC: Lat scale 1e-6 instead of 1e-7", "can/trackcan.dbc", "SG_ Lat : 0|32@1- (0.0000001,0)", "SG_ Lat : 0|32@1- (0.000001,0)"),
]


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def main():
    cantools = os.environ.get("CANTOOLS")
    survived = 0
    for name, path, old, new in MUTATIONS:
        with tempfile.TemporaryDirectory() as tmp:
            work = os.path.join(tmp, "can")
            shutil.copytree(os.path.join(ROOT, "can"), work, ignore=shutil.ignore_patterns("build*"))
            f = os.path.join(tmp, path)
            text = open(f).read()
            if old not in text:
                print(f"BROKEN mutation (text not found): {name}")
                survived += 1
                continue
            open(f, "w").write(text.replace(old, new, 1))
            if path.endswith(".dbc"):
                if not cantools:
                    print(f"skipped (no CANTOOLS): {name}")
                    continue
                os.makedirs(os.path.join(tmp, "scripts"))
                shutil.copy(os.path.join(ROOT, "scripts/gen_can.sh"), os.path.join(tmp, "scripts"))
                if run(["env", f"CANTOOLS={cantools}", "bash", "scripts/gen_can.sh"], tmp).returncode != 0:
                    print(f"BROKEN mutation (generator failed): {name}")
                    survived += 1
                    continue
            b = os.path.join(tmp, "b")
            built = run(["cmake", "-S", work, "-B", b], tmp).returncode == 0 and run(["cmake", "--build", b], tmp).returncode == 0
            killed = (not built) or run([os.path.join(b, "test_gpsimu")], tmp).returncode != 0
            if not killed and path.endswith(".dbc"):  # the C tests work on raw values: scales are checked by the independent decoder
                os.makedirs(os.path.join(tmp, "docs"))
                shutil.copy(os.path.join(ROOT, "docs/can-id-registry.md"), os.path.join(tmp, "docs"))
                shutil.copy(os.path.join(ROOT, "scripts/test_trackcan_dbc.py"), os.path.join(tmp, "scripts"))
                py = os.path.join(os.path.dirname(os.path.abspath(cantools)), "python")
                killed = run([py, "scripts/test_trackcan_dbc.py"], tmp).returncode != 0
            print(("killed    " if killed else "SURVIVED  ") + name)
            survived += 0 if killed else 1
    print(f"{len(MUTATIONS) - survived}/{len(MUTATIONS)} mutations killed")
    sys.exit(1 if survived else 0)


if __name__ == "__main__":
    main()

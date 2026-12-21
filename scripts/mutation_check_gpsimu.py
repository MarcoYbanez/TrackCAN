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
    # TCAN-47 time model (killed by test_timesync)
    ("estimator: rounding of the ppb division removed", H, "return (a >= 0 ? a + b / 2 : a - b / 2) / b;", "return a / b;"),
    ("estimator: outlier gate removed", H, "if (iabs64(r) > gate) {", "if (iabs64(r) > gate + 1000000000) {"),
    ("estimator: a step after 2 outliers instead of 3", "can/common/trackcan_gpsimu.h", "#define GI_CLK_STEP_AFTER 3u", "#define GI_CLK_STEP_AFTER 2u"),
    ("estimator: offset gain fixed at 1/4 (no full gain after a gap)", H, "pred + r * (dx < to ? dx : to) / to", "pred + r / 4"),
    ("time message freshness limit < instead of <=", H, "(uint32_t)age <= tb->p.tp_max_age_us", "(uint32_t)age < tb->p.tp_max_age_us"),
    ("guard window removed after an edge", H, "if (d >= 0 && (uint32_t)d < tb->p.guard_us) {", "if (d >= 0 && (uint32_t)d < 0u) {"),
    ("holdover loss limit >= instead of >", H, "age > tb->p.loss_us", "age >= tb->p.loss_us"),
    ("holdover does not clear the relock streak", H, "tb->streak = 0; /* relock needs", "/* relock needs"),
    ("receiver uses the follow-up arrival, not the sync arrival", H, "x = p.sync_rx_us - n->p.frame_delay_us;", "x = rx_us - n->p.frame_delay_us;"),
    ("receiver frame delay added instead of subtracted", H, "x = p.sync_rx_us - n->p.frame_delay_us;", "x = p.sync_rx_us + n->p.frame_delay_us;"),
    ("receiver ignores a new ClockEpoch", H, "if (n->epoch_known && p.clock_epoch != n->epoch) {", "if (false) {"),
    ("receiver treats saturated uncertainty 2540 as exact", H, "p.uncertainty_us < 2540u", "true"),
    ("sync uncertainty truncated on the wire instead of rounded up", H, "(p->uncertainty_us + 9u) / 10u", "p->uncertainty_us / 10u"),
    ("ST FIFO: tag taken from the wrong bits", H, "uint8_t tag = (uint8_t)(w[0] >> 3);", "uint8_t tag = (uint8_t)(w[0] >> 2);"),
    ("ST FIFO: timestamp not unwrapped", H, "s->ts_ext += (uint32_t)(raw - s->last_raw);", "s->ts_ext = raw;"),
    ("ST FIFO: missing-word count rounds down", H, "(uint32_t)((extra + period / 2u) / period)", "(uint32_t)(extra / period)"),
    ("ST FIFO: sample counter not restarted at a timestamp word", H, "        s->n_xl = 0;\n        s->n_g = 0;\n        s->timestamps++;", "        s->n_g = 0;\n        s->timestamps++;"),
    ("ST FIFO: group delay added instead of subtracted", H, "+ s->cfg.sample_offset_mticks - s->cfg.group_delay_mticks;", "+ s->cfg.sample_offset_mticks + s->cfg.group_delay_mticks;"),
    ("ST FIFO: INTERNAL_FREQ_FINE sign reversed", H, "10000 + 15 * (int)freq_fine", "10000 - 15 * (int)freq_fine"),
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
            killed = (not built) or any(run([os.path.join(b, t)], tmp).returncode != 0 for t in ("test_gpsimu", "test_timesync"))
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

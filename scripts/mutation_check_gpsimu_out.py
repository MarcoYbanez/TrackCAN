#!/usr/bin/env python3
"""Mutation check for the output side of the DataLogger GPS/IMU layer (TCAN-49: gpsimu_out.c, the read-time stamp in imu_ism330.c): break the code in one known way and require that the host tests FAIL.
A surviving mutation means a test is missing; a mutation that does not build or whose text is not found is reported as BROKEN (not as killed).
Works on temporary copies, never on the repo.

    python3 -I scripts/mutation_check_gpsimu_out.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = "DataLogger_Node/src/gpsimu/"
O, I, OH = SRC + "gpsimu_out.c", SRC + "imu_ism330.c", SRC + "gpsimu_out.h"
MUTATIONS = [  # (name, file, old, new)
    # --- conversions ---
    ("accel: ug to mg divides by 100", O, "rdiv((int64_t)counts * lr_accel_ug_per_lsb(fs_g), 1000)", "rdiv((int64_t)counts * lr_accel_ug_per_lsb(fs_g), 100)"),
    ("gyro: divisor 800 becomes 1000", O, "lr_gyro_mdps8_per_lsb(fs_dps), 800)", "lr_gyro_mdps8_per_lsb(fs_dps), 1000)"),
    ("rounding toward zero", O, "return (v >= 0 ? v + d / 2 : v - d / 2) / d;", "return v / d;"),
    ("rounding up at negative ties", O, "return (v >= 0 ? v + d / 2 : v - d / 2) / d;", "return (v + d / 2) / d;"),
    ("clamp lets -32768 through", O, "v < -32767 ? (int16_t)-32767", "v < -32768 ? (int16_t)-32768"),
    ("clamp absent at +", O, "v > 32767 ? (int16_t)32767 :", "v > 40000 ? (int16_t)32767 :"),
    ("saturation misses -32768", O, "if (v[i] == INT16_MAX || v[i] == INT16_MIN) {", "if (v[i] == INT16_MAX) {"),
    ("saturation misses +32767", O, "if (v[i] == INT16_MAX || v[i] == INT16_MIN) {", "if (v[i] == INT16_MIN) {"),
    # --- states ---
    ("gnss stale at 100 ms", O, "epoch_age_ms > 350u", "epoch_age_ms > 100u"),
    ("gnss no-fix and ok swapped", O, "pos_valid ? 3u : 2u", "pos_valid ? 2u : 3u"),
    ("gnss absent and config error swapped", O, "frames == 0u ? 0u : !configured ? 6u : 2u", "frames == 0u ? 6u : !configured ? 0u : 2u"),
    ("imu identity and bus swapped", O, "case IMU_ERR_IDENTITY:\n\t\treturn 5u;", "case IMU_ERR_IDENTITY:\n\t\treturn 4u;"),
    ("imu stale never", O, "item_age_ms > 50u ? 3u : 2u", "item_age_ms > 5000u ? 3u : 2u"),
    # --- placement ---
    ("placement lag not subtracted", O, "y32 = ts->read_us - GO_PLACE_LAG_US;", "y32 = ts->read_us;"),
    ("placement lag added", O, "y32 = ts->read_us - GO_PLACE_LAG_US;", "y32 = ts->read_us + GO_PLACE_LAG_US;"),
    ("placement observes every word", O, "< (int32_t)GO_PLACE_OBS_EVERY_US) {\n\t\treturn;", "< 0) {\n\t\treturn;"),
    ("placement ignores the INTERNAL_FREQ_FINE", O, "x = (uint32_t)gi_st_mticks_to_us((uint64_t)ts->mticks, g->freq_fine);", "x = (uint32_t)gi_st_mticks_to_us((uint64_t)ts->mticks, 0);"),
    ("placement without the read-time flag", O, "if ((ts->flags & IMU_ITEM_READ_US_VALID) == 0u) {", "if (false) {"),
    ("read time stamped but flag not set", I, "o.flags |= IMU_ITEM_READ_US_VALID;", ""),
    ("read time is zero", I, "o.read_us = m->poll_us;", "o.read_us = 0u;"),
    ("poll time taken after the reads", I, "m->poll_us = m->poll_us_valid ? m->bus.now_us(m->bus.ctx) : 0u;", "m->poll_us = 0u;"),
    # --- pairing ---
    ("pairing tolerance huge", O, "(int64_t)(PERIOD_833_MTICKS / 2u);", "(int64_t)(PERIOD_833_MTICKS * 4u);"),
    ("pairing needs equal kind", O, "if (a->kind == b->kind) {\n\t\treturn false;", "if (a->kind != b->kind) {\n\t\treturn false;"),
    ("untimed pairs with timed", O, "return !a->timed && !b->timed;", "return true;"),
    ("unpaired word not counted", O, "g->st.unpaired_words++; /* the waiting word never got its partner */", ""),
    ("pending word kept after a pair", O, "g->have_pend = false;\n\t\t\tif (it->kind == (uint8_t)GI_ST_ACCEL) {", "if (it->kind == (uint8_t)GI_ST_ACCEL) {"),
    ("accel and gyro swapped in a pair", O, "pair_emit(g, it, &g->pend, now_ms);", "pair_emit(g, &g->pend, it, now_ms);"),
    ("raw sequence not advanced", O, "r.raw_seq = g->raw_seq++;", "r.raw_seq = g->raw_seq;"),
    ("raw record written in daily mode", O, "if (g->mode == GO_LOG_HIGHRES) {\n\t\tuint8_t pl[LR_LEN_IMU_RAW];", "if (g->mode != GO_LOG_OFF) {\n\t\tuint8_t pl[LR_LEN_IMU_RAW];"),
    ("overflow flag not carried", O, "r.overflow_before = g->after_overflow;", "r.overflow_before = false;"),
    ("overflow flag never cleared", O, "g->after_overflow = false;\n\tr.untimed", "r.untimed"),
    ("overflow marker missing", O, "marker(g, LR_MARK_IMU_FIFO_OVERFLOW,", "(void)(0 && marker), (void)(g, LR_MARK_IMU_FIFO_OVERFLOW,"),
    ("lost words counted as words, not samples", O, "uint32_t n = (it->lost + 1u) / 2u;", "uint32_t n = it->lost;"),
    ("lost words round down", O, "uint32_t n = (it->lost + 1u) / 2u;", "uint32_t n = it->lost / 2u;"),
    ("raw sequence not advanced over lost samples", O, "g->raw_seq = (uint16_t)(g->raw_seq + n);", ""),
    ("gap marker first sequence after the jump", O, "marker(g, LR_MARK_IMU_GAP, LR_SRC_IMU_RAW, g->raw_seq, n, now_ms, at);", "marker(g, LR_MARK_IMU_GAP, LR_SRC_IMU_RAW, (uint16_t)(g->raw_seq + n), n, now_ms, at);"),
    ("group spanning a gap kept", O, "if (g->acc_n != 0u) { /* a processed group that spans the gap has no centre: dropped */", "if (false) {"),
    ("untimed raw has a time", O, "r.untimed = !timed;", "r.untimed = false;"),
    # --- gyro settling ---
    ("settling window 58", OH, "#define GO_GYRO_SETTLE_SAMPLES ((ISM_GYRO_STARTUP_MS * 833u + 999u) / 1000u)", "#define GO_GYRO_SETTLE_SAMPLES ((ISM_GYRO_STARTUP_MS * 833u) / 1000u)"),
    ("settling counter not decremented", O, "if (settling) {\n\t\tg->settle_left--;", "if (false) {\n\t\tg->settle_left--;"),
    ("processed gyro stays valid while settling", O, "p.s.gyro_valid = !g->acc_settling;", "p.s.gyro_valid = true;"),
    ("settling only the last sample of a group counts", O, "g->acc_settling = g->acc_settling || settling;", "g->acc_settling = settling;"),
    # --- processing ---
    ("group of 7", OH, "#define GO_RAW_PER_PROC 8u", "#define GO_RAW_PER_PROC 7u"),
    ("mean not rounded", O, "go_accel_mg((int32_t)rdiv(g->sum_a[i], GO_RAW_PER_PROC)", "go_accel_mg((int32_t)(g->sum_a[i] / (int32_t)GO_RAW_PER_PROC)"),
    ("sample time is the first sample", O, "uint32_t t = g->acc_t_first + (uint32_t)(gi_us_diff(g->acc_t_last, g->acc_t_first) / 2);", "uint32_t t = g->acc_t_first;"),
    ("sample time is the last sample", O, "uint32_t t = g->acc_t_first + (uint32_t)(gi_us_diff(g->acc_t_last, g->acc_t_first) / 2);", "uint32_t t = g->acc_t_last;"),
    ("period of the first sample invented", O, "if (g->have_last_t) {", "if (true) {"),
    ("period not measured", O, "p.period_us = (uint16_t)d;", "p.period_us = 9600;"),
    ("imu sequence not advanced", O, "p.s.imu_seq = g->imu_seq++;", "p.s.imu_seq = g->imu_seq;"),
    ("accelerometer sums into the gyro", O, "g->sum_g[i] += gy->v[i];", "g->sum_g[i] += xl->v[i];"),
    ("sum not cleared per group", O, "memset(g->sum_a, 0, sizeof(g->sum_a));", ""),
    ("accel saturation flag lost", O, "g->acc_sat_a = g->acc_sat_a || sat16(xl->v);", ""),
    ("gyro saturation flag from the accelerometer", O, "g->acc_sat_g = g->acc_sat_g || sat16(gy->v);", "g->acc_sat_g = g->acc_sat_g || sat16(xl->v);"),
    ("calibration claimed", O, "/* no attitude estimator and no calibration exist: p.att stays invalid, accel_cal and gyro_cal stay 0 */", "p.s.accel_cal = true;"),
    ("anchor on every sample", O, "if ((g->anchor_ctr++ % GO_ANCHOR_EVERY) == 0u) {", "if (true) {"),
    ("anchor on the 2nd sample", O, "if ((g->anchor_ctr++ % GO_ANCHOR_EVERY) == 0u) {", "if ((++g->anchor_ctr % GO_ANCHOR_EVERY) == 0u) {"),
    ("daily processed interval 50 ms", OH, "#define GO_DAILY_PROC_MS 100u", "#define GO_DAILY_PROC_MS 50u"),
    ("daily processed interval 200 ms", OH, "#define GO_DAILY_PROC_MS 100u", "#define GO_DAILY_PROC_MS 200u"),
    ("daily keeps every processed sample", O, "(g->mode == GO_LOG_DAILY && (!g->proc_kept ||", "(g->mode == GO_LOG_DAILY && (true ||"),
    ("daily first processed sample not kept", O, "(!g->proc_kept || (uint32_t)(now_ms - g->proc_kept_ms) >= GO_DAILY_PROC_MS)", "((uint32_t)(now_ms - g->proc_kept_ms) >= GO_DAILY_PROC_MS)"),
    ("processed record not written in high-res", O, "if (g->mode == GO_LOG_HIGHRES || (g->mode == GO_LOG_DAILY", "if ((g->mode == GO_LOG_DAILY"),
    # --- GNSS ---
    ("daily gnss keeps every epoch", O, "(!g->gnss_kept || (uint32_t)(now_ms - g->gnss_kept_ms) >= GO_DAILY_GNSS_MS)", "true"),
    ("daily gnss interval 900 ms", OH, "#define GO_DAILY_GNSS_MS 1000u", "#define GO_DAILY_GNSS_MS 900u"),
    ("daily gnss interval 2 s", OH, "#define GO_DAILY_GNSS_MS 1000u", "#define GO_DAILY_GNSS_MS 2000u"),
    ("daily gnss first epoch not kept", O, "(!g->gnss_kept || (uint32_t)(now_ms - g->gnss_kept_ms)", "((uint32_t)(now_ms - g->gnss_kept_ms)"),
    ("daily gnss kept time not updated", O, "g->gnss_kept_ms = now_ms;", ""),
    ("gnss gap not marked", O, "if (skipped != 0u) {", "if (false) {"),
    ("gnss gap first sequence wrong", O, "(uint16_t)((e->nav_seq - skipped) & 0xFFu)", "(uint16_t)e->nav_seq"),
    ("gnss CAN frames not sent", O, "can_push(g, f, GI_GNSS_FRAMES);", ""),
    ("gnss record marked incomplete", O, "lr_enc_gnss(e, false, pl)", "lr_enc_gnss(e, true, pl)"),
    ("can group partly pushed", O, "if (spsc_count(g->can) + n > g->can->cap) {", "if (spsc_count(g->can) >= g->can->cap) {"),
    ("can drop not counted", O, "g->st.can_frames_dropped += n;", ""),
    # --- drops ---
    ("record drop not noted", O, "if (!rec_push(g, type, payload, len, now_ms)) {\n\t\tlr_drop_note", "if (!rec_push(g, type, payload, len, now_ms) && false) {\n\t\tlr_drop_note"),
    ("record drop not counted", O, "g->st.rec_dropped[src]++;\n\t}\n}", "}\n}"),
    ("drop marker never written", O, "if (g->drop[src].count != 0u) {", "if (false) {"),
    ("drop marker written but note kept", O, "g->drop[src] = d;", ""),
    ("drop marker loss forgets the note", O, "\t\t\tlr_drop_note(&g->drop[src], seq, at_us, g->clock_epoch);\n\t\t\tg->st.rec_dropped[src]++;\n\t\t\treturn;", "\t\t\treturn;"),
    ("drop marker names the wrong source", O, "(void)lr_drop_take(&d, (uint8_t)src, &m);", "(void)lr_drop_take(&d, (uint8_t)GO_SRC_OTHER, &m);"),
    ("records written with mode off", O, "if (g->mode == GO_LOG_OFF || len == 0u) {", "if (len == 0u) {"),
    ("record time stamp zero", O, "r.t_ms = now_ms;", "r.t_ms = 0;"),
    # --- time, health, file start ---
    ("time record without the last edge in holdover", O, "t->pps_capture_us = tb->have_ok ? tb->last_ok_us : 0u;", "t->pps_capture_us = st.pps_valid ? tb->last_ok_us : 0u;"),
    ("time record unix second invented", O, "t->unix_sec = tb->have_ok ? tb->last_edge_unix : GI_U32_INVALID;", "t->unix_sec = tb->last_edge_unix;"),
    ("time record skew while no time", O, "t->skew_ppb = st.time_valid ? st.skew_ppb : INT32_MIN;", "t->skew_ppb = st.skew_ppb;"),
    ("uncertainty rounded down", O, "u = (st->unc_us + 9u) / 10u;", "u = st->unc_us / 10u;"),
    ("uncertainty not limited", O, "return u > 254u ? 254u : (uint8_t)u;", "return (uint8_t)u;"),
    ("health log_dropped missing", O, "lh.log_dropped = log_dropped;", ""),
    ("health imu state in the gnss slot", O, "lh.gnss_state = h->gnss_state;", "lh.gnss_state = h->imu_state;"),
    ("status frame schema minor", O, "s.schema_minor = GI_SCHEMA_MINOR;", "s.schema_minor = 5;"),
    ("counters frame without the drop count", O, "c.can_tx_dropped = h->can_tx_dropped;", ""),
    ("file start says raw logged when daily", O, "h.raw_imu_logged = !daily;", "h.raw_imu_logged = true;"),
    ("file start not marked thinned", O, "h.thinned_daily = daily;", "h.thinned_daily = false;"),
    ("file start continued flag lost", O, "h.continued = continued;", ""),
    ("calibration record range ignored", O, "c.accel_fs_g = g->cfg.accel_fs_g;", "c.accel_fs_g = 16;"),
    ("calibration record gyro range ignored", O, "c.gyro_fs_dps = g->cfg.gyro_fs_dps;", "c.gyro_fs_dps = 2000;"),
    ("calibration period wrong", O, "c.period_mticks = gi_st_period_mticks(ISM_ODR_833_COEFF);", "c.period_mticks = 48000;"),
    ("calibration claims quality", O, "c.quality = LR_Q_NONE;", "c.quality = LR_Q_STORED;"),
    # --- time sync ---
    ("sync not started on an edge", O, "if (!((new_edge && gap_ok) || fallback)) {", "if (!fallback) {"),
    ("sync gap check ignored", O, "if (!((new_edge && gap_ok) || fallback)) {", "if (!(new_edge || fallback)) {"),
    ("sync fallback at once", OH, "#define GO_SYNC_FALLBACK_US 1100000u", "#define GO_SYNC_FALLBACK_US 100000u"),
    ("sync edges not remembered", O, "s->edges_seen = tb->edges;", ""),
    ("sync frame not queued", O, "(void)spsc_push(g->can, &f500);", ""),
    ("sync second pair while waiting", O, "if (gi_us_diff(now_us, s->queued_us) <= (int32_t)GO_SYNC_TIMEOUT_US) {\n\t\t\treturn;", "if (false) {\n\t\t\treturn;"),
    ("sync sequence not advanced", O, "s->seq++;\n\tgi_tb_fill_pair", "gi_tb_fill_pair"),
    ("sync stamp taken as the start of the frame", O, "s->pair.sync_tx_us = s->stamp_us - GO_SYNC_FRAME_DELAY_US;", "s->pair.sync_tx_us = s->stamp_us;"),
    ("sync frame delay 216", OH, "#define GO_SYNC_FRAME_DELAY_US 240u", "#define GO_SYNC_FRAME_DELAY_US 216u"),
    ("sync stamp from the queue time", O, "s->pair.sync_tx_us = s->stamp_us - GO_SYNC_FRAME_DELAY_US;", "s->pair.sync_tx_us = s->queued_us;"),
    ("sync stamp accepted twice", O, "!g->sync.have_stamp && seq == g->sync.seq) {", "seq == g->sync.seq) {"),
    ("sync stamp of a given-up pair accepted", O, "&& seq == g->sync.seq) {", ") {"),
    ("sync follow-up before the stamp", O, "if (!s->have_stamp) {\n\t\tif (gi_us_diff", "if (false) {\n\t\tif (gi_us_diff"),
    ("sync follow-up sent twice", O, "s->awaiting = false;\n\tg->st.sync_followed++;", "g->st.sync_followed++;"),
    ("sync never given up", O, "if (gi_us_diff(now_us, s->queued_us) > (int32_t)GO_SYNC_TIMEOUT_US) {\n\t\t\ts->awaiting = false;", "if (false) {\n\t\t\ts->awaiting = false;"),
    ("sync timeout 5 s", OH, "#define GO_SYNC_TIMEOUT_US 500000u", "#define GO_SYNC_TIMEOUT_US 5000000u"),
]


def run(cmd, cwd, timeout=120):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:  # a mutation that makes the code loop forever is a failed test, not a hang
        return subprocess.CompletedProcess(cmd, 124, "", "timeout")


def main():
    survived = broken = 0
    targets = ["test_gpsimu_out", "test_imu_ism330"]
    with tempfile.TemporaryDirectory() as tmp:  # one copy and one build tree: each mutation is rebuilt incrementally, then undone
        for d in ("DataLogger_Node", "can"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d), ignore=shutil.ignore_patterns("build*", "__pycache__", "*.zip"))
        b = os.path.join(tmp, "b")
        if run(["cmake", "-S", "DataLogger_Node/tests", "-B", b], tmp).returncode != 0 or run(["cmake", "--build", b, "--target", *targets, "-j", "8"], tmp, 600).returncode != 0:
            print("the unmutated tree does not build")
            sys.exit(2)
        if any(run([os.path.join(b, t)], tmp).returncode != 0 for t in targets):
            print("the unmutated tests fail")
            sys.exit(2)
        for name, path, old, new in MUTATIONS:
            f = os.path.join(tmp, path)
            text = open(f).read()
            if old not in text:
                print(f"BROKEN    (text not found) {name}", flush=True)
                broken += 1
                continue
            open(f, "w").write(text.replace(old, new, 1))
            try:
                built = run(["cmake", "--build", b, "--target", *targets, "-j", "8"], tmp, 600)
                if built.returncode != 0:
                    print(f"BROKEN    (does not build) {name}", flush=True)
                    broken += 1
                    continue
                killed = any(run([os.path.join(b, t)], tmp).returncode != 0 for t in targets)
                print(("killed    " if killed else "SURVIVED  ") + name, flush=True)
                survived += 0 if killed else 1
            finally:
                open(f, "w").write(text)
    total = len(MUTATIONS)
    print(f"{total - survived - broken}/{total} mutations killed, {survived} survived, {broken} broken")
    sys.exit(1 if survived or broken else 0)


if __name__ == "__main__":
    main()

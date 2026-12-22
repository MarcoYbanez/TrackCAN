#!/usr/bin/env python3
"""Mutation check for the DataLogger GPS/IMU firmware layer (TCAN-49): break the code in one known way and require that the host tests FAIL.
A surviving mutation means a test is missing; a mutation that does not build or whose text is not found is reported as BROKEN (not as killed).
Works on temporary copies, never on the repo.

    python3 -I scripts/mutation_check_gpsimu_fw.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = "DataLogger_Node/src/gpsimu/"
U, P, I, G, R, H = SRC + "gnss_ubx.c", SRC + "gnss_pipe.c", SRC + "imu_ism330.c", SRC + "gpt_capture.c", SRC + "spsc_ring.c", SRC + "imu_ism330.h"
GH, UH = SRC + "gpt_capture.h", SRC + "gnss_ubx.h"
MUTATIONS = [  # (name, file, old, new)
    # --- UBX framing ---
    ("UBX: Fletcher B sum adds the data, not A", U, "b = (uint8_t)(b + a);", "b = (uint8_t)(b + data[i]);"),
    ("UBX: checksum starts after the class byte", U, "ubx_checksum(&p->buf[2], (size_t)(4u + len), &a, &b);", "ubx_checksum(&p->buf[3], (size_t)(3u + len), &a, &b);"),
    ("UBX: only CK_A compared", U, "if (a != p->buf[UBX_HEADER_LEN + len] || b != p->buf[UBX_HEADER_LEN + len + 1u])", "if (a != p->buf[UBX_HEADER_LEN + len])"),
    ("UBX: length byte order swapped", U, "len = (uint16_t)((uint16_t)p->buf[4] | (uint16_t)((uint16_t)p->buf[5] << 8));", "len = (uint16_t)((uint16_t)p->buf[5] | (uint16_t)((uint16_t)p->buf[4] << 8));"),
    ("UBX: 96-byte payload refused", U, "if (len > UBX_PAYLOAD_MAX) {", "if (len >= UBX_PAYLOAD_MAX) {"),
    ("UBX: 97-byte payload accepted into a buffer too small (limit raised)", UH, "#define UBX_PAYLOAD_MAX 96u", "#define UBX_PAYLOAD_MAX 200u"),
    ("UBX: bad checksum drops the whole frame (no resync inside it)", U, "p->bad_checksum++;\n\t\t\tdrop(p, 1u);", "p->bad_checksum++;\n\t\t\tdrop(p, total);"),
    ("UBX: B5 B5 62 loses the frame", U, "p->skipped++;\n\t\t\tdrop(p, 1u); /* a B5 B5 62", "p->skipped++;\n\t\t\tdrop(p, 2u); /* a B5 B5 62"),
    ("UBX: over-long header waits for its payload", U, "p->too_long++;\n\t\t\tdrop(p, 1u);", "p->too_long++;\n\t\t\treturn frames;"),
    ("UBX: frames never counted", U, "p->frames++;\n\t\tframes++;", "frames++;"),
    ("UBX: VALSET layers byte lost", U, "pl[k++] = layers;", "pl[k++] = 0;"),
    ("UBX: 2-byte VALSET value written as 1 byte", U, "size_code == 3u ? 2u", "size_code == 3u ? 1u"),
    ("UBX: TIM-TP key is the UART2 one", UH, "0x2091017eu", "0x2091017fu"),
    ("UBX: RATE-MEAS key wrong", UH, "0x30210001u", "0x30210003u"),
    # --- NAV-PVT ---
    ("PVT: lat and lon offsets swapped", U, "e->lon_e7 = rd32s(&pl[24]);\n\te->lat_e7 = rd32s(&pl[28]);", "e->lon_e7 = rd32s(&pl[28]);\n\te->lat_e7 = rd32s(&pl[24]);"),
    ("PVT: speed scale x3.6 only (not x0.36)", U, "(uint64_t)g_speed : 0u, 36, 100, 65534u)", "(uint64_t)g_speed : 0u, 36, 10, 65534u)"),
    ("PVT: altitude in 2.5 m steps", U, "(hmsl >= 0 ? 125 : -125)) / 250;", "(hmsl >= 0 ? 125 : -125)) / 2500;"),
    ("PVT: altitude rounds toward zero at -125", U, "(hmsl >= 0 ? 125 : -125)) / 250;", "(hmsl >= 0 ? 125 : 125)) / 250;"),
    ("PVT: negative nano truncated, not floored", U, "ns >= 0 ? ns / 1000000 : -((-ns + 999999) / 1000000)", "ns / 1000000"),
    ("PVT: gnssFixOK ignored", U, "&& fix_ok && llh_ok;", "&& llh_ok;"),
    ("PVT: invalidLlh polarity wrong", U, "llh_ok = (pl[78] & 1u) == 0u;", "llh_ok = (pl[78] & 1u) != 0u;"),
    ("PVT: UTC accepted without fullyResolved", U, "e->time_of_day_valid && e->fully_resolved && year", "e->time_of_day_valid && year"),
    ("PVT: leap second 60 accepted", U, "sec <= 59u", "sec <= 60u"),
    ("PVT: course given at any speed", U, "g_speed >= GNSS_COURSE_MIN_SPEED_MM_S", "g_speed >= 0"),
    ("PVT: course 360.00 not wrapped to 0", U, "c >= 36000u ? 0u : c", "c"),
    ("PVT: hAcc scale wrong", U, "scale_sat(rd32(&pl[40]), 1, 10, 65534u)", "scale_sat(rd32(&pl[40]), 1, 100, 65534u)"),
    ("PVT: 2D fix given an altitude", U, "fix_3d = fix_pos && (fix == 3u || fix == 4u);", "fix_3d = fix_pos;"),
    ("PVT: altitude range not checked", U, "q >= -32767 && q <= 32767;", "true;"),
    ("PVT: civil date month shift wrong", U, "(month > 2u ? month - 3u : month + 9u)", "(month > 2u ? month - 2u : month + 9u)"),
    ("PVT: satellites not saturated", U, "e->num_sv = pl[23] > 254u ? 254u : pl[23];", "e->num_sv = pl[23];"),
    # --- ISM330DHCX ---
    ("IMU: accel FS encoding in range order", I, "c->accel_fs_g == 2 ? 0u : c->accel_fs_g == 16 ? 1u : c->accel_fs_g == 4 ? 2u : 3u", "c->accel_fs_g == 2 ? 0u : c->accel_fs_g == 4 ? 1u : c->accel_fs_g == 8 ? 2u : 3u"),
    ("IMU: gyro 2000 dps encoded as 1000", I, "default: v |= 0x0Cu; break; /* 2000 */", "default: v |= 0x08u; break; /* 2000 */"),
    ("IMU: WHO_AM_I value wrong", H, "ISM_WHO_AM_I_VALUE 0x6Bu", "ISM_WHO_AM_I_VALUE 0x6Au"),
    ("IMU: identity not checked", I, "if (b != ISM_WHO_AM_I_VALUE) {", "if (false) {"),
    ("IMU: DEVICE_CONF bit wrong", H, "ISM_CTRL9_XL_DEVICE_CONF 0x02u", "ISM_CTRL9_XL_DEVICE_CONF 0x01u"),
    ("IMU: I2C_disable bit wrong", H, "ISM_CTRL4_C_I2C_DISABLE 0x04u", "ISM_CTRL4_C_I2C_DISABLE 0x08u"),
    ("IMU: CTRL9_XL written without keeping its other bits", I, "(uint8_t)(b | ISM_CTRL9_XL_DEVICE_CONF)", "ISM_CTRL9_XL_DEVICE_CONF"),
    ("IMU: soft reset not sent", I, "TRY(wr(m, ISM_REG_CTRL3_C, ISM_CTRL3_C_SW_RESET));", ""),
    ("IMU: data-ready left latched", H, "ISM_COUNTER_BDR_DATAREADY_PULSED 0x80u", "ISM_COUNTER_BDR_DATAREADY_PULSED 0x00u"),
    ("IMU: timestamp counter not enabled", H, "ISM_CTRL10_C_TIMESTAMP_EN 0x20u", "ISM_CTRL10_C_TIMESTAMP_EN 0x10u"),
    ("IMU: FIFO mode not continuous", I, "(ts_bits << 6) | 0x06u", "(ts_bits << 6) | 0x01u"),
    ("IMU: timestamp decimation 8 and 32 swapped", I, "cfg->ts_decimation == 8 ? 2u : 3u", "cfg->ts_decimation == 8 ? 3u : 2u"),
    ("IMU: batch rate of the gyro not set", I, "(uint8_t)((ISM_ODR_833_CODE << 4) | ISM_ODR_833_CODE)", "(uint8_t)ISM_ODR_833_CODE"),
    ("IMU: INT1 on the wrong source", H, "ISM_INT1_DRDY_XL 0x01u", "ISM_INT1_DRDY_XL 0x02u"),
    ("IMU: register read-back skipped", I, "if (back != v) {", "if (false) {"),
    ("IMU: sample period of the wrong ODR", H, "ISM_ODR_833_COEFF 8u", "ISM_ODR_833_COEFF 4u"),
    ("IMU: tag parity inverted", I, "return (tag & 1u) == 0u;", "return (tag & 1u) == 1u;"),
    ("IMU: parity errors decoded anyway", I, "if (!imu_tag_parity_ok(p[0])) {", "if (false) {"),
    ("IMU: FIFO count loses its top bits", I, "((uint32_t)(st[1] & 0x03u) << 8)", "0u"),
    ("IMU: overrun flag bit wrong", H, "ISM_FIFO_STATUS2_OVR_IA 0x40u", "ISM_FIFO_STATUS2_OVR_IA 0x20u"),
    ("IMU: latched overrun flag ignored", I, "(ISM_FIFO_STATUS2_OVR_IA | ISM_FIFO_STATUS2_OVR_LATCHED)", "(ISM_FIFO_STATUS2_OVR_IA)"),
    ("IMU: decoder not restarted after an overrun", I, "\t\tgi_st_fifo_reset(&m->fifo); /* words were overwritten: the counting since the last timestamp word is wrong */\n", ""),
    ("IMU: burst of 4 words", H, "ISM_BURST_WORDS 8u", "ISM_BURST_WORDS 4u"),
    ("IMU: poll ignores max_words", I, "left = diff < max_words ? diff : max_words;", "left = diff;"),
    ("IMU: dropped items not counted", I, "m->items_dropped++;", ""),
    ("IMU: FIFO read error does not restart the decoder", I, "gi_st_fifo_reset(&m->fifo); /* some words of this burst may be gone */", ""),
    # --- GPT2 capture ---
    ("GPT: PPS ISR reads capture register 1", G, "uint32_t t = c->r->ICR[1];", "uint32_t t = c->r->ICR[0];"),
    ("GPT: prescaler 25", GH, "GPTC_PR_DIV24 23u", "GPTC_PR_DIV24 24u"),
    ("GPT: 23 put in the 4-bit PRESCALER24M field", GH, "GPTC_PR_DIV24 23u", "GPTC_PR_DIV24 (23u << 12)"),
    ("GPT: clock source not the 24 MHz oscillator", GH, "GPTC_CR_CLKSRC_24M (5u << 6)", "GPTC_CR_CLKSRC_24M (1u << 6)"),
    ("GPT: PPS captured on the falling edge", GH, "GPTC_CR_IM2_RISING (1u << 18)", "GPTC_CR_IM2_RISING (2u << 18)"),
    ("GPT: ISR clears every flag", G, "c->r->SR = GPTC_SR_IF2;", "c->r->SR = GPTC_SR_ALL;"),
    ("GPT: counter not restarted at enable", G, "GPTC_CR_FRR | GPTC_CR_ENMOD |", "GPTC_CR_FRR |"),
    ("GPT: capture interrupt bit wrong", GH, "GPTC_IR_IF2IE (1u << 4)", "GPTC_IR_IF2IE (1u << 5)"),
    ("GPT: flags not cleared before enabling", G, "c->r->SR = GPTC_SR_ALL; /* step 7 */", ""),
    ("GPT: INT1 edges not counted", G, "c->imu_edges++;", ""),
    # --- rings ---
    ("RING: overflow not counted", R, "atomic_fetch_add_explicit(&r->overflow, 1u, memory_order_relaxed);", ""),
    ("RING: one item too many accepted", R, "if (used >= r->cap) {", "if (used > r->cap) {"),
    ("RING: non power of two accepted", R, "(cap & (cap - 1u)) != 0u", "false"),
    ("RING: pop returns the newest", R, "&r->buf[(tail & (r->cap - 1u)) * r->item_size]", "&r->buf[((head - 1u) & (r->cap - 1u)) * r->item_size]"),
    # --- pipeline ---
    ("PIPE: chunks always before edges", P, "gi_us_diff(p->edge_us, p->chunk.rx_us) <= 0", "false"),
    ("PIPE: edges always before chunks", P, "(!p->have_chunk || gi_us_diff(p->edge_us, p->chunk.rx_us) <= 0)", "true"),
    ("PIPE: local time search moves the wrong way", P, "x = (uint32_t)((int64_t)x + (int64_t)utc_us - (int64_t)y);", "x = (uint32_t)((int64_t)x - (int64_t)utc_us + (int64_t)y);"),
    ("PIPE: epochs numbered all alike", P, "e.nav_seq = p->nav_seq++;", "e.nav_seq = p->nav_seq;"),
    ("PIPE: epochs anchored before the lock", P, "if (e.utc_valid && st.time_valid) {", "if (e.utc_valid) {"),
    ("PIPE: TIM-TP time stamp is the PPS capture, not its arrival", P, "gi_tb_on_time_msg(p->tb, p->rx_us,", "gi_tb_on_time_msg(p->tb, 0,"),
    ("PIPE: epochs overflow not counted", P, "p->epochs_dropped++;", ""),
    ("PIPE: NAK not remembered", P, "p->last_nak_id = f->payload[1];", ""),
]


def run(cmd, cwd, timeout=120):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:  # a mutation that makes the code loop forever is a failed test, not a hang
        return subprocess.CompletedProcess(cmd, 124, "", "timeout")


def main():
    survived = broken = 0
    targets = ["test_gnss_ubx", "test_imu_ism330", "test_capture_pipe"]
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

/*******************************************************
 * @file test_gpsimu.c
 * @brief Host tests for the GPS/IMU CAN schema (TCAN-50): the DBC-generated pack/unpack code and
 * can/common/trackcan_gpsimu.c.
 *
 * Expected frame bytes are worked out by hand from can/trackcan.dbc (little-endian, scale applied, bit n of
 * a byte = signal bit), NOT produced by the code under test. Same vectors are cross-checked against an
 * independent decoder (cantools in Python) by scripts/test_trackcan_dbc.py.
 *******************************************************/

/*******************************************************
 * Includes
 *******************************************************/
#include <stdio.h>
#include <string.h>

#include "trackcan_gpsimu.h"

/*******************************************************
 * Macros
 *******************************************************/
#define CHECK(cond)                                                                                \
    do {                                                                                           \
        l_checks++;                                                                                \
        if (!(cond)) {                                                                             \
            l_failures++;                                                                          \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                 \
        }                                                                                          \
    } while (0)

#define CHECK_BYTES(actual, ...)                                                                   \
    do {                                                                                           \
        static const uint8_t exp_[] = {__VA_ARGS__};                                               \
        CHECK(memcmp((actual), exp_, sizeof(exp_)) == 0);                                          \
    } while (0)

#define QLEN 128

/*******************************************************
 * Static Variables
 *******************************************************/
static int l_checks;
static int l_failures;

static uint32_t l_now;
static tcan_frame_t l_q[QLEN];
static int l_head, l_tail;
static tcan_frame_t l_sent[QLEN];
static int l_sent_n;

/*******************************************************
 * Static Function Definitions
 *******************************************************/
static int fake_send(const tcan_frame_t *f)
{
    l_sent[l_sent_n++ % QLEN] = *f;
    return 0;
}

static int fake_receive(tcan_frame_t *f)
{
    if (l_head == l_tail) {
        return 0;
    }
    *f = l_q[l_head];
    l_head = (l_head + 1) % QLEN;
    return 1;
}

static uint32_t fake_now(void)
{
    return l_now;
}

static const tcan_port_t l_port = {fake_send, fake_receive, fake_now};

static void inject(const tcan_frame_t *f)
{
    l_q[l_tail] = *f;
    l_tail = (l_tail + 1) % QLEN;
}

/* The epoch used by most tests: every field valid, values chosen so each byte is distinct. */
static struct gi_gnss_epoch good_epoch(uint8_t seq)
{
    struct gi_gnss_epoch e;

    memset(&e, 0, sizeof(e));
    e.nav_seq = seq;
    e.clock_epoch = 0x05;
    e.pos_valid = true;
    e.lat_e7 = 471234567;
    e.lon_e7 = -1224194000;
    e.alt_valid = true;
    e.alt_q = 1234;
    e.fix_type = 3;
    e.time_anchored = true;
    e.nav_time_valid = true;
    e.nav_time_us = 0xFFFFFFF0u;
    e.hacc_valid = true;
    e.hacc_cm = 150;
    e.vacc_valid = true;
    e.vacc_cm = 300;
    e.num_sv_valid = true;
    e.num_sv = 12;
    e.speed_valid = true;
    e.speed_kmh_x100 = 12345;
    e.course_valid = true;
    e.course_cdeg = 35999;
    e.speed_acc_valid = true;
    e.speed_acc_kmh_x100 = 25;
    e.course_acc_valid = true;
    e.course_acc_deg = 3;
    e.utc_valid = true;
    e.unix_sec = 1765000000u;
    e.utc_ms = 999;
    e.date_valid = e.time_of_day_valid = e.fully_resolved = true;
    return e;
}

static void test_gnss_hand_bytes(void)
{
    struct gi_gnss_epoch e = good_epoch(0xFE);
    tcan_frame_t f[GI_GNSS_FRAMES];

    gi_gnss_pack(&e, f);
    CHECK(f[0].id == 0x510 && f[1].id == 0x511 && f[2].id == 0x512 && f[3].id == 0x513 && f[4].id == 0x514);
    for (int i = 0; i < 5; i++) {
        CHECK(f[i].dlc == 8);
    }
    /* Fix: lat 471234567 = 0x1C167807, alt 1234 = 0x04D2, seq FE, byte 7 = fix 3 | pos 8 | alt 16 | anchored 32 | time 64 = 0x7B */
    CHECK_BYTES(f[0].data, 0x07, 0x78, 0x16, 0x1C, 0xD2, 0x04, 0xFE, 0x7B);
    /* Lon: -1224194000 = 0xB7084830, hacc 150 = 0x0096, seq, 12 sats */
    CHECK_BYTES(f[1].data, 0x30, 0x48, 0x08, 0xB7, 0x96, 0x00, 0xFE, 0x0C);
    /* Motion: 12345 = 0x3039, course 35999 = 0x8C9F, speed acc 25, course acc 3, seq */
    CHECK_BYTES(f[2].data, 0x39, 0x30, 0x9F, 0x8C, 0x19, 0x00, 0x03, 0xFE);
    /* Time: 1765000000 = 0x6933C340, ms 999 = 0x03E7, seq, flags bits 0..2 = 7 */
    CHECK_BYTES(f[3].data, 0x40, 0xC3, 0x33, 0x69, 0xE7, 0x03, 0xFE, 0x07);
    /* Timing: 0xFFFFFFF0, vacc 300 = 0x012C, seq, epoch 5 */
    CHECK_BYTES(f[4].data, 0xF0, 0xFF, 0xFF, 0xFF, 0x2C, 0x01, 0xFE, 0x05);
}

static void test_gnss_invalid_and_boundaries(void)
{
    struct gi_gnss_epoch e;
    struct gi_gnss_epoch d;
    struct gi_gnss_asm a;
    tcan_frame_t f[GI_GNSS_FRAMES];

    /* Everything invalid: sentinels on the wire, and the flags clear. A valid 0 is a different byte string. */
    memset(&e, 0, sizeof(e));
    e.nav_seq = 0;
    gi_gnss_pack(&e, f);
    CHECK_BYTES(f[0].data, 0x00, 0x00, 0x00, 0x80, 0x00, 0x80, 0x00, 0x00);
    CHECK_BYTES(f[1].data, 0x00, 0x00, 0x00, 0x80, 0xFF, 0xFF, 0x00, 0xFF);
    CHECK_BYTES(f[2].data, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00);
    CHECK_BYTES(f[3].data, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0x00);
    CHECK_BYTES(f[4].data, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xFF, 0x00, 0x00);
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 5; i++) {
        (void)gi_gnss_asm_feed(&a, &f[i], &d);
    }
    CHECK(!d.pos_valid && !d.alt_valid && !d.speed_valid && !d.course_valid && !d.hacc_valid && !d.vacc_valid);
    CHECK(!d.num_sv_valid && !d.speed_acc_valid && !d.course_acc_valid && !d.utc_valid);

    /* A real zero is NOT invalid: lat 0, lon 0, alt 0, speed 0, course 0 (north), 0 sats. */
    e = good_epoch(1);
    e.lat_e7 = 0;
    e.lon_e7 = 0;
    e.alt_q = 0;
    e.speed_kmh_x100 = 0;
    e.course_cdeg = 0;
    e.num_sv = 0;
    gi_gnss_pack(&e, f);
    CHECK_BYTES(f[0].data, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x7B);
    CHECK_BYTES(f[2].data, 0x00, 0x00, 0x00, 0x00, 0x19, 0x00, 0x03, 0x01);
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 5; i++) {
        (void)gi_gnss_asm_feed(&a, &f[i], &d);
    }
    CHECK(d.pos_valid && d.alt_valid && d.speed_valid && d.course_valid && d.num_sv_valid);
    CHECK(d.lat_e7 == 0 && d.course_cdeg == 0 && d.speed_kmh_x100 == 0);

    /* Boundaries: lat -90 and +90, lon +180, altitude +-8191.75 m (raw +-32767). */
    e = good_epoch(2);
    e.lat_e7 = -900000000;
    e.lon_e7 = 1800000000;
    e.alt_q = -32767;
    gi_gnss_pack(&e, f);
    CHECK_BYTES(f[0].data, 0x00, 0x17, 0x5B, 0xCA, 0x01, 0x80);
    CHECK_BYTES(f[1].data, 0x00, 0xD2, 0x49, 0x6B);
    e.lat_e7 = 900000000;
    e.alt_q = 32767;
    gi_gnss_pack(&e, f);
    CHECK_BYTES(f[0].data, 0x00, 0xE9, 0xA4, 0x35, 0xFF, 0x7F);

    /* A producer that claims valid but passes the sentinel value still sends invalid. */
    e = good_epoch(3);
    e.lat_e7 = GI_I32_INVALID;
    gi_gnss_pack(&e, f);
    CHECK_BYTES(f[0].data, 0x00, 0x00, 0x00, 0x80);
    CHECK((f[0].data[7] & 0x08) == 0);

    /* Saturating fields never take the invalid code: 65535 cm accuracy goes out as 65534. */
    e = good_epoch(4);
    e.hacc_cm = 0xFFFF;
    e.course_acc_deg = 255;
    gi_gnss_pack(&e, f);
    CHECK(f[1].data[4] == 0xFE && f[1].data[5] == 0xFF);
    CHECK(f[2].data[6] == 0xFE);

    /* A course above 359.99 deg cannot be real: invalid. */
    e = good_epoch(5);
    e.course_cdeg = 36000;
    gi_gnss_pack(&e, f);
    CHECK(f[2].data[2] == 0xFF && f[2].data[3] == 0xFF);

    /* UTC needs all three GNSS flags: unix time with one flag missing is not valid. */
    e = good_epoch(6);
    gi_gnss_pack(&e, f);
    f[3].data[7] = 0x03; /* fully_resolved cleared on the wire */
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 5; i++) {
        (void)gi_gnss_asm_feed(&a, &f[i], &d);
    }
    CHECK(!d.utc_valid && d.date_valid && d.time_of_day_valid && !d.fully_resolved);
}

static void test_gnss_assembly(void)
{
    struct gi_gnss_asm a;
    struct gi_gnss_epoch e5 = good_epoch(5);
    struct gi_gnss_epoch e6 = good_epoch(6);
    struct gi_gnss_epoch out;
    tcan_frame_t f5[5], f6[5];
    static const int order[5] = {4, 2, 0, 3, 1};

    gi_gnss_pack(&e5, f5);
    e6.lat_e7 = 111;
    gi_gnss_pack(&e6, f6);

    /* In order: complete only on the fifth frame */
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 4; i++) {
        CHECK(gi_gnss_asm_feed(&a, &f5[i], &out) == GI_FEED_PARTIAL);
    }
    CHECK(gi_gnss_asm_feed(&a, &f5[4], &out) == GI_FEED_COMPLETE);
    CHECK(out.nav_seq == 5 && out.lat_e7 == 471234567 && out.lon_e7 == -1224194000 && out.nav_time_us == 0xFFFFFFF0u);
    CHECK(out.utc_valid && out.unix_sec == 1765000000u && out.clock_epoch == 5);

    /* Reordered frames still assemble to the same epoch */
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 4; i++) {
        CHECK(gi_gnss_asm_feed(&a, &f5[order[i]], &out) == GI_FEED_PARTIAL);
    }
    CHECK(gi_gnss_asm_feed(&a, &f5[order[4]], &out) == GI_FEED_COMPLETE);
    CHECK(out.lat_e7 == 471234567 && out.speed_kmh_x100 == 12345 && out.vacc_cm == 300);

    /* A missing frame: the next epoch starts, the old one is counted incomplete and is never merged */
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 5; i++) {
        if (i != 3) { /* the Time frame of epoch 5 is lost */
            (void)gi_gnss_asm_feed(&a, &f5[i], &out);
        }
    }
    CHECK(a.complete == 0);
    CHECK(gi_gnss_asm_feed(&a, &f6[0], &out) == GI_FEED_PARTIAL);
    CHECK(a.incomplete == 1);
    for (int i = 1; i < 4; i++) {
        (void)gi_gnss_asm_feed(&a, &f6[i], &out);
    }
    CHECK(gi_gnss_asm_feed(&a, &f6[4], &out) == GI_FEED_COMPLETE);
    CHECK(out.nav_seq == 6 && out.lat_e7 == 111 && out.unix_sec == 1765000000u && a.complete == 1);

    /* A late frame of an older epoch is dropped and changes nothing */
    CHECK(gi_gnss_asm_feed(&a, &f5[3], &out) == GI_FEED_LATE);
    CHECK(a.late == 1 && a.complete == 1);
    /* A duplicate of a delivered epoch is dropped too: no second COMPLETE */
    CHECK(gi_gnss_asm_feed(&a, &f6[4], &out) == GI_FEED_LATE);
    CHECK(a.duplicate == 1 && a.complete == 1);

    /* Frames of two epochs interleaved: epoch 6 starts, then a straggler from 5 arrives */
    gi_gnss_asm_init(&a);
    (void)gi_gnss_asm_feed(&a, &f5[0], &out);
    (void)gi_gnss_asm_feed(&a, &f6[0], &out);
    CHECK(gi_gnss_asm_feed(&a, &f5[1], &out) == GI_FEED_LATE);
    CHECK(a.parts == 0x01);

    /* Sequence wrap 255 -> 0: 0 is newer than 255 */
    {
        struct gi_gnss_epoch e255 = good_epoch(255);
        struct gi_gnss_epoch e0 = good_epoch(0);
        tcan_frame_t f255[5], f0[5];

        gi_gnss_pack(&e255, f255);
        gi_gnss_pack(&e0, f0);
        gi_gnss_asm_init(&a);
        for (int i = 0; i < 5; i++) {
            (void)gi_gnss_asm_feed(&a, &f255[i], &out);
        }
        CHECK(a.complete == 1 && out.nav_seq == 255);
        for (int i = 0; i < 4; i++) {
            CHECK(gi_gnss_asm_feed(&a, &f0[i], &out) == GI_FEED_PARTIAL);
        }
        CHECK(gi_gnss_asm_feed(&a, &f0[4], &out) == GI_FEED_COMPLETE && out.nav_seq == 0);
        CHECK(a.late == 0 && a.incomplete == 0 && a.complete == 2);
    }

    /* Wrong length or foreign ID: ignored */
    {
        tcan_frame_t bad = f5[0];

        bad.dlc = 7;
        CHECK(gi_gnss_asm_feed(&a, &bad, &out) == GI_FEED_IGNORED);
        bad = f5[0];
        bad.id = 0x300;
        CHECK(gi_gnss_asm_feed(&a, &bad, &out) == GI_FEED_IGNORED);
    }
}

static void test_imu(void)
{
    struct gi_imu_sample s;
    struct gi_imu_sample out;
    struct gi_imu_asm a;
    tcan_frame_t f[2];

    memset(&s, 0, sizeof(s));
    s.imu_seq = 0x7F;
    s.accel_valid = true;
    s.accel_mg[0] = 1000;
    s.accel_mg[1] = -500;
    s.accel_mg[2] = 32767;
    s.accel_sat = true;
    s.accel_cal = true;
    s.gyro_valid = true;
    s.gyro_dps_x10[0] = -1;
    s.gyro_dps_x10[1] = 3276;
    s.gyro_dps_x10[2] = -32767;
    s.gyro_cal = true;
    s.gyro_repeated = true;
    gi_imu_pack(&s, f);
    CHECK(f[0].id == 0x520 && f[1].id == 0x521 && f[0].dlc == 8 && f[1].dlc == 8);
    /* accel 1000 = 0x03E8, -500 = 0xFE0C, 32767 = 0x7FFF, seq, flags valid|sat|cal = 7 */
    CHECK_BYTES(f[0].data, 0xE8, 0x03, 0x0C, 0xFE, 0xFF, 0x7F, 0x7F, 0x07);
    /* gyro -1 = 0xFFFF, 3276 = 0x0CCC, -32767 = 0x8001, seq, flags valid|cal|repeated = 1+4+8 = 0x0D */
    CHECK_BYTES(f[1].data, 0xFF, 0xFF, 0xCC, 0x0C, 0x01, 0x80, 0x7F, 0x0D);

    gi_imu_asm_init(&a);
    CHECK(gi_imu_asm_feed(&a, &f[1], &out) == GI_FEED_PARTIAL); /* gyro first: reordered */
    CHECK(gi_imu_asm_feed(&a, &f[0], &out) == GI_FEED_COMPLETE);
    CHECK(out.accel_mg[1] == -500 && out.gyro_dps_x10[2] == -32767 && out.accel_sat && out.gyro_repeated);
    CHECK(out.accel_valid && out.gyro_valid && !out.gyro_sat);

    /* Invalid axes: sentinel on the wire, distinguishable from a real -32767 and from 0 */
    s.accel_valid = false;
    s.gyro_valid = false;
    gi_imu_pack(&s, f);
    CHECK_BYTES(f[0].data, 0x00, 0x80, 0x00, 0x80, 0x00, 0x80, 0x7F, 0x06);
    CHECK_BYTES(f[1].data, 0x00, 0x80, 0x00, 0x80, 0x00, 0x80, 0x7F, 0x0C);
    gi_imu_asm_init(&a);
    (void)gi_imu_asm_feed(&a, &f[0], &out);
    CHECK(gi_imu_asm_feed(&a, &f[1], &out) == GI_FEED_COMPLETE);
    CHECK(!out.accel_valid && !out.gyro_valid);
    /* A sample whose valid bit is set but one axis carries the sentinel is still invalid */
    f[0].data[6 + 1] |= 0x01;
    gi_imu_asm_init(&a);
    (void)gi_imu_asm_feed(&a, &f[0], &out);
    (void)gi_imu_asm_feed(&a, &f[1], &out);
    CHECK(!out.accel_valid);

    /* Missing samples: gaps in ImuSeq are counted, and the 255 -> 0 wrap is not a gap */
    gi_imu_asm_init(&a);
    {
        static const uint8_t seqs[] = {253, 254, 255, 0, 3, 4}; /* 1 and 2 are missing */
        struct gi_imu_sample x;

        memset(&x, 0, sizeof(x));
        x.accel_valid = x.gyro_valid = true;
        for (unsigned i = 0; i < sizeof(seqs); i++) {
            x.imu_seq = seqs[i];
            gi_imu_pack(&x, f);
            (void)gi_imu_asm_feed(&a, &f[0], &out);
            CHECK(gi_imu_asm_feed(&a, &f[1], &out) == GI_FEED_COMPLETE);
        }
        CHECK(a.complete == 6 && a.samples_lost == 2);
        /* an accel frame whose gyro never comes is abandoned when the next sample starts */
        x.imu_seq = 5;
        gi_imu_pack(&x, f);
        (void)gi_imu_asm_feed(&a, &f[0], &out);
        x.imu_seq = 6;
        gi_imu_pack(&x, f);
        CHECK(gi_imu_asm_feed(&a, &f[0], &out) == GI_FEED_PARTIAL);
        CHECK(a.incomplete == 1);
    }
}

static void test_attitude_and_anchor(void)
{
    struct gi_imu_attitude at = {.imu_seq = 9, .valid = true, .roll_cdeg = -1800, .pitch_cdeg = 450, .unc_valid = true, .unc_cdeg = 15};
    struct gi_imu_attitude back;
    struct gi_imu_anchor an = {.imu_seq = 0x0A, .clock_epoch = 0x05, .sample_time_us = 0xFFFFFF00u, .period_us = 10000};
    struct gi_imu_anchor anback;
    tcan_frame_t f;
    uint32_t t;

    gi_imu_attitude_pack(&at, &f);
    CHECK(f.id == 0x522 && f.dlc == 8);
    /* roll -1800 = 0xF8F8, pitch 450 = 0x01C2, seq 9, valid bit, unc 15 = 0x000F */
    CHECK_BYTES(f.data, 0xF8, 0xF8, 0xC2, 0x01, 0x09, 0x01, 0x0F, 0x00);
    CHECK(gi_imu_attitude_unpack(&f, &back) && back.valid && back.roll_cdeg == -1800 && back.pitch_cdeg == 450 && back.unc_valid);

    /* Not valid: sentinels, flag clear. Roll 0 / pitch 0 valid is different. */
    at.valid = false;
    at.unc_valid = false;
    gi_imu_attitude_pack(&at, &f);
    CHECK_BYTES(f.data, 0x00, 0x80, 0x00, 0x80, 0x09, 0x00, 0xFF, 0xFF);
    CHECK(gi_imu_attitude_unpack(&f, &back) && !back.valid && !back.unc_valid);
    at.valid = true;
    at.roll_cdeg = 0;
    at.pitch_cdeg = 0;
    gi_imu_attitude_pack(&at, &f);
    CHECK(gi_imu_attitude_unpack(&f, &back) && back.valid && back.roll_cdeg == 0);
    /* Yaw does not exist in this schema: byte 4 is the sample number, not an angle. */
    f.dlc = 6;
    CHECK(!gi_imu_attitude_unpack(&f, &back));

    gi_imu_anchor_pack(&an, &f);
    CHECK(f.id == 0x523);
    /* seq 0A, epoch 05, time 0xFFFFFF00, period 10000 = 0x2710 */
    CHECK_BYTES(f.data, 0x0A, 0x05, 0x00, 0xFF, 0xFF, 0xFF, 0x10, 0x27);
    CHECK(gi_imu_anchor_unpack(&f, &anback) && anback.sample_time_us == 0xFFFFFF00u && anback.period_us == 10000);

    /* Sample times: forward across the 32-bit rollover, and across the 8-bit seq wrap */
    CHECK(gi_imu_sample_time_us(&an, 0x0A, &t) && t == 0xFFFFFF00u);
    CHECK(gi_imu_sample_time_us(&an, 0x0B, &t) && t == 0x00002610u); /* 0xFFFFFF00 + 10000 wraps past 2^32 */
    CHECK(gi_imu_sample_time_us(&an, 0x09, &t) && t == 0xFFFFFF00u - 10000u);
    an.imu_seq = 250;
    CHECK(gi_imu_sample_time_us(&an, 4, &t) && t == 0xFFFFFF00u + 10u * 10000u); /* 250 -> 255 -> 0 .. 4 = +10 */
    CHECK(!gi_imu_sample_time_us(&an, (uint8_t)(250 + 61), &t) && !gi_imu_sample_time_us(&an, (uint8_t)(250 - 61), &t));
    CHECK(gi_imu_sample_time_us(&an, (uint8_t)(250 + 60), &t) && gi_imu_sample_time_us(&an, (uint8_t)(250 - 60), &t));
    an.period_us = GI_U16_INVALID;
    CHECK(!gi_imu_sample_time_us(&an, 250, &t));
}

static void test_time_rollover(void)
{
    uint64_t u = 0xFFFFFFF0u;

    CHECK(gi_us_diff(0x10u, 0xFFFFFFF0u) == 0x20);
    CHECK(gi_us_diff(0xFFFFFFF0u, 0x10u) == -0x20);
    CHECK(gi_us_diff(5, 5) == 0);
    CHECK(gi_us_diff(0x80000000u, 0u) == INT32_MIN); /* exactly half the range is the ambiguity limit: do not rely on it */
    CHECK(gi_us_diff(0x7FFFFFFFu, 0u) == INT32_MAX);

    u = gi_us_unwrap(u, 0x00000010u);
    CHECK(u == 0x100000010ull);
    u = gi_us_unwrap(u, 0x00000020u);
    CHECK(u == 0x100000020ull);
    u = gi_us_unwrap(u, 0x80000000u); /* 35.8 min later, still unambiguous */
    CHECK(u == 0x180000000ull);
    u = gi_us_unwrap(u, 0xFFFFFFFFu);
    u = gi_us_unwrap(u, 0x00000000u);
    CHECK(u == 0x200000000ull);
    /* a stamp slightly behind (late frame) goes backwards, never forwards by 2^32 */
    CHECK(gi_us_unwrap(0x200000010ull, 0xFFFFFFF0u) == 0x1FFFFFFF0ull);
    CHECK(gi_us_unwrap(0, 0xFFFFFFF0u) == (uint64_t)(int64_t)-16); /* from boot, a stamp before 0 is a negative value */
}

static struct gi_sync_pair good_sync(uint8_t seq)
{
    struct gi_sync_pair p;

    memset(&p, 0, sizeof(p));
    p.sync_seq = seq;
    p.clock_epoch = 3;
    p.state = 1;
    p.pps_valid = true;
    p.time_valid = true;
    p.uncertainty_valid = true;
    p.uncertainty_us = 500;
    p.unix_sec = 1765000000u;
    p.sync_tx_us = 0x00000100u;
    p.pps_capture_us = 0xFFFFFF00u; /* captured before the 32-bit wrap, sent after it: lag 0x200 */
    return p;
}

static void test_time_sync(void)
{
    struct gi_sync_pair p = good_sync(0xFF);
    struct gi_sync_pair out;
    struct gi_sync_rx r;
    tcan_frame_t s, u;

    gi_sync_pack(&p, &s, &u);
    CHECK(s.id == 0x500 && u.id == 0x501 && s.dlc == 8 && u.dlc == 8);
    /* seq FF, epoch 03, byte 2 = state 1 | pps 8 | time 16 = 0x19, uncertainty 500/10 = 50 = 0x32, unix 1765000000 = 0x6933C340 */
    CHECK_BYTES(s.data, 0xFF, 0x03, 0x19, 0x32, 0x40, 0xC3, 0x33, 0x69);
    /* follow-up: seq FF, epoch 03, sync tx 0x00000100, lag 0x200 */
    CHECK_BYTES(u.data, 0xFF, 0x03, 0x00, 0x01, 0x00, 0x00, 0x00, 0x02);

    gi_sync_rx_init(&r);
    CHECK(gi_sync_rx_status(&r, 0) == GI_SYNC_NEVER);
    CHECK(!gi_sync_rx_feed(&r, &s, 1000, &out));
    CHECK(gi_sync_rx_feed(&r, &u, 1001, &out));
    CHECK(out.sync_seq == 0xFF && out.clock_epoch == 3 && out.state == 1 && out.pps_valid && out.time_valid);
    CHECK(out.unix_sec == 1765000000u && out.sync_tx_us == 0x100u && out.pps_capture_us == 0xFFFFFF00u);
    CHECK(out.uncertainty_valid && out.uncertainty_us == 500);
    CHECK(gi_us_diff(out.sync_tx_us, out.pps_capture_us) == 0x200);

    /* Sync loss: OK up to 3 cycles (3000 ms) after the last pair, LOST after. */
    CHECK(gi_sync_rx_status(&r, 1001) == GI_SYNC_OK);
    CHECK(gi_sync_rx_status(&r, 1001 + 3000) == GI_SYNC_OK);
    CHECK(gi_sync_rx_status(&r, 1001 + 3001) == GI_SYNC_LOST);
    /* recovery on the next pair */
    p = good_sync(0x00);
    gi_sync_pack(&p, &s, &u);
    (void)gi_sync_rx_feed(&r, &s, 9000, &out);
    CHECK(gi_sync_rx_status(&r, 9000) == GI_SYNC_LOST); /* the sync alone is not enough, the follow-up carries the timestamp */
    CHECK(gi_sync_rx_feed(&r, &u, 9001, &out));
    CHECK(gi_sync_rx_status(&r, 9500) == GI_SYNC_OK && r.pairs == 2);
    /* the status survives the receiver's own 32-bit ms wrap */
    CHECK(gi_sync_rx_status(&r, 9001u + 3000u) == GI_SYNC_OK);
    {
        struct gi_sync_rx w;

        gi_sync_rx_init(&w);
        p = good_sync(1);
        gi_sync_pack(&p, &s, &u);
        (void)gi_sync_rx_feed(&w, &s, 0xFFFFFF00u, &out);
        (void)gi_sync_rx_feed(&w, &u, 0xFFFFFF01u, &out);
        CHECK(gi_sync_rx_status(&w, 0x00000100u) == GI_SYNC_OK);
        CHECK(gi_sync_rx_status(&w, 0xFFFFFF01u + 3001u) == GI_SYNC_LOST);
    }

    /* Missing and reordered frames */
    gi_sync_rx_init(&r);
    p = good_sync(10);
    gi_sync_pack(&p, &s, &u);
    CHECK(!gi_sync_rx_feed(&r, &u, 10, &out)); /* follow-up before its sync (reordered) */
    CHECK(r.unpaired == 1 && r.pairs == 0);
    CHECK(!gi_sync_rx_feed(&r, &s, 11, &out));
    CHECK(gi_sync_rx_feed(&r, &u, 12, &out)); /* now it pairs */
    {
        struct gi_sync_pair p2 = good_sync(11);
        tcan_frame_t s2, u2;

        gi_sync_pack(&p2, &s2, &u2);
        (void)gi_sync_rx_feed(&r, &s2, 1012, &out);
        /* a late follow-up of the OLD pair must not complete or disturb the pending one */
        CHECK(!gi_sync_rx_feed(&r, &u, 1013, &out));
        CHECK(r.unpaired == 2);
        CHECK(gi_sync_rx_feed(&r, &u2, 1014, &out) && out.sync_seq == 11);
        /* a sync whose follow-up is lost, then the next sync: counted unpaired */
        (void)gi_sync_rx_feed(&r, &s, 2000, &out);
        (void)gi_sync_rx_feed(&r, &s2, 3000, &out);
        CHECK(r.unpaired == 3);
    }

    /* A follow-up with the right SyncSeq but another ClockEpoch belongs to another clock: never paired */
    gi_sync_rx_init(&r);
    p = good_sync(20);
    gi_sync_pack(&p, &s, &u);
    (void)gi_sync_rx_feed(&r, &s, 0, &out);
    u.data[1] = 9;
    CHECK(!gi_sync_rx_feed(&r, &u, 1, &out) && r.pairs == 0 && r.unpaired == 1);

    /* Epoch change: the offset model restarts (status back to NEVER) until the new epoch pairs */
    gi_sync_rx_init(&r);
    p = good_sync(1);
    gi_sync_pack(&p, &s, &u);
    (void)gi_sync_rx_feed(&r, &s, 0, &out);
    (void)gi_sync_rx_feed(&r, &u, 1, &out);
    p = good_sync(2);
    p.clock_epoch = 4;
    p.sync_tx_us = 1000;
    p.pps_capture_us = 900;
    gi_sync_pack(&p, &s, &u);
    (void)gi_sync_rx_feed(&r, &s, 1000, &out);
    CHECK(r.epoch_changes == 1 && gi_sync_rx_status(&r, 1000) == GI_SYNC_NEVER);
    CHECK(gi_sync_rx_feed(&r, &u, 1001, &out) && out.clock_epoch == 4 && out.pps_capture_us == 900);
    CHECK(gi_sync_rx_status(&r, 1001) == GI_SYNC_OK);

    /* Holdover: no PPS capture. Lag 0xFFFF on the wire, pps_valid 0, capture time not valid. */
    p = good_sync(3);
    p.state = 2;
    p.pps_valid = false;
    p.uncertainty_us = 60000; /* saturates at 2540 */
    gi_sync_pack(&p, &s, &u);
    CHECK_BYTES(s.data, 0x03, 0x03, 0x12, 0xFE);
    CHECK(u.data[6] == 0xFF && u.data[7] == 0xFF);
    gi_sync_rx_init(&r);
    (void)gi_sync_rx_feed(&r, &s, 0, &out);
    CHECK(gi_sync_rx_feed(&r, &u, 1, &out) && out.state == 2 && !out.pps_valid && out.time_valid && out.uncertainty_us == 2540);

    /* NoTime: unix and uncertainty invalid, distinguishable from unix 0 */
    memset(&p, 0, sizeof(p));
    p.sync_seq = 4;
    p.clock_epoch = 3;
    gi_sync_pack(&p, &s, &u);
    CHECK_BYTES(s.data, 0x04, 0x03, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF);
    gi_sync_rx_init(&r);
    (void)gi_sync_rx_feed(&r, &s, 0, &out);
    CHECK(gi_sync_rx_feed(&r, &u, 1, &out) && !out.time_valid && !out.uncertainty_valid && out.state == 0);
    /* lag too large for 16 bits: the PPS is not claimed valid */
    p = good_sync(5);
    p.pps_capture_us = p.sync_tx_us - 70000u;
    gi_sync_pack(&p, &s, &u);
    CHECK((s.data[2] & 0x08) == 0 && u.data[6] == 0xFF && u.data[7] == 0xFF);
}

static void test_status_and_counters(void)
{
    /* Status: schema 1.0, gnss Ok (3), imu Ok (2), reset + calvalid + imustale, cal 7, mount 2, holdover never, jitter 12 */
    static const uint8_t st[8] = {0x01, 0x23, 0x0B, 0x07, 0x02, 0xFF, 0x0C, 0x00};
    struct trackcan_data_logger_gps_imu_status_t s;
    /* Counters: dropped 0x0102 = 258, fifo 3, queue 4, gnss err 5, imu err 6, can drop 7, resets 8 */
    static const uint8_t ct[8] = {0x02, 0x01, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08};
    struct trackcan_data_logger_gps_imu_counters_t c;
    uint8_t buf[8];

    CHECK(trackcan_data_logger_gps_imu_status_unpack(&s, st, 8) == 0);
    CHECK(s.schema_major == 1 && s.schema_minor == 0 && s.gnss_state == 3 && s.imu_state == 2);
    CHECK(s.reset_recent && s.cal_valid && !s.gnss_stale && s.imu_stale);
    CHECK(s.cal_version == 7 && s.mount_id == 2 && s.holdover_age_s == 255 && s.pps_jitter_us == 12);
    CHECK(trackcan_data_logger_gps_imu_status_pack(buf, &s, 8) == 8);
    CHECK(memcmp(buf, st, 8) == 0);

    CHECK(trackcan_data_logger_gps_imu_counters_unpack(&c, ct, 8) == 0);
    CHECK(c.imu_dropped == 258 && c.fifo_overflow == 3 && c.queue_overflow == 4 && c.gnss_comm_err == 5);
    CHECK(c.imu_comm_err == 6 && c.can_tx_dropped == 7 && c.reset_count == 8);

    /* Counter deltas wrap */
    CHECK(gi_counter_delta16(2, 65534) == 4);
    CHECK(gi_counter_delta8(1, 255) == 2);
    CHECK(gi_counter_delta8(5, 5) == 0);

    /* Version compatibility: same major accepted whatever the minor, other major refused */
    CHECK(gi_schema_compatible(1, 0) && gi_schema_compatible(1, 7));
    CHECK(!gi_schema_compatible(2, 0) && !gi_schema_compatible(0, 0));
}

static void test_core_integration(void)
{
    static const struct {
        tcan_msg_t msg;
        uint32_t id;
        uint16_t cycle;
    } rows[] = {
        {TCAN_MSG_DATALOGGER_TIMESYNC, 0x500, 1000},        {TCAN_MSG_DATALOGGER_TIMESYNC_FOLLOWUP, 0x501, 1000},
        {TCAN_MSG_DATALOGGER_GNSS_FIX, 0x510, 100},         {TCAN_MSG_DATALOGGER_GNSS_LON, 0x511, 100},
        {TCAN_MSG_DATALOGGER_GNSS_MOTION, 0x512, 100},      {TCAN_MSG_DATALOGGER_GNSS_TIME, 0x513, 100},
        {TCAN_MSG_DATALOGGER_GNSS_TIMING, 0x514, 100},      {TCAN_MSG_DATALOGGER_IMU_ACCEL, 0x520, 10},
        {TCAN_MSG_DATALOGGER_IMU_GYRO, 0x521, 10},          {TCAN_MSG_DATALOGGER_IMU_ATTITUDE, 0x522, 50},
        {TCAN_MSG_DATALOGGER_IMU_TIME, 0x523, 100},         {TCAN_MSG_DATALOGGER_GPSIMU_STATUS, 0x5E0, 1000},
        {TCAN_MSG_DATALOGGER_GPSIMU_COUNTERS, 0x5E1, 1000},
    };
    tcan_t prod, cons, dash;
    struct gi_gnss_epoch e = good_epoch(77);
    struct gi_gnss_epoch out;
    struct gi_gnss_asm a;
    tcan_frame_t f[GI_GNSS_FRAMES];
    uint8_t buf[TCAN_MAX_DLC];
    tcan_frame_t bad;
    uint16_t kmh;

    for (unsigned i = 0; i < sizeof(rows) / sizeof(rows[0]); i++) {
        const tcan_msg_info_t *m = tcan_msg_info(rows[i].msg);

        CHECK(m != NULL && m->id == rows[i].id && m->dlc == 8 && m->cycle_ms == rows[i].cycle && m->sender == TCAN_NODE_DATALOGGER);
        CHECK(m->id >= 0x500 && m->id < 0x600); /* the GPS/IMU block, below every existing safety and control ID */
    }

    /* Producer sends the five GNSS frames through the existing core, the consumer polls and assembles */
    l_head = l_tail = l_sent_n = 0;
    l_now = 0;
    CHECK(tcan_init(&prod, &l_port, TCAN_NODE_DATALOGGER) && tcan_init(&cons, &l_port, TCAN_NODE_DASH));
    gi_gnss_pack(&e, f);
    for (int i = 0; i < 5; i++) {
        CHECK(tcan_tx(&prod, (tcan_msg_t)(TCAN_MSG_DATALOGGER_GNSS_FIX + i), f[i].data) == 0);
    }
    CHECK(l_sent_n == 5 && l_sent[0].id == 0x510 && l_sent[4].id == 0x514 && l_sent[4].dlc == 8);
    CHECK(tcan_tx(&cons, TCAN_MSG_DATALOGGER_GNSS_FIX, f[0].data) == -2); /* the Dash may not send them */
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 5; i++) {
        inject(&l_sent[i]);
    }
    l_now = 40;
    tcan_poll(&cons);
    CHECK(cons.rx_frames == 5);
    for (int i = 0; i < 5; i++) {
        CHECK(tcan_rx_get(&cons, (tcan_msg_t)(TCAN_MSG_DATALOGGER_GNSS_FIX + i), buf) == TCAN_RX_FRESH);
        memset(&bad, 0, sizeof(bad));
        bad.id = l_sent[i].id;
        bad.dlc = 8;
        memcpy(bad.data, buf, 8);
        (void)gi_gnss_asm_feed(&a, &bad, &out);
    }
    CHECK(a.complete == 1 && out.nav_seq == 77 && out.lat_e7 == 471234567);
    CHECK(gi_supplemental_gnss_speed(&out, &kmh) && kmh == 12345);

    /* GNSS speed is refused without a fix or without a valid speed: never a fake 0 km/h */
    kmh = 7;
    e.fix_type = 0;
    gi_gnss_pack(&e, f);
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 5; i++) {
        (void)gi_gnss_asm_feed(&a, &f[i], &out);
    }
    CHECK(!gi_supplemental_gnss_speed(&out, &kmh) && kmh == 7);
    e = good_epoch(78);
    e.speed_valid = false;
    gi_gnss_pack(&e, f);
    gi_gnss_asm_init(&a);
    for (int i = 0; i < 5; i++) {
        (void)gi_gnss_asm_feed(&a, &f[i], &out);
    }
    CHECK(!gi_supplemental_gnss_speed(&out, &kmh) && kmh == 7);

    /* Stale rule follows the declared cycle: the 10 ms IMU message is stale after 30 ms, the 100 ms GNSS after 300 ms */
    memset(&bad, 0, sizeof(bad));
    bad.id = 0x520;
    bad.dlc = 8;
    l_head = l_tail = 0;
    l_now = 1000;
    tcan_init(&dash, &l_port, TCAN_NODE_DASH);
    inject(&bad);
    tcan_poll(&dash);
    l_now = 1030;
    CHECK(tcan_rx_get(&dash, TCAN_MSG_DATALOGGER_IMU_ACCEL, buf) == TCAN_RX_FRESH);
    l_now = 1031;
    CHECK(tcan_rx_get(&dash, TCAN_MSG_DATALOGGER_IMU_ACCEL, buf) == TCAN_RX_STALE);

    /* A frame of the wrong length (an older or newer layout) is counted bad and never decoded */
    bad.dlc = 6;
    inject(&bad);
    tcan_poll(&dash);
    CHECK(dash.rx_bad_frames == 1);
}

/*******************************************************
 * Public Function Definitions
 *******************************************************/
int main(void)
{
    test_gnss_hand_bytes();
    test_gnss_invalid_and_boundaries();
    test_gnss_assembly();
    test_imu();
    test_attitude_and_anchor();
    test_time_rollover();
    test_time_sync();
    test_status_and_counters();
    test_core_integration();

    printf("%d checks, %d failures\n", l_checks, l_failures);
    return l_failures == 0 ? 0 : 1;
}

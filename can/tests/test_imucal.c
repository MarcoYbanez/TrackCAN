/*******************************************************
 * @file test_imucal.c
 * @brief Host tests for the IMU calibration math (TCAN-48). Expected values are worked out by hand (known rotations, 3-4-5
 * vectors, 1 g, six-position readings), not produced by the code under test. Noise uses a fixed-seed generator, so the runs
 * are repeatable; its tolerance is stated at each use.
 *******************************************************/
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "trackcan_imucal.h"

#define CHECK(cond)                                                                                \
    do {                                                                                           \
        l_checks++;                                                                                \
        if (!(cond)) {                                                                             \
            l_failures++;                                                                          \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                 \
        }                                                                                          \
    } while (0)
#define NEAR(a, b, tol) CHECK(fabsf((float)(a) - (float)(b)) <= (tol))

static int l_checks;
static int l_failures;
static uint32_t l_seed = 12345u;

/* uniform in [-a, a], sigma = a / sqrt(3) */
static float noise(float a)
{
    l_seed = l_seed * 1664525u + 1013904223u;
    return a * (((float)(l_seed >> 8) / 8388608.0f) - 1.0f);
}

/* Fill a level window of n samples: constant acc/gyro plus noise a_n (g) and g_n (dps). Optional ramp on ax over the window. */
static void fill(ic_win_t *w, uint32_t n, const float acc[3], const float gyro[3], float a_n, float g_n, float ramp_ax)
{
    ic_win_init(w, n);
    for (uint32_t i = 0; i < n; i++) {
        float a[3], g[3];
        for (int k = 0; k < 3; k++) {
            a[k] = acc[k] + noise(a_n);
            g[k] = gyro[k] + noise(g_n);
        }
        a[0] += ramp_ax * ((float)i / (float)(n - 1u) - 0.5f);
        ic_win_add(w, a, g, 25.0f);
    }
}

static void level(const float acc[3], const float gyro[3], ic_level_t *lv)
{
    ic_params_t p;
    ic_win_t w;
    ic_params_default(&p);
    fill(&w, 1000u, acc, gyro, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, lv);
}

static void test_crc_and_record(void)
{
    CHECK(ic_crc32("123456789", 9) == 0xCBF43926u); /* the published CRC-32 check value */
    imucal_t c;
    ic_cal_identity(&c);
    CHECK(ic_crc_ok(&c));
    CHECK(!ic_applied(&c)); /* identity: no version, no flags */
    c.gyro_bias_dps[1] = 0.25f;
    CHECK(!ic_crc_ok(&c)); /* any change breaks the CRC until sealed */
    ic_seal(&c);
    CHECK(ic_crc_ok(&c));
    ((uint8_t *)&c)[40] ^= 0x01; /* flip one bit inside rot[] */
    CHECK(!ic_crc_ok(&c));
}

static void test_apply(void)
{
    imucal_t c;
    float oa[3], og[3];
    const float acc[3] = {0.6f, 0.0f, 0.8f}, gyro[3] = {1.0f, 2.0f, 3.0f};
    ic_cal_identity(&c);
    CHECK(!ic_apply(&c, acc, gyro, oa, og)); /* identity is not "applied" but the maths is a pass-through */
    NEAR(oa[0], 0.6f, 1e-6f);
    NEAR(og[2], 3.0f, 1e-6f);

    /* Bias, scale and a 90 degree yaw by hand: R = Rz(-90) = [0 1 0; -1 0 0; 0 0 1] maps (x,y,z) to (y,-x,z). */
    const float r[9] = {0, 1, 0, -1, 0, 0, 0, 0, 1};
    memcpy(c.rot, r, sizeof(r));
    c.accel_bias_g[0] = 0.1f;
    c.accel_scale[1] = 2.0f;
    c.gyro_bias_dps[0] = 0.5f;
    c.cal_version = 3;
    c.flags = IC_F_TILT | IC_F_YAW;
    ic_seal(&c);
    const float a2[3] = {0.5f, 0.8f, 1.0f}; /* minus bias (0.4, 0.8, 1.0), / scale (0.4, 0.4, 1.0), rotate (0.4, -0.4, 1.0) */
    const float g2[3] = {1.5f, 2.0f, 3.0f}; /* minus bias (1.0, 2.0, 3.0), rotate (2.0, -1.0, 3.0) */
    CHECK(ic_apply(&c, a2, g2, oa, og));
    NEAR(oa[0], 0.4f, 1e-6f);
    NEAR(oa[1], -0.4f, 1e-6f);
    NEAR(oa[2], 1.0f, 1e-6f);
    NEAR(og[0], 2.0f, 1e-6f);
    NEAR(og[1], -1.0f, 1e-6f);
    NEAR(og[2], 3.0f, 1e-6f);

    const float mirror[9] = {1, 0, 0, 0, 1, 0, 0, 0, -1}; /* orthonormal but a reflection (det -1) */
    CHECK(!ic_rot_ok(mirror));
    c.rot[0] = 1.1f; /* not a rotation any more, even with a good CRC */
    ic_seal(&c);
    CHECK(!ic_applied(&c));
    CHECK(!ic_rot_ok(c.rot));
    c.rot[0] = 0.0f;
    c.flags = IC_F_TILT; /* no yaw */
    ic_seal(&c);
    CHECK(!ic_applied(&c));
    c.flags = IC_F_TILT | IC_F_YAW;
    c.cal_version = 0;
    ic_seal(&c);
    CHECK(!ic_applied(&c));
    c.cal_version = 256; /* does not fit CalVersion */
    ic_seal(&c);
    CHECK(!ic_applied(&c));
}

static void test_tilt(void)
{
    ic_level_t lv;
    const float g0[3] = {0, 0, 0};

    /* Level, aligned: identity rotation. */
    const float up[3] = {0, 0, 1};
    level(up, g0, &lv);
    CHECK(lv.st == IC_OK);
    NEAR(lv.rot[0], 1.0f, 1e-4f);
    NEAR(lv.rot[4], 1.0f, 1e-4f);
    NEAR(lv.rot[8], 1.0f, 1e-4f);
    NEAR(lv.g_mag, 1.0f, 1e-3f);

    /* 3-4-5: sensor up = (0.6, 0, 0.8). Hand result: R = [0.8 0 -0.6; 0 1 0; 0.6 0 0.8], so R * up = (0,0,1). */
    const float t345[3] = {0.6f, 0.0f, 0.8f};
    const float e345[9] = {0.8f, 0, -0.6f, 0, 1, 0, 0.6f, 0, 0.8f};
    level(t345, g0, &lv);
    CHECK(lv.st == IC_OK);
    for (int i = 0; i < 9; i++) {
        NEAR(lv.rot[i], e345[i], 1e-3f); /* noise 0.002 g / sqrt(1000) bound */
    }
    CHECK(ic_rot_ok(lv.rot));

    /* Upside-down sensor (z down reads -1 g): 180 degrees about X, (x, y, z) -> (x, -y, -z). */
    const float down[3] = {0, 0, -1};
    level(down, g0, &lv);
    CHECK(lv.st == IC_OK);
    NEAR(lv.rot[4], -1.0f, 1e-6f);
    NEAR(lv.rot[8], -1.0f, 1e-6f);
    CHECK(ic_rot_ok(lv.rot));

    /* Sensor on its side: x up. u = (1, 0, 0). R must send (1,0,0) to (0,0,1): rotation about Y by -90 deg. */
    const float side[3] = {1, 0, 0};
    level(side, g0, &lv);
    CHECK(lv.st == IC_OK);
    float v[3];
    const float one[3] = {1, 0, 0};
    v[0] = lv.rot[0] * one[0];
    v[1] = lv.rot[3] * one[0];
    v[2] = lv.rot[6] * one[0];
    NEAR(v[0], 0.0f, 2e-3f);
    NEAR(v[1], 0.0f, 2e-3f);
    NEAR(v[2], 1.0f, 2e-3f);
    CHECK(ic_rot_ok(lv.rot));
}

static void test_bias_and_noise(void)
{
    ic_level_t lv;
    ic_win_t w;
    ic_params_t p;
    ic_params_default(&p);
    const float acc[3] = {0, 0, 1}, gyro[3] = {0.3f, -0.2f, 0.1f};
    /* Noise uniform +-0.05 dps: sigma = 0.0289 dps, N = 1000, so the mean's sigma is 0.0009 dps. Tolerance 5 sigma = 0.005. */
    fill(&w, 1000u, acc, gyro, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_OK);
    NEAR(lv.gyro_mean[0], 0.3f, 0.005f);
    NEAR(lv.gyro_mean[1], -0.2f, 0.005f);
    NEAR(lv.gyro_mean[2], 0.1f, 0.005f);
    NEAR(lv.gyro_std[0], 0.0289f, 0.003f);
    NEAR(lv.acc_std[2], 0.00115f, 0.0003f);
    NEAR(lv.temp_c, 25.0f, 1e-4f);
    CHECK(lv.tilt_sigma_deg > 0.0f && lv.tilt_sigma_deg < 0.01f); /* atan(0.00115/31.6) = 0.002 deg */

    imucal_t c;
    CHECK(ic_cal_from_level(&c, &lv, 7, 2, 1000));
    CHECK(c.flags == (IC_F_TILT | IC_F_GYRO_BIAS | IC_F_TEMP));
    CHECK(c.cal_version == 7 && c.mount_id == 2 && c.unix_sec == 1000u);
    CHECK(ic_crc_ok(&c) && !ic_applied(&c)); /* tilt only: not applied until the yaw is known */
    NEAR(c.gyro_bias_dps[0], lv.gyro_mean[0], 1e-6f);
    CHECK(!ic_cal_from_level(&c, &lv, 0, 0, 0)); /* version 0 means "none" */
    CHECK(!ic_cal_from_level(&c, &lv, 256, 0, 0));
    CHECK(!ic_cal_from_level(&c, &lv, 1, 256, 0));
}

static void test_rejections(void)
{
    ic_level_t lv;
    ic_win_t w;
    ic_params_t p;
    ic_params_default(&p);
    const float acc[3] = {0, 0, 1}, gyro[3] = {0, 0, 0};
    imucal_t c;
    ic_cal_identity(&c);
    const uint32_t before = c.crc;

    /* Moving car: accel ramp of 0.2 g over the window, std 0.058 g > 0.02 g. */
    fill(&w, 1000u, acc, gyro, 0.002f, 0.05f, 0.2f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_MOVING);
    CHECK(!ic_cal_from_level(&c, &lv, 1, 0, 0));
    CHECK(c.crc == before); /* a rejected estimate leaves the record untouched */

    /* Vibration seen on the gyro only. */
    fill(&w, 1000u, acc, gyro, 0.002f, 1.5f, 0.0f); /* uniform +-1.5 dps: std 0.87 dps > 0.5 */
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_MOVING);

    /* Slow drift that stays under the std limit: ramp 0.03 g, std 0.0087 g, but the halves differ by 0.015 g > 5 sigma. */
    fill(&w, 1000u, acc, gyro, 0.002f, 0.05f, 0.03f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_DRIFT);

    /* Too short: 100 samples < min 200; and a window that is not full. */
    fill(&w, 100u, acc, gyro, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_TOO_SHORT);
    fill(&w, 199u, acc, gyro, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_TOO_SHORT);
    fill(&w, 200u, acc, gyro, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_OK); /* exactly min_samples */
    ic_win_init(&w, 1000u);
    for (int i = 0; i < 600; i++) {
        ic_win_add(&w, acc, gyro, 25.0f);
    }
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_TOO_SHORT);

    /* Magnitude mismatch: 1.1 g and 0.9 g are outside 1 +- 0.05; 1.04 g is inside (a legal zero-g offset). */
    const float hi[3] = {0, 0, 1.1f}, lo[3] = {0, 0, 0.9f}, ok[3] = {0, 0, 1.04f};
    fill(&w, 1000u, hi, gyro, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_GRAVITY);
    fill(&w, 1000u, lo, gyro, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_GRAVITY);
    fill(&w, 1000u, ok, gyro, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_OK);

    /* Constant rotation (a turning car) has a low std but a large mean. */
    const float turn[3] = {0, 0, 5.0f};
    fill(&w, 1000u, acc, turn, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_GYRO_OFFSET);
    const float edge[3] = {0, 0, 0.9f}; /* inside the 1 dps limit */
    fill(&w, 1000u, acc, edge, 0.002f, 0.05f, 0.0f);
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_OK);
}

/* The merge of two unequal halves, by hand: 100 samples at 0 and 300 at 0.4 give mean 0.3 and M2 = 0.16 x 100 x 300 / 400 = 12,
 * std = sqrt(12 / 399) = 0.17342. The estimate is rejected (the halves differ) but its statistics are still filled in. */
static void test_merge(void)
{
    ic_win_t w;
    ic_level_t lv;
    ic_params_t p;
    ic_params_default(&p);
    const float zero[3] = {0, 0, 0}, hi[3] = {0.4f, 0, 0};
    ic_win_init(&w, 400u);
    for (int i = 0; i < 100; i++) {
        ic_stats_add(&w.half[0], zero, zero, 25.0f);
    }
    for (int i = 0; i < 300; i++) {
        ic_stats_add(&w.half[1], hi, zero, 25.0f);
    }
    ic_level_estimate(&w, &p, &lv);
    CHECK(lv.st == IC_ERR_MOVING);
    NEAR(lv.acc_mean[0], 0.3f, 1e-6f);
    NEAR(lv.acc_std[0], 0.17342f, 1e-4f);
    CHECK(lv.n == 400u);
}

/* Sloping floor: car A reads (+0.06, 0, 0.998), car B turned 180 degrees reads (-0.06, 0, 0.998) (0.06^2 + 0.998^2 = 1.0000 to
 * 4 digits, about 3.4 degrees). Alone each gives a 3.4 degree pitch; the mean is level: identity, |a| = 0.998. */
static void test_combine(void)
{
    ic_level_t a, b, m;
    const float g0[3] = {0, 0, 0}, pa[3] = {0.06f, 0, 0.998f}, pb[3] = {-0.06f, 0, 0.998f};
    level(pa, g0, &a);
    level(pb, g0, &b);
    CHECK(a.st == IC_OK && b.st == IC_OK);
    CHECK(a.rot[2] < -0.05f); /* tilted on its own */
    ic_level_combine(&a, &b, &m);
    CHECK(m.st == IC_OK);
    NEAR(m.rot[0], 1.0f, 1e-3f);
    NEAR(m.rot[2], 0.0f, 1e-3f);
    NEAR(m.g_mag, 0.998f, 1e-3f);
    CHECK(m.n == a.n + b.n);
    b.st = IC_ERR_MOVING;
    ic_level_combine(&a, &b, &m);
    CHECK(m.st != IC_OK);
}

static void test_forward_event(void)
{
    ic_level_t lv;
    ic_stats_t ev;
    ic_fwd_t f;
    ic_params_t p;
    ic_params_default(&p);
    const float g0[3] = {0, 0, 0};
    const float up[3] = {0, 0, 1};
    level(up, g0, &lv);
    CHECK(lv.st == IC_OK);

    /* 3-4-5 horizontal push (0.3, 0.4) g in sensor axes, 100 samples. Forward is at atan2(0.4, 0.3) = 53.1301 deg; the rotated
     * x component is 0.6 x 0.3 + 0.8 x 0.4 = 0.5 g. */
    memset(&ev, 0, sizeof(ev));
    const float push[3] = {0.3f, 0.4f, 1.0f};
    for (int i = 0; i < 100; i++) {
        ic_stats_add(&ev, push, g0, 25.0f);
    }
    ic_fwd_estimate(&ev, &lv, +1, &p, &f);
    CHECK(f.st == IC_OK);
    NEAR(f.yaw_deg, 53.1301f, 0.01f);
    NEAR(f.horiz_g, 0.5f, 1e-3f);
    CHECK(f.yaw_sigma_deg < 0.01f); /* constant input: no variation */
    /* Braking: the same direction reads negative, sign = -1 recovers the forward direction. */
    memset(&ev, 0, sizeof(ev));
    const float brake[3] = {-0.3f, -0.4f, 1.0f};
    for (int i = 0; i < 100; i++) {
        ic_stats_add(&ev, brake, g0, 25.0f);
    }
    ic_fwd_estimate(&ev, &lv, -1, &p, &f);
    CHECK(f.st == IC_OK);
    NEAR(f.yaw_deg, 53.1301f, 0.01f);
    ic_fwd_estimate(&ev, &lv, +1, &p, &f); /* wrong sign: 180 degrees away, this is why the caller must say which */
    NEAR(fabsf(f.yaw_deg), 126.8699f, 0.01f);

    /* Rejection paths. */
    imucal_t c;
    CHECK(ic_cal_from_level(&c, &lv, 1, 0, 0));
    const ic_fwd_t bad = {IC_ERR_EVENT_WEAK, 0, 0, 0};
    CHECK(!ic_cal_add_yaw(&c, &bad));
    CHECK(!(c.flags & IC_F_YAW));

    memset(&ev, 0, sizeof(ev));
    for (int i = 0; i < 49; i++) {
        ic_stats_add(&ev, push, g0, 25.0f);
    }
    ic_fwd_estimate(&ev, &lv, +1, &p, &f);
    CHECK(f.st == IC_ERR_TOO_SHORT); /* 49 < 50 */
    ic_stats_add(&ev, push, g0, 25.0f);
    ic_fwd_estimate(&ev, &lv, +1, &p, &f);
    CHECK(f.st == IC_OK); /* exactly 50 */

    memset(&ev, 0, sizeof(ev));
    const float weak[3] = {0.1f, 0.1f, 1.0f}; /* 0.141 g < 0.15 g */
    for (int i = 0; i < 100; i++) {
        ic_stats_add(&ev, weak, g0, 25.0f);
    }
    ic_fwd_estimate(&ev, &lv, +1, &p, &f);
    CHECK(f.st == IC_ERR_EVENT_WEAK);

    memset(&ev, 0, sizeof(ev));
    const float turning[3] = {0, 0, 5.0f};
    for (int i = 0; i < 100; i++) {
        ic_stats_add(&ev, push, turning, 25.0f);
    }
    ic_fwd_estimate(&ev, &lv, +1, &p, &f);
    CHECK(f.st == IC_ERR_EVENT_TURNING);

    memset(&ev, 0, sizeof(ev));
    const float bump[3] = {0.3f, 0.4f, 1.4f}; /* vertical 0.4 g vs horizontal 0.5 g: 0.8 > 0.5 */
    for (int i = 0; i < 100; i++) {
        ic_stats_add(&ev, bump, g0, 25.0f);
    }
    ic_fwd_estimate(&ev, &lv, +1, &p, &f);
    CHECK(f.st == IC_ERR_EVENT_VERTICAL);

    ic_level_t badlv = lv;
    badlv.st = IC_ERR_MOVING;
    ic_fwd_estimate(&ev, &badlv, +1, &p, &f);
    CHECK(f.st != IC_OK); /* no yaw from an unusable level estimate */
}

/* End to end: a hand-built mount. Sensor up = (0.6, 0, 0.8), sensor forward = (0, 1, 0). Vehicle left = up x forward =
 * (-0.8, 0, 0.6). The true sensor-to-vehicle matrix has those three as its rows: forward, left, up. */
static void test_end_to_end(void)
{
    const float truth[9] = {0, 1, 0, -0.8f, 0, 0.6f, 0.6f, 0, 0.8f};
    CHECK(ic_rot_ok(truth));
    ic_level_t lv;
    ic_stats_t ev;
    ic_fwd_t f;
    ic_params_t p;
    imucal_t c;
    ic_params_default(&p);
    const float g0[3] = {0, 0, 0};
    const float lvl[3] = {0.6f, 0.0f, 0.8f};
    level(lvl, g0, &lv);
    CHECK(lv.st == IC_OK);
    CHECK(ic_cal_from_level(&c, &lv, 1, 1, 0));

    memset(&ev, 0, sizeof(ev)); /* 0.3 g forward: sensor sees up + 0.3 x forward = (0.6, 0.3, 0.8) */
    const float push[3] = {0.6f, 0.3f, 0.8f};
    for (int i = 0; i < 100; i++) {
        float a[3] = {push[0] + noise(0.002f), push[1] + noise(0.002f), push[2] + noise(0.002f)};
        ic_stats_add(&ev, a, g0, 25.0f);
    }
    ic_fwd_estimate(&ev, &lv, +1, &p, &f);
    CHECK(f.st == IC_OK);
    CHECK(ic_cal_add_yaw(&c, &f));
    CHECK(!ic_cal_add_yaw(&c, &f)); /* the yaw is applied once */
    CHECK(c.flags & IC_F_YAW);
    CHECK(ic_applied(&c));
    for (int i = 0; i < 9; i++) {
        NEAR(c.rot[i], truth[i], 2e-3f);
    }
    float oa[3], og[3];
    const float gz[3] = {0, 90.0f, 0};
    ic_apply(&c, push, gz, oa, og);
    NEAR(oa[0], 0.3f, 2e-3f);
    NEAR(oa[1], 0.0f, 2e-3f);
    NEAR(oa[2], 1.0f, 2e-3f);
    /* Sensor y is forward, so 90 dps about it is 90 dps about vehicle X. By hand: R * (0, 90, 0) = (90, 0, 0). */
    NEAR(og[0], 90.0f, 0.2f);
    NEAR(og[1], 0.0f, 0.2f);
    NEAR(og[2], 0.0f, 0.2f);
}

static void test_six_position(void)
{
    ic_params_t p;
    ic_params_default(&p);
    float bias[3], scale[3];
    /* True bias (0.01, -0.02, 0.015) g, true scale (1.003, 0.998, 1.001): reading = scale x (+-1) + bias. By hand:
     * x: 1.013 and -0.993; y: 0.978 and -1.018; z: 1.016 and -0.986. */
    float pos[6][3] = {{1.013f, 0, 0}, {-0.993f, 0, 0}, {0, 0.978f, 0}, {0, -1.018f, 0}, {0, 0, 1.016f}, {0, 0, -0.986f}};
    CHECK(ic_six_position(pos, bias, scale, &p) == IC_OK);
    NEAR(bias[0], 0.01f, 1e-5f);
    NEAR(bias[1], -0.02f, 1e-5f);
    NEAR(bias[2], 0.015f, 1e-5f);
    NEAR(scale[0], 1.003f, 1e-5f);
    NEAR(scale[1], 0.998f, 1e-5f);
    NEAR(scale[2], 1.001f, 1e-5f);

    float bad[6][3];
    memcpy(bad, pos, sizeof(bad));
    bad[0][0] = 1.04f; /* scale 1.0165, bias 0.0235: inside */
    CHECK(ic_six_position(bad, bias, scale, &p) == IC_OK);
    bad[0][0] = 1.06f; /* scale 1.0265 */
    CHECK(ic_six_position(bad, bias, scale, &p) == IC_ERR_SIX);
    memcpy(bad, pos, sizeof(bad));
    bad[4][2] = 1.2f; /* bias 0.107 g > 0.05 */
    CHECK(ic_six_position(bad, bias, scale, &p) == IC_ERR_SIX);
    memcpy(bad, pos, sizeof(bad));
    bad[3][0] = 0.15f; /* off-axis 0.15 g > 0.1 g: not really on that axis */
    CHECK(ic_six_position(bad, bias, scale, &p) == IC_ERR_SIX);
}

static void test_roll_pitch(void)
{
    float r, pt;
    const float lvl[3] = {0, 0, 1};
    ic_roll_pitch_deg(lvl, &r, &pt);
    NEAR(r, 0.0f, 1e-4f);
    NEAR(pt, 0.0f, 1e-4f);
    const float nose_up30[3] = {0.5f, 0, 0.8660254f}; /* sin 30, cos 30 */
    ic_roll_pitch_deg(nose_up30, &r, &pt);
    NEAR(pt, 30.0f, 1e-3f);
    NEAR(r, 0.0f, 1e-3f);
    const float right_down30[3] = {0, 0.5f, 0.8660254f}; /* right side down: left side up, so +Y reads positive */
    ic_roll_pitch_deg(right_down30, &r, &pt);
    NEAR(r, 30.0f, 1e-3f);
    NEAR(pt, 0.0f, 1e-3f);
    const float on_side[3] = {0, 1, 0};
    ic_roll_pitch_deg(on_side, &r, &pt);
    NEAR(r, 90.0f, 1e-3f);
    const float nose_down[3] = {-0.6f, 0, 0.8f}; /* 3-4-5: pitch = -36.8699 */
    ic_roll_pitch_deg(nose_down, &r, &pt);
    NEAR(pt, -36.8699f, 1e-3f);
}

static void test_tempco(void)
{
    NEAR(ic_gyro_bias_tempco_bound_dps(25.0f, 35.0f), 0.05f, 1e-6f); /* 0.005 dps/C x 10 C */
    NEAR(ic_gyro_bias_tempco_bound_dps(35.0f, 25.0f), 0.05f, 1e-6f);
    NEAR(ic_accel_bias_tempco_bound_g(25.0f, 45.0f), 0.003f, 1e-6f); /* 0.15 mg/C x 20 C */
}

int main(void)
{
    test_crc_and_record();
    test_apply();
    test_tilt();
    test_bias_and_noise();
    test_rejections();
    test_merge();
    test_combine();
    test_forward_event();
    test_end_to_end();
    test_six_position();
    test_roll_pitch();
    test_tempco();
    printf("%d checks, %d failures\n", l_checks, l_failures);
    return l_failures ? 1 : 0;
}

/*******************************************************
 * @file trackcan_imucal.c
 * @brief IMU calibration math (TCAN-48). See trackcan_imucal.h and docs/journal/2026-12-17-tcan48-imu-calibration.md.
 *******************************************************/
#include "trackcan_imucal.h"

#include <math.h>
#include <string.h>

#define RAD2DEG 57.29577951308232f

/*******************************************************
 * Static Function Definitions
 *******************************************************/
static void mat_vec(const float r[9], const float v[3], float o[3])
{
    for (int i = 0; i < 3; i++) {
        o[i] = r[3 * i] * v[0] + r[3 * i + 1] * v[1] + r[3 * i + 2] * v[2];
    }
}

/* Rotation that takes unit vector u to (0,0,1) by the shortest turn (Rodrigues). Yaw is whatever that turn leaves. */
static void tilt_rot(const float u[3], float r[9])
{
    float c = u[2];
    if (c < -0.999999f) { /* sensor upside down: 180 deg about X (the axis of the formula is undefined here) */
        static const float flip[9] = {1, 0, 0, 0, -1, 0, 0, 0, -1};
        memcpy(r, flip, sizeof(flip));
        return;
    }
    const float kx = u[1], ky = -u[0]; /* u x ez = (uy, -ux, 0), kz = 0 */
    const float f = 1.0f / (1.0f + c);
    /* I + [k]x + [k]x^2 / (1 + c), with [k]x^2 written out for kz = 0 */
    r[0] = 1.0f - ky * ky * f;
    r[1] = kx * ky * f;
    r[2] = ky;
    r[3] = kx * ky * f;
    r[4] = 1.0f - kx * kx * f;
    r[5] = -kx;
    r[6] = -ky;
    r[7] = kx;
    r[8] = 1.0f - (kx * kx + ky * ky) * f;
}

static void stats_merge(const ic_stats_t *a, const ic_stats_t *b, ic_stats_t *m)
{
    m->n = a->n + b->n;
    for (int i = 0; i < 7; i++) {
        if (a->n == 0u || b->n == 0u) {
            const ic_stats_t *s = a->n ? a : b;
            m->mean[i] = s->mean[i];
            m->m2[i] = s->m2[i];
            continue;
        }
        const float d = b->mean[i] - a->mean[i];
        m->mean[i] = a->mean[i] + d * (float)b->n / (float)m->n;
        m->m2[i] = a->m2[i] + b->m2[i] + d * d * (float)a->n * (float)b->n / (float)m->n;
    }
}

static float stats_std(const ic_stats_t *s, int ch)
{
    return s->n > 1u ? sqrtf(s->m2[ch] / (float)(s->n - 1u)) : 0.0f;
}

static float maxf3(const float v[3])
{
    float m = v[0];
    for (int i = 1; i < 3; i++) {
        m = v[i] > m ? v[i] : m;
    }
    return m;
}

/*******************************************************
 * Function Definitions
 *******************************************************/
void ic_params_default(ic_params_t *p)
{
    /* Defaults are [derived] from the datasheet where it has a number (zero-g +-20 mg, ZRO +-0.5 dps, noise 0.65 mg and
     * 0.028 dps at 100 Hz) and [unverified] otherwise: the vibration limits must be tuned on the real car. */
    *p = (ic_params_t){200u, 0.02f, 0.5f, 5.0f, 0.001f, 0.02f, 0.05f, 1.0f, 50u, 0.15f, 3.0f, 0.5f, 0.02f, 0.05f, 0.1f};
}

void ic_cal_identity(imucal_t *c)
{
    memset(c, 0, sizeof(*c));
    c->layout = IC_LAYOUT_VERSION;
    c->rot[0] = c->rot[4] = c->rot[8] = 1.0f;
    for (int i = 0; i < 3; i++) {
        c->accel_scale[i] = 1.0f;
    }
    ic_seal(c);
}

bool ic_rot_ok(const float r[9])
{
    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            float d = 0.0f; /* (R R^T)[i][j] */
            for (int k = 0; k < 3; k++) {
                d += r[3 * i + k] * r[3 * j + k];
            }
            if (fabsf(d - (i == j ? 1.0f : 0.0f)) > 1e-4f) {
                return false;
            }
        }
    }
    const float det = r[0] * (r[4] * r[8] - r[5] * r[7]) - r[1] * (r[3] * r[8] - r[5] * r[6]) + r[2] * (r[3] * r[7] - r[4] * r[6]);
    return fabsf(det - 1.0f) <= 1e-4f;
}

uint32_t ic_crc32(const void *buf, size_t len)
{
    const uint8_t *p = buf;
    uint32_t crc = 0xFFFFFFFFu;
    while (len--) {
        crc ^= *p++;
        for (int i = 0; i < 8; i++) {
            crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
        }
    }
    return ~crc;
}

void ic_seal(imucal_t *c)
{
    c->crc = ic_crc32(c, offsetof(imucal_t, crc));
}

bool ic_crc_ok(const imucal_t *c)
{
    return c->crc == ic_crc32(c, offsetof(imucal_t, crc));
}

bool ic_applied(const imucal_t *c)
{
    return ic_crc_ok(c) && c->layout == IC_LAYOUT_VERSION && c->cal_version >= 1u && c->cal_version <= 255u &&
           (c->flags & (IC_F_TILT | IC_F_YAW)) == (IC_F_TILT | IC_F_YAW) && ic_rot_ok(c->rot);
}

bool ic_apply(const imucal_t *c, const float acc_g[3], const float gyro_dps[3], float out_acc[3], float out_gyro[3])
{
    float a[3], g[3];
    for (int i = 0; i < 3; i++) {
        const float s = c->accel_scale[i] > 0.0f ? c->accel_scale[i] : 1.0f; /* a zero scale never divides */
        a[i] = (acc_g[i] - c->accel_bias_g[i]) / s;
        g[i] = gyro_dps[i] - c->gyro_bias_dps[i];
    }
    mat_vec(c->rot, a, out_acc);
    mat_vec(c->rot, g, out_gyro);
    return ic_applied(c);
}

void ic_stats_add(ic_stats_t *s, const float acc_g[3], const float gyro_dps[3], float temp_c)
{
    const float x[7] = {acc_g[0], acc_g[1], acc_g[2], gyro_dps[0], gyro_dps[1], gyro_dps[2], temp_c};
    s->n++;
    for (int i = 0; i < 7; i++) {
        const float d = x[i] - s->mean[i];
        s->mean[i] += d / (float)s->n;
        s->m2[i] += d * (x[i] - s->mean[i]);
    }
}

void ic_win_init(ic_win_t *w, uint32_t n_target)
{
    memset(w, 0, sizeof(*w));
    w->n_target = n_target;
}

void ic_win_add(ic_win_t *w, const float acc_g[3], const float gyro_dps[3], float temp_c)
{
    const uint32_t n = w->half[0].n + w->half[1].n;
    if (n >= w->n_target) {
        return;
    }
    ic_stats_add(&w->half[n < w->n_target / 2u ? 0 : 1], acc_g, gyro_dps, temp_c);
}

void ic_level_estimate(const ic_win_t *w, const ic_params_t *p, ic_level_t *o)
{
    ic_stats_t m;
    memset(o, 0, sizeof(*o));
    stats_merge(&w->half[0], &w->half[1], &m);
    o->n = m.n;
    for (int i = 0; i < 3; i++) {
        o->acc_mean[i] = m.mean[i];
        o->gyro_mean[i] = m.mean[3 + i];
        o->acc_std[i] = stats_std(&m, i);
        o->gyro_std[i] = stats_std(&m, 3 + i);
    }
    o->temp_c = m.mean[6];
    o->g_mag = sqrtf(m.mean[0] * m.mean[0] + m.mean[1] * m.mean[1] + m.mean[2] * m.mean[2]);

    if (m.n < w->n_target || w->n_target < p->min_samples || w->half[0].n == 0u || w->half[1].n == 0u) {
        o->st = IC_ERR_TOO_SHORT;
        return;
    }
    if (maxf3(o->acc_std) > p->max_acc_std_g || maxf3(o->gyro_std) > p->max_gyro_std_dps) {
        o->st = IC_ERR_MOVING;
        return;
    }
    /* Two-sample (Allan style) test at tau = T/2: under white noise the difference of the half means has sigma =
     * std x sqrt(1/n0 + 1/n1). A slow ramp or warm-up drift passes the std limit but fails here. */
    const float root = sqrtf(1.0f / (float)w->half[0].n + 1.0f / (float)w->half[1].n);
    for (int i = 0; i < 6; i++) {
        const float thr = p->drift_k * root * stats_std(&m, i) + (i < 3 ? p->drift_floor_acc_g : p->drift_floor_gyro_dps);
        if (fabsf(w->half[0].mean[i] - w->half[1].mean[i]) > thr) {
            o->st = IC_ERR_DRIFT;
            return;
        }
    }
    if (fabsf(o->g_mag - 1.0f) > p->g_tol) {
        o->st = IC_ERR_GRAVITY;
        return;
    }
    if (fabsf(o->gyro_mean[0]) > p->max_gyro_mean_dps || fabsf(o->gyro_mean[1]) > p->max_gyro_mean_dps ||
        fabsf(o->gyro_mean[2]) > p->max_gyro_mean_dps) {
        o->st = IC_ERR_GYRO_OFFSET;
        return;
    }
    const float u[3] = {o->acc_mean[0] / o->g_mag, o->acc_mean[1] / o->g_mag, o->acc_mean[2] / o->g_mag};
    tilt_rot(u, o->rot);
    o->tilt_sigma_deg = atanf(maxf3(o->acc_std) / sqrtf((float)m.n) / o->g_mag) * RAD2DEG;
    o->st = IC_OK;
}

void ic_level_combine(const ic_level_t *a, const ic_level_t *b, ic_level_t *o)
{
    memset(o, 0, sizeof(*o));
    if (a->st != IC_OK || b->st != IC_OK) {
        o->st = IC_ERR_TOO_SHORT;
        return;
    }
    o->n = a->n + b->n;
    for (int i = 0; i < 3; i++) {
        o->acc_mean[i] = (a->acc_mean[i] + b->acc_mean[i]) / 2.0f;
        o->gyro_mean[i] = (a->gyro_mean[i] + b->gyro_mean[i]) / 2.0f;
        o->acc_std[i] = a->acc_std[i] > b->acc_std[i] ? a->acc_std[i] : b->acc_std[i];
        o->gyro_std[i] = a->gyro_std[i] > b->gyro_std[i] ? a->gyro_std[i] : b->gyro_std[i];
    }
    o->temp_c = (a->temp_c + b->temp_c) / 2.0f;
    o->g_mag = sqrtf(o->acc_mean[0] * o->acc_mean[0] + o->acc_mean[1] * o->acc_mean[1] + o->acc_mean[2] * o->acc_mean[2]);
    const float u[3] = {o->acc_mean[0] / o->g_mag, o->acc_mean[1] / o->g_mag, o->acc_mean[2] / o->g_mag};
    tilt_rot(u, o->rot);
    o->tilt_sigma_deg = a->tilt_sigma_deg > b->tilt_sigma_deg ? a->tilt_sigma_deg : b->tilt_sigma_deg;
    o->st = IC_OK;
}

void ic_fwd_estimate(const ic_stats_t *ev, const ic_level_t *lv, int sign, const ic_params_t *p, ic_fwd_t *o)
{
    memset(o, 0, sizeof(*o));
    if (lv->st != IC_OK || ev->n < p->min_event_samples) {
        o->st = IC_ERR_TOO_SHORT;
        return;
    }
    float ds[3], gs[3], dt[3], gt[3], sd[3];
    for (int i = 0; i < 3; i++) {
        ds[i] = ev->mean[i] - lv->acc_mean[i]; /* gravity and the accel offset cancel in the difference */
        gs[i] = ev->mean[3 + i] - lv->gyro_mean[i];
        sd[i] = stats_std(ev, i);
    }
    mat_vec(lv->rot, ds, dt);
    mat_vec(lv->rot, gs, gt);
    const float h = hypotf(dt[0], dt[1]);
    o->horiz_g = h;
    if (fabsf(gt[2]) > p->max_event_turn_dps) {
        o->st = IC_ERR_EVENT_TURNING;
    } else if (h < p->min_event_g) {
        o->st = IC_ERR_EVENT_WEAK;
    } else if (fabsf(dt[2]) > p->max_event_vert_ratio * h) {
        o->st = IC_ERR_EVENT_VERTICAL;
    } else {
        const float s = sign < 0 ? -1.0f : 1.0f;
        o->yaw_deg = atan2f(s * dt[1], s * dt[0]) * RAD2DEG;
        o->yaw_sigma_deg = atanf(maxf3(sd) / sqrtf((float)ev->n) / h) * RAD2DEG; /* the event's own variation counts as noise: conservative */
        o->st = IC_OK;
    }
}

bool ic_cal_from_level(imucal_t *c, const ic_level_t *lv, uint32_t cal_version, uint32_t mount_id, uint32_t unix_sec)
{
    if (lv->st != IC_OK || cal_version < 1u || cal_version > 255u || mount_id > 255u) {
        return false;
    }
    ic_cal_identity(c);
    c->cal_version = cal_version;
    c->mount_id = mount_id;
    c->unix_sec = unix_sec;
    memcpy(c->rot, lv->rot, sizeof(c->rot));
    memcpy(c->gyro_bias_dps, lv->gyro_mean, sizeof(c->gyro_bias_dps));
    c->temp_c = lv->temp_c;
    c->tilt_sigma_deg = lv->tilt_sigma_deg;
    c->flags = IC_F_TILT | IC_F_GYRO_BIAS | IC_F_TEMP;
    ic_seal(c);
    return true;
}

bool ic_cal_add_yaw(imucal_t *c, const ic_fwd_t *f)
{
    if (f->st != IC_OK || !(c->flags & IC_F_TILT) || (c->flags & IC_F_YAW)) {
        return false;
    }
    const float phi = f->yaw_deg / RAD2DEG, cs = cosf(phi), sn = sinf(phi);
    const float rz[9] = {cs, sn, 0, -sn, cs, 0, 0, 0, 1}; /* Rz(-phi) */
    float r[9];
    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            r[3 * i + j] = rz[3 * i] * c->rot[j] + rz[3 * i + 1] * c->rot[3 + j] + rz[3 * i + 2] * c->rot[6 + j];
        }
    }
    memcpy(c->rot, r, sizeof(r));
    c->yaw_sigma_deg = f->yaw_sigma_deg;
    c->flags |= IC_F_YAW;
    ic_seal(c);
    return true;
}

ic_status_t ic_six_position(const float p[6][3], float bias_g[3], float scale[3], const ic_params_t *prm)
{
    float b[3], s[3];
    for (int i = 0; i < 3; i++) {
        b[i] = (p[2 * i][i] + p[2 * i + 1][i]) / 2.0f;
        s[i] = (p[2 * i][i] - p[2 * i + 1][i]) / 2.0f; /* reads +1 g up and -1 g down, so this is the scale */
        if (fabsf(s[i] - 1.0f) > prm->six_scale_tol || fabsf(b[i]) > prm->six_bias_max_g) {
            return IC_ERR_SIX;
        }
        for (int k = 0; k < 2; k++) {
            for (int j = 0; j < 3; j++) {
                if (j != i && fabsf(p[2 * i + k][j]) > prm->six_offaxis_g) {
                    return IC_ERR_SIX; /* the car/board was not really on that axis */
                }
            }
        }
    }
    memcpy(bias_g, b, sizeof(b));
    memcpy(scale, s, sizeof(s));
    return IC_OK;
}

void ic_roll_pitch_deg(const float a[3], float *roll, float *pitch)
{
    *roll = atan2f(a[1], a[2]) * RAD2DEG;
    *pitch = atan2f(a[0], hypotf(a[1], a[2])) * RAD2DEG;
}

float ic_gyro_bias_tempco_bound_dps(float cal_temp_c, float now_temp_c)
{
    return 0.005f * fabsf(now_temp_c - cal_temp_c);
}

float ic_accel_bias_tempco_bound_g(float cal_temp_c, float now_temp_c)
{
    return 0.00015f * fabsf(now_temp_c - cal_temp_c);
}

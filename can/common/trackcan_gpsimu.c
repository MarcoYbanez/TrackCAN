/*******************************************************
 * @file trackcan_gpsimu.c
 * @brief Pure encode/decode helpers for the GPS/IMU CAN schema (TCAN-50). See trackcan_gpsimu.h.
 *******************************************************/

/*******************************************************
 * Includes
 *******************************************************/
#include "trackcan_gpsimu.h"

#include <string.h>

/*******************************************************
 * Macros
 *******************************************************/
#define GNSS_ID_FIRST TRACKCAN_DATA_LOGGER_GNSS_FIX_FRAME_ID
#define PART(n) ((uint8_t)(1u << (n)))

/*******************************************************
 * Static Function Definitions
 *******************************************************/
static void frame_init(tcan_frame_t *f, uint32_t id, uint8_t dlc)
{
    memset(f, 0, sizeof(*f));
    f->id = id;
    f->dlc = dlc;
}

static uint16_t sat16(uint16_t v) /* a saturating field never uses the invalid code */
{
    return v == GI_U16_INVALID ? (uint16_t)(GI_U16_INVALID - 1u) : v;
}

static uint8_t sat8(uint8_t v)
{
    return v == GI_U8_INVALID ? (uint8_t)(GI_U8_INVALID - 1u) : v;
}

/* GNSS: stores one frame into e. Returns the part number, or -1 if it is not a GNSS frame of the right length. */
static int gnss_store(struct gi_gnss_epoch *e, const tcan_frame_t *f, uint8_t *seq)
{
    if (f->dlc != 8u || f->id < GNSS_ID_FIRST || f->id >= GNSS_ID_FIRST + GI_GNSS_FRAMES) {
        return -1;
    }
    switch (f->id) {
    case TRACKCAN_DATA_LOGGER_GNSS_FIX_FRAME_ID: {
        struct trackcan_data_logger_gnss_fix_t m;
        trackcan_data_logger_gnss_fix_unpack(&m, f->data, 8);
        *seq = m.nav_seq;
        e->lat_e7 = m.lat;
        e->alt_q = m.alt;
        e->fix_type = m.fix_type;
        e->pos_valid = m.pos_valid && m.lat != GI_I32_INVALID;
        e->alt_valid = m.alt_valid && m.alt != GI_I16_INVALID;
        e->time_anchored = m.time_anchored;
        e->nav_time_valid = m.nav_time_valid;
        break;
    }
    case TRACKCAN_DATA_LOGGER_GNSS_LON_FRAME_ID: {
        struct trackcan_data_logger_gnss_lon_t m;
        trackcan_data_logger_gnss_lon_unpack(&m, f->data, 8);
        *seq = m.nav_seq;
        e->lon_e7 = m.lon;
        e->hacc_cm = m.h_acc;
        e->hacc_valid = m.h_acc != GI_U16_INVALID;
        e->num_sv = m.num_sv;
        e->num_sv_valid = m.num_sv != GI_U8_INVALID;
        break;
    }
    case TRACKCAN_DATA_LOGGER_GNSS_MOTION_FRAME_ID: {
        struct trackcan_data_logger_gnss_motion_t m;
        trackcan_data_logger_gnss_motion_unpack(&m, f->data, 8);
        *seq = m.nav_seq;
        e->speed_kmh_x100 = m.gnss_speed;
        e->speed_valid = m.gnss_speed != GI_U16_INVALID;
        e->course_cdeg = m.course;
        e->course_valid = m.course != GI_U16_INVALID;
        e->speed_acc_kmh_x100 = m.speed_acc;
        e->speed_acc_valid = m.speed_acc != GI_U16_INVALID;
        e->course_acc_deg = m.course_acc;
        e->course_acc_valid = m.course_acc != GI_U8_INVALID;
        break;
    }
    case TRACKCAN_DATA_LOGGER_GNSS_TIME_FRAME_ID: {
        struct trackcan_data_logger_gnss_time_t m;
        trackcan_data_logger_gnss_time_unpack(&m, f->data, 8);
        *seq = m.nav_seq;
        e->unix_sec = m.unix_sec;
        e->utc_ms = m.utc_ms;
        e->date_valid = m.date_valid;
        e->time_of_day_valid = m.utc_time_valid;
        e->fully_resolved = m.fully_resolved;
        e->utc_valid = m.date_valid && m.utc_time_valid && m.fully_resolved && m.unix_sec != GI_U32_INVALID &&
                       m.utc_ms != GI_U16_INVALID;
        break;
    }
    default: {
        struct trackcan_data_logger_gnss_timing_t m;
        trackcan_data_logger_gnss_timing_unpack(&m, f->data, 8);
        *seq = m.nav_seq;
        e->nav_time_us = m.nav_time_us;
        e->vacc_cm = m.v_acc;
        e->vacc_valid = m.v_acc != GI_U16_INVALID;
        e->clock_epoch = m.clock_epoch;
        break;
    }
    }
    return (int)(f->id - GNSS_ID_FIRST);
}

/* A newer sequence than the current one? Signed 8-bit difference, so it survives the 255 to 0 wrap. */
static int8_t seq_diff(uint8_t a, uint8_t b)
{
    return (int8_t)(uint8_t)(a - b);
}

/*******************************************************
 * Public Function Definitions
 *******************************************************/
void gi_gnss_pack(const struct gi_gnss_epoch *e, tcan_frame_t out[GI_GNSS_FRAMES])
{
    bool pos = e->pos_valid && e->lat_e7 != GI_I32_INVALID && e->lon_e7 != GI_I32_INVALID;
    bool alt = e->alt_valid && e->alt_q != GI_I16_INVALID;
    bool utc = e->utc_valid && e->unix_sec != GI_U32_INVALID && e->utc_ms <= 999u;

    {
        struct trackcan_data_logger_gnss_fix_t m = {
            .lat = pos ? e->lat_e7 : GI_I32_INVALID,
            .alt = alt ? e->alt_q : GI_I16_INVALID,
            .nav_seq = e->nav_seq,
            .fix_type = e->fix_type,
            .pos_valid = pos,
            .alt_valid = alt,
            .time_anchored = e->time_anchored,
            .nav_time_valid = e->nav_time_valid,
        };
        frame_init(&out[0], TRACKCAN_DATA_LOGGER_GNSS_FIX_FRAME_ID, 8);
        trackcan_data_logger_gnss_fix_pack(out[0].data, &m, 8);
    }
    {
        struct trackcan_data_logger_gnss_lon_t m = {
            .lon = pos ? e->lon_e7 : GI_I32_INVALID,
            .h_acc = e->hacc_valid ? sat16(e->hacc_cm) : GI_U16_INVALID,
            .nav_seq = e->nav_seq,
            .num_sv = e->num_sv_valid ? sat8(e->num_sv) : GI_U8_INVALID,
        };
        frame_init(&out[1], TRACKCAN_DATA_LOGGER_GNSS_LON_FRAME_ID, 8);
        trackcan_data_logger_gnss_lon_pack(out[1].data, &m, 8);
    }
    {
        struct trackcan_data_logger_gnss_motion_t m = {
            .gnss_speed = e->speed_valid ? sat16(e->speed_kmh_x100) : GI_U16_INVALID,
            .course = (e->course_valid && e->course_cdeg <= 35999u) ? e->course_cdeg : GI_U16_INVALID,
            .speed_acc = e->speed_acc_valid ? sat16(e->speed_acc_kmh_x100) : GI_U16_INVALID,
            .course_acc = e->course_acc_valid ? sat8(e->course_acc_deg) : GI_U8_INVALID,
            .nav_seq = e->nav_seq,
        };
        frame_init(&out[2], TRACKCAN_DATA_LOGGER_GNSS_MOTION_FRAME_ID, 8);
        trackcan_data_logger_gnss_motion_pack(out[2].data, &m, 8);
    }
    {
        struct trackcan_data_logger_gnss_time_t m = {
            .unix_sec = utc ? e->unix_sec : GI_U32_INVALID,
            .utc_ms = utc ? e->utc_ms : GI_U16_INVALID,
            .nav_seq = e->nav_seq,
            .date_valid = e->date_valid,
            .utc_time_valid = e->time_of_day_valid,
            .fully_resolved = e->fully_resolved,
        };
        frame_init(&out[3], TRACKCAN_DATA_LOGGER_GNSS_TIME_FRAME_ID, 8);
        trackcan_data_logger_gnss_time_pack(out[3].data, &m, 8);
    }
    {
        struct trackcan_data_logger_gnss_timing_t m = {
            .nav_time_us = e->nav_time_us,
            .v_acc = e->vacc_valid ? sat16(e->vacc_cm) : GI_U16_INVALID,
            .nav_seq = e->nav_seq,
            .clock_epoch = e->clock_epoch,
        };
        frame_init(&out[4], TRACKCAN_DATA_LOGGER_GNSS_TIMING_FRAME_ID, 8);
        trackcan_data_logger_gnss_timing_pack(out[4].data, &m, 8);
    }
}

void gi_gnss_asm_init(struct gi_gnss_asm *a)
{
    memset(a, 0, sizeof(*a));
}

enum gi_feed_result gi_gnss_asm_feed(struct gi_gnss_asm *a, const tcan_frame_t *f, struct gi_gnss_epoch *out)
{
    struct gi_gnss_epoch tmp;
    uint8_t seq = 0;
    int part;

    memset(&tmp, 0, sizeof(tmp));
    part = gnss_store(&tmp, f, &seq); /* decode first: the sequence number decides what happens to it */
    if (part < 0) {
        return GI_FEED_IGNORED;
    }

    if (a->open) {
        int8_t d = seq_diff(seq, a->cur.nav_seq);

        if (d < 0) {
            a->late++;
            return GI_FEED_LATE;
        }
        if (d == 0 && a->done) {
            a->duplicate++;
            return GI_FEED_LATE;
        }
        if (d > 0) {
            if (!a->done) {
                a->incomplete++; /* the epoch before never completed: it is dropped, never merged */
            }
            a->open = false;
        }
    }
    if (!a->open) {
        memset(&a->cur, 0, sizeof(a->cur));
        a->cur.nav_seq = seq;
        a->parts = 0;
        a->open = true;
        a->done = false;
    }
    if ((a->parts & PART(part)) != 0u) {
        a->duplicate++;
    }

    /* Re-decode into the epoch: each frame only writes its own fields. */
    (void)gnss_store(&a->cur, f, &seq);
    a->cur.nav_seq = seq;
    a->parts |= PART(part);
    if (a->parts != GI_GNSS_ALL_PARTS) {
        return GI_FEED_PARTIAL;
    }
    a->done = true;
    a->complete++;
    if (out != NULL) {
        *out = a->cur;
    }
    return GI_FEED_COMPLETE;
}

void gi_imu_pack(const struct gi_imu_sample *s, tcan_frame_t out[2])
{
    struct trackcan_data_logger_imu_accel_t a;
    struct trackcan_data_logger_imu_gyro_t g;

    memset(&a, 0, sizeof(a));
    memset(&g, 0, sizeof(g));
    a.accel_x = s->accel_valid ? s->accel_mg[0] : GI_I16_INVALID;
    a.accel_y = s->accel_valid ? s->accel_mg[1] : GI_I16_INVALID;
    a.accel_z = s->accel_valid ? s->accel_mg[2] : GI_I16_INVALID;
    a.imu_seq = s->imu_seq;
    a.sample_valid = s->accel_valid;
    a.saturated = s->accel_sat;
    a.cal_applied = s->accel_cal;
    a.repeated = s->accel_repeated;
    g.gyro_x = s->gyro_valid ? s->gyro_dps_x10[0] : GI_I16_INVALID;
    g.gyro_y = s->gyro_valid ? s->gyro_dps_x10[1] : GI_I16_INVALID;
    g.gyro_z = s->gyro_valid ? s->gyro_dps_x10[2] : GI_I16_INVALID;
    g.imu_seq = s->imu_seq;
    g.sample_valid = s->gyro_valid;
    g.saturated = s->gyro_sat;
    g.cal_applied = s->gyro_cal;
    g.repeated = s->gyro_repeated;
    frame_init(&out[0], TRACKCAN_DATA_LOGGER_IMU_ACCEL_FRAME_ID, 8);
    trackcan_data_logger_imu_accel_pack(out[0].data, &a, 8);
    frame_init(&out[1], TRACKCAN_DATA_LOGGER_IMU_GYRO_FRAME_ID, 8);
    trackcan_data_logger_imu_gyro_pack(out[1].data, &g, 8);
}

void gi_imu_asm_init(struct gi_imu_asm *a)
{
    memset(a, 0, sizeof(*a));
}

enum gi_feed_result gi_imu_asm_feed(struct gi_imu_asm *a, const tcan_frame_t *f, struct gi_imu_sample *out)
{
    struct trackcan_data_logger_imu_accel_t am;
    struct trackcan_data_logger_imu_gyro_t gm;
    uint8_t seq;
    int part;

    if (f->dlc != 8u) {
        return GI_FEED_IGNORED;
    }
    if (f->id == TRACKCAN_DATA_LOGGER_IMU_ACCEL_FRAME_ID) {
        part = 0;
        trackcan_data_logger_imu_accel_unpack(&am, f->data, 8);
        seq = am.imu_seq;
    } else if (f->id == TRACKCAN_DATA_LOGGER_IMU_GYRO_FRAME_ID) {
        part = 1;
        trackcan_data_logger_imu_gyro_unpack(&gm, f->data, 8);
        seq = gm.imu_seq;
    } else {
        return GI_FEED_IGNORED;
    }

    if (a->open) {
        int8_t d = seq_diff(seq, a->cur.imu_seq);

        if (d < 0) {
            a->late++;
            return GI_FEED_LATE;
        }
        if (d == 0 && a->done) {
            a->duplicate++;
            return GI_FEED_LATE;
        }
        if (d > 0) {
            if (!a->done) {
                a->incomplete++;
            }
            a->open = false;
        }
    }
    if (!a->open) {
        memset(&a->cur, 0, sizeof(a->cur));
        a->cur.imu_seq = seq;
        a->parts = 0;
        a->open = true;
        a->done = false;
    }
    if ((a->parts & PART(part)) != 0u) {
        a->duplicate++;
    }

    if (part == 0) {
        a->cur.accel_mg[0] = am.accel_x;
        a->cur.accel_mg[1] = am.accel_y;
        a->cur.accel_mg[2] = am.accel_z;
        a->cur.accel_valid = am.sample_valid && am.accel_x != GI_I16_INVALID && am.accel_y != GI_I16_INVALID &&
                             am.accel_z != GI_I16_INVALID;
        a->cur.accel_sat = am.saturated;
        a->cur.accel_cal = am.cal_applied;
        a->cur.accel_repeated = am.repeated;
    } else {
        a->cur.gyro_dps_x10[0] = gm.gyro_x;
        a->cur.gyro_dps_x10[1] = gm.gyro_y;
        a->cur.gyro_dps_x10[2] = gm.gyro_z;
        a->cur.gyro_valid = gm.sample_valid && gm.gyro_x != GI_I16_INVALID && gm.gyro_y != GI_I16_INVALID &&
                            gm.gyro_z != GI_I16_INVALID;
        a->cur.gyro_sat = gm.saturated;
        a->cur.gyro_cal = gm.cal_applied;
        a->cur.gyro_repeated = gm.repeated;
    }
    a->parts |= PART(part);
    if (a->parts != 3u) {
        return GI_FEED_PARTIAL;
    }
    a->done = true;
    a->complete++;
    if (a->have_last && seq_diff(seq, a->last_seq) > 0) {
        a->samples_lost += (uint8_t)(seq - a->last_seq - 1u);
    }
    a->have_last = true;
    a->last_seq = seq;
    if (out != NULL) {
        *out = a->cur;
    }
    return GI_FEED_COMPLETE;
}

void gi_imu_attitude_pack(const struct gi_imu_attitude *s, tcan_frame_t *out)
{
    bool ok = s->valid && s->roll_cdeg != GI_I16_INVALID && s->pitch_cdeg != GI_I16_INVALID;
    struct trackcan_data_logger_imu_attitude_t m = {
        .roll = ok ? s->roll_cdeg : GI_I16_INVALID,
        .pitch = ok ? s->pitch_cdeg : GI_I16_INVALID,
        .imu_seq = s->imu_seq,
        .roll_pitch_valid = ok,
        .converging = s->converging,
        .att_uncertainty = s->unc_valid ? sat16(s->unc_cdeg) : GI_U16_INVALID,
    };

    frame_init(out, TRACKCAN_DATA_LOGGER_IMU_ATTITUDE_FRAME_ID, 8);
    trackcan_data_logger_imu_attitude_pack(out->data, &m, 8);
}

bool gi_imu_attitude_unpack(const tcan_frame_t *f, struct gi_imu_attitude *out)
{
    struct trackcan_data_logger_imu_attitude_t m;

    if (f->id != TRACKCAN_DATA_LOGGER_IMU_ATTITUDE_FRAME_ID || f->dlc != 8u) {
        return false;
    }
    trackcan_data_logger_imu_attitude_unpack(&m, f->data, 8);
    out->imu_seq = m.imu_seq;
    out->roll_cdeg = m.roll;
    out->pitch_cdeg = m.pitch;
    out->valid = m.roll_pitch_valid && m.roll != GI_I16_INVALID && m.pitch != GI_I16_INVALID;
    out->converging = m.converging;
    out->unc_cdeg = m.att_uncertainty;
    out->unc_valid = m.att_uncertainty != GI_U16_INVALID;
    return true;
}

void gi_imu_anchor_pack(const struct gi_imu_anchor *s, tcan_frame_t *out)
{
    struct trackcan_data_logger_imu_time_t m = {
        .imu_seq = s->imu_seq,
        .clock_epoch = s->clock_epoch,
        .sample_time_us = s->sample_time_us,
        .sample_period_us = s->period_us,
    };

    frame_init(out, TRACKCAN_DATA_LOGGER_IMU_TIME_FRAME_ID, 8);
    trackcan_data_logger_imu_time_pack(out->data, &m, 8);
}

bool gi_imu_anchor_unpack(const tcan_frame_t *f, struct gi_imu_anchor *out)
{
    struct trackcan_data_logger_imu_time_t m;

    if (f->id != TRACKCAN_DATA_LOGGER_IMU_TIME_FRAME_ID || f->dlc != 8u) {
        return false;
    }
    trackcan_data_logger_imu_time_unpack(&m, f->data, 8);
    out->imu_seq = m.imu_seq;
    out->clock_epoch = m.clock_epoch;
    out->sample_time_us = m.sample_time_us;
    out->period_us = m.sample_period_us;
    return true;
}

bool gi_imu_sample_time_us(const struct gi_imu_anchor *a, uint8_t seq, uint32_t *time_us)
{
    int d = seq_diff(seq, a->imu_seq);

    if (a->period_us == GI_U16_INVALID || d > GI_IMU_ANCHOR_MAX_DIFF || d < -GI_IMU_ANCHOR_MAX_DIFF) {
        return false;
    }
    *time_us = a->sample_time_us + (uint32_t)((int32_t)d * (int32_t)a->period_us);
    return true;
}

int32_t gi_us_diff(uint32_t a, uint32_t b)
{
    return (int32_t)(a - b);
}

uint64_t gi_us_unwrap(uint64_t prev, uint32_t now32)
{
    return (uint64_t)((int64_t)prev + gi_us_diff(now32, (uint32_t)prev));
}

void gi_sync_pack(const struct gi_sync_pair *p, tcan_frame_t *sync, tcan_frame_t *follow_up)
{
    uint32_t lag = p->sync_tx_us - p->pps_capture_us;
    bool pps = p->pps_valid && lag <= 65534u;
    bool time = p->time_valid && p->unix_sec != GI_U32_INVALID;
    uint16_t unc = (uint16_t)((p->uncertainty_us + 9u) / 10u); /* round UP: the wire value is a bound, never an optimistic truncation */
    struct trackcan_data_logger_time_sync_t s = {
        .sync_seq = p->sync_seq,
        .clock_epoch = p->clock_epoch,
        .sync_state = p->state,
        .pps_valid = pps,
        .time_valid = time,
        .time_uncertainty = p->uncertainty_valid ? (uint8_t)(unc > 254u ? 254u : unc) : GI_U8_INVALID,
        .unix_sec = time ? p->unix_sec : GI_U32_INVALID,
    };
    struct trackcan_data_logger_time_sync_follow_up_t u = {
        .sync_seq = p->sync_seq,
        .clock_epoch = p->clock_epoch,
        .sync_tx_us = p->sync_tx_us,
        .pps_lag_us = pps ? (uint16_t)lag : GI_U16_INVALID,
    };

    frame_init(sync, TRACKCAN_DATA_LOGGER_TIME_SYNC_FRAME_ID, 8);
    trackcan_data_logger_time_sync_pack(sync->data, &s, 8);
    frame_init(follow_up, TRACKCAN_DATA_LOGGER_TIME_SYNC_FOLLOW_UP_FRAME_ID, 8);
    trackcan_data_logger_time_sync_follow_up_pack(follow_up->data, &u, 8);
}

void gi_sync_rx_init(struct gi_sync_rx *r)
{
    memset(r, 0, sizeof(*r));
}

bool gi_sync_rx_feed(struct gi_sync_rx *r, const tcan_frame_t *f, uint32_t now_ms, struct gi_sync_pair *out)
{
    return gi_sync_rx_feed_us(r, f, now_ms, 0u, out);
}

bool gi_sync_rx_feed_us(struct gi_sync_rx *r, const tcan_frame_t *f, uint32_t now_ms, uint32_t rx_us, struct gi_sync_pair *out)
{
    if (f->dlc != 8u) {
        return false;
    }
    if (f->id == TRACKCAN_DATA_LOGGER_TIME_SYNC_FRAME_ID) {
        struct trackcan_data_logger_time_sync_t s;

        trackcan_data_logger_time_sync_unpack(&s, f->data, 8);
        if (r->have_sync) {
            r->unpaired++; /* the previous sync never got its follow-up */
        }
        if (r->epoch_known && r->epoch != s.clock_epoch) {
            r->epoch_changes++;
            r->have_pair = false; /* the clock was restarted: the old offset model is worthless */
        }
        r->epoch_known = true;
        r->epoch = s.clock_epoch;
        memset(&r->pending, 0, sizeof(r->pending));
        r->pending.sync_seq = s.sync_seq;
        r->pending.sync_rx_us = rx_us;
        r->pending.clock_epoch = s.clock_epoch;
        r->pending.state = s.sync_state;
        r->pending.pps_valid = s.pps_valid;
        r->pending.time_valid = s.time_valid && s.unix_sec != GI_U32_INVALID;
        r->pending.uncertainty_valid = s.time_uncertainty != GI_U8_INVALID;
        r->pending.uncertainty_us = r->pending.uncertainty_valid ? (uint16_t)(s.time_uncertainty * 10u) : 0u;
        r->pending.unix_sec = s.unix_sec;
        r->have_sync = true;
        return false;
    }
    if (f->id == TRACKCAN_DATA_LOGGER_TIME_SYNC_FOLLOW_UP_FRAME_ID) {
        struct trackcan_data_logger_time_sync_follow_up_t u;

        trackcan_data_logger_time_sync_follow_up_unpack(&u, f->data, 8);
        if (!r->have_sync || u.sync_seq != r->pending.sync_seq || u.clock_epoch != r->pending.clock_epoch) {
            r->unpaired++;
            return false;
        }
        r->pending.sync_tx_us = u.sync_tx_us;
        r->pending.pps_valid = r->pending.pps_valid && u.pps_lag_us != GI_U16_INVALID;
        r->pending.pps_capture_us = r->pending.pps_valid ? u.sync_tx_us - u.pps_lag_us : 0u;
        r->last = r->pending;
        r->have_pair = true;
        r->have_sync = false;
        r->last_pair_ms = now_ms;
        r->pairs++;
        if (out != NULL) {
            *out = r->last;
        }
        return true;
    }
    return false;
}

enum gi_sync_status gi_sync_rx_status(const struct gi_sync_rx *r, uint32_t now_ms)
{
    if (!r->have_pair) {
        return GI_SYNC_NEVER;
    }
    return (uint32_t)(now_ms - r->last_pair_ms) > GI_SYNC_LOST_MS ? GI_SYNC_LOST : GI_SYNC_OK;
}

bool gi_schema_compatible(uint8_t major, uint8_t minor)
{
    (void)minor; /* a minor step only adds meaning to reserved bits: old receivers ignore it */
    return major == GI_SCHEMA_MAJOR;
}

uint16_t gi_counter_delta16(uint16_t now, uint16_t before)
{
    return (uint16_t)(now - before);
}

uint8_t gi_counter_delta8(uint8_t now, uint8_t before)
{
    return (uint8_t)(now - before);
}

bool gi_supplemental_gnss_speed(const struct gi_gnss_epoch *e, uint16_t *kmh_x100)
{
    if (!e->speed_valid || !e->pos_valid || (e->fix_type != 2u && e->fix_type != 3u && e->fix_type != 4u)) {
        return false;
    }
    *kmh_x100 = e->speed_kmh_x100;
    return true;
}

/*******************************************************
 * TCAN-47 time model
 *******************************************************/
#define PPB 1000000000LL
#define LAST_STATE_SAT 254u

static int64_t iabs64(int64_t v)
{
    return v < 0 ? -v : v;
}

/* a / b rounded to nearest, half away from zero, b > 0 */
static int64_t rdiv(int64_t a, int64_t b)
{
    return (a >= 0 ? a + b / 2 : a - b / 2) / b;
}

static uint32_t sat_u32(uint64_t v)
{
    return v > 0xFFFFFFFEu ? 0xFFFFFFFEu : (uint32_t)v;
}

static uint8_t sat_u8_254(uint64_t v)
{
    return v > LAST_STATE_SAT ? (uint8_t)LAST_STATE_SAT : (uint8_t)v;
}

/* ---- estimator ---- */
void gi_clk_est_init(struct gi_clk_est *e, const struct gi_clk_params *p)
{
    memset(e, 0, sizeof(*e));
    e->p = *p;
}

void gi_clk_est_reset(struct gi_clk_est *e)
{
    e->init = false;
    e->skew_ppb = 0;
    e->n = 0;
    e->sigma_us = 0;
    e->outliers = 0;
}

static uint32_t gate_ppm(const struct gi_clk_est *e)
{
    return e->n >= 3u ? e->p.skew_unc_ppm : e->p.max_ppm;
}

uint32_t gi_clk_est_age_us(const struct gi_clk_est *e, uint32_t x_now32)
{
    int32_t d;

    if (!e->init) {
        return 0u;
    }
    d = gi_us_diff(x_now32, e->x0);
    return d > 0 ? (uint32_t)d : 0u;
}

uint32_t gi_clk_est_unc_us(const struct gi_clk_est *e, uint32_t x_now32)
{
    uint64_t age = gi_clk_est_age_us(e, x_now32);

    if (!e->init) {
        return 0xFFFFFFFFu;
    }
    return sat_u32((uint64_t)e->p.floor_us + 2u * (uint64_t)e->sigma_us + (age * gate_ppm(e) + 999999u) / 1000000u);
}

bool gi_clk_est_map(const struct gi_clk_est *e, uint32_t x32, uint64_t *y)
{
    int64_t dx;

    if (!e->init) {
        return false;
    }
    dx = gi_us_diff(x32, e->x0);
    *y = (uint64_t)((int64_t)e->y0 + dx + rdiv(dx * (int64_t)e->skew_ppb, PPB));
    return true;
}

static int32_t clamp_skew(const struct gi_clk_est *e, int64_t ppb)
{
    int64_t lim = (int64_t)e->p.max_ppm * 1000;

    return (int32_t)(ppb > lim ? lim : (ppb < -lim ? -lim : ppb));
}

enum gi_clk_result gi_clk_est_observe(struct gi_clk_est *e, uint32_t x32, uint64_t y, int64_t *resid_us)
{
    int64_t dx, pred, r, gate;

    if (!e->init) {
        e->init = true;
        e->x0 = x32;
        e->y0 = y;
        e->skew_ppb = 0;
        e->n = 1;
        e->sigma_us = 0;
        e->outliers = 0;
        e->accepted++;
        return GI_CLK_INIT;
    }
    dx = gi_us_diff(x32, e->x0);
    if (dx <= 0) {
        e->rejected++;
        return GI_CLK_ORDER;
    }
    pred = (int64_t)e->y0 + dx + rdiv(dx * (int64_t)e->skew_ppb, PPB);
    r = (int64_t)y - pred;
    if (resid_us != NULL) {
        *resid_us = r;
    }
    gate = (int64_t)e->p.reject_us + 3 * e->sigma_us + (dx * (int64_t)gate_ppm(e) + 999999) / 1000000;
    if (iabs64(r) > gate) {
        int64_t odx = gi_us_diff(x32, e->out_x);
        int64_t ody = (int64_t)(y - e->out_y);
        bool consistent = e->outliers > 0 && odx > 0 &&
                          iabs64(ody - odx) <= (int64_t)e->p.reject_us + (odx * (int64_t)e->p.max_ppm + 999999) / 1000000;

        e->outliers = consistent ? (uint8_t)(e->outliers + 1u) : 1u;
        e->out_x = x32;
        e->out_y = y;
        if (e->outliers >= GI_CLK_STEP_AFTER) { /* the reference moved: re-anchor, keep the skew */
            e->x0 = x32;
            e->y0 = y;
            e->outliers = 0;
            e->sigma_us = 0;
            e->steps++;
            e->accepted++;
            return GI_CLK_STEP;
        }
        e->rejected++;
        return GI_CLK_OUTLIER;
    }
    if (e->n == 1u) { /* two points: take the whole slope, the filter refines it */
        e->skew_ppb = clamp_skew(e, rdiv(r * PPB, dx));
        e->y0 = y;
        e->x0 = x32;
        e->n = 2u; /* the fit residual is the slope, not noise: sigma stays 0 */
        e->outliers = 0;
        e->accepted++;
        return GI_CLK_ACCEPTED;
    }
    {
        int64_t to = e->p.offset_tau_us != 0u ? (int64_t)e->p.offset_tau_us : (int64_t)GI_CLK_OFFSET_TAU_US;
        int64_t ts = e->p.skew_tau_us != 0u ? (int64_t)e->p.skew_tau_us : (int64_t)GI_CLK_SKEW_TAU_US;

        e->y0 = (uint64_t)(pred + r * (dx < to ? dx : to) / to);
        e->skew_ppb = clamp_skew(e, (int64_t)e->skew_ppb + rdiv(r * PPB, dx) * (dx < ts ? dx : ts) / ts);
    }
    e->x0 = x32;
    e->sigma_us += (iabs64(r) - e->sigma_us) / 8;
    if (e->n < 255u) {
        e->n++;
    }
    e->outliers = 0;
    e->accepted++;
    return GI_CLK_ACCEPTED;
}

/* ---- UBX-TIM-TP ---- */
bool gi_ubx_tim_tp_parse(const uint8_t *p, uint32_t len, struct gi_tim_tp *o)
{
    if (len != 16u) {
        return false;
    }
    o->tow_ms = (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
    o->tow_sub_ms = (uint32_t)p[4] | (uint32_t)p[5] << 8 | (uint32_t)p[6] << 16 | (uint32_t)p[7] << 24;
    o->qerr_ps = (int32_t)((uint32_t)p[8] | (uint32_t)p[9] << 8 | (uint32_t)p[10] << 16 | (uint32_t)p[11] << 24);
    o->week = (uint16_t)(p[12] | p[13] << 8);
    o->utc_base = (p[14] & 0x01u) != 0u;
    o->utc_available = (p[14] & 0x02u) != 0u;
    o->qerr_invalid = (p[14] & 0x10u) != 0u;
    o->not_locked = (p[14] & 0x20u) != 0u;
    return true;
}

#define GPS_EPOCH_UNIX 315964800u /* 1980-01-06 00:00:00 UTC */
#define SECS_PER_WEEK 604800u

bool gi_tim_tp_unix_sec(const struct gi_tim_tp *t, int32_t leap_s, uint32_t *unix_sec)
{
    int64_t u;

    if (t->not_locked || (t->utc_base && !t->utc_available) || t->tow_ms % 1000u != 0u || t->tow_sub_ms != 0u) {
        return false; /* week/tow may be invalid, or the pulse is not on a whole second (CFG-TP align-to-TOW is off) */
    }
    u = (int64_t)GPS_EPOCH_UNIX + (int64_t)t->week * SECS_PER_WEEK + t->tow_ms / 1000u - (t->utc_base ? 0 : leap_s);
    if (u < 0 || u > 0xFFFFFFFE) {
        return false;
    }
    *unix_sec = (uint32_t)u;
    return true;
}

/* ---- producer: GNSS time base ---- */
void gi_tb_params_default(struct gi_tb_params *p)
{
    memset(p, 0, sizeof(*p));
    p->clk.floor_us = 2u;          /* assumed: a 1 us counter step plus the u-blox pulse accuracy of 30 ns RMS (datasheet) */
    p->clk.reject_us = 100u;       /* a wrong second is 1 000 000 us away: any gate far below that finds it */
    p->clk.max_ppm = 200u;         /* assumed worst crystal error until learned: UNVERIFIED */
    p->clk.skew_unc_ppm = 2u;      /* assumed residual skew drift once learned: UNVERIFIED, set from the bench */
    p->loss_us = 2500000u;
    p->expire_unc_us = 10000u;
    p->expire_age_us = 1800000000u;
    p->tp_max_age_us = 1010000u;   /* a message announces the NEXT pulse: sent after pulse N (Figure 22), so at pulse N+1 it is at most 1 s old */
    p->guard_us = 5000u;
    p->min_edge_gap_us = 500000u;
    p->lock_after = 2u;
    p->qerr_sign = 0;
}

void gi_tb_init(struct gi_tb *tb, const struct gi_tb_params *p, uint8_t clock_epoch)
{
    memset(tb, 0, sizeof(*tb));
    tb->p = *p;
    tb->clock_epoch = clock_epoch;
    gi_clk_est_init(&tb->est, &p->clk);
    tb->state = GI_TS_NO_TIME;
}

/* Time-driven transitions: Locked to Holdover by the age of the last accepted edge, Holdover to Expired by uncertainty or age. */
static void tb_update(struct gi_tb *tb, uint32_t now_us)
{
    int32_t d;
    uint32_t age;

    if (!tb->have_ok || tb->state == GI_TS_NO_TIME || tb->state == GI_TS_EXPIRED) {
        return;
    }
    d = gi_us_diff(now_us, tb->last_ok_us);
    if (d < 0) {
        return;
    }
    age = (uint32_t)d;
    if (tb->state == GI_TS_LOCKED && age > tb->p.loss_us) {
        tb->state = GI_TS_HOLDOVER;
        tb->streak = 0; /* relock needs lock_after fresh accepted edges */
        tb->reacq_first = true;
    }
    if (tb->state == GI_TS_HOLDOVER &&
        (gi_clk_est_unc_us(&tb->est, now_us) > tb->p.expire_unc_us || age > tb->p.expire_age_us)) {
        tb->state = GI_TS_EXPIRED;
    }
}

void gi_tb_on_time_msg(struct gi_tb *tb, uint32_t now_us, uint32_t unix_sec, int32_t qerr_ps, bool qerr_valid)
{
    if (tb->have_edge) {
        int32_t d = gi_us_diff(now_us, tb->last_edge_us);

        if (d >= 0 && (uint32_t)d < tb->p.guard_us) { /* so close behind an edge that the ISR order is in doubt: which pulse does it announce? */
            tb->tp_guarded++;
            return;
        }
    }
    if (tb->tp_pending) {
        tb->tp_replaced++;
    }
    tb->tp_pending = true;
    tb->tp_unix = unix_sec;
    tb->tp_arrival_us = now_us;
    tb->tp_corr_us = (qerr_valid && tb->p.qerr_sign != 0) ? (int32_t)rdiv((int64_t)tb->p.qerr_sign * qerr_ps, 1000000) : 0;
}

enum gi_edge_result gi_tb_on_edge(struct gi_tb *tb, uint32_t cap)
{
    uint64_t y = 0;
    bool have_label = false, extrapolated = false;
    int64_t r = 0;
    enum gi_clk_result res;

    tb->edges++;
    tb_update(tb, cap);
    if (tb->have_edge) {
        int32_t gap = gi_us_diff(cap, tb->last_edge_us);

        if (gap < 0 || (uint32_t)gap < tb->p.min_edge_gap_us) {
            tb->glitches++;
            return GI_EDGE_GLITCH;
        }
    }
    tb->have_edge = true;
    tb->last_edge_us = cap;

    if (tb->tp_pending) {
        int32_t age = gi_us_diff(cap, tb->tp_arrival_us);

        if (age >= 0 && (uint32_t)age < tb->p.guard_us) { /* arrived just before this edge: delayed by about a second, or racing the capture */
            tb->tp_guarded++;
            tb->tp_pending = false;
        } else if (age >= 0 && (uint32_t)age <= tb->p.tp_max_age_us) {
            y = (uint64_t)tb->tp_unix * GI_US_PER_S + (uint64_t)(int64_t)tb->tp_corr_us;
            have_label = true;
            tb->tp_pending = false;
        } else if (age >= 0) {
            tb->tp_stale++;
            tb->tp_pending = false;
        } /* age < 0: the message arrived after this edge, so it announces the next one: keep it */
    }
    if (!have_label) {
        uint64_t m;

        if (tb->state == GI_TS_LOCKED && gi_clk_est_unc_us(&tb->est, cap) < 100000u && gi_clk_est_map(&tb->est, cap, &m)) {
            uint64_t sec = (m + GI_US_PER_S / 2u) / GI_US_PER_S;

            y = sec * GI_US_PER_S;
            have_label = true;
            extrapolated = true;
        } else {
            tb->unlabelled++;
            return GI_EDGE_UNLABELLED;
        }
    }
    if (tb->state == GI_TS_EXPIRED) { /* the old model is too old to unwrap: start again */
        gi_clk_est_reset(&tb->est);
        tb->streak = 0;
        tb->locked_once = false;
        tb->state = GI_TS_NO_TIME;
        tb->have_ok = false;
    }
    res = gi_clk_est_observe(&tb->est, cap, y, &r);
    switch (res) {
    case GI_CLK_OUTLIER:
        tb->inconsistent++;
        tb->streak = 0;
        return GI_EDGE_INCONSISTENT;
    case GI_CLK_ORDER:
        tb->glitches++;
        return GI_EDGE_GLITCH;
    case GI_CLK_STEP:
        tb->steps++;
        tb->streak = 1u;
        if (tb->state == GI_TS_LOCKED) {
            tb->state = GI_TS_HOLDOVER;
        }
        break;
    default:
        tb->streak = (uint8_t)(tb->streak < 255u ? tb->streak + 1u : 255u);
        if (tb->reacq_first && res == GI_CLK_ACCEPTED) {
            tb->last_reacq_err_us = sat_u32((uint64_t)iabs64(r));
            tb->reacq_first = false;
        }
        break;
    }
    tb->have_ok = true;
    tb->last_ok_us = cap;
    tb->last_edge_unix = (uint32_t)(y / GI_US_PER_S);
    if (extrapolated) {
        tb->extrapolated++;
    } else {
        tb->labelled++;
    }
    if (tb->streak >= tb->p.lock_after && tb->state != GI_TS_LOCKED) {
        if (tb->locked_once) {
            tb->reacquisitions++;
        }
        tb->state = GI_TS_LOCKED;
        tb->locked_once = true;
    }
    return res == GI_CLK_STEP ? GI_EDGE_STEP : (extrapolated ? GI_EDGE_EXTRAPOLATED : GI_EDGE_LABELLED);
}

void gi_tb_status(struct gi_tb *tb, uint32_t now_us, struct gi_tb_status *o)
{
    tb_update(tb, now_us);
    o->state = tb->state;
    o->time_valid = tb->state == GI_TS_LOCKED || tb->state == GI_TS_HOLDOVER;
    o->pps_valid = tb->state == GI_TS_LOCKED;
    o->unc_us = tb->have_ok ? gi_clk_est_unc_us(&tb->est, now_us) : 0xFFFFFFFFu;
    o->holdover_age_s = !tb->locked_once ? 255u
                        : (tb->state == GI_TS_LOCKED ? 0u : sat_u8_254(gi_clk_est_age_us(&tb->est, now_us) / GI_US_PER_S));
    o->jitter_us = sat_u8_254((uint64_t)tb->est.sigma_us);
    o->skew_ppb = tb->est.skew_ppb;
}

bool gi_tb_utc(struct gi_tb *tb, uint32_t local_us, uint32_t *unix_sec, uint32_t *us_in_sec)
{
    uint64_t y;

    tb_update(tb, local_us);
    if ((tb->state != GI_TS_LOCKED && tb->state != GI_TS_HOLDOVER) || !gi_clk_est_map(&tb->est, local_us, &y)) {
        return false;
    }
    *unix_sec = (uint32_t)(y / GI_US_PER_S);
    *us_in_sec = (uint32_t)(y % GI_US_PER_S);
    return true;
}

void gi_tb_fill_pair(struct gi_tb *tb, uint32_t sync_tx_us, uint8_t sync_seq, struct gi_sync_pair *o)
{
    struct gi_tb_status st;
    uint32_t sec, us;

    memset(o, 0, sizeof(*o));
    gi_tb_status(tb, sync_tx_us, &st);
    o->sync_seq = sync_seq;
    o->clock_epoch = tb->clock_epoch;
    o->state = (uint8_t)st.state;
    o->sync_tx_us = sync_tx_us;
    o->uncertainty_valid = st.time_valid;
    o->uncertainty_us = st.unc_us > 2540u ? 2540u : (uint16_t)st.unc_us;
    o->time_valid = st.time_valid && gi_tb_utc(tb, sync_tx_us, &sec, &us);
    o->pps_valid = st.pps_valid;
    if (o->pps_valid) { /* the last accepted edge, tied to its UTC second */
        o->unix_sec = tb->last_edge_unix;
        o->pps_capture_us = tb->last_ok_us;
    } else if (o->time_valid) {
        o->unix_sec = sec; /* estimated second, not tied to a captured edge */
    } else {
        o->unix_sec = GI_U32_INVALID;
    }
}

/* ---- receiver: network time ---- */
void gi_net_params_default(struct gi_net_params *p)
{
    memset(p, 0, sizeof(*p));
    p->clk.floor_us = 50u;     /* assumed timestamp spread of a software-stamped receiver: UNVERIFIED, replaces by the bench number */
    p->clk.reject_us = 500u;
    p->clk.max_ppm = 200u;
    p->clk.skew_unc_ppm = 5u;
    p->frame_delay_us = 240u;  /* mid-point of 216..264 us from start of frame to the end of EOF, 8 data bytes: see journal */
    p->lost_us = GI_SYNC_LOST_MS * 1000u;
    p->expire_unc_us = 10000u;
    p->expire_age_us = 1800000000u;
    p->lock_after = 2u;
}

void gi_net_init(struct gi_net_clk *n, const struct gi_net_params *p)
{
    memset(n, 0, sizeof(*n));
    n->p = *p;
    gi_clk_est_init(&n->est, &p->clk);
    gi_sync_rx_init(&n->rx);
}

static void net_restart(struct gi_net_clk *n)
{
    gi_clk_est_reset(&n->est);
    n->have_seq = false;
    n->locked_once = false;
    n->streak = 0;
    n->have_pps = false;
}

enum gi_ts_state gi_net_state(const struct gi_net_clk *n, uint32_t now)
{
    uint32_t age;

    if (!n->locked_once) {
        return GI_TS_NO_TIME;
    }
    age = gi_clk_est_age_us(&n->est, now);
    if (age <= n->p.lost_us) {
        return GI_TS_LOCKED;
    }
    return (gi_clk_est_unc_us(&n->est, now) > n->p.expire_unc_us || age > n->p.expire_age_us) ? GI_TS_EXPIRED : GI_TS_HOLDOVER;
}

enum gi_net_result gi_net_feed(struct gi_net_clk *n, const tcan_frame_t *f, uint32_t rx_us)
{
    struct gi_sync_pair p;
    enum gi_net_result out = GI_NET_USED;
    uint32_t x;
    uint64_t y;
    int8_t d;

    if (!gi_sync_rx_feed_us(&n->rx, f, rx_us / 1000u, rx_us, &p)) {
        return GI_NET_NONE;
    }
    if (n->epoch_known && p.clock_epoch != n->epoch) {
        n->epoch_resets++;
        net_restart(n);
        out = GI_NET_EPOCH_RESET;
    }
    n->epoch_known = true;
    n->epoch = p.clock_epoch;
    if (n->have_seq) {
        d = seq_diff(p.sync_seq, n->last_seq);
        if (d == 0) {
            n->duplicates++;
            return GI_NET_DUPLICATE;
        }
        if (d < 0) {
            n->reordered++;
            return GI_NET_REORDERED;
        }
        n->missed += (uint32_t)(d - 1);
    }
    x = p.sync_rx_us - n->p.frame_delay_us; /* when the TimeSync frame arrived, not the follow-up */
    if (n->locked_once && gi_net_state(n, x) == GI_TS_EXPIRED) { /* too old to unwrap */
        net_restart(n);
    }
    y = n->est.init ? gi_us_unwrap(n->y_ext, p.sync_tx_us) : p.sync_tx_us;
    switch (gi_clk_est_observe(&n->est, x, y, NULL)) {
    case GI_CLK_OUTLIER:
        n->outliers++;
        return GI_NET_OUTLIER;
    case GI_CLK_ORDER:
        n->reordered++;
        return GI_NET_REORDERED;
    case GI_CLK_STEP:
        n->steps++;
        n->streak = 1u;
        out = GI_NET_STEP;
        break;
    default:
        n->streak = (uint8_t)(n->streak < 255u ? n->streak + 1u : 255u);
        break;
    }
    n->y_ext = y;
    n->have_seq = true;
    n->last_seq = p.sync_seq;
    n->last_ok_x = x;
    n->used++;
    if (p.pps_valid && p.time_valid) {
        n->have_pps = true;
        n->pps_y = y - (uint32_t)(p.sync_tx_us - p.pps_capture_us);
        n->pps_unix = p.unix_sec;
        n->pps_unc_us = (p.uncertainty_valid && p.uncertainty_us < 2540u) ? p.uncertainty_us : 0xFFFFFFFFu; /* 2540 on the wire means "or more" */
    }
    if (n->streak >= n->p.lock_after) {
        n->locked_once = true;
    }
    return out;
}

bool gi_net_to_producer(const struct gi_net_clk *n, uint32_t local_us, uint64_t *producer_us)
{
    return gi_clk_est_map(&n->est, local_us, producer_us);
}

uint32_t gi_net_unc_us(const struct gi_net_clk *n, uint32_t now)
{
    return gi_clk_est_unc_us(&n->est, now);
}

bool gi_net_to_utc(const struct gi_net_clk *n, uint32_t local_us, uint64_t *utc_us, uint32_t *unc_us)
{
    uint64_t py;
    int64_t since;
    uint64_t unc;

    if (!n->have_pps || !gi_clk_est_map(&n->est, local_us, &py)) {
        return false;
    }
    since = (int64_t)(py - n->pps_y);
    *utc_us = (uint64_t)n->pps_unix * GI_US_PER_S + (uint64_t)since;
    unc = (uint64_t)gi_clk_est_unc_us(&n->est, local_us) +
          (n->pps_unc_us == 0xFFFFFFFFu ? 0xFFFFFFFFu : n->pps_unc_us) +
          ((uint64_t)(since < 0 ? -since : since) * n->p.clk.max_ppm + 999999u) / 1000000u;
    *unc_us = sat_u32(unc);
    return true;
}

/* ---- IMU FIFO (ST ISM330DHCX) ---- */
void gi_st_fifo_init(struct gi_st_fifo *s, const struct gi_st_cfg *cfg)
{
    memset(s, 0, sizeof(*s));
    s->cfg = *cfg;
}

void gi_st_fifo_reset(struct gi_st_fifo *s)
{
    s->have_ts = false;
    s->ts_ext = 0;
    s->n_xl = 0;
    s->n_g = 0;
}

uint32_t gi_st_period_mticks(uint32_t coeff)
{
    return (uint32_t)rdiv((int64_t)coeff * 40000 * 1000, 6667); /* 40 kHz tick, ODR 6667 / coeff Hz */
}

/* words missing between two timestamp words for one sensor: the time that passed, in periods, minus the words that arrived */
static uint32_t st_missing(int64_t elapsed_mticks, uint32_t seen, uint32_t period)
{
    int64_t extra;

    if (period == 0u) {
        return 0u;
    }
    extra = elapsed_mticks - (int64_t)seen * period;
    return extra > (int64_t)(period / 2u) ? (uint32_t)((extra + period / 2u) / period) : 0u;
}

enum gi_st_kind gi_st_fifo_word(struct gi_st_fifo *s, const uint8_t w[7], struct gi_st_item *out)
{
    uint8_t tag = (uint8_t)(w[0] >> 3);
    uint32_t i;

    memset(out, 0, sizeof(*out));
    s->words++;
    if (tag == GI_ST_TAG_TIMESTAMP) {
        uint32_t raw = (uint32_t)w[1] | (uint32_t)w[2] << 8 | (uint32_t)w[3] << 16 | (uint32_t)w[4] << 24;

        out->kind = GI_ST_TIMESTAMP;
        if (s->have_ts) {
            int64_t elapsed = (int64_t)(uint32_t)(raw - s->last_raw) * 1000;

            s->ts_ext += (uint32_t)(raw - s->last_raw);
            out->lost = st_missing(elapsed, s->n_xl, s->cfg.period_xl_mticks);
            s->lost_xl += out->lost;
            i = st_missing(elapsed, s->n_g, s->cfg.period_g_mticks);
            s->lost_g += i;
            out->lost += i;
        } else {
            s->ts_ext = raw;
        }
        s->have_ts = true;
        s->last_raw = raw;
        s->n_xl = 0;
        s->n_g = 0;
        s->timestamps++;
        out->timed = true;
        out->mticks = (int64_t)s->ts_ext * 1000;
        return out->kind;
    }
    if (tag == GI_ST_TAG_ACCEL || tag == GI_ST_TAG_GYRO) {
        bool xl = tag == GI_ST_TAG_ACCEL;
        uint32_t period = xl ? s->cfg.period_xl_mticks : s->cfg.period_g_mticks;

        out->kind = xl ? GI_ST_ACCEL : GI_ST_GYRO;
        for (i = 0; i < 3u; i++) {
            out->v[i] = (int16_t)((uint16_t)w[1 + 2u * i] | (uint16_t)((uint16_t)w[2 + 2u * i] << 8));
        }
        out->timed = s->have_ts;
        if (s->have_ts) {
            uint32_t n = xl ? s->n_xl : s->n_g;

            out->mticks = (int64_t)s->ts_ext * 1000 + (int64_t)n * period + s->cfg.sample_offset_mticks - s->cfg.group_delay_mticks;
        }
        if (xl) {
            s->n_xl++;
        } else {
            s->n_g++;
        }
        return out->kind;
    }
    if (tag == GI_ST_TAG_CFG_CHANGE) {
        gi_st_fifo_reset(s);
        out->kind = GI_ST_CFG_CHANGE;
        return out->kind;
    }
    out->kind = GI_ST_NONE;
    return out->kind;
}

uint64_t gi_st_mticks_to_us(uint64_t mticks, int8_t freq_fine)
{
    uint64_t d = (uint64_t)(10000 + 15 * (int)freq_fine); /* 1 + 0.0015 x FINE, scaled by 10000 */

    return (mticks * 250u + d / 2u) / d; /* mticks / 1000 x 25 us x 10000 / d */
}

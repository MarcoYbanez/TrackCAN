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
    uint16_t unc = p->uncertainty_us / 10u;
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

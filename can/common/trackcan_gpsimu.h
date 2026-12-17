/*******************************************************
 * @file trackcan_gpsimu.h
 * @brief Pure encode/decode helpers for the GPS/IMU CAN schema (TCAN-50, docs/can-gpsimu-schema.md).
 *
 * Producer (DataLogger), logger tools and Dash share these. No OS or SDK calls, no allocation, never blocks, and
 * nothing in the firmware calls them yet: the schema is defined, the nodes do not transmit or use it.
 *
 * All values are in BUS units (the raw scaled integers of can/trackcan.dbc), so nothing here rounds. An invalid
 * value is sent as its sentinel (INT_MIN for signed, all ones for unsigned) AND its validity flag is cleared; the
 * decoders report invalid values through the *_valid fields, so a real 0 can never be mistaken for "no data".
 *******************************************************/
#ifndef TRACKCAN_GPSIMU_H
#define TRACKCAN_GPSIMU_H

/*******************************************************
 * Includes
 *******************************************************/
#include <stdbool.h>
#include <stdint.h>

#include "trackcan_core.h"

/*******************************************************
 * Macros
 *******************************************************/
#define GI_SCHEMA_MAJOR 1u
#define GI_SCHEMA_MINOR 0u

#define GI_GNSS_FRAMES 5u /* Fix, Lon, Motion, Time, Timing: Timing is sent last and commits the epoch */
#define GI_GNSS_ALL_PARTS 0x1Fu
#define GI_IMU_ANCHOR_MAX_DIFF 60 /* samples, either side of the anchor */

#define GI_I32_INVALID INT32_MIN
#define GI_I16_INVALID INT16_MIN
#define GI_U32_INVALID 0xFFFFFFFFu
#define GI_U16_INVALID 0xFFFFu
#define GI_U8_INVALID 0xFFu

#define GI_SYNC_LOST_MS (TCAN_STALE_CYCLES * TRACKCAN_DATA_LOGGER_TIME_SYNC_CYCLE_TIME_MS)

/*******************************************************
 * Type Definitions
 *******************************************************/

/* One GNSS navigation epoch (five frames). */
struct gi_gnss_epoch {
    uint8_t nav_seq;
    uint8_t clock_epoch;

    bool pos_valid; /* lat_e7 and lon_e7 */
    int32_t lat_e7; /* 1e-7 deg */
    int32_t lon_e7;
    bool alt_valid;
    int16_t alt_q; /* 0.25 m */
    uint8_t fix_type; /* 0 NoFix, 1 DR, 2 2D, 3 3D, 4 GNSS+DR, 5 TimeOnly */
    bool time_anchored;
    bool nav_time_valid;
    uint32_t nav_time_us; /* producer clock, wraps at 2^32 */

    bool hacc_valid;
    uint16_t hacc_cm;
    bool vacc_valid;
    uint16_t vacc_cm;
    bool num_sv_valid;
    uint8_t num_sv;

    bool speed_valid;
    uint16_t speed_kmh_x100; /* SUPPLEMENTAL source, not VSS */
    bool course_valid;
    uint16_t course_cdeg; /* 0.01 deg, 0 = north */
    bool speed_acc_valid;
    uint16_t speed_acc_kmh_x100;
    bool course_acc_valid;
    uint8_t course_acc_deg;

    bool utc_valid; /* unix_sec and utc_ms are real */
    uint32_t unix_sec;
    uint16_t utc_ms;
    bool date_valid;
    bool time_of_day_valid;
    bool fully_resolved;
};

enum gi_feed_result {
    GI_FEED_IGNORED = 0, /* not a frame of this group, or a wrong length */
    GI_FEED_PARTIAL,     /* stored, the epoch or sample is not complete yet */
    GI_FEED_COMPLETE,    /* *out holds a complete epoch or sample */
    GI_FEED_LATE,        /* belongs to an older epoch than the current one: dropped */
};

/* Collects the five frames of an epoch in any order. Frames of different NavSeq are never mixed. */
struct gi_gnss_asm {
    struct gi_gnss_epoch cur;
    uint8_t parts; /* bit n = frame n (ID 0x510 + n) received for cur.nav_seq */
    bool open;
    bool done; /* cur.nav_seq was delivered: later frames of it are duplicates */
    uint32_t complete;
    uint32_t incomplete; /* epochs abandoned because a newer one started */
    uint32_t late;
    uint32_t duplicate;
};

/* One IMU sample (accel + gyro). */
struct gi_imu_sample {
    uint8_t imu_seq;
    bool accel_valid;
    int16_t accel_mg[3]; /* x forward, y left, z up (provisional axes), 0.001 g */
    bool accel_sat;
    bool accel_cal;
    bool accel_repeated;
    bool gyro_valid;
    int16_t gyro_dps_x10[3]; /* 0.1 deg/s, GyroZ is the yaw RATE */
    bool gyro_sat;
    bool gyro_cal;
    bool gyro_repeated;
};

struct gi_imu_asm {
    struct gi_imu_sample cur;
    uint8_t parts; /* bit 0 accel, bit 1 gyro */
    bool open;
    bool done;
    bool have_last;
    uint8_t last_seq;
    uint32_t complete;
    uint32_t incomplete;
    uint32_t late;
    uint32_t duplicate;
    uint32_t samples_lost; /* gaps in ImuSeq between delivered samples */
};

struct gi_imu_attitude {
    uint8_t imu_seq;
    bool valid; /* RollPitchValid and both values real */
    bool converging;
    int16_t roll_cdeg;
    int16_t pitch_cdeg;
    bool unc_valid;
    uint16_t unc_cdeg;
};

struct gi_imu_anchor {
    uint8_t imu_seq;
    uint8_t clock_epoch;
    uint32_t sample_time_us;
    uint16_t period_us; /* GI_U16_INVALID = unknown */
};

/* A complete TimeSync + TimeSyncFollowUp pair. PROVISIONAL layout (TCAN-47). */
struct gi_sync_pair {
    uint8_t sync_seq;
    uint8_t clock_epoch;
    uint8_t state; /* 0 NoTime, 1 Locked, 2 Holdover, 3 HoldoverExpired */
    bool pps_valid;
    bool time_valid;
    uint16_t uncertainty_us; /* 10 us steps already applied */
    bool uncertainty_valid;
    uint32_t unix_sec;
    uint32_t sync_tx_us;
    uint32_t pps_capture_us; /* valid only when pps_valid */
    uint32_t sync_rx_us;     /* receiver's own clock when the TimeSync frame arrived (TCAN-47); 0 when the caller gave none */
};

enum gi_sync_status {
    GI_SYNC_NEVER = 0, /* no pair received since start or since the epoch tag changed */
    GI_SYNC_OK,
    GI_SYNC_LOST, /* no complete pair for GI_SYNC_LOST_MS: treat the time model as holdover */
};

struct gi_sync_rx {
    bool have_sync;
    struct gi_sync_pair pending; /* the TimeSync half, waiting for its follow-up */
    bool epoch_known;
    uint8_t epoch; /* clock_epoch of the last sync frame seen */
    bool have_pair;
    struct gi_sync_pair last;
    uint32_t last_pair_ms; /* receiver's own clock */
    uint32_t pairs;
    uint32_t unpaired;      /* a sync or follow-up replaced or ignored without its partner */
    uint32_t epoch_changes; /* clock_epoch changed: the offset model must restart */
};

/*******************************************************
 * Public Function Prototypes
 *******************************************************/

/* GNSS. pack writes 5 frames in ID order (the order a producer queues them); invalid fields are forced to their sentinels. */
void gi_gnss_pack(const struct gi_gnss_epoch *e, tcan_frame_t out[GI_GNSS_FRAMES]);
void gi_gnss_asm_init(struct gi_gnss_asm *a);
enum gi_feed_result gi_gnss_asm_feed(struct gi_gnss_asm *a, const tcan_frame_t *f, struct gi_gnss_epoch *out);

/* IMU. pack writes accel then gyro. */
void gi_imu_pack(const struct gi_imu_sample *s, tcan_frame_t out[2]);
void gi_imu_asm_init(struct gi_imu_asm *a);
enum gi_feed_result gi_imu_asm_feed(struct gi_imu_asm *a, const tcan_frame_t *f, struct gi_imu_sample *out);
void gi_imu_attitude_pack(const struct gi_imu_attitude *s, tcan_frame_t *out);
bool gi_imu_attitude_unpack(const tcan_frame_t *f, struct gi_imu_attitude *out);
void gi_imu_anchor_pack(const struct gi_imu_anchor *s, tcan_frame_t *out);
bool gi_imu_anchor_unpack(const tcan_frame_t *f, struct gi_imu_anchor *out);

/* Producer-clock time of sample seq from an anchor. False if the period is unknown or seq is more than GI_IMU_ANCHOR_MAX_DIFF away. */
bool gi_imu_sample_time_us(const struct gi_imu_anchor *a, uint8_t seq, uint32_t *time_us);

/* Time. Signed difference a - b of two 32-bit microsecond stamps, correct across the 2^32 wrap while |a - b| < 2^31 (35.8 min). */
int32_t gi_us_diff(uint32_t a, uint32_t b);
/* Extends a 32-bit stamp to 64 bits given the previous 64-bit value (monotonic input assumed within 35.8 min). */
uint64_t gi_us_unwrap(uint64_t prev, uint32_t now32);

void gi_sync_pack(const struct gi_sync_pair *p, tcan_frame_t *sync, tcan_frame_t *follow_up);
void gi_sync_rx_init(struct gi_sync_rx *r);
/* Feeds a TimeSync or TimeSyncFollowUp frame. Returns true when a pair was completed (copied to *out if out != NULL). */
bool gi_sync_rx_feed(struct gi_sync_rx *r, const tcan_frame_t *f, uint32_t now_ms, struct gi_sync_pair *out);
/* Same, and also keeps the arrival time of the TimeSync frame in microseconds (pair->sync_rx_us), which the offset estimator needs. */
bool gi_sync_rx_feed_us(struct gi_sync_rx *r, const tcan_frame_t *f, uint32_t now_ms, uint32_t rx_us, struct gi_sync_pair *out);
enum gi_sync_status gi_sync_rx_status(const struct gi_sync_rx *r, uint32_t now_ms);

/* Versions and counters. A receiver of schema 1.x accepts any 1.y: a minor step only uses reserved bits. */
bool gi_schema_compatible(uint8_t major, uint8_t minor);
uint16_t gi_counter_delta16(uint16_t now, uint16_t before);
uint8_t gi_counter_delta8(uint8_t now, uint8_t before);


/*******************************************************
 * TCAN-47 time model (docs/journal/2026-12-17-tcan47-time-sync.md). Pure logic, integer maths, no hardware.
 * Every default below is an UNVERIFIED design allowance, to be replaced by bench numbers.
 *******************************************************/

/* Time-sync state, the SyncState values of 0x500. */
enum gi_ts_state {
    GI_TS_NO_TIME = 0,
    GI_TS_LOCKED = 1,
    GI_TS_HOLDOVER = 2,
    GI_TS_EXPIRED = 3,
};

/* ---- Offset and drift estimator: maps a local 32-bit microsecond clock x to a reference y (alpha-beta filter, outlier gate) ---- */
#define GI_CLK_STEP_AFTER 3u   /* mutually consistent outliers in a row that are accepted as a step of the reference */
/* The gains scale with the time since the last observation: offset gain = min(dx, offset_tau) / offset_tau, skew gain = min(dx, skew_tau) / skew_tau.
 * At the 1 s default spacing that is 1/4 and 1/8; after a gap of 4 s (offset) and 8 s (skew) or more an observation is taken in full,
 * because the old model has lost its authority (holdover) and a long baseline measures the skew well. */
#define GI_CLK_OFFSET_TAU_US 4000000u
#define GI_CLK_SKEW_TAU_US 8000000u

struct gi_clk_params {
    uint32_t floor_us;       /* uncertainty floor: capture resolution and latency spread, a design allowance */
    uint32_t reject_us;      /* base half-width of the outlier gate */
    uint32_t max_ppm;        /* assumed worst relative frequency error before any skew is learned */
    uint32_t skew_unc_ppm;   /* assumed skew uncertainty once learned, used to grow the uncertainty with age */
    uint32_t offset_tau_us;  /* 0 = GI_CLK_OFFSET_TAU_US. Use about 4 observation periods */
    uint32_t skew_tau_us;    /* 0 = GI_CLK_SKEW_TAU_US. Use about 8 observation periods */
};

enum gi_clk_result {
    GI_CLK_INIT = 0,  /* first observation of a (re)started model */
    GI_CLK_ACCEPTED,
    GI_CLK_STEP,      /* GI_CLK_STEP_AFTER consistent outliers: the reference moved, model re-anchored */
    GI_CLK_OUTLIER,   /* rejected, model unchanged */
    GI_CLK_ORDER,     /* x not after the last accepted x: duplicate or reordered, ignored */
};

struct gi_clk_est {
    struct gi_clk_params p;
    bool init;
    uint32_t x0;      /* local clock at the anchor */
    uint64_t y0;      /* reference at the anchor */
    int32_t skew_ppb; /* (dy - dx) / dx in parts per billion: y = y0 + dx + dx * skew */
    uint8_t n;        /* accepted observations since (re)start, saturating */
    int64_t sigma_us; /* EWMA (1/8) of |residual| */
    uint8_t outliers; /* consecutive outliers */
    uint32_t out_x;
    uint64_t out_y;
    uint32_t accepted, rejected, steps;
};

void gi_clk_est_init(struct gi_clk_est *e, const struct gi_clk_params *p);
void gi_clk_est_reset(struct gi_clk_est *e); /* forget the model, keep parameters and counters */
enum gi_clk_result gi_clk_est_observe(struct gi_clk_est *e, uint32_t x32, uint64_t y, int64_t *resid_us);
/* y at local x (valid within +-35.8 min of the anchor). False before the first observation. */
bool gi_clk_est_map(const struct gi_clk_est *e, uint32_t x32, uint64_t *y);
/* Uncertainty of the mapping at local x_now: floor + 2 * sigma + age * ppm (rounded up). UINT32_MAX before the first observation. */
uint32_t gi_clk_est_unc_us(const struct gi_clk_est *e, uint32_t x_now32);
uint32_t gi_clk_est_age_us(const struct gi_clk_est *e, uint32_t x_now32);

/* ---- GNSS side: PPS edge and UTC second association, holdover state machine (DataLogger) ---- */
#define GI_US_PER_S 1000000u

/* UBX-TIM-TP payload (16 bytes), UBX-21022436 section 3.18.2. */
struct gi_tim_tp {
    uint32_t tow_ms;
    uint32_t tow_sub_ms; /* 2^-32 ms */
    int32_t qerr_ps;
    uint16_t week;
    bool utc_base;       /* flags bit 0: time base is UTC */
    bool utc_available;
    bool qerr_invalid;
    bool not_locked;     /* TpNotLocked: week and tow may be invalid */
};
bool gi_ubx_tim_tp_parse(const uint8_t *payload, uint32_t len, struct gi_tim_tp *out);
/* Unix second of the pulse the message announces (the NEXT pulse). leap_s is used only for a GNSS (not UTC) time base. */
bool gi_tim_tp_unix_sec(const struct gi_tim_tp *t, int32_t leap_s, uint32_t *unix_sec);

struct gi_tb_params {
    struct gi_clk_params clk;
    uint32_t loss_us;        /* no accepted edge for this long: Locked becomes Holdover (default 2.5 s = two missed pulses) */
    uint32_t expire_unc_us;  /* Holdover becomes Expired above this uncertainty (default 10 ms) */
    uint32_t expire_age_us;  /* ... or after this long (default 30 min, under the 35.8 min limit of the 32-bit clock) */
    uint32_t tp_max_age_us;  /* a time message older than this at the edge is stale (default 1.01 s) */
    uint32_t guard_us;       /* a time message within this of an edge (either side) is ambiguous and dropped (default 5 ms, UNVERIFIED: bench) */
    uint32_t min_edge_gap_us;/* closer edges are glitches (default 0.5 s) */
    uint8_t lock_after;      /* accepted edges in a row before Locked (default 2: the second validates the label of the first) */
    int8_t qerr_sign;        /* +1 or -1: sign of the qErr correction; 0 = not applied. UNVERIFIED convention, set from the bench */
};
void gi_tb_params_default(struct gi_tb_params *p);

enum gi_edge_result {
    GI_EDGE_LABELLED = 0, /* matched to a UTC second by a time message, and accepted */
    GI_EDGE_EXTRAPOLATED, /* no message: second taken from the model (only while Locked), accepted */
    GI_EDGE_UNLABELLED,   /* no message and no usable model: ignored */
    GI_EDGE_INCONSISTENT, /* label disagrees with the model (a wrong second, or a clock problem): rejected */
    GI_EDGE_STEP,         /* accepted as a step after repeated inconsistent labels */
    GI_EDGE_GLITCH,       /* closer than min_edge_gap to the previous edge */
};

struct gi_tb {
    struct gi_tb_params p;
    struct gi_clk_est est; /* x = local us, y = UTC us since 1970 */
    enum gi_ts_state state;
    uint8_t clock_epoch;
    bool locked_once;
    uint8_t streak;
    bool have_edge;
    uint32_t last_edge_us;
    uint32_t last_ok_us;
    uint32_t last_edge_unix;
    bool have_ok;
    bool tp_pending;
    uint32_t tp_unix, tp_arrival_us;
    int32_t tp_corr_us;
    bool reacq_first; /* the next accepted edge is the first after a holdover */
    uint32_t last_reacq_err_us; /* residual at the first accepted edge after a holdover: the real holdover error */
    uint32_t edges, glitches, labelled, extrapolated, unlabelled, inconsistent, tp_stale, tp_guarded, tp_replaced, steps, reacquisitions;
};

struct gi_tb_status {
    enum gi_ts_state state;
    bool time_valid;      /* Locked or Holdover */
    bool pps_valid;       /* Locked: the last edge is tied to UTC */
    uint32_t unc_us;      /* UINT32_MAX when no time */
    uint8_t holdover_age_s; /* 0 locked, seconds since the last accepted edge (254 max), 255 never locked */
    uint8_t jitter_us;    /* EWMA |residual|, 254 max */
    int32_t skew_ppb;
};

void gi_tb_init(struct gi_tb *tb, const struct gi_tb_params *p, uint8_t clock_epoch);
/* A TIM-TP (or equivalent) arrived: it announces unix_sec for the NEXT pulse. qerr_ps is applied per params.qerr_sign. */
void gi_tb_on_time_msg(struct gi_tb *tb, uint32_t now_us, uint32_t unix_sec, int32_t qerr_ps, bool qerr_valid);
enum gi_edge_result gi_tb_on_edge(struct gi_tb *tb, uint32_t capture_us);
void gi_tb_status(struct gi_tb *tb, uint32_t now_us, struct gi_tb_status *out);
/* Local clock to UTC (unix second + microseconds in it). False when there is no valid time (NoTime or Expired). */
bool gi_tb_utc(struct gi_tb *tb, uint32_t local_us, uint32_t *unix_sec, uint32_t *us_in_sec);
/* Fills the 0x500/0x501 content for a frame whose transmit time is sync_tx_us. */
void gi_tb_fill_pair(struct gi_tb *tb, uint32_t sync_tx_us, uint8_t sync_seq, struct gi_sync_pair *out);

/* ---- Receiver side: network time from the 0x500/0x501 pairs ---- */
struct gi_net_params {
    struct gi_clk_params clk;
    uint32_t frame_delay_us; /* start of frame to the instant THIS node stamps it. Per node: 240 for a software stamp at end of frame (mid of 216..264 us),
                                2 for a FlexCAN hardware stamp (taken at the start of the ID field, one bit after the start of frame), see the journal */
    uint32_t lost_us;        /* no accepted pair for this long: Holdover (default GI_SYNC_LOST_MS) */
    uint32_t expire_unc_us;
    uint32_t expire_age_us;
    uint8_t lock_after;      /* default 2 */
};
void gi_net_params_default(struct gi_net_params *p);

enum gi_net_result {
    GI_NET_NONE = 0,   /* frame stored or ignored, no pair completed */
    GI_NET_USED,       /* pair accepted into the estimator */
    GI_NET_DUPLICATE,  /* same SyncSeq as the last used pair */
    GI_NET_REORDERED,  /* older SyncSeq than the last used pair */
    GI_NET_OUTLIER,
    GI_NET_STEP,
    GI_NET_EPOCH_RESET /* the producer's ClockEpoch changed: model dropped, this pair starts a new one */
};

struct gi_net_clk {
    struct gi_net_params p;
    struct gi_clk_est est; /* x = receiver local us (at the frame's start), y = producer clock us, extended to 64 bits */
    struct gi_sync_rx rx;
    bool have_seq, epoch_known, locked_once;
    uint8_t last_seq, epoch, streak;
    uint64_t y_ext;
    uint32_t last_ok_x;
    bool have_pps;
    uint64_t pps_y;       /* producer clock at the last PPS capture, extended */
    uint32_t pps_unix;
    uint32_t pps_unc_us;
    uint32_t used, duplicates, reordered, missed, outliers, steps, epoch_resets;
};
void gi_net_init(struct gi_net_clk *n, const struct gi_net_params *p);
/* Feed every 0x500 / 0x501 frame with the receiver's clock at its arrival (microseconds, 32 bit). */
enum gi_net_result gi_net_feed(struct gi_net_clk *n, const tcan_frame_t *f, uint32_t rx_us);
enum gi_ts_state gi_net_state(const struct gi_net_clk *n, uint32_t local_now_us);
/* Receiver local time to the producer's clock (extended 64 bit). False before the first pair. */
bool gi_net_to_producer(const struct gi_net_clk *n, uint32_t local_us, uint64_t *producer_us);
uint32_t gi_net_unc_us(const struct gi_net_clk *n, uint32_t local_now_us);
/* Receiver local time to UTC microseconds, through the last PPS-tied pair. unc_us includes the producer's own uncertainty. */
bool gi_net_to_utc(const struct gi_net_clk *n, uint32_t local_us, uint64_t *utc_us, uint32_t *unc_us);

/* ---- IMU FIFO timestamps (ICM-42688-P DS-000347 section 6.1 and 12.7) ---- */
struct gi_fifo_ts {
    bool have;
    uint16_t last_raw;
    uint64_t ext;       /* unwrapped raw counts since the first packet */
    uint32_t expected;  /* raw counts per sample, e.g. 1000 (1 us units, 1 kHz) or 938 (no CLKIN, 1 kHz) */
    uint32_t packets, lost, odd;
};
void gi_fifo_ts_init(struct gi_fifo_ts *s, uint32_t expected_delta);
void gi_fifo_ts_reset(struct gi_fifo_ts *s); /* after a FIFO overflow or an ODR change: the wrap count is unknown */
/* Feed the 16-bit timestamp of the next packet. *lost = samples missing before it (delta of 2x expected = 1 lost). Returns the unwrapped raw count. */
uint64_t gi_fifo_ts_step(struct gi_fifo_ts *s, uint16_t raw, uint32_t *lost);
/* Raw counts to sensor microseconds: raw * num / den (32/30 when the sensor runs without CLKIN and with 1 us resolution, datasheet 12.7). */
uint64_t gi_fifo_ts_to_us(uint64_t raw, uint32_t num, uint32_t den);

/*
 * The GNSS speed for a display that wants it as an extra, clearly labelled source. Returns false (and writes
 * nothing) unless the epoch has a 3D or 2D fix and a valid speed. It does NOT feed Dash_Engine.Speed (VSS).
 */
bool gi_supplemental_gnss_speed(const struct gi_gnss_epoch *e, uint16_t *kmh_x100);

#endif /* TRACKCAN_GPSIMU_H */

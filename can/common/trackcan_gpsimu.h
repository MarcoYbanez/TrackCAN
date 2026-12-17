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
enum gi_sync_status gi_sync_rx_status(const struct gi_sync_rx *r, uint32_t now_ms);

/* Versions and counters. A receiver of schema 1.x accepts any 1.y: a minor step only uses reserved bits. */
bool gi_schema_compatible(uint8_t major, uint8_t minor);
uint16_t gi_counter_delta16(uint16_t now, uint16_t before);
uint8_t gi_counter_delta8(uint8_t now, uint8_t before);

/*
 * The GNSS speed for a display that wants it as an extra, clearly labelled source. Returns false (and writes
 * nothing) unless the epoch has a 3D or 2D fix and a valid speed. It does NOT feed Dash_Engine.Speed (VSS).
 */
bool gi_supplemental_gnss_speed(const struct gi_gnss_epoch *e, uint16_t *kmh_x100);

#endif /* TRACKCAN_GPSIMU_H */

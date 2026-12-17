/*******************************************************
 * @file trackcan_imucal.h
 * @brief IMU calibration math (TCAN-48): apply a calibration, estimate the mount rotation and the stationary biases,
 * with a validity/quality result. Design and procedure: docs/journal/2026-12-17-tcan48-imu-calibration.md.
 *
 * Pure C: no hardware, no allocation, no storage (where the record lives is undecided, see the journal). Nothing in the
 * firmware calls this yet.
 *
 * Vehicle frame (PROVISIONAL until the owner confirms, docs/can-gpsimu-schema.md section 4): X forward, Y left, Z up,
 * right-handed. Accel is specific force in g (a level stationary car reads +1 g on Z). Gyro is deg/s, right-hand rule
 * (+Z = left turn). Sensor frame = the ICM-42688-P's own axes (DS-000347 fig. 16).
 *   vehicle = R * ((raw - bias) / scale)   for accel
 *   vehicle = R * (raw - bias)             for gyro
 *******************************************************/
#ifndef TRACKCAN_IMUCAL_H
#define TRACKCAN_IMUCAL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define IC_LAYOUT_VERSION 1u

/* Validity flags in imucal_t.flags. Each one is set only by the step that really measured the value. */
#define IC_F_TILT 0x01u /* rot maps sensor up to vehicle Z (roll and pitch of the mount) */
#define IC_F_YAW 0x02u /* rot also maps the sensor onto vehicle X/Y (yaw of the mount, from a forward event) */
#define IC_F_GYRO_BIAS 0x04u
#define IC_F_ACCEL_BIAS 0x08u /* needs the six-position method: one level window cannot separate offset from tilt */
#define IC_F_ACCEL_SCALE 0x10u
#define IC_F_LEVER 0x20u /* lever_m was entered by the owner */
#define IC_F_TEMP 0x40u /* temp_c is the mean temperature of the calibration window */

/* One calibration record: 30 words, no padding, so the CRC covers every byte but the CRC. Fields are in the host's byte
 * order (little endian on the Teensy and on the dev machines). */
typedef struct {
    uint32_t layout; /* IC_LAYOUT_VERSION: how to read this struct */
    uint32_t cal_version; /* 1..255, 0 = none. This is CalVersion in 0x5E0 (uint8 on the wire). Bumped on every new calibration */
    uint32_t mount_id; /* 0..255, 0 = unknown. MountId in 0x5E0: which physical mounting position */
    uint32_t unix_sec; /* when it was made, 0 = unknown (no RTC) */
    uint32_t flags; /* IC_F_* */
    float temp_c; /* meaningful only with IC_F_TEMP */
    float rot[9]; /* row-major, sensor -> vehicle */
    float accel_bias_g[3]; /* sensor axes */
    float accel_scale[3]; /* sensor axes, 1.0 = nominal */
    float gyro_bias_dps[3]; /* sensor axes */
    float lever_m[3]; /* antenna phase centre minus IMU, in the VEHICLE frame (x fwd, y left, z up), metres */
    float tilt_sigma_deg; /* 1-sigma of the mount roll/pitch, noise only (systematics: journal) */
    float yaw_sigma_deg; /* 1-sigma of the mount yaw, noise only */
    uint32_t crc; /* CRC-32 (IEEE) of all bytes before this field */
} imucal_t;
_Static_assert(sizeof(imucal_t) == 120u, "imucal_t must have no padding");

typedef enum {
    IC_OK = 0,
    IC_ERR_TOO_SHORT, /* window not full, or shorter than min_samples */
    IC_ERR_MOVING, /* per-axis standard deviation too high: the car moves or vibrates */
    IC_ERR_DRIFT, /* the two halves of the window disagree more than noise allows (slow motion, warm-up) */
    IC_ERR_GRAVITY, /* |accel| is not 1 g within tolerance (scale/offset error, or not stationary) */
    IC_ERR_GYRO_OFFSET, /* gyro mean too large to be a zero-rate offset: the car is turning */
    IC_ERR_EVENT_WEAK, /* forward event: horizontal acceleration too small to give a direction */
    IC_ERR_EVENT_TURNING, /* forward event: yaw rate too high, not a straight line */
    IC_ERR_EVENT_VERTICAL, /* forward event: vertical part too big, not a horizontal push */
    IC_ERR_SIX /* six-position: a scale, offset or orientation outside the allowed range */
} ic_status_t;

typedef struct {
    uint32_t min_samples; /* level window: 200 */
    float max_acc_std_g; /* 0.02 */
    float max_gyro_std_dps; /* 0.5 */
    float drift_k; /* halves test: reject beyond k x the white-noise sigma of the difference: 5 */
    float drift_floor_acc_g; /* 0.001 */
    float drift_floor_gyro_dps; /* 0.02 */
    float g_tol; /* | |a| - 1 | limit, g: 0.05 */
    float max_gyro_mean_dps; /* 1.0 */
    uint32_t min_event_samples; /* 50 */
    float min_event_g; /* horizontal acceleration needed for a direction: 0.15 */
    float max_event_turn_dps; /* 3.0 */
    float max_event_vert_ratio; /* |vertical| / horizontal: 0.5 */
    float six_scale_tol; /* 0.02 */
    float six_bias_max_g; /* 0.05 */
    float six_offaxis_g; /* 0.1 */
} ic_params_t;

/* Running mean/variance of 7 channels (ax ay az gx gy gz temp), Welford. */
typedef struct {
    uint32_t n;
    float mean[7];
    float m2[7];
} ic_stats_t;

/* A level window: the first n_target/2 samples go to half[0], the rest to half[1] (for the drift test). */
typedef struct {
    uint32_t n_target;
    ic_stats_t half[2];
} ic_win_t;

typedef struct {
    ic_status_t st;
    uint32_t n;
    float acc_mean[3], acc_std[3]; /* g, sensor axes */
    float gyro_mean[3], gyro_std[3]; /* dps, sensor axes */
    float temp_c;
    float g_mag; /* |acc_mean| */
    float tilt_sigma_deg;
    float rot[9]; /* tilt-only rotation: maps sensor up to vehicle Z, yaw is arbitrary (minimal rotation) */
} ic_level_t;

typedef struct {
    ic_status_t st;
    float yaw_deg; /* angle of the forward direction in the tilt-corrected frame (degrees from its +X, CCW) */
    float horiz_g; /* mean horizontal acceleration magnitude of the event */
    float yaw_sigma_deg;
} ic_fwd_t;

void ic_params_default(ic_params_t *p);
void ic_cal_identity(imucal_t *c);

/* Apply: returns true when the calibration is complete and valid (ic_applied), the CalApplied flag. The maths runs anyway. */
bool ic_apply(const imucal_t *c, const float acc_g[3], const float gyro_dps[3], float out_acc[3], float out_gyro[3]);
bool ic_applied(const imucal_t *c);
bool ic_rot_ok(const float r[9]);

uint32_t ic_crc32(const void *buf, size_t len);
void ic_seal(imucal_t *c);
bool ic_crc_ok(const imucal_t *c);

void ic_stats_add(ic_stats_t *s, const float acc_g[3], const float gyro_dps[3], float temp_c);
void ic_win_init(ic_win_t *w, uint32_t n_target);
void ic_win_add(ic_win_t *w, const float acc_g[3], const float gyro_dps[3], float temp_c);

/* Stationary estimate: motion rejection, gravity check, gyro bias, tilt of the mount. Fills the statistics when n >= 2. */
void ic_level_estimate(const ic_win_t *w, const ic_params_t *p, ic_level_t *out);
/* Average two level estimates taken with the car turned 180 degrees on the same spot: a sloping floor flips sign in the vehicle
 * frame and cancels in the mean, the sensor offset does not. Both inputs must be IC_OK, else the output status is IC_ERR_TOO_SHORT. */
void ic_level_combine(const ic_level_t *a, const ic_level_t *b, ic_level_t *out);
/* Yaw of the mount from a straight forward acceleration (sign +1) or braking (sign -1) event, relative to a level estimate
 * of the same session. `ev` holds the samples of the event only. */
void ic_fwd_estimate(const ic_stats_t *ev, const ic_level_t *lv, int sign, const ic_params_t *p, ic_fwd_t *out);

/* Record building. All fail (return false) when the input status is not IC_OK, leaving the record untouched. */
bool ic_cal_from_level(imucal_t *c, const ic_level_t *lv, uint32_t cal_version, uint32_t mount_id, uint32_t unix_sec);
bool ic_cal_add_yaw(imucal_t *c, const ic_fwd_t *f);
/* Six positions, p[2i] = axis i pointing up (reads +1 g), p[2i+1] = axis i pointing down; means in g. */
ic_status_t ic_six_position(const float p[6][3], float bias_g[3], float scale[3], const ic_params_t *prm);

/* Static roll/pitch in degrees from a vehicle-frame accel mean (g): roll + = right side down, pitch + = nose up.
 * Valid only while the car is stationary. */
void ic_roll_pitch_deg(const float acc_v[3], float *roll, float *pitch);

/* Datasheet temperature bounds (DS-000347 tables 1 and 2) on how far a bias can move from the calibration temperature. */
float ic_gyro_bias_tempco_bound_dps(float cal_temp_c, float now_temp_c);
float ic_accel_bias_tempco_bound_g(float cal_temp_c, float now_temp_c);

#endif

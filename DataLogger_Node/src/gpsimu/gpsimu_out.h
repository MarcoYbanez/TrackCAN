/*******************************************************
 * @file gpsimu_out.h
 * @brief Output side of the DataLogger GPS/IMU layer (TCAN-49): turns what the sensor rings hold into (a) TCAN-51 log records for the SD thread and
 *        (b) GPS/IMU CAN frames for the CAN thread. Portable C, no Zephyr, host tested. NOTHING HERE HAS RUN ON HARDWARE.
 *
 * Threads: ONE thread (the sensor thread) calls every go_* function except the three go_sync_* ones marked "any thread"; the SD thread only pops
 * `recs`, the CAN thread only pops `can`. Both are SPSC rings that drop and count when full, so a stalled card costs counted records and never a
 * sensor read, and a missing card or bus never touches the other side.
 *
 * What it makes:
 *   raw IMU records (0x02, high-res only)   one accelerometer word + one gyroscope word paired by their FIFO time, 833 Hz
 *   processed IMU (0x03, CAN 0x520/0x521)   the mean of 8 raw pairs = 104.17 Hz, scaled to schema units; anchor 0x523 every 10th sample
 *   GNSS epoch (0x01, CAN 0x510-0x514)      one record, five frames (all or none)
 *   time (0x04) and health (0x07) records, CAN 0x5E0/0x5E1, once a second; markers (0x05) for every gap this layer knows of
 *   time sync CAN 0x500 + 0x501 follow-up, triggered by the PPS edge
 * NOT made (specified only): roll and pitch 0x522 (no attitude estimator exists), calibration (TCAN-48: CalApplied is 0, axes are the SENSOR axes).
 *******************************************************/
#ifndef GPSIMU_OUT_H
#define GPSIMU_OUT_H

#include <stdbool.h>
#include <stdint.h>

#include "imu_ism330.h"
#include "logger_records.h"
#include "spsc_ring.h"
#include "trackcan_gpsimu.h"

#define GO_RAW_PER_PROC 8u          /* 833.33 Hz / 8 = 104.17 Hz, period 9 600 us [derived] */
#define GO_ANCHOR_EVERY 10u         /* ImuTime (0x523) every 10th processed sample: about 10.4 Hz, schema 4 */
#define GO_DAILY_PROC_MS 100u       /* daily log: a processed IMU record at most every 100 ms (the owner's 10 Hz) */
#define GO_DAILY_GNSS_MS 1000u      /* daily log: a GNSS record at most every 1000 ms, timed on the record's own t_ms (the checker measures that), never counted */
/* The gyro needs up to 70 ms to settle after power-up (ISM_GYRO_STARTUP_MS, AN5398 p.93): 70 ms x 833 Hz = 58.3, so 59 samples are flagged. [derived] */
#define GO_GYRO_SETTLE_SAMPLES ((ISM_GYRO_STARTUP_MS * 833u + 999u) / 1000u)
/* Provisional placement of a FIFO sample on the producer clock (see go_place): the poll that read a timestamp word happened between 0 and one poll
 * period after the word was written, so half a poll period is taken off. [unverified allowance] */
#define GO_PLACE_LAG_US 2500u
#define GO_PLACE_OBS_EVERY_US 100000u /* one placement observation per 100 ms (the journal: "about 10 Hz") */
#define GO_SYNC_FRAME_DELAY_US 240u   /* start of frame to the end of a DLC 8 frame, mid of 216..264 us (TCAN-47 journal) [derived] */
#define GO_SYNC_TIMEOUT_US 500000u    /* no transmit stamp this long after 0x500 was queued: the pair is given up */
#define GO_SYNC_MIN_GAP_US 500000u    /* closer PPS edges do not start a second pair */
#define GO_SYNC_FALLBACK_US 1100000u  /* no PPS for this long: send a pair anyway (no lock, PpsValid 0) */

enum go_mode { GO_LOG_OFF = 0, GO_LOG_DAILY, GO_LOG_HIGHRES };
enum { GO_SRC_GNSS = LR_SRC_GNSS, GO_SRC_RAW = LR_SRC_IMU_RAW, GO_SRC_PROC = LR_SRC_IMU_PROC, GO_SRC_OTHER = LR_SRC_LOGGER, GO_SRC_N = 4 };

/* One log record on its way to the SD thread. t_ms is the uptime when it was made (the CAN lines' clock), the SD thread merges by it. */
struct go_rec {
	uint32_t t_ms;
	uint8_t type, len;
	uint8_t payload[LR_PAYLOAD_MAX];
};

struct go_cfg {
	uint8_t accel_fs_g;    /* the ONE range setting: the same values as struct imu_config, the driver's registers and the log's calibration record */
	uint16_t gyro_fs_dps;
	uint8_t gnss_rate_hz;  /* configured navigation rate: a daily log keeps every gnss_rate_hz-th epoch (1 Hz) */
};

struct go_stats {
	uint32_t raw_pairs, proc_samples, proc_discarded, unpaired_words, untimed_pairs, epochs;
	uint32_t rec_dropped[GO_SRC_N]; /* records the SD ring could not take, per source */
	uint32_t can_frames_dropped;    /* frames the CAN ring could not take (whole groups, never a part) */
	uint32_t sync_started, sync_followed, sync_given_up;
	uint32_t place_obs, place_outliers;
};

/* Inputs of the 1 Hz health record and of 0x5E0/0x5E1; the glue fills it from its counters. */
struct go_health_in {
	uint8_t gnss_state, imu_state;
	bool reset_recent, cal_valid, gnss_stale, imu_stale;
	uint16_t imu_dropped;
	uint8_t fifo_overflow, queue_overflow, gnss_comm_err, imu_comm_err, can_tx_dropped, reset_count;
};

struct go_sync {
	bool awaiting;      /* 0x500 queued, its transmit stamp not here yet */
	bool have_stamp;
	uint32_t stamp_us;  /* producer clock when the controller reported the 0x500 as sent */
	uint32_t queued_us;
	struct gi_sync_pair pair;
	uint8_t seq;
	uint32_t edges_seen, last_start_us;
	bool started_once;
};

struct go {
	struct go_cfg cfg;
	struct spsc_ring *recs, *can;
	uint8_t clock_epoch;
	int8_t freq_fine;
	enum go_mode mode;

	struct gi_clk_est est; /* placement: x = sensor microseconds, y = producer clock */
	bool pl_fed;
	uint32_t pl_last_read;
	uint64_t pl_host;

	bool have_pend; /* one FIFO word waiting for its partner (accelerometer or gyroscope) */
	struct imu_item pend;
	bool after_overflow;
	uint16_t raw_seq;
	uint32_t settle_left;

	uint8_t acc_n;
	int32_t sum_a[3], sum_g[3];
	bool acc_sat_a, acc_sat_g, acc_settling;
	uint32_t acc_t_first, acc_t_last;
	uint8_t imu_seq, anchor_ctr;
	bool have_last_t;
	uint32_t last_t;
	bool proc_kept;
	uint32_t proc_kept_ms;

	struct lr_seq nav_seq;
	bool gnss_kept;
	uint32_t gnss_kept_ms;
	struct lr_drop drop[GO_SRC_N];
	struct go_stats st;
	struct go_sync sync;
};

void go_cfg_default(struct go_cfg *c);
void go_init(struct go *g, const struct go_cfg *cfg, struct spsc_ring *recs, struct spsc_ring *can, uint8_t clock_epoch);
void go_set_freq_fine(struct go *g, int8_t freq_fine);
void go_set_mode(struct go *g, enum go_mode mode);

/* Sensor thread. now_ms is the uptime (record stamp), now_us the producer clock. */
void go_on_imu_item(struct go *g, const struct imu_item *it, uint32_t now_ms);
void go_on_epoch(struct go *g, const struct gi_gnss_epoch *e, uint32_t now_ms, uint32_t now_us);
/* Once a second: the time and health records and 0x5E0/0x5E1. */
void go_on_second(struct go *g, struct gi_tb *tb, const struct go_health_in *h, uint32_t now_ms, uint32_t now_us);
/* The records every file starts with, after its own NOTE lines: header, calibration, time. Returns 3. continued = a rotated file. */
unsigned go_file_start(struct go *g, struct gi_tb *tb, bool daily, bool continued, uint32_t now_ms, uint32_t now_us, struct go_rec out[3]);

/* Time sync (0x500 / 0x501). go_sync_service: sensor thread, every pass; starts a pair on a new PPS edge (or after GO_SYNC_FALLBACK_US without one).
 * go_sync_tx_done and go_sync_followup: any thread, but the caller must serialise the three with one lock (they share g->sync). */
void go_sync_service(struct go *g, struct gi_tb *tb, uint32_t now_us);
void go_sync_tx_done(struct go *g, uint8_t seq, uint32_t stamp_us); /* seq: byte 0 of the 0x500 that was sent */
/* The 0x501 frame once the 0x500 was reported sent (true, *f filled), or gives the pair up after GO_SYNC_TIMEOUT_US. */
bool go_sync_followup(struct go *g, uint32_t now_us, tcan_frame_t *f);

/* Pure helpers, exposed for the tests. */
int16_t go_accel_mg(int32_t counts, uint8_t fs_g);          /* counts x ug/LSB / 1000, rounded half away from zero, clamped to the schema range */
int16_t go_gyro_dps_x10(int32_t counts, uint16_t fs_dps);   /* counts x (mdps/8 per LSB) / 800, same rounding */
uint8_t go_gnss_state(uint32_t uptime_ms, uint32_t frames, bool configured, bool have_epoch, uint32_t epoch_age_ms, bool pos_valid);
uint8_t go_imu_state(int imu_init_result, bool have_item, uint32_t item_age_ms);

#endif /* GPSIMU_OUT_H */

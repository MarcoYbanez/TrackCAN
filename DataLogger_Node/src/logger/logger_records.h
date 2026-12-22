/*******************************************************
 * @file logger_records.h
 * @brief Log records for locally acquired GNSS and IMU data (TCAN-51). Pure logic, no Zephyr, no file system, called by gpsimu_out.c and sd_logger.c in the gpsimu build (TCAN-49; compiled, never run on hardware).
 *        The format and the reasons are in docs/log-format-gpsimu.md.
 *
 * The existing log line is "t_ms,dir,id,dlc,data" with a CAN frame in data[8] and a 1 ms time stamp. GNSS epochs and IMU samples do not fit that, so
 * the same file also holds one more kind of line (the CSV header and every CAN line stay as they were):
 *     t_ms,REC,<type 3 hex digits>,<payload length in bytes, decimal>,<payload as hex, 2 digits per byte>
 *     123456,REC,003,30,0F0001...
 * t_ms is the logger's uptime when the line was written (the same clock as the CAN lines, so the stream stays in order). The time of the MEASUREMENT is
 * inside the payload (sample_us, the producer's own 32-bit microsecond clock, tagged with clock_epoch). Payloads are little-endian, in the units of
 * docs/can-gpsimu-schema.md, and an invalid value is its sentinel with its validity flag cleared (the schema's convention).
 *******************************************************/
#ifndef LOGGER_RECORDS_H
#define LOGGER_RECORDS_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "trackcan_gpsimu.h"

#define LR_FORMAT_VERSION 2u /* 1 = the CAN-only logs before TCAN-51 (no header record) */

/* Record types (the 3 hex digits of the line). */
enum lr_type {
	LR_HEADER = 0x00,
	LR_GNSS = 0x01,
	LR_IMU_RAW = 0x02,
	LR_IMU_PROC = 0x03,
	LR_TIME = 0x04,
	LR_MARK = 0x05,
	LR_CAL = 0x06,
	LR_HEALTH = 0x07,
};

/* Payload sizes in bytes. */
#define LR_LEN_HEADER 26u
#define LR_LEN_GNSS 38u
#define LR_LEN_IMU_RAW 22u
#define LR_LEN_IMU_PROC 30u
#define LR_LEN_TIME 22u
#define LR_LEN_MARK 14u
#define LR_LEN_CAL 30u
#define LR_LEN_HEALTH 16u
#define LR_PAYLOAD_MAX 38u
/* "4294967295,REC,001,38," + 2 hex digits per byte + newline + NUL */
#define LR_LINE_MAX (22u + 2u * LR_PAYLOAD_MAX + 2u)

/* Marker kinds. */
enum lr_mark_kind {
	LR_MARK_IMU_GAP = 1,		 /* count samples of source are missing, the first has sequence first_seq */
	LR_MARK_IMU_FIFO_OVERFLOW = 2, /* the sensor FIFO overflowed: samples lost, the FIFO time stamp wrap count restarts */
	LR_MARK_GNSS_MISSING = 3,	 /* count navigation epochs are missing (NavSeq jumped) */
	LR_MARK_GNSS_INCOMPLETE = 4, /* an epoch (first_seq) was only partly received and is NOT in the log as a record */
	LR_MARK_LOG_DROPPED = 5,	 /* the logger itself dropped count records (its queue was full) */
	LR_MARK_CLOCK_STEP = 6,		 /* clock_epoch changed: the time base restarted, sample times before and after are not comparable */
	LR_MARK_SENSOR_STATE = 7,	 /* a sensor changed state; first_seq = new GnssState | ImuState << 8 */
};
enum lr_mark_source { LR_SRC_GNSS = 0, LR_SRC_IMU_RAW = 1, LR_SRC_IMU_PROC = 2, LR_SRC_LOGGER = 3 };

/* The IMU in the header (TCAN-51 after the owner's change of 2026-12-19: SparkFun ISM330DHCX, ST). */
enum lr_imu_model { LR_IMU_NONE = 0, LR_IMU_ISM330DHCX = 1 };

/* Calibration quality at key-on: the same four levels and numbers as ic_quality_t of the IMU calibration (TCAN-48, trackcan_imucal.h). */
enum lr_cal_quality { LR_Q_NONE = 0, LR_Q_STORED = 1, LR_Q_REZERO_IMU = 2, LR_Q_REZERO_SPEED = 3 };

/* The ranges the log accepts. The CAN schema carries gyro to +-3276.7 deg/s, so the ISM330DHCX's +-4000 deg/s range is NOT allowed (+-2000 or lower only);
 * accel +-2, 4, 8 and 16 g (the schema reaches +-32.767 g). Sensitivities are the datasheet's (DS13012 table 2, as quoted in the TCAN-48 journal):
 * accel 61, 122, 244, 488 ug/LSB; gyro 4.375, 8.75, 17.5, 35, 70 mdps/LSB, returned here in units of 0.125 mdps (35, 70, 140, 280, 560). 0 = not allowed. */
bool lr_range_ok(uint8_t accel_fs_g, uint16_t gyro_fs_dps);
uint16_t lr_accel_ug_per_lsb(uint8_t accel_fs_g);
uint16_t lr_gyro_mdps8_per_lsb(uint16_t gyro_fs_dps);

/* ---- decoded forms (what the encoders take and the decoders give) ---- */
struct lr_header {
	uint8_t format_version, schema_major, schema_minor, clock_epoch;
	uint8_t sync_state; /* 0 NoTime, 1 Locked, 2 Holdover, 3 Expired */
	bool pps_valid, time_valid;
	uint8_t time_unc_10us; /* 255 unknown */
	uint8_t cal_version, mount_id;
	bool raw_imu_logged, thinned_daily, continued;
	uint32_t write_us; /* producer clock when the header was written */
	uint32_t unix_sec; /* UTC second that contains write_us, 0xFFFFFFFF unknown */
	uint32_t us_in_sec; /* 0xFFFFFFFF unknown */
	uint16_t imu_odr_hz; /* nominal raw rate: 833 or 1667 (the ISM330DHCX has no 1 kHz), 0 = no IMU */
	uint8_t gnss_rate_hz;
	uint8_t imu_proc_rate_hz;
	uint8_t imu_model; /* lr_imu_model */
};

/* One raw sample = one accelerometer word and one gyroscope word of the FIFO paired by their count since the last timestamp word (ST: 16-bit counts at the
 * selected range, the scale is in the calibration record). */
struct lr_imu_raw {
	uint16_t raw_seq; /* counts samples, wraps at 65536 */
	uint8_t clock_epoch;
	bool saturated, overflow_before; /* overflow_before: the FIFO overflowed before this sample (words lost, the timestamp counting restarts) */
	bool untimed; /* no timestamp word had been seen: sample_us is NOT valid (written 0) */
	bool gyro_settling; /* the sensor flagged its gyro as still settling after a power or mode change */
	uint32_t sample_us; /* measurement time on the producer clock from the TCAN-47 decoder (gi_st_fifo_word, gi_st_mticks_to_us, then gi_clk_est), NOT read or write time */
	int16_t accel[3], gyro[3], temp; /* sensor counts */
};

struct lr_imu_proc {
	struct gi_imu_sample s;
	struct gi_imu_attitude att;
	uint8_t clock_epoch, cal_version;
	uint32_t sample_us;
	uint16_t period_us; /* GI_U16_INVALID unknown */
};

struct lr_time {
	uint8_t clock_epoch;
	uint8_t sync_state;
	bool pps_valid, time_valid;
	uint8_t time_unc_10us, holdover_age_s, pps_jitter_us, sync_seq;
	uint32_t pps_capture_us; /* producer clock at the PPS edge */
	uint32_t unix_sec;		 /* the UTC second that edge stamps, 0xFFFFFFFF none */
	uint32_t write_us;		 /* producer clock when this line was made: ties the line's t_ms to the producer clock */
	int32_t skew_ppb;		 /* INT32_MIN unknown. UTC = unix_sec + (x - pps_capture_us) * (1 + skew_ppb * 1e-9) */
};

struct lr_mark {
	uint8_t kind, source, clock_epoch;
	uint16_t first_seq;
	uint32_t count;
	uint32_t at_us; /* producer clock at the detection (or at the first lost sample when known) */
};

struct lr_cal {
	uint8_t cal_version, mount_id;
	bool cal_valid, cal_applied;
	uint8_t quality;	  /* lr_cal_quality: NONE, STORED, REZERO_IMU, REZERO_SPEED (TCAN-48 automatic gyro re-zero at key-on) */
	bool rezero_pending;  /* the key-on window is still collecting: quality is still the earlier one */
	uint8_t accel_fs_g;	  /* 2, 4, 8 or 16 */
	uint16_t gyro_fs_dps; /* 125, 250, 500, 1000 or 2000. 4000 is refused: it exceeds the schema's +-3276.7 deg/s */
	uint16_t odr_hz;	  /* nominal: 833 or 1667 */
	uint8_t filter_id;
	uint16_t group_delay_us; /* the filter delay already subtracted from sample_us (UNVERIFIED for this chip, TCAN-47) */
	uint32_t params_crc;	 /* the CRC-32 of the TCAN-48 calibration record (imucal_t.crc): names the set that was applied */
	int16_t gyro_bias_cdps[3]; /* the gyro bias subtracted in the processed records, sensor axes, 0.01 deg/s; INT16_MIN unknown */
	uint32_t rezero_us;		   /* producer clock when the fresh re-zero window completed; 0 = none this power cycle */
	uint32_t period_mticks;	   /* the exact sample period in 1/1000 timestamp tick (gi_st_period_mticks: 47998 at 833 Hz, 23999 at 1667 Hz); 0 unknown */
};

struct lr_health {
	uint8_t gnss_state, imu_state;
	bool reset_recent, cal_valid, gnss_stale, imu_stale;
	uint16_t imu_dropped;
	uint8_t fifo_overflow, queue_overflow, gnss_comm_err, imu_comm_err, can_tx_dropped, reset_count;
	uint32_t log_dropped; /* records the logger's own queue dropped since start */
};

/* ---- encode: write the payload, return its length (the LR_LEN_* of the type) ---- */
size_t lr_enc_header(const struct lr_header *h, uint8_t *out);
/* incomplete marks a partly filled epoch (fields not received are invalid) */
size_t lr_enc_gnss(const struct gi_gnss_epoch *e, bool incomplete, uint8_t *out);
size_t lr_enc_imu_raw(const struct lr_imu_raw *r, uint8_t *out);
size_t lr_enc_imu_proc(const struct lr_imu_proc *p, uint8_t *out);
size_t lr_enc_time(const struct lr_time *t, uint8_t *out);
size_t lr_enc_mark(const struct lr_mark *m, uint8_t *out);
/* Returns 0 (writes nothing) for a range lr_range_ok refuses or a quality above 3. */
size_t lr_enc_cal(const struct lr_cal *c, uint8_t *out);
size_t lr_enc_health(const struct lr_health *h, uint8_t *out);

/* ---- decode: false when len is not the type's length ---- */
bool lr_dec_header(const uint8_t *in, size_t len, struct lr_header *h);
bool lr_dec_gnss(const uint8_t *in, size_t len, struct gi_gnss_epoch *e, bool *incomplete);
bool lr_dec_imu_raw(const uint8_t *in, size_t len, struct lr_imu_raw *r);
bool lr_dec_imu_proc(const uint8_t *in, size_t len, struct lr_imu_proc *p);
bool lr_dec_time(const uint8_t *in, size_t len, struct lr_time *t);
bool lr_dec_mark(const uint8_t *in, size_t len, struct lr_mark *m);
bool lr_dec_cal(const uint8_t *in, size_t len, struct lr_cal *c);
bool lr_dec_health(const uint8_t *in, size_t len, struct lr_health *h);

/* ---- the line ---- */
/* The payload length of a type, 0 for an unknown type. */
size_t lr_type_len(unsigned type);
/* One record as a line with its newline. Returns the length (without the NUL) or 0 when it does not fit in size or the length is not the type's. */
size_t lr_format_line(char *buf, size_t size, uint32_t t_ms, unsigned type, const uint8_t *payload, size_t len);
/* The reverse, for a reader. Returns 1 for a good REC line, 0 for a line that is not a REC line at all, -1 for a REC line that is damaged: cut
 * short (a power cut), a wrong length, a non-hex digit or an unknown type. */
int lr_parse_line(const char *line, uint32_t *t_ms, unsigned *type, uint8_t *payload, size_t *len);

/* ---- producer-side counters that make gaps visible ---- */
/* Sequence tracker: feed every delivered sequence number in order; observe() returns how many were skipped since the last one (0 for the first). */
struct lr_seq {
	bool have;
	uint16_t last;
	uint16_t mod_mask; /* 0xFF for an 8-bit counter, 0xFFFF for 16-bit */
};
void lr_seq_init(struct lr_seq *s, bool wide);
uint32_t lr_seq_observe(struct lr_seq *s, uint16_t seq);

/* The logger's own queue overflow. When a record cannot be queued, note it here; before the next record that does fit, take() gives the marker
 * (LR_MARK_LOG_DROPPED) that says how many were lost and which was the first, so a drop is never silent. */
struct lr_drop {
	uint32_t count;
	uint16_t first_seq;
	uint32_t at_us;
	uint8_t clock_epoch;
};
void lr_drop_init(struct lr_drop *d);
void lr_drop_note(struct lr_drop *d, uint16_t seq, uint32_t at_us, uint8_t clock_epoch);
/* True and *m filled when something was dropped since the last take (then the count restarts). */
bool lr_drop_take(struct lr_drop *d, uint8_t source, struct lr_mark *m);

/* TX frames of the GPS/IMU block (0x500 to 0x5E1) that this node sends itself are NOT written as CAN lines: the same data is in the records above.
 * Received frames of those IDs (another producer) are still logged as CAN lines. */
bool lr_can_tx_suppressed(bool tx, uint32_t id);

#endif /* LOGGER_RECORDS_H */

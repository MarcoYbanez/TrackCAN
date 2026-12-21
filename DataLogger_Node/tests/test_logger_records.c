/*******************************************************
 * @file test_logger_records.c
 * @brief Host tests (TCAN-51) for the GPS/IMU log records and the epoch-aware daily thinning.
 * Expected bytes were computed independently with Python struct.pack (not with this code); the same vectors are in scripts/test_export_gpsimu_log.py.
 *******************************************************/
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "logger_core.h"
#include "logger_records.h"
#include "logger_segments.h"
#include "trackcan_gpsimu.h"

#define CHECK(cond)                                                                                                    \
	do                                                                                                                 \
	{                                                                                                                  \
		l_checks++;                                                                                                    \
		if (!(cond))                                                                                                   \
		{                                                                                                              \
			l_failures++;                                                                                              \
			printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                                     \
		}                                                                                                              \
	} while (0)

static int l_checks;
static int l_failures;

static const char *V_HDR = "02015A19030702057856341240C3336990D0030041030A680100";
static const char *V_GN = "095AFB7F070CC0C62D000778161C304808B7D2049600DC00F10350461900050049C33369F401";
static const char *V_RAW = "34125A0900093D00640038FF00200500FAFF0700C409";
static const char *V_PR = "4D5A33050400404B4C0010270C00DEFFE8030F00F0FF1100FA0083FF1E00";
static const char *V_TM = "5A190300022900093D0049C33369F40A3D006A79FEFF";
static const char *V_MK = "01015A0002014D000000808D5B00";
static const char *V_CAL = "07020F10D00741030500FC08EFBEADDE2300F4FF080060823B007EBB0000";
static const char *V_HL = "320A0102040506070809A08601000000";

static void hex(const uint8_t *b, size_t n, char *out)
{
	for (size_t i = 0; i < n; i++)
		snprintf(out + 2 * i, 3, "%02X", b[i]);
}

static bool same(const uint8_t *b, size_t n, const char *want)
{
	char h[200];

	hex(b, n, h);
	return strcmp(h, want) == 0;
}

static void test_vectors(void)
{
	uint8_t b[LR_PAYLOAD_MAX], b2[LR_PAYLOAD_MAX];
	struct lr_header h = {2, 1, 0, 0x5A, 1, true, true, 3, 7, 2, true, false, true, 0x12345678u, 1765000000u, 250000u, 833, 10, 104, LR_IMU_ISM330DHCX};
	struct lr_header h2;
	struct gi_gnss_epoch e, e2;
	bool inc;
	struct lr_imu_raw r = {0x1234, 0x5A, true, false, false, true, 4000000u, {100, -200, 8192}, {5, -6, 7}, 2500}, r2;
	struct lr_imu_proc p, p2;
	struct lr_time t = {0x5A, 1, true, true, 3, 0, 2, 41, 4000000u, 1765000009u, 4000500u, -99990}, t2;
	struct lr_mark m = {LR_MARK_IMU_GAP, LR_SRC_IMU_RAW, 0x5A, 0x0102, 77, 6000000u}, m2;
	struct lr_cal c = {7, 2, true, true, LR_Q_REZERO_SPEED, false, 16, 2000, 833, 5, 2300, 0xDEADBEEFu, {35, -12, 8}, 3900000u, 47998u}, c2;
	struct lr_health hl = {2, 3, false, true, false, true, 513, 4, 5, 6, 7, 8, 9, 100000u}, hl2;

	CHECK(lr_enc_header(&h, b) == LR_LEN_HEADER && same(b, LR_LEN_HEADER, V_HDR));
	CHECK(lr_dec_header(b, LR_LEN_HEADER, &h2) && lr_enc_header(&h2, b2) == LR_LEN_HEADER && memcmp(b, b2, LR_LEN_HEADER) == 0);

	memset(&e, 0, sizeof(e));
	e.nav_seq = 9;
	e.clock_epoch = 0x5A;
	e.fix_type = 3;
	e.pos_valid = e.alt_valid = e.time_anchored = e.nav_time_valid = e.speed_valid = e.course_valid = true;
	e.hacc_valid = e.vacc_valid = e.num_sv_valid = e.speed_acc_valid = e.course_acc_valid = e.utc_valid = true;
	e.date_valid = e.time_of_day_valid = e.fully_resolved = true;
	e.num_sv = 12;
	e.nav_time_us = 3000000u;
	e.lat_e7 = 471234567;
	e.lon_e7 = -1224194000;
	e.alt_q = 1234;
	e.hacc_cm = 150;
	e.vacc_cm = 220;
	e.speed_kmh_x100 = 1009;
	e.course_cdeg = 18000;
	e.speed_acc_kmh_x100 = 25;
	e.course_acc_deg = 5;
	e.unix_sec = 1765000009u;
	e.utc_ms = 500;
	CHECK(lr_enc_gnss(&e, false, b) == LR_LEN_GNSS && same(b, LR_LEN_GNSS, V_GN));
	CHECK(lr_dec_gnss(b, LR_LEN_GNSS, &e2, &inc) && !inc && memcmp(&e, &e2, sizeof(e)) == 0);
	b[3] |= 0x80; /* flags bit 15 = incomplete */
	CHECK(lr_dec_gnss(b, LR_LEN_GNSS, &e2, &inc) && inc);

	CHECK(lr_enc_imu_raw(&r, b) == LR_LEN_IMU_RAW && same(b, LR_LEN_IMU_RAW, V_RAW));
	CHECK(lr_dec_imu_raw(b, LR_LEN_IMU_RAW, &r2) && lr_enc_imu_raw(&r2, b2) == LR_LEN_IMU_RAW && memcmp(b, b2, LR_LEN_IMU_RAW) == 0);

	memset(&p, 0, sizeof(p));
	p.s.imu_seq = 77;
	p.att.imu_seq = 77;
	p.clock_epoch = 0x5A;
	p.cal_version = 4;
	p.sample_us = 5000000u;
	p.period_us = 10000;
	p.s.accel_valid = p.s.gyro_valid = p.s.accel_cal = p.s.gyro_cal = true;
	p.s.accel_mg[0] = 12;
	p.s.accel_mg[1] = -34;
	p.s.accel_mg[2] = 1000;
	p.s.gyro_dps_x10[0] = 15;
	p.s.gyro_dps_x10[1] = -16;
	p.s.gyro_dps_x10[2] = 17;
	p.att.valid = p.att.unc_valid = true;
	p.att.roll_cdeg = 250;
	p.att.pitch_cdeg = -125;
	p.att.unc_cdeg = 30;
	CHECK(lr_enc_imu_proc(&p, b) == LR_LEN_IMU_PROC && same(b, LR_LEN_IMU_PROC, V_PR));
	CHECK(lr_dec_imu_proc(b, LR_LEN_IMU_PROC, &p2) && memcmp(&p, &p2, sizeof(p)) == 0);

	CHECK(lr_enc_time(&t, b) == LR_LEN_TIME && same(b, LR_LEN_TIME, V_TM));
	CHECK(lr_dec_time(b, LR_LEN_TIME, &t2) && lr_enc_time(&t2, b2) == LR_LEN_TIME && memcmp(b, b2, LR_LEN_TIME) == 0);
	CHECK(lr_enc_mark(&m, b) == LR_LEN_MARK && same(b, LR_LEN_MARK, V_MK));
	CHECK(lr_dec_mark(b, LR_LEN_MARK, &m2) && lr_enc_mark(&m2, b2) == LR_LEN_MARK && memcmp(b, b2, LR_LEN_MARK) == 0);
	CHECK(lr_enc_cal(&c, b) == LR_LEN_CAL && same(b, LR_LEN_CAL, V_CAL));
	CHECK(lr_dec_cal(b, LR_LEN_CAL, &c2) && lr_enc_cal(&c2, b2) == LR_LEN_CAL && memcmp(b, b2, LR_LEN_CAL) == 0);
	CHECK(lr_enc_health(&hl, b) == LR_LEN_HEALTH && same(b, LR_LEN_HEALTH, V_HL));
	CHECK(lr_dec_health(b, LR_LEN_HEALTH, &hl2) && lr_enc_health(&hl2, b2) == LR_LEN_HEALTH && memcmp(b, b2, LR_LEN_HEALTH) == 0);

	/* a wrong length is refused by every decoder */
	CHECK(!lr_dec_header(b, 23, &h2) && !lr_dec_gnss(b, 37, &e2, &inc) && !lr_dec_imu_raw(b, 21, &r2) && !lr_dec_time(b, 21, &t2));
}

static void test_st_changes(void)
{
	/* ranges: the +-4000 deg/s range exceeds the schema (+-3276.7) and is refused, +-2000 is the largest allowed; accel to +-16 g */
	uint8_t b[LR_PAYLOAD_MAX];
	struct lr_cal c = {7, 2, true, true, LR_Q_STORED, false, 16, 2000, 833, 5, 0, 0, {0, 0, 0}, 0, 47998u}, c2;

	CHECK(lr_range_ok(2, 125) && lr_range_ok(16, 2000) && !lr_range_ok(16, 4000) && !lr_range_ok(32, 2000) && !lr_range_ok(16, 0) && !lr_range_ok(3, 250));
	CHECK(lr_accel_ug_per_lsb(2) == 61 && lr_accel_ug_per_lsb(4) == 122 && lr_accel_ug_per_lsb(8) == 244 && lr_accel_ug_per_lsb(16) == 488);
	/* 4.375, 8.75, 17.5, 35, 70 mdps in units of 0.125 mdps: 35, 70, 140, 280, 560 */
	CHECK(lr_gyro_mdps8_per_lsb(125) == 35 && lr_gyro_mdps8_per_lsb(250) == 70 && lr_gyro_mdps8_per_lsb(500) == 140 && lr_gyro_mdps8_per_lsb(1000) == 280 &&
		  lr_gyro_mdps8_per_lsb(2000) == 560 && lr_gyro_mdps8_per_lsb(4000) == 0);
	c.gyro_fs_dps = 4000;
	CHECK(lr_enc_cal(&c, b) == 0); /* refused, not written */
	c.gyro_fs_dps = 2000;
	c.accel_fs_g = 3;
	CHECK(lr_enc_cal(&c, b) == 0);
	c.accel_fs_g = 16;
	c.quality = 4;
	CHECK(lr_enc_cal(&c, b) == 0);
	/* a payload with a 4000 range (damage or a foreign writer) does not decode */
	c.quality = LR_Q_STORED;
	CHECK(lr_enc_cal(&c, b) == LR_LEN_CAL);
	b[4] = 0xA0; /* 4000 = 0x0FA0 */
	b[5] = 0x0F;
	CHECK(!lr_dec_cal(b, LR_LEN_CAL, &c2));
	/* quality and re-zero flags: flags byte = valid | applied << 1 | quality << 2 | pending << 4 */
	for (unsigned q = 0; q <= 3; q++)
	{
		c.quality = (uint8_t)q;
		c.rezero_pending = (q == 1);
		CHECK(lr_enc_cal(&c, b) == LR_LEN_CAL && b[2] == (uint8_t)(0x03u | (q << 2) | (q == 1 ? 0x10u : 0u)));
		CHECK(lr_dec_cal(b, LR_LEN_CAL, &c2) && c2.quality == q && c2.rezero_pending == (q == 1));
	}
	/* an untimed raw sample (no timestamp word yet) is written with time 0 whatever the caller left in sample_us, and flags 0b0100 */
	{
		struct lr_imu_raw r = {1, 0x5A, false, false, true, false, 123456u, {1, 2, 3}, {4, 5, 6}, 7}, r2;

		CHECK(lr_enc_imu_raw(&r, b) == LR_LEN_IMU_RAW && b[3] == 0x04 && b[4] == 0 && b[5] == 0 && b[6] == 0 && b[7] == 0);
		CHECK(lr_dec_imu_raw(b, LR_LEN_IMU_RAW, &r2) && r2.untimed && r2.sample_us == 0 && !r2.gyro_settling);
		r.untimed = false;
		r.gyro_settling = true;
		(void)lr_enc_imu_raw(&r, b);
		CHECK(b[3] == 0x08 && b[4] == 0x40 && b[5] == 0xE2 && b[6] == 0x01 && b[7] == 0x00); /* 123456 = 0x0001E240 */
	}
}

static void test_st_decoder_to_records(void)
{
	/* the TCAN-47 decoder at 833 Hz (coefficient 8): timestamp word 100 000 ticks, then pairs of accel and gyro words.
	 * hand: period 47 998 mticks (1199.95 us); sample k at 100 000 000 + k x 47 998 mticks; us = mticks / 40 rounded: k = 0 2 500 000, k = 1 100 047 998 / 40 = 2 501 199.95 -> 2 501 200,
	 * k = 2 100 095 996 / 40 = 2 502 399.9 -> 2 502 400. The producer clock here is the sensor clock + 1 000 000 us (the gi_clk_est mapping is TCAN-47's). */
	struct gi_st_cfg cfg = {0};
	struct gi_st_fifo f;
	struct gi_st_item it;
	uint8_t w[7], b[LR_PAYLOAD_MAX];
	struct lr_imu_raw r, o;
	static const uint32_t want[3] = {3500000u, 3501200u, 3502400u};
	struct lr_seq sq;

	cfg.period_xl_mticks = cfg.period_g_mticks = gi_st_period_mticks(8);
	CHECK(cfg.period_xl_mticks == 47998u);
	gi_st_fifo_init(&f, &cfg);
	lr_seq_init(&sq, true);
	/* a pair before the first timestamp word is untimed */
	w[0] = (uint8_t)(GI_ST_TAG_ACCEL << 3);
	memset(w + 1, 0, 6);
	(void)gi_st_fifo_word(&f, w, &it);
	CHECK(it.kind == GI_ST_ACCEL && !it.timed);
	memset(w, 0, sizeof(w));
	w[0] = (uint8_t)(GI_ST_TAG_TIMESTAMP << 3);
	w[1] = 0xA0; /* 100000 = 0x000186A0 */
	w[2] = 0x86;
	w[3] = 0x01;
	(void)gi_st_fifo_word(&f, w, &it);
	CHECK(it.kind == GI_ST_TIMESTAMP);
	for (uint16_t k = 0; k < 3; k++)
	{
		int16_t ax = (int16_t)(100 + k);
		struct gi_st_item xl, g;

		w[0] = (uint8_t)(GI_ST_TAG_ACCEL << 3);
		w[1] = (uint8_t)ax;
		w[2] = 0;
		(void)gi_st_fifo_word(&f, w, &xl);
		w[0] = (uint8_t)(GI_ST_TAG_GYRO << 3);
		w[1] = (uint8_t)(5 + k);
		w[2] = 0;
		(void)gi_st_fifo_word(&f, w, &g);
		CHECK(xl.mticks == 100000000 + (int64_t)k * 47998 && g.mticks == xl.mticks);
		memset(&r, 0, sizeof(r));
		r.raw_seq = k;
		r.clock_epoch = 0x5A;
		r.untimed = !xl.timed;
		r.sample_us = (uint32_t)gi_st_mticks_to_us((uint64_t)xl.mticks, 0) + 1000000u;
		r.accel[0] = xl.v[0];
		r.gyro[0] = g.v[0];
		CHECK(lr_enc_imu_raw(&r, b) == LR_LEN_IMU_RAW && lr_dec_imu_raw(b, LR_LEN_IMU_RAW, &o));
		CHECK(o.sample_us == want[k] && o.accel[0] == 100 + k && o.gyro[0] == 5 + k && !o.untimed);
		CHECK(lr_seq_observe(&sq, o.raw_seq) == 0);
	}
}

static void test_invalid_values(void)
{
	/* an invalid field is its sentinel on disk even if the caller left a real-looking value in the struct */
	struct gi_gnss_epoch e, e2;
	uint8_t b[LR_PAYLOAD_MAX];
	bool inc;

	memset(&e, 0, sizeof(e));
	e.lat_e7 = 5;
	e.lon_e7 = 6;
	e.speed_kmh_x100 = 7;
	e.unix_sec = 8;
	e.num_sv = 9;
	(void)lr_enc_gnss(&e, true, b);
	CHECK(lr_dec_gnss(b, LR_LEN_GNSS, &e2, &inc) && inc);
	CHECK(!e2.pos_valid && e2.lat_e7 == INT32_MIN && e2.lon_e7 == INT32_MIN);
	CHECK(!e2.speed_valid && e2.speed_kmh_x100 == 0xFFFF && !e2.utc_valid && e2.unix_sec == 0xFFFFFFFFu && e2.num_sv == 0xFF);
}

static void test_line(void)
{
	uint8_t b[LR_PAYLOAD_MAX], q[LR_PAYLOAD_MAX];
	char line[LR_LINE_MAX];
	size_t n, len;
	uint32_t t;
	unsigned ty;
	struct lr_time tm = {0x5A, 1, true, true, 3, 0, 2, 41, 4000000u, 1765000009u, 4000500u, -99990};

	len = lr_enc_time(&tm, b);
	n = lr_format_line(line, sizeof(line), 123456u, LR_TIME, b, len);
	CHECK(n > 0 && strcmp(line, "123456,REC,004,22,5A190300022900093D0049C33369F40A3D006A79FEFF\n") == 0);
	CHECK(n == strlen("123456,REC,004,22,") + 44u + 1u);
	CHECK(lr_parse_line(line, &t, &ty, q, &len) == 1 && t == 123456u && ty == LR_TIME && len == 22u && memcmp(b, q, 22) == 0);
	/* the existing CAN line is not a REC line (0), a wrong length, unknown type, lower-case hex and trailing text are damage (-1) */
	CHECK(lr_parse_line("5000,TX,510,8,0102030405060708\n", &t, &ty, q, &len) == 0);
	CHECK(lr_parse_line("12,REC,004,21,5A190300022900093D0049C33369F40A3D006A79FE\n", &t, &ty, q, &len) == -1);
	CHECK(lr_parse_line("12,REC,0FF,22,5A190300022900093D0049C33369F40A3D006A79FEFF\n", &t, &ty, q, &len) == -1);
	CHECK(lr_parse_line("12,REC,004,22,5a190300022900093D0049C33369F40A3D006A79FEFF\n", &t, &ty, q, &len) == -1);
	CHECK(lr_parse_line("12,REC,004,22,5A190300022900093D0049C33369F40A3D006A79FEFFAA\n", &t, &ty, q, &len) == -1);
	/* a buffer that is too small gives an empty string; a payload of the wrong length is refused */
	CHECK(lr_format_line(line, 30, 1u, LR_TIME, b, 22) == 0 && line[0] == '\0');
	CHECK(lr_format_line(line, sizeof(line), 1u, LR_TIME, b, 21) == 0);
	/* the widest line fits LR_LINE_MAX */
	memset(b, 0xAB, sizeof(b));
	CHECK(lr_format_line(line, sizeof(line), 4294967295u, LR_GNSS, b, LR_LEN_GNSS) == 22u + 2u * LR_LEN_GNSS + 1u);
}

static void test_truncated_tail(void)
{
	/* a power cut can end the file at any byte. No prefix of a record line may ever read back as a (shorter) good record. */
	uint8_t b[LR_PAYLOAD_MAX], q[LR_PAYLOAD_MAX];
	char line[LR_LINE_MAX], cut[LR_LINE_MAX];
	size_t len = lr_enc_imu_proc(&(struct lr_imu_proc){0}, b), n, ql;
	uint32_t t;
	unsigned ty;
	int good = 0;

	n = lr_format_line(line, sizeof(line), 987654u, LR_IMU_PROC, b, len);
	CHECK(n > 0);
	for (size_t k = 1; k < n - 1; k++) /* n - 1 would be the line without its newline: complete */
	{
		memcpy(cut, line, k);
		cut[k] = '\0';
		if (lr_parse_line(cut, &t, &ty, q, &ql) == 1)
			good++;
	}
	CHECK(good == 0);
	memcpy(cut, line, n - 1);
	cut[n - 1] = '\0';
	CHECK(lr_parse_line(cut, &t, &ty, q, &ql) == 1); /* only the newline lost: still a whole record */
}

static void test_flood_and_gap(void)
{
	/* 20 Hz GNSS for 60 s = 1200 epochs, and a 1 kHz raw IMU stream of 70,000 samples (the 16-bit counter wraps once) through line and back */
	struct gi_gnss_epoch e, o;
	struct lr_imu_raw r, ro;
	struct lr_seq gs, rs;
	uint8_t b[LR_PAYLOAD_MAX], q[LR_PAYLOAD_MAX];
	char line[LR_LINE_MAX];
	size_t ql;
	uint32_t t, skipped_total = 0;
	unsigned ty;
	bool inc;
	long sum_lat = 0;

	lr_seq_init(&gs, false);
	for (int i = 0; i < 1200; i++)
	{
		memset(&e, 0, sizeof(e));
		e.nav_seq = (uint8_t)i;
		e.pos_valid = true;
		e.lat_e7 = 100 + i;
		e.nav_time_us = 50000u * (uint32_t)i;
		(void)lr_format_line(line, sizeof(line), (uint32_t)(50 * i), LR_GNSS, b, lr_enc_gnss(&e, false, b));
		CHECK(lr_parse_line(line, &t, &ty, q, &ql) == 1 && lr_dec_gnss(q, ql, &o, &inc));
		skipped_total += lr_seq_observe(&gs, o.nav_seq);
		sum_lat += o.lat_e7;
	}
	CHECK(skipped_total == 0);
	CHECK(sum_lat == 1200L * 100L + 1199L * 1200L / 2L); /* 120000 + 719400 */

	memset(&r, 0, sizeof(r));
	lr_seq_init(&rs, true);
	skipped_total = 0;
	for (uint32_t i = 0; i < 70000u; i++)
	{
		if (i >= 66000u && i < 66008u)
			continue; /* 8 samples lost across the 16-bit wrap */
		r.raw_seq = (uint16_t)i;
		r.sample_us = 1000u * i;
		(void)lr_enc_imu_raw(&r, b);
		CHECK(lr_dec_imu_raw(b, LR_LEN_IMU_RAW, &ro) && ro.raw_seq == (uint16_t)i && ro.sample_us == 1000u * i);
		skipped_total += lr_seq_observe(&rs, ro.raw_seq);
	}
	CHECK(skipped_total == 8u);

	/* a gap exactly over the wrap: 65535 then 3 = 3 missing (0, 1, 2) */
	lr_seq_init(&rs, true);
	CHECK(lr_seq_observe(&rs, 65535) == 0 && lr_seq_observe(&rs, 3) == 3);
	/* a gap longer than 255 on the 16-bit counter: 100 then 500 = 399 missing */
	lr_seq_init(&rs, true);
	CHECK(lr_seq_observe(&rs, 100) == 0 && lr_seq_observe(&rs, 500) == 399);
	/* an 8-bit counter: 254 then 1 = 2 missing (255, 0) */
	lr_seq_init(&gs, false);
	CHECK(lr_seq_observe(&gs, 254) == 0 && lr_seq_observe(&gs, 1) == 2);
}

static void test_overflow_marker(void)
{
	/* a queue of 8 records, a consumer that stalls: 50 epochs offered, 42 dropped, the marker names the count and the first lost epoch */
	struct lr_drop d;
	struct lr_mark m, m2;
	uint8_t b[LR_PAYLOAD_MAX];
	int queued = 0;

	lr_drop_init(&d);
	CHECK(!lr_drop_take(&d, LR_SRC_GNSS, &m));
	for (int i = 0; i < 50; i++)
	{
		if (queued < 8)
			queued++;
		else
			lr_drop_note(&d, (uint16_t)(100 + i), 7000000u + 50000u * (uint32_t)i, 0x5A);
	}
	CHECK(lr_drop_take(&d, LR_SRC_GNSS, &m));
	CHECK(m.kind == LR_MARK_LOG_DROPPED && m.count == 42u && m.first_seq == 108 && m.at_us == 7400000u && m.clock_epoch == 0x5A);
	CHECK(!lr_drop_take(&d, LR_SRC_GNSS, &m2)); /* taken: the count restarted */
	CHECK(lr_enc_mark(&m, b) == LR_LEN_MARK && lr_dec_mark(b, LR_LEN_MARK, &m2) && m2.count == 42u && m2.first_seq == 108);
}

static void test_can_suppression(void)
{
	CHECK(lr_can_tx_suppressed(true, 0x500) && lr_can_tx_suppressed(true, 0x501) && lr_can_tx_suppressed(true, 0x510) &&
		  lr_can_tx_suppressed(true, 0x514) && lr_can_tx_suppressed(true, 0x520) && lr_can_tx_suppressed(true, 0x523) &&
		  lr_can_tx_suppressed(true, 0x5E0) && lr_can_tx_suppressed(true, 0x5E1));
	CHECK(!lr_can_tx_suppressed(false, 0x510));								  /* received frames are still logged */
	CHECK(!lr_can_tx_suppressed(true, 0x100) && !lr_can_tx_suppressed(true, 0x515) && !lr_can_tx_suppressed(true, 0x524) &&
		  !lr_can_tx_suppressed(true, 0x502) && !lr_can_tx_suppressed(true, 0x5E2) && !lr_can_tx_suppressed(true, 0x300));
}

/* ---- epoch-aware daily thinning ---- */
static struct gi_gnss_epoch gepoch(uint8_t seq)
{
	struct gi_gnss_epoch e;

	memset(&e, 0, sizeof(e));
	e.nav_seq = seq;
	e.pos_valid = e.speed_valid = e.utc_valid = true;
	e.lat_e7 = 1000 + seq;
	e.speed_kmh_x100 = 500;
	e.unix_sec = 1765000000u + seq;
	return e;
}

static void test_epoch_thinning(void)
{
	seg_decim_t *plain = calloc(1, sizeof(*plain));
	seg_gdecim_t g;
	struct gi_gnss_asm a;
	struct gi_gnss_epoch out, e;
	tcan_frame_t f[GI_GNSS_FRAMES];
	unsigned kept_frames = 0;

	CHECK(plain != NULL);
	seg_decim_init(plain);
	seg_gdecim_init(&g);
	gi_gnss_asm_init(&a);
	/* 10 Hz GNSS, epochs 0..29 (3 s). Frame i of epoch n arrives at 100 n + i ms, but the Motion frame of epoch 10 is 1 ms EARLY relative to the
	 * per-ID 1 s rule (999 ms after epoch 0's): the old per-ID rule drops just that frame. The group rule must keep or drop the epoch whole. */
	for (uint8_t n = 0; n < 30; n++)
	{
		e = gepoch(n);
		gi_gnss_pack(&e, f);
		for (int i = 0; i < 5; i++)
		{
			uint32_t t = 100u * n + (uint32_t)i;

			if (i == 2 && n == 10)
				t = 1001u - 2u; /* 999 ms after epoch 0's Motion frame (t = 2) */
			if (seg_daily_keep_frame(plain, &g, true, f[i].id, f[i].dlc, f[i].data, t))
			{
				kept_frames++;
				(void)gi_gnss_asm_feed(&a, &f[i], &out);
			}
		}
	}
	/* kept epochs: 0 (t 0), 10 (t 1000 >= 1000 after 0), 20 (t 2000): 3 whole epochs, 15 frames, none incomplete */
	CHECK(kept_frames == 15u);
	CHECK(a.complete == 3u && a.incomplete == 0u && out.nav_seq == 20);
	free(plain);
}

static void test_epoch_thinning_reordered(void)
{
	/* the commit frame of epoch 10 arrives after the first frame of epoch 11: the previous epoch keeps its own decision */
	seg_decim_t *plain = calloc(1, sizeof(*plain));
	seg_gdecim_t g;
	tcan_frame_t a[GI_GNSS_FRAMES], b[GI_GNSS_FRAMES];
	struct gi_gnss_epoch e = gepoch(10);

	CHECK(plain != NULL);
	seg_decim_init(plain);
	seg_gdecim_init(&g);
	gi_gnss_pack(&e, a);
	e = gepoch(11);
	gi_gnss_pack(&e, b);
	CHECK(seg_daily_keep_frame(plain, &g, true, a[0].id, 8, a[0].data, 5000u));	  /* epoch 10: first ever, kept */
	CHECK(!seg_daily_keep_frame(plain, &g, true, b[0].id, 8, b[0].data, 5100u));  /* epoch 11: 100 ms later, dropped */
	CHECK(seg_daily_keep_frame(plain, &g, true, a[4].id, 8, a[4].data, 5101u));	  /* late frame of kept epoch 10: kept */
	CHECK(!seg_daily_keep_frame(plain, &g, true, b[4].id, 8, b[4].data, 5102u));  /* rest of dropped epoch 11: dropped */
	/* the direction has its own state: an RX epoch with the same number is decided on its own */
	CHECK(seg_daily_keep_frame(plain, &g, false, b[0].id, 8, b[0].data, 5103u)); /* RX epoch 11 (TX epoch 11 was dropped) */
	/* a short frame or an unrelated ID takes the old per-ID rule */
	CHECK(seg_daily_keep_frame(plain, &g, true, 0x100, 4, a[0].data, 6000u));
	CHECK(!seg_daily_keep_frame(plain, &g, true, 0x100, 4, a[0].data, 6050u) && seg_daily_keep_frame(plain, &g, true, 0x100, 4, a[0].data, 6100u));
	free(plain);
}

static void test_imu_and_sync_groups(void)
{
	seg_decim_t *plain = calloc(1, sizeof(*plain));
	seg_gdecim_t g;
	struct gi_imu_sample s;
	struct gi_imu_asm asmb;
	struct gi_imu_sample out;
	tcan_frame_t f[2];
	unsigned kept = 0;

	CHECK(plain != NULL);
	seg_decim_init(plain);
	seg_gdecim_init(&g);
	gi_imu_asm_init(&asmb);
	memset(&s, 0, sizeof(s));
	s.accel_valid = s.gyro_valid = true;
	/* 100 Hz IMU for 1 s: daily is 10 Hz = samples 0, 10, ..., 90. Accel at t = 10 n, gyro 1 ms later. */
	for (uint8_t n = 0; n < 100; n++)
	{
		s.imu_seq = n;
		gi_imu_pack(&s, f);
		for (int i = 0; i < 2; i++)
			if (seg_daily_keep_frame(plain, &g, true, f[i].id, 8, f[i].data, 10u * n + (uint32_t)i))
			{
				kept++;
				(void)gi_imu_asm_feed(&asmb, &f[i], &out);
			}
	}
	CHECK(kept == 20u && asmb.complete == 10u && asmb.incomplete == 0u);
	CHECK(seg_group_of(0x500) == SEG_GRP_SYNC && seg_group_of(0x501) == SEG_GRP_SYNC && seg_group_of(0x522) == SEG_GRP_NONE &&
		  seg_group_of(0x523) == SEG_GRP_NONE && seg_group_of(0x5E0) == SEG_GRP_NONE && seg_group_of(0x515) == SEG_GRP_NONE);
	/* the sequence byte positions agree with what the producer helpers write (can/trackcan.dbc) */
	{
		struct gi_gnss_epoch e = gepoch(0xA7);
		tcan_frame_t g5[GI_GNSS_FRAMES];
		struct gi_sync_pair p;
		tcan_frame_t sy, fu;

		gi_gnss_pack(&e, g5);
		for (int i = 0; i < 5; i++)
			CHECK(g5[i].data[seg_group_seq_byte(g5[i].id)] == 0xA7);
		s.imu_seq = 0xB3;
		gi_imu_pack(&s, f);
		CHECK(f[0].data[seg_group_seq_byte(f[0].id)] == 0xB3 && f[1].data[seg_group_seq_byte(f[1].id)] == 0xB3);
		memset(&p, 0, sizeof(p));
		p.sync_seq = 0x42;
		gi_sync_pack(&p, &sy, &fu);
		CHECK(sy.data[seg_group_seq_byte(sy.id)] == 0x42 && fu.data[seg_group_seq_byte(fu.id)] == 0x42);
	}
	free(plain);
}

static void test_record_thinning(void)
{
	seg_rec_decim_t d;
	unsigned gn = 0, pr = 0, raw = 0, tm = 0, mk = 0;

	seg_rec_decim_init(&d);
	CHECK(seg_daily_rec_interval_ms(LR_GNSS) == 1000u && seg_daily_rec_interval_ms(LR_IMU_PROC) == 100u && seg_daily_rec_interval_ms(LR_IMU_RAW) == SEG_REC_NEVER);
	/* 2 s: GNSS 10 Hz, processed IMU 100 Hz, raw 1 kHz, time 1 Hz, marker at 1 s */
	for (uint32_t t = 0; t < 2000u; t++)
	{
		raw += seg_rec_keep(&d, LR_IMU_RAW, t);
		if (t % 10u == 0u)
			pr += seg_rec_keep(&d, LR_IMU_PROC, t);
		if (t % 100u == 0u)
			gn += seg_rec_keep(&d, LR_GNSS, t);
		if (t % 1000u == 0u)
			tm += seg_rec_keep(&d, LR_TIME, t);
		if (t == 1000u)
			mk += seg_rec_keep(&d, LR_MARK, t);
	}
	CHECK(raw == 0u && gn == 2u && pr == 20u && tm == 2u && mk == 1u);
	CHECK(seg_rec_keep(&d, LR_HEADER, 5) && seg_rec_keep(&d, LR_CAL, 5) && seg_rec_keep(&d, LR_HEALTH, 5));
}

int main(void)
{
	test_vectors();
	test_st_changes();
	test_st_decoder_to_records();
	test_invalid_values();
	test_line();
	test_truncated_tail();
	test_flood_and_gap();
	test_overflow_marker();
	test_can_suppression();
	test_epoch_thinning();
	test_epoch_thinning_reordered();
	test_imu_and_sync_groups();
	test_record_thinning();
	printf("%d checks, %d failures\n", l_checks, l_failures);
	return l_failures == 0 ? 0 : 1;
}

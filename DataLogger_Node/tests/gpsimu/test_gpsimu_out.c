/*******************************************************
 * @file test_gpsimu_out.c
 * @brief Host tests of the GPS/IMU output side (TCAN-49): pairing, processed IMU, log records, CAN frames, time sync, drops. Every expected number
 *        below is worked out by hand in the comment next to it. Nothing here ran on the chip.
 *        `test_gpsimu_out --write-log FILE` writes a small whole log (used by scripts/check_datalogger_log.py in ctest).
 *******************************************************/
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "gpsimu_out.h"

static int l_checks, l_failures;

#define CHECK(cond)                                                \
	do {                                                           \
		l_checks++;                                                \
		if (!(cond)) {                                             \
			l_failures++;                                          \
			printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
		}                                                          \
	} while (0)

#define S0 1767225600u /* 2026-01-01 00:00:00 UTC */

/* ---- fixtures ---- */
struct fx {
	struct spsc_ring recs, can;
	struct go_rec recs_store[256];
	tcan_frame_t can_store[256];
	struct go g;
};

static void fx_init(struct fx *f, enum go_mode mode, uint32_t rec_cap, uint32_t can_cap)
{
	struct go_cfg c;

	memset(f, 0, sizeof(*f));
	go_cfg_default(&c);
	CHECK(spsc_init(&f->recs, f->recs_store, sizeof(struct go_rec), rec_cap));
	CHECK(spsc_init(&f->can, f->can_store, sizeof(tcan_frame_t), can_cap));
	c.accel_fs_g = 16; /* the hand-worked values below are for 16 g, not the 8 g default */
	go_init(&f->g, &c, &f->recs, &f->can, 0x5A);
	go_set_mode(&f->g, mode);
	f->g.settle_left = 0; /* the settling window has its own test */
}

static struct imu_item item(enum gi_st_kind k, int64_t mticks, int16_t x, int16_t y, int16_t z, uint32_t read_us)
{
	struct imu_item it;

	memset(&it, 0, sizeof(it));
	it.kind = (uint8_t)k;
	it.timed = true;
	it.mticks = mticks;
	it.v[0] = x;
	it.v[1] = y;
	it.v[2] = z;
	if (read_us != 0u) {
		it.flags = IMU_ITEM_READ_US_VALID;
		it.read_us = read_us;
	}
	return it;
}

/* sample n after the timestamp word with 4000 ticks (= 100 000 sensor us): 4 000 000 + n x 47 998 mticks */
#define TS_MT 4000000
#define MT(n) (TS_MT + (int64_t)(n)*47998)
#define READ0 5000000u

/* One timestamp word, then n pairs of constant values starting at pair index first. now_ms follows 1.2 ms per pair. */
static void feed(struct go *g, unsigned first, unsigned n, int16_t ax, int16_t gx, bool with_ts)
{
	struct imu_item ts = item(GI_ST_TIMESTAMP, TS_MT, 0, 0, 0, READ0);

	if (with_ts) {
		go_on_imu_item(g, &ts, 0);
	}
	for (unsigned i = first; i < first + n; i++) {
		struct imu_item a = item(GI_ST_ACCEL, MT(i), ax, -ax, 100, READ0);
		struct imu_item y = item(GI_ST_GYRO, MT(i), gx, 0, -gx, READ0);
		uint32_t ms = (i * 12u) / 10u;

		go_on_imu_item(g, &a, ms);
		go_on_imu_item(g, &y, ms);
	}
}

static unsigned pop_rec(struct fx *f, struct go_rec *out, unsigned max)
{
	unsigned n = 0;

	while (n < max && spsc_pop(&f->recs, &out[n])) {
		n++;
	}
	return n;
}

static unsigned pop_can(struct fx *f, tcan_frame_t *out, unsigned max)
{
	unsigned n = 0;

	while (n < max && spsc_pop(&f->can, &out[n])) {
		n++;
	}
	return n;
}

/* ---- tests ---- */
static void test_conversions(void)
{
	/* 16 g: 488 ug/LSB. 2048 x 488 = 999 424 ug = 999.4 mg -> 999. 8 g: 244 ug/LSB: 4096 x 244 = 999 424 -> 999 (the same g with one more bit). */
	CHECK(go_accel_mg(2048, 16) == 999 && go_accel_mg(-2048, 16) == -999 && go_accel_mg(4096, 8) == 999);
	CHECK(go_accel_mg(0, 16) == 0);
	/* full scale: 32767 x 488 = 15 990 296 ug -> 15 990 mg; the schema reaches 32 767 so it never clips; 2 g at -32768 counts: 61 ug -> -1998.8 -> -1999 */
	CHECK(go_accel_mg(32767, 16) == 15990 && go_accel_mg(-32768, 2) == -1999);
	/* gyro +-2000 dps: 70 mdps/LSB, 1000 counts = 70.0 dps = 700 in 0.1 dps. +-1000 dps: 35 mdps, 1000 counts = 35 dps = 350 */
	CHECK(go_gyro_dps_x10(1000, 2000) == 700 && go_gyro_dps_x10(-1000, 2000) == -700 && go_gyro_dps_x10(1000, 1000) == 350);
	/* rounding at the tie: 5 x 70 mdps = 350 mdps = 3.5 in 0.1 dps -> 4 away from zero, -5 -> -4 */
	CHECK(go_gyro_dps_x10(5, 2000) == 4 && go_gyro_dps_x10(-5, 2000) == -4 && go_gyro_dps_x10(1, 2000) == 1);
	/* 32767 x 70 mdps = 2293.69 dps = 22 937 in 0.1 dps */
	CHECK(go_gyro_dps_x10(32767, 2000) == 22937);
	/* clamping: 70 000 counts at 16 g would be 34 160 mg, past the schema's int16; -32768 is the invalid code and is never a value */
	CHECK(go_accel_mg(70000, 16) == 32767 && go_accel_mg(-70000, 16) == -32767 && go_gyro_dps_x10(70000, 2000) == 32767 && go_gyro_dps_x10(-70000, 2000) == -32767);
	/* a range the log refuses gives 0 per LSB: nothing but zeros */
	CHECK(go_accel_mg(1000, 3) == 0 && go_gyro_dps_x10(1000, 4000) == 0);
}

static void test_states(void)
{
	CHECK(go_gnss_state(1000, 0, false, false, 0, false) == 1);     /* Starting */
	CHECK(go_gnss_state(6000, 0, false, false, 0, false) == 0);     /* Absent: nothing ever came */
	CHECK(go_gnss_state(6000, 50, false, false, 0, false) == 6);    /* frames but no ACK: ConfigError */
	CHECK(go_gnss_state(6000, 50, true, false, 0, false) == 2);     /* NoFix */
	CHECK(go_gnss_state(6000, 50, true, true, 100, true) == 3);     /* Ok */
	CHECK(go_gnss_state(6000, 50, true, true, 100, false) == 2);    /* running, no usable position */
	CHECK(go_gnss_state(6000, 50, true, true, 351, true) == 4);     /* Stale: more than 3 x 100 ms */
	CHECK(go_gnss_state(6000, 50, true, true, 350, true) == 3);
	CHECK(go_imu_state(IMU_OK, false, 0) == 1 && go_imu_state(IMU_OK, true, 5) == 2 && go_imu_state(IMU_OK, true, 51) == 3);
	CHECK(go_imu_state(IMU_ERR_BUS, true, 0) == 4 && go_imu_state(IMU_ERR_IDENTITY, true, 0) == 5 && go_imu_state(IMU_ERR_STATE, false, 0) == 1);
}

static void test_pairing_and_processing(void)
{
	struct fx f;
	struct go_rec r[40];
	tcan_frame_t c[40];
	unsigned n;
	struct lr_imu_raw raw;
	struct lr_imu_proc proc;

	fx_init(&f, GO_LOG_HIGHRES, 64, 64);
	feed(&f.g, 0, 8, 2048, 1000, true);
	/* 8 raw records (0x02) then one processed (0x03) */
	n = pop_rec(&f, r, 40);
	CHECK(n == 9);
	for (unsigned i = 0; i < 8; i++) {
		CHECK(r[i].type == LR_IMU_RAW && r[i].len == LR_LEN_IMU_RAW);
	}
	CHECK(lr_dec_imu_raw(r[0].payload, r[0].len, &raw) && raw.raw_seq == 0 && !raw.untimed && !raw.gyro_settling && !raw.saturated && !raw.overflow_before && raw.clock_epoch == 0x5A && raw.temp == 0);
	/* Placement: the first timestamp word is the first observation: x0 = 100 000 sensor us (4000 ticks x 25 us), y0 = read 5 000 000 - 2 500 = 4 997 500.
	 * Pair n sits at x = 100 000 + round(n x 47 998 mticks x 25 us / 1e6...) = +0, 1200, 2400, 3600, 4800, 6000, 7200, 8400 us (47 998 x 250 / 10 000 =
	 * 1199.95 per sample, rounded per sample) so sample_us = 4 997 500 + that. */
	CHECK(raw.sample_us == 4997500u);
	CHECK(lr_dec_imu_raw(r[7].payload, r[7].len, &raw) && raw.raw_seq == 7 && raw.sample_us == 4997500u + 8400u);
	CHECK(raw.accel[0] == 2048 && raw.accel[1] == -2048 && raw.accel[2] == 100 && raw.gyro[0] == 1000 && raw.gyro[2] == -1000);
	/* Processed: the mean of 8 equal pairs is the pair. Time = first + (last - first) / 2 = 4 997 500 + 4 200. 2048 counts at 16 g = 999 mg;
	 * 100 counts = 48.8 -> 49 mg; gyro 1000 counts at 2000 dps = 700; the first sample has no period. Gyro valid (settling off in this fixture). */
	CHECK(r[8].type == LR_IMU_PROC && r[8].len == LR_LEN_IMU_PROC && lr_dec_imu_proc(r[8].payload, r[8].len, &proc));
	CHECK(proc.s.imu_seq == 0 && proc.sample_us == 4997500u + 4200u && proc.period_us == GI_U16_INVALID && proc.clock_epoch == 0x5A);
	CHECK(proc.s.accel_valid && proc.s.accel_mg[0] == 999 && proc.s.accel_mg[1] == -999 && proc.s.accel_mg[2] == 49);
	CHECK(proc.s.gyro_valid && proc.s.gyro_dps_x10[0] == 700 && proc.s.gyro_dps_x10[2] == -700 && proc.s.gyro_dps_x10[1] == 0);
	CHECK(!proc.s.accel_cal && !proc.s.gyro_cal && !proc.att.valid && proc.cal_version == 0);
	/* CAN: accel, gyro, anchor (the first sample is an anchor: every 10th) */
	n = pop_can(&f, c, 40);
	CHECK(n == 3 && c[0].id == 0x520 && c[1].id == 0x521 && c[2].id == 0x523 && c[0].dlc == 8);
	CHECK(c[0].data[0] == 0xE7 && c[0].data[1] == 0x03); /* 999 = 0x03E7 */
	CHECK(c[1].data[0] == 0xBC && c[1].data[1] == 0x02); /* 700 = 0x02BC */
	CHECK(c[0].data[6] == 0 && c[1].data[6] == 0);       /* ImuSeq 0 in both halves */
	CHECK(c[2].data[0] == 0 && c[2].data[1] == 0x5A);    /* ImuSeq, ClockEpoch */
	/* SampleTimeUs = 5 001 700 = 0x004C4B... : 5 001 700 = 76 x 65536 + 20 ... computed below as bytes */
	CHECK((uint32_t)(c[2].data[2] | c[2].data[3] << 8 | c[2].data[4] << 16 | (uint32_t)c[2].data[5] << 24) == 5001700u);
	CHECK(c[2].data[6] == 0xFF && c[2].data[7] == 0xFF); /* period unknown for the first sample */

	/* second group: samples 8..15 at 9 599.6 us ... first = round(8 x 1199.95) = 9600, last = round(15 x 1199.95) = 17 999 (17 999.25 -> 17 999);
	 * time = first + (17 999 - 9 600) / 2 = 9 600 + 4 199 (integer) so the period is (9 600 + 4 199) - 4 200 = 9 599 us. */
	feed(&f.g, 8, 8, 2048, 1000, false);
	n = pop_rec(&f, r, 40);
	CHECK(n == 9 && r[8].type == LR_IMU_PROC && lr_dec_imu_proc(r[8].payload, r[8].len, &proc) && proc.s.imu_seq == 1 && proc.period_us == 9599);
	CHECK(f.g.st.raw_pairs == 16 && f.g.st.proc_samples == 2 && f.g.st.untimed_pairs == 0);
	CHECK(pop_can(&f, c, 40) == 2); /* no anchor on the 2nd sample */
}

static void test_anchor_cadence(void)
{
	struct fx f;
	tcan_frame_t c[200];
	unsigned n, anchors = 0;

	fx_init(&f, GO_LOG_OFF, 8, 256);
	feed(&f.g, 0, 8 * 21, 100, 100, true); /* 21 processed samples: anchors at samples 0, 10, 20 */
	n = pop_can(&f, c, 200);
	for (unsigned i = 0; i < n; i++) {
		anchors += c[i].id == 0x523;
	}
	CHECK(n == 21 * 2 + 3 && anchors == 3);
	CHECK(spsc_count(&f.recs) == 0); /* mode off: no record at all, the CAN side is independent */
}

static void test_daily_thinning(void)
{
	struct fx f;
	struct go_rec r[40];
	unsigned n, procs = 0;
	struct lr_imu_proc p;

	fx_init(&f, GO_LOG_DAILY, 64, 256);
	feed(&f.g, 0, 8 * 23, 10, 10, true); /* 23 groups. Group k completes at now_ms = ((8k + 7) x 12) / 10 = 8, 17, ..., k=10: 104, k=11: 114, k=22: 219 */
	n = pop_rec(&f, r, 40);
	for (unsigned i = 0; i < n; i++) {
		CHECK(r[i].type == LR_IMU_PROC); /* no raw record in a daily log */
		if (r[i].type == LR_IMU_PROC) {
			procs++;
		}
	}
	/* kept: group 0 (8 ms); group 10 is 96 ms later (not kept), group 11 is 106 ms later (kept, 114); group 21: 210 - 114 = 96 no; group 22: 219 - 114 = 105 yes */
	CHECK(procs == 3 && n == 3);
	CHECK(lr_dec_imu_proc(r[0].payload, r[0].len, &p) && p.s.imu_seq == 0);
	CHECK(lr_dec_imu_proc(r[1].payload, r[1].len, &p) && p.s.imu_seq == 11);
	CHECK(lr_dec_imu_proc(r[2].payload, r[2].len, &p) && p.s.imu_seq == 22);
}

static void test_gyro_settling(void)
{
	struct fx f;
	struct go_rec r[200];
	unsigned n, settling = 0;
	struct lr_imu_raw raw;
	struct lr_imu_proc p;
	unsigned procs = 0;

	fx_init(&f, GO_LOG_HIGHRES, 256, 256);
	f.g.settle_left = GO_GYRO_SETTLE_SAMPLES;
	CHECK(GO_GYRO_SETTLE_SAMPLES == 59); /* 70 ms x 833 Hz = 58.31 -> 59 */
	feed(&f.g, 0, 72, 10, 10, true);
	n = pop_rec(&f, r, 200);
	for (unsigned i = 0; i < n; i++) {
		if (r[i].type == LR_IMU_RAW) {
			CHECK(lr_dec_imu_raw(r[i].payload, r[i].len, &raw));
			CHECK(raw.gyro_settling == (raw.raw_seq < 59)); /* exactly the first 59 samples */
			settling += raw.gyro_settling;
		} else if (r[i].type == LR_IMU_PROC) {
			CHECK(lr_dec_imu_proc(r[i].payload, r[i].len, &p));
			/* groups 0..7 cover samples 0..63 and contain a settling one (56..58 are the last): gyro invalid; group 8 (64..71) is valid */
			CHECK(p.s.gyro_valid == (p.s.imu_seq >= 8) && p.s.accel_valid);
			if (!p.s.gyro_valid) {
				CHECK(r[i].payload[18] == 0x00 && r[i].payload[19] == 0x80); /* gyro x written as the invalid code 0x8000 */
			}
			procs++;
		}
	}
	CHECK(settling == 59 && procs == 9);
}

static void test_saturation(void)
{
	struct fx f;
	struct go_rec r[40];
	struct lr_imu_raw raw;
	struct lr_imu_proc p;
	struct imu_item a, y;
	unsigned n;

	fx_init(&f, GO_LOG_HIGHRES, 64, 64);
	feed(&f.g, 0, 3, 10, 10, true);
	a = item(GI_ST_ACCEL, MT(3), 32767, 0, 0, READ0); /* one clipped accelerometer axis */
	y = item(GI_ST_GYRO, MT(3), 5, 0, 0, READ0);
	go_on_imu_item(&f.g, &a, 3);
	go_on_imu_item(&f.g, &y, 3);
	feed(&f.g, 4, 4, 10, 10, false);
	n = pop_rec(&f, r, 40);
	CHECK(n == 9);
	CHECK(lr_dec_imu_raw(r[3].payload, r[3].len, &raw) && raw.saturated && lr_dec_imu_raw(r[2].payload, r[2].len, &raw) && !raw.saturated);
	CHECK(lr_dec_imu_proc(r[8].payload, r[8].len, &p) && p.s.accel_sat && !p.s.gyro_sat);
	/* the mean of the group: (7 x 10 + 32767) / 8 = 4104.6 -> 4105 counts x 488 ug = 2003.2 -> 2003 mg on X */
	CHECK(p.s.accel_mg[0] == 2003);
	a = item(GI_ST_ACCEL, MT(8), 5, 0, 0, READ0);
	y = item(GI_ST_GYRO, MT(8), -32768, 0, 0, READ0);
	go_on_imu_item(&f.g, &a, 9);
	go_on_imu_item(&f.g, &y, 9);
	n = pop_rec(&f, r, 40);
	CHECK(n == 1 && lr_dec_imu_raw(r[0].payload, r[0].len, &raw) && raw.saturated); /* -32768 counts as clipped too */
}

static void test_pairing_faults(void)
{
	struct fx f;
	struct go_rec r[40];
	struct lr_mark m;
	struct lr_imu_raw raw;
	struct imu_item a, y, ts;
	unsigned n;

	fx_init(&f, GO_LOG_HIGHRES, 64, 64);
	feed(&f.g, 0, 2, 1, 1, true);
	/* a gyro word without its accelerometer word: the next accelerometer word (sample 3) is 2 periods away, not a partner */
	y = item(GI_ST_GYRO, MT(2), 7, 7, 7, READ0);
	go_on_imu_item(&f.g, &y, 3);
	a = item(GI_ST_ACCEL, MT(3), 8, 8, 8, READ0);
	go_on_imu_item(&f.g, &a, 4);
	CHECK(f.g.st.unpaired_words == 1 && f.g.have_pend);
	y = item(GI_ST_GYRO, MT(3), 8, 8, 8, READ0);
	go_on_imu_item(&f.g, &y, 4);
	n = pop_rec(&f, r, 40);
	CHECK(n == 3); /* pairs 0, 1 and the pair of sample 3, which carries the NEXT raw sequence number 2 */
	CHECK(lr_dec_imu_raw(r[2].payload, r[2].len, &raw) && raw.raw_seq == 2 && raw.accel[0] == 8);

	/* lost words: a timestamp word that reports 3 lost words = 2 samples (3 + 1) / 2: marker, and the raw sequence jumps by 2 */
	ts = item(GI_ST_TIMESTAMP, TS_MT + 8 * 47998, 0, 0, 0, READ0);
	ts.lost = 3;
	go_on_imu_item(&f.g, &ts, 10);
	n = pop_rec(&f, r, 40);
	CHECK(n == 1 && r[0].type == LR_MARK && lr_dec_mark(r[0].payload, r[0].len, &m));
	CHECK(m.kind == LR_MARK_IMU_GAP && m.source == LR_SRC_IMU_RAW && m.first_seq == 3 && m.count == 2 && m.clock_epoch == 0x5A);
	CHECK(f.g.st.proc_discarded == 1 && f.g.acc_n == 0); /* the processed group that spans the gap is dropped */
	feed(&f.g, 10, 1, 4, 4, false);
	n = pop_rec(&f, r, 40);
	CHECK(n == 1 && lr_dec_imu_raw(r[0].payload, r[0].len, &raw) && raw.raw_seq == 5);

	/* FIFO overflow flag: a marker, the waiting word is dropped, and the next raw record says OverflowBefore */
	a = item(GI_ST_ACCEL, MT(20), 1, 1, 1, READ0);
	go_on_imu_item(&f.g, &a, 20); /* waits */
	a = item(GI_ST_ACCEL, MT(30), 2, 2, 2, READ0);
	a.flags |= IMU_ITEM_AFTER_OVERFLOW;
	go_on_imu_item(&f.g, &a, 30);
	y = item(GI_ST_GYRO, MT(30), 2, 2, 2, READ0);
	go_on_imu_item(&f.g, &y, 30);
	n = pop_rec(&f, r, 40);
	CHECK(n == 2 && r[0].type == LR_MARK && lr_dec_mark(r[0].payload, r[0].len, &m) && m.kind == LR_MARK_IMU_FIFO_OVERFLOW && m.first_seq == 6 && m.count == 0);
	CHECK(lr_dec_imu_raw(r[1].payload, r[1].len, &raw) && raw.overflow_before && raw.raw_seq == 6);
	feed(&f.g, 40, 1, 3, 3, false);
	n = pop_rec(&f, r, 40);
	CHECK(n == 1 && lr_dec_imu_raw(r[0].payload, r[0].len, &raw) && !raw.overflow_before); /* only the one record */
}

static void test_untimed(void)
{
	struct fx f;
	struct go_rec r[40];
	struct lr_imu_raw raw;
	unsigned n;

	/* Items with no read time (the bus gave no clock): the estimator never gets an observation, nothing can be placed. The raw record says Untimed with
	 * sample_us 0, no processed sample is made, the CAN side stays quiet. */
	fx_init(&f, GO_LOG_HIGHRES, 64, 64);
	{
		struct imu_item ts = item(GI_ST_TIMESTAMP, TS_MT, 0, 0, 0, 0);

		ts.read_us = READ0; /* a read time without its valid flag is not a read time */
		go_on_imu_item(&f.g, &ts, 0);
		CHECK(f.g.st.place_obs == 0);
	}
	for (unsigned i = 0; i < 8; i++) {
		struct imu_item a = item(GI_ST_ACCEL, MT(i), 1, 2, 3, 0), y = item(GI_ST_GYRO, MT(i), 4, 5, 6, 0);

		go_on_imu_item(&f.g, &a, i);
		go_on_imu_item(&f.g, &y, i);
	}
	n = pop_rec(&f, r, 40);
	CHECK(n == 8 && lr_dec_imu_raw(r[3].payload, r[3].len, &raw) && raw.untimed && raw.sample_us == 0 && raw.raw_seq == 3);
	CHECK(f.g.st.proc_samples == 0 && spsc_count(&f.can) == 0 && f.g.st.untimed_pairs == 8);
}

static void test_placement_rate(void)
{
	struct fx f;
	struct imu_item ts;

	fx_init(&f, GO_LOG_OFF, 8, 8);
	ts = item(GI_ST_TIMESTAMP, TS_MT, 0, 0, 0, READ0);
	go_on_imu_item(&f.g, &ts, 0);
	ts = item(GI_ST_TIMESTAMP, TS_MT + 400000, 0, 0, 0, READ0 + 10000); /* 10 ms later: not an observation (one per 100 ms) */
	go_on_imu_item(&f.g, &ts, 0);
	CHECK(f.g.st.place_obs == 1);
	ts = item(GI_ST_TIMESTAMP, TS_MT + 4000000, 0, 0, 0, READ0 + 100000); /* exactly 100 ms later */
	go_on_imu_item(&f.g, &ts, 0);
	CHECK(f.g.st.place_obs == 2);
}

static struct gi_gnss_epoch epoch(uint8_t seq)
{
	struct gi_gnss_epoch e;

	memset(&e, 0, sizeof(e));
	e.nav_seq = seq;
	e.clock_epoch = 0x5A;
	e.pos_valid = true;
	e.lat_e7 = 473000000;
	e.lon_e7 = -1220000000;
	e.fix_type = 3;
	e.nav_time_valid = true;
	e.nav_time_us = 1000000u + seq * 100000u;
	e.speed_valid = true;
	e.speed_kmh_x100 = 3600;
	return e;
}

static void test_gnss(void)
{
	struct fx f;
	struct go_rec r[40];
	tcan_frame_t c[40];
	struct gi_gnss_epoch e, back;
	struct lr_mark m;
	bool inc;
	unsigned n;

	fx_init(&f, GO_LOG_HIGHRES, 64, 64);
	e = epoch(10);
	go_on_epoch(&f.g, &e, 100, 1100000);
	e = epoch(13); /* 11 and 12 never arrived */
	go_on_epoch(&f.g, &e, 300, 1300000);
	n = pop_rec(&f, r, 40);
	CHECK(n == 3 && r[0].type == LR_GNSS && r[1].type == LR_MARK && r[2].type == LR_GNSS);
	CHECK(lr_dec_gnss(r[0].payload, r[0].len, &back, &inc) && back.nav_seq == 10 && back.lat_e7 == 473000000 && back.speed_kmh_x100 == 3600 && !inc);
	CHECK(lr_dec_mark(r[1].payload, r[1].len, &m) && m.kind == LR_MARK_GNSS_MISSING && m.source == LR_SRC_GNSS && m.first_seq == 11 && m.count == 2);
	n = pop_can(&f, c, 40);
	CHECK(n == 10);
	for (unsigned i = 0; i < 5; i++) {
		CHECK(c[i].id == 0x510 + i && c[5 + i].id == 0x510 + i); /* the five frames in ID order, 0x514 last */
	}
	CHECK(c[0].data[6] == 10 && c[9].data[6] == 13); /* NavSeq */

	/* daily: at most one record per 1000 ms of the record's own t_ms: epochs 0, 10, 20 of 25 at exactly 100 ms */
	fx_init(&f, GO_LOG_DAILY, 64, 256);
	for (uint8_t i = 0; i < 25; i++) {
		e = epoch(i);
		go_on_epoch(&f.g, &e, 100u * i, 100000u * i);
	}
	n = pop_rec(&f, r, 40);
	CHECK(n == 3 && lr_dec_gnss(r[1].payload, r[1].len, &back, &inc) && back.nav_seq == 10 && lr_dec_gnss(r[2].payload, r[2].len, &back, &inc) && back.nav_seq == 20);
	CHECK(f.g.st.epochs == 25 && spsc_count(&f.can) == 125); /* the CAN side sends every epoch whatever the log keeps */

	/* jitter: the pass time of an epoch is 100 ms x i +4 (i divisible by 3) or -4 ms. The 10th epoch comes 992 ms after the first (996 - 4): too early, the
	 * 11th (1096) is kept; epoch 21 (2104) is 1008 ms later, kept; no two kept records closer than 1000 ms (the checker allows 998). Counting every 10th
	 * would have kept epoch 10 at 992 ms and failed that check on a real bus. */
	fx_init(&f, GO_LOG_DAILY, 64, 256);
	for (uint8_t i = 0; i < 25; i++) {
		e = epoch(i);
		go_on_epoch(&f.g, &e, 100u * i + ((i % 3u) == 0u ? 4u : 0u) - ((i % 3u) == 0u ? 0u : 4u), 100000u * i);
	}
	n = pop_rec(&f, r, 40);
	CHECK(n == 3 && lr_dec_gnss(r[0].payload, r[0].len, &back, &inc) && back.nav_seq == 0 && lr_dec_gnss(r[1].payload, r[1].len, &back, &inc) && back.nav_seq == 11 &&
		  lr_dec_gnss(r[2].payload, r[2].len, &back, &inc) && back.nav_seq == 21);
	CHECK(r[1].t_ms == 1096 && r[2].t_ms == 2104 && r[1].t_ms - r[0].t_ms >= 1000 && r[2].t_ms - r[1].t_ms >= 1000);
}

static void test_can_all_or_none(void)
{
	struct fx f;
	struct gi_gnss_epoch e = epoch(1);
	tcan_frame_t c[16];

	fx_init(&f, GO_LOG_OFF, 8, 8);
	go_on_epoch(&f.g, &e, 0, 0); /* 5 frames fit */
	e = epoch(2);
	go_on_epoch(&f.g, &e, 100, 100000); /* 5 more do not fit in 8: none of them goes, never a partial epoch */
	CHECK(spsc_count(&f.can) == 5 && f.g.st.can_frames_dropped == 5);
	CHECK(pop_can(&f, c, 16) == 5 && c[4].id == 0x514 && c[4].data[6] == 1);
}

static void test_record_drops(void)
{
	struct fx f;
	struct go_rec r[16];
	struct lr_mark m;
	struct lr_imu_raw raw;
	unsigned n;

	/* A full record ring (a stalled card) drops the NEWEST records, counts them per source, and the next record that fits is preceded by a marker. */
	fx_init(&f, GO_LOG_HIGHRES, 4, 256);
	feed(&f.g, 0, 7, 5, 5, true); /* raw 0..6: 0..3 fit, 4, 5, 6 are dropped */
	CHECK(f.g.st.rec_dropped[GO_SRC_RAW] == 3 && spsc_count(&f.recs) == 4);
	n = pop_rec(&f, r, 16);
	CHECK(n == 4 && lr_dec_imu_raw(r[3].payload, r[3].len, &raw) && raw.raw_seq == 3);
	feed(&f.g, 7, 1, 5, 5, false); /* the 8th pair: its raw record, then the group's processed record */
	n = pop_rec(&f, r, 16);
	CHECK(n == 3 && r[0].type == LR_MARK && lr_dec_mark(r[0].payload, r[0].len, &m));
	CHECK(m.kind == LR_MARK_LOG_DROPPED && m.source == LR_SRC_IMU_RAW && m.first_seq == 4 && m.count == 3 && m.clock_epoch == 0x5A);
	CHECK(r[1].type == LR_IMU_RAW && lr_dec_imu_raw(r[1].payload, r[1].len, &raw) && raw.raw_seq == 7 && r[2].type == LR_IMU_PROC);
	/* and only once */
	feed(&f.g, 8, 1, 5, 5, false);
	n = pop_rec(&f, r, 16);
	CHECK(n == 1 && r[0].type == LR_IMU_RAW);
	/* a marker that does not fit keeps the note and loses the record too, so the count stays right */
	fx_init(&f, GO_LOG_HIGHRES, 2, 256);
	feed(&f.g, 0, 4, 5, 5, true); /* raw 0, 1 fit; 2, 3 dropped */
	CHECK(f.g.st.rec_dropped[GO_SRC_RAW] == 2 && f.g.drop[GO_SRC_RAW].first_seq == 2);
	feed(&f.g, 4, 1, 5, 5, false); /* the ring is still full: not even the marker fits, this record is lost too, the first sequence stays 2 */
	CHECK(f.g.st.rec_dropped[GO_SRC_RAW] == 3 && f.g.drop[GO_SRC_RAW].count == 3 && f.g.drop[GO_SRC_RAW].first_seq == 2);
	CHECK(pop_rec(&f, r, 1) == 1); /* one free slot: the marker fits, the record after it does not */
	feed(&f.g, 5, 1, 5, 5, false);
	CHECK(f.g.st.rec_dropped[GO_SRC_RAW] == 4 && f.g.drop[GO_SRC_RAW].count == 1 && f.g.drop[GO_SRC_RAW].first_seq == 5);
	n = pop_rec(&f, r, 16);
	CHECK(n == 2 && r[1].type == LR_MARK && lr_dec_mark(r[1].payload, r[1].len, &m) && m.kind == LR_MARK_LOG_DROPPED && m.first_seq == 2 && m.count == 3);
	/* the drop of one source does not mark another */
	CHECK(f.g.drop[GO_SRC_GNSS].count == 0 && f.g.drop[GO_SRC_PROC].count == 0);
}

static void make_locked_tb(struct gi_tb *tb);

static void test_pairing_order(void)
{
	struct fx f;
	struct go_rec r[8];
	struct lr_imu_raw raw;
	struct imu_item a, y;

	/* the gyroscope word arrives first: the record still has the accelerometer counts in the accelerometer fields */
	fx_init(&f, GO_LOG_HIGHRES, 16, 16);
	feed(&f.g, 0, 0, 0, 0, true);
	y = item(GI_ST_GYRO, MT(4), 70, 71, 72, READ0);
	a = item(GI_ST_ACCEL, MT(4), 80, 81, 82, READ0);
	go_on_imu_item(&f.g, &y, 4);
	go_on_imu_item(&f.g, &a, 4);
	CHECK(pop_rec(&f, r, 8) == 1 && lr_dec_imu_raw(r[0].payload, r[0].len, &raw) && raw.accel[0] == 80 && raw.accel[2] == 82 && raw.gyro[0] == 70 && raw.gyro[2] == 72);

	/* an untimed word and a timed word never pair, however close */
	fx_init(&f, GO_LOG_HIGHRES, 16, 16);
	a = item(GI_ST_ACCEL, 0, 1, 1, 1, 0);
	a.timed = false;
	y = item(GI_ST_GYRO, MT(5), 2, 2, 2, READ0);
	go_on_imu_item(&f.g, &a, 5);
	go_on_imu_item(&f.g, &y, 5);
	CHECK(f.g.st.unpaired_words == 1 && spsc_count(&f.recs) == 0 && f.g.have_pend);
}

static void test_freq_fine(void)
{
	struct fx f;
	struct go_rec r[16];
	struct lr_imu_raw raw;

	/* INTERNAL_FREQ_FINE +100: 1 + 0.0015 x 100 = 1.15, so a sensor tick is 25 / 1.15 = 21.7 us. Sample 7 sits (4 335 986 - 4 000 000) mticks after
	 * the timestamp word: x0 = (4 000 000 x 250 + 5 750) / 11 500 = 86 957 sensor us, x7 = 94 261, difference 7 304 (not 8 400 as with FINE 0). */
	fx_init(&f, GO_LOG_HIGHRES, 16, 16);
	go_set_freq_fine(&f.g, 100);
	feed(&f.g, 0, 8, 1, 1, true);
	CHECK(pop_rec(&f, r, 16) == 9 && lr_dec_imu_raw(r[7].payload, r[7].len, &raw) && raw.sample_us == 4997500u + 7304u);
}

static void test_mean_rounding(void)
{
	struct fx f;
	struct go_rec r[16];
	struct lr_imu_proc p;

	/* four pairs of 1023 counts and four of 1024: the mean is 1023.5, which rounds to 1024 = 499.7 -> 500 mg (1023 would give 499.2 -> 499) */
	fx_init(&f, GO_LOG_HIGHRES, 16, 16);
	{
		struct imu_item ts = item(GI_ST_TIMESTAMP, TS_MT, 0, 0, 0, READ0);

		go_on_imu_item(&f.g, &ts, 0);
	}
	for (unsigned i = 0; i < 8; i++) {
		struct imu_item a = item(GI_ST_ACCEL, MT(i), i < 4 ? 1023 : 1024, 0, 0, READ0), y = item(GI_ST_GYRO, MT(i), i < 4 ? -1 : 0, 0, 0, READ0);

		go_on_imu_item(&f.g, &a, i);
		go_on_imu_item(&f.g, &y, i);
	}
	CHECK(pop_rec(&f, r, 16) == 9 && lr_dec_imu_proc(r[8].payload, r[8].len, &p) && p.s.accel_mg[0] == 500);
	/* the gyro mean is -4/8 = -0.5 -> -1 count (away from zero) = -0.07 dps = -1 in 0.1 dps (70 mdps rounds to 0.7 -> 1) */
	CHECK(p.s.gyro_dps_x10[0] == -1);
}

static void test_first_period_small_time(void)
{
	struct fx f;
	struct go_rec r[16];
	struct lr_imu_proc p;

	/* sample times near zero: the first processed sample still has no period (nothing before it), however small its time is */
	fx_init(&f, GO_LOG_HIGHRES, 16, 16);
	{
		struct imu_item ts = item(GI_ST_TIMESTAMP, TS_MT, 0, 0, 0, 3000u); /* y0 = 3 000 - 2 500 = 500 */

		go_on_imu_item(&f.g, &ts, 0);
	}
	for (unsigned i = 0; i < 8; i++) {
		struct imu_item a = item(GI_ST_ACCEL, MT(i), 1, 1, 1, 3000u), y = item(GI_ST_GYRO, MT(i), 1, 1, 1, 3000u);

		go_on_imu_item(&f.g, &a, i);
		go_on_imu_item(&f.g, &y, i);
	}
	CHECK(pop_rec(&f, r, 16) == 9 && lr_dec_imu_proc(r[8].payload, r[8].len, &p) && p.sample_us == 500u + 4200u && p.period_us == GI_U16_INVALID);
}

static void test_mode_off_and_holdover(void)
{
	struct fx f;
	struct gi_tb tb;
	struct go_health_in h;
	struct go_rec r[8], fs[3];
	struct lr_time t;
	struct lr_health lh;
	tcan_frame_t c[4];

	memset(&h, 0, sizeof(h));
	make_locked_tb(&tb);
	gi_tb_on_time_msg(&tb, 2080000, S0 + 2, 0, false); /* a third edge: from then on the skew is learned and the uncertainty grows at 2 ppm */
	CHECK(gi_tb_on_edge(&tb, 3000000) == GI_EDGE_LABELLED);
	/* mode off: nothing in the record ring, the two health frames still go to the bus */
	fx_init(&f, GO_LOG_OFF, 8, 8);
	go_on_second(&f.g, &tb, &h, 10, 2500000);
	CHECK(spsc_count(&f.recs) == 0 && pop_can(&f, c, 4) == 2);
	/* locked, 1 s after the last edge, perfect clocks: uncertainty = floor 2 us + 1 s x 2 ppm = 4 us, rounded UP to one 10 us step */
	fx_init(&f, GO_LOG_HIGHRES, 8, 8);
	go_on_second(&f.g, &tb, &h, 10, 4000000);
	CHECK(pop_rec(&f, r, 8) == 2 && lr_dec_time(r[0].payload, r[0].len, &t) && t.sync_state == 1 && t.time_unc_10us == 1);
	/* holdover 1 300 s after the last edge (3 000 000): 2 us + 1 300 s x 2 ppm = 2 602 us = 261 steps, sent as 254 ("2540 us or more"), not wrapped to 5 */
	go_on_second(&f.g, &tb, &h, 20, 3000000u + 1300000000u);
	CHECK(pop_rec(&f, r, 8) == 2 && lr_dec_time(r[0].payload, r[0].len, &t) && t.sync_state == 2 && t.time_valid && !t.pps_valid && t.time_unc_10us == 254);
	/* and the last edge stays in the record: the offline model needs it */
	CHECK(t.pps_capture_us == 3000000u && t.unix_sec == S0 + 2);
	(void)pop_can(&f, c, 4);
	(void)fs;
	/* the health record carries the records this layer dropped: 3 raw records lost to a full ring */
	fx_init(&f, GO_LOG_HIGHRES, 4, 8);
	feed(&f.g, 0, 7, 5, 5, true);
	(void)pop_rec(&f, r, 8);
	go_on_second(&f.g, &tb, &h, 30, 4000000);
	CHECK(pop_rec(&f, r, 8) >= 2);
	for (int i = 0; i < 8; i++) {
		if (r[i].type == LR_HEALTH) {
			CHECK(lr_dec_health(r[i].payload, r[i].len, &lh) && lh.log_dropped == 3);
		}
	}
}

static void make_locked_tb(struct gi_tb *tb)
{
	struct gi_tb_params p;

	gi_tb_params_default(&p);
	gi_tb_init(tb, &p, 0x5A);
	gi_tb_on_time_msg(tb, 80000, S0, 0, false);
	CHECK(gi_tb_on_edge(tb, 1000000) == GI_EDGE_LABELLED);
	gi_tb_on_time_msg(tb, 1080000, S0 + 1, 0, false);
	CHECK(gi_tb_on_edge(tb, 2000000) == GI_EDGE_LABELLED);
}

static void test_second_and_file_start(void)
{
	struct fx f;
	struct gi_tb tb, tb0;
	struct gi_tb_params p;
	struct go_health_in h;
	struct go_rec r[8], fs[3];
	tcan_frame_t c[8];
	struct lr_time t;
	struct lr_health lh;
	struct lr_header hd;
	struct lr_cal cal;
	unsigned n;

	fx_init(&f, GO_LOG_HIGHRES, 16, 16);
	make_locked_tb(&tb);
	memset(&h, 0, sizeof(h));
	h.gnss_state = 3;
	h.imu_state = 2;
	h.imu_dropped = 0x0102;
	h.fifo_overflow = 3;
	h.queue_overflow = 4;
	h.gnss_comm_err = 5;
	h.imu_comm_err = 6;
	h.can_tx_dropped = 7;
	h.reset_count = 1;
	h.cal_valid = true;
	h.imu_stale = true;
	go_on_second(&f.g, &tb, &h, 2500, 2500000);
	n = pop_rec(&f, r, 8);
	CHECK(n == 2 && r[0].type == LR_TIME && r[1].type == LR_HEALTH && r[0].t_ms == 2500);
	CHECK(lr_dec_time(r[0].payload, r[0].len, &t) && t.clock_epoch == 0x5A && t.sync_state == 1 && t.pps_valid && t.time_valid);
	CHECK(t.pps_capture_us == 2000000u && t.unix_sec == S0 + 1 && t.write_us == 2500000u && t.time_unc_10us < 254 && t.skew_ppb != INT32_MIN);
	CHECK(lr_dec_health(r[1].payload, r[1].len, &lh) && lh.gnss_state == 3 && lh.imu_state == 2 && lh.imu_dropped == 0x0102 && lh.fifo_overflow == 3 &&
		  lh.queue_overflow == 4 && lh.gnss_comm_err == 5 && lh.imu_comm_err == 6 && lh.can_tx_dropped == 7 && lh.reset_count == 1 && lh.log_dropped == 0);
	n = pop_can(&f, c, 8);
	CHECK(n == 2 && c[0].id == 0x5E0 && c[1].id == 0x5E1);
	CHECK(c[0].dlc == 8 && c[1].dlc == 8); /* a frame of another length is counted bad by every receiver */
	CHECK(c[0].data[2] == 0x0A); /* CalValid bit 1, ImuStale bit 3 */
	CHECK(c[0].data[0] == 0x01 && c[0].data[1] == 0x23); /* schema 1.0: major in bits 0-3; GnssState 3 | ImuState 2 << 4 */
	CHECK(c[1].data[0] == 0x02 && c[1].data[1] == 0x01 && c[1].data[2] == 3 && c[1].data[3] == 4 && c[1].data[4] == 5 && c[1].data[5] == 6 && c[1].data[6] == 7 && c[1].data[7] == 1);

	/* NoTime: nothing locked yet. The record still goes out, with the invalid codes. */
	gi_tb_params_default(&p);
	gi_tb_init(&tb0, &p, 0x5A);
	go_on_second(&f.g, &tb0, &h, 3000, 3000000);
	n = pop_rec(&f, r, 8);
	CHECK(n == 2 && lr_dec_time(r[0].payload, r[0].len, &t) && t.sync_state == 0 && !t.time_valid && !t.pps_valid && t.time_unc_10us == 255 && t.unix_sec == 0xFFFFFFFFu &&
		  t.pps_capture_us == 0 && t.skew_ppb == INT32_MIN && t.pps_jitter_us == 255 && t.holdover_age_s == 255);
	CHECK(pop_can(&f, c, 8) == 2 && c[0].data[5] == 255 && c[0].data[6] == 255); /* HoldoverAgeS 255 = never locked, PpsJitterUs 255 = unknown */

	/* file start: header, calibration, time; daily flag, range, exact period */
	go_set_mode(&f.g, GO_LOG_OFF);
	CHECK(go_file_start(&f.g, &tb, true, true, 4000, 4000000, fs) == 3);
	CHECK(fs[0].type == LR_HEADER && fs[1].type == LR_CAL && fs[2].type == LR_TIME && fs[0].t_ms == 4000);
	CHECK(lr_dec_header(fs[0].payload, fs[0].len, &hd) && hd.format_version == 2 && hd.thinned_daily && !hd.raw_imu_logged && hd.continued && hd.clock_epoch == 0x5A &&
		  hd.imu_odr_hz == 833 && hd.gnss_rate_hz == 10 && hd.imu_proc_rate_hz == 104 && hd.imu_model == LR_IMU_ISM330DHCX && hd.sync_state == 1);
	CHECK(hd.unix_sec == S0 + 3 && hd.us_in_sec == 0); /* 4 000 000 us is 2 s after the edge at 2 000 000, which stamps S0 + 1: second S0 + 3, 0 us in it */
	CHECK(lr_dec_cal(fs[1].payload, fs[1].len, &cal) && cal.accel_fs_g == 16 && cal.gyro_fs_dps == 2000 && cal.odr_hz == 833 && cal.period_mticks == 47998 &&
		  cal.quality == LR_Q_NONE && !cal.cal_applied && !cal.cal_valid);
	CHECK(cal.gyro_bias_cdps[0] == INT16_MIN && cal.gyro_bias_cdps[1] == INT16_MIN && cal.gyro_bias_cdps[2] == INT16_MIN); /* no bias was subtracted: unknown, not 0.00 */
	CHECK(spsc_count(&f.recs) == 0 && spsc_count(&f.can) == 0); /* file start only fills the caller's array */
}

static void test_range_parameter(void)
{
	struct fx f;
	struct go_cfg c;
	struct go_rec r[40], fs[3];
	struct gi_tb tb;
	struct gi_tb_params p;
	struct lr_cal cal;
	struct lr_imu_proc pr;
	struct go g2;

	/* one parameter: +-8 g and +-1000 dps. 4096 counts x 244 ug = 999.4 mg -> 999; 1000 counts x 35 mdps = 35.0 dps -> 350. The cal record says the same. */
	fx_init(&f, GO_LOG_HIGHRES, 64, 64);
	c = f.g.cfg;
	c.accel_fs_g = 8;
	c.gyro_fs_dps = 1000;
	go_init(&g2, &c, &f.recs, &f.can, 0x5A);
	CHECK(g2.settle_left == 59); /* the gyro start-up mask is armed by go_init: 70 ms x 833 Hz */
	go_set_mode(&g2, GO_LOG_HIGHRES);
	g2.settle_left = 0;
	feed(&g2, 0, 8, 4096, 1000, true);
	(void)pop_rec(&f, r, 40);
	feed(&g2, 8, 8, 4096, 1000, false);
	{
		unsigned n = pop_rec(&f, r, 40);

		CHECK(n == 9 && lr_dec_imu_proc(r[8].payload, r[8].len, &pr) && pr.s.accel_mg[0] == 999 && pr.s.gyro_dps_x10[0] == 350);
	}
	gi_tb_params_default(&p);
	gi_tb_init(&tb, &p, 1);
	(void)go_file_start(&g2, &tb, false, false, 0, 0, fs);
	CHECK(lr_dec_cal(fs[1].payload, fs[1].len, &cal) && cal.accel_fs_g == 8 && cal.gyro_fs_dps == 1000);
	/* a range the log refuses (the CAN schema stops at +-3276.7 dps) writes no calibration record */
	c.gyro_fs_dps = 4000;
	go_init(&g2, &c, &f.recs, &f.can, 1);
	(void)go_file_start(&g2, &tb, false, false, 0, 0, fs);
	CHECK(fs[1].len == 0);
}

static void test_sync(void)
{
	struct fx f;
	struct gi_tb tb, tb0;
	struct gi_tb_params p;
	tcan_frame_t c[8], fu;
	struct gi_sync_pair pr;
	struct gi_sync_rx rx;

	fx_init(&f, GO_LOG_OFF, 8, 16);
	make_locked_tb(&tb); /* two accepted edges: tb.edges == 2 */
	CHECK(tb.edges == 2);
	go_sync_service(&f.g, &tb, 2010000);
	CHECK(spsc_count(&f.can) == 1 && f.g.sync.awaiting && f.g.sync.seq == 1 && f.g.st.sync_started == 1);
	CHECK(pop_can(&f, c, 8) == 1 && c[0].id == 0x500 && c[0].data[0] == 1 && c[0].data[1] == 0x5A && (c[0].data[2] & 7) == 1 /* Locked */);
	CHECK(!go_sync_followup(&f.g, 2011000, &fu)); /* no stamp yet */
	go_sync_service(&f.g, &tb, 2012000); /* still waiting: no second pair */
	CHECK(spsc_count(&f.can) == 0 && f.g.st.sync_started == 1);
	go_sync_tx_done(&f.g, f.g.sync.seq, 2013000); /* the controller reports the 0x500 sent at 2 013 000 (end of frame) */
	CHECK(go_sync_followup(&f.g, 2014000, &fu));
	/* SyncTxUs = 2 013 000 - 240 = 2 012 760 = 0x001EB658, lag to the PPS capture at 2 000 000 = 12 760 = 0x31D8 */
	CHECK(fu.id == 0x501 && fu.data[0] == 1 && fu.data[1] == 0x5A);
	CHECK(fu.data[2] == 0x58 && fu.data[3] == 0xB6 && fu.data[4] == 0x1E && fu.data[5] == 0x00 && fu.data[6] == 0xD8 && fu.data[7] == 0x31);
	CHECK(!go_sync_followup(&f.g, 2015000, &fu) && !f.g.sync.awaiting && f.g.st.sync_followed == 1); /* once */
	/* the receiver side decodes the pair back to the same numbers (frames as they went on the bus) */
	gi_sync_rx_init(&rx);
	{
		tcan_frame_t s500, s501;

		fx_init(&f, GO_LOG_OFF, 8, 16);
		go_sync_service(&f.g, &tb, 2010000);
		(void)pop_can(&f, &s500, 1);
		go_sync_tx_done(&f.g, f.g.sync.seq, 2013000);
		CHECK(go_sync_followup(&f.g, 2014000, &s501));
		CHECK(!gi_sync_rx_feed(&rx, &s500, 1, &pr) && gi_sync_rx_feed(&rx, &s501, 2, &pr));
		CHECK(pr.sync_seq == 1 && pr.sync_tx_us == 2012760u && pr.pps_valid && pr.pps_capture_us == 2000000u && pr.state == 1);
	}

	/* no new edge: no new pair before the 1.1 s fallback, however long since the last one (0.69 s here) */
	fx_init(&f, GO_LOG_OFF, 8, 16);
	go_sync_service(&f.g, &tb, 2010000);
	go_sync_tx_done(&f.g, f.g.sync.seq, 2013000);
	go_sync_tx_done(&f.g, f.g.sync.seq, 2099000); /* a second report for the same frame is ignored */
	CHECK(go_sync_followup(&f.g, 2100000, &fu) && fu.data[2] == 0x58 && fu.data[3] == 0xB6);
	(void)pop_can(&f, c, 8);
	go_sync_service(&f.g, &tb, 2700000);
	CHECK(spsc_count(&f.can) == 0 && f.g.st.sync_started == 1);

	/* a new PPS edge starts the next pair only after the minimum gap (a glitch pair 100 ms later does not) */
	fx_init(&f, GO_LOG_OFF, 8, 16);
	go_sync_service(&f.g, &tb, 2010000);
	go_sync_tx_done(&f.g, f.g.sync.seq, 2013000);
	CHECK(go_sync_followup(&f.g, 2014000, &fu));
	(void)pop_can(&f, c, 8);
	tb.edges++; /* an edge at ~2 100 000: 90 ms after the last pair started */
	go_sync_service(&f.g, &tb, 2100000);
	CHECK(spsc_count(&f.can) == 0 && f.g.st.sync_started == 1);
	tb.edges++;
	go_sync_service(&f.g, &tb, 3012000); /* the next second's edge */
	CHECK(spsc_count(&f.can) == 1 && f.g.sync.seq == 2 && f.g.st.sync_started == 2);

	/* no stamp ever comes (the frame was lost): the follow-up path gives up after 0.5 s and the service starts another pair when it is due */
	CHECK(!go_sync_followup(&f.g, 3012000 + 400000, &fu) && f.g.sync.awaiting);
	CHECK(!go_sync_followup(&f.g, 3012000 + 500001, &fu) && !f.g.sync.awaiting && f.g.st.sync_given_up == 1);

	/* TCAN-75: a 0x500 stuck in a transmit mailbox (no ACK) is sent only after its pair was given up and the next one started: its report must not
	 * stamp the new pair. */
	fx_init(&f, GO_LOG_OFF, 8, 16);
	go_sync_service(&f.g, &tb, 2010000); /* seq 1 */
	go_sync_service(&f.g, &tb, 2010000 + 1100000); /* given up, seq 2 */
	CHECK(f.g.sync.seq == 2 && f.g.sync.awaiting && f.g.st.sync_given_up == 1);
	go_sync_tx_done(&f.g, 1, 3111000); /* the old seq 1 frame finally left */
	CHECK(!go_sync_followup(&f.g, 3111500, &fu));
	go_sync_tx_done(&f.g, 2, 3112000);
	CHECK(go_sync_followup(&f.g, 3113000, &fu) && fu.data[0] == 2);

	/* a lag over 65 534 us is sent as "no PPS": PpsLagUs 0xFFFF (stamp 70 ms after the capture at 2 000 000) */
	fx_init(&f, GO_LOG_OFF, 8, 16);
	go_sync_service(&f.g, &tb, 2010000);
	go_sync_tx_done(&f.g, f.g.sync.seq, 2070240); /* + 70 000 us after the capture */
	CHECK(go_sync_followup(&f.g, 2071000, &fu) && fu.data[6] == 0xFF && fu.data[7] == 0xFF);

	/* no PPS at all: the fallback sends a pair every 1.1 s, in state NoTime with PpsValid 0 and the invalid second */
	gi_tb_params_default(&p);
	gi_tb_init(&tb0, &p, 0x5A);
	fx_init(&f, GO_LOG_OFF, 8, 16);
	go_sync_service(&f.g, &tb0, 500000); /* the very first call sends at once */
	CHECK(pop_can(&f, c, 8) == 1 && (c[0].data[2] & 0x1F) == 0 && c[0].data[3] == 255 && c[0].data[4] == 0xFF && c[0].data[7] == 0xFF);
	go_sync_tx_done(&f.g, f.g.sync.seq, 501000);
	CHECK(go_sync_followup(&f.g, 502000, &fu) && fu.data[6] == 0xFF && fu.data[7] == 0xFF);
	go_sync_service(&f.g, &tb0, 500000 + 1099999);
	CHECK(spsc_count(&f.can) == 0);
	go_sync_service(&f.g, &tb0, 500000 + 1100000);
	CHECK(spsc_count(&f.can) == 1);
}

/* A whole log through the real line format: header, file-start records, a CAN line, the stream with a forced drop. */
static int write_log(const char *path)
{
	FILE *fp = fopen(path, "w");
	struct fx f;
	struct gi_tb tb;
	struct go_rec fs[3], r;
	struct go_health_in h;
	char line[LR_LINE_MAX];

	if (fp == NULL) {
		return 1;
	}
	fprintf(fp, "t_ms,dir,id,dlc,data\n0,NOTE,,,mode=high-res\n");
	fx_init(&f, GO_LOG_HIGHRES, 16, 256);
	make_locked_tb(&tb);
	(void)go_file_start(&f.g, &tb, false, false, 1, 3000000, fs);
	for (int i = 0; i < 3; i++) {
		size_t n = lr_format_line(line, sizeof(line), fs[i].t_ms, fs[i].type, fs[i].payload, fs[i].len);

		fwrite(line, 1, n, fp);
	}
	memset(&h, 0, sizeof(h));
	for (unsigned pass = 0; pass < 6; pass++) {
		/* 2 groups of 8 pairs per pass; the ring (16) is drained only on passes 0, 1, 4, 5: passes 2 and 3 overflow it (a stalled card) */
		feed(&f.g, pass * 16, 16, 100, 100, pass == 0);
		go_on_second(&f.g, &tb, &h, ((pass * 16u + 15u) * 12u) / 10u, 3000000u + pass * 20000u);
		if (pass != 2 && pass != 3) {
			while (spsc_pop(&f.recs, &r)) {
				size_t n = lr_format_line(line, sizeof(line), r.t_ms, r.type, r.payload, r.len);

				fwrite(line, 1, n, fp);
			}
		}
	}
	return fclose(fp) != 0;
}

int main(int argc, char **argv)
{
	if (argc == 3 && strcmp(argv[1], "--write-log") == 0) {
		return write_log(argv[2]);
	}
	test_conversions();
	test_states();
	test_pairing_and_processing();
	test_anchor_cadence();
	test_daily_thinning();
	test_gyro_settling();
	test_saturation();
	test_pairing_faults();
	test_pairing_order();
	test_freq_fine();
	test_mean_rounding();
	test_first_period_small_time();
	test_mode_off_and_holdover();
	test_untimed();
	test_placement_rate();
	test_gnss();
	test_can_all_or_none();
	test_record_drops();
	test_second_and_file_start();
	test_range_parameter();
	test_sync();
	printf("%d checks, %d failures\n", l_checks, l_failures);
	return l_failures != 0;
}

/*******************************************************
 * @file gpsimu_out.c
 * @brief Output side of the DataLogger GPS/IMU layer (TCAN-49). See gpsimu_out.h. Host tested, never run on hardware.
 *******************************************************/
#include "gpsimu_out.h"

#include <string.h>

#define PERIOD_833_MTICKS 47998u /* gi_st_period_mticks(8): half of it is the pairing tolerance */

/*******************************************************
 * Helpers
 *******************************************************/
void go_cfg_default(struct go_cfg *c)
{
	struct imu_config ic;

	imu_config_default(&ic);
	c->accel_fs_g = ic.accel_fs_g;
	c->gyro_fs_dps = ic.gyro_fs_dps;
	c->gnss_rate_hz = 10;
}

static int16_t clamp16(int64_t v)
{
	return v > 32767 ? (int16_t)32767 : v < -32767 ? (int16_t)-32767 : (int16_t)v; /* -32768 is the invalid code, never a value */
}

static int64_t rdiv(int64_t v, int64_t d) /* round half away from zero */
{
	return (v >= 0 ? v + d / 2 : v - d / 2) / d;
}

int16_t go_accel_mg(int32_t counts, uint8_t fs_g)
{
	return clamp16(rdiv((int64_t)counts * lr_accel_ug_per_lsb(fs_g), 1000));
}

int16_t go_gyro_dps_x10(int32_t counts, uint16_t fs_dps)
{
	return clamp16(rdiv((int64_t)counts * lr_gyro_mdps8_per_lsb(fs_dps), 800));
}

static bool sat16(const int16_t v[3])
{
	for (int i = 0; i < 3; i++) {
		if (v[i] == INT16_MAX || v[i] == INT16_MIN) {
			return true;
		}
	}
	return false;
}

uint8_t go_gnss_state(uint32_t uptime_ms, uint32_t frames, bool configured, bool have_epoch, uint32_t epoch_age_ms, bool pos_valid)
{
	if (have_epoch) {
		return epoch_age_ms > 350u ? 4u : pos_valid ? 3u : 2u; /* Stale: no new epoch for 3 cycles of 100 ms */
	}
	if (uptime_ms < 5000u) {
		return 1u; /* Starting */
	}
	return frames == 0u ? 0u : !configured ? 6u : 2u; /* Absent, ConfigError, NoFix */
}

uint8_t go_imu_state(int imu_init_result, bool have_item, uint32_t item_age_ms)
{
	switch (imu_init_result) {
	case IMU_OK:
		return !have_item ? 1u : item_age_ms > 50u ? 3u : 2u; /* Starting, Stale (3 cycles of 10 ms plus slack), Ok */
	case IMU_ERR_IDENTITY:
		return 5u;
	case IMU_ERR_BUS:
	case IMU_ERR_CONFIG:
		return 4u;
	case IMU_ERR_STATE:
		return 1u;
	default:
		return 0u;
	}
}

/*******************************************************
 * Setup
 *******************************************************/
void go_init(struct go *g, const struct go_cfg *cfg, struct spsc_ring *recs, struct spsc_ring *can, uint8_t clock_epoch)
{
	struct gi_clk_params cp;

	memset(g, 0, sizeof(*g));
	g->cfg = *cfg;
	g->recs = recs;
	g->can = can;
	g->clock_epoch = clock_epoch;
	g->mode = GO_LOG_OFF;
	g->settle_left = GO_GYRO_SETTLE_SAMPLES;
	/* Placement estimator: sensor clock to producer clock from poll-time observations, so the noise is milliseconds (one-sided, up to a poll period):
	 * the gate must be wide and the floor honest. Time constants 0.4 s and 0.8 s at 10 observations a second (TCAN-47 journal). [unverified numbers] */
	memset(&cp, 0, sizeof(cp));
	cp.floor_us = 3000u;
	cp.reject_us = 12000u;
	cp.max_ppm = 5000u;
	cp.skew_unc_ppm = 50u;
	cp.offset_tau_us = 400000u;
	cp.skew_tau_us = 800000u;
	gi_clk_est_init(&g->est, &cp);
	lr_seq_init(&g->nav_seq, false);
	for (int i = 0; i < GO_SRC_N; i++) {
		lr_drop_init(&g->drop[i]);
	}
}

void go_set_freq_fine(struct go *g, int8_t freq_fine)
{
	g->freq_fine = freq_fine;
}

void go_set_mode(struct go *g, enum go_mode mode)
{
	g->mode = mode;
}

/*******************************************************
 * Output: records and frames
 *******************************************************/
static bool rec_push(struct go *g, uint8_t type, const uint8_t *payload, size_t len, uint32_t now_ms)
{
	struct go_rec r;

	memset(&r, 0, sizeof(r));
	r.t_ms = now_ms;
	r.type = type;
	r.len = (uint8_t)len;
	memcpy(r.payload, payload, len);
	return spsc_push(g->recs, &r);
}

/* One record to the SD thread. A pending "records were dropped" marker for the source goes first; if even that does not fit, this record is counted as
 * lost too. A full ring never blocks: the loss is counted per source and written as a LOG_DROPPED marker before the next record that fits. */
static void emit(struct go *g, unsigned src, uint8_t type, const uint8_t *payload, size_t len, uint32_t now_ms, uint16_t seq, uint32_t at_us)
{
	if (g->mode == GO_LOG_OFF || len == 0u) {
		return;
	}
	if (g->drop[src].count != 0u) {
		struct lr_drop d = g->drop[src];
		struct lr_mark m;
		uint8_t mp[LR_LEN_MARK];

		(void)lr_drop_take(&d, (uint8_t)src, &m);
		if (!rec_push(g, LR_MARK, mp, lr_enc_mark(&m, mp), now_ms)) {
			lr_drop_note(&g->drop[src], seq, at_us, g->clock_epoch);
			g->st.rec_dropped[src]++;
			return;
		}
		g->drop[src] = d;
	}
	if (!rec_push(g, type, payload, len, now_ms)) {
		lr_drop_note(&g->drop[src], seq, at_us, g->clock_epoch);
		g->st.rec_dropped[src]++;
	}
}

static void marker(struct go *g, uint8_t kind, uint8_t source, uint16_t first, uint32_t count, uint32_t now_ms, uint32_t at_us)
{
	struct lr_mark m = { .kind = kind, .source = source, .clock_epoch = g->clock_epoch, .first_seq = first, .count = count, .at_us = at_us };
	uint8_t p[LR_LEN_MARK];

	emit(g, GO_SRC_OTHER, LR_MARK, p, lr_enc_mark(&m, p), now_ms, first, at_us);
}

/* Frames of one group go in whole or not at all: a half epoch on the bus is worse than a missing one. */
static void can_push(struct go *g, const tcan_frame_t *f, unsigned n)
{
	if (spsc_count(g->can) + n > g->can->cap) {
		g->st.can_frames_dropped += n;
		return;
	}
	for (unsigned i = 0; i < n; i++) {
		(void)spsc_push(g->can, &f[i]);
	}
}

/*******************************************************
 * IMU: placement, pairing, processing
 *******************************************************/
/* PROVISIONAL placement of the sensor's clock on the producer clock (TCAN-47 item B9 is NOT done: nothing matches INT1 captures to FIFO words yet).
 * Observation = (sensor time of a timestamp word, producer clock at the start of the poll that read it, minus GO_PLACE_LAG_US). The error is the read
 * delay, 0 to one poll period: milliseconds, not the tens of microseconds B9 gives. [unverified] */
static void place_observe(struct go *g, const struct imu_item *ts)
{
	uint32_t x, y32;
	uint64_t y;
	int64_t r;
	enum gi_clk_result res;

	if ((ts->flags & IMU_ITEM_READ_US_VALID) == 0u) {
		return;
	}
	if (g->pl_fed && gi_us_diff(ts->read_us, g->pl_last_read) < (int32_t)GO_PLACE_OBS_EVERY_US) {
		return;
	}
	x = (uint32_t)gi_st_mticks_to_us((uint64_t)ts->mticks, g->freq_fine);
	y32 = ts->read_us - GO_PLACE_LAG_US;
	y = g->pl_fed ? gi_us_unwrap(g->pl_host, y32) : (uint64_t)y32;
	res = gi_clk_est_observe(&g->est, x, y, &r);
	if (res == GI_CLK_OUTLIER) {
		g->st.place_outliers++;
	} else {
		g->st.place_obs++;
	}
	g->pl_fed = true;
	g->pl_last_read = ts->read_us;
	g->pl_host = y;
}

static bool place(const struct go *g, int64_t mticks, uint32_t *sample_us)
{
	uint64_t y;
	uint32_t x = (uint32_t)gi_st_mticks_to_us((uint64_t)mticks, g->freq_fine);

	if (!gi_clk_est_map(&g->est, x, &y)) {
		return false;
	}
	*sample_us = (uint32_t)y;
	return true;
}

static void proc_finish(struct go *g, uint32_t now_ms)
{
	struct lr_imu_proc p;
	tcan_frame_t f[3];
	uint32_t t = g->acc_t_first + (uint32_t)(gi_us_diff(g->acc_t_last, g->acc_t_first) / 2);

	memset(&p, 0, sizeof(p));
	p.s.imu_seq = g->imu_seq++;
	p.clock_epoch = g->clock_epoch;
	p.sample_us = t;
	p.period_us = GI_U16_INVALID;
	if (g->have_last_t) {
		int32_t d = gi_us_diff(t, g->last_t);

		if (d > 0 && d <= 65534) {
			p.period_us = (uint16_t)d;
		}
	}
	g->have_last_t = true;
	g->last_t = t;
	p.s.accel_valid = true;
	p.s.accel_sat = g->acc_sat_a;
	p.s.gyro_valid = !g->acc_settling; /* the gyro was still settling in this group: its values are not sent as real */
	p.s.gyro_sat = g->acc_sat_g;
	for (int i = 0; i < 3; i++) {
		p.s.accel_mg[i] = go_accel_mg((int32_t)rdiv(g->sum_a[i], GO_RAW_PER_PROC), g->cfg.accel_fs_g);
		p.s.gyro_dps_x10[i] = go_gyro_dps_x10((int32_t)rdiv(g->sum_g[i], GO_RAW_PER_PROC), g->cfg.gyro_fs_dps);
	}
	/* no attitude estimator and no calibration exist: p.att stays invalid, accel_cal and gyro_cal stay 0 */
	g->acc_n = 0;
	g->st.proc_samples++;

	if (g->mode == GO_LOG_HIGHRES || (g->mode == GO_LOG_DAILY && (!g->proc_kept || (uint32_t)(now_ms - g->proc_kept_ms) >= GO_DAILY_PROC_MS))) {
		uint8_t pl[LR_LEN_IMU_PROC];

		g->proc_kept = true;
		g->proc_kept_ms = now_ms;
		emit(g, GO_SRC_PROC, LR_IMU_PROC, pl, lr_enc_imu_proc(&p, pl), now_ms, p.s.imu_seq, t);
	}
	gi_imu_pack(&p.s, f);
	if ((g->anchor_ctr++ % GO_ANCHOR_EVERY) == 0u) {
		struct gi_imu_anchor a = { .imu_seq = p.s.imu_seq, .clock_epoch = g->clock_epoch, .sample_time_us = t, .period_us = p.period_us };

		gi_imu_anchor_pack(&a, &f[2]);
		can_push(g, f, 3);
	} else {
		can_push(g, f, 2);
	}
}

static void proc_add(struct go *g, const struct imu_item *xl, const struct imu_item *gy, bool timed, uint32_t t, bool settling, uint32_t now_ms)
{
	if (!timed) {
		if (g->acc_n != 0u) {
			g->st.proc_discarded++;
		}
		g->acc_n = 0;
		return;
	}
	if (g->acc_n == 0u) {
		memset(g->sum_a, 0, sizeof(g->sum_a));
		memset(g->sum_g, 0, sizeof(g->sum_g));
		g->acc_sat_a = g->acc_sat_g = g->acc_settling = false;
		g->acc_t_first = t;
	}
	for (int i = 0; i < 3; i++) {
		g->sum_a[i] += xl->v[i];
		g->sum_g[i] += gy->v[i];
	}
	g->acc_sat_a = g->acc_sat_a || sat16(xl->v);
	g->acc_sat_g = g->acc_sat_g || sat16(gy->v);
	g->acc_settling = g->acc_settling || settling;
	g->acc_t_last = t;
	if (++g->acc_n == GO_RAW_PER_PROC) {
		proc_finish(g, now_ms);
	}
}

static void pair_emit(struct go *g, const struct imu_item *xl, const struct imu_item *gy, uint32_t now_ms)
{
	struct lr_imu_raw r;
	uint32_t t = 0;
	bool timed = xl->timed && place(g, xl->mticks, &t); /* compatible() only pairs two timed words or two untimed ones */
	bool settling = g->settle_left != 0u;

	if (settling) {
		g->settle_left--;
	}
	memset(&r, 0, sizeof(r));
	r.raw_seq = g->raw_seq++;
	r.clock_epoch = g->clock_epoch;
	r.saturated = sat16(xl->v) || sat16(gy->v);
	r.overflow_before = g->after_overflow;
	g->after_overflow = false;
	r.untimed = !timed;
	r.sample_us = t;
	r.gyro_settling = settling;
	memcpy(r.accel, xl->v, sizeof(r.accel));
	memcpy(r.gyro, gy->v, sizeof(r.gyro));
	r.temp = 0; /* the temperature is not batched into the FIFO */
	g->st.raw_pairs++;
	if (!timed) {
		g->st.untimed_pairs++;
	}
	if (g->mode == GO_LOG_HIGHRES) {
		uint8_t pl[LR_LEN_IMU_RAW];

		emit(g, GO_SRC_RAW, LR_IMU_RAW, pl, lr_enc_imu_raw(&r, pl), now_ms, r.raw_seq, t);
	}
	proc_add(g, xl, gy, timed, t, settling, now_ms);
}

static bool compatible(const struct imu_item *a, const struct imu_item *b)
{
	if (a->kind == b->kind) {
		return false;
	}
	if (!a->timed || !b->timed) {
		return !a->timed && !b->timed; /* before the first timestamp word: pair by arrival order */
	}
	return (a->mticks > b->mticks ? a->mticks - b->mticks : b->mticks - a->mticks) < (int64_t)(PERIOD_833_MTICKS / 2u);
}

static void flush_pending(struct go *g)
{
	if (g->have_pend) {
		g->st.unpaired_words++;
		g->have_pend = false;
	}
	if (g->acc_n != 0u) {
		g->st.proc_discarded++;
		g->acc_n = 0;
	}
}

void go_on_imu_item(struct go *g, const struct imu_item *it, uint32_t now_ms)
{
	uint32_t at = (it->flags & IMU_ITEM_READ_US_VALID) != 0u ? it->read_us : 0u;

	switch ((enum gi_st_kind)it->kind) {
	case GI_ST_TIMESTAMP:
		place_observe(g, it);
		if (it->lost != 0u) { /* words missing since the last timestamp word: about half as many samples; the raw sequence jumps by that, like the marker says */
			uint32_t n = (it->lost + 1u) / 2u;

			marker(g, LR_MARK_IMU_GAP, LR_SRC_IMU_RAW, g->raw_seq, n, now_ms, at);
			g->raw_seq = (uint16_t)(g->raw_seq + n);
			if (g->acc_n != 0u) { /* a processed group that spans the gap has no centre: dropped */
				g->st.proc_discarded++;
				g->acc_n = 0;
			}
		}
		return;
	case GI_ST_CFG_CHANGE:
		flush_pending(g);
		return;
	case GI_ST_ACCEL:
	case GI_ST_GYRO:
		break;
	default:
		return;
	}
	if ((it->flags & IMU_ITEM_AFTER_OVERFLOW) != 0u) {
		flush_pending(g);
		g->after_overflow = true;
		marker(g, LR_MARK_IMU_FIFO_OVERFLOW, LR_SRC_IMU_RAW, g->raw_seq, 0u, now_ms, at); /* how many were lost is not knowable */
	}
	if (g->have_pend) {
		if (compatible(&g->pend, it)) {
			g->have_pend = false;
			if (it->kind == (uint8_t)GI_ST_ACCEL) {
				pair_emit(g, it, &g->pend, now_ms);
			} else {
				pair_emit(g, &g->pend, it, now_ms);
			}
			return;
		}
		g->st.unpaired_words++; /* the waiting word never got its partner */
	}
	g->pend = *it;
	g->have_pend = true;
}

/*******************************************************
 * GNSS
 *******************************************************/
void go_on_epoch(struct go *g, const struct gi_gnss_epoch *e, uint32_t now_ms, uint32_t now_us)
{
	uint32_t skipped = lr_seq_observe(&g->nav_seq, e->nav_seq);
	tcan_frame_t f[GI_GNSS_FRAMES];
	bool keep;

	g->st.epochs++;
	if (skipped != 0u) {
		marker(g, LR_MARK_GNSS_MISSING, LR_SRC_GNSS, (uint16_t)((e->nav_seq - skipped) & 0xFFu), skipped, now_ms, now_us);
	}
	keep = g->mode == GO_LOG_HIGHRES || (g->mode == GO_LOG_DAILY && (!g->gnss_kept || (uint32_t)(now_ms - g->gnss_kept_ms) >= GO_DAILY_GNSS_MS));
	if (keep) {
		g->gnss_kept = true;
		g->gnss_kept_ms = now_ms;
		uint8_t pl[LR_LEN_GNSS];

		emit(g, GO_SRC_GNSS, LR_GNSS, pl, lr_enc_gnss(e, false, pl), now_ms, e->nav_seq, e->nav_time_us);
	}
	gi_gnss_pack(e, f);
	can_push(g, f, GI_GNSS_FRAMES);
}

/*******************************************************
 * Time and health
 *******************************************************/
static uint8_t unc_10us(const struct gi_tb_status *st)
{
	uint32_t u;

	if (st->unc_us == UINT32_MAX || !st->time_valid) {
		return 255u;
	}
	u = (st->unc_us + 9u) / 10u; /* round up: a bound, never optimistic */
	return u > 254u ? 254u : (uint8_t)u;
}

/* The estimator's sigma is 0 until it has seen an edge: that is "no information", not "no jitter" (schema: 255 = unknown). */
static uint8_t jitter_us(const struct gi_tb_status *st)
{
	return st->time_valid ? st->jitter_us : 255u;
}

static void make_time(struct go *g, struct gi_tb *tb, uint32_t now_ms, uint32_t now_us, struct lr_time *t)
{
	struct gi_tb_status st;

	gi_tb_status(tb, now_us, &st);
	memset(t, 0, sizeof(*t));
	t->clock_epoch = tb->clock_epoch;
	t->sync_state = (uint8_t)st.state;
	t->pps_valid = st.pps_valid;
	t->time_valid = st.time_valid;
	t->time_unc_10us = unc_10us(&st);
	t->holdover_age_s = st.holdover_age_s;
	t->pps_jitter_us = jitter_us(&st);
	t->sync_seq = g->sync.seq;
	t->pps_capture_us = tb->have_ok ? tb->last_ok_us : 0u; /* also in holdover: the offline model needs the last edge */
	t->unix_sec = tb->have_ok ? tb->last_edge_unix : GI_U32_INVALID;
	t->write_us = now_us;
	t->skew_ppb = st.time_valid ? st.skew_ppb : INT32_MIN;
	(void)now_ms;
}

void go_on_second(struct go *g, struct gi_tb *tb, const struct go_health_in *h, uint32_t now_ms, uint32_t now_us)
{
	struct lr_time t;
	struct lr_health lh;
	struct gi_tb_status st;
	uint8_t pl[LR_PAYLOAD_MAX];
	tcan_frame_t f[2];
	struct trackcan_data_logger_gps_imu_status_t s;
	struct trackcan_data_logger_gps_imu_counters_t c;
	uint32_t log_dropped = 0;

	make_time(g, tb, now_ms, now_us, &t);
	emit(g, GO_SRC_OTHER, LR_TIME, pl, lr_enc_time(&t, pl), now_ms, 0, now_us);

	for (int i = 0; i < GO_SRC_N; i++) {
		log_dropped += g->st.rec_dropped[i];
	}
	memset(&lh, 0, sizeof(lh));
	lh.gnss_state = h->gnss_state;
	lh.imu_state = h->imu_state;
	lh.reset_recent = h->reset_recent;
	lh.cal_valid = h->cal_valid;
	lh.gnss_stale = h->gnss_stale;
	lh.imu_stale = h->imu_stale;
	lh.imu_dropped = h->imu_dropped;
	lh.fifo_overflow = h->fifo_overflow;
	lh.queue_overflow = h->queue_overflow;
	lh.gnss_comm_err = h->gnss_comm_err;
	lh.imu_comm_err = h->imu_comm_err;
	lh.can_tx_dropped = h->can_tx_dropped;
	lh.reset_count = h->reset_count;
	lh.log_dropped = log_dropped;
	emit(g, GO_SRC_OTHER, LR_HEALTH, pl, lr_enc_health(&lh, pl), now_ms, 0, now_us);

	/* 0x5E0 and 0x5E1: same numbers, schema units. */
	gi_tb_status(tb, now_us, &st);
	memset(&s, 0, sizeof(s));
	s.schema_major = GI_SCHEMA_MAJOR;
	s.schema_minor = GI_SCHEMA_MINOR;
	s.gnss_state = h->gnss_state;
	s.imu_state = h->imu_state;
	s.reset_recent = h->reset_recent;
	s.cal_valid = h->cal_valid;
	s.gnss_stale = h->gnss_stale;
	s.imu_stale = h->imu_stale;
	s.holdover_age_s = st.holdover_age_s;
	s.pps_jitter_us = jitter_us(&st);
	memset(&c, 0, sizeof(c));
	c.imu_dropped = h->imu_dropped;
	c.fifo_overflow = h->fifo_overflow;
	c.queue_overflow = h->queue_overflow;
	c.gnss_comm_err = h->gnss_comm_err;
	c.imu_comm_err = h->imu_comm_err;
	c.can_tx_dropped = h->can_tx_dropped;
	c.reset_count = h->reset_count;
	memset(f, 0, sizeof(f));
	f[0].id = TRACKCAN_DATA_LOGGER_GPS_IMU_STATUS_FRAME_ID;
	f[0].dlc = 8;
	(void)trackcan_data_logger_gps_imu_status_pack(f[0].data, &s, 8);
	f[1].id = TRACKCAN_DATA_LOGGER_GPS_IMU_COUNTERS_FRAME_ID;
	f[1].dlc = 8;
	(void)trackcan_data_logger_gps_imu_counters_pack(f[1].data, &c, 8);
	can_push(g, f, 2);
}

unsigned go_file_start(struct go *g, struct gi_tb *tb, bool daily, bool continued, uint32_t now_ms, uint32_t now_us, struct go_rec out[3])
{
	struct lr_header h;
	struct lr_cal c;
	struct lr_time t;
	struct gi_tb_status st;
	uint32_t sec = 0, us = 0;

	gi_tb_status(tb, now_us, &st);
	memset(&h, 0, sizeof(h));
	h.format_version = LR_FORMAT_VERSION;
	h.schema_major = GI_SCHEMA_MAJOR;
	h.schema_minor = GI_SCHEMA_MINOR;
	h.clock_epoch = tb->clock_epoch;
	h.sync_state = (uint8_t)st.state;
	h.pps_valid = st.pps_valid;
	h.time_valid = st.time_valid;
	h.time_unc_10us = unc_10us(&st);
	h.raw_imu_logged = !daily;
	h.thinned_daily = daily;
	h.continued = continued;
	h.write_us = now_us;
	h.unix_sec = h.us_in_sec = GI_U32_INVALID;
	if (st.time_valid && gi_tb_utc(tb, now_us, &sec, &us)) {
		h.unix_sec = sec;
		h.us_in_sec = us;
	}
	h.imu_odr_hz = 833;
	h.gnss_rate_hz = g->cfg.gnss_rate_hz;
	h.imu_proc_rate_hz = 104; /* 833.33 / 8 = 104.17 */
	h.imu_model = LR_IMU_ISM330DHCX;

	memset(&c, 0, sizeof(c));
	c.quality = LR_Q_NONE; /* no calibration exists: the processed values are in SENSOR axes, CalApplied 0 */
	c.accel_fs_g = g->cfg.accel_fs_g;
	c.gyro_fs_dps = g->cfg.gyro_fs_dps;
	c.odr_hz = 833;
	c.gyro_bias_cdps[0] = c.gyro_bias_cdps[1] = c.gyro_bias_cdps[2] = INT16_MIN;
	c.period_mticks = gi_st_period_mticks(ISM_ODR_833_COEFF);
	make_time(g, tb, now_ms, now_us, &t);

	memset(out, 0, 3u * sizeof(out[0]));
	for (int i = 0; i < 3; i++) {
		out[i].t_ms = now_ms;
	}
	out[0].type = LR_HEADER;
	out[0].len = (uint8_t)lr_enc_header(&h, out[0].payload);
	out[1].type = LR_CAL;
	out[1].len = (uint8_t)lr_enc_cal(&c, out[1].payload); /* 0 for a range the log refuses: the caller skips an empty record */
	out[2].type = LR_TIME;
	out[2].len = (uint8_t)lr_enc_time(&t, out[2].payload);
	return 3;
}

/*******************************************************
 * Time sync 0x500 / 0x501
 *******************************************************/
void go_sync_service(struct go *g, struct gi_tb *tb, uint32_t now_us)
{
	struct go_sync *s = &g->sync;
	tcan_frame_t f500, f501;
	bool new_edge, fallback, gap_ok;

	if (s->awaiting) {
		if (gi_us_diff(now_us, s->queued_us) <= (int32_t)GO_SYNC_TIMEOUT_US) {
			return;
		}
		s->awaiting = false; /* no transmit stamp in time (frame lost, or nobody is sending): give the pair up, a later one will do */
		g->st.sync_given_up++;
	}
	new_edge = tb->edges != s->edges_seen;
	fallback = !s->started_once || gi_us_diff(now_us, s->last_start_us) >= (int32_t)GO_SYNC_FALLBACK_US;
	gap_ok = !s->started_once || gi_us_diff(now_us, s->last_start_us) >= (int32_t)GO_SYNC_MIN_GAP_US;
	if (new_edge) {
		s->edges_seen = tb->edges;
	}
	if (!((new_edge && gap_ok) || fallback)) {
		return;
	}
	/* The pair is built for "now"; the follow-up is rebuilt with the real transmit stamp (go_sync_followup). */
	s->seq++;
	gi_tb_fill_pair(tb, now_us, s->seq, &s->pair);
	gi_sync_pack(&s->pair, &f500, &f501);
	s->last_start_us = now_us;
	s->started_once = true;
	if (spsc_count(g->can) + 1u > g->can->cap) {
		g->st.can_frames_dropped++;
		return;
	}
	(void)spsc_push(g->can, &f500);
	s->awaiting = true;
	s->have_stamp = false;
	s->queued_us = now_us;
	g->st.sync_started++;
}

void go_sync_tx_done(struct go *g, uint8_t seq, uint32_t stamp_us)
{
	/* seq: a 0x500 of a given-up pair can sit in a transmit mailbox (no ACK) and leave after the next pair started */
	if (g->sync.awaiting && !g->sync.have_stamp && seq == g->sync.seq) {
		g->sync.stamp_us = stamp_us;
		g->sync.have_stamp = true;
	}
}

bool go_sync_followup(struct go *g, uint32_t now_us, tcan_frame_t *f)
{
	struct go_sync *s = &g->sync;
	tcan_frame_t f500;

	if (!s->awaiting) {
		return false;
	}
	if (!s->have_stamp) {
		if (gi_us_diff(now_us, s->queued_us) > (int32_t)GO_SYNC_TIMEOUT_US) {
			s->awaiting = false;
			g->st.sync_given_up++;
		}
		return false;
	}
	s->pair.sync_tx_us = s->stamp_us - GO_SYNC_FRAME_DELAY_US; /* the stamp is the end of the frame; SyncTxUs is its start (schema 5) */
	gi_sync_pack(&s->pair, &f500, f);
	s->awaiting = false;
	g->st.sync_followed++;
	return true;
}

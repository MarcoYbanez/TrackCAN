/*******************************************************
 * @file logger_records.c
 * @brief Log records for locally acquired GNSS and IMU data. See logger_records.h and docs/log-format-gpsimu.md.
 *******************************************************/
#include "logger_records.h"

#include <stdio.h>
#include <string.h>

#include "trackcan.h"

static const char k_hex[] = "0123456789ABCDEF";

/* ---- little-endian byte helpers: a cursor over the payload ---- */
struct wr {
	uint8_t *p;
	size_t n;
};
struct rd {
	const uint8_t *p;
	size_t n;
};

static void w8(struct wr *w, uint32_t v)
{
	w->p[w->n++] = (uint8_t)v;
}
static void w16(struct wr *w, uint32_t v)
{
	w8(w, v);
	w8(w, v >> 8);
}
static void w32(struct wr *w, uint32_t v)
{
	w16(w, v);
	w16(w, v >> 16);
}
static uint32_t r8(struct rd *r)
{
	return r->p[r->n++];
}
static uint32_t r16(struct rd *r)
{
	uint32_t lo = r8(r);

	return lo | (r8(r) << 8);
}
static uint32_t r32(struct rd *r)
{
	uint32_t lo = r16(r);

	return lo | (r16(r) << 16);
}
static uint32_t bit(bool b, unsigned n)
{
	return b ? (1u << n) : 0u;
}
static bool tst(uint32_t v, unsigned n)
{
	return ((v >> n) & 1u) != 0u;
}
static bool is_digit(char c)
{
	return c >= '0' && c <= '9';
}

/* ---- header ---- */
size_t lr_enc_header(const struct lr_header *h, uint8_t *out)
{
	struct wr w = {out, 0};

	w8(&w, h->format_version);
	w8(&w, (h->schema_major & 0x0Fu) | ((uint32_t)(h->schema_minor & 0x0Fu) << 4));
	w8(&w, h->clock_epoch);
	w8(&w, (h->sync_state & 7u) | bit(h->pps_valid, 3) | bit(h->time_valid, 4));
	w8(&w, h->time_unc_10us);
	w8(&w, h->cal_version);
	w8(&w, h->mount_id);
	w8(&w, bit(h->raw_imu_logged, 0) | bit(h->thinned_daily, 1) | bit(h->continued, 2));
	w32(&w, h->write_us);
	w32(&w, h->unix_sec);
	w32(&w, h->us_in_sec);
	w16(&w, h->imu_odr_hz);
	w8(&w, h->gnss_rate_hz);
	w8(&w, h->imu_proc_rate_hz);
	w8(&w, h->imu_model);
	w8(&w, 0);
	return w.n;
}

bool lr_dec_header(const uint8_t *in, size_t len, struct lr_header *h)
{
	struct rd r = {in, 0};
	uint32_t v;

	if (len != LR_LEN_HEADER)
		return false;
	h->format_version = (uint8_t)r8(&r);
	v = r8(&r);
	h->schema_major = (uint8_t)(v & 0x0Fu);
	h->schema_minor = (uint8_t)(v >> 4);
	h->clock_epoch = (uint8_t)r8(&r);
	v = r8(&r);
	h->sync_state = (uint8_t)(v & 7u);
	h->pps_valid = tst(v, 3);
	h->time_valid = tst(v, 4);
	h->time_unc_10us = (uint8_t)r8(&r);
	h->cal_version = (uint8_t)r8(&r);
	h->mount_id = (uint8_t)r8(&r);
	v = r8(&r);
	h->raw_imu_logged = tst(v, 0);
	h->thinned_daily = tst(v, 1);
	h->continued = tst(v, 2);
	h->write_us = r32(&r);
	h->unix_sec = r32(&r);
	h->us_in_sec = r32(&r);
	h->imu_odr_hz = (uint16_t)r16(&r);
	h->gnss_rate_hz = (uint8_t)r8(&r);
	h->imu_proc_rate_hz = (uint8_t)r8(&r);
	h->imu_model = (uint8_t)r8(&r);
	return true;
}

/* ---- GNSS epoch ---- */
size_t lr_enc_gnss(const struct gi_gnss_epoch *e, bool incomplete, uint8_t *out)
{
	struct wr w = {out, 0};
	uint32_t f = (e->fix_type & 7u) | bit(e->pos_valid, 3) | bit(e->alt_valid, 4) | bit(e->time_anchored, 5) | bit(e->nav_time_valid, 6) |
				 bit(e->speed_valid, 7) | bit(e->course_valid, 8) | bit(e->hacc_valid, 9) | bit(e->vacc_valid, 10) | bit(e->num_sv_valid, 11) |
				 bit(e->speed_acc_valid, 12) | bit(e->course_acc_valid, 13) | bit(e->utc_valid, 14) | bit(incomplete, 15);

	w8(&w, e->nav_seq);
	w8(&w, e->clock_epoch);
	w16(&w, f);
	w8(&w, bit(e->date_valid, 0) | bit(e->time_of_day_valid, 1) | bit(e->fully_resolved, 2));
	w8(&w, e->num_sv_valid ? e->num_sv : GI_U8_INVALID);
	w32(&w, e->nav_time_us);
	w32(&w, (uint32_t)(e->pos_valid ? e->lat_e7 : GI_I32_INVALID));
	w32(&w, (uint32_t)(e->pos_valid ? e->lon_e7 : GI_I32_INVALID));
	w16(&w, (uint16_t)(e->alt_valid ? e->alt_q : GI_I16_INVALID));
	w16(&w, e->hacc_valid ? e->hacc_cm : GI_U16_INVALID);
	w16(&w, e->vacc_valid ? e->vacc_cm : GI_U16_INVALID);
	w16(&w, e->speed_valid ? e->speed_kmh_x100 : GI_U16_INVALID);
	w16(&w, e->course_valid ? e->course_cdeg : GI_U16_INVALID);
	w16(&w, e->speed_acc_valid ? e->speed_acc_kmh_x100 : GI_U16_INVALID);
	w8(&w, e->course_acc_valid ? e->course_acc_deg : GI_U8_INVALID);
	w8(&w, 0);
	w32(&w, e->utc_valid ? e->unix_sec : GI_U32_INVALID);
	w16(&w, e->utc_valid ? e->utc_ms : GI_U16_INVALID);
	return w.n;
}

bool lr_dec_gnss(const uint8_t *in, size_t len, struct gi_gnss_epoch *e, bool *incomplete)
{
	struct rd r = {in, 0};
	uint32_t f, tf;

	if (len != LR_LEN_GNSS)
		return false;
	memset(e, 0, sizeof(*e));
	e->nav_seq = (uint8_t)r8(&r);
	e->clock_epoch = (uint8_t)r8(&r);
	f = r16(&r);
	tf = r8(&r);
	e->num_sv = (uint8_t)r8(&r);
	e->nav_time_us = r32(&r);
	e->lat_e7 = (int32_t)r32(&r);
	e->lon_e7 = (int32_t)r32(&r);
	e->alt_q = (int16_t)r16(&r);
	e->hacc_cm = (uint16_t)r16(&r);
	e->vacc_cm = (uint16_t)r16(&r);
	e->speed_kmh_x100 = (uint16_t)r16(&r);
	e->course_cdeg = (uint16_t)r16(&r);
	e->speed_acc_kmh_x100 = (uint16_t)r16(&r);
	e->course_acc_deg = (uint8_t)r8(&r);
	(void)r8(&r);
	e->unix_sec = r32(&r);
	e->utc_ms = (uint16_t)r16(&r);
	e->fix_type = (uint8_t)(f & 7u);
	e->pos_valid = tst(f, 3);
	e->alt_valid = tst(f, 4);
	e->time_anchored = tst(f, 5);
	e->nav_time_valid = tst(f, 6);
	e->speed_valid = tst(f, 7);
	e->course_valid = tst(f, 8);
	e->hacc_valid = tst(f, 9);
	e->vacc_valid = tst(f, 10);
	e->num_sv_valid = tst(f, 11);
	e->speed_acc_valid = tst(f, 12);
	e->course_acc_valid = tst(f, 13);
	e->utc_valid = tst(f, 14);
	*incomplete = tst(f, 15);
	e->date_valid = tst(tf, 0);
	e->time_of_day_valid = tst(tf, 1);
	e->fully_resolved = tst(tf, 2);
	return true;
}

/* ---- IMU raw ---- */
size_t lr_enc_imu_raw(const struct lr_imu_raw *p, uint8_t *out)
{
	struct wr w = {out, 0};

	w16(&w, p->raw_seq);
	w8(&w, p->clock_epoch);
	w8(&w, bit(p->saturated, 0) | bit(p->overflow_before, 1) | bit(p->untimed, 2) | bit(p->gyro_settling, 3));
	w32(&w, p->untimed ? 0u : p->sample_us);
	for (int i = 0; i < 3; i++)
		w16(&w, (uint16_t)p->accel[i]);
	for (int i = 0; i < 3; i++)
		w16(&w, (uint16_t)p->gyro[i]);
	w16(&w, (uint16_t)p->temp);
	return w.n;
}

bool lr_dec_imu_raw(const uint8_t *in, size_t len, struct lr_imu_raw *p)
{
	struct rd r = {in, 0};
	uint32_t f;

	if (len != LR_LEN_IMU_RAW)
		return false;
	p->raw_seq = (uint16_t)r16(&r);
	p->clock_epoch = (uint8_t)r8(&r);
	f = r8(&r);
	p->saturated = tst(f, 0);
	p->overflow_before = tst(f, 1);
	p->untimed = tst(f, 2);
	p->gyro_settling = tst(f, 3);
	p->sample_us = r32(&r);
	for (int i = 0; i < 3; i++)
		p->accel[i] = (int16_t)r16(&r);
	for (int i = 0; i < 3; i++)
		p->gyro[i] = (int16_t)r16(&r);
	p->temp = (int16_t)r16(&r);
	return true;
}

/* ---- IMU processed ---- */
size_t lr_enc_imu_proc(const struct lr_imu_proc *p, uint8_t *out)
{
	struct wr w = {out, 0};
	const struct gi_imu_sample *s = &p->s;
	const struct gi_imu_attitude *a = &p->att;

	w8(&w, s->imu_seq);
	w8(&w, p->clock_epoch);
	w8(&w, bit(s->accel_valid, 0) | bit(s->gyro_valid, 1) | bit(s->accel_sat, 2) | bit(s->gyro_sat, 3) | bit(s->accel_cal, 4) |
			   bit(s->gyro_cal, 5) | bit(s->accel_repeated, 6) | bit(s->gyro_repeated, 7));
	w8(&w, bit(a->valid, 0) | bit(a->converging, 1) | bit(a->unc_valid, 2));
	w8(&w, p->cal_version);
	w8(&w, 0);
	w32(&w, p->sample_us);
	w16(&w, p->period_us);
	for (int i = 0; i < 3; i++)
		w16(&w, (uint16_t)(s->accel_valid ? s->accel_mg[i] : GI_I16_INVALID));
	for (int i = 0; i < 3; i++)
		w16(&w, (uint16_t)(s->gyro_valid ? s->gyro_dps_x10[i] : GI_I16_INVALID));
	w16(&w, (uint16_t)(a->valid ? a->roll_cdeg : GI_I16_INVALID));
	w16(&w, (uint16_t)(a->valid ? a->pitch_cdeg : GI_I16_INVALID));
	w16(&w, a->unc_valid ? a->unc_cdeg : GI_U16_INVALID);
	return w.n;
}

bool lr_dec_imu_proc(const uint8_t *in, size_t len, struct lr_imu_proc *p)
{
	struct rd r = {in, 0};
	uint32_t f, af;

	if (len != LR_LEN_IMU_PROC)
		return false;
	memset(p, 0, sizeof(*p));
	p->s.imu_seq = (uint8_t)r8(&r);
	p->att.imu_seq = p->s.imu_seq;
	p->clock_epoch = (uint8_t)r8(&r);
	f = r8(&r);
	af = r8(&r);
	p->cal_version = (uint8_t)r8(&r);
	(void)r8(&r);
	p->sample_us = r32(&r);
	p->period_us = (uint16_t)r16(&r);
	for (int i = 0; i < 3; i++)
		p->s.accel_mg[i] = (int16_t)r16(&r);
	for (int i = 0; i < 3; i++)
		p->s.gyro_dps_x10[i] = (int16_t)r16(&r);
	p->att.roll_cdeg = (int16_t)r16(&r);
	p->att.pitch_cdeg = (int16_t)r16(&r);
	p->att.unc_cdeg = (uint16_t)r16(&r);
	p->s.accel_valid = tst(f, 0);
	p->s.gyro_valid = tst(f, 1);
	p->s.accel_sat = tst(f, 2);
	p->s.gyro_sat = tst(f, 3);
	p->s.accel_cal = tst(f, 4);
	p->s.gyro_cal = tst(f, 5);
	p->s.accel_repeated = tst(f, 6);
	p->s.gyro_repeated = tst(f, 7);
	p->att.valid = tst(af, 0);
	p->att.converging = tst(af, 1);
	p->att.unc_valid = tst(af, 2);
	return true;
}

/* ---- time ---- */
size_t lr_enc_time(const struct lr_time *t, uint8_t *out)
{
	struct wr w = {out, 0};

	w8(&w, t->clock_epoch);
	w8(&w, (t->sync_state & 7u) | bit(t->pps_valid, 3) | bit(t->time_valid, 4));
	w8(&w, t->time_unc_10us);
	w8(&w, t->holdover_age_s);
	w8(&w, t->pps_jitter_us);
	w8(&w, t->sync_seq);
	w32(&w, t->pps_capture_us);
	w32(&w, t->unix_sec);
	w32(&w, t->write_us);
	w32(&w, (uint32_t)t->skew_ppb);
	return w.n;
}

bool lr_dec_time(const uint8_t *in, size_t len, struct lr_time *t)
{
	struct rd r = {in, 0};
	uint32_t f;

	if (len != LR_LEN_TIME)
		return false;
	t->clock_epoch = (uint8_t)r8(&r);
	f = r8(&r);
	t->sync_state = (uint8_t)(f & 7u);
	t->pps_valid = tst(f, 3);
	t->time_valid = tst(f, 4);
	t->time_unc_10us = (uint8_t)r8(&r);
	t->holdover_age_s = (uint8_t)r8(&r);
	t->pps_jitter_us = (uint8_t)r8(&r);
	t->sync_seq = (uint8_t)r8(&r);
	t->pps_capture_us = r32(&r);
	t->unix_sec = r32(&r);
	t->write_us = r32(&r);
	t->skew_ppb = (int32_t)r32(&r);
	return true;
}

/* ---- marker ---- */
size_t lr_enc_mark(const struct lr_mark *m, uint8_t *out)
{
	struct wr w = {out, 0};

	w8(&w, m->kind);
	w8(&w, m->source);
	w8(&w, m->clock_epoch);
	w8(&w, 0);
	w16(&w, m->first_seq);
	w32(&w, m->count);
	w32(&w, m->at_us);
	return w.n;
}

bool lr_dec_mark(const uint8_t *in, size_t len, struct lr_mark *m)
{
	struct rd r = {in, 0};

	if (len != LR_LEN_MARK)
		return false;
	m->kind = (uint8_t)r8(&r);
	m->source = (uint8_t)r8(&r);
	m->clock_epoch = (uint8_t)r8(&r);
	(void)r8(&r);
	m->first_seq = (uint16_t)r16(&r);
	m->count = r32(&r);
	m->at_us = r32(&r);
	return true;
}

/* ---- calibration and sensor configuration ---- */
uint16_t lr_accel_ug_per_lsb(uint8_t fs)
{
	return fs == 2 ? 61u : fs == 4 ? 122u : fs == 8 ? 244u : fs == 16 ? 488u : 0u;
}

uint16_t lr_gyro_mdps8_per_lsb(uint16_t fs)
{
	return fs == 125 ? 35u : fs == 250 ? 70u : fs == 500 ? 140u : fs == 1000 ? 280u : fs == 2000 ? 560u : 0u;
}

bool lr_range_ok(uint8_t accel_fs_g, uint16_t gyro_fs_dps)
{
	return lr_accel_ug_per_lsb(accel_fs_g) != 0u && lr_gyro_mdps8_per_lsb(gyro_fs_dps) != 0u;
}

size_t lr_enc_cal(const struct lr_cal *c, uint8_t *out)
{
	struct wr w = {out, 0};

	if (!lr_range_ok(c->accel_fs_g, c->gyro_fs_dps) || c->quality > LR_Q_REZERO_SPEED)
		return 0;
	w8(&w, c->cal_version);
	w8(&w, c->mount_id);
	w8(&w, bit(c->cal_valid, 0) | bit(c->cal_applied, 1) | ((uint32_t)c->quality << 2) | bit(c->rezero_pending, 4));
	w8(&w, c->accel_fs_g);
	w16(&w, c->gyro_fs_dps);
	w16(&w, c->odr_hz);
	w8(&w, c->filter_id);
	w8(&w, 0);
	w16(&w, c->group_delay_us);
	w32(&w, c->params_crc);
	for (int i = 0; i < 3; i++)
		w16(&w, (uint16_t)c->gyro_bias_cdps[i]);
	w32(&w, c->rezero_us);
	w32(&w, c->period_mticks);
	return w.n;
}

bool lr_dec_cal(const uint8_t *in, size_t len, struct lr_cal *c)
{
	struct rd r = {in, 0};
	uint32_t f;

	if (len != LR_LEN_CAL)
		return false;
	c->cal_version = (uint8_t)r8(&r);
	c->mount_id = (uint8_t)r8(&r);
	f = r8(&r);
	c->cal_valid = tst(f, 0);
	c->cal_applied = tst(f, 1);
	c->quality = (uint8_t)((f >> 2) & 3u);
	c->rezero_pending = tst(f, 4);
	c->accel_fs_g = (uint8_t)r8(&r);
	c->gyro_fs_dps = (uint16_t)r16(&r);
	c->odr_hz = (uint16_t)r16(&r);
	c->filter_id = (uint8_t)r8(&r);
	(void)r8(&r);
	c->group_delay_us = (uint16_t)r16(&r);
	c->params_crc = r32(&r);
	for (int i = 0; i < 3; i++)
		c->gyro_bias_cdps[i] = (int16_t)r16(&r);
	c->rezero_us = r32(&r);
	c->period_mticks = r32(&r);
	return lr_range_ok(c->accel_fs_g, c->gyro_fs_dps); /* a range the log never writes is damage */
}

/* ---- health ---- */
size_t lr_enc_health(const struct lr_health *h, uint8_t *out)
{
	struct wr w = {out, 0};

	w8(&w, (h->gnss_state & 0x0Fu) | ((uint32_t)(h->imu_state & 0x0Fu) << 4));
	w8(&w, bit(h->reset_recent, 0) | bit(h->cal_valid, 1) | bit(h->gnss_stale, 2) | bit(h->imu_stale, 3));
	w16(&w, h->imu_dropped);
	w8(&w, h->fifo_overflow);
	w8(&w, h->queue_overflow);
	w8(&w, h->gnss_comm_err);
	w8(&w, h->imu_comm_err);
	w8(&w, h->can_tx_dropped);
	w8(&w, h->reset_count);
	w32(&w, h->log_dropped);
	w16(&w, 0);
	return w.n;
}

bool lr_dec_health(const uint8_t *in, size_t len, struct lr_health *h)
{
	struct rd r = {in, 0};
	uint32_t v;

	if (len != LR_LEN_HEALTH)
		return false;
	v = r8(&r);
	h->gnss_state = (uint8_t)(v & 0x0Fu);
	h->imu_state = (uint8_t)(v >> 4);
	v = r8(&r);
	h->reset_recent = tst(v, 0);
	h->cal_valid = tst(v, 1);
	h->gnss_stale = tst(v, 2);
	h->imu_stale = tst(v, 3);
	h->imu_dropped = (uint16_t)r16(&r);
	h->fifo_overflow = (uint8_t)r8(&r);
	h->queue_overflow = (uint8_t)r8(&r);
	h->gnss_comm_err = (uint8_t)r8(&r);
	h->imu_comm_err = (uint8_t)r8(&r);
	h->can_tx_dropped = (uint8_t)r8(&r);
	h->reset_count = (uint8_t)r8(&r);
	h->log_dropped = r32(&r);
	return true;
}

/* ---- the line ---- */
size_t lr_type_len(unsigned type)
{
	switch (type)
	{
	case LR_HEADER: return LR_LEN_HEADER;
	case LR_GNSS: return LR_LEN_GNSS;
	case LR_IMU_RAW: return LR_LEN_IMU_RAW;
	case LR_IMU_PROC: return LR_LEN_IMU_PROC;
	case LR_TIME: return LR_LEN_TIME;
	case LR_MARK: return LR_LEN_MARK;
	case LR_CAL: return LR_LEN_CAL;
	case LR_HEALTH: return LR_LEN_HEALTH;
	default: return 0;
	}
}

size_t lr_format_line(char *buf, size_t size, uint32_t t_ms, unsigned type, const uint8_t *payload, size_t len)
{
	int head;
	size_t n;

	if (size == 0)
		return 0;
	buf[0] = '\0';
	if (len == 0 || len != lr_type_len(type))
		return 0;
	head = snprintf(buf, size, "%lu,REC,%03X,%u,", (unsigned long)t_ms, type, (unsigned)len);
	if (head < 0 || (size_t)head + len * 2u + 2u > size)
	{
		buf[0] = '\0';
		return 0;
	}
	n = (size_t)head;
	for (size_t i = 0; i < len; i++)
	{
		buf[n++] = k_hex[payload[i] >> 4];
		buf[n++] = k_hex[payload[i] & 0x0Fu];
	}
	buf[n++] = '\n';
	buf[n] = '\0';
	return n;
}

static int hexval(char c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	if (c >= 'A' && c <= 'F')
		return c - 'A' + 10;
	return -1;
}

int lr_parse_line(const char *line, uint32_t *t_ms, unsigned *type, uint8_t *payload, size_t *len)
{
	unsigned long t = 0;
	unsigned ty = 0, declared = 0;
	const char *p = line;
	size_t nd = 0;

	if (!is_digit(*p))
		return 0;
	for (; is_digit(*p); p++)
		t = t * 10u + (unsigned long)(*p - '0');
	if (strncmp(p, ",REC,", 5) != 0)
		return 0;
	p += 5;
	for (int i = 0; i < 3; i++, p++)
	{
		int v = hexval(*p);

		if (v < 0)
			return -1;
		ty = ty * 16u + (unsigned)v;
	}
	if (*p++ != ',' || !is_digit(*p))
		return -1;
	for (; is_digit(*p); p++)
		declared = declared * 10u + (unsigned)(*p - '0');
	if (*p++ != ',' || declared == 0 || declared != lr_type_len(ty))
		return -1;
	for (; nd < declared && hexval(p[0]) >= 0 && hexval(p[1]) >= 0; p += 2)
		payload[nd++] = (uint8_t)(hexval(p[0]) * 16 + hexval(p[1]));
	if (nd != declared || (*p != '\0' && !(*p == '\n' && p[1] == '\0')))
		return -1; /* cut short, too long or a stray character */
	*t_ms = (uint32_t)t;
	*type = ty;
	*len = nd;
	return 1;
}

/* ---- sequence tracker and CAN suppression ---- */
void lr_seq_init(struct lr_seq *s, bool wide)
{
	s->have = false;
	s->last = 0;
	s->mod_mask = wide ? 0xFFFFu : 0x00FFu;
}

uint32_t lr_seq_observe(struct lr_seq *s, uint16_t seq)
{
	uint32_t skipped = 0;

	seq &= s->mod_mask;
	if (s->have)
		skipped = (uint32_t)((uint16_t)(seq - s->last - 1u) & s->mod_mask); /* 0 when consecutive */
	s->have = true;
	s->last = seq;
	return skipped;
}

bool lr_can_tx_suppressed(bool tx, uint32_t id)
{
	return tx && (id == TRACKCAN_DATA_LOGGER_TIME_SYNC_FRAME_ID || id == TRACKCAN_DATA_LOGGER_TIME_SYNC_FOLLOW_UP_FRAME_ID ||
				  (id >= TRACKCAN_DATA_LOGGER_GNSS_FIX_FRAME_ID && id <= TRACKCAN_DATA_LOGGER_GNSS_TIMING_FRAME_ID) ||
				  (id >= TRACKCAN_DATA_LOGGER_IMU_ACCEL_FRAME_ID && id <= TRACKCAN_DATA_LOGGER_IMU_TIME_FRAME_ID) ||
				  id == TRACKCAN_DATA_LOGGER_GPS_IMU_STATUS_FRAME_ID || id == TRACKCAN_DATA_LOGGER_GPS_IMU_COUNTERS_FRAME_ID);
}

void lr_drop_init(struct lr_drop *d)
{
	memset(d, 0, sizeof(*d));
}

void lr_drop_note(struct lr_drop *d, uint16_t seq, uint32_t at_us, uint8_t clock_epoch)
{
	if (d->count == 0u)
	{
		d->first_seq = seq;
		d->at_us = at_us;
		d->clock_epoch = clock_epoch;
	}
	if (d->count != UINT32_MAX)
		d->count++;
}

bool lr_drop_take(struct lr_drop *d, uint8_t source, struct lr_mark *m)
{
	if (d->count == 0u)
		return false;
	m->kind = LR_MARK_LOG_DROPPED;
	m->source = source;
	m->clock_epoch = d->clock_epoch;
	m->first_seq = d->first_seq;
	m->count = d->count;
	m->at_us = d->at_us;
	d->count = 0u;
	return true;
}

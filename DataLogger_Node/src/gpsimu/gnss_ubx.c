#include "gnss_ubx.h"

#include <string.h>

/* ---- checksum and framing ---- */

void ubx_checksum(const uint8_t *data, size_t n, uint8_t *ck_a, uint8_t *ck_b)
{
	uint8_t a = 0, b = 0;

	for (size_t i = 0; i < n; i++) {
		a = (uint8_t)(a + data[i]);
		b = (uint8_t)(b + a);
	}
	*ck_a = a;
	*ck_b = b;
}

void ubx_parser_init(struct ubx_parser *p)
{
	memset(p, 0, sizeof(*p));
}

static void drop(struct ubx_parser *p, uint16_t k)
{
	memmove(p->buf, &p->buf[k], (size_t)(p->n - k));
	p->n = (uint16_t)(p->n - k);
}

/* Scans what is held. Returns when more bytes are needed. */
static size_t scan(struct ubx_parser *p, ubx_frame_fn cb, void *ctx)
{
	size_t frames = 0;

	for (;;) {
		uint16_t len, total;
		uint8_t a, b;

		if (p->n == 0u) {
			return frames;
		}
		if (p->buf[0] != UBX_SYNC1) {
			p->skipped++;
			drop(p, 1u);
			continue;
		}
		if (p->n >= 2u && p->buf[1] != UBX_SYNC2) {
			p->skipped++;
			drop(p, 1u); /* a B5 B5 62 stays in step: the second B5 is looked at next */
			continue;
		}
		if (p->n < UBX_HEADER_LEN) {
			return frames;
		}
		len = (uint16_t)((uint16_t)p->buf[4] | (uint16_t)((uint16_t)p->buf[5] << 8));
		if (len > UBX_PAYLOAD_MAX) {
			p->too_long++;
			drop(p, 1u); /* not kept: hunt for the next B5 62 in what follows */
			continue;
		}
		total = (uint16_t)(UBX_OVERHEAD + len);
		if (p->n < total) {
			return frames;
		}
		ubx_checksum(&p->buf[2], (size_t)(4u + len), &a, &b);
		if (a != p->buf[UBX_HEADER_LEN + len] || b != p->buf[UBX_HEADER_LEN + len + 1u]) {
			p->bad_checksum++;
			drop(p, 1u); /* a real frame may start inside the bytes just rejected */
			continue;
		}
		if (cb != NULL) {
			struct ubx_frame f = { p->buf[2], p->buf[3], len, &p->buf[UBX_HEADER_LEN] };

			cb(ctx, &f);
		}
		p->frames++;
		frames++;
		drop(p, total);
	}
}

size_t ubx_parser_feed(struct ubx_parser *p, const uint8_t *data, size_t n, ubx_frame_fn cb, void *ctx)
{
	size_t frames = 0;

	while (n > 0u) {
		size_t room = sizeof(p->buf) - p->n; /* scan() always leaves less than one whole frame held, so there is room */
		size_t take = n < room ? n : room;

		memcpy(&p->buf[p->n], data, take);
		p->n = (uint16_t)(p->n + take);
		data += take;
		n -= take;
		frames += scan(p, cb, ctx);
	}
	return frames;
}

size_t ubx_build(uint8_t *out, size_t cap, uint8_t cls, uint8_t id, const uint8_t *payload, size_t len)
{
	if (len > 0xFFFFu || cap < UBX_OVERHEAD + len) {
		return 0;
	}
	out[0] = UBX_SYNC1;
	out[1] = UBX_SYNC2;
	out[2] = cls;
	out[3] = id;
	out[4] = (uint8_t)len;
	out[5] = (uint8_t)(len >> 8);
	if (len > 0u) {
		memmove(&out[UBX_HEADER_LEN], payload, len);
	}
	ubx_checksum(&out[2], 4u + len, &out[UBX_HEADER_LEN + len], &out[UBX_HEADER_LEN + len + 1u]);
	return UBX_OVERHEAD + len;
}

/* ---- UBX-CFG-VALSET ---- */

size_t ubx_build_valset(uint8_t *out, size_t cap, uint8_t layers, const struct ubx_cfg_item *items, size_t n)
{
	uint8_t pl[4 + 64 * 8];
	size_t k = 0;

	if (n > 64u) {
		return 0;
	}
	pl[k++] = 0; /* version 0 */
	pl[k++] = layers;
	pl[k++] = 0;
	pl[k++] = 0;
	for (size_t i = 0; i < n; i++) {
		unsigned size_code = (items[i].key >> 28) & 0x7u;
		unsigned bytes = size_code == 4u ? 4u : size_code == 3u ? 2u : (size_code == 2u || size_code == 1u) ? 1u : 0u;

		if (bytes == 0u) {
			return 0; /* a size code this builder does not know (8-byte keys): refuse rather than guess */
		}
		for (unsigned j = 0; j < 4u; j++) {
			pl[k++] = (uint8_t)(items[i].key >> (8u * j));
		}
		for (unsigned j = 0; j < bytes; j++) {
			pl[k++] = (uint8_t)(items[i].value >> (8u * j));
		}
	}
	return ubx_build(out, cap, UBX_CLS_CFG, UBX_ID_CFG_VALSET, pl, k);
}

size_t ubx_build_gnss_config(uint8_t *out, size_t cap, uint16_t meas_ms, uint8_t tim_tp_every)
{
	const struct ubx_cfg_item items[] = {
		{ UBX_KEY_UART1OUTPROT_NMEA, 0 },
		{ UBX_KEY_UART1OUTPROT_UBX, 1 },
		{ UBX_KEY_RATE_MEAS, meas_ms },
		{ UBX_KEY_RATE_NAV, 1 },
		{ UBX_KEY_MSGOUT_NAV_PVT_UART1, 1 },
		{ UBX_KEY_MSGOUT_TIM_TP_UART1, tim_tp_every },
	};

	return ubx_build_valset(out, cap, UBX_LAYER_RAM, items, sizeof(items) / sizeof(items[0]));
}

/* ---- UBX-NAV-PVT ---- */

int64_t ubx_days_from_civil(int year, unsigned month, unsigned day)
{
	int64_t y = year;
	int64_t era, yoe, doy, doe;

	y -= month <= 2u ? 1 : 0;
	era = (y >= 0 ? y : y - 399) / 400;
	yoe = y - era * 400;
	doy = (153 * (int64_t)(month > 2u ? month - 3u : month + 9u) + 2) / 5 + (int64_t)day - 1;
	doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
	return era * 146097 + doe - 719468;
}

static uint32_t rd32(const uint8_t *p)
{
	return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int32_t rd32s(const uint8_t *p)
{
	return (int32_t)rd32(p);
}

/* round(v * num / den) for v >= 0, saturated at max */
static uint16_t scale_sat(uint64_t v, uint64_t num, uint64_t den, uint16_t max)
{
	uint64_t r = (v * num + den / 2u) / den;

	return r > max ? max : (uint16_t)r;
}

bool ubx_nav_pvt_to_epoch(const uint8_t *pl, size_t len, struct gi_gnss_epoch *e)
{
	unsigned fix, flags, month, day, hour, min, sec;
	int year;
	bool fix_ok, llh_ok, fix_pos, fix_3d;
	int32_t g_speed, head_mot, hmsl, nano;

	if (len != UBX_NAV_PVT_LEN) {
		return false;
	}
	memset(e, 0, sizeof(*e));
	fix = pl[20];
	flags = pl[21];
	year = (int)((unsigned)pl[4] | (unsigned)pl[5] << 8);
	month = pl[6];
	day = pl[7];
	hour = pl[8];
	min = pl[9];
	sec = pl[10];

	e->fix_type = fix <= 5u ? (uint8_t)fix : 0u;
	fix_ok = (flags & 1u) != 0u;                 /* gnssFixOK (p.142) */
	llh_ok = (pl[78] & 1u) == 0u;                /* flags3.invalidLlh = 0 */
	fix_pos = (fix == 2u || fix == 3u || fix == 4u) && fix_ok && llh_ok;
	fix_3d = fix_pos && (fix == 3u || fix == 4u);

	/* position: 1e-7 deg, the same unit as the schema, no rounding */
	e->lon_e7 = rd32s(&pl[24]);
	e->lat_e7 = rd32s(&pl[28]);
	e->pos_valid = fix_pos && e->lat_e7 != GI_I32_INVALID && e->lon_e7 != GI_I32_INVALID;

	/* altitude: hMSL mm -> 0.25 m steps, rounded to nearest (ties away from zero), only with a 3D fix, and only inside the schema range */
	hmsl = rd32s(&pl[36]);
	{
		int64_t q = ((int64_t)hmsl + (hmsl >= 0 ? 125 : -125)) / 250;

		e->alt_valid = fix_3d && e->pos_valid && q >= -32767 && q <= 32767;
		e->alt_q = e->alt_valid ? (int16_t)q : GI_I16_INVALID;
	}

	/* accuracies: mm -> 0.01 m (10 mm), saturating at 65534 ("this or more"); 65535 stays "unknown" */
	e->hacc_valid = e->pos_valid;
	e->hacc_cm = scale_sat(rd32(&pl[40]), 1, 10, 65534u);
	e->vacc_valid = e->alt_valid;
	e->vacc_cm = scale_sat(rd32(&pl[44]), 1, 10, 65534u);

	e->num_sv = pl[23] > 254u ? 254u : pl[23];
	e->num_sv_valid = true;

	/* ground speed mm/s -> 0.01 km/h: x 3.6 / 10 = x 0.36 (10 000 mm/s = 36 km/h = 3600). A negative value is clamped to 0. */
	g_speed = rd32s(&pl[60]);
	e->speed_valid = e->pos_valid;
	e->speed_kmh_x100 = scale_sat(g_speed > 0 ? (uint64_t)g_speed : 0u, 36, 100, 65534u);
	e->speed_acc_valid = e->pos_valid;
	e->speed_acc_kmh_x100 = scale_sat(rd32(&pl[68]), 36, 100, 65534u);

	/* course: headMot 1e-5 deg -> 0.01 deg; only when moving (a standing car has no meaningful course) */
	head_mot = rd32s(&pl[64]);
	e->course_valid = e->speed_valid && g_speed >= GNSS_COURSE_MIN_SPEED_MM_S && head_mot >= 0 && head_mot < 36000000;
	if (e->course_valid) {
		uint16_t c = scale_sat((uint64_t)head_mot, 1, 1000, 36000u);

		e->course_cdeg = c >= 36000u ? 0u : c; /* 359.996 deg rounds to 360.00 = north again */
	}
	e->course_acc_valid = e->course_valid;
	e->course_acc_deg = (uint8_t)scale_sat(rd32(&pl[72]), 1, 100000, 254u);

	/* time: UTC. Needs all three validity flags (the schema's rule); second 60 (leap second) cannot be a Unix time and is sent invalid. */
	e->date_valid = (pl[11] & 1u) != 0u;
	e->time_of_day_valid = (pl[11] & 2u) != 0u;
	e->fully_resolved = (pl[11] & 4u) != 0u;
	nano = rd32s(&pl[16]);
	e->utc_valid = e->date_valid && e->time_of_day_valid && e->fully_resolved && year >= 1970 && year <= 2099 && month >= 1u && month <= 12u
		&& day >= 1u && day <= 31u && hour <= 23u && min <= 59u && sec <= 59u && nano > -1000000000 && nano < 1000000000;
	e->unix_sec = GI_U32_INVALID;
	e->utc_ms = GI_U16_INVALID;
	if (e->utc_valid) {
		int64_t t_ms = (ubx_days_from_civil(year, month, day) * 86400 + (int64_t)hour * 3600 + (int64_t)min * 60 + (int64_t)sec) * 1000;
		int64_t ns = nano;
		int64_t ms_part = ns >= 0 ? ns / 1000000 : -((-ns + 999999) / 1000000); /* floor, so -1 ns is 1 ms before */

		t_ms += ms_part;
		if (t_ms < 0 || t_ms / 1000 >= 0xFFFFFFFFLL) {
			e->utc_valid = false;
		} else {
			e->unix_sec = (uint32_t)(t_ms / 1000);
			e->utc_ms = (uint16_t)(t_ms % 1000);
		}
	}
	return true;
}

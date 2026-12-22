/*******************************************************
 * @file test_gnss_ubx.c
 * @brief Host tests for the UBX parser, the frame and VALSET builders and the NAV-PVT conversion (TCAN-49).
 *
 * Expected values are worked out by hand from UBX-21022436 (checksum, field offsets, unit scales) or from independent tools (`date -u` for Unix times,
 * a separate Python Fletcher sum for the checksums), never copied from the code's own output. A comment "hand" marks the arithmetic.
 * NOTHING HERE IS MEASURED: no receiver was connected.
 *******************************************************/
#include <stdio.h>
#include <string.h>

#include "gnss_ubx.h"

static int l_checks, l_failures;

#define CHECK(cond)                                                          \
	do {                                                                     \
		l_checks++;                                                          \
		if (!(cond)) {                                                       \
			l_failures++;                                                    \
			printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);           \
		}                                                                    \
	} while (0)

/* ACK-ACK for CFG-VALSET: payload 06 8A. hand: a = 05+01+02+00+06+8A = 0x98; b = 05+06+08+08+0E+98 = 0xC1 (mod 256). */
static const uint8_t ACK_VALSET[] = { 0xB5, 0x62, 0x05, 0x01, 0x02, 0x00, 0x06, 0x8A, 0x98, 0xC1 };

struct got {
	int n;
	uint8_t cls[8], id[8];
	uint16_t len[8];
	uint8_t first_payload_byte[8];
};

static void on_frame(void *ctx, const struct ubx_frame *f)
{
	struct got *g = ctx;

	if (g->n < 8) {
		g->cls[g->n] = f->cls;
		g->id[g->n] = f->id;
		g->len[g->n] = f->len;
		g->first_payload_byte[g->n] = f->len > 0u ? f->payload[0] : 0u;
	}
	g->n++;
}

static void test_checksum_and_build(void)
{
	uint8_t a, b, buf[64];
	size_t n;
	const uint8_t pl[2] = { 0x06, 0x8A };
	/* hand: CFG-VALSET, version 0, layer RAM, key CFG-UART1OUTPROT-NMEA 0x10740002 (bytes 02 00 74 10), value 0. a = 0x20, b = 0xB7 (worked on paper, see the log) */
	const uint8_t valset[] = { 0xB5, 0x62, 0x06, 0x8A, 0x09, 0x00, 0x00, 0x01, 0x00, 0x00, 0x02, 0x00, 0x74, 0x10, 0x00, 0x20, 0xB7 };
	struct ubx_cfg_item it = { UBX_KEY_UART1OUTPROT_NMEA, 0 };

	ubx_checksum(&ACK_VALSET[2], 6, &a, &b);
	CHECK(a == 0x98 && b == 0xC1);
	ubx_checksum(NULL, 0, &a, &b);
	CHECK(a == 0 && b == 0);
	n = ubx_build(buf, sizeof(buf), 0x05, 0x01, pl, 2);
	CHECK(n == sizeof(ACK_VALSET) && memcmp(buf, ACK_VALSET, n) == 0);
	CHECK(ubx_build(buf, 9, 0x05, 0x01, pl, 2) == 0); /* does not fit */
	CHECK(ubx_build(buf, 10, 0x05, 0x01, pl, 2) == 10);
	n = ubx_build_valset(buf, sizeof(buf), UBX_LAYER_RAM, &it, 1);
	CHECK(n == sizeof(valset) && memcmp(buf, valset, n) == 0);
	/* a 2-byte and a 4-byte value are little-endian: CFG-RATE-MEAS (30210001) = 100 = 0x0064 -> 64 00; a made-up 4-byte key 0x40520001 = 38400 = 0x9600 -> 00 96 00 00 */
	{
		struct ubx_cfg_item two[2] = { { UBX_KEY_RATE_MEAS, 100 }, { 0x40520001u, 38400 } };

		n = ubx_build_valset(buf, sizeof(buf), 0x01, two, 2);
		CHECK(n == 8 + 4 + 6 + 8);
		CHECK(buf[4] == 18 && buf[5] == 0);
		CHECK(buf[10] == 0x01 && buf[11] == 0x00 && buf[12] == 0x21 && buf[13] == 0x30 && buf[14] == 0x64 && buf[15] == 0x00);
		CHECK(buf[16] == 0x01 && buf[17] == 0x00 && buf[18] == 0x52 && buf[19] == 0x40 && buf[20] == 0x00 && buf[21] == 0x96 && buf[22] == 0x00 && buf[23] == 0x00);
	}
	{ /* a size code of 5 (8 bytes) is not built */
		struct ubx_cfg_item bad = { 0x50000001u, 1 };

		CHECK(ubx_build_valset(buf, sizeof(buf), 1, &bad, 1) == 0);
	}
	/* the start-up configuration: payload 4 + 5 + 5 + 6 + 6 + 5 + 5 = 36 bytes (hand), frame 44 */
	n = ubx_build_gnss_config(buf, sizeof(buf), 100, 10);
	CHECK(n == 44 && buf[4] == 36 && buf[5] == 0);
	CHECK(buf[7] == UBX_LAYER_RAM);
	CHECK(buf[10] == 0x02 && buf[11] == 0x00 && buf[12] == 0x74 && buf[13] == 0x10 && buf[14] == 0); /* NMEA off */
	CHECK(buf[15] == 0x01 && buf[16] == 0x00 && buf[17] == 0x74 && buf[18] == 0x10 && buf[19] == 1); /* UBX on */
	CHECK(buf[20] == 0x01 && buf[21] == 0x00 && buf[22] == 0x21 && buf[23] == 0x30 && buf[24] == 100 && buf[25] == 0); /* 100 ms */
	CHECK(buf[26] == 0x02 && buf[27] == 0x00 && buf[28] == 0x21 && buf[29] == 0x30 && buf[30] == 1 && buf[31] == 0); /* one solution per measurement */
	CHECK(buf[32] == 0x07 && buf[33] == 0x00 && buf[34] == 0x91 && buf[35] == 0x20 && buf[36] == 1); /* NAV-PVT UART1 every solution */
	CHECK(buf[37] == 0x7E && buf[38] == 0x01 && buf[39] == 0x91 && buf[40] == 0x20 && buf[41] == 10); /* TIM-TP UART1 (7E, not UART2's 7F) every 10th */
	{
		uint8_t ca, cb;

		ubx_checksum(&buf[2], 4 + 36, &ca, &cb);
		CHECK(buf[42] == ca && buf[43] == cb);
	}
}

static void test_parser(void)
{
	struct ubx_parser p;
	struct got g;
	uint8_t stream[400];
	size_t n, i;

	/* one frame, delivered byte by byte and in every two-part split */
	ubx_parser_init(&p);
	memset(&g, 0, sizeof(g));
	for (i = 0; i < sizeof(ACK_VALSET); i++) {
		(void)ubx_parser_feed(&p, &ACK_VALSET[i], 1, on_frame, &g);
	}
	CHECK(g.n == 1 && g.cls[0] == 0x05 && g.id[0] == 0x01 && g.len[0] == 2 && g.first_payload_byte[0] == 0x06);
	CHECK(p.frames == 1 && p.bad_checksum == 0 && p.skipped == 0 && p.n == 0);
	for (n = 0; n <= sizeof(ACK_VALSET); n++) {
		ubx_parser_init(&p);
		memset(&g, 0, sizeof(g));
		(void)ubx_parser_feed(&p, ACK_VALSET, n, on_frame, &g);
		(void)ubx_parser_feed(&p, &ACK_VALSET[n], sizeof(ACK_VALSET) - n, on_frame, &g);
		CHECK(g.n == 1);
	}

	/* garbage in front, between and a B5 B5 62 (hand: the second B5 starts the frame) */
	ubx_parser_init(&p);
	memset(&g, 0, sizeof(g));
	n = 0;
	stream[n++] = 0x00;
	stream[n++] = 0x24; /* "$" of an NMEA sentence */
	stream[n++] = 0xB5;
	stream[n++] = 0xB5;
	memcpy(&stream[n], &ACK_VALSET[1], sizeof(ACK_VALSET) - 1); /* B5 + (62 05 01 ...) so the stream holds B5 B5 62 ... */
	n += sizeof(ACK_VALSET) - 1;
	stream[n++] = 0x62; /* a lone 62 */
	memcpy(&stream[n], ACK_VALSET, sizeof(ACK_VALSET));
	n += sizeof(ACK_VALSET);
	CHECK(ubx_parser_feed(&p, stream, n, on_frame, &g) == 2 && g.n == 2);
	CHECK(p.skipped == 4 && p.bad_checksum == 0); /* hand: 00, 24, the first B5 of B5 B5, and the lone 62 */

	/* a flipped checksum bit is counted and the frame is not delivered */
	{
		uint8_t bad[sizeof(ACK_VALSET)];

		memcpy(bad, ACK_VALSET, sizeof(bad));
		bad[9] ^= 0x01;
		ubx_parser_init(&p);
		memset(&g, 0, sizeof(g));
		CHECK(ubx_parser_feed(&p, bad, sizeof(bad), on_frame, &g) == 0 && g.n == 0 && p.bad_checksum == 1);
		memcpy(bad, ACK_VALSET, sizeof(bad));
		bad[6] ^= 0x80; /* a payload bit */
		CHECK(ubx_parser_feed(&p, bad, sizeof(bad), on_frame, &g) == 0 && p.bad_checksum == 2);
	}

	/* a false header (len 20) that swallows a real frame: after the checksum failure the real frame inside is still found */
	ubx_parser_init(&p);
	memset(&g, 0, sizeof(g));
	n = 0;
	stream[n++] = 0xB5;
	stream[n++] = 0x62;
	stream[n++] = 0x01;
	stream[n++] = 0x02;
	stream[n++] = 20; /* len 20: header 6 + 20 + 2 = 28 bytes would be needed */
	stream[n++] = 0;
	memcpy(&stream[n], ACK_VALSET, sizeof(ACK_VALSET)); /* the real frame sits inside the false one */
	n += sizeof(ACK_VALSET);
	memset(&stream[n], 0x11, 12); /* the rest of the false frame, wrong checksum */
	n += 12;
	CHECK(ubx_parser_feed(&p, stream, n, on_frame, &g) == 1 && g.n == 1 && g.cls[0] == 5 && p.bad_checksum == 1);

	/* a length above the buffer is dropped at once (not waited for) and the frame behind it is found */
	ubx_parser_init(&p);
	memset(&g, 0, sizeof(g));
	n = 0;
	stream[n++] = 0xB5;
	stream[n++] = 0x62;
	stream[n++] = 0x01;
	stream[n++] = 0x35;
	stream[n++] = 0xFF;
	stream[n++] = 0x7F; /* len 32767 */
	memcpy(&stream[n], ACK_VALSET, sizeof(ACK_VALSET));
	n += sizeof(ACK_VALSET);
	CHECK(ubx_parser_feed(&p, stream, n, on_frame, &g) == 1 && p.too_long == 1 && p.n == 0);
	/* the largest payload kept (96) passes, 97 is dropped (hand: UBX_PAYLOAD_MAX) */
	{
		uint8_t pl[97], fr[UBX_FRAME_MAX + 16];

		memset(pl, 0x5A, sizeof(pl));
		ubx_parser_init(&p);
		memset(&g, 0, sizeof(g));
		n = ubx_build(fr, sizeof(fr), 0x01, 0x35, pl, 96);
		CHECK(n == 104 && ubx_parser_feed(&p, fr, n, on_frame, &g) == 1 && g.len[0] == 96);
		n = ubx_build(fr, sizeof(fr), 0x01, 0x35, pl, 97);
		CHECK(n == 105 && ubx_parser_feed(&p, fr, n, on_frame, &g) == 0 && p.too_long >= 1);
	}

	/* memory stays bounded: 100 000 random-ish bytes never grow the held count past one frame, and a good frame afterwards still parses */
	ubx_parser_init(&p);
	memset(&g, 0, sizeof(g));
	{
		uint32_t x = 12345u;
		uint8_t chunk[64];
		size_t k, maxheld = 0;

		for (k = 0; k < 100000u / sizeof(chunk); k++) {
			for (i = 0; i < sizeof(chunk); i++) {
				x = x * 1664525u + 1013904223u;
				chunk[i] = (uint8_t)(x >> 24);
				if ((x & 0x3Fu) == 0u) {
					chunk[i] = 0xB5; /* plenty of false sync bytes */
				}
			}
			(void)ubx_parser_feed(&p, chunk, sizeof(chunk), on_frame, &g);
			if (p.n > maxheld) {
				maxheld = p.n;
			}
		}
		CHECK(maxheld < UBX_FRAME_MAX);
		(void)ubx_parser_feed(&p, ACK_VALSET, sizeof(ACK_VALSET), on_frame, &g);
		CHECK(g.n >= 1 && g.cls[g.n - 1 < 8 ? g.n - 1 : 7] == 0x05);
	}
	/* two frames in one call, and one cut in the middle of the checksum */
	ubx_parser_init(&p);
	memset(&g, 0, sizeof(g));
	memcpy(stream, ACK_VALSET, sizeof(ACK_VALSET));
	memcpy(&stream[sizeof(ACK_VALSET)], ACK_VALSET, sizeof(ACK_VALSET));
	CHECK(ubx_parser_feed(&p, stream, 2 * sizeof(ACK_VALSET) - 1, on_frame, &g) == 1 && p.n == sizeof(ACK_VALSET) - 1);
	CHECK(ubx_parser_feed(&p, &stream[2 * sizeof(ACK_VALSET) - 1], 1, on_frame, &g) == 1 && g.n == 2);
}

static void w32(uint8_t *p, size_t off, uint32_t v)
{
	p[off] = (uint8_t)v;
	p[off + 1] = (uint8_t)(v >> 8);
	p[off + 2] = (uint8_t)(v >> 16);
	p[off + 3] = (uint8_t)(v >> 24);
}

/* A good 3D fix at 2026-12-21 14:30:15.250 UTC (offsets: UBX-21022436 p.141-143). */
static void pvt_base(uint8_t *pl)
{
	memset(pl, 0, 92);
	pl[4] = 0xEA; /* 2026 = 0x07EA */
	pl[5] = 0x07;
	pl[6] = 12;
	pl[7] = 21;
	pl[8] = 14;
	pl[9] = 30;
	pl[10] = 15;
	pl[11] = 0x07; /* validDate, validTime, fullyResolved */
	w32(pl, 16, 250000000u); /* nano */
	pl[20] = 3;
	pl[21] = 0x01; /* gnssFixOK */
	pl[23] = 17;
	w32(pl, 24, (uint32_t)-1052500000); /* lon -105.25 deg */
	w32(pl, 28, 405000000u);            /* lat 40.5 deg */
	w32(pl, 36, 1620000u);              /* hMSL 1620.000 m */
	w32(pl, 40, 1234u);                 /* hAcc mm */
	w32(pl, 44, 2000u);                 /* vAcc mm */
	w32(pl, 60, 10000u);                /* gSpeed 10 m/s */
	w32(pl, 64, 9000000u);              /* headMot 90.00000 deg */
	w32(pl, 68, 150u);                  /* sAcc mm/s */
	w32(pl, 72, 140000u);               /* headAcc 1.4 deg */
}

static void test_nav_pvt(void)
{
	uint8_t pl[92];
	struct gi_gnss_epoch e;

	pvt_base(pl);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e));
	CHECK(e.fix_type == 3 && e.pos_valid && e.alt_valid);
	CHECK(e.lat_e7 == 405000000 && e.lon_e7 == -1052500000);
	CHECK(e.alt_q == 6480);            /* hand: 1 620 000 mm / 250 mm = 6480 */
	CHECK(e.hacc_valid && e.hacc_cm == 123); /* hand: 1234 mm = 123.4 x 10 mm -> 123 */
	CHECK(e.vacc_valid && e.vacc_cm == 200);
	CHECK(e.num_sv_valid && e.num_sv == 17);
	CHECK(e.speed_valid && e.speed_kmh_x100 == 3600);  /* hand: 10 m/s = 36 km/h = 3600 x 0.01 km/h */
	CHECK(e.speed_acc_valid && e.speed_acc_kmh_x100 == 54); /* hand: 150 x 0.36 = 54 */
	CHECK(e.course_valid && e.course_cdeg == 9000);     /* hand: 90.00000 deg = 9000 x 0.01 deg */
	CHECK(e.course_acc_valid && e.course_acc_deg == 1); /* hand: 1.4 deg rounds to 1 */
	CHECK(e.utc_valid && e.date_valid && e.time_of_day_valid && e.fully_resolved);
	CHECK(e.unix_sec == 1797863415u && e.utc_ms == 250); /* `date -u -j -f ... "2026-12-21 14:30:15" +%s` */

	pl[16] = 0; /* nano = -30 ms: a time just before the second, the ms borrow from it */
	w32(pl, 16, (uint32_t)-30000000);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.unix_sec == 1797863414u && e.utc_ms == 970);
	w32(pl, 16, (uint32_t)-1); /* -1 ns is still inside millisecond 999 of the previous second (floor) */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.unix_sec == 1797863414u && e.utc_ms == 999);
	w32(pl, 16, 999999999u);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.unix_sec == 1797863415u && e.utc_ms == 999);
	w32(pl, 16, 1000000000u); /* out of the documented range -1e9 .. 1e9 exclusive: not trusted */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.utc_valid && e.unix_sec == GI_U32_INVALID && e.utc_ms == GI_U16_INVALID);

	pvt_base(pl);
	pl[10] = 60; /* leap second: no Unix time */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.utc_valid && e.unix_sec == GI_U32_INVALID);
	pvt_base(pl);
	pl[11] = 0x03; /* not fully resolved */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.utc_valid && e.date_valid && e.time_of_day_valid && !e.fully_resolved);
	pvt_base(pl);
	pl[11] = 0x05; /* time of day not valid */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.utc_valid && !e.time_of_day_valid);

	/* leap day and the end of the range: `date -u` */
	pvt_base(pl);
	pl[4] = 0xD0; /* 2000 */
	pl[5] = 0x07;
	pl[6] = 2;
	pl[7] = 29;
	pl[8] = 23;
	pl[9] = 59;
	pl[10] = 59;
	w32(pl, 16, 0);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.utc_valid && e.unix_sec == 951868799u && e.utc_ms == 0);
	pvt_base(pl);
	pl[4] = 0x33; /* 2099 = 0x0833 */
	pl[5] = 0x08;
	pl[6] = 12;
	pl[7] = 31;
	pl[8] = 23;
	pl[9] = 59;
	pl[10] = 59;
	w32(pl, 16, 0);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.utc_valid && e.unix_sec == 4102444799u);
	pl[4] = 0x34; /* 2100 */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.utc_valid);

	/* no fix, 2D fix, fix not OK, invalid lat/lon */
	pvt_base(pl);
	pl[20] = 0;
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.fix_type == 0 && !e.pos_valid && !e.alt_valid && !e.speed_valid && !e.course_valid && !e.hacc_valid);
	pvt_base(pl);
	pl[20] = 2;
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.pos_valid && !e.alt_valid && e.alt_q == GI_I16_INVALID && !e.vacc_valid && e.speed_valid);
	pvt_base(pl);
	pl[20] = 5; /* time only */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.fix_type == 5 && !e.pos_valid && e.utc_valid);
	pvt_base(pl);
	pl[21] = 0x00;
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.pos_valid);
	pvt_base(pl);
	pl[78] = 0x01; /* invalidLlh */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.pos_valid && !e.alt_valid);
	pvt_base(pl);
	pl[20] = 9; /* unknown fix type */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.fix_type == 0 && !e.pos_valid);

	/* speed and course */
	pvt_base(pl);
	w32(pl, 60, 400); /* 0.4 m/s: below the course limit */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.speed_valid && e.speed_kmh_x100 == 144 && !e.course_valid && !e.course_acc_valid); /* hand: 400 x 0.36 = 144 */
	w32(pl, 60, 500); /* exactly the limit: valid */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.course_valid && e.speed_kmh_x100 == 180);
	w32(pl, 60, (uint32_t)-5000);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.speed_valid && e.speed_kmh_x100 == 0 && !e.course_valid);
	pvt_base(pl);
	w32(pl, 64, 35999960u); /* 359.9996 deg rounds to 360.00 = 0 */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.course_valid && e.course_cdeg == 0);
	w32(pl, 64, 35999499u); /* 359.99499 deg -> 35999 */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.course_cdeg == 35999);
	w32(pl, 64, (uint32_t)-1);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.course_valid);
	w32(pl, 64, 36000000u);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.course_valid);
	pvt_base(pl);
	w32(pl, 72, 150000u); /* 1.5 deg: rounds up to 2 */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.course_acc_deg == 2);
	w32(pl, 72, 0xFFFFFFFFu); /* saturates at 254 ("254 or more"); 255 stays "unknown" */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.course_acc_deg == 254);

	/* altitude rounding to 0.25 m, ties away from zero, and the schema's range */
	pvt_base(pl);
	w32(pl, 36, (uint32_t)-125);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.alt_valid && e.alt_q == -1);
	w32(pl, 36, (uint32_t)-124);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.alt_q == 0);
	w32(pl, 36, 124);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.alt_q == 0);
	w32(pl, 36, 125);
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.alt_q == 1);
	w32(pl, 36, 8191750u); /* 8191.75 m = 32767 steps: the last valid value */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.alt_valid && e.alt_q == 32767);
	w32(pl, 36, 8192000u); /* 32768 steps: out of range */
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && !e.alt_valid && e.alt_q == GI_I16_INVALID && !e.vacc_valid);

	/* accuracy saturation, satellite count */
	pvt_base(pl);
	w32(pl, 40, 0xFFFFFFFFu);
	pl[23] = 255;
	CHECK(ubx_nav_pvt_to_epoch(pl, 92, &e) && e.hacc_cm == 65534 && e.num_sv == 254);

	/* a wrong length is refused and writes nothing the caller relies on */
	CHECK(!ubx_nav_pvt_to_epoch(pl, 91, &e) && !ubx_nav_pvt_to_epoch(pl, 93, &e) && !ubx_nav_pvt_to_epoch(pl, 0, &e));
	CHECK(ubx_days_from_civil(1970, 1, 1) == 0 && ubx_days_from_civil(1970, 3, 1) == 59 && ubx_days_from_civil(2000, 3, 1) == 11017);
}

int main(void)
{
	test_checksum_and_build();
	test_parser();
	test_nav_pvt();
	printf("%d checks, %d failures\n", l_checks, l_failures);
	return l_failures == 0 ? 0 : 1;
}

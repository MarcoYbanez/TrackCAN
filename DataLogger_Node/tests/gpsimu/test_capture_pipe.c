/*******************************************************
 * @file test_capture_pipe.c
 * @brief Host tests for the SPSC ring, the GPT2 capture driver (against a register block in memory) and the GNSS pipeline into the TCAN-47 time base (TCAN-49).
 *
 * Register values are worked out by hand from the i.MX RT1060 RM Rev 3 chapter 52 (bit positions in trackcan's own header are NOT reused: each constant
 * below is written out as a number). Times use a perfect simulated clock, so the expected values are exact arithmetic, not measurements.
 * NOTHING HERE RAN ON THE CHIP.
 *******************************************************/
#include <stdio.h>
#include <string.h>

#include "gnss_pipe.h"
#include "gpt_capture.h"
#include "spsc_ring.h"

static int l_checks, l_failures;

#define CHECK(cond)                                                          \
	do {                                                                     \
		l_checks++;                                                          \
		if (!(cond)) {                                                       \
			l_failures++;                                                    \
			printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);           \
		}                                                                    \
	} while (0)

static void test_ring(void)
{
	struct spsc_ring r;
	uint32_t store[4], v = 0, rep = 0;

	CHECK(!spsc_init(&r, store, 4, 3) && !spsc_init(&r, store, 4, 0) && !spsc_init(&r, store, 0, 4) && !spsc_init(&r, NULL, 4, 4)); /* cap must be 2^n */
	CHECK(spsc_init(&r, store, sizeof(uint32_t), 4));
	CHECK(!spsc_pop(&r, &v) && spsc_count(&r) == 0);
	for (uint32_t i = 1; i <= 4; i++) {
		CHECK(spsc_push(&r, &i));
	}
	v = 5;
	CHECK(!spsc_push(&r, &v) && !spsc_push(&r, &v) && spsc_overflow(&r) == 2 && spsc_count(&r) == 4); /* the NEWEST is dropped, the queue is intact */
	CHECK(spsc_overflow_take(&r, &rep) == 2 && spsc_overflow_take(&r, &rep) == 0); /* reported once */
	for (uint32_t i = 1; i <= 4; i++) {
		CHECK(spsc_pop(&r, &v) && v == i);
	}
	CHECK(!spsc_pop(&r, &v));
	v = 6;
	CHECK(!spsc_push(&r, &v) == 0 && spsc_overflow_take(&r, &rep) == 0); /* room again, no new drop */
	CHECK(r.high_water == 4);
	/* free-running counters across the 2^32 wrap */
	spsc_init(&r, store, sizeof(uint32_t), 4);
	atomic_store(&r.head, 0xFFFFFFFEu);
	atomic_store(&r.tail, 0xFFFFFFFEu);
	for (uint32_t i = 10; i < 16; i++) {
		CHECK(spsc_push(&r, &i) && spsc_pop(&r, &v) && v == i);
	}
	for (uint32_t i = 20; i < 24; i++) {
		CHECK(spsc_push(&r, &i));
	}
	CHECK(spsc_count(&r) == 4 && !spsc_push(&r, &v));
	for (uint32_t i = 20; i < 24; i++) {
		CHECK(spsc_pop(&r, &v) && v == i);
	}
}

static void test_gpt(void)
{
	struct gpt_regs regs;
	struct gpt_capture c;
	struct spsc_ring pps, imu;
	uint32_t ps[4], is[4], v;

	CHECK(sizeof(struct gpt_regs) == 0x28); /* RM p.3023: registers 00h..24h */
	CHECK(offsetof(struct gpt_regs, ICR) == 0x1C && offsetof(struct gpt_regs, CNT) == 0x24 && offsetof(struct gpt_regs, SR) == 0x08 && offsetof(struct gpt_regs, IR) == 0x0C);
	CHECK(GPT2_BASE_ADDR == 0x401F0000u);
	memset(&regs, 0, sizeof(regs));
	spsc_init(&pps, ps, 4, 4);
	spsc_init(&imu, is, 4, 4);
	gpt_capture_init(&c, &regs, &pps, &imu);

	regs.IR = 0x18;
	regs.CR = 0x1;
	gpt_capture_begin_reset(&c);
	CHECK(regs.IR == 0 && regs.CR == 0x8000); /* interrupts off, software reset requested (SWR = bit 15) */
	CHECK(!gpt_capture_reset_done(&c));
	regs.CR = 0; /* the chip clears SWR when done */
	CHECK(gpt_capture_reset_done(&c));

	gpt_capture_start(&c);
	/* hand: EN_24M bit 10 = 0x400, CLKSRC 101b at bits 8..6 = 0x140, FRR bit 9 = 0x200, ENMOD bit 1 = 0x2, DBGEN bit 2 = 0x4, EN bit 0 = 0x1,
	 * IM1 = 01b at bits 17..16 = 0x10000, IM2 = 01b at bits 19..18 = 0x40000: total 0x50747 */
	CHECK(regs.CR == 0x50747u);
	CHECK(regs.PR == 0x17u); /* PRESCALER = 23, PRESCALER24M = 0 (a 4-bit field, cannot hold 23): 24 MHz / 24 = 1 MHz */
	CHECK((regs.PR >> 12) == 0u && (regs.PR & 0xFFFu) == 23u);
	CHECK(regs.IR == 0x18u);    /* IF1IE = bit 3, IF2IE = bit 4 */
	CHECK(regs.SR == 0x3Fu);    /* flags cleared before enabling */

	/* the counter is the producer clock */
	regs.CNT = 123456789u;
	CHECK(gpt_capture_now_us(&c) == 123456789u);

	/* PPS = capture 2 (ICR[1], SR bit 4); IMU INT1 = capture 1 (ICR[0], SR bit 3). Different values so a swap shows. */
	regs.ICR[0] = 1111;
	regs.ICR[1] = 2222;
	regs.SR = 0x10; /* only IF2 */
	gpt_capture_isr(&c);
	CHECK(regs.SR == 0x10); /* wrote 1 to IF2 only (W1C), not to IF1 */
	CHECK(spsc_pop(&pps, &v) && v == 2222 && spsc_count(&imu) == 0 && c.pps_edges == 1 && c.imu_edges == 0);
	regs.SR = 0x08;
	gpt_capture_isr(&c);
	CHECK(regs.SR == 0x08 && spsc_pop(&imu, &v) && v == 1111 && spsc_count(&pps) == 0 && c.imu_edges == 1);
	regs.SR = 0x18; /* both */
	gpt_capture_isr(&c);
	CHECK(spsc_pop(&pps, &v) && v == 2222 && spsc_pop(&imu, &v) && v == 1111);
	regs.SR = 0x20; /* rollover flag only: nothing captured */
	gpt_capture_isr(&c);
	CHECK(spsc_count(&pps) == 0 && spsc_count(&imu) == 0 && c.pps_edges == 2 && c.imu_edges == 2);
	/* a full ring never blocks the ISR and counts the drop */
	for (int i = 0; i < 6; i++) {
		regs.SR = 0x10;
		gpt_capture_isr(&c);
	}
	CHECK(c.pps_edges == 8 && spsc_count(&pps) == 4 && spsc_overflow(&pps) == 2);
}

/* ---- the GNSS pipeline ---- */
#define U0 1800000000u /* 2027-01-15 08:00:00 UTC (`date -u -r 1800000000`) */
#define L(s) (10000000u + ((s) - U0) * 1000000u)

static void w32(uint8_t *p, size_t off, uint32_t v)
{
	p[off] = (uint8_t)v;
	p[off + 1] = (uint8_t)(v >> 8);
	p[off + 2] = (uint8_t)(v >> 16);
	p[off + 3] = (uint8_t)(v >> 24);
}

/* A TIM-TP frame for UTC second s: week 2453 and tow = s - 315964800 - 2453 x 604800 = 460 800 s + (s - U0) (hand: 315 964 800 + 1 483 574 400 + 460 800 = 1 800 000 000). */
static size_t tim_tp_frame(uint8_t *out, uint32_t s)
{
	uint8_t pl[16];

	memset(pl, 0, sizeof(pl));
	w32(pl, 0, (460800u + (s - U0)) * 1000u);
	pl[12] = 2453 & 0xFF;
	pl[13] = 2453 >> 8;
	pl[14] = 0x03; /* timeBase UTC, utc available, qErr valid, locked */
	return ubx_build(out, 64, UBX_CLS_TIM, UBX_ID_TIM_TP, pl, 16);
}

/* A NAV-PVT frame for 08:00:(s-U0) UTC plus ms. */
static size_t nav_pvt_frame(uint8_t *out, uint32_t s, uint32_t ms)
{
	uint8_t pl[92];

	memset(pl, 0, sizeof(pl));
	pl[4] = 0xEB; /* 2027 = 0x07EB */
	pl[5] = 0x07;
	pl[6] = 1;
	pl[7] = 15;
	pl[8] = 8;
	pl[9] = 0;
	pl[10] = (uint8_t)(s - U0);
	pl[11] = 0x07;
	w32(pl, 16, ms * 1000000u);
	pl[20] = 3;
	pl[21] = 1;
	pl[23] = 12;
	w32(pl, 28, 405000000u);
	w32(pl, 24, 105000000u);
	w32(pl, 60, 20000u);
	w32(pl, 64, 18000000u);
	return ubx_build(out, 128, UBX_CLS_NAV, UBX_ID_NAV_PVT, pl, 92);
}

static void push_chunk(struct spsc_ring *ring, const uint8_t *data, size_t n, uint32_t rx_us)
{
	struct gnss_rx_chunk ch;
	size_t off = 0;

	while (off < n) {
		size_t take = n - off > GNSS_RX_CHUNK_MAX ? GNSS_RX_CHUNK_MAX : n - off;

		memset(&ch, 0, sizeof(ch));
		ch.rx_us = rx_us;
		ch.n = (uint8_t)take;
		memcpy(ch.data, &data[off], take);
		CHECK(spsc_push(ring, &ch));
		off += take;
	}
}

static void test_pipeline(void)
{
	struct gi_tb tb;
	struct gi_tb_params tp;
	struct gnss_pipe gp;
	struct spsc_ring epochs, pps, rx;
	struct gi_gnss_epoch es[8], e;
	uint32_t edges[16];
	struct gnss_rx_chunk chunks[64];
	uint8_t f[160];
	size_t n;

	gi_tb_params_default(&tp);
	gi_tb_init(&tb, &tp, 7);
	CHECK(spsc_init(&epochs, es, sizeof(es[0]), 8) && spsc_init(&pps, edges, 4, 16) && spsc_init(&rx, chunks, sizeof(chunks[0]), 64));
	gnss_pipe_init(&gp, &tb, &epochs, 7);

	/* All edges are queued first and the chunks second: the order BETWEEN the rings carries no timing information, the stamps do. Inside a ring the
	 * stamps rise, as they do in the firmware (one ISR fills each). Per second s, in time order: +50 ms a NAV-PVT before any lock (arrival time only);
	 * +200 ms the TIM-TP for second s+1; +500 ms (s = U0+1) a NAV-PVT after the first accepted edge but before the lock, when a model exists but is not
	 * trusted yet; +150 ms (s = U0+4) a NAV-PVT for 08:00:04.100, which arrived 150 ms after that pulse. */
	for (uint32_t s = U0; s <= U0 + 5; s++) {
		uint32_t t = L(s);

		CHECK(spsc_push(&pps, &t));
	}
	for (uint32_t s = U0; s <= U0 + 5; s++) {
		if (s == U0) {
			n = nav_pvt_frame(f, U0, 0);
			push_chunk(&rx, f, n, L(s) + 50000u);
		}
		if (s == U0 + 4) {
			n = nav_pvt_frame(f, U0 + 4, 100);
			push_chunk(&rx, f, n, L(s) + 150000u);
		}
		if (s < U0 + 5) {
			n = tim_tp_frame(f, s + 1);
			push_chunk(&rx, f, n, L(s) + 200000u);
		}
		if (s == U0 + 1) {
			n = nav_pvt_frame(f, U0 + 1, 0);
			push_chunk(&rx, f, n, L(s) + 500000u);
		}
	}

	(void)gnss_pipe_service(&gp, &pps, &rx);
	CHECK(gp.edge_result[GI_EDGE_UNLABELLED] == 1);  /* the first edge had no message before it */
	CHECK(gp.edge_result[GI_EDGE_LABELLED] == 5);    /* edges U0+1 .. U0+5, each with the second its TIM-TP announced */
	CHECK(gp.edge_result[GI_EDGE_INCONSISTENT] == 0 && gp.edge_result[GI_EDGE_GLITCH] == 0 && tb.tp_replaced == 0 && tb.tp_stale == 0);
	CHECK(gp.tim_tp == 5 && gp.tim_tp_unusable == 0 && gp.nav_pvt == 3);
	CHECK(tb.state == GI_TS_LOCKED && tb.last_edge_unix == U0 + 5);
	CHECK(spsc_count(&epochs) == 3);
	CHECK(spsc_pop(&epochs, &e) && e.nav_seq == 0 && e.clock_epoch == 7);
	CHECK(!e.time_anchored && !e.nav_time_valid && e.nav_time_us == L(U0) + 50000u);
	CHECK(e.utc_valid && e.unix_sec == U0 && e.utc_ms == 0);
	CHECK(spsc_pop(&epochs, &e) && e.nav_seq == 1 && !e.time_anchored && !e.nav_time_valid && e.nav_time_us == L(U0 + 1) + 500000u);
	CHECK(spsc_pop(&epochs, &e) && e.nav_seq == 2);
	/* hand: pulse U0+4 was captured at 10 000 000 + 4 000 000 = 14 000 000 us; the epoch is 100 ms after it */
	CHECK(e.time_anchored && e.nav_time_valid);
	CHECK(gi_us_diff(e.nav_time_us, 14100000u) >= -2 && gi_us_diff(e.nav_time_us, 14100000u) <= 2);
	CHECK(e.utc_valid && e.unix_sec == U0 + 4 && e.utc_ms == 100 && e.pos_valid && e.speed_kmh_x100 == 7200); /* hand: 20 m/s = 72 km/h */
}

static void test_pipeline_noise(void)
{
	/* a byte stream with garbage, a split TIM-TP and a bad checksum between frames still delivers the good frames */
	struct gi_tb tb;
	struct gi_tb_params tp;
	struct gnss_pipe gp;
	struct spsc_ring epochs;
	struct gi_gnss_epoch es[4];
	uint8_t f[160], bad[160];
	size_t n;

	gi_tb_params_default(&tp);
	gi_tb_init(&tb, &tp, 1);
	spsc_init(&epochs, es, sizeof(es[0]), 4);
	gnss_pipe_init(&gp, &tb, &epochs, 1);
	n = nav_pvt_frame(f, U0, 500);
	memcpy(bad, f, n);
	bad[50] ^= 0x10;
	gnss_pipe_rx(&gp, (const uint8_t *)"$GNGGA,1,2,3*00\r\n", 17, 1000);
	gnss_pipe_rx(&gp, bad, n, 2000);
	gnss_pipe_rx(&gp, f, 40, 3000);
	gnss_pipe_rx(&gp, &f[40], n - 40, 4000);
	CHECK(gp.nav_pvt == 1 && gp.parser.bad_checksum >= 1 && spsc_count(&epochs) == 1);
	/* ACK / NAK are counted and the rejected message is remembered */
	{
		const uint8_t pl_nak[2] = { UBX_CLS_CFG, UBX_ID_CFG_VALSET };

		n = ubx_build(f, sizeof(f), UBX_CLS_ACK, UBX_ID_ACK_NAK, pl_nak, 2);
		gnss_pipe_rx(&gp, f, n, 5000);
		CHECK(gp.nak == 1 && gp.last_nak_cls == 0x06 && gp.last_nak_id == 0x8A && gp.ack == 0);
		n = ubx_build(f, sizeof(f), UBX_CLS_ACK, UBX_ID_ACK_ACK, pl_nak, 2);
		gnss_pipe_rx(&gp, f, n, 6000);
		CHECK(gp.ack == 1);
	}
	/* a full epoch ring drops and counts, it does not block the parser */
	for (int i = 0; i < 6; i++) {
		n = nav_pvt_frame(f, U0, 500);
		gnss_pipe_rx(&gp, f, n, 7000);
	}
	CHECK(spsc_count(&epochs) == 4 && gp.epochs_dropped == 3); /* hand: 7 epochs offered (1 + 6), a ring of 4 keeps the first 4 and drops 3 */
	/* NavSeq counts every epoch, dropped or not, so a consumer sees the gap */
	{
		struct gi_gnss_epoch e;

		for (int i = 0; i < 3; i++) {
			CHECK(spsc_pop(&epochs, &e));
		}
		CHECK(spsc_pop(&epochs, &e) && e.nav_seq == 3);
	}
}

int main(void)
{
	test_ring();
	test_gpt();
	test_pipeline();
	test_pipeline_noise();
	printf("%d checks, %d failures\n", l_checks, l_failures);
	return l_failures == 0 ? 0 : 1;
}

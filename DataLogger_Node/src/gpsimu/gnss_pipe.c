#include "gnss_pipe.h"

#include <string.h>

void gnss_pipe_init(struct gnss_pipe *p, struct gi_tb *tb, struct spsc_ring *epochs, uint8_t clock_epoch)
{
	memset(p, 0, sizeof(*p));
	ubx_parser_init(&p->parser);
	p->tb = tb;
	p->epochs = epochs;
	p->clock_epoch = clock_epoch;
}

/* Producer-clock time of an epoch whose UTC time is known: invert the time base's local->UTC map. Two Newton steps are exact enough (the map's slope is
 * 1 + skew, skew below 0.5 %, so the second step leaves skew^2 x offset = well under 1 us for offsets of 100 ms). */
static bool utc_to_local(struct gi_tb *tb, uint64_t utc_us, uint32_t guess, uint32_t *local)
{
	uint32_t x = guess;

	for (int i = 0; i < 3; i++) {
		uint64_t y;

		if (!gi_clk_est_map(&tb->est, x, &y)) {
			return false;
		}
		x = (uint32_t)((int64_t)x + (int64_t)utc_us - (int64_t)y);
	}
	*local = x;
	return true;
}

static void on_nav_pvt(struct gnss_pipe *p, const struct ubx_frame *f)
{
	struct gi_gnss_epoch e;
	struct gi_tb_status st;

	if (!ubx_nav_pvt_to_epoch(f->payload, f->len, &e)) {
		p->nav_pvt_bad++;
		return;
	}
	p->nav_pvt++;
	e.nav_seq = p->nav_seq++;
	e.clock_epoch = p->clock_epoch;
	/* NavTimeUs: when the time base is tied to the PPS (Locked or Holdover) and the receiver gave a full UTC time, the epoch's UTC time is mapped back
	 * to the local clock. Otherwise the value is only the arrival time and is flagged not valid, not anchored. [decision] */
	e.nav_time_us = p->rx_us;
	e.time_anchored = false;
	e.nav_time_valid = false;
	gi_tb_status(p->tb, p->rx_us, &st);
	if (e.utc_valid && st.time_valid) {
		uint32_t local;
		uint64_t utc_us = (uint64_t)e.unix_sec * GI_US_PER_S + (uint64_t)e.utc_ms * 1000u;

		if (utc_to_local(p->tb, utc_us, p->rx_us, &local) && gi_us_diff(p->rx_us, local) >= 0 && gi_us_diff(p->rx_us, local) < 2000000) {
			e.nav_time_us = local;
			e.time_anchored = true;
			e.nav_time_valid = true;
		}
	}
	if (!spsc_push(p->epochs, &e)) {
		p->epochs_dropped++;
	}
}

static void on_tim_tp(struct gnss_pipe *p, const struct ubx_frame *f)
{
	struct gi_tim_tp tp;
	uint32_t unix_sec;

	p->tim_tp++;
	if (!gi_ubx_tim_tp_parse(f->payload, f->len, &tp) || !gi_tim_tp_unix_sec(&tp, GNSS_LEAP_SECONDS, &unix_sec)) {
		p->tim_tp_unusable++;
		return;
	}
	gi_tb_on_time_msg(p->tb, p->rx_us, unix_sec, tp.qerr_ps, !tp.qerr_invalid);
}

static void on_frame(void *ctx, const struct ubx_frame *f)
{
	struct gnss_pipe *p = ctx;

	p->last_frame_rx_us = p->rx_us;
	p->seen_frame = true;
	if (f->cls == UBX_CLS_NAV && f->id == UBX_ID_NAV_PVT) {
		on_nav_pvt(p, f);
	} else if (f->cls == UBX_CLS_TIM && f->id == UBX_ID_TIM_TP) {
		on_tim_tp(p, f);
	} else if (f->cls == UBX_CLS_ACK && f->len == 2u) {
		if (f->id == UBX_ID_ACK_ACK) {
			p->ack++;
		} else if (f->id == UBX_ID_ACK_NAK) {
			p->nak++;
			p->last_nak_cls = f->payload[0];
			p->last_nak_id = f->payload[1];
		}
	} else {
		p->other_frames++;
	}
}

void gnss_pipe_rx(struct gnss_pipe *p, const uint8_t *data, size_t n, uint32_t rx_us)
{
	p->rx_us = rx_us;
	(void)ubx_parser_feed(&p->parser, data, n, on_frame, p);
}

void gnss_pipe_edge(struct gnss_pipe *p, uint32_t capture_us)
{
	enum gi_edge_result r = gi_tb_on_edge(p->tb, capture_us);

	if ((unsigned)r < 6u) {
		p->edge_result[r]++;
	}
}

uint32_t gnss_pipe_service(struct gnss_pipe *p, struct spsc_ring *pps_ring, struct spsc_ring *rx_ring)
{
	uint32_t handled = 0;

	for (;;) {
		if (!p->have_edge) {
			p->have_edge = spsc_pop(pps_ring, &p->edge_us);
		}
		if (!p->have_chunk) {
			p->have_chunk = spsc_pop(rx_ring, &p->chunk);
		}
		if (!p->have_edge && !p->have_chunk) {
			return handled;
		}
		/* the earlier of the two goes first; at equal time the capture goes first (it is the cause of the byte timing, not the reverse) */
		if (p->have_edge && (!p->have_chunk || gi_us_diff(p->edge_us, p->chunk.rx_us) <= 0)) {
			gnss_pipe_edge(p, p->edge_us);
			p->have_edge = false;
		} else {
			gnss_pipe_rx(p, p->chunk.data, p->chunk.n, p->chunk.rx_us);
			p->have_chunk = false;
		}
		handled++;
	}
}

/*******************************************************
 * @file gnss_pipe.h
 * @brief The GNSS side between the hardware and the time-sync code (TCAN-49): UART chunks -> UBX parser -> TIM-TP into the TCAN-47 time base,
 *        PPS captures into the same time base, NAV-PVT into schema epochs stamped on the producer clock. Portable, host tested.
 *
 * Ordering matters: a TIM-TP labels the NEXT pulse (UBX-21022436 3.18.2), so the capture of pulse N must reach the time base before the TIM-TP that
 * arrived after it. The UART and the capture reach this code through two rings filled by different interrupts; gnss_pipe_service() merges them by their
 * time stamps (producer clock, gi_us_diff), so the result does not depend on which ring the thread happens to drain first.
 *******************************************************/
#ifndef GNSS_PIPE_H
#define GNSS_PIPE_H

#include <stdbool.h>
#include <stdint.h>

#include "gnss_ubx.h"
#include "spsc_ring.h"
#include "trackcan_gpsimu.h"

#define GNSS_RX_CHUNK_MAX 32u
#define GNSS_LEAP_SECONDS 18 /* GPS-UTC since 2017-01-01; used only if the receiver reports a GNSS (not UTC) time base for TIM-TP [unverified: it reports UTC when UTC is available] */

/* What the UART interrupt pushes: the bytes it found, stamped with the producer clock at that moment. */
struct gnss_rx_chunk {
	uint32_t rx_us;
	uint8_t n;
	uint8_t data[GNSS_RX_CHUNK_MAX];
};

struct gnss_pipe {
	struct ubx_parser parser;
	struct gi_tb *tb;
	struct spsc_ring *epochs; /* struct gi_gnss_epoch */
	uint8_t clock_epoch;
	uint8_t nav_seq;
	uint32_t rx_us; /* stamp of the chunk being parsed */
	/* merge state */
	bool have_edge, have_chunk;
	uint32_t edge_us;
	struct gnss_rx_chunk chunk;
	/* counters */
	uint32_t nav_pvt, nav_pvt_bad, tim_tp, tim_tp_unusable, ack, nak, other_frames, epochs_dropped;
	uint32_t edge_result[6]; /* indexed by enum gi_edge_result */
	uint32_t last_frame_rx_us;
	bool seen_frame;
	uint8_t last_nak_cls, last_nak_id;
};

void gnss_pipe_init(struct gnss_pipe *p, struct gi_tb *tb, struct spsc_ring *epochs, uint8_t clock_epoch);
/* Bytes straight in (the tests, and the service loop below). */
void gnss_pipe_rx(struct gnss_pipe *p, const uint8_t *data, size_t n, uint32_t rx_us);
void gnss_pipe_edge(struct gnss_pipe *p, uint32_t capture_us);
/* Drains both rings in time order. Returns the number of items handled. */
uint32_t gnss_pipe_service(struct gnss_pipe *p, struct spsc_ring *pps_ring, struct spsc_ring *rx_ring);

#endif /* GNSS_PIPE_H */

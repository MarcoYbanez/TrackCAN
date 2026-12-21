/*******************************************************
 * @file gpsimu.h
 * @brief Zephyr glue of the DataLogger GPS/IMU layer (TCAN-49): starts the GNSS receiver, the IMU and the GPT2 capture and runs one sensor thread.
 *        Only built with -DDATALOGGER_GPSIMU=ON (default OFF: nothing here has run on hardware).
 *
 * Pins (fixed by the board): GNSS NEO-M9N on LPUART8, pin 21 RX / pin 20 TX, PPS pin 40 (GPT2 capture 2), GNSS reset pin 22. IMU ISM330DHCX on the shared LPSPI3
 * (SCK 27, MOSI 26, MISO 39), CS pin 37, INT1 pin 15 (GPT2 capture 1). Never on 12 V.
 *
 * The thread only fills bounded rings; whoever writes the log (TCAN-51 records, the SD thread) takes items out WITHOUT blocking. A full ring drops the newest
 * item and counts it, so an SD stall costs a counted gap and never a stalled sensor read.
 *******************************************************/
#ifndef GPSIMU_H
#define GPSIMU_H

#include <stdbool.h>
#include <stdint.h>

#include "imu_ism330.h"
#include "trackcan_gpsimu.h"

struct gpsimu_stats {
	/* IMU */
	enum imu_result imu_init_result;
	uint32_t imu_fifo_overflow, imu_bus_errors, imu_parity_errors, imu_items_dropped, imu_words_read, imu_ring_overflow;
	int8_t imu_freq_fine;
	/* GNSS */
	uint32_t gnss_frames, gnss_bad_checksum, gnss_too_long, gnss_nav_pvt, gnss_tim_tp, gnss_ack, gnss_nak, gnss_epochs_dropped, gnss_rx_ring_overflow;
	bool gnss_configured; /* an UBX-ACK-ACK arrived after the VALSET */
	/* capture */
	uint32_t pps_edges, imu_edges, pps_ring_overflow, imu_edge_ring_overflow;
	uint32_t edges_labelled, edges_unlabelled, edges_inconsistent;
	enum gi_ts_state ts_state;
};

/* Starts everything. Returns 0, or a negative errno-style value when a device is not ready (then nothing runs). The IMU and GNSS may still fail to
 * come up later: look at the stats. */
int gpsimu_start(void);
/* Non-blocking readers for the logger. */
bool gpsimu_pop_epoch(struct gi_gnss_epoch *e);
bool gpsimu_pop_imu_item(struct imu_item *it);
void gpsimu_get_stats(struct gpsimu_stats *s);
/* The producer clock now, microseconds (GPT2 counter). */
uint32_t gpsimu_now_us(void);
/* The GNSS time base (PPS-disciplined), for the CAN time-sync sender. Not thread safe: call from the sensor thread's context only, or copy under the app's own lock. */
struct gi_tb *gpsimu_time_base(void);

#endif

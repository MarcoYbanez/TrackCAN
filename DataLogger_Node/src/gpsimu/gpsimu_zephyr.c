/*******************************************************
 * @file gpsimu_zephyr.c
 * @brief Zephyr glue for the GPS/IMU layer (TCAN-49). The logic is in the portable files next to it (host tested); this file only connects them to
 *        LPSPI3, LPUART8, a GPIO and the GPT2 interrupt. COMPILED, NEVER RUN: nothing in this file has been tested on hardware.
 *******************************************************/
#include "gpsimu.h"

#include <stdio.h>
#include <string.h>

#include <fsl_clock.h>
#include <fsl_device_registers.h>
#include <fsl_iomuxc.h>
#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/entropy.h>
#include <zephyr/drivers/spi.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/irq.h>
#include <zephyr/kernel.h>

#include <zephyr/spinlock.h>
#include <zephyr/sys/atomic.h>

#include "gnss_pipe.h"
#include "gnss_ubx.h"
#include "gpsimu_spi_mode.h"
#include "gpsimu_out.h"
#include "gpt_capture.h"
#include "spsc_ring.h"
#ifdef DATALOGGER_CAN_ON
#include "datalogger.h"
#endif

#define SENSOR_THREAD_PRIORITY 6 /* above the SD logger (10) and the CAN thread (7): a sensor read is never starved by the card */
#define SENSOR_THREAD_STACK 4096
#define SENSOR_PERIOD_MS 5       /* about 4 IMU sample pairs per pass at 833 Hz; the chip's FIFO holds far more */
#define IMU_POLL_MAX_WORDS 64u
#define GNSS_MEAS_MS 100u        /* 10 Hz navigation */
#define GNSS_TIM_TP_EVERY 10u    /* TIM-TP once a second at 10 Hz [unverified, bench B2] */
#define REC_RING_LEN 1024        /* records for the SD thread: about 1 s of high-res output (833 raw + 104 processed + 10 GNSS per second) */
#define CAN_RING_LEN 64          /* GPS/IMU frames for the CAN thread: 6 epochs of 5 frames would be 30, an IMU sample is 2 or 3 */
/* THE range setting (TCAN-49 c): the IMU registers, the processed values and the log's calibration record all read these two. The owner may pick 8 g:
 * -DDATALOGGER_IMU_ACCEL_FS_G=8 (cmake cache variable of the same name). +-4000 dps is refused by imu_config_ok. */
#ifndef DATALOGGER_IMU_ACCEL_FS_G
#define DATALOGGER_IMU_ACCEL_FS_G 8
#endif
#ifndef DATALOGGER_IMU_GYRO_FS_DPS
#define DATALOGGER_IMU_GYRO_FS_DPS 2000
#endif
#define GPT2_IRQ_PRIORITY 0      /* same level as every other interrupt in the SoC file: capture itself is in hardware, only reading it waits */

/* Devicetree: see boards/teensy41.overlay */
static const struct spi_dt_spec l_imu_spi = SPI_DT_SPEC_GET(DT_NODELABEL(ism330), SPI_WORD_SET(8) | SPI_OP_MODE_MASTER | SPI_TRANSFER_MSB | GPSIMU_SPI_MODE3, 0);
static const struct device *const l_gnss_uart = DEVICE_DT_GET(DT_NODELABEL(lpuart8));
static const struct gpio_dt_spec l_gnss_reset = GPIO_DT_SPEC_GET(DT_NODELABEL(gnss_reset), gpios);

/* ---- storage, all static ---- */
static uint32_t l_pps_store[16];
static uint32_t l_imu_edge_store[64];
static struct gnss_rx_chunk l_rx_store[64];
static struct gi_gnss_epoch l_epoch_store[8];
static struct imu_item l_item_store[512]; /* about 290 ms of IMU output at 833 Hz */
static struct spsc_ring l_pps_ring, l_imu_edge_ring, l_rx_ring, l_epoch_ring, l_item_ring;
static struct go_rec l_rec_store[REC_RING_LEN];
static tcan_frame_t l_can_store[CAN_RING_LEN];
static struct spsc_ring l_rec_ring, l_can_ring;
static struct go l_go;
static struct go_cfg l_go_cfg;
static struct k_spinlock l_sync_lock; /* go_sync_service (sensor thread), the tx-done callback and go_sync_followup (CAN thread) share l_go.sync */
static atomic_t l_log_mode;
static atomic_t l_fs_req, l_fs_ready;
static bool l_fs_daily, l_fs_continued;
static struct go_rec l_fs_recs[3];
static volatile bool l_running;
static uint32_t l_last_item_ms, l_last_epoch_ms;
static bool l_have_item, l_have_epoch, l_last_epoch_pos;

static struct gpt_capture l_cap;
static struct gi_tb l_tb;
static struct gnss_pipe l_pipe;
static struct imu l_imu;
static enum imu_result l_imu_init_result = IMU_ERR_STATE;
static bool l_gnss_configured;
static uint32_t l_uart_rx_dropped;

static K_THREAD_STACK_DEFINE(l_stack, SENSOR_THREAD_STACK);
static struct k_thread l_thread;

/* ---- IMU bus: one chip-select cycle per call ---- */
static int imu_bus_read(void *ctx, uint8_t reg, uint8_t *buf, size_t n)
{
	uint8_t tx[1 + ISM_BURST_WORDS * ISM_FIFO_WORD];
	struct spi_buf txb = { .buf = tx, .len = 1 + n };
	struct spi_buf rxb[2] = { { .buf = NULL, .len = 1 }, { .buf = buf, .len = n } }; /* the byte clocked in during the command is skipped */
	struct spi_buf_set txs = { .buffers = &txb, .count = 1 };
	struct spi_buf_set rxs = { .buffers = rxb, .count = 2 };

	ARG_UNUSED(ctx);
	if (n > ISM_BURST_WORDS * ISM_FIFO_WORD) {
		return -EINVAL;
	}
	memset(tx, 0, 1 + n);
	tx[0] = (uint8_t)(ISM_SPI_READ | reg);
	return spi_transceive_dt(&l_imu_spi, &txs, &rxs);
}

static uint32_t imu_bus_now_us(void *ctx)
{
	ARG_UNUSED(ctx);
	return gpt_capture_now_us(&l_cap);
}

static int imu_bus_write(void *ctx, uint8_t reg, uint8_t value)
{
	uint8_t tx[2] = { (uint8_t)(reg & 0x7Fu), value };
	struct spi_buf txb = { .buf = tx, .len = 2 };
	struct spi_buf_set txs = { .buffers = &txb, .count = 1 };

	ARG_UNUSED(ctx);
	return spi_write_dt(&l_imu_spi, &txs);
}

static void imu_bus_delay(void *ctx, uint32_t ms)
{
	ARG_UNUSED(ctx);
	k_msleep((int32_t)ms);
}

/* ---- interrupts ---- */
static void gpt2_isr(const void *arg)
{
	ARG_UNUSED(arg);
	gpt_capture_isr(&l_cap);
}

static void gnss_uart_isr(const struct device *dev, void *user_data)
{
	ARG_UNUSED(user_data);
	uart_irq_update(dev);
	while (uart_irq_rx_ready(dev)) {
		struct gnss_rx_chunk ch;
		int n = uart_fifo_read(dev, ch.data, sizeof(ch.data));

		if (n <= 0) {
			break;
		}
		ch.n = (uint8_t)n;
		ch.rx_us = gpt_capture_now_us(&l_cap);
		if (!spsc_push(&l_rx_ring, &ch)) {
			l_uart_rx_dropped++;
		}
	}
}

/* ---- start-up of the two sensors ---- */
static void gnss_send(const uint8_t *data, size_t n)
{
	for (size_t i = 0; i < n; i++) {
		uart_poll_out(l_gnss_uart, data[i]);
	}
}

static void gnss_start(void)
{
	uint8_t cfg[64];
	size_t n = ubx_build_gnss_config(cfg, sizeof(cfg), (uint16_t)GNSS_MEAS_MS, GNSS_TIM_TP_EVERY);

	/* RESET_N has an internal pull-up (10 kOhm, NEO-M9N datasheet): drive it low to reset, then let go (high impedance). The minimum low time is not
	 * stated in the text read [unverified]: 100 ms. */
	(void)gpio_pin_configure_dt(&l_gnss_reset, GPIO_OUTPUT_ACTIVE);
	k_msleep(100);
	(void)gpio_pin_configure_dt(&l_gnss_reset, GPIO_INPUT);
	k_msleep(500); /* [unverified] time until the receiver accepts commands */
	for (int attempt = 0; attempt < 3 && n > 0u; attempt++) {
		uint32_t acks = l_pipe.ack;

		gnss_send(cfg, n);
		for (int i = 0; i < 20; i++) { /* up to 1 s for the ACK; the sensor thread is not running yet, so drain here */
			k_msleep(50);
			(void)gnss_pipe_service(&l_pipe, &l_pps_ring, &l_rx_ring);
			if (l_pipe.ack != acks) {
				l_gnss_configured = true;
				return;
			}
		}
	}
}

#ifdef DATALOGGER_GPSIMU_BENCH
/* Bench build: one status line per second (the sensor thread itself takes the items out of the rings). */
static void bench_report(uint32_t now_ms, uint32_t *last_ms)
{
	struct gpsimu_stats s;

	if (now_ms - *last_ms < 1000u) {
		return;
	}
	*last_ms = now_ms;
	gpsimu_get_stats(&s);
	printf("GPSIMU imu_init=%d words=%u ovf=%u parity=%u bus=%u drop=%u fine=%d | gnss cfg=%d frames=%u pvt=%u tp=%u ack=%u nak=%u badck=%u | pps=%u imu_int=%u "
	       "lab=%u unlab=%u incons=%u ts=%d\n",
	       (int)s.imu_init_result, s.imu_words_read, s.imu_fifo_overflow, s.imu_parity_errors, s.imu_bus_errors, s.imu_items_dropped, (int)s.imu_freq_fine,
	       (int)s.gnss_configured, s.gnss_frames, s.gnss_nav_pvt, s.gnss_tim_tp, s.gnss_ack, s.gnss_nak, s.gnss_bad_checksum, s.pps_edges, s.imu_edges,
	       s.edges_labelled, s.edges_unlabelled, s.edges_inconsistent, (int)s.ts_state);
}
#endif

/* Everything after the sensors have been read: the rings are emptied into the output side (records for the SD thread, frames for the CAN thread). This
 * thread is the only consumer of the item and epoch rings and the only user of the time base. Nothing here waits for the card or the bus. */
static void output_step(uint32_t *last_second_ms)
{
	struct imu_item it;
	struct gi_gnss_epoch e;
	uint32_t now_ms = (uint32_t)k_uptime_get_32();
	uint32_t now_us = gpt_capture_now_us(&l_cap);

	go_set_mode(&l_go, (enum go_mode)atomic_get(&l_log_mode));
	go_set_freq_fine(&l_go, l_imu.freq_fine);
	if (atomic_cas(&l_fs_req, 1, 0)) { /* a file is being opened: its first records, made now (mode is already as the SD thread set it) */
		(void)go_file_start(&l_go, &l_tb, l_fs_daily, l_fs_continued, now_ms, now_us, l_fs_recs);
		atomic_set(&l_fs_ready, 1);
	}
	while (spsc_pop(&l_item_ring, &it)) {
		l_have_item = true;
		l_last_item_ms = now_ms;
		go_on_imu_item(&l_go, &it, now_ms);
	}
	while (spsc_pop(&l_epoch_ring, &e)) {
		l_have_epoch = true;
		l_last_epoch_ms = now_ms;
		l_last_epoch_pos = e.pos_valid;
		go_on_epoch(&l_go, &e, now_ms, now_us);
	}
	{
		k_spinlock_key_t key = k_spin_lock(&l_sync_lock);

		go_sync_service(&l_go, &l_tb, now_us);
		k_spin_unlock(&l_sync_lock, key);
	}
	if (now_ms - *last_second_ms >= 1000u) {
		struct gpsimu_stats s;
		struct go_health_in h;
		uint32_t qo;
		bool imu_have = l_have_item;
		uint32_t imu_age = now_ms - l_last_item_ms;

		*last_second_ms = now_ms;
		gpsimu_get_stats(&s);
		memset(&h, 0, sizeof(h));
		h.gnss_state = go_gnss_state(now_ms, s.gnss_frames, s.gnss_configured, l_have_epoch, now_ms - l_last_epoch_ms, l_last_epoch_pos);
		h.imu_state = go_imu_state((int)s.imu_init_result, imu_have, imu_age);
		h.gnss_stale = h.gnss_state == 4u;
		h.imu_stale = h.imu_state == 3u;
		h.imu_dropped = (uint16_t)(s.imu_items_dropped + l_go.st.rec_dropped[GO_SRC_RAW] + l_go.st.rec_dropped[GO_SRC_PROC]);
		h.fifo_overflow = (uint8_t)s.imu_fifo_overflow;
		qo = s.imu_ring_overflow + s.gnss_epochs_dropped + s.gnss_rx_ring_overflow + s.pps_ring_overflow + s.imu_edge_ring_overflow + spsc_overflow(&l_rec_ring);
		h.queue_overflow = (uint8_t)qo;
		h.gnss_comm_err = (uint8_t)(s.gnss_bad_checksum + s.gnss_too_long);
		h.imu_comm_err = (uint8_t)(s.imu_bus_errors + s.imu_parity_errors);
		h.can_tx_dropped = (uint8_t)(l_go.st.can_frames_dropped
#ifdef DATALOGGER_CAN_ON
						+ datalogger_can_tx_dropped()
#endif
		);
		go_on_second(&l_go, &l_tb, &h, now_ms, now_us);
	}
}

static void sensor_thread(void *a, void *b, void *c)
{
	uint32_t last_second_ms = 0;

#ifdef DATALOGGER_GPSIMU_BENCH
	uint32_t last_report_ms = 0;
#endif
	ARG_UNUSED(a);
	ARG_UNUSED(b);
	ARG_UNUSED(c);
	for (;;) {
		uint32_t edge;

		if (l_imu_init_result == IMU_OK) {
			(void)imu_poll(&l_imu, &l_item_ring, IMU_POLL_MAX_WORDS);
		}
		(void)gnss_pipe_service(&l_pipe, &l_pps_ring, &l_rx_ring);
		while (spsc_pop(&l_imu_edge_ring, &edge)) {
			/* INT1 capture values: counted by the ISR. Mapping them to the FIFO's sensor clock (TCAN-47 item B9) is a later step. */
		}
		output_step(&last_second_ms);
#ifdef DATALOGGER_GPSIMU_BENCH
		bench_report((uint32_t)k_uptime_get_32(), &last_report_ms);
#endif
		k_msleep(SENSOR_PERIOD_MS);
	}
}

int gpsimu_start(void)
{
	struct gi_tb_params tp;
	struct imu_bus bus = { NULL, imu_bus_read, imu_bus_write, imu_bus_delay, imu_bus_now_us };
	struct imu_config icfg;
	const struct device *rng = DEVICE_DT_GET(DT_ALIAS(rand_gen));
	uint8_t epoch_tag = 0;

	if (!spi_is_ready_dt(&l_imu_spi) || !device_is_ready(l_gnss_uart) || !gpio_is_ready_dt(&l_gnss_reset)) {
		return -ENODEV;
	}
	(void)spsc_init(&l_pps_ring, l_pps_store, sizeof(l_pps_store[0]), ARRAY_SIZE(l_pps_store));
	(void)spsc_init(&l_imu_edge_ring, l_imu_edge_store, sizeof(l_imu_edge_store[0]), ARRAY_SIZE(l_imu_edge_store));
	(void)spsc_init(&l_rx_ring, l_rx_store, sizeof(l_rx_store[0]), ARRAY_SIZE(l_rx_store));
	(void)spsc_init(&l_epoch_ring, l_epoch_store, sizeof(l_epoch_store[0]), ARRAY_SIZE(l_epoch_store));
	(void)spsc_init(&l_item_ring, l_item_store, sizeof(l_item_store[0]), ARRAY_SIZE(l_item_store));
	(void)spsc_init(&l_rec_ring, l_rec_store, sizeof(l_rec_store[0]), ARRAY_SIZE(l_rec_store));
	(void)spsc_init(&l_can_ring, l_can_store, sizeof(l_can_store[0]), ARRAY_SIZE(l_can_store));

	/* GPT2: ungate its clocks, route the two capture pads (pin 15 = GPIO_AD_B1_03, pin 40 = GPIO_AD_B1_04, ALT8, RM table 10-1; the macros also set the input
	 * select "daisy" register), reset it and start it (RM 52.6.1). Pad value 0x100B0 = hysteresis on, no pull, no keeper: both pads are driven by push-pull
	 * outputs (the receiver's TIMEPULSE, the IMU INT1). [unverified electrical choice] */
	IOMUXC_SetPinMux(IOMUXC_GPIO_AD_B1_03_GPT2_CAPTURE1, 0U);
	IOMUXC_SetPinConfig(IOMUXC_GPIO_AD_B1_03_GPT2_CAPTURE1, 0x100B0U);
	IOMUXC_SetPinMux(IOMUXC_GPIO_AD_B1_04_GPT2_CAPTURE2, 0U);
	IOMUXC_SetPinConfig(IOMUXC_GPIO_AD_B1_04_GPT2_CAPTURE2, 0x100B0U);
	CLOCK_EnableClock(kCLOCK_Gpt2);
	CLOCK_EnableClock(kCLOCK_Gpt2S);
	gpt_capture_init(&l_cap, (struct gpt_regs *)GPT2_BASE_ADDR, &l_pps_ring, &l_imu_edge_ring);
	gpt_capture_begin_reset(&l_cap);
	for (int i = 0; i < 1000 && !gpt_capture_reset_done(&l_cap); i++) {
	}
	if (!gpt_capture_reset_done(&l_cap)) {
		return -EIO;
	}
	IRQ_CONNECT(GPT2_IRQn, GPT2_IRQ_PRIORITY, gpt2_isr, NULL, 0);
	irq_enable(GPT2_IRQn);
	gpt_capture_start(&l_cap);

	/* The clock epoch tag (schema 5) must change at every boot, and there is no RTC: one hardware random byte (the TRNG of main.c's alias), or, if it is not
	 * ready, the low byte of the core cycle counter. [unverified: neither confirmed on hardware; 1 boot in 256 can repeat the tag] */
	if (!device_is_ready(rng) || entropy_get_entropy(rng, &epoch_tag, 1) != 0) {
		epoch_tag = (uint8_t)(k_cycle_get_32() & 0xFFu);
	}
	gi_tb_params_default(&tp);
	gi_tb_init(&l_tb, &tp, epoch_tag);
	gnss_pipe_init(&l_pipe, &l_tb, &l_epoch_ring, l_tb.clock_epoch);

	/* GNSS: UART RX by interrupt into the chunk ring, then reset the receiver and configure it. */
	uart_irq_callback_user_data_set(l_gnss_uart, gnss_uart_isr, NULL);
	uart_irq_rx_enable(l_gnss_uart);
	gnss_start();

	/* IMU */
	imu_config_default(&icfg);
	icfg.accel_fs_g = DATALOGGER_IMU_ACCEL_FS_G;
	icfg.gyro_fs_dps = DATALOGGER_IMU_GYRO_FS_DPS;
	if (!imu_config_ok(&icfg)) {
		return -EINVAL; /* a range the schema or the log cannot carry: refuse to start rather than log wrong units */
	}
	l_go_cfg.accel_fs_g = icfg.accel_fs_g;
	l_go_cfg.gyro_fs_dps = icfg.gyro_fs_dps;
	l_go_cfg.gnss_rate_hz = (uint8_t)(1000u / GNSS_MEAS_MS);
	go_init(&l_go, &l_go_cfg, &l_rec_ring, &l_can_ring, l_tb.clock_epoch);
	l_imu_init_result = imu_init(&l_imu, &bus, &icfg);

#ifdef DATALOGGER_CAN_ON
	{
		static const struct datalogger_can_extra extra = { .pop = gpsimu_can_pop, .tx_done = gpsimu_can_tx_done };

		datalogger_can_set_extra(&extra);
	}
#endif
	l_running = true;
	k_thread_create(&l_thread, l_stack, K_THREAD_STACK_SIZEOF(l_stack), sensor_thread, NULL, NULL, NULL, SENSOR_THREAD_PRIORITY, 0, K_NO_WAIT);
	k_thread_name_set(&l_thread, "gpsimu");
	return 0;
}

void gpsimu_set_log_mode(int mode)
{
	atomic_set(&l_log_mode, mode);
}

bool gpsimu_file_start(bool daily, bool continued, struct go_rec out[3])
{
	if (!l_running) {
		return false;
	}
	l_fs_daily = daily;
	l_fs_continued = continued;
	atomic_set(&l_fs_ready, 0);
	atomic_set(&l_fs_req, 1);
	for (int i = 0; i < 50; i++) { /* the sensor thread answers within one pass (5 ms) */
		if (atomic_get(&l_fs_ready) != 0) {
			memcpy(out, l_fs_recs, sizeof(l_fs_recs));
			return true;
		}
		k_msleep(2);
	}
	return false;
}

bool gpsimu_pop_rec(struct go_rec *r)
{
	return spsc_pop(&l_rec_ring, r);
}

bool gpsimu_rec_pending(void)
{
	return spsc_count(&l_rec_ring) != 0u;
}

void gpsimu_rec_flush(void)
{
	struct go_rec r;

	while (spsc_pop(&l_rec_ring, &r)) {
	}
}

bool gpsimu_can_pop(tcan_frame_t *f)
{
	bool ready;
	k_spinlock_key_t key = k_spin_lock(&l_sync_lock);

	ready = go_sync_followup(&l_go, gpt_capture_now_us(&l_cap), f);
	k_spin_unlock(&l_sync_lock, key);
	return ready || spsc_pop(&l_can_ring, f);
}

void gpsimu_can_tx_done(uint32_t id, uint8_t data0, int error)
{
	if (id == TRACKCAN_DATA_LOGGER_TIME_SYNC_FRAME_ID && error == 0) {
		uint32_t stamp = gpt_capture_now_us(&l_cap);
		k_spinlock_key_t key = k_spin_lock(&l_sync_lock);

		go_sync_tx_done(&l_go, data0, stamp);
		k_spin_unlock(&l_sync_lock, key);
	}
}

bool gpsimu_pop_epoch(struct gi_gnss_epoch *e)
{
	return spsc_pop(&l_epoch_ring, e);
}

bool gpsimu_pop_imu_item(struct imu_item *it)
{
	return spsc_pop(&l_item_ring, it);
}

uint32_t gpsimu_now_us(void)
{
	return gpt_capture_now_us(&l_cap);
}

struct gi_tb *gpsimu_time_base(void)
{
	return &l_tb;
}

void gpsimu_get_stats(struct gpsimu_stats *s)
{
	memset(s, 0, sizeof(*s));
	s->imu_init_result = l_imu_init_result;
	s->imu_fifo_overflow = l_imu.fifo_overflow;
	s->imu_bus_errors = l_imu.bus_errors;
	s->imu_parity_errors = l_imu.parity_errors;
	s->imu_items_dropped = l_imu.items_dropped;
	s->imu_words_read = l_imu.words_read;
	s->imu_ring_overflow = spsc_overflow(&l_item_ring);
	s->imu_freq_fine = l_imu.freq_fine;
	s->gnss_frames = l_pipe.parser.frames;
	s->gnss_bad_checksum = l_pipe.parser.bad_checksum;
	s->gnss_too_long = l_pipe.parser.too_long;
	s->gnss_nav_pvt = l_pipe.nav_pvt;
	s->gnss_tim_tp = l_pipe.tim_tp;
	s->gnss_ack = l_pipe.ack;
	s->gnss_nak = l_pipe.nak;
	s->gnss_epochs_dropped = l_pipe.epochs_dropped;
	s->gnss_rx_ring_overflow = spsc_overflow(&l_rx_ring) + l_uart_rx_dropped;
	s->gnss_configured = l_gnss_configured;
	s->pps_edges = l_cap.pps_edges;
	s->imu_edges = l_cap.imu_edges;
	s->pps_ring_overflow = spsc_overflow(&l_pps_ring);
	s->imu_edge_ring_overflow = spsc_overflow(&l_imu_edge_ring);
	s->edges_labelled = l_pipe.edge_result[GI_EDGE_LABELLED];
	s->edges_unlabelled = l_pipe.edge_result[GI_EDGE_UNLABELLED];
	s->edges_inconsistent = l_pipe.edge_result[GI_EDGE_INCONSISTENT];
	s->ts_state = l_tb.state;
}

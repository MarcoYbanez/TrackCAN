/*******************************************************
 * @file imu_ism330.h
 * @brief ST ISM330DHCX driver logic for the DataLogger (TCAN-49): start-up sequence over SPI, FIFO reader, WHO_AM_I check. Portable C: the bus is a
 *        small function table (imu_bus), so the host tests drive it with a simulated chip and the firmware plugs in Zephyr SPI.
 *
 * Sources: DS13012 Rev 7 (ISM330DHCX datasheet) and AN5398 Rev 4, both local copies, not committed. Page numbers are the PDF's "page n/167" (DS) and
 * "page n/132" (AN). Anything not in them is marked [unverified]. NOTHING HERE HAS RUN ON A REAL CHIP.
 *
 * What it does: soft-resets the chip, selects SPI only (I2C_disable and DEVICE_CONF, DS p.37), sets accel and gyro to 833 Hz, batches both into the FIFO
 * with a 32-bit timestamp word every 8 batch events, pulses INT1 on every accelerometer sample (for the GPT2 capture), then reads the FIFO word by
 * word-group and hands each decoded word to a ring. The decoding of the 7-byte words, the timestamp unwrapping and the lost-word count are the TCAN-47
 * code (gi_st_fifo_word in trackcan_gpsimu.c); this file only moves bytes and counts errors.
 *******************************************************/
#ifndef IMU_ISM330_H
#define IMU_ISM330_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "spsc_ring.h"
#include "trackcan_gpsimu.h"

/* Register addresses: DS13012 Table 19, p.39-41. */
#define ISM_REG_PIN_CTRL 0x02u
#define ISM_REG_FIFO_CTRL1 0x07u
#define ISM_REG_FIFO_CTRL2 0x08u
#define ISM_REG_FIFO_CTRL3 0x09u
#define ISM_REG_FIFO_CTRL4 0x0Au
#define ISM_REG_COUNTER_BDR_REG1 0x0Bu
#define ISM_REG_INT1_CTRL 0x0Du
#define ISM_REG_WHO_AM_I 0x0Fu
#define ISM_REG_CTRL1_XL 0x10u
#define ISM_REG_CTRL2_G 0x11u
#define ISM_REG_CTRL3_C 0x12u
#define ISM_REG_CTRL4_C 0x13u
#define ISM_REG_CTRL9_XL 0x18u
#define ISM_REG_CTRL10_C 0x19u
#define ISM_REG_FIFO_STATUS1 0x3Au
#define ISM_REG_FIFO_STATUS2 0x3Bu
#define ISM_REG_INTERNAL_FREQ_FINE 0x63u
#define ISM_REG_FIFO_DATA_OUT_TAG 0x78u

#define ISM_WHO_AM_I_VALUE 0x6Bu /* "fixed at 6Bh", DS13012 section 9.11, p.48 */
#define ISM_TURN_ON_MS 35u       /* Ton, max, DS13012 Table 3 (electrical characteristics), p.13, 35 ms */
#define ISM_GYRO_STARTUP_MS 70u  /* gyro start-up max (AN5398 p.93 note 2, GYRO_SETTLING): samples before this are not trustworthy */
#define ISM_SPI_READ 0x80u       /* bit 0 of the command (sent first, MSb first) = 1 for a read, DS13012 5.1.2, p.21 */

/* Bits. CTRL3_C p.51, CTRL4_C p.52, CTRL9_XL p.57, CTRL10_C p.58, COUNTER_BDR_REG1 p.46, INT1_CTRL p.47, FIFO_CTRL2 p.43, FIFO_STATUS2 p.70. */
#define ISM_CTRL3_C_SW_RESET 0x01u
#define ISM_CTRL3_C_IF_INC 0x04u
#define ISM_CTRL3_C_BDU 0x40u
#define ISM_CTRL4_C_I2C_DISABLE 0x04u
#define ISM_CTRL9_XL_DEVICE_CONF 0x02u
#define ISM_CTRL10_C_TIMESTAMP_EN 0x20u
#define ISM_COUNTER_BDR_DATAREADY_PULSED 0x80u
#define ISM_INT1_DRDY_XL 0x01u
#define ISM_FIFO_CTRL2_ODRCHG_EN 0x10u
#define ISM_FIFO_STATUS2_OVR_IA 0x40u
#define ISM_FIFO_STATUS2_OVR_LATCHED 0x08u

#define ISM_FIFO_WORD 7u
#define ISM_BURST_WORDS 8u /* words per SPI transfer: 56 bytes. A multiple-word read wraps from 7Eh back to 78h (AN5398 4.7.1, p.29; the tests assume it) */

/* The only ODR / batch rate this driver sets: 833 Hz = ODR code 0111 = coefficient 8 (DS13012 Table 43, p.49; coefficient table 9.52, p.78). */
#define ISM_ODR_833_CODE 0x7u
#define ISM_ODR_833_COEFF 8u

struct imu_bus {
	void *ctx;
	/* One chip-select cycle: command byte (0x80 | reg), then n bytes clocked in. Register address auto-increments (CTRL3_C IF_INC, default 1). 0 = ok. */
	int (*read)(void *ctx, uint8_t reg, uint8_t *buf, size_t n);
	int (*write)(void *ctx, uint8_t reg, uint8_t value); /* command byte (reg, bit 7 = 0) then one data byte. 0 = ok. */
	void (*delay_ms)(void *ctx, uint32_t ms);
	/* Optional (NULL = items carry no read time): the producer clock now, microseconds. imu_poll reads it once, before its first bus access. */
	uint32_t (*now_us)(void *ctx);
};

struct imu_config {
	uint8_t accel_fs_g;   /* 2, 4, 8 or 16 */
	uint16_t gyro_fs_dps; /* 125, 250, 500, 1000 or 2000. 4000 is refused: it exceeds the CAN schema's +-3276.7 deg/s (TCAN-50) */
	uint8_t ts_decimation; /* a timestamp word every 1, 8 or 32 batch events (FIFO_CTRL4 DEC_TS_BATCH) */
};
/* Defaults: +-16 g (0.488 mg/LSB fits the schema's 0.001 g scale, schema doc 4), +-2000 dps (the schema's stated upper bound), timestamp every 8 events.
 * The owner has not decided the ranges [unverified decision]; they are parameters. */
void imu_config_default(struct imu_config *c);
bool imu_config_ok(const struct imu_config *c);

enum imu_result {
	IMU_OK = 0,
	IMU_ERR_BUS = -1,      /* a transfer failed */
	IMU_ERR_IDENTITY = -2, /* WHO_AM_I was not 0x6B: nothing was configured */
	IMU_ERR_CONFIG = -3,   /* a register did not read back as written */
	IMU_ERR_PARAM = -4,
	IMU_ERR_STATE = -5,    /* poll before a successful init */
};

/* What the reader hands on, one per decoded FIFO word of interest. */
struct imu_item {
	uint8_t kind; /* enum gi_st_kind: GI_ST_ACCEL, GI_ST_GYRO, GI_ST_TIMESTAMP or GI_ST_CFG_CHANGE */
	bool timed;
	int16_t v[3];
	int64_t mticks; /* gi_st_item.mticks: 1/1000 sensor tick since the first timestamp word */
	uint32_t lost;  /* words missing since the previous timestamp word, on a TIMESTAMP item */
	uint8_t flags;  /* IMU_ITEM_AFTER_OVERFLOW: the FIFO overflowed just before this item and the counting restarted */
	uint32_t read_us; /* producer clock at the start of the poll that read this item (valid with IMU_ITEM_READ_US_VALID) */
};
#define IMU_ITEM_AFTER_OVERFLOW 0x01u
#define IMU_ITEM_READ_US_VALID 0x02u

struct imu {
	struct imu_bus bus;
	struct imu_config cfg;
	struct gi_st_fifo fifo;
	bool ready;
	int8_t freq_fine; /* INTERNAL_FREQ_FINE (63h), signed: pass to gi_st_mticks_to_us */
	bool overflow_pending;
	/* counters, free-running, for the 0x5E1 / health record */
	uint32_t fifo_overflow; /* FIFO overrun seen (words were overwritten) */
	uint32_t bus_errors;
	uint32_t parity_errors; /* tag byte failed its parity check: word dropped */
	uint32_t other_words;   /* words of another kind (temperature, hub...), ignored */
	uint32_t words_read;
	uint32_t items_dropped; /* the output ring was full: the SD side stalled */
	uint32_t poll_us;       /* producer clock at the start of the poll in progress */
	bool poll_us_valid;
	uint32_t pending_after_poll; /* DIFF_FIFO left unread at the end of the last poll (the reader is behind if this keeps growing) */
};

/* Start-up (blocking: about 40 ms). Order: wait Ton, WHO_AM_I, soft reset, then the datasheet's SPI procedure (I2C_disable, DEVICE_CONF), then the
 * FIFO, timestamp and INT1 setup, then the ODRs last, FIFO mode last of all. Every written register is read back. */
enum imu_result imu_init(struct imu *m, const struct imu_bus *bus, const struct imu_config *cfg);
/* Reads what the FIFO holds (at most max_words, in bursts) and pushes the decoded items to out. Never blocks on out: a full ring counts items_dropped. */
enum imu_result imu_poll(struct imu *m, struct spsc_ring *out, uint32_t max_words);
/* The register values init writes, for the tests and the report. */
uint8_t imu_ctrl1_xl_value(const struct imu_config *c);
uint8_t imu_ctrl2_g_value(const struct imu_config *c);
/* Even number of 1 bits in the tag byte (parity bit included) = reliable (AN5398 9.2.9, p.90). */
bool imu_tag_parity_ok(uint8_t tag);

#endif /* IMU_ISM330_H */

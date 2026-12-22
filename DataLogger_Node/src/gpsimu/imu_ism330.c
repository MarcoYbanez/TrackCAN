#include "imu_ism330.h"

#include <string.h>

void imu_config_default(struct imu_config *c)
{
	c->accel_fs_g = 16;
	c->gyro_fs_dps = 2000;
	c->ts_decimation = 8;
}

bool imu_config_ok(const struct imu_config *c)
{
	bool a = c->accel_fs_g == 2 || c->accel_fs_g == 4 || c->accel_fs_g == 8 || c->accel_fs_g == 16;
	bool g = c->gyro_fs_dps == 125 || c->gyro_fs_dps == 250 || c->gyro_fs_dps == 500 || c->gyro_fs_dps == 1000 || c->gyro_fs_dps == 2000;
	bool t = c->ts_decimation == 1 || c->ts_decimation == 8 || c->ts_decimation == 32;

	return a && g && t;
}

/* CTRL1_XL (10h): ODR_XL[3:0] in bits 7..4, FS[1:0]_XL in bits 3..2, LPF2_XL_EN bit 1 (0), bit 0 must be 0 (DS13012 p.48). FS encoding is NOT in order of range:
 * 00 = +-2 g, 01 = +-16 g, 10 = +-4 g, 11 = +-8 g. */
uint8_t imu_ctrl1_xl_value(const struct imu_config *c)
{
	uint8_t fs = c->accel_fs_g == 2 ? 0u : c->accel_fs_g == 16 ? 1u : c->accel_fs_g == 4 ? 2u : 3u;

	return (uint8_t)((ISM_ODR_833_CODE << 4) | (fs << 2));
}

/* CTRL2_G (11h): ODR_G[3:0] bits 7..4, FS[1:0]_G bits 3..2 (00 250, 01 500, 10 1000, 11 2000 dps), FS_125 bit 1, FS_4000 bit 0 (p.50). */
uint8_t imu_ctrl2_g_value(const struct imu_config *c)
{
	uint8_t v = (uint8_t)(ISM_ODR_833_CODE << 4);

	switch (c->gyro_fs_dps) {
	case 125: v |= 0x02u; break;
	case 250: break;
	case 500: v |= 0x04u; break;
	case 1000: v |= 0x08u; break;
	default: v |= 0x0Cu; break; /* 2000 */
	}
	return v;
}

bool imu_tag_parity_ok(uint8_t tag)
{
	tag ^= (uint8_t)(tag >> 4);
	tag ^= (uint8_t)(tag >> 2);
	tag ^= (uint8_t)(tag >> 1);
	return (tag & 1u) == 0u;
}

static int wr(struct imu *m, uint8_t reg, uint8_t v)
{
	if (m->bus.write(m->bus.ctx, reg, v) != 0) {
		m->bus_errors++;
		return IMU_ERR_BUS;
	}
	return IMU_OK;
}

static int rd(struct imu *m, uint8_t reg, uint8_t *buf, size_t n)
{
	if (m->bus.read(m->bus.ctx, reg, buf, n) != 0) {
		m->bus_errors++;
		return IMU_ERR_BUS;
	}
	return IMU_OK;
}

#define TRY(x)                      \
	do {                            \
		int r_ = (x);               \
		if (r_ != IMU_OK) {         \
			return (enum imu_result)r_; \
		}                           \
	} while (0)

static enum imu_result write_verified(struct imu *m, uint8_t reg, uint8_t v)
{
	uint8_t back;

	TRY(wr(m, reg, v));
	TRY(rd(m, reg, &back, 1));
	if (back != v) {
		return IMU_ERR_CONFIG;
	}
	return IMU_OK;
}

enum imu_result imu_init(struct imu *m, const struct imu_bus *bus, const struct imu_config *cfg)
{
	struct gi_st_cfg sc;
	uint8_t b, ts_bits;
	unsigned i;

	if (!imu_config_ok(cfg) || bus->read == NULL || bus->write == NULL || bus->delay_ms == NULL) {
		return IMU_ERR_PARAM;
	}
	memset(m, 0, sizeof(*m));
	m->bus = *bus;
	m->cfg = *cfg;
	ts_bits = cfg->ts_decimation == 1 ? 1u : cfg->ts_decimation == 8 ? 2u : 3u; /* DEC_TS_BATCH: 01 = 1, 10 = 8, 11 = 32 (p.45) */

	m->bus.delay_ms(m->bus.ctx, ISM_TURN_ON_MS);
	TRY(rd(m, ISM_REG_WHO_AM_I, &b, 1));
	if (b != ISM_WHO_AM_I_VALUE) {
		return IMU_ERR_IDENTITY;
	}

	/* A soft reset first: it also clears DEVICE_CONF and I2C_disable, so it must come BEFORE the SPI procedure. A warm MCU restart finds the chip still
	 * running with the old configuration and FIFO. SW_RESET clears itself (p.51); its duration is not stated in the text read [unverified], so poll. */
	TRY(wr(m, ISM_REG_CTRL3_C, ISM_CTRL3_C_SW_RESET));
	for (i = 0; i < 20u; i++) {
		m->bus.delay_ms(m->bus.ctx, 1u);
		TRY(rd(m, ISM_REG_CTRL3_C, &b, 1));
		if ((b & ISM_CTRL3_C_SW_RESET) == 0u) {
			break;
		}
	}
	if (i == 20u) {
		return IMU_ERR_CONFIG;
	}

	/* DS13012 p.37: SPI interface = I2C_disable = 1 in CTRL4_C and DEVICE_CONF = 1 in CTRL9_XL. CTRL9_XL keeps its other bits (reset value E0h). */
	TRY(write_verified(m, ISM_REG_CTRL4_C, ISM_CTRL4_C_I2C_DISABLE));
	TRY(rd(m, ISM_REG_CTRL9_XL, &b, 1));
	TRY(write_verified(m, ISM_REG_CTRL9_XL, (uint8_t)(b | ISM_CTRL9_XL_DEVICE_CONF)));
	/* BDU on, address auto-increment on (needed for the multi-byte reads). Interrupt pins stay push-pull, active high (PP_OD = H_LACTIVE = 0). */
	TRY(write_verified(m, ISM_REG_CTRL3_C, (uint8_t)(ISM_CTRL3_C_BDU | ISM_CTRL3_C_IF_INC)));

	TRY(write_verified(m, ISM_REG_FIFO_CTRL4, 0x00u)); /* bypass: empties the FIFO (AN5398 9.7.1) */
	TRY(write_verified(m, ISM_REG_FIFO_CTRL1, 0x00u));
	TRY(write_verified(m, ISM_REG_FIFO_CTRL2, ISM_FIFO_CTRL2_ODRCHG_EN)); /* a CFG_Change word if the ODR or batch rate ever changes */
	TRY(write_verified(m, ISM_REG_FIFO_CTRL3, (uint8_t)((ISM_ODR_833_CODE << 4) | ISM_ODR_833_CODE))); /* BDR_GY | BDR_XL = 833 Hz (p.44) */
	TRY(write_verified(m, ISM_REG_CTRL10_C, ISM_CTRL10_C_TIMESTAMP_EN));
	TRY(write_verified(m, ISM_REG_COUNTER_BDR_REG1, ISM_COUNTER_BDR_DATAREADY_PULSED)); /* the default, latched, would give no edge per sample */
	TRY(write_verified(m, ISM_REG_INT1_CTRL, ISM_INT1_DRDY_XL));
	TRY(rd(m, ISM_REG_INTERNAL_FREQ_FINE, &b, 1));
	m->freq_fine = (int8_t)b;

	TRY(write_verified(m, ISM_REG_CTRL1_XL, imu_ctrl1_xl_value(cfg)));
	TRY(write_verified(m, ISM_REG_CTRL2_G, imu_ctrl2_g_value(cfg)));
	TRY(write_verified(m, ISM_REG_FIFO_CTRL4, (uint8_t)((ts_bits << 6) | 0x06u))); /* continuous mode last: the FIFO starts filling now */

	memset(&sc, 0, sizeof(sc));
	sc.period_xl_mticks = sc.period_g_mticks = gi_st_period_mticks(ISM_ODR_833_COEFF);
	gi_st_fifo_init(&m->fifo, &sc);
	m->ready = true;
	return IMU_OK;
}

static void push_item(struct imu *m, struct spsc_ring *out, const struct gi_st_item *it)
{
	struct imu_item o;

	memset(&o, 0, sizeof(o));
	o.kind = (uint8_t)it->kind;
	o.timed = it->timed;
	memcpy(o.v, it->v, sizeof(o.v));
	o.mticks = it->mticks;
	o.lost = it->lost;
	if (m->poll_us_valid) {
		o.flags |= IMU_ITEM_READ_US_VALID;
		o.read_us = m->poll_us;
	}
	if (m->overflow_pending) {
		o.flags |= IMU_ITEM_AFTER_OVERFLOW;
		m->overflow_pending = false;
	}
	if (!spsc_push(out, &o)) {
		m->items_dropped++;
	}
}

enum imu_result imu_poll(struct imu *m, struct spsc_ring *out, uint32_t max_words)
{
	uint8_t st[2];
	uint8_t buf[ISM_BURST_WORDS * ISM_FIFO_WORD];
	uint32_t diff, left;

	if (!m->ready) {
		return IMU_ERR_STATE;
	}
	m->poll_us_valid = m->bus.now_us != NULL;
	m->poll_us = m->poll_us_valid ? m->bus.now_us(m->bus.ctx) : 0u;
	if (rd(m, ISM_REG_FIFO_STATUS1, st, 2) != IMU_OK) {
		return IMU_ERR_BUS;
	}
	diff = (uint32_t)st[0] | ((uint32_t)(st[1] & 0x03u) << 8);
	if ((st[1] & (ISM_FIFO_STATUS2_OVR_IA | ISM_FIFO_STATUS2_OVR_LATCHED)) != 0u) {
		m->fifo_overflow++;
		gi_st_fifo_reset(&m->fifo); /* words were overwritten: the counting since the last timestamp word is wrong */
		m->overflow_pending = true;
	}
	left = diff < max_words ? diff : max_words;
	m->pending_after_poll = diff - left;
	while (left > 0u) {
		uint32_t n = left < ISM_BURST_WORDS ? left : ISM_BURST_WORDS;

		if (rd(m, ISM_REG_FIFO_DATA_OUT_TAG, buf, (size_t)n * ISM_FIFO_WORD) != IMU_OK) {
			gi_st_fifo_reset(&m->fifo); /* some words of this burst may be gone */
			m->overflow_pending = true;
			return IMU_ERR_BUS;
		}
		for (uint32_t w = 0; w < n; w++) {
			const uint8_t *p = &buf[w * ISM_FIFO_WORD];
			struct gi_st_item it;

			m->words_read++;
			if (!imu_tag_parity_ok(p[0])) {
				m->parity_errors++; /* not decoded: the next timestamp word shows the gap as lost words */
				continue;
			}
			if (gi_st_fifo_word(&m->fifo, p, &it) == GI_ST_NONE) {
				m->other_words++;
				continue;
			}
			push_item(m, out, &it);
		}
		left -= n;
	}
	return IMU_OK;
}

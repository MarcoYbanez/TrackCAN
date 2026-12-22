/*******************************************************
 * @file test_imu_ism330.c
 * @brief Host tests for the ISM330DHCX driver logic (TCAN-49) against a simulated chip.
 *
 * Expected register values and FIFO words are worked out by hand from DS13012 Rev 7 (register tables p.39-41, bit tables in section 9, FIFO tag
 * table 159) and AN5398 Rev 4 (timestamp word, tag parity). The simulated chip only models what the driver touches. NOTHING HERE WAS RUN ON A CHIP.
 *******************************************************/
#include <stdio.h>
#include <string.h>

#include "imu_ism330.h"

static int l_checks, l_failures;

#define CHECK(cond)                                                          \
	do {                                                                     \
		l_checks++;                                                          \
		if (!(cond)) {                                                       \
			l_failures++;                                                    \
			printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);           \
		}                                                                    \
	} while (0)

#define FIFO_MAX 600

struct sim {
	uint8_t reg[128];
	uint8_t who;
	/* write log */
	int nwr;
	uint8_t wr_reg[64], wr_val[64];
	/* read log (FIFO data reads only) */
	int nfifo_reads;
	size_t fifo_read_len[16];
	/* FIFO */
	uint8_t fifo[FIFO_MAX][7];
	int head, tail;
	uint8_t overflow_bits; /* OR-ed into FIFO_STATUS2 */
	/* fault injection */
	int fail_read_at, fail_write_at; /* 1-based call number, 0 = never */
	int nread_calls, nwrite_calls;
	uint8_t ignore_write_reg; /* writes to this register have no effect (0xFF = none) */
	int delay_total_ms;
	int reset_polls;
};

static void sim_defaults(struct sim *s)
{
	uint8_t trim = s->reg[ISM_REG_INTERNAL_FREQ_FINE]; /* a factory trim: a soft reset does not change it */

	memset(s->reg, 0, sizeof(s->reg));
	s->reg[ISM_REG_CTRL3_C] = 0x04; /* reset values: DS13012 Table 19 */
	s->reg[ISM_REG_CTRL9_XL] = 0xE0;
	s->reg[ISM_REG_INTERNAL_FREQ_FINE] = trim;
}

static void sim_init(struct sim *s)
{
	memset(s, 0, sizeof(*s));
	s->who = 0x6B;
	s->ignore_write_reg = 0xFF;
	sim_defaults(s);
}

static int sim_read(void *ctx, uint8_t reg, uint8_t *buf, size_t n)
{
	struct sim *s = ctx;

	s->nread_calls++;
	if (s->fail_read_at != 0 && s->nread_calls == s->fail_read_at) {
		return -5;
	}
	if (reg == ISM_REG_FIFO_DATA_OUT_TAG) {
		if (s->nfifo_reads < 16) {
			s->fifo_read_len[s->nfifo_reads] = n;
		}
		s->nfifo_reads++;
		for (size_t i = 0; i < n; i++) {
			uint8_t addr = (uint8_t)(0x78 + (i % 7)); /* wraps 7E -> 78 (AN5398 4.7.1) */
			int word = s->tail;

			if (addr == 0x78 && i > 0 && s->tail != s->head) {
				s->tail++;
				word = s->tail;
			}
			if (s->tail == s->head) {
				buf[i] = 0;
			} else {
				buf[i] = s->fifo[word % FIFO_MAX][addr - 0x78];
			}
			if (addr == 0x7E && i == n - 1 && s->tail != s->head) {
				s->tail++;
			}
		}
		return 0;
	}
	for (size_t i = 0; i < n; i++) {
		uint8_t a = (uint8_t)(reg + i);

		if (a == ISM_REG_WHO_AM_I) {
			buf[i] = s->who;
		} else if (a == ISM_REG_FIFO_STATUS1) {
			buf[i] = (uint8_t)((s->head - s->tail) & 0xFF);
		} else if (a == ISM_REG_FIFO_STATUS2) {
			buf[i] = (uint8_t)((((s->head - s->tail) >> 8) & 0x03) | s->overflow_bits);
		} else {
			buf[i] = s->reg[a];
		}
	}
	return 0;
}

static int sim_write(void *ctx, uint8_t reg, uint8_t v)
{
	struct sim *s = ctx;

	s->nwrite_calls++;
	if (s->fail_write_at != 0 && s->nwrite_calls == s->fail_write_at) {
		return -5;
	}
	if (s->nwr < 64) {
		s->wr_reg[s->nwr] = reg;
		s->wr_val[s->nwr] = v;
	}
	s->nwr++;
	if (reg == s->ignore_write_reg) {
		return 0;
	}
	if (reg == ISM_REG_CTRL3_C && (v & ISM_CTRL3_C_SW_RESET) != 0) {
		sim_defaults(s); /* a soft reset restores every register, DEVICE_CONF and I2C_disable included */
		return 0;
	}
	s->reg[reg] = v;
	return 0;
}

static void sim_delay(void *ctx, uint32_t ms)
{
	struct sim *s = ctx;

	s->delay_total_ms += (int)ms;
}

static struct imu_bus bus_of(struct sim *s)
{
	struct imu_bus b = { s, sim_read, sim_write, sim_delay, NULL };

	return b;
}

/* index of the first write to reg, -1 if none; last write value */
static int first_wr(const struct sim *s, uint8_t reg)
{
	for (int i = 0; i < s->nwr && i < 64; i++) {
		if (s->wr_reg[i] == reg) {
			return i;
		}
	}
	return -1;
}

static int last_wr(const struct sim *s, uint8_t reg)
{
	int r = -1;

	for (int i = 0; i < s->nwr && i < 64; i++) {
		if (s->wr_reg[i] == reg) {
			r = i;
		}
	}
	return r;
}

static void test_init_sequence(void)
{
	struct sim s;
	struct imu m;
	struct imu_bus bus;
	struct imu_config c;

	sim_init(&s);
	bus = bus_of(&s);
	imu_config_default(&c);
	s.reg[ISM_REG_INTERNAL_FREQ_FINE] = 0xF6; /* -10 */
	CHECK(imu_init(&m, &bus, &c) == IMU_OK && m.ready && m.freq_fine == -10);
	CHECK(s.delay_total_ms >= 35); /* Ton, DS13012 p.13 */
	/* the final register contents, hand-worked from the bit tables */
	CHECK(s.reg[ISM_REG_CTRL4_C] == 0x04);      /* I2C_disable (bit 2) */
	CHECK(s.reg[ISM_REG_CTRL9_XL] == 0xE2);     /* reset value E0h with DEVICE_CONF (bit 1) */
	CHECK(s.reg[ISM_REG_CTRL3_C] == 0x44);      /* BDU (bit 6) | IF_INC (bit 2); SW_RESET and the pin bits 0 */
	CHECK(s.reg[ISM_REG_CTRL1_XL] == 0x74);     /* ODR 0111 (833 Hz) << 4, FS 01 (+-16 g) << 2 */
	CHECK(s.reg[ISM_REG_CTRL2_G] == 0x7C);      /* ODR 0111 << 4, FS[1:0] 11 (2000 dps) << 2, FS_125 = FS_4000 = 0 */
	CHECK(s.reg[ISM_REG_FIFO_CTRL3] == 0x77);   /* BDR_GY 0111 << 4 | BDR_XL 0111 */
	CHECK(s.reg[ISM_REG_FIFO_CTRL4] == 0x86);   /* DEC_TS_BATCH 10 (every 8) << 6 | FIFO_MODE 110 (continuous) */
	CHECK(s.reg[ISM_REG_FIFO_CTRL2] == 0x10);   /* ODRCHG_EN (bit 4) */
	CHECK(s.reg[ISM_REG_FIFO_CTRL1] == 0x00);
	CHECK(s.reg[ISM_REG_CTRL10_C] == 0x20);     /* TIMESTAMP_EN (bit 5) */
	CHECK(s.reg[ISM_REG_COUNTER_BDR_REG1] == 0x80); /* dataready_pulsed (bit 7) */
	CHECK(s.reg[ISM_REG_INT1_CTRL] == 0x01);    /* INT1_DRDY_XL (bit 0) */
	/* order: soft reset first, then the SPI procedure, FIFO and INT1 setup, the ODRs after them, FIFO mode last */
	CHECK(s.wr_reg[0] == ISM_REG_CTRL3_C && s.wr_val[0] == 0x01);
	CHECK(first_wr(&s, ISM_REG_CTRL4_C) > 0 && first_wr(&s, ISM_REG_CTRL9_XL) > 0);
	CHECK(first_wr(&s, ISM_REG_CTRL4_C) < first_wr(&s, ISM_REG_FIFO_CTRL3) && first_wr(&s, ISM_REG_CTRL9_XL) < first_wr(&s, ISM_REG_FIFO_CTRL3));
	CHECK(first_wr(&s, ISM_REG_FIFO_CTRL3) < first_wr(&s, ISM_REG_CTRL1_XL) && first_wr(&s, ISM_REG_INT1_CTRL) < first_wr(&s, ISM_REG_CTRL1_XL));
	CHECK(first_wr(&s, ISM_REG_CTRL10_C) < first_wr(&s, ISM_REG_CTRL1_XL));
	CHECK(first_wr(&s, ISM_REG_CTRL1_XL) < last_wr(&s, ISM_REG_FIFO_CTRL4) && first_wr(&s, ISM_REG_CTRL2_G) < last_wr(&s, ISM_REG_FIFO_CTRL4));
	CHECK(first_wr(&s, ISM_REG_FIFO_CTRL4) == first_wr(&s, ISM_REG_FIFO_CTRL4) && s.wr_val[first_wr(&s, ISM_REG_FIFO_CTRL4)] == 0x00); /* bypass first: empties the FIFO */
	CHECK(last_wr(&s, ISM_REG_FIFO_CTRL4) == s.nwr - 1);
	CHECK(m.fifo.cfg.period_xl_mticks == 47998 && m.fifo.cfg.period_g_mticks == 47998); /* hand: 8 x 40000 x 1000 / 6667 = 47997.6 */

	/* other ranges: FS_XL is 00 2g, 01 16g, 10 4g, 11 8g (not in order) */
	imu_config_default(&c);
	c.accel_fs_g = 2;
	CHECK(imu_ctrl1_xl_value(&c) == 0x70);
	c.accel_fs_g = 4;
	CHECK(imu_ctrl1_xl_value(&c) == 0x78);
	c.accel_fs_g = 8;
	CHECK(imu_ctrl1_xl_value(&c) == 0x7C);
	c.accel_fs_g = 16;
	CHECK(imu_ctrl1_xl_value(&c) == 0x74);
	c.gyro_fs_dps = 125;
	CHECK(imu_ctrl2_g_value(&c) == 0x72); /* FS_125 = bit 1 */
	c.gyro_fs_dps = 250;
	CHECK(imu_ctrl2_g_value(&c) == 0x70);
	c.gyro_fs_dps = 500;
	CHECK(imu_ctrl2_g_value(&c) == 0x74);
	c.gyro_fs_dps = 1000;
	CHECK(imu_ctrl2_g_value(&c) == 0x78);
	c.gyro_fs_dps = 2000;
	CHECK(imu_ctrl2_g_value(&c) == 0x7C);
	/* timestamp decimation 1 and 32 */
	sim_init(&s);
	imu_config_default(&c);
	c.ts_decimation = 1;
	CHECK(imu_init(&m, &bus, &c) == IMU_OK && s.reg[ISM_REG_FIFO_CTRL4] == 0x46);
	sim_init(&s);
	c.ts_decimation = 32;
	CHECK(imu_init(&m, &bus, &c) == IMU_OK && s.reg[ISM_REG_FIFO_CTRL4] == 0xC6);
	/* refused configurations: 4000 dps exceeds the CAN schema, 3 g does not exist */
	sim_init(&s);
	imu_config_default(&c);
	c.gyro_fs_dps = 4000;
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_PARAM && s.nwr == 0 && !imu_config_ok(&c));
	imu_config_default(&c);
	c.accel_fs_g = 3;
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_PARAM);
	imu_config_default(&c);
	c.ts_decimation = 5;
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_PARAM);
}

static void test_init_faults(void)
{
	struct sim s;
	struct imu m;
	struct imu_bus bus;
	struct imu_config c;

	imu_config_default(&c);
	/* wrong identity: nothing is written, the driver is not ready */
	sim_init(&s);
	bus = bus_of(&s);
	s.who = 0x6A; /* hand: a different ST part, e.g. an LSM6DSO answers 6Ah */
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_IDENTITY && s.nwr == 0 && !m.ready);
	s.who = 0x00;
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_IDENTITY && s.nwr == 0);
	s.who = 0xFF; /* a floating MISO reads all ones */
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_IDENTITY && s.nwr == 0);
	s.who = 0x6B;
	CHECK(imu_init(&m, &bus, &c) == IMU_OK);
	/* a bus error on the first read, and on a later write */
	sim_init(&s);
	s.fail_read_at = 1;
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_BUS && m.bus_errors == 1 && !m.ready && s.nwr == 0);
	sim_init(&s);
	s.fail_write_at = 3;
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_BUS && !m.ready);
	/* a write the chip ignores is caught by the read-back */
	sim_init(&s);
	s.ignore_write_reg = ISM_REG_CTRL2_G;
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_CONFIG && !m.ready);
	sim_init(&s);
	s.ignore_write_reg = ISM_REG_CTRL9_XL; /* DEVICE_CONF would not be set: SPI setup incomplete */
	CHECK(imu_init(&m, &bus, &c) == IMU_ERR_CONFIG);
	/* poll before a successful init */
	{
		struct spsc_ring r;
		struct imu_item store[4];

		CHECK(spsc_init(&r, store, sizeof(store[0]), 4));
		CHECK(imu_poll(&m, &r, 10) == IMU_ERR_STATE);
	}
}

/* A FIFO word with its tag and parity worked out by hand: parity bit makes the number of 1 bits in the tag byte even (AN5398 9.2.9). */
static void put_word(struct sim *s, uint8_t tag_byte, const uint8_t d[6])
{
	memcpy(&s->fifo[s->head % FIFO_MAX][0], &tag_byte, 1);
	memcpy(&s->fifo[s->head % FIFO_MAX][1], d, 6);
	s->head++;
}

#define TAG_XL 0x11u  /* hand: tag 0x02 << 3 = 0x10 (one bit set), TAG_CNT 0, parity 1 -> 0x11 */
#define TAG_G 0x09u   /* hand: 0x01 << 3 = 0x08, parity 1 */
#define TAG_TS 0x21u  /* hand: 0x04 << 3 = 0x20, parity 1 */
#define TAG_CFG 0x28u /* hand: 0x05 << 3 = 0x28 (two bits set), parity 0 */
#define TAG_XL_CNT1 0x12u /* hand: 0x10 | cnt 1 << 1 = 0x12 (two bits), parity 0 */

static void put_ts(struct sim *s, uint32_t raw)
{
	const uint8_t d[6] = { (uint8_t)raw, (uint8_t)(raw >> 8), (uint8_t)(raw >> 16), (uint8_t)(raw >> 24), 0x77, 0x77 };

	put_word(s, TAG_TS, d);
}

static void put_xyz(struct sim *s, uint8_t tag, int16_t x, int16_t y, int16_t z)
{
	const uint8_t d[6] = { (uint8_t)x, (uint8_t)((uint16_t)x >> 8), (uint8_t)y, (uint8_t)((uint16_t)y >> 8), (uint8_t)z, (uint8_t)((uint16_t)z >> 8) };

	put_word(s, tag, d);
}

static void test_fifo_read(void)
{
	struct sim s;
	struct imu m;
	struct imu_bus bus;
	struct imu_config c;
	struct spsc_ring r;
	struct imu_item store[64], it;

	imu_config_default(&c);
	sim_init(&s);
	bus = bus_of(&s);
	CHECK(spsc_init(&r, store, sizeof(store[0]), 64));
	CHECK(imu_init(&m, &bus, &c) == IMU_OK);

	CHECK(imu_tag_parity_ok(TAG_XL) && imu_tag_parity_ok(TAG_G) && imu_tag_parity_ok(TAG_TS) && imu_tag_parity_ok(TAG_CFG) && imu_tag_parity_ok(TAG_XL_CNT1));
	CHECK(!imu_tag_parity_ok(0x10) && !imu_tag_parity_ok(0x20) && !imu_tag_parity_ok(0x13) && imu_tag_parity_ok(0x00));

	/* empty FIFO */
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && spsc_count(&r) == 0 && m.words_read == 0);

	/* ts 1000 ticks, two accel and two gyro words, then ts 1096 */
	put_ts(&s, 1000);
	put_xyz(&s, TAG_XL, 1, -2, 0x4000);
	put_xyz(&s, TAG_G, -300, 400, -500);
	put_xyz(&s, TAG_XL_CNT1, 2, 3, 4);
	put_xyz(&s, TAG_G, 5, 6, 7);
	put_ts(&s, 1096);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && m.words_read == 6 && spsc_count(&r) == 6);
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_TIMESTAMP && it.timed && it.mticks == 1000000 && it.lost == 0);
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_ACCEL && it.timed && it.v[0] == 1 && it.v[1] == -2 && it.v[2] == 0x4000 && it.mticks == 1000000);
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_GYRO && it.v[0] == -300 && it.v[1] == 400 && it.v[2] == -500 && it.mticks == 1000000);
	/* hand: the second accel and gyro words are one period later: 1 000 000 + 47 998 mticks */
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_ACCEL && it.v[0] == 2 && it.mticks == 1047998);
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_GYRO && it.v[2] == 7 && it.mticks == 1047998);
	/* hand: 96 ticks elapsed = 96 000 mticks = 2.0001 periods of 47 998: two words expected per sensor, two seen, none lost */
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_TIMESTAMP && it.mticks == 1096000 && it.lost == 0);

	/* a lost pair: next timestamp 144 ticks later = 3 periods, only 2 pairs seen -> one accel and one gyro word missing */
	put_xyz(&s, TAG_XL, 10, 10, 10);
	put_xyz(&s, TAG_G, 20, 20, 20);
	put_xyz(&s, TAG_XL, 11, 11, 11);
	put_xyz(&s, TAG_G, 21, 21, 21);
	put_ts(&s, 1096 + 144);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && spsc_count(&r) == 5);
	for (int i = 0; i < 4; i++) {
		CHECK(spsc_pop(&r, &it));
	}
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_TIMESTAMP && it.lost == 2 && m.fifo.lost_xl == 1 && m.fifo.lost_g == 1);

	/* a word with a bad tag parity is dropped and counted, and the gap shows at the next timestamp word */
	put_xyz(&s, TAG_XL, 30, 30, 30);
	put_xyz(&s, 0x10, 31, 31, 31); /* parity wrong (one bit set) */
	put_xyz(&s, TAG_G, 40, 40, 40);
	put_xyz(&s, TAG_G, 41, 41, 41);
	put_ts(&s, 1240 + 96);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && m.parity_errors == 1 && spsc_count(&r) == 4);
	for (int i = 0; i < 3; i++) {
		CHECK(spsc_pop(&r, &it));
	}
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_TIMESTAMP && it.lost == 1);

	/* a word of another kind (temperature, tag 0x03: 0x18 = two bits, parity 0) is ignored and counted */
	put_xyz(&s, 0x18, 9, 9, 9);
	put_xyz(&s, 0x78, 9, 9, 9); /* tag 0x0F, an unlisted sensor, parity: 0x78 has four bits = even: fine */
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && m.other_words == 2 && spsc_count(&r) == 0);

	/* CFG_Change restarts the counting */
	put_word(&s, TAG_CFG, (const uint8_t[6]){ 0 });
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && spsc_pop(&r, &it) && it.kind == GI_ST_CFG_CHANGE && !m.fifo.have_ts);
}

static void test_fifo_limits(void)
{
	struct sim s;
	struct imu m;
	struct imu_bus bus;
	struct imu_config c;
	struct spsc_ring r;
	struct imu_item store[64], it;

	imu_config_default(&c);
	sim_init(&s);
	bus = bus_of(&s);
	CHECK(spsc_init(&r, store, sizeof(store[0]), 64));
	CHECK(imu_init(&m, &bus, &c) == IMU_OK);

	/* 11 words: read in two transfers of 8 and 3 words (56 and 21 bytes) */
	put_ts(&s, 100);
	for (int i = 0; i < 10; i++) {
		put_xyz(&s, TAG_XL, (int16_t)i, 0, 0);
	}
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && s.nfifo_reads == 2 && s.fifo_read_len[0] == 56 && s.fifo_read_len[1] == 21);
	CHECK(spsc_count(&r) == 11);
	for (int i = 0; i < 11; i++) {
		CHECK(spsc_pop(&r, &it));
	}
	CHECK(it.kind == GI_ST_ACCEL && it.v[0] == 9); /* the order and the wrap from 7Eh to 78h survived */

	/* max_words limits one poll; the rest is reported as still pending */
	s.nfifo_reads = 0;
	for (int i = 0; i < 20; i++) {
		put_xyz(&s, TAG_G, 1, 2, 3);
	}
	CHECK(imu_poll(&m, &r, 12) == IMU_OK && m.words_read == 11 + 12 && m.pending_after_poll == 8);
	CHECK(imu_poll(&m, &r, 12) == IMU_OK && m.pending_after_poll == 0);
	while (spsc_pop(&r, &it)) {
	}

	/* the 10-bit count: STATUS2 bits 1..0 are the top bits (hand: 0x01 << 8 | 0x2C = 300) */
	s.head = s.tail = 0;
	for (int i = 0; i < 300; i++) {
		put_xyz(&s, TAG_XL, (int16_t)i, 0, 0);
	}
	{
		uint8_t st[2];

		CHECK(sim_read(&s, ISM_REG_FIFO_STATUS1, st, 2) == 0 && st[0] == 0x2C && st[1] == 0x01);
	}
	CHECK(imu_poll(&m, &r, 1000) == IMU_OK && m.pending_after_poll == 0 && spsc_count(&r) == 64 && m.items_dropped == 300 - 64);

	/* overflow flag: counted, the decoder restarts, the first item after it is flagged and untimed until a timestamp word arrives */
	while (spsc_pop(&r, &it)) {
	}
	m.items_dropped = 0;
	put_xyz(&s, TAG_XL, 7, 7, 7);
	s.overflow_bits = 0x40; /* hand: FIFO_OVR_IA is bit 6 of FIFO_STATUS2 (DS13012 Table 111) */
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && m.fifo_overflow == 1);
	CHECK(spsc_pop(&r, &it) && it.kind == GI_ST_ACCEL && !it.timed && (it.flags & IMU_ITEM_AFTER_OVERFLOW) != 0);
	s.overflow_bits = 0x08; /* FIFO_OVR_LATCHED, bit 3: counts too */
	put_xyz(&s, TAG_XL, 8, 8, 8);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && m.fifo_overflow == 2);
	s.overflow_bits = 0;
	put_xyz(&s, TAG_XL, 9, 9, 9);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && m.fifo_overflow == 2);

	/* a stalled consumer: a ring of 2 fills, the reader still drains the chip and counts the drops, never blocks */
	{
		struct spsc_ring small;
		struct imu_item st2[2];

		while (spsc_pop(&r, &it)) {
		}
		CHECK(spsc_init(&small, st2, sizeof(st2[0]), 2));
		m.items_dropped = 0;
		for (int i = 0; i < 5; i++) {
			put_xyz(&s, TAG_G, (int16_t)i, 0, 0);
		}
		CHECK(imu_poll(&m, &small, 100) == IMU_OK && spsc_count(&small) == 2 && m.items_dropped == 3 && s.head == s.tail);
		CHECK(spsc_overflow(&small) == 3);
	}

	/* a failed FIFO read: error reported, counters up, decoder restarted (it had a timestamp base before) */
	put_ts(&s, 5000);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && m.fifo.have_ts);
	put_xyz(&s, TAG_XL, 1, 1, 1);
	s.fail_read_at = s.nread_calls + 2; /* status read ok, data read fails */
	CHECK(imu_poll(&m, &r, 100) == IMU_ERR_BUS && m.bus_errors >= 1 && !m.fifo.have_ts);
	s.fail_read_at = 0;
	CHECK(imu_poll(&m, &r, 100) == IMU_OK);
	/* a failed status read */
	s.fail_read_at = s.nread_calls + 1;
	CHECK(imu_poll(&m, &r, 100) == IMU_ERR_BUS);
}

static uint32_t l_now_us;
static uint32_t sim_now_us(void *ctx)
{
	(void)ctx;
	l_now_us += 1000u;
	return l_now_us;
}

/* TCAN-49 output side: every item carries the producer clock at the START of the poll that read it (one reading per poll, before the first bus access). */
static void test_read_time(void)
{
	struct sim s;
	struct imu m;
	struct imu_bus bus;
	struct imu_config c;
	struct spsc_ring r;
	struct imu_item store[16], it;

	imu_config_default(&c);
	sim_init(&s);
	bus = bus_of(&s);
	bus.now_us = sim_now_us;
	CHECK(spsc_init(&r, store, sizeof(store[0]), 16));
	CHECK(imu_init(&m, &bus, &c) == IMU_OK);
	l_now_us = 7000u;
	put_ts(&s, 1000);
	put_xyz(&s, TAG_XL, 1, 2, 3);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && spsc_count(&r) == 2); /* the first reading is 8000 */
	CHECK(spsc_pop(&r, &it) && (it.flags & IMU_ITEM_READ_US_VALID) != 0u && it.read_us == 8000u);
	CHECK(spsc_pop(&r, &it) && (it.flags & IMU_ITEM_READ_US_VALID) != 0u && it.read_us == 8000u);
	put_xyz(&s, TAG_G, 4, 5, 6);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && spsc_pop(&r, &it) && it.read_us == 9000u && (it.flags & IMU_ITEM_READ_US_VALID) != 0u);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && spsc_count(&r) == 0 && l_now_us == 10000u); /* an empty poll still reads the clock once */
	/* no clock on the bus: no read time, flag clear */
	bus.now_us = NULL;
	sim_init(&s);
	CHECK(imu_init(&m, &bus, &c) == IMU_OK);
	put_ts(&s, 1000);
	CHECK(imu_poll(&m, &r, 100) == IMU_OK && spsc_pop(&r, &it) && (it.flags & IMU_ITEM_READ_US_VALID) == 0u && it.read_us == 0u);
}

int main(void)
{
	test_read_time();
	test_init_sequence();
	test_init_faults();
	test_fifo_read();
	test_fifo_limits();
	printf("%d checks, %d failures\n", l_checks, l_failures);
	return l_failures == 0 ? 0 : 1;
}

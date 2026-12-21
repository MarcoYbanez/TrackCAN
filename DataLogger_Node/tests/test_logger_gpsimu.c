/*******************************************************
 * @file test_logger_gpsimu.c
 * @brief End to end, host side (TCAN-50): GPS/IMU frames are packed by the producer helpers, written as the SD logger
 * writes them (logger_format_frame), read back from the CSV text and decoded again; and the daily 1 Hz thinning is shown
 * to cut epochs apart, which the decoder reports as incomplete instead of merging.
 *******************************************************/

/*******************************************************
 * Includes
 *******************************************************/
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "logger_core.h"
#include "logger_segments.h"
#include "trackcan_gpsimu.h"

/*******************************************************
 * Macros
 *******************************************************/
#define CHECK(cond)                                                                                                    \
	do                                                                                                                 \
	{                                                                                                                  \
		l_checks++;                                                                                                    \
		if (!(cond))                                                                                                   \
		{                                                                                                              \
			l_failures++;                                                                                              \
			printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                                     \
		}                                                                                                              \
	} while (0)

/*******************************************************
 * Static Variables
 *******************************************************/
static int l_checks;
static int l_failures;

/*******************************************************
 * Static Function Definitions
 *******************************************************/
/* The offline reader: "t_ms,dir,id,dlc,data" back to a frame. */
static bool parse_line(const char *line, uint32_t *t_ms, tcan_frame_t *f)
{
	char dir[8];
	char hex[32];
	unsigned id, dlc;
	unsigned long t;

	if (sscanf(line, "%lu,%7[^,],%x,%u,%31s", &t, dir, &id, &dlc, hex) != 5 || dlc > 8 || strlen(hex) != dlc * 2u)
	{
		return false;
	}
	memset(f, 0, sizeof(*f));
	f->id = id;
	f->dlc = (uint8_t)dlc;
	for (unsigned i = 0; i < dlc; i++)
	{
		char b[3] = {hex[2 * i], hex[2 * i + 1], 0};

		f->data[i] = (uint8_t)strtoul(b, NULL, 16);
	}
	*t_ms = (uint32_t)t;
	return true;
}

static struct gi_gnss_epoch epoch(uint8_t seq)
{
	struct gi_gnss_epoch e;

	memset(&e, 0, sizeof(e));
	e.nav_seq = seq;
	e.pos_valid = e.alt_valid = e.speed_valid = e.course_valid = e.utc_valid = true;
	e.date_valid = e.time_of_day_valid = e.fully_resolved = true;
	e.lat_e7 = 471234567 + seq;
	e.lon_e7 = -1224194000;
	e.fix_type = 3;
	e.speed_kmh_x100 = (uint16_t)(1000 + seq);
	e.unix_sec = 1765000000u + seq;
	e.nav_time_us = 1000u * seq;
	return e;
}

static void test_csv_round_trip(void)
{
	struct gi_gnss_epoch e = epoch(9);
	struct gi_gnss_epoch out;
	struct gi_gnss_asm a;
	tcan_frame_t f[GI_GNSS_FRAMES];
	char line[LOGGER_LINE_MAX];

	gi_gnss_pack(&e, f);
	gi_gnss_asm_init(&a);
	for (int i = 0; i < 5; i++)
	{
		tcan_frame_t g;
		uint32_t t;

		CHECK(logger_format_frame(line, sizeof(line), 5000u + (uint32_t)i, LOGGER_DIR_TX, f[i].id, f[i].dlc, f[i].data) > 0);
		CHECK(parse_line(line, &t, &g) && t == 5000u + (uint32_t)i && g.id == f[i].id);
		(void)gi_gnss_asm_feed(&a, &g, &out);
	}
	CHECK(a.complete == 1 && out.lat_e7 == e.lat_e7 && out.speed_kmh_x100 == 1009 && out.unix_sec == e.unix_sec);
	/* the line is the frame in hex, ID in 3 digits: the first GNSS frame of this epoch */
	CHECK(logger_format_frame(line, sizeof(line), 5000, LOGGER_DIR_TX, f[0].id, 8, f[0].data) > 0);
	CHECK(strncmp(line, "5000,TX,510,8,", 14) == 0);
}

static void test_daily_thinning_cuts_epochs(void)
{
	seg_decim_t *d = calloc(1, sizeof(*d));
	struct gi_gnss_asm a;
	struct gi_gnss_epoch out;
	tcan_frame_t f[GI_GNSS_FRAMES];
	unsigned kept = 0;

	CHECK(d != NULL);
	seg_decim_init(d);
	gi_gnss_asm_init(&a);
	/* The GPS/IMU IDs are not in the daily table yet: they take the 1 Hz default. */
	CHECK(seg_daily_interval_ms(0x510) == SEG_DAILY_SLOW_MS && seg_daily_interval_ms(0x520) == SEG_DAILY_SLOW_MS);

	/* 10 Hz GNSS, the five frames 1 ms apart, but frame 2 (Motion) arrives 1 ms late in epoch 10: 1001 ms after epoch 0's. */
	for (uint8_t n = 0; n <= 11; n++)
	{
		struct gi_gnss_epoch e = epoch(n);

		gi_gnss_pack(&e, f);
		for (int i = 0; i < 5; i++)
		{
			uint32_t t = 100u * n + (uint32_t)i;

			if (i == 2 && n == 10)
			{
				t = 1001; /* 999 ms after epoch 0's Motion frame at 2 ms, so the daily rule drops it */
			}
			if (seg_decim_keep(d, true, f[i].id, t, seg_daily_interval_ms(f[i].id)))
			{
				kept++;
				(void)gi_gnss_asm_feed(&a, &f[i], &out);
			}
		}
	}
	/* Epoch 0 is kept whole (5 frames), epoch 10 loses its Motion frame (4 kept), epoch 11 keeps only Motion (1): never merged */
	CHECK(kept == 10);
	CHECK(a.complete == 1 && out.nav_seq == 0);
	CHECK(a.incomplete == 1); /* epoch 10 was abandoned when epoch 11's Motion frame arrived */
	free(d);
}

/*******************************************************
 * Public Function Definitions
 *******************************************************/
int main(void)
{
	test_csv_round_trip();
	test_daily_thinning_cuts_epochs();
	printf("%d checks, %d failures\n", l_checks, l_failures);
	return l_failures == 0 ? 0 : 1;
}

/*******************************************************
 * @file logger_segments.c
 * @brief The rules for the daily and manual logging modes. See logger_segments.h.
 *******************************************************/

/*******************************************************
 * Includes
 *******************************************************/
#include "logger_segments.h"

#include <stdio.h>
#include <string.h>

#include "trackcan.h" /* the identifiers come from the CAN contract (can/trackcan.dbc), so the table cannot drift from it */

/*******************************************************
 * Static Function Definitions
 *******************************************************/
static char family_letter(seg_family_t family)
{
	return family == SEG_MANUAL ? 'M' : 'D';
}

static char upper(char c)
{
	return (c >= 'a' && c <= 'z') ? (char)(c - 'a' + 'A') : c;
}

/*******************************************************
 * Public Function Definitions
 *******************************************************/
int seg_file_name(char *buf, size_t size, seg_family_t family, unsigned number)
{
	if (number < 1u || number > SEG_FILE_NUMBER_MAX || size < SEG_FILE_NAME_LEN)
	{
		return -1;
	}
	(void)snprintf(buf, size, "%c%07u.CSV", family_letter(family), number);
	return 0;
}

bool seg_parse_name(const char *name, seg_family_t family, unsigned *number)
{
	unsigned n = 0;

	if (strlen(name) != 12u || upper(name[0]) != family_letter(family) || name[8] != '.' || upper(name[9]) != 'C' || upper(name[10]) != 'S'
		|| upper(name[11]) != 'V')
	{
		return false;
	}
	for (size_t i = 1; i <= 7; i++)
	{
		if (name[i] < '0' || name[i] > '9')
		{
			return false;
		}
		n = n * 10u + (unsigned)(name[i] - '0');
	}
	if (n < 1u)
	{
		return false;
	}
	*number = n;
	return true;
}

void seg_ring_init(seg_ring_t *r)
{
	memset(r, 0, sizeof(*r));
}

void seg_ring_fold(seg_ring_t *r, unsigned number, uint32_t bytes)
{
	r->total_bytes += bytes;
	r->count++;
	if (r->lowest == 0u || number < r->lowest)
	{
		r->lowest = number;
		r->lowest_bytes = bytes;
	}
	if (number > r->highest)
	{
		r->highest = number;
	}
}

bool seg_ring_over(const seg_ring_t *r, uint64_t quota_bytes)
{
	return r->count > 1u && r->total_bytes > quota_bytes;
}

unsigned seg_ring_next_number(const seg_ring_t *r)
{
	return r->highest < SEG_FILE_NUMBER_MAX ? r->highest + 1u : 0u;
}

uint32_t seg_daily_interval_ms(uint32_t id)
{
	/* docs/logging-rates.md: 10 Hz daily for the fast channels that exist today. Add a channel here when its message exists. */
	if (id == TRACKCAN_DASH_ENGINE_FRAME_ID || id == TRACKCAN_DATA_LOGGER_OIL_PRESSURE_FRAME_ID)
	{
		return SEG_DAILY_FAST_MS;
	}
	return SEG_DAILY_SLOW_MS;
}

void seg_decim_init(seg_decim_t *d)
{
	memset(d, 0, sizeof(*d));
}

bool seg_decim_keep(seg_decim_t *d, bool tx, uint32_t id, uint32_t now_ms, uint32_t interval_ms)
{
	unsigned dir = tx ? 1u : 0u;
	unsigned i = (unsigned)(id & (SEG_ID_COUNT - 1u));
	uint8_t bit = (uint8_t)(1u << (i & 7u));

	if ((d->seen[dir][i >> 3] & bit) == 0u || (uint32_t)(now_ms - d->last_ms[dir][i]) >= interval_ms)
	{
		d->seen[dir][i >> 3] |= bit;
		d->last_ms[dir][i] = now_ms;
		return true;
	}
	return false;
}

void seg_button_init(seg_button_t *b, uint32_t debounce_ms, uint32_t stale_ms)
{
	memset(b, 0, sizeof(*b));
	b->debounce_ms = debounce_ms;
	b->stale_ms = stale_ms;
}

bool seg_button_frame(seg_button_t *b, bool pressed, uint32_t now_ms)
{
	bool toggle = false;

	b->last_frame_ms = now_ms;
	if (!b->seen)
	{
		/* The first frame: a button that is already down does not count as a press, it must be released first (a press is a rising edge). */
		b->seen = true;
		b->pressed = pressed;
		return false;
	}
	if (pressed && !b->pressed && (!b->toggled_once || (uint32_t)(now_ms - b->last_toggle_ms) >= b->debounce_ms))
	{
		toggle = true;
		b->toggled_once = true;
		b->last_toggle_ms = now_ms;
	}
	b->pressed = pressed;
	return toggle;
}

void seg_button_tick(seg_button_t *b, uint32_t now_ms)
{
	if (b->seen && (uint32_t)(now_ms - b->last_frame_ms) >= b->stale_ms)
	{
		b->seen = false; /* the next frame is a first frame again */
	}
}

void seg_mode_init(seg_mode_ctl_t *m, uint32_t manual_max_ms)
{
	m->mode = SEG_MODE_DAILY;
	m->manual_start_ms = 0;
	m->manual_max_ms = manual_max_ms;
}

void seg_mode_toggle(seg_mode_ctl_t *m, uint32_t now_ms)
{
	if (m->mode == SEG_MODE_DAILY)
	{
		m->mode = SEG_MODE_MANUAL;
		m->manual_start_ms = now_ms;
	}
	else
	{
		m->mode = SEG_MODE_DAILY;
	}
}

bool seg_mode_tick(seg_mode_ctl_t *m, uint32_t now_ms)
{
	if (m->mode == SEG_MODE_MANUAL && m->manual_max_ms != 0u && (uint32_t)(now_ms - m->manual_start_ms) >= m->manual_max_ms)
	{
		m->mode = SEG_MODE_DAILY;
		return true;
	}
	return false;
}

/*******************************************************
 * TCAN-51
 *******************************************************/
seg_group_t seg_group_of(uint32_t id)
{
	if (id == TRACKCAN_DATA_LOGGER_TIME_SYNC_FRAME_ID || id == TRACKCAN_DATA_LOGGER_TIME_SYNC_FOLLOW_UP_FRAME_ID)
		return SEG_GRP_SYNC;
	if (id >= TRACKCAN_DATA_LOGGER_GNSS_FIX_FRAME_ID && id <= TRACKCAN_DATA_LOGGER_GNSS_TIMING_FRAME_ID)
		return SEG_GRP_GNSS;
	if (id == TRACKCAN_DATA_LOGGER_IMU_ACCEL_FRAME_ID || id == TRACKCAN_DATA_LOGGER_IMU_GYRO_FRAME_ID)
		return SEG_GRP_IMU;
	return SEG_GRP_NONE;
}

unsigned seg_group_seq_byte(uint32_t id)
{
	/* the DBC: SyncSeq byte 0; NavSeq byte 6 except GnssMotion (0x512) byte 7; ImuSeq byte 6 (can/trackcan.dbc) */
	if (seg_group_of(id) == SEG_GRP_SYNC)
		return 0u;
	return id == TRACKCAN_DATA_LOGGER_GNSS_MOTION_FRAME_ID ? 7u : 6u;
}

uint32_t seg_group_interval_ms(seg_group_t g)
{
	switch (g)
	{
	case SEG_GRP_GNSS: return SEG_DAILY_SLOW_MS; /* the owner's table says 1 to 10 Hz: the low end, an owner question */
	case SEG_GRP_IMU: return SEG_DAILY_FAST_MS;	 /* 10 Hz (accelerometer, daily) */
	default: return 0u;							 /* a sync pair is 1 Hz already: keep every one */
	}
}

void seg_gdecim_init(seg_gdecim_t *d)
{
	memset(d, 0, sizeof(*d));
}

bool seg_daily_keep_frame(seg_decim_t *plain, seg_gdecim_t *groups, bool tx, uint32_t id, uint8_t dlc, const uint8_t data[8], uint32_t now_ms)
{
	seg_group_t grp = seg_group_of(id);
	seg_group_state_t *s;
	uint8_t seq;
	uint32_t interval;

	if (grp == SEG_GRP_NONE || dlc != 8u)
		return seg_decim_keep(plain, tx, id, now_ms, seg_daily_interval_ms(id));
	s = &groups->g[tx ? 1 : 0][grp];
	seq = data[seg_group_seq_byte(id)];
	if (s->have[0] && s->seq[0] == seq)
		return s->keep[0];
	if (s->have[1] && s->seq[1] == seq)
		return s->keep[1];
	/* the first frame of a new sequence number: decide for the whole epoch */
	interval = seg_group_interval_ms(grp);
	s->have[1] = s->have[0];
	s->seq[1] = s->seq[0];
	s->keep[1] = s->keep[0];
	s->have[0] = true;
	s->seq[0] = seq;
	s->keep[0] = !s->kept_once || (uint32_t)(now_ms - s->last_kept_ms) >= interval;
	if (s->keep[0])
	{
		s->kept_once = true;
		s->last_kept_ms = now_ms;
	}
	return s->keep[0];
}

uint32_t seg_daily_rec_interval_ms(unsigned type)
{
	switch (type)
	{
	case 0x01: return SEG_DAILY_SLOW_MS;  /* GNSS epoch, as the frame group */
	case 0x02: return SEG_REC_NEVER;	  /* raw IMU: high-resolution logs only */
	case 0x03: return SEG_DAILY_FAST_MS;  /* processed IMU sample, 10 Hz */
	default: return 0u;
	}
}

void seg_rec_decim_init(seg_rec_decim_t *d)
{
	memset(d, 0, sizeof(*d));
}

bool seg_rec_keep(seg_rec_decim_t *d, unsigned type, uint32_t now_ms)
{
	uint32_t interval = seg_daily_rec_interval_ms(type);

	if (interval == 0u)
		return true;
	if (interval == SEG_REC_NEVER || type >= 8u)
		return false;
	if ((d->seen & (1u << type)) == 0u || (uint32_t)(now_ms - d->last_ms[type]) >= interval)
	{
		d->seen |= (uint8_t)(1u << type);
		d->last_ms[type] = now_ms;
		return true;
	}
	return false;
}

/*******************************************************
 * @file dash1280.h
 * @brief Two hand-written 1280x480 dash layouts (TCAN-76). Both draw from the firmware's own
 * dash_snapshot_t and use the rules in dash_view.c, so either can drop into the M7 app. Pick ONE.
 *
 * Create once on an empty screen, then call update with every snapshot (and every 20 to 50 ms, so the
 * flashing states flash). Only what changed is invalidated.
 *******************************************************/
#ifndef DASH1280_H
#define DASH1280_H

#include "dash_shared.h"
#include "dash_view.h"
#include "lvgl.h"

/* Layout A: today's dash, re-proportioned. */
void dash1280_a_create(lv_obj_t *screen);
void dash1280_a_update(const dash_snapshot_t *s, bool link_ok, uint32_t now_ms);

/* Layout B: arc tach design. `night` dims to amber; no CAN signal drives it yet. */
void dash1280_b_create(lv_obj_t *screen, bool night);
void dash1280_b_update(const dash_snapshot_t *s, bool link_ok, uint32_t now_ms);

/* S2000-style iterations of B (TCAN-79): 'c' columns, 'd' bottom row, 'e' four big numbers. */
void dash1280_s2k_create(lv_obj_t *screen, char variant);
void dash1280_s2k_update(const dash_snapshot_t *s, bool link_ok, uint32_t now_ms);

#endif /* DASH1280_H */

/*******************************************************
 * @file dash1280.h
 * @brief The two 1280x480 dash layouts. Both draw from the firmware's own dash_snapshot_t and use the
 * rules in dash_view.c. The app calls dash1280_create() and dash1280_update(); which layout that is
 * is chosen when building: the S2000 style by default, the blue one with DASH1280_BLUE defined.
 *
 * Create once on an empty screen, then call update with every snapshot (and every 20 to 50 ms, so the
 * flashing states flash). Only what changed is invalidated.
 *******************************************************/
#ifndef DASH1280_H
#define DASH1280_H

#include "dash_shared.h"
#include "dash_view.h"
#include "lvgl.h"

/* S2000 style: arc tach, segment speed, fuel and boost bars (TCAN-79). */
void dash1280_s2k_create(lv_obj_t *screen);
void dash1280_s2k_update(const dash_snapshot_t *s, bool link_ok, uint32_t now_ms);

/* Blue: the 480x272 dash, re-proportioned (TCAN-76). */
void dash1280_blue_create(lv_obj_t *screen);
void dash1280_blue_update(const dash_snapshot_t *s, bool link_ok, uint32_t now_ms);

#ifdef DASH1280_BLUE
#define dash1280_create dash1280_blue_create
#define dash1280_update dash1280_blue_update
#else
#define dash1280_create dash1280_s2k_create
#define dash1280_update dash1280_s2k_update
#endif

/* Full-screen alert for the dash's own failures, NULL to clear. The next update clears it too. Shown on
 * the layout created last. */
void dash1280_alert(const char *text);
bool dash1280_alert_on(void);

#endif /* DASH1280_H */

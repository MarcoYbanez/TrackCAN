/* The 8.8" panel behind the LCD adapter, and the LTDC speed test that needs neither. */
#ifndef PANEL_H
#define PANEL_H

#include <stdbool.h>

#include <zephyr/device.h>

/* Panel build: runs the panel's power-up sequence, then the backlight. Speed test: starts the counters. */
void panel_start(const struct device *display);
/* Which backlight level to fade to. Bright until told otherwise. Speed test: does nothing. */
void panel_night(bool night);
/* Speed test: draws like lv_timer_handler(), times it and logs the result once a second. */
void panel_speed_test_frame(void);

#endif /* PANEL_H */

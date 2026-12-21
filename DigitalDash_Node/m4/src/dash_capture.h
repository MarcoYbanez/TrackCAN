/*******************************************************
 * @file dash_capture.h
 * @brief M4: timer input capture of the tach and speed pulses (TCAN-7). Not run on hardware yet.
 *
 * RPM: TIM1 CH1 on PA8 (Arduino D5). Speed: TIM15 CH2 on PE6 (Arduino D6). Both come from the
 * shield's H11L1 optocoupler output (open collector, 4.7k to 3.3 V). The Zephyr STM32 PWM driver
 * does the capture (counter reset on each edge); this file only keeps the latest period.
 *******************************************************/
#ifndef DASH_CAPTURE_H
#define DASH_CAPTURE_H

#include <stdbool.h>
#include <stdint.h>

enum dash_capture_ch { DASH_CAPTURE_RPM = 0, DASH_CAPTURE_SPEED = 1, DASH_CAPTURE_COUNT };

typedef struct {
    uint32_t count;    /* captures so far (wraps) */
    uint32_t period;   /* ticks between the last two edges of the same kind */
    bool overflow;     /* the timer wrapped during that period */
} dash_capture_sample_t;

/* Starts both channels. Returns true only if both started; a channel that failed reads as no pulses
 * (nothing is ever captured), so its value stays invalid. */
bool dash_capture_start(void);
/* Timer tick rate of a channel, 0 if the channel is not running. */
uint32_t dash_capture_tick_hz(enum dash_capture_ch ch);
/* Consistent copy of the latest capture. */
void dash_capture_read(enum dash_capture_ch ch, dash_capture_sample_t *out);

#endif /* DASH_CAPTURE_H */

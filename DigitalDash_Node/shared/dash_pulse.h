/*******************************************************
 * @file dash_pulse.h
 * @brief Pulse period (timer ticks) to RPM and speed, with plausibility and timeout (TCAN-7).
 *
 * Hardware independent and host tested. The M4's capture driver (m4/src/dash_capture.c) measures the
 * period between two edges; this module turns it into a value or says "invalid". Invalid is shown
 * as "--" on the screen, never as 0 and never as the last value.
 *
 * "No pulses" cannot tell "engine stopped" from "signal lost" [verified: both are an optocoupler
 * output that stays at one level, so the timer sees nothing]. Both therefore give NO_PULSES, which is
 * invalid: the screen shows "--" with the engine off and with the car standing still. This is the
 * deliberate fail-closed choice; a later "0 when stopped" needs a second source (e.g. ignition on).
 *
 * Every default below that depends on this car is UNCONFIRMED and is an owner to-do
 * (docs/user-todo/dash-todo.md). Override with -D at build time.
 *******************************************************/
#ifndef DASH_PULSE_H
#define DASH_PULSE_H

#include <stdbool.h>
#include <stdint.h>

/* UNCONFIRMED: tach pulses per crank revolution. The service manual's combination meter page says 4
 * [doc, lead only, not checked on this JDM EJ205 with a reflashed ECU]. A wrong value scales every RPM. */
#ifndef DASH_RPM_PULSES_PER_REV
#define DASH_RPM_PULSES_PER_REV 4u
#endif
/* Plausible RPM window: a period outside it is a glitch (too fast) or "no pulses" (too slow).
 * [unverified] engineering choice, not a part limit: 20000 rpm ceiling, 100 rpm floor (below cranking). */
#ifndef DASH_RPM_MAX_PLAUSIBLE
#define DASH_RPM_MAX_PLAUSIBLE 20000u
#endif
#ifndef DASH_RPM_MIN_PLAUSIBLE
#define DASH_RPM_MIN_PLAUSIBLE 100u
#endif

/* UNCONFIRMED, 0 = not configured: speed then stays invalid ("--"). There is no source for these
 * three numbers yet, so no default is guessed (fail closed). */
#ifndef DASH_SPEED_PULSES_PER_SHAFT_REV
#define DASH_SPEED_PULSES_PER_SHAFT_REV 0u /* pulses per turn of the shaft the sensor reads */
#endif
#ifndef DASH_SPEED_SHAFT_PER_WHEEL_X1000
#define DASH_SPEED_SHAFT_PER_WHEEL_X1000 0u /* shaft turns per wheel turn: final drive x1000, 1000 if at the wheel */
#endif
#ifndef DASH_TYRE_CIRCUMFERENCE_MM
#define DASH_TYRE_CIRCUMFERENCE_MM 0u /* rolling circumference */
#endif
/* [unverified] speed plausibility: 400 km/h ceiling, 1 km/h floor. */
#ifndef DASH_SPEED_MAX_PLAUSIBLE_KMH
#define DASH_SPEED_MAX_PLAUSIBLE_KMH 400u
#endif
#ifndef DASH_SPEED_MIN_PLAUSIBLE_KMH
#define DASH_SPEED_MIN_PLAUSIBLE_KMH 1u
#endif

/* No valid pulse for this long: NO_PULSES. 250 ms is above the floor period at 4 ppr (100 rpm =
 * 150 ms) and well below what a driver would notice as stale [unverified choice]. */
#ifndef DASH_PULSE_TIMEOUT_MS
#define DASH_PULSE_TIMEOUT_MS 250u
#endif

typedef struct {
    uint32_t tick_hz;          /* capture timer tick rate */
    uint32_t min_period_ticks; /* shorter than this: glitch, rejected */
    uint32_t max_period_ticks; /* longer than this: too slow, not a pulse */
    uint32_t timeout_ms;
} dash_pulse_cfg_t;

typedef enum {
    DASH_PULSE_NO_PULSES = 0, /* nothing valid yet or for timeout_ms: INVALID, shown "--" */
    DASH_PULSE_OK,            /* period_ticks is a recent plausible measurement */
} dash_pulse_state_t;

typedef struct {
    dash_pulse_cfg_t cfg;
    dash_pulse_state_t state;
    uint32_t period_ticks;
    uint32_t last_count; /* capture counter seen last */
    uint32_t last_ok_ms;
    bool skip_next; /* the period after a glitch is cut short too: drop it */
    uint32_t glitches;
} dash_pulse_t;

/* Ticks for a time, rounded to nearest. */
uint32_t dash_pulse_us_to_ticks(uint32_t us, uint32_t tick_hz);

/* Period limits from an RPM window (period = 60 * tick_hz / (rpm * ppr)), so a config needs no
 * hand-converted ticks. */
void dash_pulse_cfg_from_rpm(dash_pulse_cfg_t *c, uint32_t tick_hz, uint32_t ppr,
                             uint32_t rpm_min, uint32_t rpm_max, uint32_t timeout_ms);
/* Same from a speed window in whole km/h. Returns false if the speed
 * constants are not configured; c is then unusable and the speed stays invalid. */
bool dash_pulse_cfg_from_speed(dash_pulse_cfg_t *c, uint32_t tick_hz, uint32_t pulses_per_shaft_rev,
                               uint32_t shaft_per_wheel_x1000, uint32_t circumference_mm,
                               uint32_t kmh_min, uint32_t kmh_max, uint32_t timeout_ms);

void dash_pulse_init(dash_pulse_t *t, const dash_pulse_cfg_t *cfg, uint32_t now_ms);

/* Wrap-safe period between two readings of a free-running `bits`-bit (16 or 32) capture register. */
uint32_t dash_pulse_diff(uint32_t prev, uint32_t cur, unsigned bits);

/* Call at least every timeout_ms/2. count: number of captures so far (wraps); period_ticks: the latest
 * one; overflow: the timer wrapped during it (the period is longer than the counter, so too slow). */
void dash_pulse_poll(dash_pulse_t *t, uint32_t count, uint32_t period_ticks, bool overflow,
                     uint32_t now_ms);

/* Conversions. Return false (out untouched) for a zero period or an unconfigured/overflowing input. */
bool dash_pulse_to_rpm(uint32_t period_ticks, uint32_t tick_hz, uint32_t ppr, uint16_t *rpm);
bool dash_pulse_to_kmh_x100(uint32_t period_ticks, uint32_t tick_hz, uint32_t pulses_per_shaft_rev,
                            uint32_t shaft_per_wheel_x1000, uint32_t circumference_mm,
                            uint16_t *kmh_x100);

#endif /* DASH_PULSE_H */

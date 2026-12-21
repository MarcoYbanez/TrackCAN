/*******************************************************
 * @file dash_pulse.c
 * @brief See dash_pulse.h.
 *******************************************************/
#include "dash_pulse.h"

uint32_t dash_pulse_us_to_ticks(uint32_t us, uint32_t tick_hz)
{
    return (uint32_t)(((uint64_t)us * tick_hz + 500000u) / 1000000u);
}

/* period = 60 * tick_hz / (rpm * ppr), rounded to nearest. */
static uint32_t rpm_to_period(uint32_t rpm, uint32_t tick_hz, uint32_t ppr)
{
    uint64_t d = (uint64_t)rpm * ppr;
    return (uint32_t)((60ull * tick_hz + d / 2u) / d);
}

void dash_pulse_cfg_from_rpm(dash_pulse_cfg_t *c, uint32_t tick_hz, uint32_t ppr,
                             uint32_t rpm_min, uint32_t rpm_max, uint32_t timeout_ms)
{
    c->tick_hz = tick_hz;
    c->min_period_ticks = rpm_to_period(rpm_max, tick_hz, ppr);
    c->max_period_ticks = rpm_to_period(rpm_min, tick_hz, ppr);
    c->timeout_ms = timeout_ms;
}

bool dash_pulse_cfg_from_speed(dash_pulse_cfg_t *c, uint32_t tick_hz, uint32_t pps,
                               uint32_t ratio_x1000, uint32_t circ_mm, uint32_t kmh_min,
                               uint32_t kmh_max, uint32_t timeout_ms)
{
    uint32_t lo;
    uint32_t hi;

    if (pps == 0 || ratio_x1000 == 0 || circ_mm == 0 || tick_hz == 0 || kmh_min == 0 ||
        kmh_max == 0) {
        return false;
    }
    /* kmh_x100 = tick_hz * 1000 * circ * 9 / (period * pps * ratio_x1000 * 25), see the conversion */
    uint64_t n = (uint64_t)tick_hz * 1000u * circ_mm * 9u;
    uint64_t dd = (uint64_t)pps * ratio_x1000 * 25u;
    uint64_t d_lo = (uint64_t)kmh_max * 100u * dd; /* fastest: shortest period */
    uint64_t d_hi = (uint64_t)kmh_min * 100u * dd;

    lo = (uint32_t)((n + d_lo / 2u) / d_lo);
    hi = (uint32_t)((n + d_hi / 2u) / d_hi);
    c->tick_hz = tick_hz;
    c->min_period_ticks = lo;
    c->max_period_ticks = hi;
    c->timeout_ms = timeout_ms;
    return true;
}

void dash_pulse_init(dash_pulse_t *t, const dash_pulse_cfg_t *cfg, uint32_t now_ms)
{
    t->cfg = *cfg;
    t->state = DASH_PULSE_NO_PULSES;
    t->period_ticks = 0;
    t->last_count = 0;
    t->last_ok_ms = now_ms;
    t->skip_next = false;
    t->glitches = 0;
}

uint32_t dash_pulse_diff(uint32_t prev, uint32_t cur, unsigned bits)
{
    uint32_t mask = (bits >= 32u) ? 0xFFFFFFFFu : ((1u << bits) - 1u);

    return (cur - prev) & mask;
}

void dash_pulse_poll(dash_pulse_t *t, uint32_t count, uint32_t period_ticks, bool overflow,
                     uint32_t now_ms)
{
    if (count != t->last_count) {
        t->last_count = count;
        if (t->skip_next) {
            t->skip_next = false; /* the remainder after a glitch is not a real period */
        } else if (overflow || period_ticks > t->cfg.max_period_ticks) {
            /* too slow: not a pulse; the timeout decides */
        } else if (period_ticks < t->cfg.min_period_ticks || period_ticks == 0) {
            t->glitches++;
            t->skip_next = true;
        } else {
            t->state = DASH_PULSE_OK;
            t->period_ticks = period_ticks;
            t->last_ok_ms = now_ms;
        }
    }
    if ((uint32_t)(now_ms - t->last_ok_ms) >= t->cfg.timeout_ms) {
        t->state = DASH_PULSE_NO_PULSES;
    }
}

bool dash_pulse_to_rpm(uint32_t period_ticks, uint32_t tick_hz, uint32_t ppr, uint16_t *rpm)
{
    uint64_t d = (uint64_t)period_ticks * ppr;
    uint64_t v;

    if (d == 0 || tick_hz == 0) {
        return false;
    }
    v = (60ull * tick_hz + d / 2u) / d;
    if (v > 0xFFFFu) {
        return false;
    }
    *rpm = (uint16_t)v;
    return true;
}

bool dash_pulse_to_kmh_x100(uint32_t period_ticks, uint32_t tick_hz, uint32_t pps,
                            uint32_t ratio_x1000, uint32_t circ_mm, uint16_t *kmh_x100)
{
    /* The sensor shaft turns ratio_x1000/1000 times per wheel turn, so wheel turns/s =
     * tick_hz / period / pps / (ratio_x1000/1000). km/h = turns/s * circ_mm * 3.6e-3; x100 is
     * turns/s * circ_mm * 0.36 = turns/s * circ_mm * 9/25. */
    uint64_t d = (uint64_t)period_ticks * pps * ratio_x1000 * 25u;
    uint64_t v;

    if (d == 0 || tick_hz == 0 || ratio_x1000 == 0 || circ_mm == 0) {
        return false;
    }
    v = ((uint64_t)tick_hz * 1000u * circ_mm * 9u + d / 2u) / d;
    if (v > 0xFFFFu) {
        return false;
    }
    *kmh_x100 = (uint16_t)v;
    return true;
}

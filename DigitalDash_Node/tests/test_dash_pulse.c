/*******************************************************
 * @file test_dash_pulse.c
 * @brief Host tests for the pulse period to RPM / speed conversion. Every expected number is worked
 * out by hand in the comment next to it, never by the code under test.
 *******************************************************/
#include <stdio.h>

#include "dash_pulse.h"

#define CHECK(cond)                                                                                \
    do {                                                                                           \
        l_checks++;                                                                                \
        if (!(cond)) {                                                                             \
            l_failures++;                                                                          \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                 \
        }                                                                                          \
    } while (0)

static int l_checks;
static int l_failures;

static uint16_t rpm_of(uint32_t period, uint32_t tick, uint32_t ppr)
{
    uint16_t r = 0xFFFF;

    return dash_pulse_to_rpm(period, tick, ppr, &r) ? r : 0xFFFF;
}

static void test_rpm(void)
{
    /* 1 MHz tick, 4 pulses per rev. */
    CHECK(rpm_of(5000, 1000000, 4) == 3000);    /* 3000 rpm = 50 rev/s = 200 Hz = 5000 us */
    CHECK(rpm_of(18750, 1000000, 4) == 800);    /* 800 rpm = 53.33 Hz = 18750 us */
    CHECK(rpm_of(750, 1000000, 4) == 20000);    /* 20000 rpm = 1333.33 Hz = 750 us */
    CHECK(rpm_of(150000, 1000000, 4) == 100);   /* 100 rpm = 6.667 Hz = 150000 us */
    CHECK(rpm_of(2143, 1000000, 4) == 7000);    /* 60e6/8572 = 6999.53, rounds up to 7000 */
    CHECK(rpm_of(2142, 1000000, 4) == 7003);    /* 60e6/8568 = 7002.8 */
    CHECK(rpm_of(749, 1000000, 4) == 20027);    /* 60e6/2996 = 20026.7 */
    /* A different tick rate and pulses per rev: 100 kHz, 2 ppr, 3000 rpm = 100 Hz = 1000 ticks. */
    CHECK(rpm_of(1000, 100000, 2) == 3000);
    /* Invalid inputs give "false", never a number. */
    {
        uint16_t r = 1234;

        CHECK(!dash_pulse_to_rpm(0, 1000000, 4, &r));  /* zero period */
        CHECK(!dash_pulse_to_rpm(5000, 1000000, 0, &r)); /* zero pulses per rev */
        CHECK(!dash_pulse_to_rpm(5000, 0, 4, &r));       /* zero tick rate */
        CHECK(!dash_pulse_to_rpm(1, 1000000, 1, &r));    /* 60e6 rpm does not fit 16 bits */
        CHECK(r == 1234);                                /* untouched */
        /* 65535 rpm, 1 ppr, 1 MHz: 60e6/65535 = 915.5 ticks. 915 -> 65573 does not fit, 916 -> 65502 does. */
        CHECK(!dash_pulse_to_rpm(915, 1000000, 1, &r));
        CHECK(dash_pulse_to_rpm(916, 1000000, 1, &r) && r == 65502);
    }
}

static uint16_t kmh_of(uint32_t period, uint32_t tick, uint32_t pps, uint32_t ratio, uint32_t circ)
{
    uint16_t v = 0;

    return dash_pulse_to_kmh_x100(period, tick, pps, ratio, circ, &v) ? v : 0xFFFF;
}

static void test_speed(void)
{
    /* Sensor on the wheel (ratio 1.000), 1 pulse per turn, 2000 mm: 100 kHz tick, period 10000 ticks =
     * 10 Hz = 10 turns/s = 20 m/s = 72 km/h -> 7200. */
    CHECK(kmh_of(10000, 100000, 1, 1000, 2000) == 7200);
    /* 1 MHz tick, 4 pulses per shaft turn, shaft turns 3.900 per wheel turn, 1900 mm, period 5000
     * ticks = 200 Hz = 50 shaft turns/s = 12.8205 wheel turns/s = 24.359 m/s = 87.692 km/h -> 8769. */
    CHECK(kmh_of(5000, 1000000, 4, 3900, 1900) == 8769);
    /* Same speed, period 5001: 8767.4 -> 8767 (rounds down, 0.4). */
    CHECK(kmh_of(5001, 1000000, 4, 3900, 1900) == 8767);
    /* 1 km/h = 0.2778 m/s; 2000 mm wheel: 0.1389 Hz; 100 kHz tick: 720000 ticks -> 100. */
    CHECK(kmh_of(720000, 100000, 1, 1000, 2000) == 100);
    /* Unconfigured (zero) inputs: invalid. */
    CHECK(kmh_of(10000, 100000, 0, 1000, 2000) == 0xFFFF);
    CHECK(kmh_of(10000, 100000, 1, 0, 2000) == 0xFFFF);
    CHECK(kmh_of(10000, 100000, 1, 1000, 0) == 0xFFFF);
    CHECK(kmh_of(0, 100000, 1, 1000, 2000) == 0xFFFF);
    /* Does not fit 16 bits (655.35 km/h max): 100 kHz, period 1 tick = 100 kHz wheel = 720000 km/h. */
    CHECK(kmh_of(1, 100000, 1, 1000, 2000) == 0xFFFF);
}

static void test_conversions_helpers(void)
{
    dash_pulse_cfg_t c;

    CHECK(dash_pulse_us_to_ticks(1500, 100000) == 150); /* 1.5 ms at 100 kHz */
    CHECK(dash_pulse_us_to_ticks(5, 100000) == 1);      /* 0.5 tick rounds up */
    CHECK(dash_pulse_us_to_ticks(4, 100000) == 0);      /* 0.4 tick rounds down */

    /* 1 MHz, 4 ppr, window 100..20000 rpm: 60e6/(20000*4) = 750, 60e6/(100*4) = 150000. */
    dash_pulse_cfg_from_rpm(&c, 1000000, 4, 100, 20000, 250);
    CHECK(c.tick_hz == 1000000 && c.min_period_ticks == 750 && c.max_period_ticks == 150000);
    CHECK(c.timeout_ms == 250);

    /* 100 kHz, wheel sensor, 1 ppr, 2000 mm, 1..400 km/h: 400 km/h = 55.56 Hz = 1800 ticks;
     * 1 km/h = 0.1389 Hz = 720000 ticks. */
    CHECK(dash_pulse_cfg_from_speed(&c, 100000, 1, 1000, 2000, 1, 400, 250));
    CHECK(c.min_period_ticks == 1800 && c.max_period_ticks == 720000);
    /* Unconfigured speed constants: no config. */
    CHECK(!dash_pulse_cfg_from_speed(&c, 100000, 0, 1000, 2000, 1, 400, 250));
    CHECK(!dash_pulse_cfg_from_speed(&c, 100000, 1, 0, 2000, 1, 400, 250));
    CHECK(!dash_pulse_cfg_from_speed(&c, 100000, 1, 1000, 0, 1, 400, 250));
}

static void test_wrap_diff(void)
{
    CHECK(dash_pulse_diff(100, 300, 16) == 200);
    CHECK(dash_pulse_diff(0xFFF0, 0x0010, 16) == 32);         /* 16 bit wrap: 16 + 16 */
    CHECK(dash_pulse_diff(0xFFFFFFF0u, 0x10, 32) == 32);      /* 32 bit wrap */
    CHECK(dash_pulse_diff(0xFFFFFFF0u, 0x10, 16) == 0x20);    /* a 16 bit counter reads only the low half */
    CHECK(dash_pulse_diff(500, 500, 16) == 0);
    CHECK(dash_pulse_diff(0, 0xFFFF, 16) == 0xFFFF);
}

static dash_pulse_cfg_t cfg_1mhz(void)
{
    dash_pulse_cfg_t c;

    dash_pulse_cfg_from_rpm(&c, 1000000, 4, 100, 20000, 250); /* 750 .. 150000 ticks, 250 ms */
    return c;
}

static void test_state_machine(void)
{
    dash_pulse_cfg_t c = cfg_1mhz();
    dash_pulse_t t;

    dash_pulse_init(&t, &c, 0);
    CHECK(t.state == DASH_PULSE_NO_PULSES); /* nothing seen yet: invalid */
    dash_pulse_poll(&t, 0, 0, false, 300);
    CHECK(t.state == DASH_PULSE_NO_PULSES);

    dash_pulse_poll(&t, 1, 5000, false, 310);
    CHECK(t.state == DASH_PULSE_OK && t.period_ticks == 5000);

    /* Timeout: the last good pulse was at 310. 249 ms later still OK, 250 ms later invalid. */
    dash_pulse_poll(&t, 1, 5000, false, 559);
    CHECK(t.state == DASH_PULSE_OK);
    dash_pulse_poll(&t, 1, 5000, false, 560);
    CHECK(t.state == DASH_PULSE_NO_PULSES);
    /* The stale period is never reused: same count again stays invalid. */
    dash_pulse_poll(&t, 1, 5000, false, 600);
    CHECK(t.state == DASH_PULSE_NO_PULSES);
    /* A new pulse revives it. */
    dash_pulse_poll(&t, 2, 4000, false, 610);
    CHECK(t.state == DASH_PULSE_OK && t.period_ticks == 4000);
}

static void test_window_edges(void)
{
    dash_pulse_cfg_t c = cfg_1mhz();
    dash_pulse_t t;

    dash_pulse_init(&t, &c, 0);
    dash_pulse_poll(&t, 1, 749, false, 10); /* one tick under the minimum: glitch */
    CHECK(t.state == DASH_PULSE_NO_PULSES && t.glitches == 1);
    dash_pulse_poll(&t, 2, 5000, false, 20); /* the remainder after a glitch is dropped too */
    CHECK(t.state == DASH_PULSE_NO_PULSES);
    dash_pulse_poll(&t, 3, 750, false, 30); /* exactly the minimum: accepted */
    CHECK(t.state == DASH_PULSE_OK && t.period_ticks == 750);

    dash_pulse_init(&t, &c, 0);
    dash_pulse_poll(&t, 1, 150000, false, 10); /* exactly the maximum: accepted */
    CHECK(t.state == DASH_PULSE_OK);
    dash_pulse_init(&t, &c, 0);
    dash_pulse_poll(&t, 1, 150001, false, 10); /* one over: too slow, not a pulse */
    CHECK(t.state == DASH_PULSE_NO_PULSES && t.glitches == 0);
    dash_pulse_poll(&t, 2, 5000, true, 20); /* timer overflowed during the period: rejected */
    CHECK(t.state == DASH_PULSE_NO_PULSES);
    dash_pulse_poll(&t, 3, 0, false, 30); /* a zero period is a glitch */
    CHECK(t.state == DASH_PULSE_NO_PULSES && t.glitches == 1);
}

static void test_glitches_do_not_hold_the_value(void)
{
    dash_pulse_cfg_t c = cfg_1mhz();
    dash_pulse_t t;
    uint32_t n = 0;

    dash_pulse_init(&t, &c, 0);
    dash_pulse_poll(&t, ++n, 5000, false, 10);
    CHECK(t.state == DASH_PULSE_OK);
    /* Only glitches from now on (every 20 ms): they must not keep the value alive. Every other count
     * is dropped as a remainder; none of them refreshes the timer, so 260 ms after the last good one
     * the reading is invalid. */
    for (uint32_t ms = 30; ms <= 250; ms += 20) {
        dash_pulse_poll(&t, ++n, 100, false, ms);
    }
    CHECK(t.state == DASH_PULSE_OK); /* 240 ms since the last good pulse */
    dash_pulse_poll(&t, ++n, 100, false, 270);
    CHECK(t.state == DASH_PULSE_NO_PULSES);
}

static void test_wraps_of_count_and_time(void)
{
    dash_pulse_cfg_t c = cfg_1mhz();
    dash_pulse_t t;

    /* Capture counter wrap: 0xFFFFFFFF -> 0 is a new capture. */
    dash_pulse_init(&t, &c, 0);
    t.last_count = 0xFFFFFFFFu;
    dash_pulse_poll(&t, 0, 5000, false, 10);
    CHECK(t.state == DASH_PULSE_OK);

    /* Millisecond clock wrap: pulse at 0xFFFFFFF0, now 0x10 = 32 ms later. */
    dash_pulse_init(&t, &c, 0xFFFFFF00u);
    dash_pulse_poll(&t, 1, 5000, false, 0xFFFFFFF0u);
    CHECK(t.state == DASH_PULSE_OK);
    dash_pulse_poll(&t, 1, 5000, false, 0x10);
    CHECK(t.state == DASH_PULSE_OK); /* 32 ms */
    dash_pulse_poll(&t, 1, 5000, false, 0xFFFFFFF0u + 250u); /* 250 ms: wraps past zero */
    CHECK(t.state == DASH_PULSE_NO_PULSES);
}

static void test_stream_then_signal_removed(void)
{
    /* The acceptance case: 3000 rpm for 1 s (a pulse every 5 ms), polled every 20 ms, then the signal
     * is removed. The reading shows 3000 until 250 ms after the last pulse, then is invalid. */
    dash_pulse_cfg_t c = cfg_1mhz();
    dash_pulse_t t;
    uint32_t count = 0;
    uint32_t invalid_at = 0;
    uint16_t r = 0;

    dash_pulse_init(&t, &c, 0);
    for (uint32_t ms = 20; ms <= 1000; ms += 20) {
        count += 4; /* four pulses in 20 ms */
        dash_pulse_poll(&t, count, 5000, false, ms);
        CHECK(t.state == DASH_PULSE_OK);
        CHECK(dash_pulse_to_rpm(t.period_ticks, c.tick_hz, 4, &r) && r == 3000);
    }
    for (uint32_t ms = 1020; ms <= 2000; ms += 20) {
        dash_pulse_poll(&t, count, 5000, false, ms);
        if (t.state == DASH_PULSE_NO_PULSES) {
            invalid_at = ms;
            break;
        }
    }
    CHECK(invalid_at == 1260); /* last good poll 1000 + 250 ms, first poll on the 20 ms grid at or after */
}

int main(void)
{
    test_rpm();
    test_speed();
    test_conversions_helpers();
    test_wrap_diff();
    test_state_machine();
    test_window_edges();
    test_glitches_do_not_hold_the_value();
    test_wraps_of_count_and_time();
    test_stream_then_signal_removed();
    printf("%d checks, %d failures\n", l_checks, l_failures);
    return l_failures == 0 ? 0 : 1;
}

/*******************************************************
 * @file dash_capture.c
 * @brief See dash_capture.h.
 *******************************************************/
#include "dash_capture.h"

#include <zephyr/device.h>
#include <zephyr/drivers/pwm.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#define CAPTURE_FLAGS (PWM_POLARITY_NORMAL | PWM_CAPTURE_TYPE_PERIOD | PWM_CAPTURE_MODE_CONTINUOUS)

static const struct device *const l_dev[DASH_CAPTURE_COUNT] = {
    DEVICE_DT_GET(DT_NODELABEL(pwm_tach)), DEVICE_DT_GET(DT_NODELABEL(pwm_speed))};
static const uint32_t l_channel[DASH_CAPTURE_COUNT] = {1, 2}; /* TIM1 CH1, TIM15 CH2 */
static uint32_t l_tick_hz[DASH_CAPTURE_COUNT];
static dash_capture_sample_t l_sample[DASH_CAPTURE_COUNT];

/* Interrupt context. The period is the time between two edges of the same polarity, so the
 * optocoupler's inversion makes no difference. */
static void on_capture(const struct device *dev, uint32_t channel, uint32_t period_cycles,
                       uint32_t pulse_cycles, int status, void *user_data)
{
    dash_capture_sample_t *s = user_data;

    (void)dev;
    (void)channel;
    (void)pulse_cycles;
    s->period = period_cycles;
    s->overflow = (status != 0); /* -ERANGE: the counter wrapped, the period is longer than it */
    s->count++;
}

bool dash_capture_start(void)
{
    bool ok = true;

    for (int i = 0; i < DASH_CAPTURE_COUNT; i++) {
        uint64_t hz = 0;
        int rc = -ENODEV;

        if (device_is_ready(l_dev[i])) {
            rc = pwm_get_cycles_per_sec(l_dev[i], l_channel[i], &hz);
            if (rc == 0) {
                rc = pwm_configure_capture(l_dev[i], l_channel[i], CAPTURE_FLAGS, on_capture,
                                           &l_sample[i]);
            }
            if (rc == 0) {
                rc = pwm_enable_capture(l_dev[i], l_channel[i]);
            }
        }
        if (rc != 0) {
            printk("capture %d failed: %d\n", i, rc);
            ok = false;
        } else {
            l_tick_hz[i] = (uint32_t)hz;
        }
    }
    return ok;
}

uint32_t dash_capture_tick_hz(enum dash_capture_ch ch)
{
    return l_tick_hz[ch];
}

void dash_capture_read(enum dash_capture_ch ch, dash_capture_sample_t *out)
{
    unsigned int key = irq_lock();

    *out = l_sample[ch];
    irq_unlock(key);
}

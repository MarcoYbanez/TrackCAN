/* F0: can this board feed 1280x480 at 40.5 MHz? Runs on the unmodified board, whose own LCD stays dark.
 * Any FIFO underrun means the LTDC did not get its pixels from the SDRAM in time. */
#include <lvgl.h>

#include <stm32h7xx.h>
#include <zephyr/drivers/display.h>
#include <zephyr/irq.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#include "panel.h"

LOG_MODULE_REGISTER(speed_test, LOG_LEVEL_INF);

#define FULL_REDRAW_S 10
#define ERR_BITS (LTDC_IER_FUIE | LTDC_IER_TERRIE)

static atomic_t l_underruns, l_bus_errors, l_frames;
static bool l_ready;

/* Off until the next pass of the main loop, so a constant underrun cannot lock the core up. Each count is
 * then a pass (about 20 ms) with an underrun in it. */
static void ltdc_error_isr(const void *arg)
{
    uint32_t isr = LTDC->ISR;

    (void)arg;
    LTDC->IER &= ~ERR_BITS;
    if (isr & LTDC_ISR_FUIF) {
        atomic_inc(&l_underruns);
    }
    if (isr & LTDC_ISR_TERRIF) {
        atomic_inc(&l_bus_errors);
    }
    LTDC->ICR = LTDC_ICR_CFUIF | LTDC_ICR_CTERRIF;
}

static enum display_event_result vsync(const struct device *dev, uint32_t evt,
                                       const struct display_event_data *data, void *user)
{
    (void)dev;
    (void)evt;
    (void)data;
    (void)user;
    atomic_inc(&l_frames);
    return DISPLAY_EVENT_RESULT_CONTINUE;
}

static void arm(void)
{
    unsigned int key = irq_lock(); /* the driver's own interrupt changes IER too */

    LTDC->IER |= ERR_BITS;
    irq_unlock(key);
}

void panel_night(bool night)
{
    (void)night;
}

void panel_start(const struct device *display)
{
    uint32_t handle;
    int err = display_register_event_cb(display, vsync, NULL, DISPLAY_EVENT_VSYNC, true, &handle);

    IRQ_CONNECT(DT_IRQ_BY_NAME(DT_NODELABEL(ltdc), ltdc_er, irq),
                DT_IRQ_BY_NAME(DT_NODELABEL(ltdc), ltdc_er, priority), ltdc_error_isr, NULL, 0);
    LTDC->ICR = LTDC_ICR_CFUIF | LTDC_ICR_CTERRIF; /* start-up is not part of the test */
    irq_enable(DT_IRQ_BY_NAME(DT_NODELABEL(ltdc), ltdc_er, irq));
    arm();
    l_ready = err == 0;
    LOG_INF("SPEED TEST build: the LCD stays dark, the result is in this log");
}

void panel_speed_test_frame(void)
{
    static uint32_t second, worst_us, worst_full_us, passes;
    uint32_t s = k_uptime_get_32() / 1000u;
    bool full = s != second && (s % FULL_REDRAW_S) == 0;
    uint32_t t, us;

    if (s != second) {
        atomic_val_t hz = atomic_clear(&l_frames);

        second = s;
        LOG_INF("speed test %u s: underruns %ld  bus errors %ld  refresh %ld Hz  screen updates %u/s  "
                "worst draw %u.%u ms  full redraw %u.%u ms%s",
                (unsigned)s, (long)atomic_get(&l_underruns), (long)atomic_get(&l_bus_errors),
                (long)hz, (unsigned)passes, (unsigned)(worst_us / 1000u),
                (unsigned)(worst_us / 100u % 10u), (unsigned)(worst_full_us / 1000u),
                (unsigned)(worst_full_us / 100u % 10u), l_ready ? "" : "  TEST NOT VALID");
        worst_us = 0;
        passes = 0;
    }
    if (full) {
        lv_obj_invalidate(lv_screen_active());
    }
    t = k_cycle_get_32();
    if (full) {
        lv_refr_now(NULL);
    } else {
        lv_timer_handler();
    }
    us = k_cyc_to_us_floor32(k_cycle_get_32() - t);
    if (full) {
        worst_full_us = MAX(worst_full_us, us);
    } else {
        worst_us = MAX(worst_us, us);
    }
    passes++;
    arm();
}

/*******************************************************
 * @file main.c
 * @brief Dash, M7 core: the display. Reads the snapshot the M4 publishes and draws it.
 *
 * Fail closed: if the M4 is missing or its heartbeat stops, the screen shows a big alert. It never
 * keeps showing old numbers as if they were live. Missing data shows "--", never a number.
 *
 * What is shown is decided by dash_view (tested on the host). The drawing is in screen_480x272.c (the
 * board's LCD) or screen_1280x480.c (the 8.8" panel): the build picks one, see CMakeLists.txt.
 *******************************************************/

/*******************************************************
 * Includes
 *******************************************************/
#include <lvgl.h>

#include <zephyr/cache.h>
#include <zephyr/device.h>
#include <zephyr/drivers/display.h>
#include <zephyr/drivers/hwinfo.h>
#include <zephyr/drivers/ipm.h>
#include <zephyr/drivers/watchdog.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#include "dash_shared.h"
#include "dash_view.h"
#include "dash_watchdog.h"
#include "dash_xcore.h"
#ifdef DASH_1280
#include "panel.h"
#endif
#include "screen.h"

LOG_MODULE_REGISTER(dash_m7, LOG_LEVEL_INF);

/*******************************************************
 * Macros
 *******************************************************/
#define UI_PERIOD_MS 20
#define READ_PERIOD_MS 50

/* Watchdog (IWDG1). The monitor looks every 100 ms. The render loop runs about every 20 to 30 ms
 * and the snapshot is read every 50 ms, so 1 to 10 render and 1 to 4 read check-ins per period are
 * expected: a stalled loop fails, so does a runaway one. Two failed periods stop the feed (200 ms)
 * and the 300 ms hardware timeout then resets the chip, so a frozen picture stays on screen for
 * well under a second. */
#define WDG_PERIOD_MS 100
#define WDG_TIMEOUT_MS 300
#define ENTITY_RENDER 0
#define ENTITY_READ 1

/*******************************************************
 * Static Variables
 *******************************************************/
static dash_link_state_t l_last_state = DASH_LINK_WAITING;

static uint32_t l_last_log_s;
static bool l_boot_frame_logged;
static bool l_boot_data_logged;
#ifdef DASH_1280
static bool l_night;
#endif
static volatile uint32_t l_signals; /* counts the M4's "new snapshot" signals */

/*******************************************************
 * Static Function Definitions
 *******************************************************/
static void ipm_cb(const struct device *dev, void *user_data, uint32_t id, volatile void *data)
{
    (void)dev;
    (void)user_data;
    (void)id;
    (void)data;
    l_signals++; /* nothing is drawn here: it is only a wake-up hint */
}

/* Once a second the serial console shows what the screen was given, to compare the two. */
static void log_snapshot(const dash_snapshot_t *s)
{
    const struct dash_display *d = &s->display;

    if ((k_uptime_get_32() / 1000u) != l_last_log_s) {
        l_last_log_s = k_uptime_get_32() / 1000u;
        LOG_INF("gear %u  %u rpm  %u mph  boost %d.%d psi",
                (unsigned)((s->extra_valid & DASH_EXTRA_GEAR) ? s->gear : 0), (unsigned)s->rpm,
                (unsigned)(dash_kmh_x100_to_mph_x10(s->speed_kmh_x100) / 10u),
                (int)(s->boost_psi_x10 / 10),
                (int)(s->boost_psi_x10 < 0 ? -(s->boost_psi_x10 % 10) : s->boost_psi_x10 % 10));
        /* The values the boxes are given, and whether their data counts as live (1 = fresh). */
        LOG_INF("boxes: coolant %d F  oil %d F  press %u psi  fuel %u %%  eth %u %%  afr %u.%u  "
                "batt %u.%u V",
                (int)(d->coolant_temp_degf_x10 / 10), (int)(d->oil_temp_degf_x10 / 10),
                (unsigned)(d->oil_pressure_psi_x10 / 10u), (unsigned)(d->fuel_level_pct_x10 / 10u),
                (unsigned)d->ethanol_pct, (unsigned)(s->afr_x10 / 10u),
                (unsigned)(s->afr_x10 % 10u), (unsigned)(s->battery_volts_x10 / 10u),
                (unsigned)(s->battery_volts_x10 % 10u));
        if ((s->extra_valid & DASH_EXTRA_CAN) != 0) {
            static const char *const hw[] = {"UNKNOWN", "ACTIVE",  "WARNING",    "PASSIVE",
                                             "BUS_OFF", "STOPPED", "INIT_FAILED"};

            LOG_INF("can: %s  tx_err %u  rx_err %u  frames %u  dropped %u",
                    s->can_state < ARRAY_SIZE(hw) ? hw[s->can_state] : "?", (unsigned)s->can_tx_err,
                    (unsigned)s->can_rx_err, (unsigned)s->can_rx_frames,
                    (unsigned)s->can_tx_dropped);
            LOG_INF("can: kernel clock %u Hz, prescaler %u, %u tq per bit, sample point %u.%u %%",
                    (unsigned)s->can_core_clock_hz, (unsigned)s->can_prescaler,
                    (unsigned)s->can_tq_per_bit, (unsigned)(s->can_sample_point / 10u),
                    (unsigned)(s->can_sample_point % 10u));
            if (s->can_state == DASH_CAN_HW_INIT_FAILED) {
                static const char *const step[] = {"none", "device not ready", "set mode",
                                                   "add filter", "start"};

                LOG_ERR("can: start failed at step '%s', error %d",
                        s->can_init_step < ARRAY_SIZE(step) ? step[s->can_init_step] : "?",
                        (int)s->can_init_err);
            }
        }
        LOG_INF("fresh: analog %d  ethanol %d  lights %d  lights 0x%03x  demo %d  engine %d  alert "
                "%d  eth_lamp %d  screen_alert %d",
                d->analog_state == TCAN_RX_FRESH, d->ethanol_state == TCAN_RX_FRESH,
                d->lights_state == TCAN_RX_FRESH, (unsigned)d->lights,
                (s->flags & DASH_FLAG_DEMO) != 0, (s->extra_valid & DASH_EXTRA_ENGINE) != 0,
                d->ethanol_alert, (int)dash_ethanol_state(d), screen_alert_on());
    }
}

/* Reads one consistent snapshot under the hardware semaphore. */
static dash_read_t read_snapshot(dash_snapshot_t *snap, uint32_t *heartbeat)
{
    dash_read_t r;

    if (!dash_xcore_lock()) {
        return DASH_READ_BUSY;
    }
    sys_cache_data_invd_range(dash_xcore_shared(), sizeof(dash_shared_t)); /* M4 wrote it */
    r = dash_shared_read(dash_xcore_shared(), snap, heartbeat);
    dash_xcore_unlock();
    return r;
}

/*******************************************************
 * Public Function Definitions
 *******************************************************/
int main(void)
{
    const struct device *const display = DEVICE_DT_GET(DT_CHOSEN(zephyr_display));
    const struct device *const ipm = DEVICE_DT_GET(DT_NODELABEL(mailbox));
    dash_link_t link;
    dash_snapshot_t snap;
    uint32_t heartbeat = 0;
    int64_t next_read = 0;
    uint32_t reset_cause = 0;
    const struct device *const wdt = DEVICE_DT_GET(DT_NODELABEL(iwdg1));
    const dash_health_cfg_t health = {
        .count = 2, .min_per_period = {1, 1}, .max_per_period = {10, 4}, .fail_cycles = 2};

    if (!device_is_ready(display)) {
        LOG_ERR("display not ready");
        return 0;
    }

    if (hwinfo_get_reset_cause(&reset_cause) == 0) {
        LOG_INF("boot: last reset cause 0x%x%s", (unsigned)reset_cause,
                (reset_cause & RESET_WATCHDOG) ? " (WATCHDOG)" : "");
        (void)hwinfo_clear_reset_cause();
    }

    dash_xcore_clock_on();

    if (device_is_ready(ipm)) {
        ipm_register_callback(ipm, ipm_cb, NULL);
        ipm_set_enabled(ipm, 1);
    }

    screen_build();
#ifdef DASH_1280
    lv_refr_now(NULL); /* the slow first full frame, before the watchdog runs and the backlight is on */
    panel_start(display);
#endif
    display_blanking_off(display); /* no effect in the 1280 build: panel_start() did it */
    dash_link_init(&link, k_uptime_get_32());
    LOG_INF("boot: UI built, display on at %u ms after kernel start", (unsigned)k_uptime_get_32());

    /* Supervised from here on. If the watchdog cannot start, do not run unsupervised: say so on
     * screen and stop. */
    if (dash_watchdog_start(wdt, &health, WDG_PERIOD_MS, WDG_TIMEOUT_MS,
                            WDT_OPT_PAUSE_HALTED_BY_DBG) < 0) {
        LOG_ERR("watchdog failed to start");
        screen_alert("WATCHDOG\nFAILED");
        for (;;) {
            lv_timer_handler();
            k_msleep(UI_PERIOD_MS);
        }
    }

    for (;;) {
        int64_t now = k_uptime_get();

        if (now >= next_read) {
            dash_read_t r = read_snapshot(&snap, &heartbeat);
            dash_link_state_t state =
                dash_link_update(&link, r == DASH_READ_OK, heartbeat, (uint32_t)now);

            next_read = now + READ_PERIOD_MS;
            dash_watchdog_checkin(ENTITY_READ);

            if (state != l_last_state) {
                static const char *const names[] = {"WAITING", "UP", "LOST"};

                LOG_INF("link %s -> %s", names[l_last_state], names[state]);
                l_last_state = state;
            }

            if (r == DASH_READ_LAYOUT_MISMATCH) {
                /* The two images were built from different layouts: never draw their data. */
                screen_alert("REFLASH\nBOTH CORES");
            } else if (state == DASH_LINK_UP) {
                if (r == DASH_READ_OK) { /* only a good read changes the screen */
                    if (!l_boot_data_logged) {
                        l_boot_data_logged = true;
                        LOG_INF("boot: first data from the M4 shown at %u ms",
                                (unsigned)k_uptime_get_32());
                    }
                    screen_show(&snap, k_uptime_get_32());
                    log_snapshot(&snap);
#ifdef DASH_1280
                    l_night = dash_night(l_night, &snap.display);
                    panel_night(l_night);
#endif
                }
                /* A failed read keeps the last good screen until the link times out. */
            } else if (state == DASH_LINK_LOST) {
                /* Never show stale numbers as live. */
                screen_alert("NO DATA\nCAN CORE LOST");
            }
            /* DASH_LINK_WAITING: the bars are empty and the boxes were never filled. */
        }

#ifdef DASH_SPEED_TEST
        panel_speed_test_frame();
#else
        lv_timer_handler();
#endif
        dash_watchdog_checkin(ENTITY_RENDER);
        if (!l_boot_frame_logged) {
            l_boot_frame_logged = true;
            LOG_INF("boot: first frame drawn at %u ms", (unsigned)k_uptime_get_32());
        }
#ifdef DASH_TEST_HANG_AFTER_MS
        if (k_uptime_get_32() > DASH_TEST_HANG_AFTER_MS) {
            for (;;) {
                /* TEST ONLY: a busy hang. The watchdog must reset the chip. */
            }
        }
#endif
        k_msleep(UI_PERIOD_MS);
    }
    return 0;
}

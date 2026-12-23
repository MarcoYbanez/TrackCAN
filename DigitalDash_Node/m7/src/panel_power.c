/* Power-up of the ET088BA01-GL through the LCD adapter: PCB/LCD_Adapter/docs/firmware-integration.md.
 * There is no power-down sequence: nothing tells the dash that the ignition is going off. */
#include <lvgl.h>

#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/pwm.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#include "dash_view.h"
#include "panel.h"

LOG_MODULE_REGISTER(panel, LOG_LEVEL_INF);

#define VDD_OFF_MS 500 /* the panel must stay off this long after a reset that cut its supply */
#define FADE_STEP_MS 50 /* what dash_backlight_step() expects */

#define USER DT_PATH(zephyr_user)

static const struct gpio_dt_spec l_power = GPIO_DT_SPEC_GET(USER, panel_power_gpios);
static const struct gpio_dt_spec l_reset = GPIO_DT_SPEC_GET(USER, panel_reset_gpios);
static const struct gpio_dt_spec l_standby = GPIO_DT_SPEC_GET(USER, panel_standby_gpios);
static const struct gpio_dt_spec l_fault = GPIO_DT_SPEC_GET(USER, backlight_fault_gpios);
static const struct pwm_dt_spec l_backlight = PWM_DT_SPEC_GET(USER);
static uint8_t l_pct = DASH_BACKLIGHT_NIGHT_PCT; /* start dim and fade up: no flash at night */
static bool l_night;

static int set_backlight(uint8_t pct)
{
    return pwm_set_pulse_dt(&l_backlight, l_backlight.period / 100u * pct);
}

/* Runs from lv_timer_handler(), so also in the main loop that only shows an alert. */
static void fade(lv_timer_t *t)
{
    uint8_t next = dash_backlight_step(l_pct, l_night);

    (void)t;
    if (next != l_pct && set_backlight(next) == 0) {
        l_pct = next;
    }
}

void panel_night(bool night)
{
    l_night = night;
}

void panel_start(const struct device *display)
{
    int err;

    (void)display; /* the LTDC has been scanning since the driver started */
    err = pwm_set_pulse_dt(&l_backlight, 0);
    err = err ? err : gpio_pin_configure_dt(&l_power, GPIO_OUTPUT_INACTIVE);
    err = err ? err : gpio_pin_configure_dt(&l_reset, GPIO_OUTPUT_ACTIVE);
    err = err ? err : gpio_pin_configure_dt(&l_standby, GPIO_OUTPUT_ACTIVE);
    err = err ? err : gpio_pin_configure_dt(&l_fault, GPIO_INPUT);
    if (err) {
        LOG_ERR("panel pins failed (%d), panel left off", err);
        return;
    }
    if (k_uptime_get_32() < VDD_OFF_MS) { /* off since the reset: the adapter pulls the enable low */
        k_msleep(VDD_OFF_MS - k_uptime_get_32());
    }
    gpio_pin_set_dt(&l_power, 1);
    k_msleep(10);
    gpio_pin_set_dt(&l_reset, 0);
    k_msleep(20);
    gpio_pin_set_dt(&l_standby, 0);
    k_msleep(50); /* at least two real frames before the light comes on */
    err = set_backlight(l_pct);
    k_msleep(50);
    if (err || gpio_pin_get_dt(&l_fault) != 0) {
        LOG_ERR("backlight: pwm error %d, driver fault pin %d", err, gpio_pin_get_dt(&l_fault));
    }
    lv_timer_create(fade, FADE_STEP_MS, NULL);
    LOG_INF("panel on at %u ms", (unsigned)k_uptime_get_32());
}

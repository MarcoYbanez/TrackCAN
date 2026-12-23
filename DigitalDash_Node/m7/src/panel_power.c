/* Power-up of the ET088BA01-GL through the LCD adapter: PCB/LCD_Adapter/docs/firmware-integration.md.
 * There is no power-down sequence: nothing tells the dash that the ignition is going off. */
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/pwm.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#include "panel.h"

LOG_MODULE_REGISTER(panel, LOG_LEVEL_INF);

#define VDD_OFF_MS 500 /* the panel must stay off this long after a reset that cut its supply */
#define BACKLIGHT_PCT 100 /* shortcut: fixed, add dimming when the dash knows it is night */

#define USER DT_PATH(zephyr_user)

static const struct gpio_dt_spec l_power = GPIO_DT_SPEC_GET(USER, panel_power_gpios);
static const struct gpio_dt_spec l_reset = GPIO_DT_SPEC_GET(USER, panel_reset_gpios);
static const struct gpio_dt_spec l_standby = GPIO_DT_SPEC_GET(USER, panel_standby_gpios);
static const struct gpio_dt_spec l_fault = GPIO_DT_SPEC_GET(USER, backlight_fault_gpios);
static const struct pwm_dt_spec l_backlight = PWM_DT_SPEC_GET(USER);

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
    err = pwm_set_pulse_dt(&l_backlight, l_backlight.period / 100u * BACKLIGHT_PCT);
    k_msleep(50);
    if (err || gpio_pin_get_dt(&l_fault) != 0) {
        LOG_ERR("backlight: pwm error %d, driver fault pin %d", err, gpio_pin_get_dt(&l_fault));
    }
    LOG_INF("panel on at %u ms", (unsigned)k_uptime_get_32());
}

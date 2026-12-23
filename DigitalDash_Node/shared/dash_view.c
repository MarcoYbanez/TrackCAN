/*******************************************************
 * @file dash_view.c
 * @brief What the dash shows, decided from numbers: lit segments, the boost fill, lamp and box
 * states.
 *******************************************************/

/*******************************************************
 * Includes
 *******************************************************/
#include "dash_view.h"

#include "dash_thresholds.h"

#include <stddef.h>
#include <stdio.h>
#include <string.h>

#define LIGHT_PARKING 0x0200u /* DataLogger_Lights bit 9 */
#define BACKLIGHT_STEP_PCT 4u

/*******************************************************
 * Static Function Definitions
 *******************************************************/
static void limits_none(dash_limits_t *l)
{
    l->alert_low = DASH_LIMIT_NONE_LOW;
    l->warn_low = DASH_LIMIT_NONE_LOW;
    l->warn_high = DASH_LIMIT_NONE_HIGH;
    l->alert_high = DASH_LIMIT_NONE_HIGH;
    l->hysteresis = 0;
}

/* A high limit moved so that it is easier to LEAVE the level, without overflowing the "none"
 * marker. */
static int32_t high_eff(int32_t limit, int32_t hyst, bool inside)
{
    return (inside && limit != DASH_LIMIT_NONE_HIGH) ? limit - hyst : limit;
}

static int32_t low_eff(int32_t limit, int32_t hyst, bool inside)
{
    return (inside && limit != DASH_LIMIT_NONE_LOW) ? limit + hyst : limit;
}

/*******************************************************
 * Public Function Definitions
 *******************************************************/
void dash_config_defaults(dash_config_t *cfg)
{
    cfg->rpm_full_scale = 9000;
    cfg->shift_start_rpm = 5500;
    cfg->shift_end_rpm = 8500;
    cfg->shift_flash_rpm = 8500;
    cfg->boost_max_psi_x10 = 200; /* PLACEHOLDER: 20.0 PSI, the owner sets the real maximum */
    cfg->oil_crit_psi_x10 = DASH_OIL_CRIT_PSI_X10;
    cfg->oil_crit_clear_psi_x10 = DASH_OIL_CRIT_CLEAR_PSI_X10;
    cfg->oil_crit_min_rpm = DASH_OIL_CRIT_MIN_RPM;
    cfg->oil_crit_hold_ms = DASH_OIL_CRIT_HOLD_MS;
    limits_none(&cfg->coolant_degf_x10);
    cfg->coolant_degf_x10.warn_high = DASH_COOLANT_HIGH_X10;
    cfg->coolant_degf_x10.hysteresis = DASH_COOLANT_HYST_X10;
    limits_none(&cfg->oil_temp_degf_x10);
    cfg->oil_temp_degf_x10.warn_high = DASH_OIL_TEMP_HIGH_X10;
    cfg->oil_temp_degf_x10.hysteresis = DASH_OIL_TEMP_HYST_X10;
    limits_none(&cfg->oil_pressure_psi_x10);
    cfg->oil_pressure_psi_x10.warn_low = DASH_OIL_PRESSURE_LOW_X10;
    cfg->oil_pressure_psi_x10.hysteresis = DASH_OIL_PRESSURE_HYST_X10;
    limits_none(&cfg->battery_volts_x10);
    limits_none(&cfg->fuel_pct_x10);
}

uint8_t dash_main_lit(uint16_t rpm, const dash_config_t *cfg)
{
    uint32_t full = cfg->rpm_full_scale;
    uint32_t lit;

    if (full == 0) {
        return 0;
    }
    lit = ((uint32_t)rpm * DASH_MAIN_SEGMENTS + full / 2u) / full;
    return (uint8_t)((lit > DASH_MAIN_SEGMENTS) ? DASH_MAIN_SEGMENTS : lit);
}

uint8_t dash_top_lit(uint16_t rpm, const dash_config_t *cfg)
{
    uint32_t span;
    uint32_t lit;

    if (cfg->shift_end_rpm <= cfg->shift_start_rpm || rpm <= cfg->shift_start_rpm) {
        return 0;
    }
    span = (uint32_t)cfg->shift_end_rpm - cfg->shift_start_rpm;
    /* Segment k (1..16) lights when rpm >= start + k * span / 16. */
    lit = ((uint32_t)(rpm - cfg->shift_start_rpm) * DASH_TOP_SEGMENTS) / span;
    return (uint8_t)((lit > DASH_TOP_SEGMENTS) ? DASH_TOP_SEGMENTS : lit);
}

bool dash_top_flash(uint16_t rpm, const dash_config_t *cfg)
{
    return cfg->shift_flash_rpm != 0 && rpm >= cfg->shift_flash_rpm;
}

uint16_t dash_boost_fill_px(int32_t boost_psi_x10, const dash_config_t *cfg)
{
    int64_t px;

    if (boost_psi_x10 <= 0 || cfg->boost_max_psi_x10 <= 0) {
        return 0;
    }
    if (boost_psi_x10 >= cfg->boost_max_psi_x10) {
        return DASH_BOOST_FILL_W;
    }
    px = ((int64_t)boost_psi_x10 * DASH_BOOST_FILL_W + cfg->boost_max_psi_x10 / 2) /
         cfg->boost_max_psi_x10;
    return (uint16_t)px;
}

dash_lamp_t dash_lamp(bool data_valid, bool condition_active)
{
    if (!data_valid) {
        return DASH_LAMP_NOT_LIT;
    }
    return condition_active ? DASH_LAMP_ACTIVE : DASH_LAMP_NORMAL;
}

bool dash_oil_critical(dash_oil_crit_t *st, uint32_t now_ms, bool analog_valid, bool engine_valid,
                       uint16_t rpm, uint32_t psi_x10, const dash_config_t *cfg)
{
    /* Once active it stays until the pressure is back above the clear level, so it does not flicker
     * at the limit. */
    int64_t limit = st->active ? cfg->oil_crit_clear_psi_x10 : cfg->oil_crit_psi_x10;
    bool cond =
        analog_valid && engine_valid && rpm >= cfg->oil_crit_min_rpm && (int64_t)psi_x10 <= limit;

    if (!cond) {
        st->active = false;
        st->pending = false;
        return false;
    }
    if (!st->pending) {
        st->pending = true;
        st->since_ms = now_ms;
    }
    if ((uint32_t)(now_ms - st->since_ms) >= cfg->oil_crit_hold_ms) {
        st->active = true;
    }
    return st->active;
}

dash_eth_state_t dash_ethanol_state(const struct dash_display *d)
{
    if (d->ethanol_state == TCAN_RX_STALE) {
        return DASH_ETH_STALE;
    }
    if (d->ethanol_state != TCAN_RX_FRESH) {
        return d->ethanol_alert ? DASH_ETH_STALE : DASH_ETH_NO_DATA; /* alert = silent past grace */
    }
    if (d->ethanol_alert || d->ethanol_output_default || !d->ethanol_signal_valid ||
        (d->ethanol_fault_code != 0 && d->ethanol_fault_code != 5)) {
        return DASH_ETH_FAULT;
    }
    if (d->ethanol_dac_warning || d->ethanol_fault_code == 5 || d->ethanol_status_lost ||
        d->ethanol_rx_filter_fault || d->ethanol_rx_overflow || d->ethanol_mcp_reinit) {
        return DASH_ETH_DEGRADED;
    }
    return DASH_ETH_NORMAL;
}

dash_level_t dash_box_level(bool data_valid, int32_t value, const dash_limits_t *lim,
                            dash_level_t prev)
{
    int32_t ah;
    int32_t al;
    int32_t wh;
    int32_t wl;

    if (!data_valid || lim == NULL) {
        return DASH_LEVEL_NO_DATA;
    }

    /* To leave a level a value must come back inside by the hysteresis. */
    ah = high_eff(lim->alert_high, lim->hysteresis, prev == DASH_LEVEL_ALERT);
    al = low_eff(lim->alert_low, lim->hysteresis, prev == DASH_LEVEL_ALERT);
    wh = high_eff(lim->warn_high, lim->hysteresis, prev >= DASH_LEVEL_WARNING);
    wl = low_eff(lim->warn_low, lim->hysteresis, prev >= DASH_LEVEL_WARNING);

    if ((lim->alert_high != DASH_LIMIT_NONE_HIGH && value >= ah) ||
        (lim->alert_low != DASH_LIMIT_NONE_LOW && value <= al)) {
        return DASH_LEVEL_ALERT;
    }
    if ((lim->warn_high != DASH_LIMIT_NONE_HIGH && value >= wh) ||
        (lim->warn_low != DASH_LIMIT_NONE_LOW && value <= wl)) {
        return DASH_LEVEL_WARNING;
    }
    return DASH_LEVEL_NORMAL;
}

bool dash_box_value_fits(int32_t value, int32_t max_value)
{
    return value >= -99 && value <= max_value;
}

bool dash_fmt_tenths(char *buf, size_t size, int32_t v_x10, size_t max_chars)
{
    uint32_t a = (v_x10 < 0) ? (uint32_t)(-(int64_t)v_x10) : (uint32_t)v_x10;
    int n;

    if (size < 3) {
        return false;
    }
    n = snprintf(buf, size, "%s%u.%u", (v_x10 < 0) ? "-" : "", (unsigned)(a / 10u),
                 (unsigned)(a % 10u));
    if (n < 0 || (size_t)n >= size || strlen(buf) > max_chars) {
        (void)snprintf(buf, size, "--");
        return false;
    }
    return true;
}

uint32_t dash_kmh_x100_to_mph_x10(uint32_t kmh_x100)
{
    /* 1 km/h = 0.621371 mph, so mph x10 = km/h x100 * 0.621371 / 10 = kmh_x100 * 62137 / 1,000,000.
     */
    return (uint32_t)(((uint64_t)kmh_x100 * 62137u + 500000u) / 1000000u);
}

uint32_t dash_ethanol_box_rgb(dash_eth_state_t st)
{
    switch (st) {
    case DASH_ETH_DEGRADED:
        return 0xFFB300u;
    case DASH_ETH_FAULT:
        return 0xFF2A2Au;
    case DASH_ETH_STALE:
        return 0xB266FFu;
    default:
        return 0u;
    }
}

bool dash_ethanol_box_on(dash_eth_state_t st, uint32_t now_ms)
{
    return (st != DASH_ETH_STALE && st != DASH_ETH_FAULT) || ((now_ms >> 9) & 1u) == 0u;
}

bool dash_night(bool was, const struct dash_display *d)
{
    return d->lights_state == TCAN_RX_FRESH ? (d->lights & LIGHT_PARKING) != 0 : was;
}

uint8_t dash_backlight_step(uint8_t pct, bool night)
{
    uint8_t want = night ? DASH_BACKLIGHT_NIGHT_PCT : DASH_BACKLIGHT_DAY_PCT;

    if (pct < want) {
        return want - pct > BACKLIGHT_STEP_PCT ? pct + BACKLIGHT_STEP_PCT : want;
    }
    return pct - want > BACKLIGHT_STEP_PCT ? pct - BACKLIGHT_STEP_PCT : want;
}

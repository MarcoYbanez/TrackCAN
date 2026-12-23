/*******************************************************
 * @file dash_view.h
 * @brief What the dash shows, decided from numbers: lit segments, the boost fill, lamp and box
 * states.
 *
 * Hardware and LVGL independent, so every rule is tested on the host. Every threshold lives in
 * dash_config_t, a set of VARIABLES the owner can change after real driving experience (TCAN-5).
 * The limits come from dash_thresholds.h.
 *
 * Rules that never change:
 *  - Missing or stale data is never shown as normal: a box shows NO DATA, a lamp is dimmed.
 *  - Values are in tenths (0.1 units) where a fraction matters.
 *******************************************************/
#ifndef DASH_VIEW_H
#define DASH_VIEW_H

/*******************************************************
 * Includes
 *******************************************************/
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "dash.h"

/*******************************************************
 * Macros
 *******************************************************/
#define DASH_MAIN_SEGMENTS 60u /* the main RPM bar */
#define DASH_TOP_SEGMENTS 16u  /* the shift lights */
#define DASH_BOOST_FILL_W 161u /* pixels of the boost fill (dash_bg_layout.json: boost_fill) */

/* "No limit" markers for a gauge box. */
#define DASH_LIMIT_NONE_HIGH INT32_MAX
#define DASH_LIMIT_NONE_LOW INT32_MIN

/*******************************************************
 * Type Definitions
 *******************************************************/
typedef enum {
    DASH_LEVEL_NO_DATA = 0, /* missing or stale */
    DASH_LEVEL_NORMAL,
    DASH_LEVEL_WARNING,
    DASH_LEVEL_ALERT,
} dash_level_t;

typedef enum {
    DASH_LAMP_NOT_LIT = 0, /* dimmed cyan: no data, or not monitored */
    DASH_LAMP_NORMAL,      /* cyan: monitored and healthy */
    DASH_LAMP_ACTIVE,      /* red: the condition is active */
} dash_lamp_t;

/* Limits for one gauge box. A value at or beyond a limit is in that level. */
typedef struct {
    int32_t alert_low;
    int32_t warn_low;
    int32_t warn_high;
    int32_t alert_high;
    int32_t hysteresis; /* how far back inside a limit a value must come to leave the level */
} dash_limits_t;

typedef struct {
    /* Main RPM bar: 60 segments evenly over 0 to rpm_full_scale. */
    uint16_t rpm_full_scale;
    /* Shift lights: 16 segments evenly over shift_start_rpm to shift_end_rpm. */
    uint16_t shift_start_rpm;
    uint16_t shift_end_rpm;
    uint16_t shift_flash_rpm; /* at or above this, all 16 flash */
    /* Boost: a full bar means this boost, in tenths of a PSI. */
    int32_t boost_max_psi_x10;
    /* Full-screen low oil pressure error (see dash_thresholds.h). */
    int32_t oil_crit_psi_x10;       /* at or below this, with the engine running */
    int32_t oil_crit_clear_psi_x10; /* once active, stays until the pressure is above this */
    uint16_t oil_crit_min_rpm;      /* "engine running" */
    uint32_t oil_crit_hold_ms;      /* must hold this long before it fires */
    /* Gauge boxes (values in tenths: degF, PSI, volts, percent). */
    dash_limits_t coolant_degf_x10;
    dash_limits_t oil_temp_degf_x10;
    dash_limits_t oil_pressure_psi_x10;
    dash_limits_t battery_volts_x10;
    dash_limits_t fuel_pct_x10;
} dash_config_t;

/*******************************************************
 * Public Function Prototypes
 *******************************************************/

/* Defaults: the scale and shift range from the design, and the gauge limits in dash_thresholds.h.
 * Battery and fuel have no limit here (the car's own lamps drive them). */
void dash_config_defaults(dash_config_t *cfg);

/* Segments lit on the main bar: round(rpm * 60 / full scale), 0 to 60. */
uint8_t dash_main_lit(uint16_t rpm, const dash_config_t *cfg);

/* Segments lit on the shift lights: 0 at or below the start, 16 at or above the end. */
uint8_t dash_top_lit(uint16_t rpm, const dash_config_t *cfg);

/* True when all 16 shift lights should flash. */
bool dash_top_flash(uint16_t rpm, const dash_config_t *cfg);

/* Width in pixels of the boost fill, 0 to 161. Empty at 0 PSI or in vacuum, full at the maximum. */
uint16_t dash_boost_fill_px(int32_t boost_psi_x10, const dash_config_t *cfg);

/* Lamp state. A lamp that cannot be judged is dimmed, never normal. */
dash_lamp_t dash_lamp(bool data_valid, bool condition_active);

/* Backlight dimming (1280x480 panel). Starting values: tune both on the real panel, in the car. */
#define DASH_BACKLIGHT_DAY_PCT 100u
#define DASH_BACKLIGHT_NIGHT_PCT 20u

/* Night = the car's parking lights are on. Without fresh lamp data the last answer (`was`) is kept, so
 * a lost Datalogger neither blinds the driver at night nor darkens the dash by day. */
bool dash_night(bool was, const struct dash_display *d);

/* The next brightness on the way to the day or night level. Call every 50 ms: the full fade takes 1 s. */
uint8_t dash_backlight_step(uint8_t pct, bool night);

/* What the ethanol box shows (TCAN-57). Priority STALE > FAULT > DEGRADED > NORMAL.
 *  NO_DATA   nothing received yet and still inside the boot grace period (box unchanged).
 *  STALE     no Ethanol_Data frames: went silent, or never appeared after the grace period.
 *  FAULT     the Node says the value is not a measurement or not trustworthy: Critical, the E85
 *            default is being sent, SignalValid = 0, or a fault code 1-4 or 6.
 *  DEGRADED  non-critical advisory: DAC warning, watchdog-reset code (5), RX filter fallback,
 *            receive overflow, MCP re-init, or the heartbeat (the only carrier of these) lost.
 *  NORMAL    everything else.
 * The full-screen error is not used for any of them (alert policy, 2026-11-22). */
typedef enum {
    DASH_ETH_NO_DATA = 0,
    DASH_ETH_NORMAL,
    DASH_ETH_DEGRADED,
    DASH_ETH_FAULT,
    DASH_ETH_STALE,
} dash_eth_state_t;

dash_eth_state_t dash_ethanol_state(const struct dash_display *d);

/* Ethanol states on the existing ethanol box (owner, 2026-12-21: no lamp, no icon): the accent bar and
 * thin border colour, 0xRRGGBB. NORMAL and NO_DATA return 0: the box looks as it always did. */
uint32_t dash_ethanol_box_rgb(dash_eth_state_t st);

/* False for the "off" half of a flash. FAULT and STALE flash, 512 ms on / 512 ms off, from bit 9 of
 * the uptime in ms so it survives the 49 day wrap. Every other state is steady (true). */
bool dash_ethanol_box_on(dash_eth_state_t st, uint32_t now_ms);

/* Gauge box level with hysteresis. `prev` is the level shown last time. */
dash_level_t dash_box_level(bool data_valid, int32_t value, const dash_limits_t *lim,
                            dash_level_t prev);

/* True when a value prints in a 3 character gauge box (-99 .. max_value). Anything else shows "--".
 */
bool dash_box_value_fits(int32_t value, int32_t max_value);

/* Writes a tenths value as text ("14.2", "-8.5"). Returns false and writes "--" if the text is
 * longer than max_chars (it would wrap in its box) or the buffer is too small. */
bool dash_fmt_tenths(char *buf, size_t size, int32_t v_x10, size_t max_chars);

/* State of the full-screen low oil pressure error. Start zeroed. */
typedef struct {
    bool active;
    bool pending;      /* the condition holds, the hold time is running */
    uint32_t since_ms; /* when it started to hold */
} dash_oil_crit_t;

/*
 * True while the full-screen low oil pressure error must be shown. Call with every fresh snapshot.
 * It needs fresh analog data and a REAL engine measurement (engine_valid), so a stale or missing
 * value never raises it, and key-on with the engine off (0 psi, rpm 0) never raises it. Wrap-safe
 * in time.
 */
bool dash_oil_critical(dash_oil_crit_t *st, uint32_t now_ms, bool analog_valid, bool engine_valid,
                       uint16_t rpm, uint32_t psi_x10, const dash_config_t *cfg);

/* km/h in hundredths to mph in tenths, rounded. */
uint32_t dash_kmh_x100_to_mph_x10(uint32_t kmh_x100);

#endif /* DASH_VIEW_H */

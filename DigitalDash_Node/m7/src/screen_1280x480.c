/* The 8.8" 1280x480 panel: UI/DigitalDash_1280x480, S2000 style or blue (DASH1280_BLUE). */
#include "dash1280.h"
#include "screen.h"

void screen_build(void)
{
    static const dash_snapshot_t none; /* nothing valid */

    dash1280_create(lv_screen_active());
    dash1280_update(&none, true, 0); /* the no-data picture until the M4's first snapshot */
}

void screen_show(const dash_snapshot_t *s, uint32_t now_ms)
{
    dash1280_update(s, true, now_ms); /* main.c raises the link alert itself */
}

void screen_alert(const char *text)
{
    dash1280_alert(text);
}

bool screen_alert_on(void)
{
    return dash1280_alert_on();
}

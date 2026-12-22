/* Shared by the two layouts: the view model (what to show) and a few drawing helpers. */
#ifndef DASH1280_COMMON_H
#define DASH1280_COMMON_H

#include "dash1280.h"

#define C_RED 0xFF1A1Au
#define C_AMBER 0xFFB300u
#define C_CYAN 0x00E0FFu

#define ZONE_AMBER_RPM 6600 /* same zones as today's bar: 44 of 60 segments, then 6, then 10 */
#define ZONE_RED_RPM 7500
#define FLASH_MS 125 /* shift light flash half period, as main.c */

#define LAMP_COUNT 7

/* The same state main.c keeps between snapshots. */
typedef struct {
    dash_config_t cfg;
    dash_level_t coolant_lvl, oil_t_lvl, oil_p_lvl, fuel_lvl;
    dash_oil_crit_t oil_crit;
} vm_state_t;

typedef struct {
    char speed[8], boost[12], coolant[8], oil_t[8], oil_p[8], afr[12], eth[8], batt[12], fuel[8];
    bool coolant_warn, oil_t_warn, oil_p_warn, fuel_warn;
    int32_t coolant_f, fuel_pct; /* -1000 when there is no data */
    int32_t rpm;                 /* -1 when rpm is not a real measurement */
    uint16_t boost_px;           /* 0 to DASH_BOOST_FILL_W */
    dash_lamp_t lamp[LAMP_COUNT]; /* CEL OIL BAT TMP TC CAN GPS */
    bool gps_searching; /* lamp GPS is active only because there is no fix yet, not a fault */
    dash_lamp_t turn_l, turn_r, high_beam;
    dash_eth_state_t eth_st;
    bool eth_on;
    bool shift_flash_off; /* true in the dark half of the shift flash */
    bool demo;
    const char *alert; /* full-screen alert text, NULL for none */
} vm_t;

void vm_init(vm_state_t *st);
void vm_update(vm_state_t *st, vm_t *vm, const dash_snapshot_t *s, bool link_ok, uint32_t now_ms);

/* A plain rectangle, no theme styling. */
lv_obj_t *ui_rect(lv_obj_t *parent, int x, int y, int w, int h, uint32_t bg);
lv_obj_t *ui_label(lv_obj_t *parent, int x, int y, int w, const lv_font_t *font, uint32_t rgb,
                   lv_text_align_t align, const char *text);
/* Anti-aliased convex quad as a recolourable A8 image. Points are screen pixels, in order round. */
lv_obj_t *ui_quad(lv_obj_t *parent, const float pt[4][2]);

/* Setters that invalidate only on a change. */
void ui_text(lv_obj_t *label, const char *text);
void ui_text_color(lv_obj_t *label, uint32_t rgb);
void ui_quad_color(lv_obj_t *q, uint32_t rgb);
void ui_bg(lv_obj_t *o, uint32_t rgb);
void ui_border(lv_obj_t *o, uint32_t rgb);
void ui_show(lv_obj_t *o, bool on);

/* A lamp: dim outline (not lit), filled with `ok_rgb` (healthy) or red (active). */
lv_obj_t *ui_lamp(lv_obj_t *parent, int x, int y, int w, int h, const lv_font_t *font, int index);
void ui_lamp_set(lv_obj_t *lamp, dash_lamp_t st, uint32_t ok_rgb, uint32_t dim_rgb);

/* The ethanol accent: thin border and top bar on the tile (dash_eth_box.c, scaled up). */
lv_obj_t *ui_eth_frame(lv_obj_t *tile, int bar_h);
void ui_eth_set(lv_obj_t *frame, dash_eth_state_t st, bool on);

/* Demo frame and badge, and the full-screen alert. Create last: they sit on top. */
typedef struct {
    lv_obj_t *frame, *badge, *alert, *alert_text;
} overlay_t;
void overlay_create(overlay_t *o, lv_obj_t *screen, int badge_x, int badge_y,
                    const lv_font_t *badge_font, const lv_font_t *alert_font);
void overlay_set(const overlay_t *o, const vm_t *vm);

#endif

/*******************************************************
 * @file dash_eth_box.c
 * @brief See dash_eth_box.h.
 *******************************************************/
#include "dash_eth_box.h"

#define BAR_H 4

/* The frame is the tile's only child, made on first use. */
static lv_obj_t *frame_of(lv_obj_t *tile)
{
    lv_obj_t *f = lv_obj_get_child(tile, 0);

    if (f == NULL) {
        f = lv_obj_create(tile);
        lv_obj_remove_style_all(f);
        lv_obj_set_size(f, lv_pct(100), lv_pct(100));
        lv_obj_set_style_radius(f, 3, 0);
        lv_obj_set_style_border_width(f, 1, 0);
        lv_obj_set_style_border_opa(f, 110, 0);
        lv_obj_t *bar = lv_obj_create(f);
        lv_obj_remove_style_all(bar);
        lv_obj_set_size(bar, lv_pct(100), BAR_H);
        lv_obj_set_style_bg_opa(bar, LV_OPA_COVER, 0);
    }
    return f;
}

void dash_eth_box_show(lv_obj_t *tile, dash_eth_state_t st, uint32_t now_ms)
{
    uint32_t rgb = dash_ethanol_box_rgb(st);
    lv_obj_t *f = frame_of(tile);

    if (rgb == 0u || !dash_ethanol_box_on(st, now_ms)) {
        lv_obj_add_flag(f, LV_OBJ_FLAG_HIDDEN);
        return;
    }
    lv_obj_set_style_border_color(f, lv_color_hex(rgb), 0);
    lv_obj_set_style_bg_color(lv_obj_get_child(f, 0), lv_color_hex(rgb), 0);
    lv_obj_remove_flag(f, LV_OBJ_FLAG_HIDDEN);
}

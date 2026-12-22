/*******************************************************
 * @file dash_eth_box.c
 * @brief See dash_eth_box.h.
 *******************************************************/
#include "dash_eth_box.h"

#define BORDER_W 2

void dash_eth_box_show(lv_obj_t *tile, lv_obj_t *label, dash_eth_state_t st, uint32_t now_ms)
{
    uint32_t rgb = dash_ethanol_box_rgb(st);
    bool lit = rgb != 0u && dash_ethanol_box_on(st, now_ms);

    lv_obj_set_style_border_width(tile, lit ? BORDER_W : 0, 0);
    lv_obj_set_style_border_color(tile, lv_color_hex(rgb), 0);
    lv_obj_set_style_border_opa(tile, LV_OPA_COVER, 0);
    /* USER_1 on this label is the export's red text (0xFF1A1A). */
    if (st == DASH_ETH_FAULT) {
        lv_obj_add_state(label, LV_STATE_USER_1);
    } else {
        lv_obj_remove_state(label, LV_STATE_USER_1);
    }
}

/*******************************************************
 * @file dash_eth_lamp.c
 * @brief See dash_eth_lamp.h.
 *******************************************************/
#include "dash_eth_lamp.h"

#define LAMP_W 21
#define LAMP_H 14
#define DROP_W 9
#define DROP_H 10

/* The dim look is what the background image draws behind the other lamps (measured in
 * dash_bg2.png): fill (10,15,23) and a 1 pixel edge (23,32,44). */
#define DIM_FILL 0x0A0F17u
#define DIM_EDGE 0x17202Cu

/* Fuel drop, 9x10, 8 bit alpha (255 = solid), 90 bytes. Recoloured at draw time like the lamp icons. */
#define X 255
static const uint8_t l_drop_map[DROP_W * DROP_H] = {
    0, 0, 0, 0, X, 0, 0, 0, 0,
    0, 0, 0, 0, X, 0, 0, 0, 0,
    0, 0, 0, X, X, X, 0, 0, 0,
    0, 0, 0, X, X, X, 0, 0, 0,
    0, 0, X, X, X, X, X, 0, 0,
    0, X, X, X, X, X, X, X, 0,
    0, X, X, X, X, X, X, X, 0,
    0, X, X, X, X, X, X, X, 0,
    0, 0, X, X, X, X, X, 0, 0,
    0, 0, 0, X, X, X, 0, 0, 0,
};
#undef X

static const lv_image_dsc_t l_drop = {
    .header.magic = LV_IMAGE_HEADER_MAGIC,
    .header.cf = LV_COLOR_FORMAT_A8,
    .header.w = DROP_W,
    .header.h = DROP_H,
    .header.stride = DROP_W,
    .data_size = sizeof(l_drop_map),
    .data = l_drop_map,
};

lv_obj_t *dash_eth_lamp_create(lv_obj_t *parent, int32_t x, int32_t y)
{
    lv_obj_t *o = lv_obj_create(parent);
    lv_obj_t *drop;

    if (o == NULL) {
        return NULL;
    }
    lv_obj_remove_style_all(o);
    lv_obj_set_size(o, LAMP_W, LAMP_H);
    lv_obj_set_pos(o, x, y);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_bg_color(o, lv_color_hex(DIM_FILL), 0);
    lv_obj_set_style_bg_opa(o, LV_OPA_COVER, 0);
    lv_obj_set_style_border_width(o, 1, 0);
    lv_obj_set_style_border_color(o, lv_color_hex(DIM_EDGE), 0);
    lv_obj_set_style_border_opa(o, LV_OPA_COVER, 0);

    drop = lv_image_create(o);
    if (drop == NULL) {
        lv_obj_delete(o);
        return NULL;
    }
    lv_image_set_src(drop, &l_drop);
    lv_obj_align(drop, LV_ALIGN_CENTER, 0, 0);
    lv_obj_set_style_image_recolor_opa(drop, LV_OPA_COVER, 0);
    lv_obj_set_style_image_opa(drop, LV_OPA_TRANSP, 0); /* dim: no drop, only the outline */
    return o;
}

void dash_eth_lamp_show(lv_obj_t *lamp, dash_eth_state_t st, uint32_t now_ms)
{
    uint32_t rgb = dash_ethanol_lamp_rgb(st);
    lv_obj_t *drop = lv_obj_get_child(lamp, 0);
    bool lit = rgb != 0u && dash_ethanol_lamp_on(st, now_ms);

    lv_obj_set_style_border_color(lamp, lv_color_hex(lit ? rgb : DIM_EDGE), 0);
    lv_obj_set_style_image_recolor(drop, lv_color_hex(lit ? rgb : DIM_EDGE), 0);
    lv_obj_set_style_image_opa(drop, lit ? LV_OPA_COVER : LV_OPA_TRANSP, 0);
}

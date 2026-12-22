#include "lamps.h"

#define C_NO_DATA 0x3A424E
#define C_TURN 0x22E05A
#define C_BEAM 0x2F7BFF

static const struct {
    int index; /* in vm_t.lamp */
    const char *name;
} strip[STRIP_N] = {{LAMP_ENGINE, "ENGINE"}, {LAMP_OIL, "OIL"}, {LAMP_CAN, "CAN"}, {LAMP_GPS, "GPS"}};

static lv_obj_t *clear_box(lv_obj_t *parent, int x, int y, int w, int h)
{
    lv_obj_t *o = ui_rect(parent, x, y, w, h, 0);

    lv_obj_set_style_bg_opa(o, LV_OPA_TRANSP, 0);
    return o;
}

/* Turn arrow, 60x44. `dir` is -1 for left, 1 for right. */
static lv_obj_t *arrow_create(lv_obj_t *scr, int x, int y, int dir)
{
    lv_obj_t *o = clear_box(scr, x, y, 60, 44);
    float tip = 30 + dir * 30, neck = 30 + dir * 2, tail = 30 - dir * 28;
    const float head[4][2] = {{tip, 22}, {neck, 0}, {neck, 44}, {neck, 44}};
    const float shaft[4][2] = {{neck + dir * 2, 12}, {tail, 12}, {tail, 32}, {neck + dir * 2, 32}};

    ui_quad(o, head);
    ui_quad(o, shaft);
    return o;
}

/* The usual high beam symbol: five level rays, then the lamp with its round side to the right. */
static lv_obj_t *beam_create(lv_obj_t *scr, int x, int y)
{
    lv_obj_t *o = clear_box(scr, x, y, 60, 36);

    for (int i = 0; i < 5; i++) {
        ui_rect(o, 0, i * 8, 26, 4, 0);
    }
    lv_obj_t *half = clear_box(o, 32, 0, 28, 36); /* clips the left end of the pill */
    lv_obj_set_style_radius(ui_rect(half, -20, 0, 48, 36, 0), 18, 0);
    return o;
}

static void tint(lv_obj_t *o, uint32_t rgb)
{
    ui_bg(o, rgb);
    ui_quad_color(o, rgb);
    for (uint32_t i = 0; i < lv_obj_get_child_count(o); i++) {
        tint(lv_obj_get_child(o, i), rgb);
    }
}

/* Off is hidden; no data stays as a grey shape, so it never looks like "off". */
static void telltale_set(lv_obj_t *o, dash_lamp_t s, uint32_t rgb)
{
    tint(o, s == DASH_LAMP_ACTIVE ? rgb : C_NO_DATA);
    ui_show(o, s != DASH_LAMP_NORMAL);
}

/* A healthy lamp is hidden, an active one is red, or amber when it is not a fault. No data stays an
 * outline. */
static void strip_set(lv_obj_t *o, dash_lamp_t s, bool amber)
{
    bool on = s == DASH_LAMP_ACTIVE;
    uint32_t rgb = amber ? C_AMBER : C_RED;

    ui_bg(o, on ? rgb : 0x000000);
    ui_border(o, on ? rgb : C_NO_DATA);
    ui_text_color(lv_obj_get_child(o, 0), !on ? 0x6A7482 : amber ? 0x000000 : 0xFFFFFF);
    ui_show(o, s != DASH_LAMP_NORMAL);
}

void lamps_create(lamps_t *l, lv_obj_t *scr, int strip_x, int strip_y, int strip_h,
                  const lv_font_t *font, int arrow_y, int beam_x, int beam_y)
{
    for (int i = 0; i < STRIP_N; i++) {
        lv_obj_t *o = ui_rect(scr, strip_x + i * 108, strip_y, 100, strip_h, 0x000000);

        lv_obj_set_style_radius(o, 5, 0);
        lv_obj_set_style_border_width(o, 2, 0);
        lv_obj_align(ui_label(o, 0, 0, 100, font, 0, LV_TEXT_ALIGN_CENTER, strip[i].name),
                     LV_ALIGN_CENTER, 0, 0);
        l->strip[i] = o;
    }
    l->beam = beam_create(scr, beam_x, beam_y);
    l->turn_l = arrow_create(scr, 16, arrow_y, -1);
    l->turn_r = arrow_create(scr, 1204, arrow_y, 1);
}

void lamps_set(const lamps_t *l, const vm_t *vm)
{
    for (int i = 0; i < STRIP_N; i++) {
        strip_set(l->strip[i], vm->lamp[strip[i].index],
                  strip[i].index == LAMP_GPS && vm->gps_searching);
    }
    telltale_set(l->turn_l, vm->turn_l, C_TURN);
    telltale_set(l->turn_r, vm->turn_r, C_TURN);
    telltale_set(l->beam, vm->high_beam, C_BEAM);
}

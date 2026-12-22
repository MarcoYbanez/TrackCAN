#include <math.h>
#include <string.h>

#include "common.h"

#define LIGHT_CHECK_ENGINE 0x0001u
#define LIGHT_OIL_WARNING 0x0002u
#define LIGHT_LEFT_TURN 0x0004u
#define LIGHT_RIGHT_TURN 0x0008u
#define LIGHT_FUEL_LOW 0x0020u
#define LIGHT_HIGH_BEAM 0x0080u
#define LIGHT_CHARGE_WARNING 0x0100u

void vm_init(vm_state_t *st)
{
    memset(st, 0, sizeof(*st));
    dash_config_defaults(&st->cfg);
}

static void whole(char *buf, size_t n, bool valid, int32_t v, int32_t max, const char *fmt)
{
    if (valid && dash_box_value_fits(v, max)) {
        lv_snprintf(buf, n, fmt, (int)v);
    } else {
        lv_snprintf(buf, n, "--");
    }
}

static void tenths(char *buf, size_t n, bool valid, int32_t v_x10, size_t max_chars)
{
    if (!valid || !dash_fmt_tenths(buf, n, v_x10, max_chars)) {
        lv_snprintf(buf, n, "--");
    }
}

/* Same rules as show_snapshot() in DigitalDash_Node/m7/src/main.c.
 * shortcut: a copy, because main.c is not touched until the owner picks a layout; main.c should then
 * call this instead. */
void vm_update(vm_state_t *st, vm_t *vm, const dash_snapshot_t *s, bool link_ok, uint32_t now_ms)
{
    const struct dash_display *d = &s->display;
    bool analog = d->analog_state == TCAN_RX_FRESH;
    bool oil_fresh = d->oil_pressure_state == TCAN_RX_FRESH;
    bool lights = d->lights_state == TCAN_RX_FRESH;
    bool engine = (s->extra_valid & DASH_EXTRA_ENGINE) != 0;
    int32_t oil_t = d->oil_temp_degf_x10 / 10;
    int32_t coolant = d->coolant_temp_degf_x10 / 10;
    int32_t fuel = (int32_t)(d->fuel_level_pct_x10 / 10u);

    /* The limits are in tenths, so pass tenths. main.c passes whole degrees for coolant and oil
     * temperature, so today's firmware never turns those two boxes red (found in TCAN-76). */
    st->coolant_lvl = dash_box_level(analog, d->coolant_temp_degf_x10, &st->cfg.coolant_degf_x10,
                                     st->coolant_lvl);
    st->oil_t_lvl = dash_box_level(analog, d->oil_temp_degf_x10, &st->cfg.oil_temp_degf_x10,
                                   st->oil_t_lvl);
    st->oil_p_lvl = dash_box_level(oil_fresh, (int32_t)d->oil_pressure_psi_x10,
                                   &st->cfg.oil_pressure_psi_x10, st->oil_p_lvl);
    st->fuel_lvl = dash_box_level(analog, d->fuel_level_pct_x10, &st->cfg.fuel_pct_x10, st->fuel_lvl);
    if (lights && (d->lights & LIGHT_FUEL_LOW)) {
        st->fuel_lvl = DASH_LEVEL_ALERT;
    }
    vm->coolant_warn = st->coolant_lvl >= DASH_LEVEL_WARNING;
    vm->oil_t_warn = st->oil_t_lvl >= DASH_LEVEL_WARNING;
    vm->oil_p_warn = st->oil_p_lvl >= DASH_LEVEL_WARNING;
    vm->fuel_warn = st->fuel_lvl >= DASH_LEVEL_WARNING;

    whole(vm->coolant, sizeof(vm->coolant), analog, coolant, 999, "%d");
    whole(vm->oil_t, sizeof(vm->oil_t), analog, oil_t, 999, "%d");
    whole(vm->oil_p, sizeof(vm->oil_p), oil_fresh, (int32_t)(d->oil_pressure_psi_x10 / 10u), 999,
          "%d");
    whole(vm->fuel, sizeof(vm->fuel), analog, fuel, 999, "%d");
    whole(vm->eth, sizeof(vm->eth), d->ethanol_state == TCAN_RX_FRESH, d->ethanol_pct, 99, "E%d");
    whole(vm->speed, sizeof(vm->speed), (s->extra_valid & DASH_EXTRA_SPEED) != 0,
          (int32_t)(dash_kmh_x100_to_mph_x10(s->speed_kmh_x100) / 10u), 999, "%d");
    tenths(vm->batt, sizeof(vm->batt), (s->extra_valid & DASH_EXTRA_BATTERY) != 0,
           s->battery_volts_x10, 4);
    tenths(vm->afr, sizeof(vm->afr), (s->extra_valid & DASH_EXTRA_AFR) != 0, s->afr_x10, 4);
    tenths(vm->boost, sizeof(vm->boost), (s->extra_valid & DASH_EXTRA_BOOST) != 0, s->boost_psi_x10,
           5);
    vm->coolant_f = analog ? coolant : -1000;
    vm->fuel_pct = analog ? fuel : -1000;
    vm->rpm = engine ? s->rpm : -1;
    vm->boost_px = strcmp(vm->boost, "--") ? dash_boost_fill_px(s->boost_psi_x10, &st->cfg) : 0;

    vm->lamp[0] = dash_lamp(lights, lights && (d->lights & LIGHT_CHECK_ENGINE));
    vm->lamp[1] = dash_lamp(lights, lights && (d->lights & LIGHT_OIL_WARNING));
    vm->lamp[2] = dash_lamp(lights, lights && (d->lights & LIGHT_CHARGE_WARNING));
    vm->lamp[3] = vm->lamp[4] = DASH_LAMP_NOT_LIT;
    vm->lamp[5] = dash_lamp(
        (s->extra_valid & DASH_EXTRA_CAN) != 0 && s->can_state != DASH_CAN_HW_UNKNOWN,
        s->can_state == DASH_CAN_HW_PASSIVE || s->can_state == DASH_CAN_HW_BUS_OFF ||
            s->can_state == DASH_CAN_HW_STOPPED || s->can_state == DASH_CAN_HW_INIT_FAILED);

    vm->lamp[6] = dash_lamp(d->gps_state == TCAN_RX_FRESH, d->gps_status != 3); /* 3 = Ok */
    vm->gps_searching = d->gps_status == 1 || d->gps_status == 2; /* Starting, NoFix */
    vm->turn_l = dash_lamp(lights, lights && (d->lights & LIGHT_LEFT_TURN));
    vm->turn_r = dash_lamp(lights, lights && (d->lights & LIGHT_RIGHT_TURN));
    vm->high_beam = dash_lamp(lights, lights && (d->lights & LIGHT_HIGH_BEAM));

    vm->eth_st = dash_ethanol_state(d);
    vm->eth_on = dash_ethanol_box_on(vm->eth_st, now_ms);
    vm->shift_flash_off =
        engine && dash_top_flash(s->rpm, &st->cfg) && ((now_ms / FLASH_MS) & 1u) != 0u;
    vm->demo = (s->flags & DASH_FLAG_DEMO) != 0;

    vm->alert = dash_oil_critical(&st->oil_crit, now_ms, oil_fresh, engine, s->rpm,
                                  d->oil_pressure_psi_x10, &st->cfg)
                    ? "LOW OIL\nPRESSURE"
                    : NULL;
    if (!link_ok) {
        vm->alert = "NO DATA\nCAN CORE LOST";
    }
}

/*******************************************************
 * Drawing helpers
 *******************************************************/
lv_obj_t *ui_rect(lv_obj_t *parent, int x, int y, int w, int h, uint32_t bg)
{
    lv_obj_t *o = lv_obj_create(parent);

    lv_obj_remove_style_all(o);
    lv_obj_set_pos(o, x, y);
    lv_obj_set_size(o, w, h);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_bg_color(o, lv_color_hex(bg), 0);
    lv_obj_set_style_bg_opa(o, LV_OPA_COVER, 0);
    return o;
}

lv_obj_t *ui_label(lv_obj_t *parent, int x, int y, int w, const lv_font_t *font, uint32_t rgb,
                   lv_text_align_t align, const char *text)
{
    lv_obj_t *l = lv_label_create(parent);

    lv_obj_remove_style_all(l);
    lv_obj_set_pos(l, x, y);
    lv_obj_set_width(l, w);
    lv_obj_set_style_text_font(l, font, 0);
    lv_obj_set_style_text_color(l, lv_color_hex(rgb), 0);
    lv_obj_set_style_text_align(l, align, 0);
    lv_label_set_text(l, text);
    return l;
}

/* 4x4 supersampled coverage. */
lv_obj_t *ui_quad(lv_obj_t *parent, const float pt[4][2])
{
    float x0 = pt[0][0], x1 = x0, y0 = pt[0][1], y1 = y0;

    for (int i = 1; i < 4; i++) {
        x0 = fminf(x0, pt[i][0]);
        x1 = fmaxf(x1, pt[i][0]);
        y0 = fminf(y0, pt[i][1]);
        y1 = fmaxf(y1, pt[i][1]);
    }
    int ox = (int)floorf(x0), oy = (int)floorf(y0);
    int w = (int)ceilf(x1) - ox, h = (int)ceilf(y1) - oy;
    lv_draw_buf_t *buf = lv_draw_buf_create(w, h, LV_COLOR_FORMAT_A8, 0);

    LV_ASSERT_MALLOC(buf);
    for (int y = 0; y < h; y++) {
        for (int x = 0; x < w; x++) {
            int hit = 0;

            for (int s = 0; s < 16; s++) {
                float px = ox + x + ((s % 4) + 0.5f) / 4.0f, py = oy + y + ((s / 4) + 0.5f) / 4.0f;
                int pos = 0, neg = 0;

                for (int i = 0; i < 4; i++) {
                    const float *a = pt[i], *b = pt[(i + 1) % 4];
                    float c = (b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0]);

                    pos += c > 0;
                    neg += c < 0;
                }
                hit += !(pos && neg);
            }
            buf->data[y * buf->header.stride + x] = (uint8_t)(hit * 255 / 16);
        }
    }
    lv_obj_t *img = lv_image_create(parent);
    lv_image_set_src(img, buf);
    lv_obj_set_pos(img, ox, oy);
    lv_obj_set_style_image_recolor_opa(img, LV_OPA_COVER, 0);
    return img;
}

void ui_text(lv_obj_t *label, const char *text)
{
    if (strcmp(lv_label_get_text(label), text) != 0) {
        lv_label_set_text(label, text);
    }
}

#define SET_COLOR(obj, prop, rgb)                                                                  \
    do {                                                                                           \
        lv_color_t c = lv_color_hex(rgb);                                                          \
        if (!lv_color_eq(lv_obj_get_style_##prop(obj, LV_PART_MAIN), c)) {                         \
            lv_obj_set_style_##prop(obj, c, 0);                                                    \
        }                                                                                          \
    } while (0)

void ui_text_color(lv_obj_t *label, uint32_t rgb)
{
    SET_COLOR(label, text_color, rgb);
}

void ui_quad_color(lv_obj_t *q, uint32_t rgb)
{
    SET_COLOR(q, image_recolor, rgb);
}

void ui_bg(lv_obj_t *o, uint32_t rgb)
{
    SET_COLOR(o, bg_color, rgb);
}

void ui_border(lv_obj_t *o, uint32_t rgb)
{
    SET_COLOR(o, border_color, rgb);
}

void ui_show(lv_obj_t *o, bool on)
{
    if (on == lv_obj_has_flag(o, LV_OBJ_FLAG_HIDDEN)) {
        if (on) {
            lv_obj_remove_flag(o, LV_OBJ_FLAG_HIDDEN);
        } else {
            lv_obj_add_flag(o, LV_OBJ_FLAG_HIDDEN);
        }
    }
}

lv_obj_t *ui_lamp(lv_obj_t *parent, int x, int y, int w, int h, const lv_font_t *font, int index)
{
    static const char *const names[LAMP_COUNT] = {"CEL", "OIL", "BAT", "TMP", "TC", "CAN", "GPS"};
    lv_obj_t *o = ui_rect(parent, x, y, w, h, 0x000000);

    lv_obj_set_style_radius(o, 5, 0);
    lv_obj_set_style_border_width(o, 2, 0);
    lv_obj_t *l = ui_label(o, 0, 0, w, font, 0x000000, LV_TEXT_ALIGN_CENTER, names[index]);
    lv_obj_align(l, LV_ALIGN_CENTER, 0, 0);
    return o;
}

void ui_lamp_set(lv_obj_t *lamp, dash_lamp_t st, uint32_t ok_rgb, uint32_t dim_rgb)
{
    uint32_t fill = st == DASH_LAMP_ACTIVE ? C_RED : st == DASH_LAMP_NORMAL ? ok_rgb : 0x000000;

    ui_bg(lamp, fill);
    ui_border(lamp, st == DASH_LAMP_NOT_LIT ? dim_rgb : fill);
    ui_text_color(lv_obj_get_child(lamp, 0),
                  st == DASH_LAMP_NOT_LIT  ? dim_rgb
                  : st == DASH_LAMP_ACTIVE ? 0xFFFFFF
                                           : 0x000000);
}

lv_obj_t *ui_eth_frame(lv_obj_t *tile, int bar_h)
{
    lv_obj_t *f = ui_rect(tile, 0, 0, lv_obj_get_style_width(tile, 0),
                          lv_obj_get_style_height(tile, 0), 0);

    lv_obj_set_style_bg_opa(f, LV_OPA_TRANSP, 0);
    lv_obj_set_style_radius(f, lv_obj_get_style_radius(tile, 0), 0);
    lv_obj_set_style_border_width(f, 2, 0);
    lv_obj_set_style_border_opa(f, 110, 0);
    lv_obj_set_style_clip_corner(f, true, 0);
    ui_rect(f, -2, -2, lv_obj_get_style_width(tile, 0), bar_h, 0);
    lv_obj_add_flag(f, LV_OBJ_FLAG_HIDDEN);
    return f;
}

void ui_eth_set(lv_obj_t *frame, dash_eth_state_t st, bool on)
{
    uint32_t rgb = dash_ethanol_box_rgb(st);

    if (rgb != 0u) {
        ui_border(frame, rgb);
        ui_bg(lv_obj_get_child(frame, 0), rgb);
    }
    ui_show(frame, rgb != 0u && on);
}

void overlay_create(overlay_t *o, lv_obj_t *screen, int badge_x, int badge_y,
                    const lv_font_t *badge_font, const lv_font_t *alert_font)
{
    o->frame = ui_rect(screen, 0, 0, 1280, 480, 0);
    lv_obj_set_style_bg_opa(o->frame, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(o->frame, 6, 0);
    lv_obj_set_style_border_color(o->frame, lv_color_hex(C_RED), 0);

    o->badge = ui_rect(screen, badge_x, badge_y, 110, 36, C_RED);
    lv_obj_t *l = ui_label(o->badge, 0, 0, 110, badge_font, 0xFFFFFF, LV_TEXT_ALIGN_CENTER, "DEMO");
    lv_obj_align(l, LV_ALIGN_CENTER, 0, 0);

    o->alert = ui_rect(screen, 0, 0, 1280, 480, 0xC00000);
    o->alert_text =
        ui_label(o->alert, 0, 0, 1280, alert_font, 0xFFFFFF, LV_TEXT_ALIGN_CENTER, "");
    lv_obj_set_style_text_line_space(o->alert_text, 24, 0);
    lv_obj_align(o->alert_text, LV_ALIGN_CENTER, 0, 0);
}

void overlay_set(const overlay_t *o, const vm_t *vm)
{
    ui_show(o->frame, vm->demo);
    ui_show(o->badge, vm->demo);
    if (vm->alert != NULL) {
        ui_text(o->alert_text, vm->alert);
    }
    ui_show(o->alert, vm->alert != NULL);
}

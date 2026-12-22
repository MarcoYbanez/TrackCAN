/* The blue layout: the 480x272 dash, same elements and states, re-proportioned for 1280x480. */
#include <string.h>

#include "common.h"
#include "fonts/fonts.h"

#define MAIN_N 60
#define TOP_N 16
#define X0 24
#define BAR_W 1232
#define C_BG 0x000000u
#define C_TILE 0x0A0F17u
#define C_EDGE 0x24405Cu
#define C_CAPTION 0x93A4B8u
#define C_LAMP_DIM 0x2C4054u
#define BOOST_W 416

static vm_state_t st;
static lv_obj_t *main_seg[MAIN_N], *top_seg[TOP_N], *top_layer;
static lv_obj_t *speed, *boost, *boost_fill;
static lv_obj_t *lamp[LAMP_COUNT];
enum { T_COOL, T_OILP, T_OILT, T_AFR, T_ETH, T_BATT, T_FUEL, T_N };
static lv_obj_t *tile[T_N], *value[T_N], *eth_frame;
static overlay_t over;

/* Segment colour by position, lit and unlit. Zone sizes are those of today's bars. */
static uint32_t seg_rgb(int i, int cyan, int amber, bool lit)
{
    if (i < cyan) {
        return lit ? C_CYAN : 0x0B2430u;
    }
    if (i < cyan + amber) {
        return lit ? C_AMBER : 0x33270Au;
    }
    return lit ? C_RED : 0x360B0Bu;
}

static lv_obj_t *segment(lv_obj_t *parent, float x, float y, float w, float h)
{
    const float p[4][2] = {{x, y}, {x + w, y}, {x + w, y + h}, {x, y + h}};

    return ui_quad(parent, p);
}

void dash1280_blue_create(lv_obj_t *scr)
{
    static const char *const cap[T_N] = {"COOLANT", "OIL PRES", "OIL TEMP", "AFR",
                                         "ETHANOL", "BATTERY",  "FUEL"};
    static const char *const unit[T_N] = {"\xC2\xB0""F", "PSI", "\xC2\xB0""F", "", "", "V", "%"};

    vm_init(&st);
    lv_obj_set_style_bg_color(scr, lv_color_hex(C_BG), 0);

    top_layer = ui_rect(scr, 0, 0, 1280, 36, C_BG);
    for (int i = 0; i < TOP_N; i++) {
        float pitch = (BAR_W + 6.0f) / TOP_N;

        top_seg[i] = segment(top_layer, X0 + i * pitch, 14, pitch - 6, 18);
    }
    for (int i = 0; i < MAIN_N; i++) {
        float pitch = (BAR_W + 5.0f) / MAIN_N;

        main_seg[i] = segment(scr, X0 + i * pitch, 42, pitch - 5, 92);
        segment(scr, X0 + i * pitch, 136, pitch - 5, 3);
        ui_quad_color(lv_obj_get_child(scr, -1), seg_rgb(i, 44, 6, false));
    }
    for (int i = 0; i <= 9; i++) {
        char t[2] = {(char)('0' + i), 0};
        int cx = X0 + i * BAR_W / 9;
        int x = i == 0 ? X0 : i == 9 ? X0 + BAR_W - 40 : cx - 20;

        ui_label(scr, x, 144, 40, &f_cou24, C_CAPTION,
                 i == 0 ? LV_TEXT_ALIGN_LEFT : i == 9 ? LV_TEXT_ALIGN_RIGHT : LV_TEXT_ALIGN_CENTER, t);
    }
    ui_label(scr, 1116, 172, 140, &f_cou18, C_CAPTION, LV_TEXT_ALIGN_RIGHT, "RPM x1000");

    for (int i = 0; i < LAMP_COUNT; i++) {
        lamp[i] = ui_lamp(scr, X0 + i * 72, 176, 64, 34, &f_cou18, i);
    }

    ui_label(scr, X0, 228, 120, &f_cou24, C_CAPTION, LV_TEXT_ALIGN_LEFT, "SPEED");
    speed = ui_label(scr, 150, 220, 440, &f_cou200, 0xFFFFFF, LV_TEXT_ALIGN_RIGHT, "--");
    ui_label(scr, 604, 336, 90, &f_cou24, C_CAPTION, LV_TEXT_ALIGN_LEFT, "MPH");

    ui_label(scr, 840, 184, 120, &f_cou24, C_CAPTION, LV_TEXT_ALIGN_LEFT, "BOOST");
    boost = ui_label(scr, 840, 214, 344, &f_cou104, 0xFFFFFF, LV_TEXT_ALIGN_RIGHT, "--");
    ui_label(scr, 1196, 268, 60, &f_cou24, C_CAPTION, LV_TEXT_ALIGN_RIGHT, "PSI");
    lv_obj_t *track = ui_rect(scr, 1256 - BOOST_W, 326, BOOST_W, 22, 0x0B1620);
    lv_obj_set_style_border_width(track, 2, 0);
    lv_obj_set_style_border_color(track, lv_color_hex(C_EDGE), 0);
    boost_fill = ui_rect(track, 3, 3, BOOST_W - 6, 16, C_CYAN);

    for (int i = 0; i < T_N; i++) {
        int w = (BAR_W - (T_N - 1) * 8) / T_N;

        tile[i] = ui_rect(scr, X0 + i * (w + 8), 364, w, 104, C_TILE);
        lv_obj_set_style_radius(tile[i], 6, 0);
        lv_obj_set_style_border_width(tile[i], 2, 0);
        lv_obj_set_style_border_color(tile[i], lv_color_hex(C_EDGE), 0);
        /* children of a bordered object start inside the border */
        ui_label(tile[i], 8, 12, w - 20, &f_cou20, C_CAPTION, LV_TEXT_ALIGN_LEFT, cap[i]);
        int uw = strlen(unit[i]) ? 30 : 12;
        value[i] = ui_label(tile[i], 2, 40, w - uw, &f_cou56, 0xFFFFFF, LV_TEXT_ALIGN_CENTER,
                            "--");
        ui_label(tile[i], w - 44, 70, 36, &f_cou20, C_CAPTION, LV_TEXT_ALIGN_RIGHT, unit[i]);
        if (i == T_ETH) {
            /* lay the frame over the whole tile, on its border */
            lv_obj_set_style_border_width(tile[i], 0, 0);
            eth_frame = ui_eth_frame(tile[i], 10);
            lv_obj_t *edge = ui_rect(tile[i], 0, 0, w, 104, 0);
            lv_obj_set_style_bg_opa(edge, LV_OPA_TRANSP, 0);
            lv_obj_set_style_radius(edge, 6, 0);
            lv_obj_set_style_border_width(edge, 2, 0);
            lv_obj_set_style_border_color(edge, lv_color_hex(C_EDGE), 0);
            lv_obj_move_to_index(edge, 0);
            for (int k = 1; k <= 3; k++) { /* same position as the bordered tiles */
                lv_obj_t *c = lv_obj_get_child(tile[i], k);
                lv_obj_set_pos(c, lv_obj_get_style_x(c, 0) + 2, lv_obj_get_style_y(c, 0) + 2);
            }
        }
    }

    overlay_create(&over, scr, 560, 175, &f_cou24, &f_cou104);
}

void dash1280_blue_update(const dash_snapshot_t *s, bool link_ok, uint32_t now_ms)
{
    vm_t vm;

    vm_update(&st, &vm, s, link_ok, now_ms);

    int main_lit = vm.rpm < 0 ? 0 : dash_main_lit((uint16_t)vm.rpm, &st.cfg);
    int top_lit = vm.rpm < 0 ? 0 : dash_top_lit((uint16_t)vm.rpm, &st.cfg);

    for (int i = 0; i < MAIN_N; i++) {
        ui_quad_color(main_seg[i], seg_rgb(i, 44, 6, i < main_lit));
    }
    for (int i = 0; i < TOP_N; i++) {
        ui_quad_color(top_seg[i], seg_rgb(i, 6, 5, i < top_lit && !vm.shift_flash_off));
    }
    ui_text(speed, vm.speed);
    ui_text(boost, vm.boost);
    ui_show(boost_fill, vm.boost_px > 0);
    if (vm.boost_px > 0) {
        lv_obj_set_width(boost_fill, vm.boost_px * (BOOST_W - 6) / DASH_BOOST_FILL_W);
    }
    for (int i = 0; i < LAMP_COUNT; i++) {
        ui_lamp_set(lamp[i], vm.lamp[i], C_CYAN, C_LAMP_DIM);
    }

    const char *const text[T_N] = {vm.coolant, vm.oil_p, vm.oil_t, vm.afr,
                                   vm.eth,     vm.batt,  vm.fuel};
    const bool warn[T_N] = {vm.coolant_warn, vm.oil_p_warn, vm.oil_t_warn, false,
                            false,           false,         vm.fuel_warn};

    for (int i = 0; i < T_N; i++) {
        ui_text(value[i], text[i]);
        ui_text_color(value[i], warn[i] ? C_RED : 0xFFFFFF);
        if (i != T_ETH) {
            ui_border(tile[i], warn[i] ? C_RED : C_EDGE);
            ui_bg(tile[i], warn[i] ? 0x2A0606 : C_TILE);
        }
    }
    ui_eth_set(eth_frame, vm.eth_st, vm.eth_on);
    overlay_set(&over, &vm);
}

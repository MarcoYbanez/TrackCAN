/* Layout B: arc segmented tach, big seven-segment speed, segmented coolant and fuel bars. */
#include <math.h>
#include <string.h>

#include "common.h"
#include "fonts/fonts.h"

#define TACH_N 45 /* 200 rpm per segment */
#define SHIFT_N 16
#define BAR_N 16
#define CX 640.0f
#define HALF_W 600.0f /* half chord of the arc */
#define SAG 100.0f    /* how much lower the ends are than the middle */
#define TOP_Y 36.0f   /* top of the tach band at the middle */
#define TACH_H 64.0f

/* Coolant bar: 100 to 260 F, 10 F per segment, so the 220 F limit is a segment edge. */
#define COOL_LO 100
#define COOL_STEP 10
#define COOL_HOT_SEG 12

typedef struct {
    uint32_t fg, caption, lit, dim, red_dim, edge, lamp_ok, lamp_dim;
} theme_t;

static const theme_t day = {0xFFFFFF, 0xB4BCC8, 0xFF8A00, 0x2A1A08, 0x3A0C0C,
                            0x3A4250, 0x00E0FF, 0x343B47};
static const theme_t night_t = {0xFF9A2E, 0xA8621C, 0xC86400, 0x1C1004, 0x280606,
                                0x3A2408, 0xA8621C, 0x2C1C0A};
static const theme_t *th;

typedef struct {
    lv_obj_t *box, *value, *caption, *unit;
} readout_t;

static vm_state_t st;
static float radius, half_angle;
static lv_obj_t *tach[TACH_N], *shift[SHIFT_N];
static lv_obj_t *speed, *lamp[LAMP_COUNT];
enum { R_OILP, R_OILT, R_AFR, R_ETH, R_BATT, R_BOOST, R_N };
static readout_t rd[R_N], cool, fuel;
static lv_obj_t *cool_seg[BAR_N], *fuel_seg[BAR_N], *boost_seg[BAR_N], *eth_frame;
static overlay_t over;

/* A point at angle `a` from vertical, `depth` pixels inward from the tach's outer edge. */
static void arc_pt(float a, float depth, float out[2])
{
    float r = radius - depth;

    out[0] = CX + r * sinf(a);
    out[1] = TOP_Y + radius - r * cosf(a);
}

static lv_obj_t *arc_segment(lv_obj_t *scr, int i, int n, float gap_px, float depth, float h)
{
    float step = 2 * half_angle / n, gap = gap_px / radius;
    float a0 = -half_angle + i * step + gap / 2, a1 = a0 + step - gap;
    float p[4][2];

    arc_pt(a0, depth, p[0]);
    arc_pt(a1, depth, p[1]);
    arc_pt(a1, depth + h, p[2]);
    arc_pt(a0, depth + h, p[3]);
    return ui_quad(scr, p);
}

static readout_t readout(lv_obj_t *scr, int x, int y, int w, int h, const char *caption,
                         const char *unit, const lv_font_t *font)
{
    readout_t r;

    r.box = ui_rect(scr, x, y, w, h, 0x000000);
    lv_obj_set_style_radius(r.box, 8, 0);
    lv_obj_set_style_border_width(r.box, 2, 0);
    lv_obj_set_style_border_color(r.box, lv_color_hex(th->edge), 0);
    r.caption = ui_label(r.box, 8, 8, w - 20, &f_bar22, th->caption, LV_TEXT_ALIGN_LEFT, caption);
    r.unit = ui_label(r.box, 8, 8, w - 20, &f_bar22, th->caption, LV_TEXT_ALIGN_RIGHT, unit);
    r.value = ui_label(r.box, 4, h - 12 - lv_font_get_line_height(font), w - 16, font, th->fg,
                       LV_TEXT_ALIGN_RIGHT, "--");
    return r;
}

static void readout_set(const readout_t *r, const char *text, bool warn)
{
    ui_text(r->value, text);
    ui_text_color(r->value, warn ? C_RED : th->fg);
    ui_border(r->box, warn ? C_RED : th->edge);
    ui_bg(r->box, warn ? 0x2A0606 : 0x000000);
}

/* A slanted bargraph inside a box, along its bottom. */
static void bargraph(lv_obj_t *box, lv_obj_t **seg, int x, int y, int w, int h)
{
    float pitch = (float)w / BAR_N;

    for (int i = 0; i < BAR_N; i++) {
        float a = x + i * pitch;
        const float p[4][2] = {
            {a + 5, y}, {a + pitch + 1, y}, {a + pitch - 4, y + h}, {a, y + h}};

        seg[i] = ui_quad(box, p);
    }
}

void dash1280_b_create(lv_obj_t *scr, bool night)
{
    th = night ? &night_t : &day;
    vm_init(&st);
    lv_obj_set_style_bg_color(scr, lv_color_hex(0x000000), 0);
    radius = (HALF_W * HALF_W + SAG * SAG) / (2 * SAG);
    half_angle = asinf(HALF_W / radius);

    for (int i = 0; i < SHIFT_N; i++) {
        shift[i] = arc_segment(scr, i, SHIFT_N, 8, -24, 14);
    }
    for (int i = 0; i < TACH_N; i++) {
        tach[i] = arc_segment(scr, i, TACH_N, 6, 0, TACH_H);
    }
    for (int i = 0; i <= 9; i++) {
        char t[2] = {(char)('0' + i), 0};
        float p[2];
        float a = -half_angle + i * 2 * half_angle / 9;

        a += i == 0 ? 0.008f : i == 9 ? -0.008f : 0;
        arc_pt(a, TACH_H + 22, p);
        ui_label(scr, (int)p[0] - 20, (int)p[1] - 17, 40, &f_bari34,
                 i * 1000 >= ZONE_RED_RPM ? C_RED : th->fg, LV_TEXT_ALIGN_CENTER, t);
    }
    ui_label(scr, 540, 138, 200, &f_bar18, th->caption, LV_TEXT_ALIGN_CENTER, "RPM x1000");

    /* Speed: unlit "888" behind, like a segment display. */
    ui_label(scr, 404, 172, 440, &f_seg168, night ? 0x140B02 : 0x101216, LV_TEXT_ALIGN_RIGHT,
             "888");
    speed = ui_label(scr, 404, 172, 440, &f_seg168, th->fg, LV_TEXT_ALIGN_RIGHT, "--");
    ui_label(scr, 848, 322, 46, &f_bar22, th->caption, LV_TEXT_ALIGN_LEFT, "MPH");

    rd[R_OILP] = readout(scr, 24, 240, 176, 106, "OIL PRES", "PSI", &f_seg56);
    rd[R_OILT] = readout(scr, 208, 240, 176, 106, "OIL TEMP", "\xC2\xB0""F", &f_seg56);
    rd[R_AFR] = readout(scr, 896, 240, 176, 106, "AFR", "", &f_seg56);
    rd[R_ETH] = readout(scr, 1080, 240, 176, 106, "ETHANOL", "", &f_seg56);
    /* The ethanol accent covers the box's own border, so the box draws its edge as a child. */
    lv_obj_set_style_border_width(rd[R_ETH].box, 0, 0);
    lv_obj_t *edge = ui_rect(rd[R_ETH].box, 0, 0, 176, 106, 0);
    lv_obj_set_style_bg_opa(edge, LV_OPA_TRANSP, 0);
    lv_obj_set_style_radius(edge, 8, 0);
    lv_obj_set_style_border_width(edge, 2, 0);
    lv_obj_set_style_border_color(edge, lv_color_hex(th->edge), 0);
    lv_obj_move_to_index(edge, 0);
    lv_obj_set_pos(rd[R_ETH].caption, 10, 10);
    lv_obj_set_pos(rd[R_ETH].value, 6, lv_obj_get_style_y(rd[R_ETH].value, 0) + 2);
    eth_frame = ui_eth_frame(rd[R_ETH].box, 10);

    cool = readout(scr, 24, 354, 360, 114, "COOLANT", "\xC2\xB0""F", &f_seg40);
    bargraph(cool.box, cool_seg, 10, 74, 336, 28);
    fuel = readout(scr, 896, 354, 360, 114, "FUEL", "%", &f_seg40);
    bargraph(fuel.box, fuel_seg, 10, 74, 336, 28);
    /* value sits on the caption row so the bar has the lower half */
    lv_obj_set_pos(cool.value, 120, 16);
    lv_obj_set_width(cool.value, 170);
    lv_obj_set_pos(fuel.value, 120, 16);
    lv_obj_set_width(fuel.value, 170);
    lv_obj_set_pos(cool.unit, -4, 34);
    lv_obj_set_pos(fuel.unit, -4, 34);

    rd[R_BOOST] = readout(scr, 396, 382, 304, 86, "BOOST", "PSI", &f_seg40);
    lv_obj_set_pos(rd[R_BOOST].value, 106, 8);
    lv_obj_set_width(rd[R_BOOST].value, 140);
    bargraph(rd[R_BOOST].box, boost_seg, 10, 56, 280, 18);
    rd[R_BATT] = readout(scr, 712, 382, 172, 86, "BATTERY", "V", &f_seg40);
    lv_obj_set_pos(rd[R_BATT].value, 8, 36);

    for (int i = 0; i < LAMP_COUNT; i++) {
        lamp[i] = ui_lamp(scr, 431 + i * 61, 346, 54, 28, &f_bar18, i);
    }

    overlay_create(&over, scr, 236, 196, &f_bar22, &f_bari96);
}

void dash1280_b_update(const dash_snapshot_t *s, bool link_ok, uint32_t now_ms)
{
    vm_t vm;

    vm_update(&st, &vm, s, link_ok, now_ms);

    uint32_t full = st.cfg.rpm_full_scale;
    int lit = vm.rpm < 0 ? 0 : (int)(((uint32_t)vm.rpm * TACH_N + full / 2) / full);
    int top = vm.rpm < 0 ? 0 : dash_top_lit((uint16_t)vm.rpm, &st.cfg);

    for (int i = 0; i < TACH_N; i++) {
        bool red = (i + 1) * (int)full / TACH_N > ZONE_RED_RPM;

        ui_quad_color(tach[i], red ? (i < lit ? C_RED : th->red_dim) : (i < lit ? th->lit : th->dim));
    }
    for (int i = 0; i < SHIFT_N; i++) {
        /* same 6/5/5 zones as today's shift lights */
        uint32_t on = i < 6 ? 0x22E05A : i < 11 ? C_AMBER : C_RED;

        ui_quad_color(shift[i], i < top && !vm.shift_flash_off ? on : 0x1C2026);
    }
    ui_text(speed, vm.speed);

    readout_set(&rd[R_OILP], vm.oil_p, vm.oil_p_warn);
    readout_set(&rd[R_OILT], vm.oil_t, vm.oil_t_warn);
    readout_set(&rd[R_AFR], vm.afr, false);
    ui_text(rd[R_ETH].value, vm.eth);
    ui_eth_set(eth_frame, vm.eth_st, vm.eth_on);
    readout_set(&rd[R_BATT], vm.batt, false);
    readout_set(&rd[R_BOOST], vm.boost, false);
    readout_set(&cool, vm.coolant, vm.coolant_warn);
    readout_set(&fuel, vm.fuel, vm.fuel_warn);

    int c = vm.coolant_f < -999 ? 0 : (vm.coolant_f - COOL_LO + COOL_STEP - 1) / COOL_STEP;
    int f = vm.fuel_pct < 0 ? 0 : (vm.fuel_pct * BAR_N + 99) / 100;
    int b = (vm.boost_px * BAR_N + DASH_BOOST_FILL_W - 1) / DASH_BOOST_FILL_W;

    for (int i = 0; i < BAR_N; i++) {
        bool hot = i >= COOL_HOT_SEG;

        ui_quad_color(cool_seg[i], i < c ? (vm.coolant_warn || hot ? C_RED : th->lit)
                                         : (hot ? th->red_dim : th->dim));
        ui_quad_color(fuel_seg[i], i < f ? (vm.fuel_warn ? C_RED : th->lit) : th->dim);
        ui_quad_color(boost_seg[i], i < b ? th->lit : th->dim);
    }
    for (int i = 0; i < LAMP_COUNT; i++) {
        ui_lamp_set(lamp[i], vm.lamp[i], th->lamp_ok, th->lamp_dim);
    }
    overlay_set(&over, &vm);
}

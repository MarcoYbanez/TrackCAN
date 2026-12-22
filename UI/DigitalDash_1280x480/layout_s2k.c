/* S2000-style iterations of layout B (TCAN-79). One screen at a time, picked by `variant`.
 * Shared rules, from the owner's feedback on B:
 *  - only the speed uses segment digits; every sensor uses upright, fixed-width digits
 *  - values share one right edge per column or one baseline per row, and one size per tier
 *  - no box outlines; colour appears only when something needs attention */
#include "arc_tach.h"
#include "fonts/fonts.h"

#define C_FG 0xFFFFFF
#define C_CAPTION 0xAAB4C2
#define C_LINE 0x262C36
#define C_LIT 0xFF8A00
#define C_WARN_BG 0xB80000
#define BAR_N 20
#define COOL_LO 100 /* coolant bar: 100 to 260 F, 8 F per segment */
#define COOL_STEP 8
#define COOL_HOT_SEG 15 /* first segment past the 220 F limit */
#define UNIT_W 36       /* unit column right of every value */

typedef enum { F_OILP, F_OILT, F_COOL, F_FUEL, F_BOOST, F_AFR, F_ETH, F_BATT, F_N } field_t;
static const char *const caption[F_N] = {"OIL PRES", "OIL TEMP", "COOLANT", "FUEL",
                                         "BOOST",    "AFR",      "ETHANOL", "BATTERY"};
static const char *const unit[F_N] = {"PSI", "\xC2\xB0""F", "\xC2\xB0""F", "%", "PSI", "", "%", "V"};

typedef enum {
    ROW,   /* caption left, value right, same centre line */
    STACK, /* caption above the value, both on the value's right edge */
    BAR,   /* a ROW with a bar graph below */
} style_t;

typedef struct {
    field_t field;
    style_t style;
    int16_t x, y, w, h;
    const lv_font_t *font;
} cell_t;

typedef struct {
    int16_t speed_y, mph_y, lamp_y;
    float sag;
    cell_t cell[F_N];
    int16_t rule[6][4]; /* hairlines: x, y, w, h */
} layout_t;

#define L 24
#define R 880
#define CW 376
static const layout_t columns = {
    180, 356, 432, 56,
    {{F_OILP, ROW, L, 212, CW, 62, &f_num60},
     {F_OILT, ROW, L, 278, CW, 62, &f_num60},
     {F_COOL, ROW, L, 344, CW, 62, &f_num60},
     {F_BATT, ROW, L, 410, CW, 62, &f_num60},
     {F_BOOST, ROW, R, 212, CW, 62, &f_num60},
     {F_AFR, ROW, R, 278, CW, 62, &f_num60},
     {F_ETH, ROW, R, 344, CW, 62, &f_num60},
     {F_FUEL, ROW, R, 410, CW, 62, &f_num60}},
    {{L, 275, CW, 2}, {L, 341, CW, 2}, {L, 407, CW, 2},
     {R, 275, CW, 2}, {R, 341, CW, 2}, {R, 407, CW, 2}},
};
static const layout_t bottom_row = {
    142, 314, 447, 56,
    {{F_FUEL, BAR, L, 214, CW, 104, &f_num60},
     {F_BOOST, BAR, R, 214, CW, 104, &f_num60},
     {F_BATT, STACK, 24, 340, 200, 104, &f_num76},
     {F_ETH, STACK, 230, 340, 200, 104, &f_num76},
     {F_AFR, STACK, 436, 340, 200, 104, &f_num76},
     {F_OILP, STACK, 642, 340, 200, 104, &f_num76},
     {F_OILT, STACK, 848, 340, 200, 104, &f_num76},
     {F_COOL, STACK, 1054, 340, 200, 104, &f_num76}},
    {{L, 332, CW, 2}, {R, 332, CW, 2}},
};
static const layout_t big_four = {
    160, 332, 364, 56,
    {{F_OILP, ROW, L, 206, CW, 90, &f_num96},
     {F_OILT, ROW, L, 302, CW, 90, &f_num96},
     {F_BOOST, ROW, R, 206, CW, 90, &f_num96},
     {F_ETH, ROW, R, 302, CW, 90, &f_num96},
     {F_COOL, BAR, L, 402, CW, 72, &f_num44},
     {F_FUEL, BAR, R, 402, CW, 72, &f_num44},
     {F_AFR, ROW, 424, 414, 190, 48, &f_num44},
     {F_BATT, ROW, 622, 414, 240, 48, &f_num44}},
    {{L, 298, CW, 2}, {R, 298, CW, 2}, {24, 397, 1232, 2}},
};

static vm_state_t st;
static arc_tach_t tach;
static const layout_t *lay;
static lv_obj_t *speed, *lamp[LAMP_COUNT], *eth_frame;
static lv_obj_t *box[F_N], *value[F_N], *cap[F_N], *unit_l[F_N], *seg[F_N][BAR_N];
static overlay_t over;

static void cell_create(lv_obj_t *scr, const cell_t *c)
{
    field_t f = c->field;
    int vh = lv_font_get_line_height(c->font), right = c->w - UNIT_W - 8;
    int row_h = c->style == BAR ? vh + 8 : c->h;
    int vy = c->style == STACK ? c->h - vh - 4 : (row_h - vh) / 2;
    int cy = c->style == STACK ? 9 : (row_h - lv_font_get_line_height(&f_bar28)) / 2;

    box[f] = ui_rect(scr, c->x, c->y, c->w, c->h, 0x000000);
    lv_obj_set_style_radius(box[f], 6, 0);
    cap[f] = ui_label(box[f], 10, cy, right - 10, &f_bar28, C_CAPTION,
                      c->style == STACK ? LV_TEXT_ALIGN_RIGHT : LV_TEXT_ALIGN_LEFT, caption[f]);
    value[f] = ui_label(box[f], 0, vy, right, c->font, C_FG, LV_TEXT_ALIGN_RIGHT, "--");
    /* the unit sits on the value's baseline */
    unit_l[f] = ui_label(box[f], right + 6, vy + vh - lv_font_get_line_height(&f_bar22) + 3, UNIT_W,
                         &f_bar22, C_CAPTION, LV_TEXT_ALIGN_LEFT, unit[f]);
    if (c->style == BAR) {
        float pitch = (c->w - 20.0f) / BAR_N;

        for (int i = 0; i < BAR_N; i++) {
            float a = 10 + i * pitch, y0 = row_h + 2, y1 = c->h - 6;
            const float p[4][2] = {{a, y0}, {a + pitch - 4, y0}, {a + pitch - 4, y1}, {a, y1}};

            seg[f][i] = ui_quad(box[f], p);
        }
    }
    if (f == F_ETH) {
        eth_frame = ui_eth_frame(box[f], 7);
    }
}

void dash1280_s2k_create(lv_obj_t *scr, char variant)
{
    static const arc_colors_t colors = {C_FG, C_LIT, 0x24170A, 0x360C0C, 0x14181D};

    lay = variant == 'c' ? &columns : variant == 'd' ? &bottom_row : &big_four;
    vm_init(&st);
    lv_memzero(seg, sizeof(seg));
    lv_obj_set_style_bg_color(scr, lv_color_hex(0x000000), 0);
    arc_tach_create(&tach, scr, lay->sag, &colors);

    speed = ui_label(scr, 410, lay->speed_y, 460, &f_seg168, C_FG, LV_TEXT_ALIGN_CENTER, "--");
    ui_label(scr, 540, lay->mph_y, 200, &f_bar22, C_CAPTION, LV_TEXT_ALIGN_CENTER, "MPH");
    for (int i = 0; i < 6 && lay->rule[i][2]; i++) {
        ui_rect(scr, lay->rule[i][0], lay->rule[i][1], lay->rule[i][2], lay->rule[i][3], C_LINE);
    }
    for (int i = 0; i < F_N; i++) {
        cell_create(scr, &lay->cell[i]);
    }
    for (int i = 0; i < LAMP_COUNT; i++) {
        lamp[i] = ui_lamp(scr, 430 + i * 61, lay->lamp_y, 54, 26, &f_bar18, i);
    }
    overlay_create(&over, scr, 270, 160, &f_bar22, &f_bari96);
}

/* Healthy lamps are quiet text; only an active one is filled. No data stays an outline. */
static void lamp_set(lv_obj_t *l, dash_lamp_t s)
{
    ui_bg(l, s == DASH_LAMP_ACTIVE ? C_RED : 0x000000);
    ui_border(l, s == DASH_LAMP_ACTIVE ? C_RED : s == DASH_LAMP_NORMAL ? 0x000000 : 0x2A303A);
    ui_text_color(lv_obj_get_child(l, 0), s == DASH_LAMP_ACTIVE   ? 0xFFFFFF
                                          : s == DASH_LAMP_NORMAL ? 0x4FB8C8
                                                                  : 0x4A525E);
}

static void cell_set(field_t f, const char *text, bool warn)
{
    ui_text(value[f], text);
    ui_bg(box[f], warn ? C_WARN_BG : 0x000000);
    ui_text_color(cap[f], warn ? C_FG : C_CAPTION);
    ui_text_color(unit_l[f], warn ? C_FG : C_CAPTION);
}

static void bar_set(field_t f, int lit, int hot, bool warn)
{
    for (int i = 0; i < BAR_N && seg[f][i]; i++) {
        uint32_t off = warn ? 0x7A0000 : i >= hot ? 0x360C0C : 0x24170A;

        ui_quad_color(seg[f][i], i >= lit ? off : warn ? C_FG : i >= hot ? C_RED : C_LIT);
    }
}

void dash1280_s2k_update(const dash_snapshot_t *s, bool link_ok, uint32_t now_ms)
{
    vm_t vm;

    vm_update(&st, &vm, s, link_ok, now_ms);
    arc_tach_update(&tach, &vm, &st.cfg);
    ui_text(speed, vm.speed);
    cell_set(F_OILP, vm.oil_p, vm.oil_p_warn);
    cell_set(F_OILT, vm.oil_t, vm.oil_t_warn);
    cell_set(F_COOL, vm.coolant, vm.coolant_warn);
    cell_set(F_FUEL, vm.fuel, vm.fuel_warn);
    cell_set(F_BOOST, vm.boost, false);
    cell_set(F_AFR, vm.afr, false);
    cell_set(F_BATT, vm.batt, false);
    /* the caption and the % say what it is, so drop the leading E */
    cell_set(F_ETH, vm.eth[0] == 'E' ? vm.eth + 1 : vm.eth, false);
    ui_eth_set(eth_frame, vm.eth_st, vm.eth_on);
    bar_set(F_COOL, vm.coolant_f < COOL_LO ? 0 : (vm.coolant_f - COOL_LO + COOL_STEP - 1) / COOL_STEP,
            COOL_HOT_SEG, vm.coolant_warn);
    bar_set(F_FUEL, vm.fuel_pct < 0 ? 0 : (vm.fuel_pct * BAR_N + 99) / 100, BAR_N, vm.fuel_warn);
    bar_set(F_BOOST, (vm.boost_px * BAR_N + DASH_BOOST_FILL_W - 1) / DASH_BOOST_FILL_W, BAR_N, false);
    for (int i = 0; i < LAMP_COUNT; i++) {
        lamp_set(lamp[i], vm.lamp[i]);
    }
    overlay_set(&over, &vm);
}

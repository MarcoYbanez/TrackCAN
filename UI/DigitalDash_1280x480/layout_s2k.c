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
#define C_NO_DATA 0x3A424E
#define C_TURN 0x22E05A
#define C_BEAM 0x2F7BFF
#define TELL_Y 162 /* high beam, beside the speed */
#define WARN_N 4
#define LAMP_GPS 6
#define LAMP_CHARGE 2 /* in vm_t.lamp: turns the battery cell red */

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
/* TMP and TC have no data source, so they are not drawn here. */
static const struct {
    int index; /* in vm_t.lamp */
    const char *name;
} warn_lamp[WARN_N] = {{0, "ENGINE"}, {1, "OIL"}, {5, "CAN"}, {LAMP_GPS, "GPS"}};

static lv_obj_t *speed, *lamp[WARN_N], *turn_l, *turn_r, *beam, *eth_frame;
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
static lv_obj_t *beam_create(lv_obj_t *scr, int x)
{
    lv_obj_t *o = clear_box(scr, x, TELL_Y + 4, 60, 36);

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
    for (int i = 0; i < WARN_N; i++) {
        lamp[i] = ui_lamp(scr, 428 + i * 108, lay->lamp_y, 100, 28, &f_bar22, warn_lamp[i].index);
        ui_text(lv_obj_get_child(lamp[i], 0), warn_lamp[i].name);
    }
    beam = beam_create(scr, 334);
    turn_l = arrow_create(scr, 16, 10, -1);
    turn_r = arrow_create(scr, 1204, 10, 1);
    overlay_create(&over, scr, 970, TELL_Y + 4, &f_bar22, &f_bari96);
}

/* A healthy lamp is hidden, an active one is filled red. No data stays an outline. */
static void lamp_set(lv_obj_t *l, dash_lamp_t s)
{
    ui_bg(l, s == DASH_LAMP_ACTIVE ? C_RED : 0x000000);
    ui_border(l, s == DASH_LAMP_ACTIVE ? C_RED : C_NO_DATA);
    ui_text_color(lv_obj_get_child(l, 0), s == DASH_LAMP_ACTIVE ? C_FG : 0x6A7482);
    ui_show(l, s != DASH_LAMP_NORMAL);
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
    cell_set(F_BATT, vm.batt, vm.lamp[LAMP_CHARGE] == DASH_LAMP_ACTIVE);
    /* the caption and the % say what it is, so drop the leading E */
    cell_set(F_ETH, vm.eth[0] == 'E' ? vm.eth + 1 : vm.eth, false);
    ui_eth_set(eth_frame, vm.eth_st, vm.eth_on);
    bar_set(F_COOL, vm.coolant_f < COOL_LO ? 0 : (vm.coolant_f - COOL_LO + COOL_STEP - 1) / COOL_STEP,
            COOL_HOT_SEG, vm.coolant_warn);
    bar_set(F_FUEL, vm.fuel_pct < 0 ? 0 : (vm.fuel_pct * BAR_N + 99) / 100, BAR_N, vm.fuel_warn);
    bar_set(F_BOOST, (vm.boost_px * BAR_N + DASH_BOOST_FILL_W - 1) / DASH_BOOST_FILL_W, BAR_N, false);
    for (int i = 0; i < WARN_N; i++) {
        lamp_set(lamp[i], vm.lamp[warn_lamp[i].index]);
    }
    if (vm.lamp[LAMP_GPS] == DASH_LAMP_ACTIVE && vm.gps_searching) { /* not a fault: amber */
        ui_bg(lamp[WARN_N - 1], C_AMBER);
        ui_border(lamp[WARN_N - 1], C_AMBER);
        ui_text_color(lv_obj_get_child(lamp[WARN_N - 1], 0), 0x000000);
    }
    telltale_set(turn_l, vm.turn_l, C_TURN);
    telltale_set(turn_r, vm.turn_r, C_TURN);
    telltale_set(beam, vm.high_beam, C_BEAM);
    overlay_set(&over, &vm);
}

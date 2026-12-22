/* The default layout, S2000 style (TCAN-79). Rules from the owner's feedback:
 *  - only the speed uses segment digits; every sensor uses upright, fixed-width digits
 *  - values share one baseline per row and one size per tier
 *  - no box outlines; colour appears only when something needs attention */
#include "arc_tach.h"
#include "fonts/fonts.h"
#include "lamps.h"

#define C_FG 0xFFFFFF
#define C_CAPTION 0xAAB4C2
#define C_LINE 0x262C36
#define C_LIT 0xFF8A00
#define C_WARN_BG 0xB80000
#define BAR_N 20
#define UNIT_W 36 /* unit column right of every value */

typedef enum { F_OILP, F_OILT, F_COOL, F_FUEL, F_BOOST, F_AFR, F_ETH, F_BATT, F_N } field_t;
static const char *const caption[F_N] = {"OIL PRES", "OIL TEMP", "COOLANT", "FUEL",
                                         "BOOST",    "AFR",      "ETHANOL", "BATTERY"};
static const char *const unit[F_N] = {"PSI", "\xC2\xB0""F", "\xC2\xB0""F", "%", "PSI", "", "%", "V"};

typedef struct {
    field_t field;
    bool bar; /* bar graph below, caption left; otherwise the caption is above the value */
    int16_t x, y, w, h;
    const lv_font_t *font;
} cell_t;

static const cell_t cells[F_N] = {
    {F_FUEL, true, 24, 214, 376, 104, &f_num60},
    {F_BOOST, true, 880, 214, 376, 104, &f_num60},
    {F_BATT, false, 24, 340, 200, 104, &f_num76},
    {F_ETH, false, 230, 340, 200, 104, &f_num76},
    {F_AFR, false, 436, 340, 200, 104, &f_num76},
    {F_OILP, false, 642, 340, 200, 104, &f_num76},
    {F_OILT, false, 848, 340, 200, 104, &f_num76},
    {F_COOL, false, 1054, 340, 200, 104, &f_num76},
};

static vm_state_t st;
static arc_tach_t tach;
static lv_obj_t *speed, *eth_frame;
static lv_obj_t *box[F_N], *value[F_N], *cap[F_N], *unit_l[F_N], *seg[F_N][BAR_N];
static lamps_t lamps;
static overlay_t over;

static void cell_create(lv_obj_t *scr, const cell_t *c)
{
    field_t f = c->field;
    int vh = lv_font_get_line_height(c->font), right = c->w - UNIT_W - 8;
    int row_h = vh + 8; /* of a bar cell */
    int vy = c->bar ? (row_h - vh) / 2 : c->h - vh - 4;
    int cy = c->bar ? (row_h - lv_font_get_line_height(&f_bar28)) / 2 : 9;

    box[f] = ui_rect(scr, c->x, c->y, c->w, c->h, 0x000000);
    lv_obj_set_style_radius(box[f], 6, 0);
    cap[f] = ui_label(box[f], 10, cy, right - 10, &f_bar28, C_CAPTION,
                      c->bar ? LV_TEXT_ALIGN_LEFT : LV_TEXT_ALIGN_RIGHT, caption[f]);
    value[f] = ui_label(box[f], 0, vy, right, c->font, C_FG, LV_TEXT_ALIGN_RIGHT, "--");
    /* the unit sits on the value's baseline */
    unit_l[f] = ui_label(box[f], right + 6, vy + vh - lv_font_get_line_height(&f_bar22) + 3, UNIT_W,
                         &f_bar22, C_CAPTION, LV_TEXT_ALIGN_LEFT, unit[f]);
    if (c->bar) {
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

void dash1280_s2k_create(lv_obj_t *scr)
{
    static const arc_colors_t colors = {C_FG, C_LIT, 0x24170A, 0x360C0C, 0x14181D};

    vm_init(&st);
    lv_obj_set_style_bg_color(scr, lv_color_hex(0x000000), 0);
    arc_tach_create(&tach, scr, 56, &colors);

    speed = ui_label(scr, 410, 142, 460, &f_seg168, C_FG, LV_TEXT_ALIGN_CENTER, "--");
    ui_label(scr, 540, 314, 200, &f_bar22, C_CAPTION, LV_TEXT_ALIGN_CENTER, "MPH");
    ui_rect(scr, 24, 332, 376, 2, C_LINE);
    ui_rect(scr, 880, 332, 376, 2, C_LINE);
    for (int i = 0; i < F_N; i++) {
        cell_create(scr, &cells[i]);
    }
    lamps_create(&lamps, scr, 428, 447, 28, &f_bar22, 10, 334, 166);
    overlay_create(&over, scr, 970, 166, &f_bar22, &f_bari96);
}

static void cell_set(field_t f, const char *text, bool warn)
{
    ui_text(value[f], text);
    ui_bg(box[f], warn ? C_WARN_BG : 0x000000);
    ui_text_color(cap[f], warn ? C_FG : C_CAPTION);
    ui_text_color(unit_l[f], warn ? C_FG : C_CAPTION);
}

static void bar_set(field_t f, int lit, bool warn)
{
    for (int i = 0; i < BAR_N; i++) {
        ui_quad_color(seg[f][i], i < lit ? (warn ? C_FG : C_LIT) : warn ? 0x7A0000 : 0x24170A);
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
    bar_set(F_FUEL, vm.fuel_pct < 0 ? 0 : (vm.fuel_pct * BAR_N + 99) / 100, vm.fuel_warn);
    bar_set(F_BOOST, (vm.boost_px * BAR_N + DASH_BOOST_FILL_W - 1) / DASH_BOOST_FILL_W, false);
    lamps_set(&lamps, &vm);
    overlay_set(&over, &vm);
}

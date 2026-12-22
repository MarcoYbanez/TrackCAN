#include <math.h>

#include "arc_tach.h"
#include "fonts/fonts.h"

#define CX 640.0f
#define HALF_W 600.0f /* half chord of the arc */
#define TOP_Y 36.0f   /* top of the tach band at the middle */
#define TACH_H 64.0f

/* A point at angle `a` from vertical, `depth` pixels inward from the tach's outer edge. */
static void arc_pt(const arc_tach_t *t, float a, float depth, float out[2])
{
    float r = t->radius - depth;

    out[0] = CX + r * sinf(a);
    out[1] = TOP_Y + t->radius - r * cosf(a);
}

static lv_obj_t *arc_segment(const arc_tach_t *t, lv_obj_t *scr, int i, int n, float gap_px,
                             float depth, float h)
{
    float step = 2 * t->half_angle / n, gap = gap_px / t->radius;
    float a0 = -t->half_angle + i * step + gap / 2, a1 = a0 + step - gap;
    float p[4][2];

    arc_pt(t, a0, depth, p[0]);
    arc_pt(t, a1, depth, p[1]);
    arc_pt(t, a1, depth + h, p[2]);
    arc_pt(t, a0, depth + h, p[3]);
    return ui_quad(scr, p);
}

void arc_tach_create(arc_tach_t *t, lv_obj_t *scr, float sag, const arc_colors_t *col)
{
    t->col = *col;
    t->radius = (HALF_W * HALF_W + sag * sag) / (2 * sag);
    t->half_angle = asinf(HALF_W / t->radius);

    for (int i = 0; i < SHIFT_N; i++) {
        t->shift[i] = arc_segment(t, scr, i, SHIFT_N, 8, -24, 14);
    }
    for (int i = 0; i < TACH_N; i++) {
        t->tach[i] = arc_segment(t, scr, i, TACH_N, 6, 0, TACH_H);
    }
    for (int i = 0; i <= 9; i++) {
        char text[2] = {(char)('0' + i), 0};
        float p[2];
        float a = -t->half_angle + i * 2 * t->half_angle / 9;

        a += i == 0 ? 0.008f : i == 9 ? -0.008f : 0;
        arc_pt(t, a, TACH_H + 22, p);
        ui_label(scr, (int)p[0] - 20, (int)p[1] - 17, 40, &f_bari34,
                 i * 1000 >= ZONE_RED_RPM ? C_RED : col->fg, LV_TEXT_ALIGN_CENTER, text);
    }
}

void arc_tach_update(arc_tach_t *t, const vm_t *vm, const dash_config_t *cfg)
{
    uint32_t full = cfg->rpm_full_scale;
    int lit = vm->rpm < 0 ? 0 : (int)(((uint32_t)vm->rpm * TACH_N + full / 2) / full);
    int top = vm->rpm < 0 ? 0 : dash_top_lit((uint16_t)vm->rpm, cfg);

    for (int i = 0; i < TACH_N; i++) {
        bool red = (i + 1) * (int)full / TACH_N > ZONE_RED_RPM;

        ui_quad_color(t->tach[i], red ? (i < lit ? C_RED : t->col.red_dim)
                                      : (i < lit ? t->col.lit : t->col.dim));
    }
    for (int i = 0; i < SHIFT_N; i++) {
        /* same 6/5/5 zones as today's shift lights */
        uint32_t on = i < 6 ? 0x22E05A : i < 11 ? C_AMBER : C_RED;

        ui_quad_color(t->shift[i], i < top && !vm->shift_flash_off ? on : t->col.shift_dim);
    }
}

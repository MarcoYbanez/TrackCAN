/* The curved segmented tach with shift lights, shared by layout B and its S2000-style iterations. */
#ifndef DASH1280_ARC_TACH_H
#define DASH1280_ARC_TACH_H

#include "common.h"

#define TACH_N 45 /* 200 rpm per segment */
#define SHIFT_N 16

typedef struct {
    uint32_t fg, lit, dim, red_dim, shift_dim;
} arc_colors_t;

typedef struct {
    float radius, half_angle;
    arc_colors_t col;
    lv_obj_t *tach[TACH_N], *shift[SHIFT_N];
} arc_tach_t;

/* `sag`: how many pixels lower the ends are than the middle. */
void arc_tach_create(arc_tach_t *t, lv_obj_t *scr, float sag, const arc_colors_t *col);
void arc_tach_update(arc_tach_t *t, const vm_t *vm, const dash_config_t *cfg);

#endif

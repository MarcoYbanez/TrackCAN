/* The lamps both layouts show: warning strip, turn arrows, high beam. A charge fault is not here: it
 * turns the layout's own battery box red. */
#ifndef DASH1280_LAMPS_H
#define DASH1280_LAMPS_H

#include "common.h"

#define STRIP_N 4

typedef struct {
    lv_obj_t *strip[STRIP_N], *turn_l, *turn_r, *beam;
} lamps_t;

/* The strip is 424 px wide. The turn arrows (60x44) sit in the top corners at `arrow_y`. */
void lamps_create(lamps_t *l, lv_obj_t *scr, int strip_x, int strip_y, int strip_h,
                  const lv_font_t *font, int arrow_y, int beam_x, int beam_y);
void lamps_set(const lamps_t *l, const vm_t *vm);

#endif

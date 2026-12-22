/*******************************************************
 * @file dash_eth_lamp.h
 * @brief The Ethanol warning lamp, drawn in code (TCAN-73) instead of in SquareLine.
 *
 * Same size (21x14) and look as the other lamps: a dim outline when nothing is wrong, the
 * border and a fuel drop lit in the state's colour when something is. M7 draws only; what the
 * state is comes from dash_view.c (dash_ethanol_state).
 *******************************************************/
#ifndef DASH_ETH_LAMP_H
#define DASH_ETH_LAMP_H

#include <stdint.h>

#include "dash_view.h"
#include "lvgl.h"

/* Creates the lamp on `parent` with its top-left corner at (x, y). Returns NULL if it could not. */
lv_obj_t *dash_eth_lamp_create(lv_obj_t *parent, int32_t x, int32_t y);

/* Shows the state: dim outline for NORMAL and NO_DATA, the colour of dash_ethanol_lamp_rgb() for the
 * rest, and STALE blinks (dash_ethanol_lamp_on). Call with every fresh snapshot. */
void dash_eth_lamp_show(lv_obj_t *lamp, dash_eth_state_t st, uint32_t now_ms);

#endif /* DASH_ETH_LAMP_H */

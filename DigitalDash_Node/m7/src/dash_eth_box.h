/*******************************************************
 * @file dash_eth_box.h
 * @brief Ethanol states on the existing ethanol box (TCAN-73): a coloured border, no icon, no text.
 *
 * LVGL labels have no text outline, so the state is a border drawn on the box tile
 * (ui_Ethanol_Overlay, drawn inside the tile so it cannot touch its neighbours or the screen edge),
 * plus red text for FAULT. M7 draws only; the state comes from dash_view.c (dash_ethanol_state).
 *******************************************************/
#ifndef DASH_ETH_BOX_H
#define DASH_ETH_BOX_H

#include <stdint.h>

#include "dash_view.h"
#include "lvgl.h"

/* NORMAL and NO_DATA: the box looks as always. DEGRADED amber border, FAULT red border and red text,
 * STALE violet border that blinks (dash_ethanol_box_on). Call after the box text is set, with every
 * fresh snapshot. */
void dash_eth_box_show(lv_obj_t *tile, lv_obj_t *label, dash_eth_state_t st, uint32_t now_ms);

#endif /* DASH_ETH_BOX_H */

/*******************************************************
 * @file dash_eth_box.h
 * @brief Ethanol states on the existing ethanol box (TCAN-73): a top accent bar and thin border, no
 * icon, no text. M7 draws only; the state comes from dash_view.c (dash_ethanol_state).
 *******************************************************/
#ifndef DASH_ETH_BOX_H
#define DASH_ETH_BOX_H

#include <stdint.h>

#include "dash_view.h"
#include "lvgl.h"

/* NORMAL and NO_DATA: the box looks as always. DEGRADED steady amber, FAULT flashing red, STALE
 * flashing violet (dash_ethanol_box_on). Call with every fresh snapshot. */
void dash_eth_box_show(lv_obj_t *tile, dash_eth_state_t st, uint32_t now_ms);

#endif /* DASH_ETH_BOX_H */

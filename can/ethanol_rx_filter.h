/*******************************************************
 * @file ethanol_rx_filter.h
 * @brief Ethanol Node CAN receive acceptance filter (TCAN-57): every constant in one place.
 *
 * Goal: reject the whole 0x500-0x5FF block (GPS/IMU and time sync, unused by the Ethanol Node)
 * and accept every other standard ID. Hardware only whitelists, so the accepted set
 * {0x000-0x4FF, 0x600-0x7FF} is covered by prefixes of the top 3 ID bits (SID10:8):
 *   RXB0, mask 0x400 (bit 10 only):  F0 = F1 = 0x000 -> SID10:8 = 0xx -> 0x000-0x3FF
 *   RXB1, mask 0x700 (bits 10:8):    F2 = 0x400 -> 0x400-0x4FF
 *                                    F3 = 0x600 -> 0x600-0x6FF
 *                                    F4 = 0x700 -> 0x700-0x7FF
 *                                    F5 = 0x400 (duplicate: every filter is written, never left
 *                                                 at its undefined power-on value)
 * Derivation and datasheet citations: docs/journal/2026-12-21-tcan57-ethanol-rx-filter.md
 * Pure constants, no hardware includes, so the host test can use it.
 *******************************************************/
#ifndef ETHANOL_RX_FILTER_H
#define ETHANOL_RX_FILTER_H

#include <stdint.h>

/* Each slot is 4 registers: SIDH, SIDL, EID8, EID0 (MCP2515 DS21801J Table 11-1). */
typedef struct {
    uint8_t base; /* address of xSIDH */
    uint16_t id;  /* filter ID, or mask bits, over SID10:0 */
} eth_rx_slot_t;

#define ETH_RX_SLOT_COUNT 8u

/* Masks first, then filters. RXM0 = 20h, RXM1 = 24h; RXF0..5 = 00h, 04h, 08h, 10h, 14h, 18h. */
static const eth_rx_slot_t ETH_RX_SLOTS[ETH_RX_SLOT_COUNT] = {
    {0x20, 0x400}, /* RXM0: applies to RXF0, RXF1 (RXB0) */
    {0x24, 0x700}, /* RXM1: applies to RXF2..RXF5 (RXB1) */
    {0x00, 0x000}, /* RXF0 */
    {0x04, 0x000}, /* RXF1 */
    {0x08, 0x400}, /* RXF2 */
    {0x10, 0x600}, /* RXF3 */
    {0x14, 0x700}, /* RXF4 */
    {0x18, 0x400}, /* RXF5 */
};

/* SIDH = ID[10:3]. SIDL = ID[2:0] in bits 7:5; EXIDE (bit 3) = 0: standard frames only. */
#define ETH_RX_SIDH(id) ((uint8_t)((id) >> 3))
#define ETH_RX_SIDL(id) ((uint8_t)(((id) & 0x07u) << 5))

/* RXM[1:0] = 00 (use filters), BUKT = 1 on RXB0 (roll over into RXB1). */
#define ETH_RXB0CTRL 0x04
#define ETH_RXB1CTRL 0x00
/* Bits that are writable and stable: RXM1, RXM0, BUKT (RXB0). RXB1 has no BUKT. */
#define ETH_RXB0CTRL_CHECK_MASK 0x64
#define ETH_RXB1CTRL_CHECK_MASK 0x60
/* Fallback when the filter cannot be verified: RXM = 11, mask/filters off (the pre-TCAN-57 setup). */
#define ETH_RXB0CTRL_ACCEPT_ALL 0x64
#define ETH_RXB1CTRL_ACCEPT_ALL 0x60

#endif /* ETHANOL_RX_FILTER_H */

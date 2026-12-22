/*******************************************************
 * @file ethanol_link.h
 * @brief Ethanol Node CAN-controller health rules (TCAN-57 follow-up). Pure functions, host tested.
 *
 * Source: MCP25625 DS20005282B. EFLG Register 4-31 (p.49): RX1OVR = bit 7, RX0OVR = bit 6, "must be
 * reset by MCU". CANSTAT Register 4-35: OPMOD<2:0> = bits 7:5, 000 Normal, 100 Configuration. RESET
 * (hardware or SPI) "sets Configuration mode" (Table 5-1, section 3.14), so a controller that lost
 * power or was reset reads OPMOD = 100 and has lost its bit timing and filters. Mask and filter
 * registers read back as 0 outside Configuration mode, so they cannot be verified while running; the
 * OPMOD check is the runtime reset detector.
 *******************************************************/
#ifndef ETHANOL_LINK_H
#define ETHANOL_LINK_H

#include <stdbool.h>
#include <stdint.h>

#define ETH_EFLG_RX1OVR 0x80u
#define ETH_EFLG_RX0OVR 0x40u
#define ETH_EFLG_OVR_MASK (ETH_EFLG_RX1OVR | ETH_EFLG_RX0OVR)
#define ETH_CANSTAT_OPMOD_MASK 0xE0u
#define ETH_CANSTAT_NORMAL 0x00u

/* RxOverflow stays set this long after the last overflow was seen (the heartbeat is 1 s). */
#define ETH_LINK_OVR_HOLD_MS 10000u
/* The CAN task checks CANSTAT and EFLG at this period, not every 5 ms poll. */
#define ETH_LINK_CHECK_MS 100u

typedef struct {
    bool seen;
    uint32_t last_ms;
} eth_ovr_latch_t;

/* Feed every EFLG read. Returns true when the chip flags must be cleared by the MCU. */
static inline bool eth_ovr_update(eth_ovr_latch_t *l, uint8_t eflg, uint32_t now_ms)
{
    if ((eflg & ETH_EFLG_OVR_MASK) == 0) {
        return false;
    }
    l->seen = true;
    l->last_ms = now_ms;
    return true;
}

static inline bool eth_ovr_active(const eth_ovr_latch_t *l, uint32_t now_ms)
{
    return l->seen && (uint32_t)(now_ms - l->last_ms) < ETH_LINK_OVR_HOLD_MS;
}

/* True when the controller is not in Normal mode: it was reset and must be initialised again. */
static inline bool eth_mcp_needs_reinit(uint8_t canstat)
{
    return (canstat & ETH_CANSTAT_OPMOD_MASK) != ETH_CANSTAT_NORMAL;
}

#endif /* ETHANOL_LINK_H */

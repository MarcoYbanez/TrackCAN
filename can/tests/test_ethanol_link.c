/* TCAN-57 follow-up: Ethanol Node controller health rules (can/ethanol_link.h). Expected values are
 * worked out by hand from MCP25625 DS20005282B: EFLG RX1OVR = 0x80, RX0OVR = 0x40; CANSTAT
 * OPMOD = bits 7:5, Normal 000, Configuration 100 (0x80, the value after any reset). */
#include <stdio.h>

#include "ethanol_link.h"

static int l_checks;
static int l_failures;
#define CHECK(c)                                                                                   \
    do {                                                                                           \
        l_checks++;                                                                                \
        if (!(c)) {                                                                                \
            l_failures++;                                                                          \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c);                                    \
        }                                                                                          \
    } while (0)

int main(void)
{
    eth_ovr_latch_t l = {0};

    CHECK(ETH_EFLG_OVR_MASK == 0xC0 && ETH_EFLG_RX1OVR == 0x80 && ETH_EFLG_RX0OVR == 0x40);

    /* Nothing seen: inactive, nothing to clear, even for the error counters' bits (bits 5:0). */
    CHECK(!eth_ovr_update(&l, 0x00, 1000) && !eth_ovr_active(&l, 1000));
    CHECK(!eth_ovr_update(&l, 0x3F, 1000) && !eth_ovr_active(&l, 1000));

    /* Each overflow bit alone latches and asks for a clear. */
    CHECK(eth_ovr_update(&l, 0x40, 2000) && eth_ovr_active(&l, 2000));
    l = (eth_ovr_latch_t){0};
    CHECK(eth_ovr_update(&l, 0x80, 2000) && eth_ovr_active(&l, 2000));

    /* Held 10 s after the last sighting: last = 2000, active through 11999, off at 12000. */
    CHECK(eth_ovr_active(&l, 11999) && !eth_ovr_active(&l, 12000));
    /* A new sighting restarts the hold. */
    CHECK(eth_ovr_update(&l, 0xC1, 11000) && eth_ovr_active(&l, 20999) && !eth_ovr_active(&l, 21000));
    /* A clean read does not shorten or extend it. */
    CHECK(!eth_ovr_update(&l, 0x00, 15000) && eth_ovr_active(&l, 20999));
    /* Timer wrap: sighting at 0xFFFFFFF0, now 0x10 is 32 ms later. */
    l = (eth_ovr_latch_t){0};
    (void)eth_ovr_update(&l, 0x40, 0xFFFFFFF0u);
    CHECK(eth_ovr_active(&l, 0x10u));

    /* Hold window that straddles the wrap: sighting 0x100 ms before 2^32, now 0x100 ms later but still
     * before the wrap: active; 10 s later: not. */
    l = (eth_ovr_latch_t){0};
    (void)eth_ovr_update(&l, 0x80, 0xFFFFF000u);
    CHECK(eth_ovr_active(&l, 0xFFFFF100u));
    CHECK(eth_ovr_active(&l, 0xFFFFF000u + 9999u));
    CHECK(!eth_ovr_active(&l, 0xFFFFF000u + 10000u));

    /* Re-init only when OPMOD is not Normal. 0x80 = Configuration after reset. */
    CHECK(!eth_mcp_needs_reinit(0x00));
    CHECK(eth_mcp_needs_reinit(0x80));
    CHECK(eth_mcp_needs_reinit(0x20)); /* Sleep */
    CHECK(eth_mcp_needs_reinit(0x40)); /* Loopback */
    CHECK(eth_mcp_needs_reinit(0x60)); /* Listen-only */
    CHECK(!eth_mcp_needs_reinit(0x0E)); /* ICOD bits are not the mode */
    CHECK(eth_mcp_needs_reinit(0xFF));  /* a missing chip reads all ones */

    printf("%d checks, %d failures\n", l_checks, l_failures);
    return l_failures != 0;
}

/*
 * Host test for the Ethanol Node receive filter (TCAN-57).
 *
 * The matcher below models the MCP2515/MCP25625 acceptance rule straight from the datasheet
 * (MCP2515 DS21801J sections 4.2, 4.5, registers 4-10, 4-11, 4-14, 4-15; MCP25625 DS20005282B
 * Fig 3-6, 3.7.2.1): it knows nothing about ethanol_rx_filter.h. Expected register bytes are
 * hand-computed literals. Mutants of the register image must be caught by the same checks.
 */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "ethanol_rx_filter.h"

static int g_fail;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); g_fail++; } } while (0)

/* Register image, addresses 0x00..0x27 (filters 0x00-0x1B, masks 0x20-0x27). */
typedef struct { uint8_t r[0x28]; } img_t;

static unsigned sid(const img_t *m, unsigned a) { return ((unsigned)m->r[a] << 3) | (m->r[a + 1] >> 5); }
static unsigned exide(const img_t *m, unsigned a) { return (m->r[a + 1] >> 3) & 1u; }

static int hit(const img_t *m, unsigned mask_a, const unsigned *fa, int nf, unsigned id, unsigned ext)
{
    for (int i = 0; i < nf; i++) {
        /* A filter only applies to frames of its EXIDE type; masked bits must be equal. */
        if (exide(m, fa[i]) == ext && ((id ^ sid(m, fa[i])) & sid(m, mask_a)) == 0) return 1;
    }
    return 0;
}

/* Accepted if RXB0 (mask 0x20, filters 0x00, 0x04) or RXB1 (mask 0x24, filters 0x08,0x10,0x14,0x18) matches. */
static int accepted(const img_t *m, unsigned id, unsigned ext)
{
    static const unsigned f0[] = {0x00, 0x04}, f1[] = {0x08, 0x10, 0x14, 0x18};
    return hit(m, 0x20, f0, 2, id, ext) || hit(m, 0x24, f1, 4, id, ext);
}

/* Intended behaviour, stated without the filter: reject exactly 0x500-0x5FF. */
static int want(unsigned id) { return !(id >= 0x500 && id <= 0x5FF); }

/* Hand-computed image: SIDH = id>>3, SIDL = (id&7)<<5. 0x400 -> 80 00, 0x700 -> E0 00, 0x600 -> C0 00. */
static img_t golden(void)
{
    img_t m;
    memset(&m, 0xFF, sizeof m); /* unwritten registers are undefined: poison them */
    static const uint8_t h[][3] = {
        {0x20, 0x80, 0x00}, {0x24, 0xE0, 0x00}, /* RXM0 = 0x400, RXM1 = 0x700 */
        {0x00, 0x00, 0x00}, {0x04, 0x00, 0x00}, /* RXF0, RXF1 = 0x000 */
        {0x08, 0x80, 0x00}, {0x10, 0xC0, 0x00}, /* RXF2 = 0x400, RXF3 = 0x600 */
        {0x14, 0xE0, 0x00}, {0x18, 0x80, 0x00}, /* RXF4 = 0x700, RXF5 = 0x400 */
    };
    for (unsigned i = 0; i < 8; i++) {
        m.r[h[i][0]] = h[i][1];
        m.r[h[i][0] + 1] = h[i][2];
        m.r[h[i][0] + 2] = 0;
        m.r[h[i][0] + 3] = 0;
    }
    return m;
}

/* Returns the number of IDs (standard) where the image disagrees with want(), plus extended leaks. */
static int errors(const img_t *m)
{
    int e = 0;
    for (unsigned id = 0; id < 0x800; id++) e += accepted(m, id, 0) != want(id);
    for (unsigned id = 0; id < 0x800; id++) e += accepted(m, id, 1); /* extended frames: none wanted */
    return e;
}

int main(void)
{
    img_t g = golden();

    /* 1. The firmware constants produce exactly the hand-computed registers. */
    for (unsigned i = 0; i < ETH_RX_SLOT_COUNT; i++) {
        unsigned b = ETH_RX_SLOTS[i].base, id = ETH_RX_SLOTS[i].id;
        CHECK(ETH_RX_SIDH(id) == g.r[b]);
        CHECK(ETH_RX_SIDL(id) == g.r[b + 1]);
    }
    CHECK(ETH_RX_SLOT_COUNT == 8);
    CHECK(ETH_RXB0CTRL == 0x04 && ETH_RXB1CTRL == 0x00); /* RXM=00; BUKT=1 on RXB0 only */
    /* Fallback (RXM=11, BUKT kept) and readback masks (RXM1:0, BUKT; bit 1 is a read-only copy). */
    CHECK(ETH_RXB0CTRL_ACCEPT_ALL == 0x64 && ETH_RXB1CTRL_ACCEPT_ALL == 0x60);
    CHECK(ETH_RXB0CTRL_CHECK_MASK == 0x64 && ETH_RXB1CTRL_CHECK_MASK == 0x60);
    /* Low ID bits go to SIDL[7:5]: none of the slot IDs exercises this, so check it directly. */
    CHECK(ETH_RX_SIDH(0x7FF) == 0xFF && ETH_RX_SIDL(0x7FF) == 0xE0 && ETH_RX_SIDL(0x001) == 0x20);
    /* All 8 mask and filter slots are distinct addresses: nothing left unwritten. */
    unsigned seen = 0;
    for (unsigned i = 0; i < ETH_RX_SLOT_COUNT; i++) seen |= 1u << (ETH_RX_SLOTS[i].base / 4);
    CHECK(seen == ((1u << 0) | (1u << 1) | (1u << 2) | (1u << 4) | (1u << 5) | (1u << 6) | (1u << 8) | (1u << 9)));

    /* 2. Boundary table, by hand (SID10:8 -> buffer): 0x000 0xx RXB0; 0x4FF 100 RXB1 F2;
     *    0x500 101 none; 0x501 none; 0x5FF none; 0x600 110 F3; 0x7FF 111 F4. */
    CHECK(accepted(&g, 0x000, 0) == 1);
    CHECK(accepted(&g, 0x3FF, 0) == 1);
    CHECK(accepted(&g, 0x4FF, 0) == 1);
    CHECK(accepted(&g, 0x500, 0) == 0);
    CHECK(accepted(&g, 0x501, 0) == 0);
    CHECK(accepted(&g, 0x5E0, 0) == 0);
    CHECK(accepted(&g, 0x5FF, 0) == 0);
    CHECK(accepted(&g, 0x600, 0) == 1);
    CHECK(accepted(&g, 0x7FF, 0) == 1);
    CHECK(accepted(&g, 0x7F0, 0) == 1); /* bench flood IDs stay accepted */
    CHECK(accepted(&g, 0x703, 0) == 1);
    CHECK(accepted(&g, 0x300, 0) == 1);
    CHECK(accepted(&g, 0x500, 1) == 0 && accepted(&g, 0x100, 1) == 0); /* extended frames rejected */

    /* 3. Exhaustive: every standard ID matches the intent, no extended frame passes. */
    CHECK(errors(&g) == 0);

    /* 4. Mutants. Each must make the exhaustive check fail. */
    img_t m;
    m = g; m.r[0x24] = 0xC0; CHECK(errors(&m) > 0);          /* RXM1 = 0x600 (bit 8 dropped): leaks 0x500 */
    m = g; m.r[0x20] = 0x00; CHECK(errors(&m) > 0);          /* RXM0 = 0: RXB0 accepts everything */
    m = g; m.r[0x24] = 0x00; CHECK(errors(&m) > 0);          /* RXM1 never written (POR 0): accepts everything */
    m = g; m.r[0x18] = 0xA0; CHECK(errors(&m) > 0);          /* unused RXF5 = 0x500: leaks the range */
    m = g; m.r[0x10] = 0x00; CHECK(errors(&m) > 0);          /* RXF3 left 0: 0x600-0x6FF lost */
    m = g; m.r[0x11] |= 0x08; CHECK(errors(&m) > 0);         /* RXF3 EXIDE=1: std 0x6xx lost, ext passes */
    m = g; m.r[0x01] |= 0x08; m.r[0x05] |= 0x08; CHECK(errors(&m) > 0); /* RXF0/1 EXIDE=1 */
    m = g; m.r[0x25] = 0x00; m.r[0x20] = 0x20; CHECK(errors(&m) > 0);  /* RXM0 = 0x100: wrong mask bit */

    /* 5. The undefined-filter trap, stated as checks. RXF5 left at 0 is harmless ONLY because
     *    RXM1 = 0x700 makes 0 match just 0x000-0x0FF. With RXM1 = 0x600 it would match 0x000-0x1FF
     *    and, worse, any filter value in a masked-out bit position decides the leak. */
    m = g; m.r[0x18] = 0x00; CHECK(errors(&m) == 0);
    m = g; m.r[0x18] = 0xFF; m.r[0x19] = 0xE0; CHECK(errors(&m) == 0); /* undefined std-type filter 0x7FF: in range */

    printf(g_fail ? "FAILED (%d)\n" : "ok: ethanol rx filter\n", g_fail);
    return g_fail != 0;
}

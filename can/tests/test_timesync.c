/*******************************************************
 * @file test_timesync.c
 * @brief Host tests for the TCAN-47 time model in can/common/trackcan_gpsimu.c.
 *
 * Expected numbers marked "hand" were worked out on paper from the formulas in the header, not produced by the
 * code. The simulations (clock drift in ppm, jitter, lost, duplicate and reordered frames, 71.58 min rollover,
 * reboot, GNSS loss) use a fixed pseudo-random sequence, so they are repeatable. NOTHING HERE IS MEASURED: the
 * clocks are simulated, the jitter is invented, and the tolerances only prove the logic, not the hardware.
 *******************************************************/

/*******************************************************
 * Includes
 *******************************************************/
#include <stdio.h>
#include <string.h>

#include "trackcan_gpsimu.h"

/*******************************************************
 * Macros
 *******************************************************/
#define CHECK(cond)                                                                                \
    do {                                                                                           \
        l_checks++;                                                                                \
        if (!(cond)) {                                                                             \
            l_failures++;                                                                          \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                 \
        }                                                                                          \
    } while (0)

#define S0 1765000000u /* an arbitrary UTC second */
#define US 1000000ll

/*******************************************************
 * Static Variables
 *******************************************************/
static int l_checks;
static int l_failures;
static uint32_t l_rng = 12345u;

/*******************************************************
 * Static Function Definitions
 *******************************************************/
/* Uniform integer in [-range, range], repeatable. */
static int64_t jit(int64_t range)
{
    l_rng = l_rng * 1664525u + 1013904223u;
    return range == 0 ? 0 : (int64_t)((l_rng >> 8) % (uint32_t)(2 * range + 1)) - range;
}

static int64_t llabs64(int64_t v)
{
    return v < 0 ? -v : v;
}

/* Simulated local clock: true time t (us) seen by a clock that is ppm fast, offset by off, 32 bit. */
static uint32_t clk(int64_t t, int64_t ppm, int64_t off)
{
    return (uint32_t)(t + t * ppm / 1000000 + off);
}

static void tb_params(struct gi_tb_params *p)
{
    gi_tb_params_default(p);
}

/* ------------------------------------------------------ estimator, by hand ------------------------------------------------------ */
static void test_estimator_hand(void)
{
    struct gi_clk_params p = {.floor_us = 2, .reject_us = 100, .max_ppm = 200, .skew_unc_ppm = 2};
    struct gi_clk_est e;
    uint64_t y;
    int64_t r;

    gi_clk_est_init(&e, &p);
    CHECK(!gi_clk_est_map(&e, 5, &y));
    CHECK(gi_clk_est_unc_us(&e, 0) == 0xFFFFFFFFu);
    CHECK(gi_clk_est_observe(&e, 1000000, 5000000, &r) == GI_CLK_INIT);
    /* hand: local runs 100 ppm fast: dx = 1 000 100 for dy = 1 000 000. skew = -100 * 1e9 / 1 000 100 = -99 990.0009998 -> -99 990 ppb */
    CHECK(gi_clk_est_observe(&e, 2000100, 6000000, &r) == GI_CLK_ACCEPTED);
    CHECK(e.skew_ppb == -99990);
    CHECK(e.sigma_us == 0);
    /* hand: map(3 000 200): dx = 1 000 100; dx * skew = -99 999 999 000 / 1e9 = -99.999999 -> rounds to -100; y = 6 000 000 + 1 000 100 - 100 = 7 000 000 */
    CHECK(gi_clk_est_map(&e, 3000200, &y) && y == 7000000u);
    /* and backwards: map(1 000 000) = 6 000 000 - 1 000 100 + 100 = 5 000 000 */
    CHECK(gi_clk_est_map(&e, 1000000, &y) && y == 5000000u);
    /* uncertainty after 2 points (skew not trusted yet, 200 ppm): age 1 s = 2 + 200 = 202 */
    CHECK(gi_clk_est_unc_us(&e, 2000100 + 1000000) == 202u);
    CHECK(gi_clk_est_observe(&e, 3000200, 7000000, &r) == GI_CLK_ACCEPTED && r == 0);
    CHECK(e.n == 3 && e.skew_ppb == -99990 && e.sigma_us == 0);
    /* hand: skew trusted (2 ppm): age 10 s = 2 + 0 + 20 = 22 */
    CHECK(gi_clk_est_unc_us(&e, 3000200 + 10000000) == 22u);
    CHECK(gi_clk_est_age_us(&e, 3000200 + 10000000) == 10000000u);
    CHECK(gi_clk_est_age_us(&e, 3000199) == 0u); /* before the anchor: no negative age */

    /* duplicate and reordered local time are ignored */
    CHECK(gi_clk_est_observe(&e, 3000200, 7000000, &r) == GI_CLK_ORDER);
    CHECK(gi_clk_est_observe(&e, 3000100, 6999900, &r) == GI_CLK_ORDER);

    /* one outlier (5 ms off) is rejected and changes nothing; the next good sample is accepted */
    CHECK(gi_clk_est_observe(&e, 4000300, 8000000 + 5000, &r) == GI_CLK_OUTLIER && r == 5000);
    CHECK(gi_clk_est_map(&e, 3000200, &y) && y == 7000000u);
    CHECK(gi_clk_est_observe(&e, 4000300, 8000000, &r) == GI_CLK_ACCEPTED);
    CHECK(e.outliers == 0);

    /* hand: the reference moves by +5 ms for good. 1st and 2nd outlier are rejected, the 3rd (all mutually consistent) is a step */
    CHECK(gi_clk_est_observe(&e, 5000400, 9005000, &r) == GI_CLK_OUTLIER);
    CHECK(gi_clk_est_observe(&e, 6000500, 10005000, &r) == GI_CLK_OUTLIER);
    CHECK(gi_clk_est_observe(&e, 7000600, 11005000, &r) == GI_CLK_STEP && e.steps == 1);
    /* the skew is kept: map(8 000 700) = 11 005 000 + 1 000 100 - 100 = 12 005 000 */
    CHECK(gi_clk_est_map(&e, 8000700, &y) && y == 12005000u);

    /* three outliers that disagree with each other are NOT a step */
    CHECK(gi_clk_est_observe(&e, 9000800, 13005000 + 40000, &r) == GI_CLK_OUTLIER);
    CHECK(gi_clk_est_observe(&e, 10000900, 14005000 - 40000, &r) == GI_CLK_OUTLIER);
    CHECK(gi_clk_est_observe(&e, 11001000, 15005000 + 90000, &r) == GI_CLK_OUTLIER);
    CHECK(e.steps == 1);

    /* reset forgets the model but keeps parameters and counters */
    gi_clk_est_reset(&e);
    CHECK(!gi_clk_est_map(&e, 1, &y) && e.p.max_ppm == 200 && e.steps == 1);
}

/* ------------------------------------------------------ estimator, simulated drift ------------------------------------------------------ */
static void test_estimator_drift(void)
{
    static const int64_t ppms[] = {20, -50, 100, -200};
    struct gi_clk_params p = {.floor_us = 2, .reject_us = 100, .max_ppm = 300, .skew_unc_ppm = 5};
    int i, k;

    for (i = 0; i < 4; i++) {
        struct gi_clk_est e;
        uint64_t y;
        int64_t worst = 0;
        int64_t ppm = ppms[i];

        gi_clk_est_init(&e, &p);
        for (k = 0; k < 40; k++) { /* no jitter: x = local clock, y = true time, 1 pulse per second */
            (void)gi_clk_est_observe(&e, clk(k * US, ppm, 777), (uint64_t)(k * US) + 1700000000000000ull, NULL);
        }
        /* hand: skew = (1e6 - dx)/dx * 1e9 with dx = 1e6 + ppm: for +20 ppm -19 999.6 ppb. Allow 2 ppb for the rounding of dx */
        {
            int64_t exp = -ppm * 1000000000ll / (1000000 + ppm);
            CHECK(llabs64(e.skew_ppb - exp) <= 2);
        }
        /* extrapolate 30 s ahead: error stays within 1 us */
        for (k = 40; k < 70; k++) {
            (void)(gi_clk_est_map(&e, clk(k * US, ppm, 777), &y));
            worst = llabs64((int64_t)y - ((int64_t)(k * US) + 1700000000000000ll)) > worst ? llabs64((int64_t)y - ((int64_t)(k * US) + 1700000000000000ll)) : worst;
        }
        CHECK(worst <= 2);
    }
}

static void test_estimator_jitter(void)
{
    struct gi_clk_params p = {.floor_us = 2, .reject_us = 300, .max_ppm = 300, .skew_unc_ppm = 5};
    struct gi_clk_est e;
    uint64_t y;
    int64_t worst = 0, ppm = 20;
    int k, out = 0;

    gi_clk_est_init(&e, &p);
    for (k = 0; k < 120; k++) { /* +-30 us of uniform noise on every local timestamp */
        if (gi_clk_est_observe(&e, clk(k * US, ppm, 0) + (uint32_t)jit(30), (uint64_t)(k * US), NULL) == GI_CLK_OUTLIER) {
            out++;
        }
    }
    CHECK(out == 0);
    /* the skew is learnt to a few ppm despite 30 us of noise at 1 s spacing (a single 2-point fit would be off by up to 60 ppm) */
    CHECK(llabs64(e.skew_ppb + 20000) < 5000);
    for (k = 0; k < 10; k++) { /* the second after the last observation: the noise itself plus 1 s of the residual skew error */
        int64_t err;

        CHECK(gi_clk_est_map(&e, clk(119 * US + k * 100000, ppm, 0), &y));
        err = llabs64((int64_t)y - (119 * US + k * 100000));
        worst = err > worst ? err : worst;
    }
    CHECK(worst < 40); /* of the order of the input noise */
    /* 20 s ahead the residual skew error shows: 3.8 ppm x 20 s is about 76 us on top of the noise. Measured in this simulation: 82 us.
     * This is why holdover uncertainty must be driven by a skew uncertainty (skew_unc_ppm), not by the jitter alone. */
    CHECK(gi_clk_est_map(&e, clk(139 * US, ppm, 0), &y) && llabs64((int64_t)y - 139 * US) < 120);
    CHECK(e.sigma_us > 0 && e.sigma_us < 40);
}

/* ------------------------------------------------------ UBX-TIM-TP and UTC ------------------------------------------------------ */
static void test_tim_tp(void)
{
    /* hand: 2026-12-17 00:00:00 UTC = unix 1 797 465 600. (1 797 465 600 - 315 964 800) / 604 800 = 2 449 weeks + 118 000 s?
     * Worked: 1 481 500 800 / 604 800 = 2449.6 -> week 2449 = 1 481 155 200 s, remainder 345 600 s = 4 days = 345 600 000 ms. */
    uint8_t pl[16] = {0x00, 0x70, 0x99, 0x14, /* towMS 345 600 000 = 0x14997000 */
                      0, 0, 0, 0,            /* towSubMS */
                      0xC0, 0xE0, 0xFF, 0xFF, /* qErr -8 000 ps = 0xFFFFE0C0 */
                      0x91, 0x09,            /* week 2449 = 0x0991 */
                      0x03,                  /* flags: UTC time base, UTC available, qErr valid, locked */
                      0x00};
    struct gi_tim_tp t;
    uint32_t u;

    CHECK(gi_ubx_tim_tp_parse(pl, 16, &t));
    CHECK(t.tow_ms == 345600000u && t.qerr_ps == -8000 && t.week == 2449 && t.utc_base && t.utc_available && !t.qerr_invalid && !t.not_locked);
    CHECK(gi_tim_tp_unix_sec(&t, 18, &u) && u == 1797465600u); /* UTC base: the leap seconds are not used */
    CHECK(!gi_ubx_tim_tp_parse(pl, 15, &t) && !gi_ubx_tim_tp_parse(pl, 17, &t));
    /* GNSS (GPS) time base: GPS time runs 18 s ahead of UTC (a leap second count the caller supplies): unix = GPS - leap */
    pl[14] = 0x00;
    CHECK(gi_ubx_tim_tp_parse(pl, 16, &t) && !t.utc_base);
    CHECK(gi_tim_tp_unix_sec(&t, 18, &u) && u == 1797465600u - 18u);
    /* TpNotLocked: week and tow may be invalid */
    pl[14] = 0x23;
    CHECK(gi_ubx_tim_tp_parse(pl, 16, &t) && t.not_locked && !gi_tim_tp_unix_sec(&t, 18, &u));
    /* UTC base without UTC available */
    pl[14] = 0x01;
    CHECK(gi_ubx_tim_tp_parse(pl, 16, &t) && !gi_tim_tp_unix_sec(&t, 18, &u));
    /* not on a whole second: the pulse is not aligned to the top of the second */
    pl[14] = 0x03;
    pl[0] = 0x01;
    CHECK(gi_ubx_tim_tp_parse(pl, 16, &t) && !gi_tim_tp_unix_sec(&t, 18, &u));
    pl[0] = 0x00;
    pl[4] = 0x01; /* sub-millisecond part */
    CHECK(gi_ubx_tim_tp_parse(pl, 16, &t) && !gi_tim_tp_unix_sec(&t, 18, &u));
}

/* ------------------------------------------------------ GNSS time base (producer) ------------------------------------------------------ */
/* One PPS edge k at true time L0 + k s, announced by a time message sent msg_after_us after the previous edge. */
static void edge_with_msg(struct gi_tb *tb, int64_t k, int64_t L0, int64_t ppm, int64_t jitter, enum gi_edge_result *res)
{
    int64_t t = L0 + k * US;

    gi_tb_on_time_msg(tb, clk(t - US + 80000, ppm, 0), S0 + (uint32_t)k, 0, false);
    *res = gi_tb_on_edge(tb, clk(t, ppm, 0) + (uint32_t)jit(jitter));
}

static void test_tb_basic(void)
{
    struct gi_tb_params p;
    struct gi_tb tb;
    struct gi_tb_status st;
    uint32_t sec, us;
    struct gi_sync_pair pair;
    int k;

    tb_params(&p);
    gi_tb_init(&tb, &p, 7);
    gi_tb_status(&tb, 0, &st);
    CHECK(st.state == GI_TS_NO_TIME && !st.time_valid && !st.pps_valid && st.unc_us == 0xFFFFFFFFu && st.holdover_age_s == 255);
    CHECK(!gi_tb_utc(&tb, 0, &sec, &us));

    /* time message for second S0 arrives at 80 ms, the edge at 1 000 000: age 920 ms, fresh */
    gi_tb_on_time_msg(&tb, 80000, S0, 0, false);
    CHECK(gi_tb_on_edge(&tb, 1000000) == GI_EDGE_LABELLED);
    gi_tb_status(&tb, 1000000, &st);
    CHECK(st.state == GI_TS_NO_TIME); /* one edge cannot validate its own label */
    gi_tb_on_time_msg(&tb, 1080000, S0 + 1, 0, false);
    CHECK(gi_tb_on_edge(&tb, 2000000) == GI_EDGE_LABELLED);
    gi_tb_status(&tb, 2000000, &st);
    CHECK(st.state == GI_TS_LOCKED && st.time_valid && st.pps_valid && st.holdover_age_s == 0);
    CHECK(st.unc_us == 2u); /* hand: floor 2, sigma 0, age 0 */
    CHECK(gi_tb_utc(&tb, 2500000, &sec, &us) && sec == S0 + 1 && us == 500000u);
    CHECK(gi_tb_utc(&tb, 1000000, &sec, &us) && sec == S0 && us == 0u);

    /* no message for the third edge while Locked: second taken from the model */
    CHECK(gi_tb_on_edge(&tb, 3000000) == GI_EDGE_EXTRAPOLATED);
    CHECK(gi_tb_utc(&tb, 3000000, &sec, &us) && sec == S0 + 2 && us == 0u);
    CHECK(tb.extrapolated == 1 && tb.labelled == 2);

    /* sync pair content while Locked: the last edge is the PPS capture, UTC second S0+2, lag = tx - capture */
    gi_tb_fill_pair(&tb, 3040000, 9, &pair);
    CHECK(pair.state == 1 && pair.pps_valid && pair.time_valid && pair.unix_sec == S0 + 2 && pair.pps_capture_us == 3000000u);
    CHECK(pair.sync_tx_us == 3040000u && pair.sync_seq == 9 && pair.clock_epoch == 7 && pair.uncertainty_valid && pair.uncertainty_us == 3); /* hand: floor 2 + ceil(40 000 us * 2 ppm = 0.08) = 3 */
    {
        tcan_frame_t s, u;
        struct gi_sync_pair back;
        struct gi_sync_rx rx;

        gi_sync_pack(&pair, &s, &u);
        CHECK(s.data[3] == 1); /* 3 us rounds UP to one 10 us step, never down to 0 */
        gi_sync_rx_init(&rx);
        CHECK(!gi_sync_rx_feed_us(&rx, &s, 1, 123456, &back));
        CHECK(gi_sync_rx_feed_us(&rx, &u, 2, 123999, &back));
        CHECK(back.uncertainty_us == 10u && back.unix_sec == S0 + 2 && back.pps_capture_us == 3000000u && back.sync_rx_us == 123456u && back.sync_tx_us == 3040000u);
    }

    /* two missed pulses are tolerated (age 2 s), the third missed one is not: Holdover after 2.5 s */
    gi_tb_status(&tb, 5000000, &st);
    CHECK(st.state == GI_TS_LOCKED);
    gi_tb_status(&tb, 5500000, &st);
    CHECK(st.state == GI_TS_LOCKED); /* age exactly 2.5 s */
    gi_tb_status(&tb, 5500001, &st);
    CHECK(st.state == GI_TS_HOLDOVER && st.time_valid && !st.pps_valid && st.holdover_age_s == 2);
    /* hand: 3 observations so the skew is trusted (2 ppm): 2 + 0 + ceil(2 500 001 * 2 / 1e6 = 5.000002) = 2 + 6 = 8 */
    CHECK(st.unc_us == 8u);
    gi_tb_fill_pair(&tb, 5500001, 10, &pair);
    CHECK(pair.state == 2 && !pair.pps_valid && pair.time_valid && pair.unix_sec == S0 + 4 && pair.uncertainty_us == 8 /* 3 000 000 + 2.5 s = S0 + 2 + 2.5 */);
    /* uncertainty only grows during holdover */
    {
        uint32_t prev = 0;

        for (k = 0; k < 20; k++) {
            gi_tb_status(&tb, 5500001u + (uint32_t)k * 50000000u, &st);
            if (st.state != GI_TS_HOLDOVER) {
                break;
            }
            CHECK(st.unc_us >= prev);
            prev = st.unc_us;
        }
    }
    /* expiry by age: 30 min after the last accepted edge (hand: 3 000 000 + 1 800 000 000) */
    gi_tb_status(&tb, 1803000000u, &st);
    CHECK(st.state == GI_TS_HOLDOVER);
    gi_tb_status(&tb, 1803000001u, &st);
    CHECK(st.state == GI_TS_EXPIRED && !st.time_valid && st.holdover_age_s == 254);
    CHECK(!gi_tb_utc(&tb, 1803000001u, &sec, &us));
    gi_tb_fill_pair(&tb, 1803000001u, 11, &pair);
    CHECK(pair.state == 3 && !pair.time_valid && pair.unix_sec == GI_U32_INVALID);
    /* after expiry a new edge starts from scratch: two labelled edges relock */
    gi_tb_on_time_msg(&tb, 1803000002u, S0 + 1800, 0, false);
    CHECK(gi_tb_on_edge(&tb, 1804000000u) == GI_EDGE_LABELLED);
    gi_tb_status(&tb, 1804000000u, &st);
    CHECK(st.state == GI_TS_NO_TIME);
    gi_tb_on_time_msg(&tb, 1804080000u, S0 + 1801, 0, false);
    CHECK(gi_tb_on_edge(&tb, 1805000000u) == GI_EDGE_LABELLED);
    gi_tb_status(&tb, 1805000000u, &st);
    CHECK(st.state == GI_TS_LOCKED);
}

static void test_tb_association(void)
{
    struct gi_tb_params p;
    struct gi_tb tb;
    enum gi_edge_result r = GI_EDGE_UNLABELLED;
    struct gi_tb_status st;
    uint32_t sec, us;

    tb_params(&p);

    /* a message older than 1.01 s at the edge is stale (it announces the NEXT pulse, so it cannot be older than a second), and with no model the edge stays unlabelled */
    gi_tb_init(&tb, &p, 1);
    gi_tb_on_time_msg(&tb, 0, S0, 0, false);
    CHECK(gi_tb_on_edge(&tb, 1010000) == GI_EDGE_LABELLED); /* exactly 1.01 s: still fresh */
    gi_tb_init(&tb, &p, 1);
    gi_tb_on_time_msg(&tb, 0, S0, 0, false);
    CHECK(gi_tb_on_edge(&tb, 1010001) == GI_EDGE_UNLABELLED && tb.tp_stale == 1);

    /* guard window (5 ms): a message within 5 ms AFTER an edge, or within 5 ms BEFORE one, could be on either side of it: dropped.
     * Edge, then a message 3 ms later: dropped; the next edge has no label. */
    gi_tb_init(&tb, &p, 1);
    gi_tb_on_time_msg(&tb, 80000, S0, 0, false);
    CHECK(gi_tb_on_edge(&tb, 1000000) == GI_EDGE_LABELLED);
    gi_tb_on_time_msg(&tb, 1003000, S0 + 1, 0, false);
    CHECK(tb.tp_guarded == 1 && !tb.tp_pending);
    gi_tb_on_time_msg(&tb, 1005000, S0 + 1, 0, false); /* exactly 5 ms: allowed */
    CHECK(tb.tp_guarded == 1 && tb.tp_pending);
    CHECK(gi_tb_on_edge(&tb, 2000000) == GI_EDGE_LABELLED);
    /* message 3 ms BEFORE the next edge (a message delayed by 997 ms): dropped at the edge */
    gi_tb_on_time_msg(&tb, 2997000, S0 + 2, 0, false);
    CHECK(gi_tb_on_edge(&tb, 3000000) == GI_EDGE_EXTRAPOLATED && tb.tp_guarded == 2 && tb.tp_stale == 0);
    gi_tb_on_time_msg(&tb, 2995000, S0 + 2, 0, false); /* exactly 5 ms before the next edge is allowed */
    CHECK(tb.tp_pending);

    /* A host that delays EVERY time message by 998 ms never gets a label (always inside the guard before the next edge). */
    gi_tb_init(&tb, &p, 1);
    {
        int64_t k;
        int labelled = 0;

        for (k = 1; k <= 10; k++) {
            gi_tb_on_time_msg(&tb, (uint32_t)((k - 1) * US + 998000), S0 + (uint32_t)k, 0, false);
            labelled += gi_tb_on_edge(&tb, (uint32_t)(k * US)) == GI_EDGE_LABELLED;
        }
        CHECK(labelled == 0);
    }
    /* KNOWN LIMIT, not a bug in the code: a delay of 1.03 s (the same message parsed 30 ms after the NEXT edge) is not detectable by timing.
     * The receiver locks with UTC exactly 1 s wrong. The only defence is the firmware rule (stamp the UART byte in its ISR, latency far
     * under 1 s) and the bench check against an independent time source (journal, bench test B3). */
    gi_tb_init(&tb, &p, 1);
    {
        int64_t k;

        for (k = 1; k <= 10; k++) { /* the message that announces second S0+k is sent after pulse k-1 but parsed 30 ms after pulse k */
            (void)gi_tb_on_edge(&tb, (uint32_t)(k * US));
            gi_tb_on_time_msg(&tb, (uint32_t)(k * US + 30000), S0 + (uint32_t)k, 0, false);
        }
        gi_tb_status(&tb, (uint32_t)(10 * US), &st);
        CHECK(st.state == GI_TS_LOCKED && tb.last_edge_unix == S0 + 9); /* pulse 10 is really second S0+10 */
    }

    /* a message that arrives after the edge announces the next one: it must not label this edge, and must survive */
    gi_tb_init(&tb, &p, 1);
    gi_tb_on_time_msg(&tb, 80000, S0, 0, false);
    CHECK(gi_tb_on_edge(&tb, 1000000) == GI_EDGE_LABELLED);
    gi_tb_on_time_msg(&tb, 2000500, S0 + 2, 0, false); /* late: edge 1 (S0+1) at 2 000 000 already happened */
    CHECK(gi_tb_on_edge(&tb, 2000000) == GI_EDGE_UNLABELLED); /* edge 1 was captured before the message was parsed: no label for it */
    CHECK(tb.tp_pending && tb.tp_unix == S0 + 2);

    /* two messages before one edge: the newer wins, the older is counted */
    gi_tb_init(&tb, &p, 1);
    gi_tb_on_time_msg(&tb, 80000, S0, 0, false);
    gi_tb_on_time_msg(&tb, 90000, S0 + 1, 0, false);
    CHECK(tb.tp_replaced == 1);
    CHECK(gi_tb_on_edge(&tb, 1000000) == GI_EDGE_LABELLED);
    CHECK(tb.last_edge_unix == S0 + 1);

    /* ambiguity: a label one second off is rejected against the model (2 edges, then a wrong label) */
    gi_tb_init(&tb, &p, 1);
    edge_with_msg(&tb, 0, 1000000, 0, 0, &r);
    edge_with_msg(&tb, 1, 1000000, 0, 0, &r);
    gi_tb_on_time_msg(&tb, 2080000, S0 + 3, 0, false); /* the true second of the next edge is S0+2 */
    CHECK(gi_tb_on_edge(&tb, 3000000) == GI_EDGE_INCONSISTENT && tb.inconsistent == 1);
    gi_tb_status(&tb, 3000000, &st);
    CHECK(st.state == GI_TS_LOCKED); /* one bad label does not drop the lock */
    edge_with_msg(&tb, 3, 1000000, 0, 0, &r);
    CHECK(r == GI_EDGE_LABELLED);
    CHECK(gi_tb_utc(&tb, 4000000, &sec, &us) && sec == S0 + 3 && us == 0);

    /* persistent off-by-one labels (a bug or a real step): three consistent ones become a step, and the lock must be won again */
    gi_tb_init(&tb, &p, 1);
    edge_with_msg(&tb, 0, 1000000, 0, 0, &r);
    edge_with_msg(&tb, 1, 1000000, 0, 0, &r);
    edge_with_msg(&tb, 2, 1000000, 0, 0, &r);
    gi_tb_on_time_msg(&tb, 3080000, S0 + 4, 0, false);
    CHECK(gi_tb_on_edge(&tb, 4000000) == GI_EDGE_INCONSISTENT);
    gi_tb_on_time_msg(&tb, 4080000, S0 + 5, 0, false);
    CHECK(gi_tb_on_edge(&tb, 5000000) == GI_EDGE_INCONSISTENT);
    gi_tb_on_time_msg(&tb, 5080000, S0 + 6, 0, false);
    CHECK(gi_tb_on_edge(&tb, 6000000) == GI_EDGE_STEP && tb.steps == 1);
    gi_tb_status(&tb, 6000000, &st);
    CHECK(st.state == GI_TS_HOLDOVER);
    gi_tb_on_time_msg(&tb, 6080000, S0 + 7, 0, false);
    CHECK(gi_tb_on_edge(&tb, 7000000) == GI_EDGE_LABELLED);
    gi_tb_status(&tb, 7000000, &st);
    CHECK(st.state == GI_TS_LOCKED && tb.reacquisitions == 1);

    /* a glitch: an edge 200 ms after the previous one is ignored */
    gi_tb_init(&tb, &p, 1);
    edge_with_msg(&tb, 0, 1000000, 0, 0, &r);
    CHECK(gi_tb_on_edge(&tb, 1200000) == GI_EDGE_GLITCH && tb.glitches == 1);
    CHECK(gi_tb_on_edge(&tb, 1499999) == GI_EDGE_GLITCH); /* exactly 0.5 s after is the first accepted */
    gi_tb_on_time_msg(&tb, 1100000, S0 + 1, 0, false);
    CHECK(gi_tb_on_edge(&tb, 1500000) != GI_EDGE_GLITCH); /* exactly the minimum gap of 500 000 us is not a glitch */

    /* qErr: 700 000 ps = 0.7 us rounds to 1 us; the sign is a parameter (0 = off, the default) */
    p.qerr_sign = 1;
    gi_tb_init(&tb, &p, 1);
    gi_tb_on_time_msg(&tb, 80000, S0, 700000, true);
    (void)gi_tb_on_edge(&tb, 1000000);
    gi_tb_on_time_msg(&tb, 1080000, S0 + 1, 700000, true);
    (void)gi_tb_on_edge(&tb, 2000000);
    CHECK(gi_tb_utc(&tb, 2000000, &sec, &us) && sec == S0 + 1 && us == 1);
    p.qerr_sign = -1;
    gi_tb_init(&tb, &p, 1);
    gi_tb_on_time_msg(&tb, 80000, S0, 700000, true);
    (void)gi_tb_on_edge(&tb, 1000000);
    gi_tb_on_time_msg(&tb, 1080000, S0 + 1, 700000, true);
    (void)gi_tb_on_edge(&tb, 2000000);
    CHECK(gi_tb_utc(&tb, 2000000, &sec, &us) && sec == S0 && us == 999999u); /* hand: S0+1 minus 1 us */
    p.qerr_sign = 1;
    gi_tb_init(&tb, &p, 1);
    gi_tb_on_time_msg(&tb, 80000, S0, 700000, false); /* qErr flagged invalid: not applied */
    (void)gi_tb_on_edge(&tb, 1000000);
    gi_tb_on_time_msg(&tb, 1080000, S0 + 1, 700000, false);
    (void)gi_tb_on_edge(&tb, 2000000);
    CHECK(gi_tb_utc(&tb, 2000000, &sec, &us) && sec == S0 + 1 && us == 0);
}

/* GNSS lost for a while with a drifting, jittery clock: the uncertainty must bound the error actually seen at reacquisition. */
static void test_tb_holdover_reacquisition(void)
{
    static const int64_t ppms[] = {20, -35, 75};
    static const int64_t gaps_s[] = {3, 30, 300, 1200};
    int i, g, k;

    for (i = 0; i < 3; i++) {
        for (g = 0; g < 4; g++) {
            struct gi_tb_params p;
            struct gi_tb tb;
            struct gi_tb_status st;
            enum gi_edge_result r;
            int64_t ppm = ppms[i];
            int64_t L0 = 1000000;
            uint32_t unc_before = 0;

            tb_params(&p);
            p.clk.skew_unc_ppm = 5;
            gi_tb_init(&tb, &p, 1);
            for (k = 0; k < 60; k++) {
                edge_with_msg(&tb, k, L0, ppm, 3, &r);
            }
            gi_tb_status(&tb, clk(L0 + 59 * US, ppm, 0), &st);
            CHECK(st.state == GI_TS_LOCKED);
            CHECK(llabs64(st.skew_ppb + ppm * 1000) < 2000); /* learnt to 2 ppm with 3 us of noise */
            /* GNSS lost: the next edge comes gaps_s later */
            k = 59 + (int)gaps_s[g] + 1;
            gi_tb_status(&tb, clk(L0 + (int64_t)k * US - 1, ppm, 0), &st);
            unc_before = st.unc_us;
            CHECK(st.state == GI_TS_HOLDOVER || gaps_s[g] <= 2);
            edge_with_msg(&tb, k, L0, ppm, 3, &r);
            if (gaps_s[g] > 2) {
                CHECK(r == GI_EDGE_LABELLED);
                /* the real error at the first edge back is what the model said it could be (the model is not allowed to be optimistic) */
                CHECK(tb.last_reacq_err_us <= unc_before);
                gi_tb_status(&tb, clk(L0 + (int64_t)k * US, ppm, 0), &st);
                CHECK(st.state == GI_TS_HOLDOVER); /* one edge back is not enough */
                edge_with_msg(&tb, k + 1, L0, ppm, 3, &r);
                gi_tb_status(&tb, clk(L0 + (int64_t)(k + 1) * US, ppm, 0), &st);
                CHECK(st.state == GI_TS_LOCKED && tb.reacquisitions == 1);
            } else {
                gi_tb_status(&tb, clk(L0 + (int64_t)k * US, ppm, 0), &st);
                CHECK(st.state == GI_TS_LOCKED && r == GI_EDGE_LABELLED);
            }
        }
    }
}

/* Rollover of the 32-bit microsecond clock while locked: 71.58 min = 4294.967296 s. */
static void test_tb_rollover(void)
{
    struct gi_tb_params p;
    struct gi_tb tb;
    struct gi_tb_status st;
    enum gi_edge_result r;
    uint32_t sec, us;
    int64_t L0, k, ppm = 20;
    int wrongs = 0;

    tb_params(&p);
    gi_tb_init(&tb, &p, 1);
    L0 = 0;
    /* run 80 minutes of pulses: the local counter wraps once at 4294.967296 s, mid-run */
    for (k = 1; k <= 4800; k++) {
        edge_with_msg(&tb, k, L0, ppm, 2, &r);
        if (k > 3 && r != GI_EDGE_LABELLED) {
            wrongs++;
        }
        if (k == 4294 || k == 4295 || k == 4800) {
            uint32_t local = clk(L0 + k * US, ppm, 0);

            gi_tb_status(&tb, local, &st);
            CHECK(st.state == GI_TS_LOCKED);
            CHECK(gi_tb_utc(&tb, local, &sec, &us) && llabs64((int64_t)sec * US + us - (int64_t)(S0 + (uint32_t)k) * US) <= 30);
        }
    }
    CHECK(wrongs == 0 && tb.inconsistent == 0 && tb.steps == 0);
    /* hand: the wrap happens between pulse 4294 (clock 4 294 000 000 + 85 880 = 4 294 085 880 < 4 294 967 296) and pulse 4295 (4 295 085 900) */
    CHECK(clk(4294 * US, ppm, 0) == 4294085880u && clk(4295 * US, ppm, 0) == 4295085900u - 4294967296u);
}

/* ------------------------------------------------------ network clock (receiver) ------------------------------------------------------ */
struct sim {
    struct gi_net_clk n;
    int64_t rx_ppm, rx_off, tx_off, jitter;
    uint8_t seq, epoch;
};

/* One pair at true time t: the producer stamps SyncTxUs = producer clock; the receiver stamps the frame at EOF = 240 us later (its own clock). */
static enum gi_net_result send_pair(struct sim *s, int64_t t, int64_t delay_true_us, bool pps)
{
    struct gi_sync_pair p;
    tcan_frame_t a, b;
    enum gi_net_result r;

    memset(&p, 0, sizeof(p));
    p.sync_seq = s->seq++;
    p.clock_epoch = s->epoch;
    p.state = 1;
    p.pps_valid = pps;
    p.time_valid = true;
    p.uncertainty_valid = true;
    p.uncertainty_us = 20;
    p.unix_sec = S0 + (uint32_t)(t / US);
    p.sync_tx_us = (uint32_t)(t + s->tx_off);
    p.pps_capture_us = (uint32_t)(t + s->tx_off) - 5000u; /* the edge was 5 ms before the sync frame: lag 5000 */
    gi_sync_pack(&p, &a, &b);
    (void)gi_net_feed(&s->n, &a, clk(t + delay_true_us, s->rx_ppm, s->rx_off) + (uint32_t)jit(s->jitter));
    r = gi_net_feed(&s->n, &b, clk(t + delay_true_us + 300, s->rx_ppm, s->rx_off));
    return r;
}

static void sim_init(struct sim *s, int64_t ppm, int64_t rx_off, int64_t tx_off, int64_t jitter)
{
    struct gi_net_params p;

    memset(s, 0, sizeof(*s));
    gi_net_params_default(&p);
    p.clk.max_ppm = 300;
    gi_net_init(&s->n, &p);
    s->rx_ppm = ppm;
    s->rx_off = rx_off;
    s->tx_off = tx_off;
    s->jitter = jitter;
    s->epoch = 4;
}

/* Receiver local time of true time t, mapped to the producer clock, minus the truth. */
static int64_t net_err(const struct sim *s, int64_t t)
{
    uint64_t py;
    uint64_t want = (uint64_t)(t + s->tx_off);

    if (!gi_net_to_producer(&s->n, clk(t, s->rx_ppm, s->rx_off), &py)) {
        return 1000000000ll;
    }
    return (int64_t)(py & 0xFFFFFFFFu) - (int64_t)(want & 0xFFFFFFFFu);
}

static void test_net_basic(void)
{
    struct sim s;
    int64_t k;
    uint64_t py, utc;
    uint32_t unc;

    sim_init(&s, 20, 5000, 123456, 0);
    CHECK(gi_net_state(&s.n, 0) == GI_TS_NO_TIME);
    CHECK(!gi_net_to_producer(&s.n, 0, &py));
    CHECK(send_pair(&s, 1 * US, 240, true) == GI_NET_USED);
    CHECK(gi_net_state(&s.n, clk(1 * US, 20, 5000)) == GI_TS_NO_TIME); /* one pair is not a lock */
    CHECK(send_pair(&s, 2 * US, 240, true) == GI_NET_USED);
    CHECK(gi_net_state(&s.n, clk(2 * US, 20, 5000)) == GI_TS_LOCKED);
    {
        int notused = 0;

        for (k = 3; k <= 60; k++) {
            notused += send_pair(&s, k * US, 240, true) != GI_NET_USED;
        }
        CHECK(notused == 0);
    }
    CHECK(llabs64(net_err(&s, 60 * US + 500000)) <= 2); /* noiseless drift of 20 ppm, 0.5 s after the last pair: within 2 us */
    CHECK(llabs64(net_err(&s, 90 * US)) <= 2);          /* 30 s of extrapolation */
    CHECK(s.n.used == 60 && s.n.missed == 0);

    /* UTC through the last PPS pair: the edge was 5 ms before the frame at 60 s, so UTC of local(60 s) is S0+60 s + 5 ms, given the 240 us delay was removed */
    CHECK(gi_net_to_utc(&s.n, clk(60 * US, 20, 5000), &utc, &unc));
    CHECK(llabs64((int64_t)utc - ((int64_t)(S0 + 60u) * US + 5000)) <= 2);
    CHECK(unc >= 20u + 50u && unc < 200u); /* producer's 20 + the receiver's floor 50 + a little */

    /* a duplicate and an older pair are counted, not used */
    s.seq = 59; /* the last used was seq 59 (60th pair, seq starts at 0) */
    CHECK(send_pair(&s, 61 * US, 240, true) == GI_NET_DUPLICATE);
    s.seq = 40;
    CHECK(send_pair(&s, 62 * US, 240, true) == GI_NET_REORDERED);
    CHECK(s.n.duplicates == 1 && s.n.reordered == 1 && s.n.used == 60);
    s.seq = 60;
    CHECK(send_pair(&s, 63 * US, 240, true) == GI_NET_USED && s.n.missed == 0);

    /* lost pairs: 5 skipped (seq 61..65), the gap is counted */
    s.seq = 66;
    CHECK(send_pair(&s, 70 * US, 240, true) == GI_NET_USED && s.n.missed == 5);
    CHECK(llabs64(net_err(&s, 70 * US)) <= 2);
}

static void test_net_loss_and_reacquisition(void)
{
    struct sim s;
    int64_t k;
    uint32_t last;

    sim_init(&s, -40, 77, 5000000, 0);
    for (k = 1; k <= 30; k++) {
        (void)send_pair(&s, k * US, 240, true);
    }
    last = clk(30 * US, -40, 77);
    /* the receiver's anchor is the frame start: 240 us before the arrival. Loss limit 3 s after it */
    CHECK(gi_net_state(&s.n, last + 3000000u) == GI_TS_LOCKED);
    CHECK(gi_net_state(&s.n, last + 3000000u + 1u) == GI_TS_HOLDOVER);
    /* uncertainty grows monotonically with the age and is >= the floor */
    {
        uint32_t prev = 0, u;
        int j;

        for (j = 0; j < 30; j++) {
            u = gi_net_unc_us(&s.n, last + (uint32_t)j * 1000000u);
            CHECK(u >= prev && u >= 50u);
            prev = u;
        }
    }
    /* error during a 20 s hole, then recovery with the next pair (lock_after is only for a first lock) */
    CHECK(llabs64(net_err(&s, 50 * US)) <= 2);
    s.seq = 50; /* seq 30..49 were sent but never heard */
    CHECK(send_pair(&s, 51 * US, 240, true) == GI_NET_USED);
    CHECK(gi_net_state(&s.n, clk(51 * US, -40, 77)) == GI_TS_LOCKED);
    CHECK(s.n.missed == 20);
    /* expiry: 30 min without a pair, then the model restarts and needs two pairs again */
    last = clk(51 * US, -40, 77);
    CHECK(gi_net_state(&s.n, last + 1800000000u) == GI_TS_HOLDOVER);
    CHECK(gi_net_state(&s.n, last + 1800000000u + 1000u) == GI_TS_EXPIRED);
    CHECK(send_pair(&s, (51 + 1801) * US, 240, true) == GI_NET_USED);
    CHECK(gi_net_state(&s.n, clk((51 + 1801) * US, -40, 77)) == GI_TS_NO_TIME);
    CHECK(send_pair(&s, (51 + 1802) * US, 240, true) == GI_NET_USED);
    CHECK(gi_net_state(&s.n, clk((51 + 1802) * US, -40, 77)) == GI_TS_LOCKED);
    CHECK(llabs64(net_err(&s, (51 + 1802) * US)) <= 2);
}

static void test_net_epoch_and_reboot(void)
{
    struct sim s;
    int64_t k;

    sim_init(&s, 10, 0, 1000000, 0);
    for (k = 1; k <= 20; k++) {
        (void)send_pair(&s, k * US, 240, true);
    }
    CHECK(gi_net_state(&s.n, clk(20 * US, 10, 0)) == GI_TS_LOCKED);
    /* the producer reboots: its clock restarts near 0, new ClockEpoch, sequence restarts. The old model must not survive */
    s.epoch = 5;
    s.seq = 0;
    s.tx_off = -(20 * US) + 300; /* producer counter ~ 300 us at true 20 s */
    CHECK(send_pair(&s, 21 * US, 240, true) == GI_NET_EPOCH_RESET && s.n.epoch_resets == 1);
    CHECK(gi_net_state(&s.n, clk(21 * US, 10, 0)) == GI_TS_NO_TIME);
    CHECK(send_pair(&s, 22 * US, 240, true) == GI_NET_USED);
    CHECK(gi_net_state(&s.n, clk(22 * US, 10, 0)) == GI_TS_LOCKED);
    CHECK(llabs64(net_err(&s, 22 * US)) <= 2);
    /* WITHOUT the new epoch tag the same jump is only an outlier chain, then a step: the tag is what makes it clean */
    s.tx_off += 7 * US;
    s.seq = 3;
    CHECK(send_pair(&s, 23 * US, 240, true) == GI_NET_OUTLIER);
    CHECK(send_pair(&s, 24 * US, 240, true) == GI_NET_OUTLIER);
    CHECK(send_pair(&s, 25 * US, 240, true) == GI_NET_STEP && s.n.steps == 1);
}

/* Both clocks wrap, at different moments, over 80 minutes. */
static void test_net_rollover(void)
{
    struct sim s;
    int64_t k;
    int bad = 0;

    sim_init(&s, 25, 4294967296ll - 600 * US, 4294967296ll - 1000 * US, 0); /* receiver wraps at 600 s, producer at 1000 s */
    for (k = 1; k <= 4800; k++) {
        if (send_pair(&s, k * US, 240, true) != GI_NET_USED) {
            bad++;
        }
        if (k == 599 || k == 601 || k == 999 || k == 1001 || k == 4800) {
            CHECK(llabs64(net_err(&s, k * US)) <= 2);
        }
    }
    CHECK(bad == 0 && s.n.outliers == 0 && s.n.steps == 0);
    /* receiver extrapolation across its own wrap with 3 s of no pairs: 4294.967 s after start is the 32-bit boundary of its clock */
    CHECK(llabs64(net_err(&s, 4800 * US + 2500000)) <= 3);
}

static void test_net_jitter(void)
{
    static const int64_t jit_us[] = {10, 30, 100};
    int i;

    for (i = 0; i < 3; i++) {
        struct sim s;
        int64_t k, worst = 0;
        int out = 0;

        sim_init(&s, 20, 0, 0, jit_us[i]);
        for (k = 1; k <= 300; k++) {
            if (send_pair(&s, k * US, 240, true) == GI_NET_OUTLIER) {
                out++;
            }
        }
        for (k = 0; k < 10; k++) {
            int64_t e = llabs64(net_err(&s, 300 * US + 100000 * k));

            worst = e > worst ? e : worst;
        }
        CHECK(out == 0);
        CHECK(worst <= 2 * jit_us[i] + 5); /* simulation only: of the order of the injected timestamp noise, never worse than twice it */
    }
}

static void test_net_delay_bias(void)
{
    struct sim s;
    int64_t k;

    /* The receiver's stamp comes 240 us after the frame start because the assumed delay says so. If the real delay is
     * 264 us (the long, fully stuffed frame) the whole offset is wrong by 24 us: a bias, not noise. This is the +-24 us of the
     * budget in the journal, and it is not averaged away. */
    sim_init(&s, 0, 0, 0, 0);
    for (k = 1; k <= 20; k++) {
        (void)send_pair(&s, k * US, 264, true);
    }
    CHECK(net_err(&s, 20 * US + 100000) == -24); /* the frame really started 24 us earlier than assumed: the mapping lags by that */
    sim_init(&s, 0, 0, 0, 0);
    for (k = 1; k <= 20; k++) {
        (void)send_pair(&s, k * US, 216, true);
    }
    CHECK(net_err(&s, 20 * US + 100000) == 24);
}

static void test_net_pair_loss_shapes(void)
{
    struct sim s;
    struct gi_sync_pair p;
    tcan_frame_t a, b, c;
    int64_t k;

    sim_init(&s, 0, 0, 0, 0);
    for (k = 1; k <= 5; k++) {
        (void)send_pair(&s, k * US, 240, true);
    }
    /* follow-up lost: the sync alone never reaches the estimator, the next sync replaces it */
    memset(&p, 0, sizeof(p));
    p.sync_seq = 5;
    p.clock_epoch = 4;
    p.state = 1;
    p.time_valid = true;
    p.unix_sec = S0;
    p.sync_tx_us = (uint32_t)(6 * US);
    gi_sync_pack(&p, &a, &b);
    CHECK(gi_net_feed(&s.n, &a, (uint32_t)(6 * US) + 240) == GI_NET_NONE);
    p.sync_seq = 6;
    p.sync_tx_us = (uint32_t)(7 * US);
    gi_sync_pack(&p, &c, &b);
    CHECK(gi_net_feed(&s.n, &c, (uint32_t)(7 * US) + 240) == GI_NET_NONE);
    CHECK(gi_net_feed(&s.n, &b, (uint32_t)(7 * US) + 540) == GI_NET_USED);
    CHECK(s.n.rx.unpaired == 1 && s.n.used == 6 && s.n.missed == 1);
    /* a follow-up that belongs to the earlier sync (reordered on the bus) is not paired with the current sync */
    p.sync_seq = 7;
    p.sync_tx_us = (uint32_t)(8 * US);
    gi_sync_pack(&p, &a, &b);
    p.sync_seq = 8;
    p.sync_tx_us = (uint32_t)(9 * US);
    gi_sync_pack(&p, &c, &b);
    CHECK(gi_net_feed(&s.n, &c, (uint32_t)(9 * US) + 240) == GI_NET_NONE);
    {
        tcan_frame_t old_followup;
        struct gi_sync_pair q = p;

        q.sync_seq = 7;
        q.sync_tx_us = (uint32_t)(8 * US);
        gi_sync_pack(&q, &a, &old_followup);
        CHECK(gi_net_feed(&s.n, &old_followup, (uint32_t)(9 * US) + 500) == GI_NET_NONE);
        CHECK(s.n.used == 6);
    }
}


/* Producer send sequence: 0x500 is built BEFORE the transmit time exists, 0x501 AFTER the controller reports it. */
static void test_two_call_flow(void)
{
    struct gi_tb_params p;
    struct gi_tb tb;
    struct gi_sync_pair a, b;
    tcan_frame_t s1, u1, s2, u2;
    struct gi_sync_rx rx;
    struct gi_sync_pair out;

    tb_params(&p);
    gi_tb_init(&tb, &p, 2);
    gi_tb_on_time_msg(&tb, 80000, S0, 0, false);
    (void)gi_tb_on_edge(&tb, 1000000);
    gi_tb_on_time_msg(&tb, 1080000, S0 + 1, 0, false);
    (void)gi_tb_on_edge(&tb, 2000000);

    /* step 1: 12 ms after the edge, predicted transmit time 2 012 000; only 0x500 goes out */
    gi_tb_fill_pair(&tb, 2012000, 5, &a);
    gi_sync_pack(&a, &s1, &u1);
    /* step 2: the controller says the frame really started at 2 013 456; 0x501 is rebuilt with that */
    gi_tb_fill_pair(&tb, 2013456, 5, &b);
    gi_sync_pack(&b, &s2, &u2);
    CHECK(memcmp(s1.data, s2.data, 8) == 0); /* 0x500 content does not depend on the real transmit time */
    gi_sync_rx_init(&rx);
    CHECK(!gi_sync_rx_feed_us(&rx, &s1, 1, 100, &out));
    CHECK(gi_sync_rx_feed_us(&rx, &u2, 2, 400, &out));
    CHECK(out.sync_tx_us == 2013456u && out.pps_capture_us == 2000000u && out.pps_valid && out.unix_sec == S0 + 1);
    CHECK(gi_us_diff(out.sync_tx_us, out.pps_capture_us) == 13456); /* lag 13.456 ms: inside the 16-bit field (65.534 ms) */

    /* the transmit was delayed 70 ms (bus-off recovery, a long queue): the lag no longer fits, the follow-up says "no PPS" */
    gi_tb_fill_pair(&tb, 2070000, 5, &b);
    gi_sync_pack(&b, &s2, &u2);
    CHECK(u2.data[6] == 0xFF && u2.data[7] == 0xFF);
    gi_sync_rx_init(&rx);
    CHECK(!gi_sync_rx_feed_us(&rx, &s1, 1, 100, &out)); /* 0x500 already went out claiming PpsValid */
    CHECK(gi_sync_rx_feed_us(&rx, &u2, 2, 400, &out) && !out.pps_valid); /* the receiver ANDs the two */
}

/* The 0x500 uncertainty byte saturates at 254 (2540 us or more): a receiver must treat that as unbounded, not as 2540 us. */
static void test_net_saturated_uncertainty(void)
{
    struct sim s;
    struct gi_sync_pair p;
    tcan_frame_t a, b;
    uint64_t utc;
    uint32_t unc;
    int64_t k;

    sim_init(&s, 0, 0, 0, 0);
    for (k = 1; k <= 3; k++) {
        (void)send_pair(&s, k * US, 240, true);
    }
    CHECK(gi_net_to_utc(&s.n, 3 * US, &utc, &unc) && unc < 1000u);
    memset(&p, 0, sizeof(p));
    p.sync_seq = 3;
    p.clock_epoch = 4;
    p.state = 1;
    p.pps_valid = p.time_valid = p.uncertainty_valid = true;
    p.uncertainty_us = 2540; /* hand: byte 254 */
    p.unix_sec = S0 + 4;
    p.sync_tx_us = (uint32_t)(4 * US);
    p.pps_capture_us = p.sync_tx_us - 1000;
    gi_sync_pack(&p, &a, &b);
    CHECK(a.data[3] == 254);
    (void)gi_net_feed(&s.n, &a, (uint32_t)(4 * US) + 240);
    CHECK(gi_net_feed(&s.n, &b, (uint32_t)(4 * US) + 540) == GI_NET_USED);
    CHECK(gi_net_to_utc(&s.n, 4 * US, &utc, &unc) && unc == 0xFFFFFFFEu);
}

/* ------------------------------------------------------ IMU FIFO (ST ISM330DHCX) ------------------------------------------------------ */
static void st_word(uint8_t w[7], uint8_t tag, uint32_t a, uint32_t b)
{
    w[0] = (uint8_t)(tag << 3);
    w[1] = (uint8_t)a;
    w[2] = (uint8_t)(a >> 8);
    w[3] = (uint8_t)(a >> 16) ;
    w[4] = (uint8_t)(a >> 24);
    w[5] = (uint8_t)b;
    w[6] = (uint8_t)(b >> 8);
}

static void st_ts(struct gi_st_fifo *f, uint32_t raw, struct gi_st_item *it)
{
    uint8_t w[7];

    st_word(w, GI_ST_TAG_TIMESTAMP, raw, 0);
    (void)gi_st_fifo_word(f, w, it);
}

static void st_sample(struct gi_st_fifo *f, bool accel, int16_t x, int16_t y, int16_t z, struct gi_st_item *it)
{
    uint8_t w[7];

    w[0] = (uint8_t)((accel ? GI_ST_TAG_ACCEL : GI_ST_TAG_GYRO) << 3);
    w[1] = (uint8_t)x;
    w[2] = (uint8_t)((uint16_t)x >> 8);
    w[3] = (uint8_t)y;
    w[4] = (uint8_t)((uint16_t)y >> 8);
    w[5] = (uint8_t)z;
    w[6] = (uint8_t)((uint16_t)z >> 8);
    (void)gi_st_fifo_word(f, w, it);
}

static void test_st_fifo(void)
{
    struct gi_st_cfg cfg = {0};
    struct gi_st_fifo f;
    struct gi_st_item it;
    uint8_t w[7];
    int k;

    /* hand: period in 1/1000 tick = coeff x 40 000 000 / 6667: coeff 1 = 5999.70 -> 6000; 4 (1667 Hz) = 23998.80 -> 23999; 8 (833 Hz) = 47997.60 -> 47998 */
    CHECK(gi_st_period_mticks(1) == 6000u && gi_st_period_mticks(4) == 23999u && gi_st_period_mticks(8) == 47998u);
    /* hand: 25 us per tick at FINE 0: 1000 mticks = 1 tick = 25 us; 40 000 ticks = 1 s */
    CHECK(gi_st_mticks_to_us(1000, 0) == 25u && gi_st_mticks_to_us(40000000ull, 0) == 1000000u);
    /* hand: FINE +10 = +1.5 %: 1000 ticks = 25 000 us / 1.015 = 24 630.54 -> 24 631; FINE -10: 25 000 / 0.985 = 25 380.7 -> 25 381 */
    CHECK(gi_st_mticks_to_us(1000000ull, 10) == 24631u && gi_st_mticks_to_us(1000000ull, -10) == 25381u);
    CHECK(gi_st_mticks_to_us(1000000ull, -128) == 30941u && gi_st_mticks_to_us(1000000ull, 127) == 21000u); /* hand: 25 000 / 0.808 = 30 940.6; 25 000 / 1.1905 = 20 999.6 */

    cfg.period_xl_mticks = cfg.period_g_mticks = gi_st_period_mticks(4);
    gi_st_fifo_init(&f, &cfg);

    /* a sample before any timestamp word has no time */
    st_sample(&f, true, 1, 2, 3, &it);
    CHECK(it.kind == GI_ST_ACCEL && !it.timed && it.v[0] == 1 && it.v[1] == 2 && it.v[2] == 3);

    /* other words are ignored: temperature tag 0x03 */
    st_word(w, 0x03, 0, 0);
    CHECK(gi_st_fifo_word(&f, w, &it) == GI_ST_NONE);

    /* timestamp 100 000 ticks, decimation 8: 8 accel and 8 gyro words, then the next timestamp 192 ticks later (8 x 23.9988 = 191.99) */
    st_ts(&f, 100000, &it);
    CHECK(it.kind == GI_ST_TIMESTAMP && it.timed && it.mticks == 100000000 && it.lost == 0);
    for (k = 0; k < 8; k++) {
        st_sample(&f, true, (int16_t)(-100 - k), (int16_t)k, 16384, &it);
        CHECK(it.timed && it.mticks == 100000000 + (int64_t)k * 23999);
        if (k == 0) {
            CHECK(it.v[0] == -100 && it.v[1] == 0 && it.v[2] == 16384); /* signed 16-bit little-endian */
        }
        st_sample(&f, false, 7, (int16_t)-7, 0, &it);
        CHECK(it.kind == GI_ST_GYRO && it.mticks == 100000000 + (int64_t)k * 23999);
    }
    st_ts(&f, 100192, &it); /* hand: expected 8 x 23 999 = 191 992, actual 192 000, difference 8 mticks, under half a period */
    CHECK(it.lost == 0 && f.lost_xl == 0 && f.lost_g == 0 && f.ts_ext == 100192);

    /* the group delay and the sample offset move the time, in mticks: 5 ticks delay, 2 ticks offset */
    f.cfg.group_delay_mticks = 5000;
    f.cfg.sample_offset_mticks = 2000;
    st_sample(&f, true, 0, 0, 0, &it);
    CHECK(it.mticks == 100192000 + 2000 - 5000);
    f.cfg.group_delay_mticks = f.cfg.sample_offset_mticks = 0;

    /* lost words: 6 of 8 accel words and all 8 gyro words arrive before the next timestamp. hand: elapsed 192 000, accel 6 x 23 999 = 143 994,
     * extra 48 006, (48 006 + 11 999) / 23 999 = 2.5 -> 2 lost; gyro 0 seen: extra 192 000 -> (192 000 + 11 999) / 23 999 = 8 lost */
    for (k = 0; k < 6; k++) {
        st_sample(&f, true, 0, 0, 0, &it);
    }
    /* the accel word above this loop was counted too: restart the interval cleanly */
    st_ts(&f, 100192, &it);
    for (k = 0; k < 6; k++) {
        st_sample(&f, true, 0, 0, 0, &it);
    }
    st_ts(&f, 100384, &it);
    CHECK(it.lost == 10 && f.lost_xl == 2 && f.lost_g == 8);
    /* exactly half a period of extra time is not a loss (11 999 of 23 999): an interval of 8 words + 12 ticks */
    for (k = 0; k < 8; k++) {
        st_sample(&f, true, 0, 0, 0, &it);
        st_sample(&f, false, 0, 0, 0, &it);
    }
    st_ts(&f, 100384 + 192 + 6, &it); /* 6 ticks = 6000 mticks, less than half a period: jitter */
    CHECK(it.lost == 0);

    /* 32-bit rollover of the timestamp word: 0xFFFFFF00, then 0x000000C0 = 448 ticks later */
    gi_st_fifo_init(&f, &cfg);
    st_ts(&f, 0xFFFFFF00u, &it);
    CHECK(it.mticks == 4294967040ll * 1000);
    st_ts(&f, 0x000000C0u, &it);
    CHECK(f.ts_ext == 4294967040ull + 448u && it.mticks == (4294967040ll + 448) * 1000 && f.timestamps == 2);

    /* a CFG_Change word restarts the counting (the caller must re-read the configuration) */
    st_word(w, GI_ST_TAG_CFG_CHANGE, 0, 0);
    CHECK(gi_st_fifo_word(&f, w, &it) == GI_ST_CFG_CHANGE && !f.have_ts);
    st_sample(&f, true, 0, 0, 0, &it);
    CHECK(!it.timed);

    /* only the accelerometer batched (gyro period 0): no gyro loss is ever reported */
    cfg.period_g_mticks = 0;
    gi_st_fifo_init(&f, &cfg);
    st_ts(&f, 1000, &it);
    st_sample(&f, true, 0, 0, 0, &it);
    st_ts(&f, 1024, &it);
    CHECK(it.lost == 0 && f.lost_g == 0);
    /* rounding: 60 ticks with no word seen = 60 000 / 23 999 = 2.5 periods, (60 000 + 11 999) / 23 999 = 3 lost (rounded to nearest, not down) */
    gi_st_fifo_init(&f, &cfg);
    st_ts(&f, 1000, &it);
    st_ts(&f, 1060, &it);
    CHECK(it.lost == 3 && f.lost_xl == 3);
}

/* The sensor's tick runs off by the part FINE does not correct (0.3 % here); host edges capture a data-ready pulse every sample.
 * Every FIFO sample is placed on the host clock from its reconstructed sensor time, with an anchor to the estimator only every 100 ms. */
static void test_imu_reconstruction(void)
{
    struct gi_clk_params p = {.floor_us = 25, .reject_us = 200, .max_ppm = 5000, .skew_unc_ppm = 100, .offset_tau_us = 400000, .skew_tau_us = 800000};
    struct gi_clk_est e;
    struct gi_st_cfg cfg = {0};
    struct gi_st_fifo f;
    struct gi_st_item it;
    const int8_t fine = 20;                       /* +3 % trim read from register 63h */
    const int64_t base = 4294000000ll;            /* host clock close to its wrap */
    const int64_t period_us = 600;                /* 1667 Hz: 600 us nominal; the clock runs 1.033 x fast (trim 3 % + 0.3 % residual) */
    int64_t n, worst = 0;
    uint64_t y;
    int out = 0, untimed = 0, bad = 0;

    cfg.period_xl_mticks = cfg.period_g_mticks = gi_st_period_mticks(4);
    gi_st_fifo_init(&f, &cfg);
    gi_clk_est_init(&e, &p);
    for (n = 0; n < 12000; n++) { /* 7.2 s */
        int64_t t_true = n * period_us * 1000 / 1033; /* host truth of sample n, us: ODR and tick share one clock, so a fast clock shortens the period too */
        int64_t host_cap = base + t_true + jit(4);    /* INT1 captured by GPT2 */
        /* sensor ticks at the true time: 40 kHz x (1 + 0.0015 x 20 + 0.003) per second */
        uint32_t raw = (uint32_t)(t_true * 40 * 1033 / 1000 / 1000 + 5000);

        if (n % 8 == 0) {
            st_ts(&f, raw, &it);
        }
        st_sample(&f, true, 0, 0, 0, &it);
        if (!it.timed) {
            untimed++;
            continue;
        }
        {
            uint64_t sens_us = gi_st_mticks_to_us((uint64_t)it.mticks, fine);

            if (n % 167 == 0) { /* about every 100 ms */
                out += gi_clk_est_observe(&e, (uint32_t)sens_us, (uint64_t)host_cap, NULL) == GI_CLK_OUTLIER;
            }
            if (n >= 6000) {
                int64_t err;

                bad += !gi_clk_est_map(&e, (uint32_t)sens_us, &y);
                err = llabs64((int64_t)y - (base + t_true));
                worst = err > worst ? err : worst;
            }
        }
    }
    CHECK(untimed == 0 && bad == 0 && out == 0);
    /* simulation: ticks are 25 us quantized (+-12.5 us), the timestamp word every 8 samples adds that quantization to each sample, plus 4 us of capture noise */
    CHECK(worst <= 40);
    /* the learnt skew is what the trim leaves: corrected sensor time runs 1.033 / 1.03 = 1.002913 fast, so skew = 1 / 1.002913 - 1 = -2 904 ppm (hand) */
    CHECK(llabs64(e.skew_ppb + 2904000) < 40000);
}

/*******************************************************
 * Public Function Definitions
 *******************************************************/
int main(void)
{
    test_estimator_hand();
    test_estimator_drift();
    test_estimator_jitter();
    test_tim_tp();
    test_tb_basic();
    test_tb_association();
    test_tb_holdover_reacquisition();
    test_tb_rollover();
    test_net_basic();
    test_net_loss_and_reacquisition();
    test_net_epoch_and_reboot();
    test_net_rollover();
    test_net_jitter();
    test_net_delay_bias();
    test_net_pair_loss_shapes();
    test_two_call_flow();
    test_net_saturated_uncertainty();
    test_st_fifo();
    test_imu_reconstruction();

    printf("%d checks, %d failures\n", l_checks, l_failures);
    return l_failures == 0 ? 0 : 1;
}

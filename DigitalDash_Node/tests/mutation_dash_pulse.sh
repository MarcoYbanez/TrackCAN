#!/usr/bin/env bash
# Mutation check for dash_pulse.c: each mutant is a deliberate bug; test_dash_pulse must FAIL on it.
# A mutant that passes means the tests are too weak. Run from anywhere: DigitalDash_Node/tests/mutation_dash_pulse.sh
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/../shared/dash_pulse.c"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
survived=0
n=0
mutate() { # description, sed expression
    n=$((n + 1))
    sed -E "$2" "$SRC" > "$TMP/dash_pulse.c"
    if cmp -s "$SRC" "$TMP/dash_pulse.c"; then echo "BAD MUTANT (no change): $1"; survived=$((survived + 1)); return; fi
    cc -std=c11 -I"$HERE/../shared" "$TMP/dash_pulse.c" "$HERE/test_dash_pulse.c" -o "$TMP/t" 2>/dev/null \
        || { echo "BAD MUTANT (does not compile): $1"; survived=$((survived + 1)); return; }
    if "$TMP/t" >/dev/null 2>&1; then echo "SURVIVED: $1"; survived=$((survived + 1)); else echo "killed:   $1"; fi
}
mutate "rpm: 60 -> 30"                       's/60ull \* tick_hz \+ d/30ull * tick_hz + d/'
mutate "rpm: no rounding"                    's/v = \(60ull \* tick_hz \+ d \/ 2u\) \/ d;/v = (60ull * tick_hz) \/ d;/'
mutate "rpm: ignores pulses per rev"         's/uint64_t d = \(uint64_t\)period_ticks \* ppr;/uint64_t d = (uint64_t)period_ticks;/'
mutate "rpm: allows 16 bit overflow"         's/v > 0xFFFFu/v > 0xFFFFFu/'
mutate "speed: ignores final drive"          's/period_ticks \* pps \* ratio_x1000 \* 25u/period_ticks * pps * 1000u * 25u/'
mutate "speed: circumference dropped"        's/tick_hz \* 1000u \* circ_mm \* 9u \+ d/tick_hz * 1000u * 9u + d/'
mutate "speed: 9 -> 10"                      's/tick_hz \* 1000u \* circ_mm \* 9u \+ d/tick_hz * 1000u * circ_mm * 10u + d/'
mutate "speed: unconfigured circumference accepted" 's/ratio_x1000 == 0 \|\| circ_mm == 0\) \{/ratio_x1000 == 0) {/'
mutate "cfg_from_speed: min/max swapped"     's/c->min_period_ticks = lo;/c->min_period_ticks = hi;/'
mutate "cfg_from_rpm: min/max swapped"       's/c->min_period_ticks = rpm_to_period\(rpm_max/c->min_period_ticks = rpm_to_period(rpm_min/'
mutate "us_to_ticks: no rounding"            's/ \+ 500000u\) \/ 1000000u/) \/ 1000000u/'
mutate "diff: no 16 bit mask"                's/\(bits >= 32u\) \? 0xFFFFFFFFu : \(\(1u << bits\) - 1u\)/0xFFFFFFFFu/'
mutate "timeout: >= -> >"                    's/\(uint32_t\)\(now_ms - t->last_ok_ms\) >= t->cfg.timeout_ms/(uint32_t)(now_ms - t->last_ok_ms) > t->cfg.timeout_ms/'
mutate "timeout removed (last value kept)"   's/t->state = DASH_PULSE_NO_PULSES;$/;/'
mutate "timeout not wrap safe"               's/\(uint32_t\)\(now_ms - t->last_ok_ms\) >= t->cfg.timeout_ms/now_ms >= t->last_ok_ms + t->cfg.timeout_ms/'
mutate "glitch below min accepted"           's/period_ticks < t->cfg.min_period_ticks \|\| period_ticks == 0/period_ticks == 0/'
mutate "min boundary off by one"             's/period_ticks < t->cfg.min_period_ticks/period_ticks <= t->cfg.min_period_ticks/'
mutate "too slow accepted"                   's/overflow \|\| period_ticks > t->cfg.max_period_ticks/0/'
mutate "max boundary off by one"             's/period_ticks > t->cfg.max_period_ticks/period_ticks >= t->cfg.max_period_ticks/'
mutate "overflow flag ignored"               's/overflow \|\| period_ticks/period_ticks/'
mutate "glitch refreshes the timeout"        's/t->glitches\+\+;/t->glitches++; t->last_ok_ms = now_ms;/'
mutate "remainder after glitch kept"         's/t->skip_next = true;/t->skip_next = false;/'
mutate "capture count change ignored"        's/if \(count != t->last_count\) \{/if (1) {/'
mutate "initial state OK"                    's/t->state = DASH_PULSE_NO_PULSES;\n    t->period/X/; s/^    t->state = DASH_PULSE_NO_PULSES;$/    t->state = DASH_PULSE_OK;/'
echo "$n mutants, $survived survived"
[ "$survived" -eq 0 ]

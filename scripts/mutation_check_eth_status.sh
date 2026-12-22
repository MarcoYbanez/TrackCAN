#!/usr/bin/env bash
# TCAN-57 mutation check: each mutant is a deliberate bug in the Ethanol status rules, the Dash
# decoding or the ethanol box state mapping. The named host test must FAIL on it. A survivor means the
# tests are too weak. Edits the sources in place and restores them on exit (do not run with unsaved
# edits in those files).   scripts/mutation_check_eth_status.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
cmake -S "$ROOT/can" -B "$TMP/can" >/dev/null && cmake -S "$ROOT/DigitalDash_Node/tests" -B "$TMP/dash" >/dev/null || exit 2
restore() { for f in "$TMP"/bak/*.path; do [ -e "$f" ] && cp "${f%.path}" "$ROOT/$(cat "$f")"; done; rm -rf "$TMP"; }
mkdir "$TMP/bak"; trap restore EXIT
survived=0
mutate() { # file, build dir, ctest name, description, sed expression
    local f="$1" b="$TMP/$2" t="$3"
    cp "$ROOT/$f" "$TMP/bak/$(basename "$f")"; echo "$f" > "$TMP/bak/$(basename "$f").path"
    sed -E "$5" "$TMP/bak/$(basename "$f")" > "$ROOT/$f"
    if cmp -s "$TMP/bak/$(basename "$f")" "$ROOT/$f"; then echo "BAD MUTANT (no change): $4"; survived=$((survived + 1))
    elif ! cmake --build "$b" >/dev/null 2>&1; then echo "BAD MUTANT (does not build): $4"; survived=$((survived + 1))
    elif ctest --test-dir "$b" -R "^$t\$" >/dev/null 2>&1; then echo "SURVIVED: $4"; survived=$((survived + 1))
    else echo "killed:   $4"; fi
    cp "$TMP/bak/$(basename "$f")" "$ROOT/$f"
}
L=can/ethanol_link.h
mutate $L can ethanol_link "overflow mask drops RX1OVR"        's/ETH_EFLG_RX1OVR 0x80u/ETH_EFLG_RX1OVR 0x00u/'
mutate $L can ethanol_link "overflow mask wrong bit 0x20"      's/ETH_EFLG_RX0OVR 0x40u/ETH_EFLG_RX0OVR 0x20u/'
mutate $L can ethanol_link "hold boundary off by one"          's/< ETH_LINK_OVR_HOLD_MS/<= ETH_LINK_OVR_HOLD_MS/'
mutate $L can ethanol_link "hold 10 s -> 1 s"                  's/OVR_HOLD_MS 10000u/OVR_HOLD_MS 1000u/'
mutate $L can ethanol_link "latch ignores new sighting time"   's/l->last_ms = now_ms;//'
mutate $L can ethanol_link "no wrap-safe subtraction"          's/\(uint32_t\)\(now_ms - l->last_ms\) < ETH_LINK_OVR_HOLD_MS/now_ms < l->last_ms + ETH_LINK_OVR_HOLD_MS/'
mutate $L can ethanol_link "reinit mask ignores bit 7"         's/OPMOD_MASK 0xE0u/OPMOD_MASK 0x60u/'
mutate $L can ethanol_link "reinit mask includes ICOD"         's/OPMOD_MASK 0xE0u/OPMOD_MASK 0xEEu/'
D=can/dash.c
mutate $D can trackcan "dash: filter bit read as overflow"     's/out->ethanol_rx_filter_fault = hb.rx_filter_fault != 0;/out->ethanol_rx_filter_fault = hb.rx_overflow != 0;/'
mutate $D can trackcan "dash: reinit bit dropped"              's/out->ethanol_mcp_reinit = hb.mcp_reinit != 0;/out->ethanol_mcp_reinit = false;/'
mutate $D can trackcan "dash: never-seen heartbeat lost in grace" 's/> DASH_ETHANOL_BOOT_ALERT_MS;/>= 0;/'
mutate $D can trackcan "dash: signal valid ignored"            's/out->ethanol_signal_valid = \(e.signal_valid != 0\);/out->ethanol_signal_valid = true;/'
mutate $D can trackcan "dash: fault code keeps 8 bits"         's/out->ethanol_fault_code = hb.fault_code;/out->ethanol_fault_code = buf[0];/'
V=DigitalDash_Node/shared/dash_view.c
mutate $V dash dash_view "state: signal invalid not a fault"   's/ \|\| !d->ethanol_signal_valid//'
mutate $V dash dash_view "state: defaulted output not a fault" 's/ \|\| d->ethanol_output_default//'
mutate $V dash dash_view "state: code 5 is a fault"            's/ && d->ethanol_fault_code != 5//'
mutate $V dash dash_view "state: code 5 not advisory"          's/ \|\| d->ethanol_fault_code == 5//'
mutate $V dash dash_view "state: overflow ignored"             's/ \|\| d->ethanol_rx_overflow//'
mutate $V dash dash_view "state: filter fault ignored"         's/d->ethanol_rx_filter_fault \|\| //'
mutate $V dash dash_view "state: mcp reinit ignored"           's/ \|\| d->ethanol_mcp_reinit\)/)/'
mutate $V dash dash_view "state: lost heartbeat ignored"       's/ \|\| d->ethanol_status_lost//'
mutate $V dash dash_view "state: dac warning ignored"          's/d->ethanol_dac_warning \|\| //'
mutate $V dash dash_view "state: stale shows as fault"         's/return DASH_ETH_STALE;$/return DASH_ETH_FAULT;/'
mutate $V dash dash_view "state: never+alert is no-data"       's/d->ethanol_alert \? DASH_ETH_STALE : DASH_ETH_NO_DATA/DASH_ETH_NO_DATA/'
mutate $V dash dash_view "lamp: fault not state 2"          's/return 2;/return 3;/'
mutate $V dash dash_view "lamp: degraded not state 3"       's/return 3;/return 2;/'
mutate $V dash dash_view "lamp: stale not state 4"          's/return 4;/return 2;/'
mutate $V dash dash_view "lamp: normal lit"                 's/    default:/    case DASH_ETH_NORMAL:\n        return 1;\n    default:/'
mutate $V dash dash_view "rgb: amber changed"               's/0xFFB300u/0xFFB301u/'
mutate $V dash dash_view "rgb: red changed"                 's/0xFF2A2Au/0xFF2A2Bu/'
mutate $V dash dash_view "rgb: violet changed"              's/0xB266FFu/0xB266FEu/'
mutate $V dash dash_view "blink: bit 8 instead of 9"        's/now_ms >> 9/now_ms >> 8/'
mutate $V dash dash_view "blink: phase inverted"            's/== 0u;$/!= 0u;/'
mutate $V dash dash_view "blink: every state blinks"        's/st != DASH_ETH_STALE \|\| //'
echo "survivors: $survived"; exit $((survived != 0))

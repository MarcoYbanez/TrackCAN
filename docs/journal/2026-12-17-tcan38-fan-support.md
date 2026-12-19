# 2026-12-17 TCAN-38: fan support and LCD-adapter mounting tail on the Dash shield

Result in `PCB/Dash_Shield/`; design record `PCB/Dash_Shield/docs/design-notes.md`; owner checklist `docs/user-todo/dash-shield-todo.md`.
Branch `TCAN-38-fan-support-dash-shield`, based on the committed TCAN-35 shield with the TCAN-37 review (PR #23, unmerged) merged in.

## What was built
- **Fan rail:** F3 0.315 A T (own fuse, after Q1 and D3, separate from F2) -> LM2940T-12.0 (TO-220) -> J7 (KK 22-23-2041, friction lock).
  Battery 12.0-14.8 V gives 11.19-12.60 V on the fan; the window below about 11.6 V (cranking) is not held (default, OPEN).
- **PWM:** PA6 (D3, TIM13_CH1) -> 2N3904 open collector, 5 V pull-up: high-Z in reset = line high. **Tach:** PB4 (D10, TIM3_CH1), 3.3 V pull-up,
  RC filter, 5.1 V clamp. **NTC inputs:** A0 (PC0) inlet, A1 (PF8) LCD panel, both through 47 k.
- **Tail:** outline 80 x 82.3 mm, four M3 holes 73 x 49 mm apart matching the LCD adapter (read from its PCB), Uno body untouched.
- **Checks added:** `check_fan.py`, `check_mech.py`, `verify_independent.py`, `check_jlc.py`; build clean (ERC 0, DRC 0 / 0 / 0).

## Decisions made without the owner (flag these)
- Fan fuse 0.315 A and the LDO (not a buck): see notes 4.1. Cranking window left open. Friction-lock KK connector chosen; positive-latch alternative open.
- NPN PWM stage instead of the owned 2N7000 (gate threshold up to 3.0 V at a 3.3 V pin).
- D4 (the only SMD part) moved to JLC assembly because the owner cannot hand-solder SMD; the shield order is now PCB + assembly for one part.
- 47 k NTC series resistors (mis-mating protection), pattern shifted 0.7 mm from corner alignment so a standoff clears the shield's own Uno hole.

## What the checks found (and fixed) on the way
- First placement moved four existing parts (the legalizer search area grew with the outline): fixed, the script now proves 32 of 32 unmoved.
- The tail holes' courtyard clashed with the Uno hole keep-out and a hole was nudged by the legalizer to y = 0.25 mm: holes fixed in place, courtyards removed.
- The 12 V fuse numbering "0034.3114" was a guess from a pattern: the Schurter FST table was read, and the fuse was then changed to 0034.3112 (0.315 A) for a clearer clearing band.
- UM2488 lists TIM3_CH1 on both PA6 and PB4; DS12923 shows PA6 also has TIM13_CH1 (AF9): no conflict.

## Sources read [verified]
Fan datasheet, TI LM2940, ST DS12923 Rev 3 and UM2488, onsemi 2N3904/2N7000/1N52xxB, ST L4940, Schurter FST 5x20, Vishay NTCLE100E3, Molex KK 6373 page and drawing, JLC parts API.
Missing: RM0399, Littelfuse 1.5KE24A, OKI-78SR, FQP47P06, Nichicon UPV ESR, the 22-01-3047 housing datasheet, Youritech NTC table, the project transient profile.

## Open
See design-notes section 13: order type (PCB + assembly for D4), standoff height and the J4 USB-A plug under the adapter, cranking window, connector latch, panel NTC lead,
transient profile, fan behaviour at PWM high/floating/0 %, regulator stability and heat, fit on the Discovery. Nothing ordered, nothing merged, Jira status untouched.

## Audit round (PR #27, verdict READY AFTER FIXES) and the fixes
- R4/R6 1.8 k were marked owned but are on no invoice: now on the buy list; `check_owned.py` checks every owned line against the invoices (18 codes, 0 FAIL).
- U4 would be about 126 C at 70 C ambient in free air: Aavid 576802B00000G clip-on heat sink (27.3 C/W, datasheet read) added; U4 and C7 moved for it; footprint clearance checked by script.
- The 0.14 A branch and 45 mA ground current are estimates (5 V part's figure): labelled, bench step A0 measures them.
- PB4 NJTRST pull-up: firmware sets AF2 no-pull first; bench step added. LM2940T-12.0 status unconfirmed: spare + fallback LM2940CT-12 named.
- D4: diode test, JLC rotation check, "Not for Design In", options, no through-hole CAN ESD found. Old JLC order folder warned about.
- A silent failure found in `route_until_clean.sh` (a failing `gen_pcb.py` was hidden and a stale board passed DRC): fixed, the build now stops on it.
- J1/J7 and J3/J8/J9 mis-mating: Micro-Fit for J7 evaluated and recommended, not applied (no datasheet read, new crimper, no room).

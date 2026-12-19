#!/bin/sh
# Checks and outputs on the routed board (no re-routing). Run from PCB/Dash_Shield.
set -e
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
$K pcb drc --severity-all --schematic-parity --refill-zones --save-board --format json -o reports/drc.json Dash_Shield.kicad_pcb 2>&1 | grep -E "Found" || true
python3 tools/drc_summary.py
$K pcb drc --severity-all --schematic-parity --format report -o reports/drc.rpt Dash_Shield.kicad_pcb >/dev/null 2>&1 || true
$PY tools/gnd_islands.py 2>&1 | grep -v -E "swig|wxApp|Fontconfig" || true
$PY tools/audit_pcb.py 2>&1 | grep -v -E "swig|wxApp|Fontconfig"
python3 tools/verify_independent.py > reports/independent_checks.txt || { cat reports/independent_checks.txt; exit 1; }
tail -1 reports/independent_checks.txt
python3 tools/check_fan.py > reports/fan_checks.txt || { cat reports/fan_checks.txt; exit 1; }
tail -1 reports/fan_checks.txt
$PY tools/check_mech.py 2>&1 | grep -v -E "swig|wxApp|Debug: Adding|stdpbase|Fontconfig" > reports/mech_checks.txt || true
grep -q "^0 FAIL" reports/mech_checks.txt || { cat reports/mech_checks.txt; exit 1; }
tail -1 reports/mech_checks.txt
python3 tools/check_owned.py
python3 tools/check_jlc.py || true
python3 tools/fab.py
$K sch export pdf -o fab/Dash_Shield_schematic.pdf Dash_Shield.kicad_sch >/dev/null 2>&1 || true
$K pcb render --side top --width 1400 --height 1100 -o fab/Dash_Shield_top.png Dash_Shield.kicad_pcb >/dev/null 2>&1 || true
$K pcb render --side bottom --width 1400 --height 1100 -o fab/Dash_Shield_bottom.png Dash_Shield.kicad_pcb >/dev/null 2>&1 || true
# 1:1 print for the paper fit test (print at 100 %, no fit-to-page): component side, copper + silk + outline
$K pcb export pdf --mode-single -l F.Cu,F.SilkS,Edge.Cuts --scale 1 -o fab/Dash_Shield_1to1_print.pdf Dash_Shield.kicad_pcb >/dev/null 2>&1 || true

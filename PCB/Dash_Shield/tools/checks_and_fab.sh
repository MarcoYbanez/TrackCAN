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
python3 tools/fab.py
$K sch export pdf -o fab/Dash_Shield_schematic.pdf Dash_Shield.kicad_sch >/dev/null 2>&1 || true
$K pcb render --side top --width 1400 --height 1100 -o fab/Dash_Shield_top.png Dash_Shield.kicad_pcb >/dev/null 2>&1 || true
$K pcb render --side bottom --width 1400 --height 1100 -o fab/Dash_Shield_bottom.png Dash_Shield.kicad_pcb >/dev/null 2>&1 || true

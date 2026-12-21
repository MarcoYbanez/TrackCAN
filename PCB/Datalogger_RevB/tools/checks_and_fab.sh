#!/bin/sh
# Checks and outputs on the routed board (no re-routing). Run from PCB/Datalogger_RevB.
set -e
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
$K pcb drc --severity-all --schematic-parity --refill-zones --save-board --format json -o reports/drc.json Datalogger_RevB.kicad_pcb 2>&1 | grep -E "Found" || true
python3 tools/drc_summary.py
$K pcb drc --severity-all --schematic-parity --format report -o reports/drc.rpt Datalogger_RevB.kicad_pcb >/dev/null 2>&1 || true
$PY tools/gnd_islands.py 2>&1 | grep -v -E "swig|wxApp|Fontconfig" || true
$PY tools/audit_pcb.py 2>&1 | grep -v -E "swig|wxApp|Fontconfig"
$PY tools/check_modules.py 2>&1 | grep -v -E "swig|wxApp|Fontconfig" | tail -22
python3 tools/fab.py
$K sch export pdf -o fab/Datalogger_RevB_schematic.pdf Datalogger_RevB.kicad_sch >/dev/null 2>&1 || true
$K pcb render --side top --width 1400 --height 1750 -o fab/Datalogger_RevB_top.png Datalogger_RevB.kicad_pcb >/dev/null 2>&1 || true
$K pcb render --side bottom --width 1400 --height 1750 -o fab/Datalogger_RevB_bottom.png Datalogger_RevB.kicad_pcb >/dev/null 2>&1 || true

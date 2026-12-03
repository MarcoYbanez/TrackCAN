#!/bin/sh
# Full TCAN-33 LCD adapter build: schematic -> netlist check -> ERC -> board -> route -> DRC (zones refilled).
# Run from PCB/LCD_Adapter:  sh tools/build_all.sh [router_passes]
set -e
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
PASSES=${1:-80}
mkdir -p build reports
python3 tools/gen_footprints.py
python3 tools/gen_schematic.py
$K sch export netlist -o build/LCD_Adapter.net LCD_Adapter.kicad_sch 2>&1 | grep -v Fontconfig || true
python3 tools/check_netlist.py
python3 tools/check_pinmaps.py 2>&1 | grep -v -i fonttools
$K sch erc --severity-all --format report -o reports/erc.rpt LCD_Adapter.kicad_sch 2>&1 | grep -E "Found" || true
$PY tools/gen_pcb.py 2>&1 | grep -E "saved|clash|legal" || true
$PY tools/route.py "$PASSES" 2>&1 | grep -v -E "swig|Fontconfig|wxApp" || true
grep -E "Auto-routing stage completed" build/freerouting.log | sed 's/.*final score/final score/' | cut -c1-80
$K pcb drc --severity-all --schematic-parity --refill-zones --save-board --format json -o reports/drc.json LCD_Adapter.kicad_pcb 2>&1 | grep -E "Found|Fail" || true
python3 tools/drc_summary.py

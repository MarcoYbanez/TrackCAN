#!/bin/sh
# Full TCAN-31 Ethanol carrier build: schematic -> netlist check -> ERC -> board -> route -> DRC -> independent checks -> fab files.
# Run from PCB/Ethanol_Carrier:  sh tools/build_all.sh [router_passes]
set -e
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
PASSES=${1:-60}
mkdir -p build reports fab
python3 tools/gen_schematic.py
$K sch export netlist -o build/Ethanol_Carrier.net Ethanol_Carrier.kicad_sch 2>&1 | grep -v Fontconfig || true
python3 tools/check_netlist.py
$K sch erc --severity-all --format report -o reports/erc.rpt Ethanol_Carrier.kicad_sch 2>&1 | grep -E "Found" || true
$PY tools/gen_pcb.py 2>&1 | grep -E "saved|clash|legal" || true
$PY tools/route.py "$PASSES" 2>&1 | grep -v -E "swig|Fontconfig|wxApp" || true
grep -E "Auto-routing stage completed" build/freerouting.log | sed 's/.*final score/final score/' | cut -c1-80
$K pcb drc --severity-all --schematic-parity --refill-zones --save-board --format json -o reports/drc.json Ethanol_Carrier.kicad_pcb 2>&1 | grep -E "Found|Fail" || true
python3 tools/drc_summary.py
$PY tools/check_feather.py 2>&1 | grep -v -E "swig|wxApp|Fontconfig"
$K pcb drc --severity-all --schematic-parity --format report -o reports/drc.rpt Ethanol_Carrier.kicad_pcb >/dev/null 2>&1 || true
python3 tools/fab.py
$K sch export pdf -o fab/Ethanol_Carrier_schematic.pdf Ethanol_Carrier.kicad_sch >/dev/null 2>&1 || true

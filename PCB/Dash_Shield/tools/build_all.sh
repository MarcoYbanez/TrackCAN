#!/bin/sh
# Full TCAN-35 Dash shield build: schematic -> netlist check -> ERC -> board -> route until DRC-clean -> checks -> fab files.
# Run from PCB/Dash_Shield:  sh tools/build_all.sh
set -e
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
mkdir -p build reports fab
python3 tools/gen_schematic.py
$K sch export netlist -o build/Dash_Shield.net Dash_Shield.kicad_sch 2>&1 | grep -v Fontconfig || true
python3 tools/check_netlist.py
$K sch erc --severity-all --format report -o reports/erc.rpt Dash_Shield.kicad_sch 2>&1 | grep -E "Found" || true
sh tools/route_until_clean.sh
sh tools/checks_and_fab.sh

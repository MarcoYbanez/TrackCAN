#!/bin/sh
# Full TCAN-36 Datalogger Rev B build: schematic -> netlist check -> ERC -> board -> route until DRC-clean -> checks -> fab files.
# Run from PCB/Datalogger_RevB:  sh tools/build_all.sh
set -e
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
mkdir -p build reports fab
python3 tools/gen_schematic.py
$K sch export netlist -o build/Datalogger_RevB.net Datalogger_RevB.kicad_sch 2>&1 | grep -v Fontconfig || true
python3 tools/check_netlist.py
python3 tools/check_owned.py
python3 tools/check_jlc.py
(cd tools && python3 diff_v1.py ../../Datalogger/build/v1.net ../build/Datalogger_RevB.net | tail -1) || true
$K sch erc --severity-all --format report -o reports/erc.rpt Datalogger_RevB.kicad_sch 2>&1 | grep -E "Found" || true
sh tools/route_until_clean.sh
sh tools/checks_and_fab.sh

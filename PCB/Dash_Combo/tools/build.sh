#!/bin/sh
# Every check on the current files (no regeneration, no routing). From PCB/Dash_Combo:  sh tools/build.sh      Independent checks run at the same time.
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
P3=${P3:-python3.12}     # needs pypdf
mkdir -p reports build
"$K" sch export netlist -o build/Dash_Combo.net Dash_Combo.kicad_sch >/dev/null || exit 1
run() { n=$1; shift; "$@" > "reports/$n.txt" 2>&1; echo $? > "reports/$n.rc"; }
run erc "$K" sch erc --severity-all --exit-code-violations -o reports/erc.rpt Dash_Combo.kicad_sch &
run drc "$K" pcb drc --severity-all --schematic-parity --exit-code-violations --format json -o reports/drc.json Dash_Combo.kicad_pcb &
run flex_drc "$K" pcb drc --severity-error --exit-code-violations -o reports/flex_drc.rpt flex/LCD_Flex.kicad_pcb &
run netlist python3 tools/check_netlist.py &
run pinmaps "$P3" tools/check_pinmaps.py &
run circuit python3 tools/check_circuit.py &
run audit "$PY" tools/audit_pcb.py &
run mech "$PY" tools/check_mech.py &
run rgb python3 tools/sim_rgb_link.py &
run sequence python3 tools/sim_power_sequence.py &
run owned "$P3" tools/check_owned.py &
run jlc python3 tools/check_jlc.py &
wait
bad=0
for f in reports/*.rc; do n=$(basename "$f" .rc); r=$(cat "$f"); [ "$r" = 0 ] && echo "PASS  $n" || { echo "FAIL  $n"; bad=1; }; rm "$f"; done
exit $bad

#!/bin/sh
# Re-place, route and DRC with different Freerouting pass counts until DRC has 0 errors and 0 unconnected items.
# Router results vary with the pass count; DRC (not the router's own score) is the judge. Run from PCB/Dash_Shield.
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
for P in ${@:-60 80 100 120 140 160 200}; do
  # a failing generator or router must stop the build (before TCAN-38 the errors were hidden and a stale board passed DRC)
  $PY tools/gen_pcb.py >/dev/null 2>build/gen_pcb.err || { cat build/gen_pcb.err; exit 2; }
  $PY tools/route.py "$P" >/dev/null 2>build/route.err || { cat build/route.err; exit 2; }
  $PY tools/post_route.py >/dev/null 2>&1
  $K pcb drc --severity-error --schematic-parity --refill-zones --save-board --format json -o reports/drc.json Dash_Shield.kicad_pcb >/dev/null 2>&1
  E=$(python3 -c "import json;d=json.load(open('reports/drc.json'));print(len(d['violations'])+len(d['unconnected_items'])+len(d.get('schematic_parity',[])))")
  echo "passes $P: $E DRC errors"
  [ "$E" = "0" ] && exit 0
done
exit 1

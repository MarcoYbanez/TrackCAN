"""Self-check: KiCad's exported netlist must equal design.py exactly (every pin, every net, every footprint).

Run from PCB/Ethanol_Carrier after gen_schematic.py:
  kicad-cli sch export netlist -o build/Ethanol_Carrier.net Ethanol_Carrier.kicad_sch && python3 tools/check_netlist.py
"""
import os
import sys

import design
from sexpr import find, first, parse

path = os.path.join(os.path.dirname(__file__), "..", "build", "Ethanol_Carrier.net")
tree = parse(open(path).read())

kicad = {}                                                    # (ref, pin) -> net name
for net in find(first(tree, "nets"), "net"):
    name = str(first(net, "name")[1]).split("/")[-1]
    for node in find(net, "node"):
        kicad[(str(first(node, "ref")[1]), str(first(node, "pin")[1]))] = name
fps = {str(first(c, "ref")[1]): str(first(c, "footprint")[1]) for c in find(first(tree, "components"), "comp")}

errors = []
want = {}
for p in design.parts:
    if fps.get(p["ref"]) != p["fp"]:
        errors.append(f'{p["ref"]}: footprint {fps.get(p["ref"])} != {p["fp"]}')
    for pin, net in p["pins"].items():
        want[(p["ref"], pin)] = net
for key, net in want.items():
    got = kicad.get(key)
    if net is None:
        if got and not got.startswith("unconnected-"):
            errors.append(f"{key}: should be unconnected, is on {got}")
    elif got != net:
        errors.append(f"{key}: netlist has {got}, design wants {net}")
extra = [k for k in kicad if k not in want and not k[0].startswith("#")]
if extra:
    errors.append(f"pins in netlist but not in design: {extra[:10]}")
print(f"{len(want)} pins checked, {len(fps)} components")
print("\n".join(errors) if errors else "OK: netlist matches design.py")
sys.exit(1 if errors else 0)

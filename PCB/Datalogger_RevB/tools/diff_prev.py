"""Netlist diff of design.py against an older design.py (default: the previous commit), pin by pin.
Usage: python3 tools/diff_prev.py /path/to/old_design.py   (git show <commit>:PCB/Datalogger_RevB/tools/design.py > old_design.py)
Prints every changed or removed (ref, pin) and the added parts/pins. Intended after TCAN-45: only Teensy pads 5, 6, 7, 12, 17, 20 and the new parts."""
import importlib.util
import sys

import design

spec = importlib.util.spec_from_file_location("old", sys.argv[1])
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
pins = lambda m: {(p["ref"], k): v for p in m.parts for k, v in p["pins"].items()}
a, b = pins(old), pins(design)
changed = {k: (a[k], b.get(k, "<removed>")) for k in a if a[k] != b.get(k, "<removed>")}
added = sorted({k[0] for k in b if k not in a})
print(f"{len(a)} old pins: {len(a) - len(changed)} unchanged, {len(changed)} changed")
for k, v in sorted(changed.items()):
    print("  changed", k, v)
print("added refs:", added)
fp = {p["ref"]: p["fp"] for p in old.parts}
print("footprint changes:", [r for r in fp if r in {p['ref']: p['fp'] for p in design.parts} and fp[r] != {p['ref']: p['fp'] for p in design.parts}[r]])

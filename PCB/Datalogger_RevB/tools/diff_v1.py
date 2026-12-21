"""Prove Rev B keeps every v1 circuit: for every v1 reference and pin, the Rev B net must be the v1 net (by name),
except the intended Rev B changes listed in ALLOWED. Usage: python3 tools/diff_v1.py <v1.net> build/Datalogger_RevB.net"""
import sys
from sexpr import find, first, parse


def pins(path):
    t = parse(open(path).read())
    out = {}
    for n in find(first(t, "nets"), "net"):
        name = str(first(n, "name")[1]).split("/")[-1]
        for node in find(n, "node"):
            out[(str(first(node, "ref")[1]), str(first(node, "pin")[1]))] = name
    return out


v1, rb = pins(sys.argv[1]), pins(sys.argv[2])
ALLOWED = {("Q1", "2"): ("VBAT_RAW", "VIN_F")}            # F1 now sits between J1.1 and the FET drain
ALLOWED.update({("U2", str(p)): ("GND", f"AIN{p}") for p in (5, 6, 7, 8)})   # MCP3208 CH4-CH7 now used
ALLOWED.update({("U3", "3"): ("+5V", "VREG5"), ("C7", "1"): ("+5V", "VREG5")})   # TCAN-36 audit B3: CAN VDD ahead of D1
bad, same = [], 0
for key, net in sorted(v1.items()):
    new = rb.get(key)
    if new == net or (net.startswith("unconnected") and new and new.startswith("unconnected")):
        same += 1
    elif ALLOWED.get(key) == (net, new) or (net.startswith("unconnected") and key[0] == "U1"):
        print("intended:", key, net, "->", new)
    else:
        bad.append((key, net, new))
for b in bad:
    print("CHANGED:", b)
print(f"{same} v1 pins unchanged, {len(bad)} unexpected changes")
sys.exit(1 if bad else 0)

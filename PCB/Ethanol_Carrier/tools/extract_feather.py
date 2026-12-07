"""Extract the mechanical and pin facts of the Adafruit RP2040 CAN Bus Feather from Adafruit's own Eagle board file into
docs/feather_pads.json (small, reviewable). Source (CC BY-SA 3.0, Adafruit Industries):
  https://github.com/adafruit/Adafruit-RP2040-CAN-Bus-Feather-PCB  ->  "Adafruit RP2040 CAN Bus Feather.brd"
Run: python3 tools/extract_feather.py path/to/"Adafruit RP2040 CAN Bus Feather.brd"
Coordinates are Eagle's (mm, y up, origin at the board's bottom-left corner).
"""
import hashlib
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

src = sys.argv[1]
root = ET.parse(src).getroot()
board = root.find(".//board")
libs = {}
for lib in board.find("libraries").findall("library"):
    for pk in lib.find("packages").findall("package"):
        libs[(lib.get("name"), pk.get("name"))] = pk
els = {e.get("name"): e for e in board.find("elements").findall("element")}
sig = {}
for s in board.find("signals").findall("signal"):
    for c in s.findall("contactref"):
        sig[(c.get("element"), c.get("pad"))] = s.get("name")


def pads(name):
    e = els[name]
    pk = libs[(e.get("library"), e.get("package"))]
    x0, y0 = float(e.get("x")), float(e.get("y"))
    rot = e.get("rot") or "R0"
    ang = int(re.sub(r"[^0-9]", "", rot) or 0)
    out = {}
    for p in pk.findall("pad"):
        x, y = float(p.get("x")), float(p.get("y"))
        c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        out[p.get("name")] = dict(x=round(x0 + x * c - y * s_, 3), y=round(y0 + x * s_ + y * c, 3), net=sig.get((name, p.get("name"))))
    return out


wires = [w for w in board.find("plain").findall("wire") if w.get("layer") == "20"]
xs = [float(w.get(k)) for w in wires for k in ("x1", "x2")]
ys = [float(w.get(k)) for w in wires for k in ("y1", "y2")]
holes = [(float(e.get("x")), float(e.get("y"))) for e in els.values() if "MOUNTINGHOLE" in e.get("package")]
holes += [(float(h.get("x")), float(h.get("y"))) for h in board.find("plain").findall("hole")]
data = dict(
    source="https://github.com/adafruit/Adafruit-RP2040-CAN-Bus-Feather-PCB",
    file="Adafruit RP2040 CAN Bus Feather.brd",
    sha256=hashlib.sha256(open(src, "rb").read()).hexdigest(),
    license="CC BY-SA 3.0, Adafruit Industries",
    outline_mm=dict(width=round(max(xs) - min(xs), 2), height=round(max(ys) - min(ys), 2)),
    mounting_holes=sorted(holes),
    JP1_16pin=pads("JP1"),
    JP3_12pin=pads("JP3"),
    CANBUS_terminal={k: dict(x=v["x"], y=v["y"], net=v["net"]) for k, v in pads("NEOPIX1").items()},
)
out = os.path.join(os.path.dirname(__file__), "..", "docs", "feather_pads.json")
json.dump(data, open(out, "w"), indent=1)
print("wrote", out, data["outline_mm"], "sha256", data["sha256"][:16])

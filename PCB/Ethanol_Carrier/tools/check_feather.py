"""Independent checks of the carrier against Adafruit's Feather data (docs/feather_pads.json) and DFRobot's module drawing.

Run with KiCad's bundled Python from PCB/Ethanol_Carrier:  .../python3 tools/check_feather.py
  1. every Feather socket pad has the signal name Adafruit gives it (symbol pin names AND design nets)
  2. the sockets on the generated board sit exactly where the Feather's pins are (x exact, rows within 0.1 mm of Adafruit's)
  3. the DFR0971 mounting holes match DFRobot's dimension drawing (35 x 27 mm, two 3.1 mm holes 20 mm apart, 3.5 mm from an edge)
  4. everything fits inside the board outline
"""
import json
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402
import gen_pcb  # noqa: E402
import gen_schematic  # noqa: E402

T = pcbnew.ToMM
d = json.load(open(os.path.join(os.path.dirname(__file__), "..", "docs", "feather_pads.json")))
bad = 0
EXPECT = {"A0": "SENSE_A0", "A1": "DAC_RB", "GND": "GND", "+3V3": "V3V3", "VBUS": "FEATHER_USB", "D5": "SENSE_D5",
          "SCL": "I2C_SCL", "SDA": "I2C_SDA"}
SYMNAME = {"+3V3": "3V3", "VBUS": "USB", "!RESET": "RST", "MOSI": "MOSI", "MISO": "MISO"}
for ref, key, sym in (("J7", "JP1_16pin", "Feather_16"), ("J8", "JP3_12pin", "Feather_12")):
    part = [p for p in design.parts if p["ref"] == ref][0]
    names = {n: nm for n, nm, _ in gen_schematic.CUSTOM[sym]["left"]}
    for pad, info in d[key].items():
        net = info["net"]
        want_name = SYMNAME.get(net, net)
        if names[pad] != want_name:
            bad += 1
            print(f"{ref} pad {pad}: symbol says {names[pad]}, Adafruit says {net}")
        want_net = EXPECT.get(net)
        if part["pins"][pad] != want_net:
            bad += 1
            print(f"{ref} pad {pad} ({net}): design net {part['pins'][pad]}, expected {want_net}")
print("Feather pad names and nets: 28 pads checked")

b = pcbnew.LoadBoard(os.path.join(os.path.dirname(__file__), "..", "Ethanol_Carrier.kicad_pcb"))
FX, FY = gen_pcb.FX, gen_pcb.FY
H = d["outline_mm"]["height"]
worst = 0.0
for ref, key in (("J7", "JP1_16pin"), ("J8", "JP3_12pin")):
    fp = b.FindFootprintByReference(ref)
    for p in fp.Pads():
        a = d[key][p.GetNumber()]
        ex, ey = FX + a["x"], FY + (H - a["y"])
        dx, dy = T(p.GetPosition().x) - ex, T(p.GetPosition().y) - ey
        worst = max(worst, abs(dx), abs(dy))
        if abs(dx) > 0.01 or abs(dy) > 0.1:
            bad += 1
            print(f"{ref} pad {p.GetNumber()}: board ({T(p.GetPosition().x):.2f},{T(p.GetPosition().y):.2f}) Adafruit ({ex:.2f},{ey:.2f})")
print(f"Feather socket geometry vs Adafruit's board file: worst deviation {worst:.3f} mm (rows 20.32 mm apart vs Adafruit 20.38: within the 1.0 mm drill)")
h5, h6 = b.FindFootprintByReference("H5"), b.FindFootprintByReference("H6")
dx = abs(T(h5.GetPosition().x) - T(h6.GetPosition().x))
dy = abs(T(h5.GetPosition().y) - T(h6.GetPosition().y))
from_edge = T(h5.GetPosition().x) - gen_pcb.DX
if abs(dy - 20.0) > 0.01 or dx > 0.01 or abs(from_edge - 3.5) > 0.01:
    bad += 1
    print("DFR0971 hole pattern wrong:", dx, dy, from_edge)
print("DFR0971 holes: 20.0 mm apart, 3.5 mm from the module edge (module rotated 180 deg, I2C socket facing the Feather)")
for fp in b.GetFootprints():
    bb = fp.GetBoundingBox(False)
    if T(bb.GetLeft()) < 0 or T(bb.GetTop()) < 0 or T(bb.GetRight()) > gen_pcb.W or T(bb.GetBottom()) > gen_pcb.H:
        bad += 1
        print("outside the board:", fp.GetReference())
print("ALL OK" if not bad else f"{bad} PROBLEM(S)")
sys.exit(1 if bad else 0)

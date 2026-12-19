"""Build Datalogger_RevB.kicad_pcb (unrouted) from the schematic netlist (build/Ethanol_Carrier.net).

Run with KiCad's bundled Python from PCB/Datalogger_RevB:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/gen_pcb.py

Two-layer through-hole board, 1.6 mm, hand-built. Geometry from the primary sources (docs/design-notes.md section 2):
  Feather: 50.8 x 22.86 mm, 16-pin row (JP1) and 12-pin row (JP3), 2.54 mm pitch, rows 20.32 mm apart, USB-C at the left end,
           CANBUS terminal block at the right end (Adafruit board file).
  DFR0971: 35 x 27 mm, two 3.1 mm holes 20 mm apart and 3.5 mm from one short edge (DFRobot dimension drawing).
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
from sexpr import find, first, parse  # noqa: E402

PRJ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KFP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
W, H = 100.0, 125.0
MM = pcbnew.FromMM
TX, TY = 5.0, 8.6                       # Teensy socket pad 1 (top-left), USB end at the left as v1

# ref: (x, y, rotation_deg)   origin = board top-left, y down. Footprint origins: pad 1.
PLACE = {
    # band 1: Teensy, ADC, console
    "U1": (TX, TY, 0), "U2": (71.0, 6.0, 0), "C5": (86.0, 7.0, 90), "C6": (90.5, 7.0, 90), "C8": (95.0, 7.0, 90),
    "J3": (3.0, 36.0, 0),
    # band 2: pull-ups, optocouplers, CAN transceiver
    "RN1": (10.0, 28.5, 0), "RN2": (36.0, 28.5, 0),
    "U3": (80.0, 32.0, 0), "JP1": (95.0, 32.0, 0), "R14": (95.0, 40.0, 90), "D8": (91.0, 48.0, 0),
    # band 4: power column on the right, J1 bottom right
    "U4": (85.0, 58.0, 0), "C3": (95.0, 66.0, 0), "D1": (97.0, 56.0, 270), "C7": (90.0, 72.0, 0),
    "C1": (86.0, 79.0, 0), "C2": (95.0, 79.0, 0), "C4": (84.0, 86.0, 0),
    "Q1": (84.0, 93.0, 0), "R1": (93.0, 87.0, 90), "D2": (97.5, 86.0, 270), "D3": (78.0, 100.0, 0),
    "F1": (73.0, 108.3, 0), "TP1": (97.5, 99.0, 0), "TP2": (97.5, 103.0, 0), "TP3": (70.0, 104.0, 0),
    # bottom edge connectors: lamps, sensors, power + CAN
    "J5": (9.0, 120.5, 0), "J6": (27.0, 120.5, 0), "J2": (45.0, 120.5, 0), "J4": (63.0, 120.5, 0), "J1": (81.0, 120.5, 0),
}
# band 3: lamp input resistors (vertical) and HI/LO jumpers, one column per channel
for n in range(1, 13):
    x = 5.0 + 6.4 * (n - 1)
    PLACE[f"U{4 + n}"] = (x, 47.0, 90)
    PLACE[f"R{26 + n}"] = (x, 64.0, 90)
    PLACE[f"JP{n + 1}"] = (x, 68.0, 0)
# band 4: sensor channels 1-8, one column per channel, two rows
CHAN = {1: ("R2", "R6", "R10", "C9", "D4"), 2: ("R3", "R7", "R11", "C10", "D5"), 3: ("R4", "R8", "R12", "C11", "D6"),
        4: ("R5", "R9", "R13", "C12", "D7"), 5: ("R15", "R19", "R23", "C13", "D9"), 6: ("R16", "R20", "R24", "C14", "D10"),
        7: ("R17", "R21", "R25", "C15", "D11"), 8: ("R18", "R22", "R26", "C16", "D12")}
for n, refs in CHAN.items():
    col, row = (n - 1) % 4, (n - 1) // 4
    x0, y0 = 4.0 + 18.5 * col, 90.0 + 21.0 * row
    for k, ref in enumerate(refs):
        PLACE[ref] = (x0 + 3.6 * k, y0, 90)
HOLES = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "Teensy41" else os.path.join(KFP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    assert fp, f"footprint {fpid} not found"
    fp.SetFPIDAsString(fpid)
    return fp


def box(fp, margin=0.0):
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
    m = MM(margin)
    return bb.GetLeft() - m, bb.GetTop() - m, bb.GetRight() + m, bb.GetBottom() + m


FIXED = {"J1", "J2", "J4", "J5", "J6", "U1", "U2", "U3", "F1", "Q1", "U4", "D3", "H1", "H2", "H3", "H4"}   # everything else may shift to the nearest free spot


def legalize(board):
    """Keep big parts where placed; move each small part to the nearest free spot (0.25 mm spiral) around its target."""
    fps = sorted(board.GetFootprints(), key=lambda f: (f.GetReference() not in FIXED, -f.GetArea()))
    placed = []
    edge = MM(0.6)
    for fp in fps:
        x0, y0 = fp.GetPosition().x, fp.GetPosition().y
        best = None
        for r in range(0, 60):                      # up to 15 mm away
            ring = [(0, 0)] if r == 0 else [(dx, dy) for dx in range(-r, r + 1) for dy in (-r, r)] + \
                   [(dx, dy) for dy in range(-r + 1, r) for dx in (-r, r)]
            ring.sort(key=lambda d: d[0] ** 2 + d[1] ** 2)
            for dx, dy in ring:
                fp.SetPosition(pcbnew.VECTOR2I(x0 + MM(0.25 * dx), y0 + MM(0.25 * dy)))
                b = box(fp, 0.1)
                off = b[0] < edge or b[1] < edge or b[2] > MM(W) - edge or b[3] > MM(H) - edge
                if off and not fp.GetReference().startswith("H"):
                    continue
                if all(not (b[0] < p[2] and p[0] < b[2] and b[1] < p[3] and p[1] < b[3]) for p in placed):
                    best = fp.GetPosition()
                    break
            if best is not None or fp.GetReference() in FIXED:
                break
        if best is None:
            fp.SetPosition(pcbnew.VECTOR2I(x0, y0))
            print("  could not legalize", fp.GetReference())
        placed.append(box(fp, 0.1))


def rect(board, layer, x1, y1, x2, y2, w=0.15):
    for (a, b), (c, d) in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(layer)
        s.SetStart(pcbnew.VECTOR2I(MM(a), MM(b)))
        s.SetEnd(pcbnew.VECTOR2I(MM(c), MM(d)))
        s.SetWidth(MM(w))
        board.Add(s)


def label(board, text, x, y, size=1.0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(0.15))
    board.Add(t)


def outline_drawings(board):
    label(board, "TrackCAN DATALOGGER  Rev B  (TCAN-36)", 30.0, 2.2, 1.2)
    label(board, "< USB END   TEENSY 4.1", TX + 13.0, TY + 7.6, 1.0)
    label(board, "LAMP JUMPERS: 1-2 = wire at +12V when ON   2-3 = wire grounded when ON", 40.0, 77.5, 1.0)
    label(board, "LAMPS 1-6", 10.0, 115.0, 1.0)
    label(board, "LAMPS 7-12", 28.0, 115.0, 1.0)
    label(board, "SENS 1-4", 46.5, 115.0, 1.0)
    label(board, "SENS 5-8", 64.5, 115.0, 1.0)
    label(board, "12V GND H L", 85.0, 115.6, 1.0)
    label(board, "F1 1A T", 66.0, 108.0, 1.0)


def main():
    net_tree = parse(open(os.path.join(PRJ, "build", "Datalogger_RevB.net")).read())
    comps = {}
    for c in find(first(net_tree, "components"), "comp"):
        ref = str(first(c, "ref")[1])
        fields = {str(f[1][1]): str(f[2]) for f in find(first(c, "fields") or [], "field") if len(f) > 2}
        props = {str(p[1][1]): str(p[2][1]) for p in find(c, "property") if len(p) > 2}
        sp = first(first(c, "sheetpath"), "tstamps")[1]
        comps[ref] = dict(value=str(first(c, "value")[1]), fp=str(first(c, "footprint")[1]),
                          lcsc=fields.get("LCSC", ""), dnp=any(str(q[1][1]) == "dnp" for q in find(c, "property")),
                          path=str(sp) + str(first(c, "tstamps")[1]),
                          sheetname=props.get("Sheetname", ""), sheetfile=props.get("Sheetfile", ""))
    pin_net = {}
    for n in find(first(net_tree, "nets"), "net"):
        name = str(first(n, "name")[1])            # keep KiCad's hierarchical name (schematic parity)
        for node in find(n, "node"):
            pin_net[(str(first(node, "ref")[1]), str(first(node, "pin")[1]))] = name

    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(MM(1.6))
    nets = {}
    for name in sorted(set(pin_net.values())):
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni

    missing = [r for r in comps if r not in PLACE]
    assert not missing, f"no placement for {missing}"
    for ref, c in comps.items():
        fp = load_fp(c["fp"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))      # link to the schematic symbol (schematic parity)
        fp.SetSheetname(c["sheetname"])
        fp.SetSheetfile(c["sheetfile"])
        if c["lcsc"]:
            fp.SetField("LCSC", c["lcsc"])
        if c["dnp"]:
            fp.SetDNP(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        if ref[0] in "RC" and ref[1:].isdigit():
            fp.Reference().SetVisible(False)          # dense 0603/0805: reference stays on the fab drawing only
        else:
            fp.Reference().SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))   # JLC minimum silk text height 1.0 mm
            fp.Reference().SetTextThickness(MM(0.15))
        x, y, rot = PLACE[ref]
        fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        for pad in fp.Pads():
            net = pin_net.get((ref, pad.GetNumber()))
            if net and net in nets:
                pad.SetNet(nets[net])

    for hx, hy in HOLES:
        h = load_fp("MountingHole:MountingHole_3.2mm_M3")
        h.SetReference(f"H{HOLES.index((hx, hy)) + 1}")
        h.SetBoardOnly(True)                          # mechanical only, intentionally not in the schematic
        h.SetPosition(pcbnew.VECTOR2I(MM(hx), MM(hy)))
        board.Add(h)

    # outline (straight segments only: the Specctra export used for routing rejects arcs)
    pts = [(0, 0), (W, 0), (W, H), (0, H), (0, 0)]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        s.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
        s.SetWidth(MM(0.1))
        board.Add(s)

    legalize(board)
    outline_drawings(board)

    # overlap check on courtyards
    boxes = [(fp.GetReference(),) + box(fp) for fp in board.GetFootprints()]
    clashes = []
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                clashes.append((a[0], b[0]))
        if not a[0].startswith("H") and a[1] < 0 or a[2] < 0 or a[3] > MM(W) or a[4] > MM(H):
            clashes.append((a[0], "board edge"))
    out = os.path.join(PRJ, "Datalogger_RevB.kicad_pcb")
    board.Save(out)
    print("saved", out, "| courtyard clashes:", len(clashes))
    for c in clashes:
        print("  clash", c)


if __name__ == "__main__":
    main()

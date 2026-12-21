"""Build Ethanol_Carrier.kicad_pcb (unrouted) from the schematic netlist (build/Ethanol_Carrier.net).

Run with KiCad's bundled Python from PCB/Ethanol_Carrier:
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
W, H = 108.0, 76.0
MM = pcbnew.FromMM
FX, FY = 4.0, 6.0                       # Feather outline top-left on the board
DX, DY = 66.0, 6.0                      # DFR0971 outline top-left (rotated 180: I2C socket faces the Feather)

# ref: (x, y, rotation_deg)   origin = board top-left, y down. Sockets/connectors: origin = pad 1.
PLACE = {
    # Feather sockets: 12-pin row on top (pad 1 at the left), 16-pin row at the bottom (pad 1 at the right)
    "J8": (FX + 16.51, FY + 1.27, 90), "J7": (FX + 44.45, FY + 21.59, 270),
    # DAC side: I2C header next to the module's socket, output cable header bottom right, CAN jumper below the Feather's right end
    "J4": (61.5, 14.0, 0), "J5": (90.0, 66.5, 0), "J6": (57.0, 26.0, 0),
    # external connectors along the bottom edge
    "J1": (12.0, 66.5, 0), "J2": (48.0, 66.5, 0), "J3": (72.0, 66.5, 0),
    # power chain (left / bottom-left)
    "F1": (11.0, 55.5, 0), "Q1": (46.0, 58.0, 0), "D3": (8.0, 46.5, 0), "D2": (30.0, 49.0, 0), "R1": (46.0, 49.0, 0),
    "C1": (56.0, 49.0, 0), "C2": (62.0, 49.0, 0), "U1": (72.0, 54.0, 0), "C3": (72.0, 47.0, 0), "C4": (80.0, 47.0, 0),
    "D1": (84.0, 54.0, 0), "LED1": (8.0, 38.0, 0), "R2": (14.0, 38.0, 0),
    "F2": (36.0, 66.0, 0), "R12": (24.0, 61.5, 0),
    # sensor input (under the Feather's A0), ECU line and readback (right of it)
    "R3": (20.0, 36.0, 0), "R4": (20.0, 40.0, 0), "D4": (34.0, 36.0, 0), "D5": (34.0, 40.0, 0), "C5": (44.0, 38.0, 0),
    "R5": (20.0, 44.0, 0), "D6": (44.0, 42.0, 0), "D7": (44.0, 46.0, 0),
    "R6": (71.0, 37.0, 0), "R7": (71.0, 41.0, 0), "R8": (85.0, 37.0, 0), "R9": (85.0, 41.0, 0), "C6": (97.0, 41.0, 0),
    "D8": (96.0, 54.0, 0), "ZD1": (96.0, 60.0, 0), "R10": (96.0, 47.0, 0), "R11": (96.0, 51.0, 0), "J9": (101.0, 51.0, 0),
    # test points
    "TP1": (4.0, 56.0, 0), "TP2": (4.0, 60.0, 0), "TP3": (4.0, 64.0, 0), "TP4": (60.0, 35.0, 0), "TP5": (40.0, 33.0, 0),
    "TP6": (26.0, 33.0, 0), "TP7": (96.0, 60.0, 0), "TP8": (100.0, 60.0, 0), "TP9": (92.0, 60.0, 0),
}
# mounting: four corners + the DFR0971's two holes (hole centres, rotated 180: 3.5 mm in from its left edge, 20 mm apart)
HOLES = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5), (DX + 3.5, DY + 3.5), (DX + 3.5, DY + 23.5)]


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "lib", "ethanol_carrier.pretty") if lib == "ethanol_carrier" else os.path.join(KFP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    assert fp, f"footprint {fpid} not found"
    fp.SetFPIDAsString(fpid)
    return fp


def box(fp, margin=0.0):
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
    m = MM(margin)
    return bb.GetLeft() - m, bb.GetTop() - m, bb.GetRight() + m, bb.GetBottom() + m


FIXED = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8", "F1", "Q1", "U1", "D3", "C1", "H1", "H2", "H3", "H4", "H5", "H6"}   # everything else may shift to the nearest free spot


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


# B4: per-pin silkscreen (pin number + name; pin 1 is also the square pad). mode: down = vertical text under the pad, left/right = beside it
PIN_LABELS = {
    "J1": ("down", ["+12V", "GND", "CANH", "CANL"]),
    "J2": ("down", ["+12V", "GND", "SIG"]),
    "J3": ("down", ["ECU", "GND", "SP"]),
    "J9": ("left", ["5VREF"]),
    "J5": ("down", ["VOUT1", "GND", "VOUT0"]),
    "J4": ("left", ["+3V3", "GND", "SCL", "SDA"]),
    "J6": ("right", ["CANL", "GND", "CANH"]),
}


def pin_labels(board):
    for ref, (mode, names) in PIN_LABELS.items():
        fp = board.FindFootprintByReference(ref)
        for pad in fp.Pads():
            txt = f"{pad.GetNumber()} {names[int(pad.GetNumber()) - 1]}"
            x, y = pcbnew.ToMM(pad.GetX()), pcbnew.ToMM(pad.GetY())
            t = pcbnew.PCB_TEXT(board)
            t.SetText(txt)
            t.SetLayer(pcbnew.F_SilkS)
            t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
            t.SetTextThickness(MM(0.15))
            t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
            if mode == "down":
                t.SetTextAngle(pcbnew.EDA_ANGLE(270, pcbnew.DEGREES_T))
                t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
                t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y + 2.4)))
            elif mode == "left":
                t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
                t.SetPosition(pcbnew.VECTOR2I(MM(x - 1.6), MM(y)))
            else:
                t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
                t.SetPosition(pcbnew.VECTOR2I(MM(x + 1.6), MM(y)))
            board.Add(t)


def label(board, text, x, y, size=1.0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(0.15))
    board.Add(t)


def outline_drawings(board):
    """Where the Feather and the DFR0971 sit, with their connectors, so the board explains itself."""
    rect(board, pcbnew.F_SilkS, FX, FY, FX + 50.8, FY + 22.86)
    label(board, "FEATHER USB-C", FX + 2.0, FY + 11.4, 0.9)
    label(board, "CAN", FX + 47.5, FY + 11.4, 0.9)
    rect(board, pcbnew.F_SilkS, DX, DY, DX + 35, DY + 27)
    label(board, "DFR0971 (M3 standoffs)", DX + 17.5, DY + 13.5, 0.9)
    label(board, "I2C", DX + 1.0, DY - 1.6, 0.8)
    label(board, "OUT", DX + 28.0, DY - 1.6, 0.8)
    pin_labels(board)


def main():
    net_tree = parse(open(os.path.join(PRJ, "build", "Ethanol_Carrier.net")).read())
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
    out = os.path.join(PRJ, "Ethanol_Carrier.kicad_pcb")
    board.Save(out)
    print("saved", out, "| courtyard clashes:", len(clashes))
    for c in clashes:
        print("  clash", c)


if __name__ == "__main__":
    main()

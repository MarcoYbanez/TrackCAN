"""Build LCD_Adapter.kicad_pcb (unrouted) from the schematic netlist (build/LCD_Adapter.net).

Run with KiCad's bundled Python from PCB/LCD_Adapter:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/gen_pcb.py

Stack-up (JLC04161H-7628, 1.6 mm): F.Cu signals over In1.Cu GND plane; In2.Cu = DISCO_3V3 plane (serializer
supply); B.Cu signals. Placement below is hand-chosen (see docs/design-notes.md, layout section).
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
from sexpr import find, first, parse  # noqa: E402

PRJ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KFP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
W, H = 80.0, 56.0
MM = pcbnew.FromMM

# ref: (x, y, rotation_deg)   origin = board top-left, y down
PLACE = {
    # connectors: J2 panel (top edge, cable from the top), J1 Discovery flex (bottom edge), J3 12 V in (left edge)
    "J2": (43.0, 7.2, 180), "J1": (44.0, 48.8, 0), "J3": (3.8, 44.0, 90),
    # serializer: LVDS pins (top row) under J2's LVDS pins 18-31 (x 42.75-49.25)
    "U1": (48.0, 27.0, 90),
    "C12": (41.2, 34.6, 90), "C14": (44.6, 34.6, 90), "C15": (46.1, 34.6, 90), "C13": (54.2, 34.6, 90),
    "C16": (53.2, 19.4, 90), "C17": (54.7, 19.4, 90), "C18": (39.6, 19.4, 90), "C19": (38.1, 19.4, 90),
    "C20": (39.4, 27.0, 90), "R6": (50.2, 34.6, 90), "R7": (57.0, 21.0, 90), "C11": (58.5, 21.0, 90),
    "R11": (57.6, 25.2, 90), "C21": (59.3, 25.2, 90),
    "R8": (52.4, 42.0, 90), "R9": (55.0, 42.0, 90), "R10": (56.5, 42.0, 90),
    # 12 V input, buck and panel switch (bottom left)
    "D1": (12.6, 42.4, 180), "D2": (9.6, 48.8, 90), "C1": (20.5, 50.6, 0),
    "C2": (16.4, 40.6, 90), "C3": (18.4, 40.6, 90), "R1": (18.4, 36.6, 90),
    "U3": (22.5, 38.5, 0), "C4": (25.8, 35.6, 0), "D3": (21.4, 45.0, 0), "L2": (28.0, 44.4, 0),
    "R2": (27.0, 39.0, 90), "R3": (28.6, 39.0, 90), "C5": (30.2, 39.0, 90), "C6": (30.2, 43.0, 90),
    "U4": (14.5, 33.0, 0), "C7": (11.0, 33.0, 90), "C8": (14.5, 30.2, 0), "R4": (18.2, 30.6, 0),
    "C9": (18.8, 33.6, 90), "C10": (20.3, 33.6, 90), "R5": (11.0, 36.4, 0),
    # backlight (top left, next to J2 pins 46-52)
    "JP1": (4.6, 32.0, 90), "U2": (17.0, 19.0, 90), "L1": (7.0, 22.0, 0), "D4": (10.0, 13.0, 90),
    "C25": (11.8, 27.0, 90), "C26": (14.4, 27.0, 90), "C27": (17.0, 27.0, 90), "C28": (19.6, 27.0, 90),
    "C29": (20.6, 10.8, 90), "C30": (23.2, 10.8, 90), "C31": (25.8, 10.8, 90),
    "R20": (23.0, 15.4, 90), "C32": (24.5, 15.4, 90), "R21": (23.0, 19.0, 90), "R22": (24.5, 19.0, 90),
    "R23": (23.0, 22.6, 90), "C33": (24.5, 22.6, 90), "Q1": (8.5, 29.0, 0), "R24": (11.6, 30.4, 0),
    # panel control (next to J2 pins 34-38) and termination options (next to the LVDS pins)
    "U5": (34.0, 15.6, 0), "C22": (34.0, 12.6, 0), "R12": (29.4, 13.0, 90), "R13": (30.9, 13.0, 90),
    "R14": (32.4, 12.6, 0), "JP2": (28.8, 19.6, 0), "JP3": (28.8, 23.4, 0),
    "R15": (43.0, 13.0, 90), "R16": (44.5, 13.0, 90), "R17": (46.0, 13.0, 90), "R18": (47.5, 13.0, 90),
    "R19": (49.0, 13.0, 90), "C23": (61.0, 12.0, 90), "C24": (62.5, 12.0, 90),
    # test points
    "TP1": (8.0, 39.0, 0), "TP2": (33.0, 40.0, 0), "TP3": (8.0, 35.8, 0), "TP4": (15.0, 53.6, 0),
    "TP5": (66.0, 50.0, 0), "TP6": (14.0, 36.6, 0), "TP7": (61.0, 36.0, 0), "TP8": (61.0, 31.5, 0),
    "TP9": (62.0, 22.0, 0), "TP10": (61.0, 42.0, 0), "TP11": (35.5, 19.6, 0), "TP12": (38.5, 23.5, 0),
    "TP13": (66.0, 12.0, 0), "TP14": (33.0, 27.0, 0), "TP15": (36.0, 27.0, 0), "TP16": (3.5, 26.5, 0),
    "TP17": (19.0, 6.0, 0), "TP18": (5.0, 37.6, 0), "TP19": (14.5, 23.5, 0), "TP20": (3.8, 10.0, 0),
}
HOLES = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]
SIDE_COMMENT = "All parts top side (single-sided JLC assembly)."


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "lib", "lcd_adapter.pretty") if lib == "lcd_adapter" else os.path.join(KFP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    assert fp, f"footprint {fpid} not found"
    fp.SetFPIDAsString(fpid)
    return fp


def box(fp, margin=0.0):
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
    m = MM(margin)
    return bb.GetLeft() - m, bb.GetTop() - m, bb.GetRight() + m, bb.GetBottom() + m


FIXED = {"J1", "J2", "J3", "U1", "H1", "H2", "H3", "H4"}   # everything else may shift to the nearest free spot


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


def main():
    net_tree = parse(open(os.path.join(PRJ, "build", "LCD_Adapter.net")).read())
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
    board.SetCopperLayerCount(4)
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

    # overlap check on courtyards
    boxes = [(fp.GetReference(),) + box(fp) for fp in board.GetFootprints()]
    clashes = []
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                clashes.append((a[0], b[0]))
        if not a[0].startswith("H") and a[1] < 0 or a[2] < 0 or a[3] > MM(W) or a[4] > MM(H):
            clashes.append((a[0], "board edge"))
    out = os.path.join(PRJ, "LCD_Adapter.kicad_pcb")
    board.Save(out)
    print("saved", out, "| courtyard clashes:", len(clashes))
    for c in clashes:
        print("  clash", c)


if __name__ == "__main__":
    main()

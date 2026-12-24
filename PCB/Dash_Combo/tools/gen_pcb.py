"""Build Dash_Combo.kicad_pcb (unrouted) from the schematic netlist (build/Dash_Combo.net).

Run with KiCad's bundled Python from PCB/Dash_Combo:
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
W, H = 96.0, 88.0
SLOT = (21.5, 31.75, 55.0, 35.75)     # the panel ribbon comes up through here (32.1 mm wide at its ears)
MM = pcbnew.FromMM

# ref: (x, y, rotation_deg)   origin = board top-left, y down. The board is seen from the back of the box; box x = 131 + x, y = 94.05 - y.
# Top strip (y < 28): plug-in parts and fuses, beside the fan. x 34-94, y 28-88 is under the fan: nothing above 4.6 mm there.
# x 22-55, y 36-52 is where the panel ribbon lies: only flat parts.
PLACE = {
    "J2": (17.6, 22.0, 0), "J6": (44.6, 20.0, 0), "J7": (53.1, 20.0, 0), "J1": (64.2, 20.0, 0),
    "F1": (78.75, 2.6, 270), "F2": (89.1, 2.6, 270), "J101": (9.5, 27.05, 270), "J102": (38.25, 57.0, 180),
    "D4": (70.6, 26.3, 0), "JP1": (66.6, 25.8, 180), "R6": (62.3, 25.6, 180),
    # 12 V entry
    "Q1": (78.0, 33.2, 90), "R1": (72.5, 38.3, 0), "D2": (71.9, 35.9, 0), "D3": (67.5, 31.2, 0), "TP1": (83.3, 31.5, 0),
    "D101": (86.6, 31.8, 90), "D102": (91.7, 41.1, 90), "TP101": (91.5, 48.6, 0),
    # fan buck (left cell)
    "F3": (59.5, 32.6, 90), "U4": (62.7, 50.7, 0), "C10": (58.85, 43.5, 90), "C11": (57.95, 50.9, 270), "C12": (62.7, 46.95, 0), "D8": (70.1, 48.4, 0),
    "L2": (70.05, 43.1, 0), "R11": (59.2, 54.45, 180), "R12": (70.3, 54.45, 180), "R13": (66.2, 54.45, 0), "C13": (75.35, 43.1, 90), "C14": (75.35, 48.1, 270),
    "TP4": (66.5, 57.2, 0),
    # Discovery buck (right cell)
    "U1": (81, 73.6, 0), "C2": (77.15, 66.4, 90), "C3": (76.25, 73.8, 270), "C4": (81, 69.85, 0), "D1": (88.4, 71.3, 0),
    "L1": (88.35, 66, 0), "R3": (77.5, 77.35, 180), "R4": (88.6, 77.35, 180), "R5": (84.5, 77.35, 0), "C5": (93.65, 66, 90), "C6": (93.65, 71, 270),
    "TP2": (74, 76, 0), "LED1": (90.5, 82.2, 0), "R2": (90.5, 79.8, 0), "TP3": (73.0, 80.6, 0),
    # screen branch: 3.3 V buck and panel switch
    "C102": (85.2, 53.1, 0), "C103": (84.35, 50.55, 0), "R101": (80.3, 54.2, 0), "U103": (80.5, 49.5, 0), "C104": (80.5, 46.8, 0),
    "D103": (86.6, 47.85, 0), "L102": (81, 42.4, 90), "R102": (77, 52.3, 0), "R103": (80.2, 52.3, 0), "C105": (86.2, 40.4, 0), "C106": (86.2, 42.7, 0),
    "TP102": (93.6, 58, 0), "U104": (80.6, 58.8, 0), "C107": (76.8, 57.9, 180), "C108": (84.4, 60.5, 0), "R104": (84.4, 58.7, 0), "C109": (84.7, 56.6, 0),
    "C110": (88.2, 56.6, 0), "R105": (76.8, 59.8, 180), "TP103": (88, 59.4, 0), "TP104": (70, 60, 0), "TP106": (74.2, 69.2, 0),
    # tall parts, clear of the fan
    "C1": (15.6, 78.65, 0), "C7": (17.2, 65.6, 90), "C15": (25.4, 78.6, 90), "C101": (6.6, 76.8, 0),
    "U2": (8.0, 57.0, 0), "U3": (8.0, 66.6, 0),
    "R7": (3.6, 47.0, 90), "D5": (9.0, 51.2, 0), "R8": (14.8, 54.8, 90), "C8": (16.4, 54.8, 90),
    "R9": (3.6, 41.6, 90), "D6": (18.2, 72.5, 0), "R10": (15.0, 70.0, 90), "C9": (15.0, 73.4, 90),
    # fan signals
    "Q2": (50.0, 26.0, 0), "R14": (46.0, 25.6, 90), "R15": (47.6, 25.6, 90), "R16": (53.4, 26.0, 90), "D9": (56.6, 27.9, 0), "R17": (57.3, 25, 0),
    "R18": (44.4, 28.6, 90), "R19": (46.0, 28.8, 90), "C16": (47.6, 28.8, 90), "D7": (50.6, 29.2, 0), "TP5": (63.5, 37, 0), "TP6": (64.0, 28.0, 0),
    "R20": (38, 70, 90), "TH1": (39.9, 70, 90), "C17": (41.8, 70, 90), "R21": (20.0, 60.0, 90), "C18": (21.6, 61.6, 90),
    # serializer beside the flex connector
    "U101": (18.4, 43.6, 0), "C112": (11.6, 40.4, 0), "C114": (11.0, 43.0, 0), "C115": (11.0, 44.6, 0), "C113": (11.6, 48.8, 0),
    "C118": (25.1, 43.1, 0), "C119": (29.2, 43.1, 0), "C116": (29.4, 47.6, 0), "C117": (25.1, 47.6, 0), "C120": (7.0, 45.6, 90), "R106": (8.0, 41.6, 90),
    "R107": (18.9, 52.2, 0), "C111": (15.6, 52.2, 0), "R111": (25.1, 49.45, 0), "C121": (28.6, 49.45, 0),
    "R108": (15.2, 31.2, 0), "R109": (15.2, 32.8, 0), "R110": (18.4, 32.8, 0),
    "TP107": (6.0, 42.0, 0), "TP108": (18.6, 34.6, 0), "TP109": (20, 54.6, 0), "TP110": (4.0, 52.0, 0),
    # panel control, below its connector
    "U105": (28.0, 66.0, 0), "C122": (28.0, 62.8, 0), "R112": (24.0, 66.0, 90), "R113": (25.4, 72.0, 90), "R114": (30.0, 70.0, 0),
    "JP102": (29.0, 73.0, 0), "JP103": (29.0, 76.4, 0), "R115": (39.8, 60.3, 90), "R116": (38.1, 60.3, 90), "R117": (36.4, 60.3, 90), "R118": (33.0, 60.3, 90),
    "R119": (34.7, 60.3, 90), "C123": (42.0, 62.0, 90), "C124": (43.8, 62.0, 90),
    "TP111": (33.0, 66.0, 0), "TP112": (33.0, 69.4, 0), "TP113": (43.0, 66.0, 0), "TP114": (24.0, 76.0, 0),
    # backlight, right of the connector
    "U102": (61.0, 66.0, 180), "D104": (53.1, 67.75, 0), "L101": (54.7, 73.05, 90), "C129": (51.6, 60.55, 0), "C130": (51.6, 64.0, 0), "C131": (47.1, 67.9, 90),
    "C125": (61, 71.55, 0), "C126": (61, 75.05, 0), "C127": (61, 78.55, 0), "C128": (61, 81.2, 0), "JP101": (66.0, 82.0, 0),
    "R120": (57.4, 61, 0), "C132": (57.4, 59.1, 0), "R121": (57.4, 57.2, 0), "R122": (67.6, 62.4, 0), "R123": (67.4, 67, 0), "C133": (67.4, 68.9, 0),
    "Q101": (71.5, 64.6, 0), "R124": (74.6, 64.6, 90),
    "TP116": (68, 74, 0), "TP117": (47.4, 73.0, 0), "TP118": (72, 57, 0), "TP119": (63.8, 59.8, 0),
    # expansion pads
    "J10": (9.4, 85.4, 90), "J11": (9.0, 8.0, 90),
}
HOLES = [(3.5, 3.5), (92.5, 32.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]      # top right sits below the fuse holders
SIDE_COMMENT = "All parts top side (single-sided JLC assembly)."


LABELS = [  # (x, y, size, text): what the owner needs to read while wiring; every plug pin is named
    (44.6, 22.4, 0.8, "RPM"), (47.1, 23.6, 0.8, "SPD"), (49.7, 22.4, 0.8, "GND"),
    (53.1, 22.4, 0.8, "+12F"), (55.6, 23.6, 0.8, "GND"), (58.2, 22.4, 0.8, "TACH"), (60.7, 23.6, 0.8, "PWM"),
    (64.2, 22.4, 0.8, "+12V"), (66.7, 23.6, 0.8, "GND"), (69.3, 22.4, 0.8, "CANH"), (72.0, 23.4, 0.8, "CANL"),
    (47.0, 9.0, 0.8, "J6 RPM/SPEED"), (56.9, 9.0, 0.8, "J7 FAN"), (67.9, 9.0, 0.8, "J1 CAR 12V+CAN"),
    (28.1, 10.6, 1.0, "J2 TO STM32"), (78.75, 27.2, 0.8, "F1 1A"), (89.1, 27.2, 0.8, "F2 2A"),
    (9.4, 83.4, 0.8, "3V3"), (11.9, 83.4, 0.8, "GND"), (14.5, 83.4, 0.8, "A2"), (17.0, 83.4, 0.8, "A3"), (19.6, 83.4, 0.8, "D0"), (22.1, 83.4, 0.8, "D1"),
    (30.0, 85.4, 0.9, "SPARE 3.3V ONLY"), (9.0, 5.7, 0.8, "+12V"), (12.0, 5.7, 0.8, "GND"), (13.4, 10.6, 0.8, "J11 12V OUT"),
    (56.0, 85.6, 1.0, "TRACKCAN DASH COMBO TCAN-86 REV A"),
]


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "lib", "dash_combo.pretty") if lib == "dash_combo" else os.path.join(KFP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    assert fp, f"footprint {fpid} not found"
    fp.SetFPIDAsString(fpid)
    return fp


def box(fp, margin=0.0):
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
    m = MM(margin)
    return bb.GetLeft() - m, bb.GetTop() - m, bb.GetRight() + m, bb.GetBottom() + m


FIXED = {"J1", "J2", "J6", "J7", "J101", "J102", "F1", "F2", "U101", "H1", "H2", "H3", "H4"} | set("""
    L101 C131
    R115 R116 R117 R118 R119
    U4 C11 C10 C12 D8 L2 C13 C14 R11 R13 R12 U1 C3 C2 C4 D1 L1 C5 C6 R3 R5 R4
    D2 R1 F3 D9 R17 R6 JP1 D102 U103 C104 L102 D103 C103 C102 C105 C106 R103 R102 R101 U104 C107 C108
    R104 C109 C110 R105 R121 C132 R120 R122 R123 C133 Q101 R124 D104 C129 C130 C125 C126 C127 C128 TH1 R20 C17
    C118 C119 C117 C116 R111 C121 R107 C111""".split())       # supplies and serializer: exactly where placed. The rest may shift to the nearest free spot
LANES = [(22.9, 40.75, 38.9, 42.3), (22.9, 43.9, 36.0, 46.4), (31.7, 40.75, 38.9, 57.0)]      # the hand-laid LVDS pairs (route.py)


def legalize(board):
    """Keep big parts where placed; move each small part to the nearest free spot (0.25 mm spiral) around its target."""
    fps = sorted(board.GetFootprints(), key=lambda f: (f.GetReference() not in FIXED, -f.GetArea()))
    placed = [tuple(MM(v) for v in q) for q in [SLOT] + LANES]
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
        placed.append(box(fp, 0.1))


def silk(board):
    """Board labels, then every visible reference in the nearest spot that covers no pad, hole, slot, label, part or other reference and is
    nearer to its own part than to any other labelled part. No such spot: hidden (still on the fabrication drawing)."""
    for t in [t for t in board.GetDrawings() if t.GetClass() == "PCB_TEXT"]:
        board.Delete(t)
    for x, y, size, txt in LABELS:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(txt)
        t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(0.15))
        board.Add(t)
    named = {l[3].split()[0] for l in LABELS}
    m = MM(0.12)
    grow = lambda b: (b.GetLeft() - m, b.GetTop() - m, b.GetRight() + m, b.GetBottom() + m)
    taken = [tuple(MM(v) for v in SLOT)] + [grow(t.GetBoundingBox()) for t in board.GetDrawings() if t.GetClass() == "PCB_TEXT"]
    for fp in board.GetFootprints():
        taken += [grow(p.GetBoundingBox()) for p in fp.Pads()] + [grow(g.GetBoundingBox()) for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_SilkS]
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_Fab and g.GetClass() == "PCB_SHAPE":
                taken.append(grow(g.GetBoundingBox()))           # not under a part body either
    rivals = {f.GetReference(): box(f) for f in board.GetFootprints() if f.Reference().IsVisible() and not f.GetReference().startswith("H")}
    away = lambda b, p: max(p[0] - b[2], b[0] - p[2], 0) ** 2 + max(p[1] - b[3], b[1] - p[3], 0) ** 2
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        ref = fp.Reference()
        if fp.GetReference().startswith("H") or fp.GetReference() in named:
            ref.SetVisible(False)
        if not ref.IsVisible():
            continue
        ref.SetTextAngleDegrees(0)
        ref.SetKeepUpright(True)
        bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox() if fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else fp.GetBoundingBox(False)
        c, spots = bb.Centre(), []
        for i in range(-24, 25):
            for j in range(-24, 25):
                spots.append((c.x + MM(0.5 * i), c.y + MM(0.5 * j)))
        spots.sort(key=lambda q: (q[0] - c.x) ** 2 + (q[1] - c.y) ** 2)
        for x, y in spots:
            ref.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
            b = grow(ref.GetBoundingBox())
            if b[0] > MM(0.8) and b[1] > MM(0.8) and b[2] < MM(W - 0.8) and b[3] < MM(H - 0.8) and \
                    all(not (b[0] < p[2] and p[0] < b[2] and b[1] < p[3] and p[1] < b[3]) for p in taken) and \
                    all(2 * away(b, rivals[fp.GetReference()]) <= away(b, p) for k, p in rivals.items() if k != fp.GetReference()):
                taken.append(b)
                break
        else:
            print("  no silkscreen spot for", fp.GetReference())
            ref.SetVisible(False)


def main():
    net_tree = parse(open(os.path.join(PRJ, "build", "Dash_Combo.net")).read())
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
            fp.GetField("LCSC").SetVisible(False)
        if c["dnp"]:
            fp.SetDNP(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        if ref[0] in "RCDQLT" and not ref.startswith("TP"):
            fp.Reference().SetVisible(False)          # dense: reference stays on the fab drawing only
        else:
            fp.Reference().SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))   # JLC minimum silk text height 1.0 mm
            fp.Reference().SetTextThickness(MM(0.15))
        if ref.startswith("JP"):
            fp.SetExcludedFromPosFiles(True)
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
    x0, y0, x3, y3 = SLOT
    slot = [(x0, y0), (x3, y0), (x3, y3), (x0, y3), (x0, y0)]
    for (x1, y1), (x2, y2) in list(zip(pts, pts[1:])) + list(zip(slot, slot[1:])):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        s.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
        s.SetWidth(MM(0.1))
        board.Add(s)

    legalize(board)
    silk(board)

    # overlap check on courtyards
    boxes = [(fp.GetReference(),) + box(fp) for fp in board.GetFootprints()]
    clashes = []
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                clashes.append((a[0], b[0]))
        if not a[0].startswith("H") and a[1] < 0 or a[2] < 0 or a[3] > MM(W) or a[4] > MM(H):
            clashes.append((a[0], "board edge"))
    out = os.path.join(PRJ, "Dash_Combo.kicad_pcb")
    board.Save(out)
    print("saved", out, "| courtyard clashes:", len(clashes))
    for c in clashes:
        print("  clash", c)


if __name__ == "__main__":
    if sys.argv[1:] == ["silk"]:                       # redo only the printing on an already routed board
        brd = pcbnew.LoadBoard(os.path.join(PRJ, "Dash_Combo.kicad_pcb"))
        for f in brd.GetFootprints():
            f.Reference().SetVisible(not (f.GetReference()[0] in "RCDQLT" and not f.GetReference().startswith("TP")))
        silk(brd)
        brd.Save(brd.GetFileName())
    else:
        main()

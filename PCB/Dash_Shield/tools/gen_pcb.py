"""Build Dash_Shield.kicad_pcb (unrouted) from the schematic netlist (build/Ethanol_Carrier.net).

Run with KiCad's bundled Python from PCB/Dash_Shield:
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
W, H = 68.58, 53.34                     # Arduino Uno V3 shield body (2.70 x 2.10 in); the Uno header pattern and holes stay at their origin
# TCAN-38 mounting tail: the outline grows to 80 mm wide (the LCD adapter's width) so four M3 holes can sit 73 x 49 mm apart, 3.5 mm
# in from the adapter-sized corners, and 29 mm down for the fan circuit. Body coordinates are unchanged (the left ear is x < 0).
X0, X1, BT = -6.3, 73.7, 29.0
Y0, Y1 = 0.0, H + BT
# 73 x 49 mm, M3, 3.5 mm in from the corners of an adapter-sized 80 mm outline. The pattern is shifted 0.7 mm right of the corner-aligned
# position so a standoff at the top right stays 5.85 mm from the shield's own Uno hole at (66.04, 7.62) and the left ones clear J1.
LCD_HOLES = [(-2.8, 3.5), (70.2, 3.5), (-2.8, 52.5), (70.2, 52.5)]
MM = pcbnew.FromMM
AX, AY = 27.94, 2.54                    # Module:Arduino_UNO_R3_WithMountingHoles origin (pin 1 = NC of the power header)

# ref: (x, y, rotation_deg)   origin = board top-left, y down. The Arduino footprint brings the four Uno mounting holes.
PLACE = {
    "A1": (AX, AY, 0),
    "J1": (4.0, 12.0, 90), "J3": (4.0, 26.5, 90), "J6": (4.0, 36.0, 90),
    "F1": (11.0, 11.5, 0), "F2": (11.0, 23.0, 0),
    "Q1": (40.0, 11.0, 0), "R1": (52.0, 9.0, 0), "D2": (52.0, 13.0, 0), "D3": (38.0, 19.0, 0),
    "C1": (62.0, 17.0, 0), "C2": (56.0, 22.5, 0),
    "U1": (40.0, 28.0, 0), "C3": (52.5, 27.5, 0), "C4": (57.0, 31.5, 0), "LED1": (61.0, 26.5, 0), "R2": (50.0, 35.0, 0),
    "J4": (49.0, 47.5, 0),
    "J5": (36.0, 37.0, 0), "JP1": (36.0, 41.5, 0), "R3": (40.0, 41.5, 0), "D4": (45.0, 37.0, 0),
    "U2": (12.5, 30.5, 0), "R4": (21.5, 30.0, 0), "D5": (21.5, 33.3, 0), "R5": (21.5, 36.6, 0), "C5": (9.4, 35.2, 90),
    # TCAN-38 fan circuit in the tail (y > 56: below the LCD adapter's 56 mm outline); vertical (rot 90) axial parts keep it compact
    "F3": (-3.6, 62.8, 0), "U4": (28.0, 61.0, 0), "C7": (30.0, 69.5, 0), "C8": (46.0, 63.0, 0), "Q2": (56.0, 60.0, 0), "C9": (61.0, 73.0, 90),
    "J7": (67.0, 74.5, 90),
    "R12": (-4.0, 80.5, 90), "R13": (-0.5, 80.5, 90), "C10": (3.0, 80.5, 90), "D7": (6.5, 80.5, 90),
    "R14": (10.5, 80.5, 90), "R15": (14.0, 80.5, 90), "C11": (17.5, 80.5, 90), "J8": (23.0, 78.0, 90), "J9": (30.0, 78.0, 90),
    "R16": (36.5, 80.5, 90), "R17": (40.0, 80.5, 90), "C12": (43.5, 80.5, 90),
    "R10": (47.0, 80.5, 90), "R11": (50.5, 80.5, 90), "R8": (54.0, 80.5, 90), "R9": (57.5, 80.5, 90),
    "TP1": (64.5, 58.5, 0), "TP2": (69.0, 58.5, 0), "TP3": (64.5, 62.5, 0), "TP4": (69.0, 62.5, 0),
    "U3": (12.5, 40.5, 0), "R6": (21.5, 40.3, 0), "D6": (21.5, 43.6, 0), "R7": (21.5, 46.9, 0), "C6": (9.4, 46.3, 90),
}
HOLES = list(LCD_HOLES)
# parts added by TCAN-38 may use the whole tail; the original TCAN-35 parts keep the old body-only search area so they land where they did
TAIL_PARTS = {"F3", "U4", "C7", "C8", "C9", "J7", "Q2", "R8", "R9", "R10", "R11", "R12", "R13", "C10", "D7", "R14", "R15", "C11", "J8", "R16",
              "R17", "C12", "J9", "TP1", "TP2", "TP3", "TP4"}
# keep-out boxes for the Arduino headers and holes (board coords), used instead of the module's whole-board courtyard
ARD_KEEPOUT = [(AX - 1.6, AY - 1.6, AX + 35.56 + 1.6, AY + 1.6), (AX - 9.14 - 1.6, AY + 48.26 - 1.6, AX + 35.56 + 1.6, AY + 48.26 + 1.6),
               (AX - 13.97 - 3.6, AY - 3.6, AX - 13.97 + 3.6, AY + 3.6), (AX - 12.7 - 3.6, AY + 48.26 - 3.6, AX - 12.7 + 3.6, AY + 48.26 + 3.6),
               (AX + 38.1 - 3.6, AY + 5.08 - 3.6, AX + 38.1 + 3.6, AY + 5.08 + 3.6), (AX + 38.1 - 3.6, AY + 33.02 - 3.6, AX + 38.1 + 3.6, AY + 33.02 + 3.6)]


def arduino_courtyard(fp):
    """Replace the module's whole-board courtyard and fab outline by courtyards around its header rows and holes."""
    for g in fp.GraphicalItems():                  # moved to a comments layer (removing them breaks the SWIG objects)
        if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.F_Fab, pcbnew.F_SilkS):
            g.SetLayer(pcbnew.Cmts_User)
    for x1, y1, x2, y2 in ARD_KEEPOUT:
        sh = pcbnew.PCB_SHAPE(fp)
        sh.SetShape(pcbnew.SHAPE_T_RECT)
        sh.SetLayer(pcbnew.F_CrtYd)
        sh.SetStart(pcbnew.VECTOR2I(MM(x1 - AX), MM(y1 - AY)))
        sh.SetEnd(pcbnew.VECTOR2I(MM(x2 - AX), MM(y2 - AY)))
        sh.SetWidth(MM(0.05))
        fp.Add(sh)


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "trackcan" else os.path.join(KFP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    assert fp, f"footprint {fpid} not found"
    fp.SetFPIDAsString(fpid)
    return fp


def box(fp, margin=0.0):
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
    m = MM(margin)
    return bb.GetLeft() - m, bb.GetTop() - m, bb.GetRight() + m, bb.GetBottom() + m


FIXED = {"A1", "J1", "J3", "J4", "J6", "F1", "F2", "U1", "Q1", "D3", "F3", "U4", "J7"}   # everything else may shift to the nearest free spot


def legalize(board):
    """Keep big parts where placed; move each small part to the nearest free spot (0.25 mm spiral) around its target."""
    fps = sorted((f for f in board.GetFootprints() if not f.GetReference().startswith("H")),   # the mounting holes stay where specified
                 key=lambda f: (f.GetReference() not in FIXED, -f.GetArea()))
    placed = []
    edge = MM(0.6)
    for fp in fps:
        if fp.GetReference() == "A1":
            placed.extend((MM(a), MM(b), MM(c), MM(d)) for a, b, c, d in ARD_KEEPOUT)
            continue
        x0, y0 = fp.GetPosition().x, fp.GetPosition().y
        best = None
        for r in range(0, 60):                      # up to 15 mm away
            ring = [(0, 0)] if r == 0 else [(dx, dy) for dx in range(-r, r + 1) for dy in (-r, r)] + \
                   [(dx, dy) for dy in range(-r + 1, r) for dx in (-r, r)]
            ring.sort(key=lambda d: d[0] ** 2 + d[1] ** 2)
            for dx, dy in ring:
                fp.SetPosition(pcbnew.VECTOR2I(x0 + MM(0.25 * dx), y0 + MM(0.25 * dy)))
                b = box(fp, 0.1)
                bx0, bx1, by1 = (X0, X1, Y1) if fp.GetReference() in TAIL_PARTS else (0.0, W, H)
                off = b[0] < MM(bx0) + edge or b[1] < MM(Y0) + edge or b[2] > MM(bx1) - edge or b[3] > MM(by1) - edge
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
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(0.15))
    board.Add(t)


def back_label(board, text, x, y, size=1.0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetLayer(pcbnew.B_SilkS)
    t.SetMirrored(True)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(0.15))
    board.Add(t)


def outline_drawings(board):
    lines = ["TrackCAN DASH SHIELD (TCAN-35) Rev A", "J1 trunk: 1 12V  2 GND  3 CAN H  4 CAN L", "J3 LCD 12V out: 1 +12V  2 GND (F2 2A T)",
             "J6: 1 RPM  2 SPEED  3 GND", "J4 USB-A 5V -> DISCO CN15, JP8 = USBPWR", "J5 -> DISCO CAN connector: 1 H  2 GND  3 L",
             "JP1 = 120R CAN terminator (end of bus only)",
             "TCAN-38 tail: 4 x M3 for the LCD adapter (73 x 49 mm)"]
    for i, line in enumerate(lines):
        back_label(board, line, 34.0, 10.0 + 4.2 * i, 1.0)
    for x, y, line in ((59.8, 77.6, "1 +12V red"), (59.8, 78.8, "2 GND blk"), (59.8, 80.0, "3 TACH yel"), (59.8, 81.2, "4 PWM blue"),
                       (19.5, 71.8, "J8 inlet NTC"), (26.0, 72.5, "J9 LCD NTC"), (-5.4, 56.3, "F3 0.315A T")):
        label(board, line, x, y, 1.0)


def main():
    net_tree = parse(open(os.path.join(PRJ, "build", "Dash_Shield.net")).read())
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
            for fld in fp.GetFields():
                if fld.GetName() == "LCSC":
                    fld.SetVisible(False)
        if c["dnp"]:
            fp.SetDNP(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        if ref[0] in "RC" and ref[1:].isdigit():
            fp.Reference().SetVisible(False)          # dense 0603/0805: reference stays on the fab drawing only
        else:
            fp.Reference().SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))   # JLC minimum silk text height 1.0 mm
            fp.Reference().SetTextThickness(MM(0.15))
        if ref == "A1":
            arduino_courtyard(fp)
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
        h.Reference().SetVisible(False)
        for g in h.GraphicalItems():                  # the 3.45 mm courtyard would clash with the Uno hole keep-out; the standoff check is tools/check_mech.py
            if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.F_SilkS):
                g.SetLayer(pcbnew.Cmts_User)
        h.SetPosition(pcbnew.VECTOR2I(MM(hx), MM(hy)))
        board.Add(h)

    # outline (straight segments only: the Specctra export used for routing rejects arcs)
    pts = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1), (X0, Y0)]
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
    boxes = [(fp.GetReference(),) + box(fp) for fp in board.GetFootprints() if fp.GetReference() != "A1"]
    boxes += [("A1-keepout",) + (MM(a), MM(b), MM(c), MM(d)) for a, b, c, d in ARD_KEEPOUT]
    clashes = []
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                clashes.append((a[0], b[0]))
        if not a[0].startswith(("H", "A1")) and a[1] < MM(X0) or a[2] < MM(Y0) or a[3] > MM(X1) or a[4] > MM(Y1):
            clashes.append((a[0], "board edge"))
    out = os.path.join(PRJ, "Dash_Shield.kicad_pcb")
    board.Save(out)
    print("saved", out, "| courtyard clashes:", len(clashes))
    for c in clashes:
        print("  clash", c)


if __name__ == "__main__":
    main()

"""Generate the L-shaped 40-way flex (JLC flex PCB): Discovery U33 pads -> J101 of the Dash combo board, all in one plane.

Run with KiCad's bundled Python from PCB/Dash_Combo:  .../python3 tools/gen_flex.py     Output: flex/LCD_Flex.kicad_pcb (+ .kicad_pro)

Drawn as seen from the BACK of the box = from its copper side. Positions are box coordinates (x right, y up, seen from the back),
shared with assets/3D Prints/dash_thin.py. Pin order follows from the geometry: UM2488 figure 4 puts U33 pin 1 at the low-x end; the
tail leaves U33 upward (+y) and turns right, so pin 1 runs on the outside and arrives at the top, which is pad 1 of J101.

Construction as the TCAN-62 flex: 1 layer, 25 um PI, finished 0.07 mm, ENIG, yellow coverlay; J101 end 0.25 mm PI stiffener on the
back (0.30 mm at the contacts). J101 end per XUNPU FPC-05FB "recommended FPC/FFC dimension": contact 0.30 wide on 0.50 pitch,
(N+1) x 0.5 = 20.5 mm wide, contacts >= 3.0 mm, stiffener 6.0 mm. U33 end: bare fingers FD_W x FD_L on 0.80 mm pitch, soldered
copper side down onto U33 (pad size NOT measured yet).
"""
import os

import pcbnew

PRJ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "flex"))
MM = pcbnew.FromMM
N = 40
PD, PJ = 0.8, 0.5                       # pitch at U33 (Rocktech spec p.16 [doc]) and at J101
WD, WJ = 34.0, (N + 1) * PJ             # flex width at U33 and at J101 (20.5)
FD_W, FD_L = 0.40, 2.0                  # U33 finger. Owner photo + calipers 2026-12-24: pads about 0.50 wide, 2.5 long showing; 0.5 mm of pad stays bare past the tip for the solder
FJ_W, FINGER = 0.30, 3.0                # J101 finger (XUNPU recommended FPC)
TRACE, STIFF, EDGE_GAP = 0.25, 6.0, 0.2
NO_COPPER = (1, 2)                      # U33 pins 1/2 = the Discovery's own backlight boost output: no conductor
U33 = (66.0, 50.15)                     # box coordinates: Discovery at (1, 6.05), U33 scaled from UM2488 figure 4 (+-0.5 mm)
J101 = (131.0 + 9.5, 94.05 - 27.05)     # signal pad row of J101 on the combo board
TIP = J101[0] - 5.10 + 2.10 + 1.0       # connector face is 5.10 before the pads, the flex goes 2.10 in, +1.0 mm slack for the step in height
Y0 = U33[1] - FD_L / 2                  # finger tips point down
XD = lambda k: U33[0] + (k - 20.5) * PD
YJ = lambda k: J101[1] + (20.5 - k) * PJ
KX = lambda x: x - 44.0                 # box -> drawing
KY = lambda y: 82.0 - y
CH = 1.0                                # 45-degree corner of every conductor


def conductor(k):
    return [(XD(k), U33[1]), (XD(k), YJ(k) - CH), (XD(k) + CH, YJ(k)), (TIP - EDGE_GAP - FINGER / 2, YJ(k))]


def length(k):
    p = conductor(k)
    return sum(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(p, p[1:]))


LONGEST = max(length(k) for k in range(1, N + 1) if k not in NO_COPPER)
XL, XR, YB, YT = U33[0] - WD / 2, U33[0] + WD / 2, J101[1] - WJ / 2, J101[1] + WJ / 2
OUTLINE = [(XL, Y0 - EDGE_GAP), (XR, Y0 - EDGE_GAP), (XR, YB - 1.5), (XR + 1.5, YB), (TIP, YB), (TIP, YT), (XL + 3, YT), (XL, YT - 3)]


def seg(board, layer, x1, y1, x2, y2, w=0.1):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetLayer(layer)
    s.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
    s.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    s.SetWidth(MM(w))
    board.Add(s)


def text(board, layer, msg, x, y, size=1.0, angle=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetTextAngleDegrees(angle)
    t.SetText(msg)
    t.SetLayer(layer)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(0.15))
    board.Add(t)


# JLC flex: 4/4 mil trace/space with 1 oz; gold finger to edge 0.2 mm (capabilities page, read 2026-12-02)
FLEX_PRO = """{
  "board": { "design_settings": { "rules": { "min_clearance": 0.1, "min_copper_edge_clearance": 0.15,
                                             "min_track_width": 0.1 } } },
  "meta": { "filename": "LCD_Flex.kicad_pro", "version": 3 },
  "net_settings": { "classes": [ { "name": "Default", "clearance": 0.1, "track_width": 0.25, "via_diameter": 0.55,
                                   "via_drill": 0.3, "priority": 2147483647 } ], "meta": { "version": 4 } }
}
"""


def main():
    os.makedirs(PRJ, exist_ok=True)
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(2)
    pts = [(KX(x), KY(y)) for x, y in OUTLINE]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        seg(b, pcbnew.Edge_Cuts, *p, *q)
    fp = pcbnew.FOOTPRINT(b)
    fp.SetReference("FLEX1")
    fp.Reference().SetVisible(False)
    fp.SetValue("40-way L flex, Discovery U33 to combo board J101")
    b.Add(fp)
    for k in range(1, N + 1):
        if k in NO_COPPER:
            continue
        ni = pcbnew.NETINFO_ITEM(b, f"C{k}")
        b.Add(ni)
        for end, x, y, w, h in (("D", XD(k), U33[1], FD_W, FD_L), ("J", TIP - EDGE_GAP - FINGER / 2, YJ(k), FINGER, FJ_W)):
            pad = pcbnew.PAD(fp)
            pad.SetNumber(f"{end}{k}")
            pad.SetShape(pcbnew.PAD_SHAPE_RECT)
            pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            ls = pcbnew.LSET()
            ls.AddLayer(pcbnew.F_Cu)
            ls.AddLayer(pcbnew.F_Mask)
            pad.SetLayerSet(ls)
            pad.SetSize(pcbnew.VECTOR2I(MM(w), MM(h)))
            pad.SetPosition(pcbnew.VECTOR2I(MM(KX(x)), MM(KY(y))))
            pad.SetNet(ni)
            fp.Add(pad)
        c = conductor(k)
        for (x1, y1), (x2, y2) in zip(c, c[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(MM(KX(x1)), MM(KY(y1))))
            t.SetEnd(pcbnew.VECTOR2I(MM(KX(x2)), MM(KY(y2))))
            t.SetWidth(MM(TRACE))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(ni)
            b.Add(t)
    # stiffener = ONE filled polygon alone on User.1 (JLC capabilities page); material, thickness, side: fab/LCD_Flex_ORDER_NOTES.md
    poly = pcbnew.PCB_SHAPE(b)
    poly.SetShape(pcbnew.SHAPE_T_POLY)
    poly.SetLayer(pcbnew.User_1)
    poly.SetFilled(True)
    poly.SetWidth(0)
    poly.SetPolyPoints([pcbnew.VECTOR2I(MM(KX(x)), MM(KY(y))) for x, y in ((TIP - STIFF, YB), (TIP, YB), (TIP, YT), (TIP - STIFF, YT))])
    b.Add(poly)
    text(b, pcbnew.F_SilkS, "1", KX(XD(1)), KY(U33[1] + FD_L / 2 + 1.2), 1.0)
    text(b, pcbnew.F_SilkS, "1", KX(TIP - 5.0), KY(YJ(3)), 0.8)
    text(b, pcbnew.F_SilkS, "THIS SIDE ONTO U33", KX(U33[0] + 2), KY(U33[1] + 4.5), 1.0)
    text(b, pcbnew.F_SilkS, "J101 END", KX(TIP - 12), KY(J101[1]), 1.0)
    text(b, pcbnew.F_SilkS, "TrackCAN TCAN-86 L flex rev A", KX(105), KY(J101[1]), 1.0)
    # the order at J101 must be the pad order of the combo board (pad 1 on top), read from the board itself
    combo = pcbnew.LoadBoard(os.path.join(PRJ, "..", "Dash_Combo.kicad_pcb")).FindFootprintByReference("J101")
    for k in range(1, N + 1):
        q = combo.FindPadByNumber(str(k)).GetPosition()
        assert abs(94.05 - pcbnew.ToMM(q.y) - YJ(k)) < 0.01 and abs(131 + pcbnew.ToMM(q.x) - J101[0]) < 0.01, f"pin {k} does not line up with J101"
    out = os.path.join(PRJ, "LCD_Flex.kicad_pcb")
    b.Save(out)
    with open(os.path.join(PRJ, "LCD_Flex.kicad_pro"), "w") as f:
        f.write(FLEX_PRO)
    print(f"saved {out}: {XR - XL:.1f} / {WJ} mm wide, longest conductor {LONGEST:.1f} mm, J101 pads line up 1:1")


if __name__ == "__main__":
    main()

"""Generate the 40-way flex cable (JLC flex PCB): Discovery U33 pads -> adapter J1 (AFC01-S40, bottom contact).

Run with KiCad's bundled Python from PCB/LCD_Adapter:
  .../Python.framework/Versions/Current/bin/python3 tools/gen_flex.py [length_mm]
Output: flex/LCD_Flex.kicad_pcb (+ .kicad_pro).

Construction (JLC flex capabilities, read 2026-12-02): 1-layer, 25 um PI, 1 oz Cu, ENIG, yellow coverlay;
finished 0.07 mm (= 0.5 oz Cu, the only 0.07 stack in JLC's calculator). J1 end: 0.25 mm PI stiffener on the back.
Gold-finger area (no coverlay) = 0.07 - 0.0275 + 0.25 = 0.2925 mm vs the connector's 0.30 +-0.03 (design-notes section 11).
Finger geometry at the J1 end per JUSHUO AFC01 "recommended FPC/FFC dimension": contact 0.35 +-0.03 wide on
0.50 pitch, width (N+1) x 0.5 = 20.5 mm, contact length >= 3.0 mm, 0.30 +-0.03 mm thick.
Discovery end: 40 bare fingers 0.30 x 3.0 mm on 0.50 pitch, no stiffener, soldered face-down onto U33.

Orientation (design-notes section 11): copper side = the side that faces DOWN at both ends. Lay the flex flat, leaving
U33 in the same direction the original 4.3" panel flex left it; then conductor k = U33 pin k = J1 pin k.
Pin 1 is marked on the silkscreen at both ends.
"""
import os
import sys

import pcbnew

PRJ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "flex"))
MM = pcbnew.FromMM
N, P = 40, 0.5
WIDTH = (N + 1) * P                     # 20.5 mm
L = float(sys.argv[1]) if len(sys.argv) > 1 else 80.0   # 80 mm: sim_rgb_link.py passes all worst cases up to 100 mm; 150 mm does not
FINGER = 3.0                            # exposed length at both ends
STIFF = 6.0                             # stiffener length at the J1 end (AFC01 drawing: 6.0)
EDGE_GAP = 0.2                          # JLC: gold finger pad to board edge clearance
NO_COPPER = (1, 2)                      # U33 pins 1/2 = the Discovery's own backlight boost output (high voltage once the
                                        # 4.3" panel is gone): no conductor, so it can never reach the adapter side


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
    nets = {}
    # outline: x across (pin 1 at x = 0.75), y along the cable; y = 0 is the Discovery end, y = L the J1 end
    for (x1, y1), (x2, y2) in zip([(0, 0), (WIDTH, 0), (WIDTH, L), (0, L)], [(WIDTH, 0), (WIDTH, L), (0, L), (0, 0)]):
        seg(b, pcbnew.Edge_Cuts, x1, y1, x2, y2)
    fp = pcbnew.FOOTPRINT(b)
    fp.SetReference("FLEX1")
    fp.Reference().SetVisible(False)
    fp.SetValue("40-way flex, Discovery U33 to adapter J1")
    b.Add(fp)
    for k in range(1, N + 1):
        if k in NO_COPPER:
            continue
        x = P + (k - 1) * P             # 0.5 .. 20.0, centred in the 20.5 mm width
        ni = pcbnew.NETINFO_ITEM(b, f"C{k}")
        b.Add(ni)
        nets[k] = ni
        for end, (y0, w) in (("D", (EDGE_GAP, 0.30)), ("J", (L - EDGE_GAP - FINGER, 0.35))):
            pad = pcbnew.PAD(fp)
            pad.SetNumber(f"{end}{k}")
            pad.SetShape(pcbnew.PAD_SHAPE_RECT)
            pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            ls = pcbnew.LSET()
            ls.AddLayer(pcbnew.F_Cu)
            ls.AddLayer(pcbnew.F_Mask)
            pad.SetLayerSet(ls)
            pad.SetSize(pcbnew.VECTOR2I(MM(w), MM(FINGER)))
            pad.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y0 + FINGER / 2)))
            pad.SetNet(ni)
            fp.Add(pad)
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(MM(x), MM(EDGE_GAP + FINGER / 2)))
        t.SetEnd(pcbnew.VECTOR2I(MM(x), MM(L - EDGE_GAP - FINGER / 2)))
        t.SetWidth(MM(0.25))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(ni)
        b.Add(t)
    # stiffener = ONE filled polygon alone on User.1, no text on the board (JLC capabilities page); material,
    # thickness and side go in fab/LCD_Flex_ORDER_NOTES.md
    poly = pcbnew.PCB_SHAPE(b)
    poly.SetShape(pcbnew.SHAPE_T_POLY)
    poly.SetLayer(pcbnew.User_1)
    poly.SetFilled(True)
    poly.SetWidth(0)
    poly.SetPolyPoints([pcbnew.VECTOR2I(MM(x), MM(y)) for x, y in
                        [(0, L - STIFF), (WIDTH, L - STIFF), (WIDTH, L), (0, L)]])
    b.Add(poly)
    text(b, pcbnew.F_SilkS, "1", P, EDGE_GAP + FINGER + 1.2, 1.0)
    text(b, pcbnew.F_SilkS, "1", P, L - EDGE_GAP - FINGER - 1.2, 1.0)
    text(b, pcbnew.F_SilkS, "(1,2 NOT FITTED)", 7.0, EDGE_GAP + FINGER + 1.2, 0.8)
    text(b, pcbnew.F_SilkS, "(1,2 NOT FITTED)", 7.0, L - EDGE_GAP - FINGER - 1.2, 0.8)
    text(b, pcbnew.F_SilkS, "U33 END: THIS SIDE DOWN", WIDTH / 2, 8.0, 0.9)
    text(b, pcbnew.F_SilkS, "J1 END: THIS SIDE DOWN", WIDTH / 2, L - STIFF - 4.0, 0.9)
    text(b, pcbnew.F_SilkS, "TrackCAN TCAN-33 flex rev A  (pin 1 edge = this edge)", 3.0, L / 2, 1.0, 90)
    out = os.path.join(PRJ, "LCD_Flex.kicad_pcb")
    b.Save(out)
    with open(os.path.join(PRJ, "LCD_Flex.kicad_pro"), "w") as f:
        f.write(FLEX_PRO)
    print("saved", out, f"({WIDTH} x {L} mm)")


if __name__ == "__main__":
    main()

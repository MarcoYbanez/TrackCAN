"""Route Dash_Shield.kicad_pcb (2-layer, through-hole) with Freerouting and pour GND on both layers.

Run with KiCad's bundled Python from PCB/Dash_Shield, right after gen_pcb.py (fresh, unrouted board):
  .../Python.framework/Versions/Current/bin/python3 tools/route.py [passes]
GND pads are hidden from the router (net-less obstacles); after the import GND returns as two copper pours (F.Cu and B.Cu)
that connect to every GND pad and to each other through stitching vias.
"""
import os
import re
import subprocess
import sys

import pcbnew

PRJ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PCB = os.path.join(PRJ, "Dash_Shield.kicad_pcb")
BUILD = os.path.join(PRJ, "build")
FR = os.path.expanduser("~/Library/Application Support/konnect/freerouting/freerouting-2.5.0.jar")
MM, T = pcbnew.FromMM, pcbnew.ToMM
from gen_pcb import X0, X1, Y0, Y1   # noqa: E402  (TCAN-38: the outline includes the mounting tail)
HIDE_GND = False   # Rev B: route GND as tracks too, so no pad depends on a pour island (tools/gnd_islands.py checks)


def zone(board, layer, netname, inset=0.4):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(netname))
    z.SetMinThickness(MM(0.25))
    z.SetLocalClearance(MM(0.3))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)   # solid: thin thermal spokes starve between the tracks (hand-solder GND pins with a hot iron)
    z.SetThermalReliefGap(MM(0.3))
    z.SetThermalReliefSpokeWidth(MM(0.4))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((X0 + inset, Y0 + inset), (X1 - inset, Y0 + inset), (X1 - inset, Y1 - inset), (X0 + inset, Y1 - inset)):
        o.Append(MM(x), MM(y))
    board.Add(z)


def edge_keepout(board, width=1.0):
    """No tracks or vias within `width` of the board edge (the router otherwise hugs the outline past the 0.4 mm rule).
    Copper pours are still allowed, so the GND pour keeps its own 0.4 mm inset."""
    for x1, y1, x2, y2 in ((X0, Y0, X1, Y0 + width), (X0, Y1 - width, X1, Y1), (X0, Y0, X0 + width, Y1), (X1 - width, Y0, X1, Y1)):
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetDoNotAllowZoneFills(False)
        z.SetLayerSet(pcbnew.LSET.AllCuMask())
        o = z.Outline()
        o.NewOutline()
        for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
            o.Append(MM(x), MM(y))
        board.Add(z)


def stitch(board, pitch=4.0, r_free=0.9):
    """Fill the GND pours, then drop a 0.6/0.3 mm GND via wherever BOTH pours are solid copper for r_free around the
    point, so every island of either pour is tied to the other side. Returns the number of vias."""
    filler = pcbnew.ZONE_FILLER(board)
    zones = board.Zones()
    filler.Fill(zones)
    fills = {z.GetLayer(): z.GetFilledPolysList(z.GetLayer()) for z in zones if not z.GetIsRuleArea() and z.GetNetname() == "GND"}
    f, b = fills[pcbnew.F_Cu], fills[pcbnew.B_Cu]
    import math
    ring = [(0, 0)] + [(r_free * math.cos(a * math.pi / 4), r_free * math.sin(a * math.pi / 4)) for a in range(8)]
    gnd = board.FindNet("GND")
    pads = [p.GetPosition() for fp in board.GetFootprints() for p in fp.Pads()]
    n = 0
    y = Y0 + 2.5
    while y < Y1 - 2.0:
        x = X0 + 2.5
        while x < X1 - 2.0:
            if all(f.Contains(pcbnew.VECTOR2I(MM(x + dx), MM(y + dy))) and b.Contains(pcbnew.VECTOR2I(MM(x + dx), MM(y + dy)))
                   for dx, dy in ring) and all((T(p.x) - x) ** 2 + (T(p.y) - y) ** 2 > 2.2 ** 2 for p in pads):
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                v.SetWidth(MM(0.6))
                v.SetDrill(MM(0.3))
                v.SetNet(gnd)
                board.Add(v)
                n += 1
            x += pitch
        y += pitch
    filler.Fill(board.Zones())
    return n


def sanitize(path):
    """KiCad 10.0.8's SES import can leave a (tertiary_drill ... UNDEFINED) block on a via, which makes the board unloadable,
    and router vias take their net-class drill. Drop those blocks and keep a 0.15 mm annular ring."""
    s = open(path).read()
    s, n = re.subn(r"\n\t\t\(tertiary_drill\n(?:\t\t\t.*\n)*?\t\t\)", "", s)

    def fix(m):
        size, drill = float(m.group(2)), float(m.group(4))
        if size - drill < 0.3 - 1e-6:
            drill = round(size - 0.3, 4)
        return f"{m.group(1)}{m.group(2)}{m.group(3)}{drill:g}"
    s, _ = re.subn(r"(\(via\n\t\t\(at [^)]*\)\n\t\t\(size )([\d.]+)(\)\n\t\t\(drill )([\d.]+)", fix, s)
    open(path, "w").write(s)
    if n:
        print("sanitized", n, "tertiary_drill block(s)")


def main(passes):
    board = pcbnew.LoadBoard(PCB)
    assert len(board.GetTracks()) == 0 and len(board.Zones()) == 0, "run gen_pcb.py first (board already routed)"
    edge_keepout(board)
    zero = board.FindNet("")
    gnd = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == "GND" and HIDE_GND:
                gnd.append(p)
                p.SetNet(zero)
    os.makedirs(BUILD, exist_ok=True)
    dsn, ses = os.path.join(BUILD, "Dash_Shield.dsn"), os.path.join(BUILD, "Dash_Shield.ses")
    assert pcbnew.ExportSpecctraDSN(board, dsn), "DSN export failed"
    print("DSN written; running Freerouting...", flush=True)
    with open(os.path.join(BUILD, "freerouting.log"), "w") as log:
        subprocess.run(["java", "-jar", FR, "-de", dsn, "-do", ses, "-mp", str(passes), "--gui.enabled=false"],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
    assert pcbnew.ImportSpecctraSES(board, ses), "SES import failed"
    gnet = board.FindNet("GND")
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetCode() == 0 and any(p.GetNumber() == q.GetNumber() and q.GetParentFootprint().GetReference() == fp.GetReference() for q in gnd):
                p.SetNet(gnet)
    # Rev B: router stubs are left at the router's own width (widening them after routing broke pad clearance)
    zone(board, pcbnew.F_Cu, "GND")
    zone(board, pcbnew.B_Cu, "GND")
    print("stitching vias:", stitch(board))
    board.Save(PCB)
    sanitize(PCB)
    print("routed and saved:", len(board.GetTracks()), "track/via items")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 40)

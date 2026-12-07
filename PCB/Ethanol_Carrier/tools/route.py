"""Route Ethanol_Carrier.kicad_pcb (2-layer, through-hole) with Freerouting and pour GND on both layers.

Run with KiCad's bundled Python from PCB/Ethanol_Carrier, right after gen_pcb.py (fresh, unrouted board):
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
PCB = os.path.join(PRJ, "Ethanol_Carrier.kicad_pcb")
BUILD = os.path.join(PRJ, "build")
FR = os.path.expanduser("~/Library/Application Support/konnect/freerouting/freerouting-2.5.0.jar")
MM, T = pcbnew.FromMM, pcbnew.ToMM
W, H = 108.0, 76.0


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
    for x, y in ((inset, inset), (W - inset, inset), (W - inset, H - inset), (inset, H - inset)):
        o.Append(MM(x), MM(y))
    board.Add(z)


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
    zero = board.FindNet("")
    gnd = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == "GND":
                gnd.append(p)
                p.SetNet(zero)
    os.makedirs(BUILD, exist_ok=True)
    dsn, ses = os.path.join(BUILD, "Ethanol_Carrier.dsn"), os.path.join(BUILD, "Ethanol_Carrier.ses")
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
    for t in board.GetTracks():                      # router sometimes leaves 0.15 mm stubs at pad exits: bring up to 0.25
        if t.GetClass() == "PCB_TRACK" and t.GetWidth() < MM(0.25):
            t.SetWidth(MM(0.25))
    zone(board, pcbnew.F_Cu, "GND")
    zone(board, pcbnew.B_Cu, "GND")
    board.Save(PCB)
    sanitize(PCB)
    print("routed and saved:", len(board.GetTracks()), "track/via items")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 40)

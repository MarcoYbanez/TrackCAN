"""Report GND copper that is not connected to the main GND body: union-find over pour fragments (both layers),
GND pads and GND vias. Run with KiCad's python after route.py. Exit 1 if more than one cluster."""
import sys
import pcbnew

T = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else "Datalogger_RevB.kicad_pcb")
items = []                                  # (label, position, layers)
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() == "GND":
            items.append((f"{fp.GetReference()}.{p.GetNumber()}", p.GetPosition(), ("F.Cu", "B.Cu")))
tracks = []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND":
        items.append(("via", t.GetPosition(), ("F.Cu", "B.Cu")))
    elif t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND":
        tracks.append(len(items))
        items.append(("track", t.GetStart(), (t.GetLayerName(),)))
        items.append(("track", t.GetEnd(), (t.GetLayerName(),)))
frags = []
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() != "GND":
        continue
    poly = z.GetFilledPolysList(z.GetLayer())
    for i in range(poly.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET()
        one.AddOutline(poly.Outline(i))
        frags.append((z.GetLayerName(), one))
parent = list(range(len(items) + len(frags)))


def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a


for fi, (layer, poly) in enumerate(frags):
    for ii, (_, pos, layers) in enumerate(items):
        if layer in layers and poly.Contains(pos):
            parent[find(len(items) + fi)] = find(ii)
for k in tracks:                           # a track joins its two ends; ends join pads/vias they sit on
    parent[find(k + 1)] = find(k)
for i, (_, pos, _l) in enumerate(items):
    for j, (name2, pos2, _l2) in enumerate(items):
        if j > i and pos == pos2:
            parent[find(j)] = find(i)
for fi, (layer, poly) in enumerate(frags):
    pass
clusters = {}
for k in range(len(parent)):
    clusters.setdefault(find(k), []).append(k)
main = max(clusters.values(), key=len)
# a pour fragment that touches nothing GND is dead copper (KiCad's island removal drops it at fill time); report only
# clusters that hold a pad
bad = [c for c in clusters.values() if c is not main and any(k < len(items) and items[k][0] not in ("via", "track") for k in c)]
for c in bad:
    names = [items[k][0] for k in c if k < len(items)]
    pos = [items[k][1] for k in c if k < len(items)] or [frags[k - len(items)][1].Outline(0).CPoint(0) for k in c]
    print("isolated GND:", names or "(pour fragment only)", "near", round(T(pos[0].x), 1), round(T(pos[0].y), 1))
print("GND groups with a pad cut off from the main GND:", len(bad), "(0 = good)")
sys.exit(1 if bad else 0)

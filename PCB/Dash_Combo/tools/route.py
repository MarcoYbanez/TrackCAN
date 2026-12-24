"""Route Dash_Combo.kicad_pcb with Freerouting and pour the copper zones.

Run with KiCad's bundled Python from PCB/Dash_Combo, right after gen_pcb.py (fresh, unrouted board):
  .../Python.framework/Versions/Current/bin/python3 tools/route.py [passes]

Method (Freerouting drops wires it routes on "power" plane layers from the .ses, so the planes are kept out of it):
 1. Fan out every SMD pad of the plane nets (GND -> In1.Cu, DISCO_3V3 -> In2.Cu around U101, GND in the rest of In2) with a short stub and a via.
 2. Hide the plane nets (pads, stubs, vias become net-less obstacles), lay the LVDS pairs, route the rest on F.Cu, In2.Cu and B.Cu; In1.Cu is
    a whole ground plane, In2.Cu gets ground (and the serializer supply) around its tracks.
 3. Restore the plane nets, add the plane zones and the F/B GND pours, fill.
"""
import math
import os
import subprocess
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))

PRJ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PCB = os.path.join(PRJ, "Dash_Combo.kicad_pcb")
BUILD = os.path.join(PRJ, "build")
FR = os.path.expanduser("~/Library/Application Support/konnect/freerouting/freerouting-2.5.0.jar")
MM, T = pcbnew.FromMM, pcbnew.ToMM
from gen_pcb import H, SLOT, W  # noqa: E402
PLANE_NETS = ("GND", "DISCO_3V3")   # fanned out to In1 / In2
HIDDEN_NETS = ("GND",)               # hidden from the router (pure plane net); DISCO_3V3 is also routed
DISCO_BOX = (0.4, 14.0, 31.0, 60.0)  # serializer supply plane: only around U101, away from the switching regulators
VIA_D, VIA_DRILL, STUB_W, CLR = 0.45, 0.25, 0.25, 0.16


def zone(board, layer, netname, box=(0.4, 0.4, W - 0.4, H - 0.4), priority=0):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(netname))
    z.SetAssignedPriority(priority)
    z.SetMinThickness(MM(0.2))
    z.SetLocalClearance(MM(0.25))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)   # no floating copper islands
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)   # machine reflow: solid joins; spokes starve at 0.5 mm pitch
    z.SetThermalReliefGap(MM(0.25))
    z.SetThermalReliefSpokeWidth(MM(0.3))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])):
        o.Append(MM(x), MM(y))
    board.Add(z)


def obstacles(board):
    """Copper on F.Cu as (kind, x, y, half_w, half_h|radius, net) in mm."""
    obs = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if not p.IsOnLayer(pcbnew.F_Cu) and not p.HasHole():
                continue
            bb = p.GetBoundingBox()
            obs.append(("rect", T(bb.Centre().x), T(bb.Centre().y), T(bb.GetWidth()) / 2, T(bb.GetHeight()) / 2,
                        p.GetNetname()))
        for item in fp.GraphicalItems():
            pass
    for fp in board.GetFootprints():            # every drilled hole blocks a new via (hole-to-hole spacing)
        for p in fp.Pads():
            if p.HasHole():
                bb = p.GetBoundingBox()
                obs.append(("rect", T(bb.Centre().x), T(bb.Centre().y), T(bb.GetWidth()) / 2 + 0.2,
                            T(bb.GetHeight()) / 2 + 0.2, "#hole"))
    return obs


def clear_of(obs, x, y, r, net):
    if x < 1.0 or y < 1.0 or x > W - 1.0 or y > H - 1.0:
        return False
    if SLOT[0] - 0.8 < x < SLOT[2] + 0.8 and SLOT[1] - 0.8 < y < SLOT[3] + 0.8:
        return False
    for kind, ox, oy, a, b, onet in obs:
        if onet == net and kind == "rect" and onet != "#hole":
            # same net: only avoid sitting on another pad of a different footprint area (fine), allow
            continue
        if kind == "rect":
            dx = max(abs(x - ox) - a, 0)
            dy = max(abs(y - oy) - b, 0)
            if math.hypot(dx, dy) < r + CLR:
                return False
        else:
            if math.hypot(x - ox, y - oy) < r + a + CLR:
                return False
    return True


def fences(board):
    """Temporary no-copper strips 0.45 mm around the ribbon slot and inside the board edge: the router does not know the edge rule."""
    m, out = 0.45, []
    x0, y0, x1, y1 = SLOT
    for a, b, c, d in ((x0 - m, y0 - m, x1 + m, y1 + m), (0, 0, W, m), (0, H - m, W, H), (0, 0, m, H), (W - m, 0, W, H)):
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetDoNotAllowZoneFills(True)
        z.SetLayerSet(pcbnew.LSET.AllCuMask())
        o = z.Outline()
        o.NewOutline()
        for x, y in ((a, b), (c, b), (c, d), (a, d)):
            o.Append(MM(x), MM(y))
        board.Add(z)
        out.append(z)
    return out


def hide_layer(path, layer):
    """Take one layer out of the DSN file, so the router cannot put anything on it (In1 stays a whole ground plane)."""
    s = open(path).read()
    while layer in s:
        a = s.rindex("(", 0, s.index(layer))
        if s[a:].startswith(("(circle", "(polygon", "(path", "(rect")):
            a = s.rindex("(", 0, a)                    # the (shape ...) or (keepout ...) around it
        depth = 0
        for b in range(a, len(s)):
            depth += (s[b] == "(") - (s[b] == ")")
            if depth == 0:
                break
        s = s[:a] + s[b + 1:]
    open(path, "w").write(s)


def outer_only(path, classes):
    """Power nets stay on the 35 um outer layers: In2.Cu is 15 um and carries about a third of the current (audit_pcb.py checks it)."""
    import re
    s = open(path).read()
    for c in classes:
        s, n = re.subn(r"(\n    \(class %s [^()]*(?:\"[^\"]*\"[^()]*)*\n      \(circuit\n)" % c, r"\1        (use_layer F.Cu B.Cu)\n", s)
        assert n == 1, f"class {c} not found in the DSN"
    open(path, "w").write(s)


def is_plane(name):
    return name.split("/")[-1] in PLANE_NETS


GROUPS = {}          # temporary fan-out net name -> real plane net


def path_clear(obs, pts, half_w, net, own):
    """Every point along the stub polyline keeps clearance from other-net copper (own pad excluded)."""
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.08) + 1)
        for i in range(n + 1):
            x, y = x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n
            for o in obs:
                kind, ox, oy, a, b, onet = o
                if onet == net or o is own or onet == "#hole":   # hole entries only constrain new vias
                    continue
                if kind == "rect":
                    if math.hypot(max(abs(x - ox) - a, 0), max(abs(y - oy) - b, 0)) < half_w + CLR:
                        return False
                elif math.hypot(x - ox, y - oy) < half_w + a + CLR:
                    return False
    return True


def tie_to_pad(board, fp, p, obs):
    """No room for a via: join the pad straight to a same-net pad of the same footprint that has its own vias
    (e.g. a GND pin to the thermal pad), along the pad's long axis toward the footprint centre."""
    net = p.GetNetname()
    targets = [q for q in fp.Pads() if GROUPS.get(q.GetNetname(), q.GetNetname()) == net
               and q.GetNumber() != p.GetNumber()
               and any(h.GetNumber() == q.GetNumber() and h.HasHole() for h in fp.Pads()) and not q.HasHole()]
    if not targets:
        return False
    q = targets[0]
    px, py = T(p.GetPosition().x), T(p.GetPosition().y)
    bb = p.GetBoundingBox()
    hw, hh = T(bb.GetWidth()) / 2, T(bb.GetHeight()) / 2
    ax, ay = (1, 0) if hw >= hh else (0, 1)
    cx, cy = T(fp.GetPosition().x), T(fp.GetPosition().y)
    sgn = 1 if ((cx - px) * ax + (cy - py) * ay) > 0 else -1
    for k in range(1, 40):
        ex, ey = px + sgn * ax * 0.1 * k, py + sgn * ay * 0.1 * k
        if q.HitTest(pcbnew.VECTOR2I(MM(ex), MM(ey))):
            ex, ey = ex + sgn * ax * 0.3, ey + sgn * ay * 0.3      # end well inside the target pad
            if not path_clear(obs, [(px, py), (ex, ey)], 0.15, net, None):
                return False
            if net.split("/")[-1] in HIDDEN_NETS:                  # one temporary net for pad + target (+ its vias)
                if q.GetNetname() in GROUPS:
                    fnet = q.GetNet()
                else:
                    fnet = pcbnew.NETINFO_ITEM(board, f"FANT{len(GROUPS)}")
                    board.Add(fnet)
                    GROUPS[fnet.GetNetname()] = net
                for r in fp.Pads():
                    if r.GetNumber() in (p.GetNumber(), q.GetNumber()):
                        r.SetNet(fnet)
            else:
                fnet = p.GetNet()
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(MM(px), MM(py)))
            t.SetEnd(pcbnew.VECTOR2I(MM(ex), MM(ey)))
            t.SetWidth(MM(0.3))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(fnet)
            t.SetLocked(True)
            board.Add(t)
            obs.append(("rect", (px + ex) / 2, (py + ey) / 2, abs(px - ex) / 2 + 0.15, abs(py - ey) / 2 + 0.15, net))
            print("  tied", fp.GetReference(), p.GetNumber(), "to pad", q.GetNumber())
            return True
    return False


def fanout(board):
    obs = obstacles(board)
    lvds(board, obs)
    added = 0
    for fp in board.GetFootprints():
        via_pads = {q.GetNumber() for q in fp.Pads() if q.HasHole()}    # e.g. U2 thermal pad: already has vias
        pads = [p for p in fp.Pads() if is_plane(p.GetNetname()) and p.IsOnLayer(pcbnew.F_Cu) and not p.HasHole()
                and p.GetNumber() not in via_pads]
        if not pads:
            continue
        cx, cy = T(fp.GetCourtyard(pcbnew.F_CrtYd).BBox().Centre().x), T(fp.GetCourtyard(pcbnew.F_CrtYd).BBox().Centre().y)
        many = len(fp.Pads()) > 8
        for p in pads:
            px, py = T(p.GetPosition().x), T(p.GetPosition().y)
            bb = p.GetBoundingBox()
            hw, hh = T(bb.GetWidth()) / 2, T(bb.GetHeight()) / 2
            # escape axis = the pad's long axis; direction = inward (big parts) or outward (small parts)
            ax, ay = (1, 0) if (hw >= hh if many else abs(cx - px) > abs(cy - py)) else (0, 1)       # small parts: along the part
            sgn = (1 if ((cx - px) * ax + (cy - py) * ay) > 0 else -1) * (1 if many else -1)
            if abs((cx - px) * ax + (cy - py) * ay) < 1e-6:
                sgn = 1
            reach = (hw if ax else hh)
            best = None
            for k in range(0, 17):
                d = reach + VIA_D / 2 + CLR + 0.05 + 0.15 * k
                for side in (0, 0.5, -0.5, 1.0, -1.0):
                    vx = px + sgn * ax * d + side * ay * 0.5
                    vy = py + sgn * ay * d + side * ax * 0.5
                    ex, ey = (vx, py) if ax else (px, vy)
                    if clear_of(obs, vx, vy, VIA_D / 2, p.GetNetname()) and \
                            path_clear(obs, [(px, py), (ex, ey), (vx, vy)], STUB_W / 2, p.GetNetname(), None):
                        best = (vx, vy)
                        break
                if best:
                    break
            if not best:
                if tie_to_pad(board, fp, p, obs):
                    added += 1
                    continue
                print("  no fanout spot for", fp.GetReference(), p.GetNumber())
                continue
            vx, vy = best
            real = p.GetNetname()
            if real.split("/")[-1] in HIDDEN_NETS:
                fnet = pcbnew.NETINFO_ITEM(board, f"FAN{added}")
                board.Add(fnet)
                GROUPS[f"FAN{added}"] = real
                p.SetNet(fnet)
            else:
                fnet = p.GetNet()
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(pcbnew.VECTOR2I(MM(vx), MM(vy)))
            via.SetWidth(MM(VIA_D))
            via.SetDrill(MM(VIA_DRILL))
            via.SetNet(fnet)
            via.SetLocked(True)
            board.Add(via)
            # stub: pad centre -> straight along the axis -> via
            ex, ey = (vx, py) if ax else (px, vy)
            for (x1, y1), (x2, y2) in (((px, py), (ex, ey)), ((ex, ey), (vx, vy))):
                if abs(x1 - x2) + abs(y1 - y2) < 1e-4:
                    continue
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
                t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
                t.SetWidth(MM(min(STUB_W, 2 * min(hw, hh))))
                t.SetLayer(pcbnew.F_Cu)
                t.SetNet(fnet)
                t.SetLocked(True)
                board.Add(t)
                obs.append(("rect", (x1 + x2) / 2, (y1 + y2) / 2, abs(x1 - x2) / 2 + STUB_W / 2,
                            abs(y1 - y2) / 2 + STUB_W / 2, real))
            obs.append(("circle", vx, vy, VIA_D / 2, 0, real))
            added += 1
    return added


def lvds(board, obs):
    """The five LVDS pairs U101 -> J102 by hand, top layer only, no vias: pin order is the same on both ends, so they nest as L shapes.
    0.20 mm wide on 0.35 mm pitch (netclass LVDS). Locked before the router starts."""
    u, j = board.FindFootprintByReference("U101"), board.FindFootprintByReference("J102")
    pos = lambda fp, net: next((T(p.GetPosition().x), T(p.GetPosition().y), p.GetNet()) for p in fp.Pads() if p.GetNetname().endswith(net))
    for pair in ("Y0", "Y1", "Y2", "CLK", "Y3"):
        ends = {k: (pos(u, f"LVDS_{pair}_{k}"), pos(j, f"LVDS_{pair}_{k}")) for k in "NP"}
        yc = (ends["N"][0][1] + ends["P"][0][1]) / 2
        xc = (ends["N"][1][0] + ends["P"][1][0]) / 2
        assert ends["N"][0][1] < ends["P"][0][1] and ends["N"][1][0] > ends["P"][1][0], f"{pair}: N must be the outer wire on both ends"
        for k, off, cut in (("N", 0.175, 1.5), ("P", -0.175, 1.295)):
            (ux, uy, net), (jx, jy, _) = ends[k]
            y, x = yc - off, xc + off
            pts = [(ux, uy), (ux + 1.2, uy), (ux + 1.2 + abs(y - uy), y), (x - cut, y), (x, y + cut), (x, jy - 1.3), (jx, jy - 1.3 + abs(jx - x)), (jx, jy)]
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
                t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
                t.SetWidth(MM(0.2))
                t.SetLayer(pcbnew.F_Cu)
                t.SetNet(net)
                t.SetLocked(True)
                board.Add(t)
                n = 1 if x1 == x2 or y1 == y2 else max(1, int(math.hypot(x2 - x1, y2 - y1) / 0.1))      # diagonals as small squares
                for i in range(n):
                    xa, ya, xb, yb = (x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n, x1 + (x2 - x1) * (i + 1) / n, y1 + (y2 - y1) * (i + 1) / n)
                    obs.append(("rect", (xa + xb) / 2, (ya + yb) / 2, abs(xa - xb) / 2 + 0.1, abs(ya - yb) / 2 + 0.1, net.GetNetname()))


def cleanup(board):
    """Remove router debris: vias joining copper on one layer only, and track ends that touch nothing."""
    removed = 0
    for _ in range(10):
        pads = {}
        for fp in board.GetFootprints():
            for p in fp.Pads():
                pads.setdefault(p.GetNetname(), []).append(p)
        layers_at, count_at, items = {}, {}, []
        for t in board.GetTracks():
            net = t.GetNetname()
            if t.GetClass() == "PCB_VIA":
                q = t.GetPosition()
                k = (net, int(q.x), int(q.y))
                count_at[k] = count_at.get(k, 0) + 1
                items.append((t, net, "via", [k], q))
            else:
                ks = []
                for e in (t.GetStart(), t.GetEnd()):
                    k = (net, int(e.x), int(e.y))
                    layers_at.setdefault(k, set()).add(t.GetLayer())
                    count_at[k] = count_at.get(k, 0) + 1
                    ks.append((k, e))
                items.append((t, net, "track", ks, None))
        by_net = {}
        for t, net, kind, ks, q in items:
            by_net.setdefault(net, []).append(t)
        dead = []
        for t, net, kind, ks, q in items:
            if is_plane(net):
                continue
            if kind == "via":
                if len(layers_at.get(ks[0], ())) < 2 and not any(p.HitTest(q) for p in pads.get(net, [])):
                    dead.append(t)
            else:
                for k, e in ks:
                    if count_at[k] < 2 and not any(p.HitTest(e) for p in pads.get(net, [])) and \
                            not any(u is not t and u.HitTest(e) for u in by_net[net]):
                        dead.append(t)
                        break
        if not dead:
            break
        for t in dead:
            board.Delete(t)
        removed += len(dead)
    print("cleanup removed", removed, "dangling item(s)")


def sanitize(path):
    """KiCad 10.0.8's SES import can leave an uninitialised (tertiary_drill ... UNDEFINED) block on a via, which makes
    the board unloadable. Vias here never use back-drilling, so drop those blocks."""
    import re
    s = open(path).read()
    s, n = re.subn(r"\n\t\t\(tertiary_drill\n(?:\t\t\t.*\n)*?\t\t\)", "", s)
    # via annular ring >= 0.10 mm, fixed in the saved file (the API value is not what gets written for router vias)
    def fix(m):
        size, drill = float(m.group(2)), float(m.group(4))
        if size - drill < 0.2 - 1e-6:
            drill = round(size - 0.2, 4)
        return f"{m.group(1)}{m.group(2)}{m.group(3)}{drill:g}"
    s, nv = re.subn(r"(\(via\n\t\t\(at [^)]*\)\n\t\t\(size )([\d.]+)(\)\n\t\t\(drill )([\d.]+)", fix, s)
    open(path, "w").write(s)
    if n:
        print("sanitized", n, "tertiary_drill block(s)")


def main(passes):
    board = pcbnew.LoadBoard(PCB)
    assert len(board.GetTracks()) == 0 and len(board.Zones()) == 0, "run gen_pcb.py first (board already routed)"
    n = fanout(board)
    print("fan-out vias:", n)
    # remaining plane-net pads (THT pins, thermal-pad vias): each its own temporary net, so nothing gets routed to them
    extra = 0
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname().split("/")[-1] in HIDDEN_NETS:
                key = f"FANX{extra}"
                fnet = pcbnew.NETINFO_ITEM(board, key)
                board.Add(fnet)
                GROUPS[key] = p.GetNetname()
                p.SetNet(fnet)
                extra += 1
    # remember the fan-out copper as plain integers (the SES import frees these objects)
    fan = []
    for t in board.GetTracks():
        net = GROUPS.get(str(t.GetNetname()), str(t.GetNetname()))
        if t.GetClass() == "PCB_VIA":
            q = t.GetPosition()
            fan.append(("via", (int(q.x), int(q.y)), None, int(t.GetWidth(pcbnew.F_Cu)), int(t.GetDrill()), None, net))
        else:
            a, b = t.GetStart(), t.GetEnd()
            fan.append(("track", (int(a.x), int(a.y)), (int(b.x), int(b.y)), int(t.GetWidth()), None, int(t.GetLayer()), net))
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        board.SetLayerType(layer, pcbnew.LT_SIGNAL)
    fences(board)
    os.makedirs(BUILD, exist_ok=True)
    dsn, ses = os.path.join(BUILD, "Dash_Combo.dsn"), os.path.join(BUILD, "Dash_Combo.ses")
    assert pcbnew.ExportSpecctraDSN(board, dsn), "DSN export failed"
    hide_layer(dsn, "In1.Cu")
    outer_only(dsn, ("Wide", "Power", "Supply"))
    print("DSN written; running Freerouting...", flush=True)
    with open(os.path.join(BUILD, "freerouting.log"), "w") as log:
        subprocess.run(["java", "-jar", FR, "-de", dsn, "-do", ses, "-mp", str(passes), "--gui.enabled=false"],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
    assert pcbnew.ImportSpecctraSES(board, ses), "SES import failed"
    for z in list(board.Zones()):
        board.Delete(z)
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() in GROUPS:
                p.SetNet(board.FindNet(GROUPS[p.GetNetname()]))
    fan_keys = {(k, a, b) for k, a, b, *_ in fan}
    for t in list(board.GetTracks()):              # imported copies of the fan-out (and anything net-less)
        if t.GetClass() == "PCB_VIA":
            q = t.GetPosition()
            key = ("via", (int(q.x), int(q.y)), None)
        else:
            s0, e0 = t.GetStart(), t.GetEnd()
            key = ("track", (int(s0.x), int(s0.y)), (int(e0.x), int(e0.y)))
        if t.GetNetCode() == 0 or t.GetNetname() in GROUPS or key in fan_keys:
            board.Delete(t)
    for kind, a, b, w, drill, layer, net in fan:
        if kind == "via":
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(*a))
            v.SetWidth(w)
            v.SetDrill(drill)
            v.SetNet(board.FindNet(net))
            board.Add(v)
        else:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(*a))
            t.SetEnd(pcbnew.VECTOR2I(*b))
            t.SetWidth(w)
            t.SetLayer(layer)
            t.SetNet(board.FindNet(net))
            board.Add(t)
    cleanup(board)
    # KiCad's SES import gives a router via its net class drill even when Freerouting chose a smaller padstack
    # (e.g. 0.45 mm pad with a 0.30 mm Power-class drill = 0.075 mm ring). Keep a 0.10 mm annular ring.
    fixed = 0
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            t.SetViaType(pcbnew.VIATYPE_THROUGH)          # In1 was hidden from the router, so the import calls some of them buried
            t.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            dia, drill = t.GetWidth(pcbnew.F_Cu), t.GetDrill()
            if dia - drill < MM(0.2):
                t.SetDrill(dia - MM(0.2))
                fixed += 1
    print("via drills reduced for annular ring:", fixed)
    for t in board.GetTracks():                       # the router necks this one down; it carries the backlight coil's peak current (DRC checks the gap)
        if t.GetClass() != "PCB_VIA" and t.GetNetname().endswith("/BL_SW") and t.GetWidth() < MM(0.4):
            t.SetWidth(MM(0.4))
    zone(board, pcbnew.In1_Cu, "GND")
    zone(board, pcbnew.In2_Cu, "GND")
    zone(board, pcbnew.In2_Cu, "DISCO_3V3", DISCO_BOX, 1)
    zone(board, pcbnew.F_Cu, "GND")
    zone(board, pcbnew.B_Cu, "GND")
    board.Save(PCB)                     # zones are filled by kicad-cli (drc --refill-zones --save-board)
    sanitize(PCB)
    print("routed and saved:", len(board.GetTracks()), "track/via items")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)

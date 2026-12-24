"""Mechanical checks of the routed board against the box (assets/3D Prints/dash_thin.py).  KiCad's Python, from PCB/Dash_Combo:  tools/check_mech.py"""
import math
import sys

import pcbnew

T = pcbnew.ToMM
b = pcbnew.LoadBoard("Dash_Combo.kicad_pcb")
fps = {f.GetReference(): f for f in b.GetFootprints()}
fails = []


def ok(c, m):
    print(("PASS  " if c else "FAIL  ") + m)
    if not c:
        fails.append(m)


def court(ref):
    c = fps[ref].GetCourtyard(pcbnew.F_CrtYd).BBox()
    return T(c.GetLeft()), T(c.GetTop()), T(c.GetRight()), T(c.GetBottom())


edge = [(T(s.GetStart().x), T(s.GetStart().y)) for s in b.GetDrawings() if s.GetLayer() == pcbnew.Edge_Cuts]
xs, ys = [p[0] for p in edge], [p[1] for p in edge]
ok((min(xs), min(ys), max(xs), max(ys)) == (0, 0, 96, 88), "board outline 96 x 88 mm")
inner = [p for p in edge if 0 < p[0] < 96 and 0 < p[1] < 88]
sx, sy = sorted({p[0] for p in inner}), sorted({p[1] for p in inner})
ok(sx[-1] - sx[0] >= 32.1 + 1.0 and sy[-1] - sy[0] >= 1.5, f"ribbon slot {sx[-1] - sx[0]:.1f} x {sy[-1] - sy[0]:.1f} mm passes the panel tail (32.1 mm at its ears)")
j2x = (court("J102")[0] + court("J102")[2]) / 2
ok(abs((sx[0] + sx[-1]) / 2 - j2x) < 0.5, "slot and J102 share the same centre line")
# panel datasheet 6.1, front view: tail 44.91 to 75.41 mm from the panel's left edge, PIN60 left, PIN1 right; panel at box x 0.5, box seen from the back.
# The folds are all parallel to the pin row, so the order along x never changes.
panel_x = lambda k: 0.5 + 228.9 - (44.91 + 15.25 + (30.5 - k) * 0.5)
off = max(abs(131 + T(fps["J102"].FindPadByNumber(str(n)).GetPosition().x) - panel_x(61 - n)) for n in range(1, 61))
ok(off < 0.2, f"J102 pad n lies on panel pin 61-n, from the panel drawing (largest offset {off:.2f} mm)")
holes = sorted((T(f.GetPosition().x), T(f.GetPosition().y)) for r, f in fps.items() if r.startswith("H"))
ok(holes == [(3.5, 3.5), (3.5, 84.5), (92.5, 32.5), (92.5, 84.5)], f"holes match the box posts {holes}")
worst = min((max(court(r)[0] - x, x - court(r)[2], 0) ** 2 + max(court(r)[1] - y, y - court(r)[3], 0) ** 2) ** 0.5 for x, y in holes for r in fps if not r.startswith(("H", "TP")))
ok(worst >= 3.0, f"M3 screw heads (6 mm) clear every part: nearest is {worst:.2f} mm from a hole centre")
tr = min(math.hypot(T(t.GetPosition().x) - x, T(t.GetPosition().y) - y) for t in b.GetTracks() for x, y in holes if t.GetNetname().split("/")[-1] != "GND")
ok(tr >= 3.0, f"nearest live copper {tr:.2f} mm from a hole centre")
ok(all(not f.IsFlipped() for f in fps.values()), "every part on the top side")
FAN, GAP = (34, 28, 94, 88), 6.0                       # fan outline over the board, and its distance from the board (dash_thin.py)
HEIGHT = {"J1": 8, "J2": 9.9, "J6": 8, "J7": 8, "F1": 11.6, "F2": 11.6, "C1": 12.5, "C7": 7.7, "C15": 7.7, "C101": 7.7, "J10": 9, "J11": 9, "U2": 4, "U3": 4,
          "L1": 4.5, "L2": 4.5, "L101": 4.5, "L102": 4.5, "J101": 3.0, "J102": 3.0, "U101": 1.2}       # everything else on the board is 2.6 mm or lower (D_SMC, TO-252: 2.4)
under = [r for r in fps if not r.startswith(("H", "TP")) and court(r)[0] < FAN[2] and court(r)[2] > FAN[0] and court(r)[1] < FAN[3] and court(r)[3] > FAN[1]]
tall = {r: HEIGHT.get(r, 2.6) for r in under}
ok(max(tall.values()) <= GAP - 1.4, f"tallest part under the fan {max(tall.values())} mm of {GAP} mm ({max(tall, key=tall.get)}); {len(under)} parts there")
ribbon = [r for r in fps if not r.startswith(("H", "TP")) and court(r)[0] < 54 and court(r)[2] > 22.5 and court(r)[1] < 51 and court(r)[3] > 36.5]
ok(all(HEIGHT.get(r, 0.9) <= 1.3 for r in ribbon if r != "J102"), f"only parts of 1.3 mm or less under the ribbon: {sorted(ribbon)}")
# KK plugs, Molex 26950000-SD: 12.7 long, 8.18 / 10.72 wide for 3 / 4 circuits, seated on the header body 6.23 mm from the holes (SDA-7478)
row = []
for r, n in (("J6", 3), ("J7", 4), ("J1", 4)):
    p, w = fps[r].GetPosition(), 0.56 + 2.54 * n
    row.append((r, T(p.x) + (n - 1) * 1.27 - w / 2, T(p.x) + (n - 1) * 1.27 + w / 2))
    ok(T(p.y) - 6.23 - 12.7 + 6.05 >= 6, f"{r}: {T(p.y) - 6.23 - 12.7 + 6.05:.1f} mm behind the plug for the wires")
row = [("J2", 0, 42.24)] + row + [("F1", 73.9, 0)]
for a, c in zip(row, row[1:]):
    ok(c[1] - a[2] >= 0.3, f"plug gap {a[0]} to {c[0]}: {c[1] - a[2]:.2f} mm")
print(f"\n{len(fails)} FAIL")
sys.exit(1 if fails else 0)

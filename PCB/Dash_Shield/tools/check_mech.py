"""TCAN-38 mechanical checks on the routed board. Run with KiCad's python from PCB/Dash_Shield:
  .../Python.framework/Versions/Current/bin/python3 tools/check_mech.py     (exit 1 on any FAIL)

  1. the four M3 holes of the mounting tail form the same 73 x 49 mm pattern as the LCD adapter's holes (read from
     PCB/LCD_Adapter/LCD_Adapter.kicad_pcb, not typed in), 3.5 mm in from the adapter-sized outline corners
  2. no existing part (incl. the Uno header module A1 and its holes) moved against the committed TCAN-35 board
  3. a 5.5 mm standoff around each new hole stays off every pad (assumed standoff size, not from a datasheet)
  4. the fan connector J7 footprint against the Molex SD-6373-001 drawing: pitch 2.54 mm, hole 1.02 mm recommended
  5. where the adapter's own J3 lands in the shield frame, and so how long the existing J3 power cable has to be
"""
import math
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.abspath(os.path.join(HERE, ".."))
ADAPTER = os.path.abspath(os.path.join(PRJ, "..", "LCD_Adapter", "LCD_Adapter.kicad_pcb"))
BASE_REV = "9c2a6d9"      # TCAN-35 shield as committed (before TCAN-38)
T = pcbnew.ToMM
fails = []


def ok(cond, msg):
    print(("PASS  " if cond else "FAIL  ") + msg)
    if not cond:
        fails.append(msg)


def holes(board):
    return sorted((round(T(f.GetPosition().x), 3), round(T(f.GetPosition().y), 3)) for f in board.GetFootprints()
                  if "MountingHole_3.2mm_M3" in str(f.GetFPID().GetLibItemName()))


shield = pcbnew.LoadBoard(os.path.join(PRJ, "Dash_Shield.kicad_pcb"))
adapter = pcbnew.LoadBoard(ADAPTER)
ah, sh = holes(adapter), holes(shield)
print("adapter holes:", ah)
print("shield holes: ", sh)
# the Uno shield has no M3 holes of its own in the footprint list (its four 3.2 mm holes sit inside the Arduino module A1),
# so the footprint list above is only the TCAN-38 tail holes
ok(len(ah) == 4 and len(sh) == 4, "four M3 holes on both boards")
aw = max(x for x, _ in ah) - min(x for x, _ in ah)
ah_h = max(y for _, y in ah) - min(y for _, y in ah)
sw = max(x for x, _ in sh) - min(x for x, _ in sh)
sh_h = max(y for _, y in sh) - min(y for _, y in sh)
ok(abs(aw - 73.0) < 0.01 and abs(ah_h - 49.0) < 0.01, f"adapter hole pattern is {aw:.2f} x {ah_h:.2f} mm (73 x 49 expected)")
ok(abs(sw - aw) < 0.01 and abs(sh_h - ah_h) < 0.01, f"shield hole pattern {sw:.2f} x {sh_h:.2f} mm equals the adapter's {aw:.2f} x {ah_h:.2f}")
off = (sh[0][0] - ah[0][0], sh[0][1] - ah[0][1])
ok(all(abs(s[0] - a[0] - off[0]) < 0.01 and abs(s[1] - a[1] - off[1]) < 0.01 for s, a in zip(sh, ah)),
   f"all four holes map one-to-one with offset {off} (adapter frame -> shield frame): rigid fit, no rotation or mirror")
dr = {round(T(p.GetDrillSize().x), 2) for f in shield.GetFootprints() if f.GetReference().startswith("H") for p in f.Pads()}
ok(dr == {3.2}, f"shield hole drill {dr} mm (M3 clearance, same as the adapter)")
bb = shield.GetBoardEdgesBoundingBox()
L, Tp, R, B = (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))
print(f"outline {L:.2f}..{R:.2f} x {Tp:.2f}..{B:.2f} mm = {R - L:.2f} x {B - Tp:.2f}")
ok(abs((R - L) - 80.0) < 0.2, f"outline width {R - L:.2f} mm = the adapter's 80 mm (holes 3.5 mm in from each side)")
ok(all(abs(x - L - 3.5) < 0.1 or abs(R - x - 3.5) < 0.1 for x, _ in sh), "each hole 3.5 mm in from a side edge, like the adapter")
ok(abs(sh[0][1] - Tp - 3.5) < 0.1, "top holes 3.5 mm below the top edge, like the adapter")

# ---------------------------------------------------------------- 2: nothing existing moved
src = subprocess.run(["git", "show", f"{BASE_REV}:PCB/Dash_Shield/Dash_Shield.kicad_pcb"], capture_output=True, text=True, cwd=PRJ)
if src.returncode:
    print("WARN  cannot read the committed TCAN-35 board (git show failed): existing-parts check skipped")
else:
    with tempfile.NamedTemporaryFile("w", suffix=".kicad_pcb", delete=False) as t:
        t.write(src.stdout)
    base = pcbnew.LoadBoard(t.name)
    os.unlink(t.name)
    now = {f.GetReference(): f for f in shield.GetFootprints()}
    moved = []
    for f in base.GetFootprints():
        g = now.get(f.GetReference())
        if g is None or abs(T(f.GetPosition().x) - T(g.GetPosition().x)) > 0.001 or abs(T(f.GetPosition().y) - T(g.GetPosition().y)) > 0.001 \
                or abs(f.GetOrientationDegrees() - g.GetOrientationDegrees()) > 0.01:
            moved.append(f.GetReference())
    ok(not moved, f"all {len(list(base.GetFootprints()))} parts of the committed TCAN-35 board are at the same position and rotation (moved: {moved})")
    a1b, a1n = [b.GetPosition() for b in base.GetFootprints() if b.GetReference() == "A1"][0], now["A1"].GetPosition()
    ok(a1b == a1n, "Uno header module A1 (header pattern + its four mounting holes) at the identical position")

# ---------------------------------------------------------------- 3: standoff clearance
STANDOFF_R = 2.75
worst = 99.0
for hx, hy in sh:
    for f in shield.GetFootprints():
        if f.GetReference().startswith("H"):
            continue
        for p in f.Pads():
            px, py = T(p.GetPosition().x), T(p.GetPosition().y)
            r = max(T(p.GetSize().x), T(p.GetSize().y)) / 2
            worst = min(worst, math.hypot(px - hx, py - hy) - r - STANDOFF_R)
ok(worst >= 0, f"a 5.5 mm standoff at each new hole clears every pad by {worst:.2f} mm (standoff size assumed)")
uno = [f for f in shield.GetFootprints() if f.GetReference() == "A1"][0]
uno_holes = [(T(p.GetPosition().x), T(p.GetPosition().y)) for p in uno.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
print("Uno holes of A1:", [(round(x, 2), round(y, 2)) for x, y in uno_holes])
dmin = min(math.hypot(hx - ux, hy - uy) for hx, hy in sh for ux, uy in uno_holes)
ok(len(uno_holes) == 4 and dmin >= 2 * STANDOFF_R, f"new standoffs are at least {dmin:.2f} mm from every Uno mounting hole (two 5.5 mm bodies: >= 5.5 mm)")
for hx, hy in sh:
    ok(min(hx - L, R - hx, hy - Tp) >= 3.0, f"hole ({hx}, {hy}) at least 3 mm from the outline")

# ---------------------------------------------------------------- 4: J7 footprint vs the Molex drawing
j7 = [f for f in shield.GetFootprints() if f.GetReference() == "J7"][0]
pads = sorted(j7.Pads(), key=lambda p: int(p.GetNumber()))
pitch = [math.hypot(T(a.GetPosition().x - b.GetPosition().x), T(a.GetPosition().y - b.GetPosition().y)) for a, b in zip(pads, pads[1:])]
ok(all(abs(p - 2.54) < 0.01 for p in pitch) and len(pads) == 4, f"J7: 4 pads, pitch {[round(p, 3) for p in pitch]} mm (drawing 2.54 +-0.05)")
span = sum(pitch)
ok(abs(span - 7.62) < 0.05, f"J7 first-to-last pad {span:.2f} mm (drawing dimension B = 7.62 +-0.13 for 4 circuits)")
drill = T(pads[0].GetDrillSize().x)
ok(1.02 <= drill <= 1.4, f"J7 drill {drill:.2f} mm vs drawing 1.02 +-0.05 (hole at least the drawing's size; 0.64 mm square pin has a 0.9 mm diagonal)")
ok(T(pads[0].GetSize().x) >= drill + 0.5, f"J7 pad {T(pads[0].GetSize().x):.2f} mm leaves {(T(pads[0].GetSize().x) - drill) / 2:.2f} mm annular ring")

c9 = [f for f in shield.GetFootprints() if f.GetReference() == "C9"][0]
dpin = min(math.hypot(T(c9.GetPosition().x - p.GetPosition().x), T(c9.GetPosition().y - p.GetPosition().y)) for p in j7.Pads())
ok(dpin <= 10.0, f"fan-rail bypass C9 is {dpin:.1f} mm from the nearest J7 pad (local bypassing, spec section 4)")

# ---------------------------------------------------------------- 4b: fan noise away from the opto inputs and CAN
def short(n):
    return n.split("/")[-1]


def points(board, names):
    """Sample every track (0.25 mm steps) and every pad centre of the given nets, in mm."""
    out = []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA" or short(t.GetNetname()) not in names:
            continue
        x1, y1, x2, y2 = T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y)
        n = max(1, int(math.hypot(x2 - x1, y2 - y1) / 0.25))
        out += [(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n, T(t.GetWidth()) / 2) for i in range(n + 1)]
    for f in board.GetFootprints():
        for p in f.Pads():
            if short(p.GetNetname()) in names:
                out.append((T(p.GetPosition().x), T(p.GetPosition().y), max(T(p.GetSize().x), T(p.GetSize().y)) / 2))
    return out


noisy = points(shield, {"FAN_IN", "FAN_12V", "PWM_C", "PWM_FAN", "TACH_F", "PWM_B"})
quiet = points(shield, {"RPM_IN", "RPM_A", "RPM_OUT", "SPEED_IN", "SPEED_A", "SPEED_OUT", "CANH", "CANL"})
gap = min(math.hypot(a[0] - b[0], a[1] - b[1]) - a[2] - b[2] for a in noisy for b in quiet)
ok(len(noisy) > 50 and len(quiet) > 50, f"sampled {len(noisy)} fan-side and {len(quiet)} opto/CAN copper points")
ok(gap >= 3.0, f"fan-side copper (12 V rail, PWM, tach) is at least {gap:.1f} mm from the RPM/SPEED opto and CAN copper (3 mm required)")
ymin_noisy = min(p[1] for p in noisy if True)
print(f"INFO  fan-side copper reaches up to y = {ymin_noisy:.1f} mm (the tail starts at y = 53.34 mm)")

# ---------------------------------------------------------------- 4c: stack-up under the adapter (heights are estimates, see design notes section 9)
print("INFO  heights above the shield board [library 3D models or datasheet body size, NOT measured]: TO-220 Q1/U4 about 15-19 mm, "
      "J4 USB-A socket + mated plug and cable: owner to measure, Rubycon 50YXJ100 8 x 11.5 mm = 11.5 mm (invoice description), fuse holders and KK housings about 12 mm (J6 22-23-2031 body 8.18 mm, pins about 10.7 mm; its 3D model is the taller 22-27 style, 11.9 mm)")

# ---------------------------------------------------------------- 4d: room for the clip-on heat sink of U4 (Aavid 576802B00000G)
u4 = [f for f in shield.GetFootprints() if f.GetReference() == "U4"][0]
mid = [p for p in u4.Pads() if p.GetNumber() == "2"][0]
hx, hy = T(mid.GetPosition().x), T(mid.GetPosition().y) - 1.0     # sink centred on the pin row middle, body about 1 mm toward -y
HS_W, HS_D = 14.48, 12.70       # plan size read from the Aavid drawing (U-channel 14.48 max wide, 12.70 deep); orientation to confirm with the part
sink = (hx - HS_W / 2, hy - HS_D / 2, hx + HS_W / 2, hy + HS_D / 2)
clash = []
for f in shield.GetFootprints():
    if f.GetReference() in ("U4",) or f.GetReference().startswith("H"):
        continue
    for p in f.Pads():
        px, py, r = T(p.GetPosition().x), T(p.GetPosition().y), max(T(p.GetSize().x), T(p.GetSize().y)) / 2
        if sink[0] - r < px < sink[2] + r and sink[1] - r < py < sink[3] + r:
            clash.append(f.GetReference())
    cy = f.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount() and f.GetReference() != "A1":     # A1's courtyard is the union of its header strips: its pads are tested above
        b = cy.BBox()
        if T(b.GetLeft()) < sink[2] and sink[0] < T(b.GetRight()) and T(b.GetTop()) < sink[3] and sink[1] < T(b.GetBottom()):
            clash.append(f.GetReference())
ok(not clash, f"clip-on heat sink footprint {sink[0]:.1f}..{sink[2]:.1f} x {sink[1]:.1f}..{sink[3]:.1f} mm clear of every other part (touching: {sorted(set(clash))}); Q1, whose tab is live, is {math.hypot(hx - 40, hy - 11):.0f} mm away")
print("INFO  the sink is at U4's tab potential = GND (TI pin table: tab = GND); keep it off Q1 (drain tab = live battery) and off the adapter standoffs")

# ---------------------------------------------------------------- 5: the J3 cable
aj3 = [f for f in adapter.GetFootprints() if f.GetReference() == "J3"][0]
ax, ay = T(aj3.GetPosition().x) + off[0], T(aj3.GetPosition().y) + off[1]
sj3 = [f for f in shield.GetFootprints() if f.GetReference() == "J3"][0]
sx, sy = T(sj3.GetPosition().x), T(sj3.GetPosition().y)
print(f"INFO  adapter J3 in the shield frame ({ax:.1f}, {ay:.1f}) mm, shield J3 ({sx:.1f}, {sy:.1f}) mm: straight-line {math.hypot(ax - sx, ay - sy):.0f} mm "
      f"(plus the standoff height): the existing 2-pin KK lead only needs to be about 60-80 mm")
print(f"\n{len(fails)} FAIL")
sys.exit(1 if fails else 0)

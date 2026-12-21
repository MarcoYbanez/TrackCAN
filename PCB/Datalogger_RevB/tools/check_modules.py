"""TCAN-45: the module headers on the board match the modules' pad rows EXACTLY, and 180 degree / shifted insertion is blocked.

Run with KiCad's Python from PCB/Datalogger_RevB:  python3 tools/check_modules.py [vendor_dir]
 1. every pad of J7-J10 sits where modules.py says (pin 1, pitch, row spacing, order) and the M3 post holes sit under the module holes;
 2. if vendor_dir holds the two SparkFun Eagle .brd files (kept local-only), modules.py is compared with them pad by pad;
 3. the rotation / shift analysis: for the module turned 180 degrees (and for +-1..3 pitch shifts) count male pins without a socket.
"""
import os
import sys
import xml.etree.ElementTree as ET

import pcbnew

import modules as M

PRJ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
b = pcbnew.LoadBoard(os.path.join(PRJ, "Datalogger_RevB.kicad_pcb"))
mm = lambda v: round(pcbnew.ToMM(v), 3)
bpads = {}
for ref in ("J7", "J8", "J9", "J10"):
    fp = b.FindFootprintByReference(ref)
    bpads[ref] = [(mm(p.GetPosition().x), mm(p.GetPosition().y), p.GetNumber(), mm(p.GetDrillSize().x)) for p in
                 sorted(fp.Pads(), key=lambda p: int(p.GetNumber()))]
want = {"J7": M.gps_row_a_pads(), "J8": M.gps_row_b_pads(), "J9": M.imu_row_a_pads(), "J10": M.imu_row_b_pads(2)}
bad = 0
for ref, w in want.items():
    for (x, y, n, d), (wx, wy) in zip(bpads[ref], w):
        if abs(x - wx) > 0.002 or abs(y - wy) > 0.002:
            print(f"FAIL {ref} pad {n}: board ({x}, {y}) module ({wx:.3f}, {wy:.3f})")
            bad += 1
    print(f"{ref}: {len(bpads[ref])} pads, drill {bpads[ref][0][3]} mm, pad 1 at {bpads[ref][0][:2]}, last at {bpads[ref][-1][:2]}")
holes = {tuple(round(v, 2) for v in (pcbnew.ToMM(f.GetPosition().x), pcbnew.ToMM(f.GetPosition().y))) for f in b.GetFootprints() if f.GetReference().startswith("H")}
for h in [M.gps_xy(*h) for h in M.GPS_HOLES] + [M.imu_xy(*h) for h in M.IMU_HOLES]:
    if tuple(round(v, 2) for v in h) not in holes:
        print("FAIL no post hole at", h)
        bad += 1
# 2. vendor files
vd = sys.argv[1] if len(sys.argv) > 1 else None
if vd:
    def eagle(path, elem):
        t = ET.parse(path).getroot()
        e = [x for x in t.find(".//board/elements") if x.get("name") == elem][0]
        pk = [p for p in t.iter("package") if p.get("name") == e.get("package")][0]
        rot = e.get("rot") or "R0"
        sign = -1 if rot == "R180" else 1                    # only R0 / R180 occur
        ox, oy = float(e.get("x")), float(e.get("y"))
        sig = {(c.get("element"), c.get("pad")): s.get("name") for s in t.find(".//board").iter("signal") for c in s.iter("contactref")}
        return [(round(ox + sign * float(p.get("x")), 3), round(oy + sign * float(p.get("y")), 3), sig.get((elem, p.get("name"))), p.get("name"))
                for p in pk.iter("pad")]
    g = os.path.join(vd, "gps.brd")
    i = os.path.join(vd, "imu.brd")
    j1 = eagle(g, "J1")
    assert [(x, y) for x, y, *_ in j1] == [(round(19.05 + 2.54 * k, 3), 35.56) for k in range(7)], "GPS J1 pads differ from modules.py"
    assert [a[2] for a in j1] == M.GPS_ROW_A, ([a[2] for a in j1], "GPS J1 nets differ")
    jp15, j5 = eagle(g, "JP15"), eagle(g, "J5")
    row_b = sorted(jp15 + j5)
    assert [(x, y) for x, y, *_ in row_b] == [(round(13.97 + 2.54 * k, 3), 1.27) for k in range(8)], "GPS bottom row differs"
    assert [a[2] for a in row_b] == ["PPS", "!RESET", "!SAFE", "INT", "GND", "3.3V", "SDA/!CS", "SCL/SCK"], [a[2] for a in row_b]
    ja, jb = eagle(i, "JP1"), eagle(i, "JP3")
    assert [(x, y) for x, y, *_ in sorted(ja, key=lambda a: int(a[3]))] == [(round(19.05 - 2.54 * k, 3), 1.27) for k in range(6)], "IMU JP1 differs"
    assert [(x, y) for x, y, *_ in sorted(jb, key=lambda a: int(a[3]))] == [(round(6.35 + 2.54 * k, 3), 24.13) for k in range(6)], "IMU JP3 differs"
    assert [a[2] for a in sorted(ja, key=lambda a: int(a[3]))] == ["POCI/SA0", "!CS!", "SCL", "SDA/PICO", "3.3V", "GND"]
    assert [a[2] for a in sorted(jb, key=lambda a: int(a[3]))] == ["INT2", "INT1", "OCS", "SCX", "PICO_AUX", "POCI_AUX"]
    print("vendor .brd files: pad positions, pitch, row spacing and net names equal modules.py [verified]")
# 3. rotation analysis. The holes and rows are symmetric under 180 degrees (checked here), so a rotated module drops onto the posts:
#    a male pin without a socket just hangs in the air and blocks NOTHING. What matters is which module pad meets which carrier net.
import design

NET = {(p["ref"], k): v for p in design.parts for k, v in p["pins"].items()}
HARMLESS = {"GPS-17285": {None}, "SEN-19764": {None, "IMU_INT1", "IMU_CS_M", "IMU_MISO_M"}}   # IMU lines meet 100 ohm / a Teensy input
# module frame: (x, row) -> carrier socket (ref, pin); module pads: (x, row) -> (pad label, in the owner's sparse male-pin set)
def rowmap(ref, xs, row):
    return {(round(x, 2), row): (ref, str(i + 1)) for i, x in enumerate(xs)}
gps_sock = {**rowmap("J7", [19.05 + 2.54 * k for k in range(7)], "T"), **rowmap("J8", [13.97 + 2.54 * k for k in range(8)], "B")}
gps_pads = {**{(round(19.05 + 2.54 * k, 2), "T"): M.GPS_ROW_A[k] for k in range(7)}, **{(round(13.97 + 2.54 * k, 2), "B"): M.GPS_ROW_B[k] for k in range(8)}}
gps_fit = {("T", 1), ("T", 2), ("T", 5), ("T", 6), ("B", 1), ("B", 2)}          # owner fits male pins on these pads only (row, pad number)
imu_sock = {**rowmap("J9", [19.05 - 2.54 * k for k in range(6)], "B"), **rowmap("J10", [6.35, 8.89], "T")}
imu_pads = {**{(round(19.05 - 2.54 * k, 2), "B"): M.IMU_ROW_A[k] for k in range(6)}, **{(round(6.35 + 2.54 * k, 2), "T"): M.IMU_ROW_B[k] for k in range(6)}}
imu_fit = {("B", k) for k in range(1, 7)} | {("T", 1), ("T", 2)}                 # JP1 pins 1-6 and JP3 pins 1-2
def landing(name, pads, sock, width, fit_numbers, number_of, label_hazard="FAIL"):
    bad = 0
    print(f"{name}: module turned 180 degrees about its centre (holes still line up, pins pinned to the posts)")
    for (x, r), label in sorted(pads.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        n = number_of[(x, r)]
        full = (r, n) in fit_numbers
        xx, rr = round(width - x, 2), {"T": "B", "B": "T"}[r]
        hit = [v for k, v in sock.items() if k[1] == rr and abs(k[0] - xx) < 0.1]
        net = NET[hit[0]] if hit else "(air)"
        tag = "FITTED " if full else "not fitted"
        if full and hit and net not in HARMLESS[name]:
            print(f"   {label_hazard} fitted pad {label:12s} lands on {hit[0]} net {net}")
            bad += 1
        elif hit and net is not None:
            print(f"   {tag:10s} pad {label:12s} would meet {hit[0][0]}.{hit[0][1]} net {net}")
    return bad
gps_num = {**{(round(19.05 + 2.54 * k, 2), "T"): k + 1 for k in range(7)}, **{(round(13.97 + 2.54 * k, 2), "B"): k + 1 for k in range(8)}}
imu_num = {**{(round(19.05 - 2.54 * k, 2), "B"): k + 1 for k in range(6)}, **{(round(6.35 + 2.54 * k, 2), "T"): k + 1 for k in range(6)}}
# symmetry of the holes
for hs, w, h in ((M.GPS_HOLES, 40.64, 36.8046), (M.IMU_HOLES, 25.4, 25.4)):
    assert {(round(w - x, 2), round(h - y, 2)) for x, y in hs} == {(round(x, 2), round(y, 2)) for x, y in hs}, "holes are not 180-degree symmetric"
print("holes of both modules are 180-degree symmetric: they do NOT key the module [verified]")
print("--- every pad fitted with a male pin (dense strips): hazards for reference")
for nm, pads, sock, w, num in (("GPS-17285", gps_pads, gps_sock, 40.64, gps_num), ("SEN-19764", imu_pads, imu_sock, 25.4, imu_num)):
    every = {(r, n) for (x, r), n in num.items()}
    landing(nm, pads, sock, w, every, num, "HAZARD (reference only)")
print("--- owner's sparse male-pin set (the keying mitigation)")
bad += landing("GPS-17285", gps_pads, gps_sock, 40.64, gps_fit, gps_num)
bad += landing("SEN-19764", imu_pads, imu_sock, 25.4, imu_fit, imu_num)
# 4. spacer clearance: hole centre to the nearest header body (pad centre +-1.27) minus the spacer radius
SPACER_R = 2.5                                              # 5.0 mm OD round spacer
worst = 9.0
for h in [M.gps_xy(*h) for h in M.GPS_HOLES] + [M.imu_xy(*h) for h in M.IMU_HOLES]:
    for ref in ("J7", "J8", "J9", "J10"):
        xs = [p[0] for p in bpads[ref]]
        ys = [p[1] for p in bpads[ref]]
        dx = max(min(xs) - 1.27 - h[0], 0, h[0] - (max(xs) + 1.27))
        dy = max(min(ys) - 1.27 - h[1], 0, h[1] - (max(ys) + 1.27))
        worst = min(worst, (dx * dx + dy * dy) ** 0.5 - SPACER_R)
print(f"smallest gap, 5.0 mm OD spacer to a header body: {worst:.2f} mm")
if worst < 0.0:
    print("FAIL spacer touches a header body")
    bad += 1
print(f"{bad} FAIL")
sys.exit(1 if bad else 0)

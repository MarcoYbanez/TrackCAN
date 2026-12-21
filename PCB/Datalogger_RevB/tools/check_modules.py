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
pads = {}
for ref in ("J7", "J8", "J9", "J10"):
    fp = b.FindFootprintByReference(ref)
    pads[ref] = [(mm(p.GetPosition().x), mm(p.GetPosition().y), p.GetNumber(), mm(p.GetDrillSize().x)) for p in
                 sorted(fp.Pads(), key=lambda p: int(p.GetNumber()))]
want = {"J7": M.gps_row_a_pads(), "J8": M.gps_row_b_pads(), "J9": M.imu_row_a_pads(), "J10": M.imu_row_b_pads(2)}
bad = 0
for ref, w in want.items():
    for (x, y, n, d), (wx, wy) in zip(pads[ref], w):
        if abs(x - wx) > 0.002 or abs(y - wy) > 0.002:
            print(f"FAIL {ref} pad {n}: board ({x}, {y}) module ({wx:.3f}, {wy:.3f})")
            bad += 1
    print(f"{ref}: {len(pads[ref])} pads, drill {pads[ref][0][3]} mm, pad 1 at {pads[ref][0][:2]}, last at {pads[ref][-1][:2]}")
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
# 3. insertion analysis, in module coordinates (x only; rows keyed by their y)
def sockets(rows):                                              # set of (x, row) the carrier offers
    return {(round(x, 2), r) for r, xs in rows.items() for x in xs}
gps_sock = sockets({"A": [GPS for GPS in [19.05 + 2.54 * k for k in range(7)]], "B": [13.97 + 2.54 * k for k in range(8)]})
gps_pins = {"A": [19.05 + 2.54 * k for k in range(7)], "B": [13.97 + 2.54 * k for k in range(8)]}
imu_sock = sockets({"A": [19.05 - 2.54 * k for k in range(6)], "B": [6.35, 8.89]})
imu_pins = {"A": [19.05 - 2.54 * k for k in range(6)], "B": [6.35, 8.89]}   # the owner fits male pins at JP3 pads 1-2 only

def blocked(pins, sock, width, shift, rot):
    n = 0
    for r, xs in pins.items():
        for x in xs:
            xx, rr = (width - x, {"A": "B", "B": "A"}[r]) if rot else (x, r)
            if (round(xx + shift, 2), rr) not in sock:
                n += 1
    return n
for name, pins, sock, width in (("GPS-17285", gps_pins, gps_sock, 40.64), ("SEN-19764", imu_pins, imu_sock, 25.4)):
    ok = [s for s in range(-8, 9) if blocked(pins, sock, width, s * 2.54, False) == 0]
    print(f"{name}: correct orientation seats at shifts {ok} pitches (0 = nominal)")
    # a rotated module can slide along x by any whole pitch (centre of rotation is free)
    best = min(blocked(pins, sock, width, s * 2.54 + c, True) for s in range(-12, 13) for c in (0.0, 0.0))
    print(f"{name}: rotated 180 degrees: at least {best} male pin(s) have no socket for every x shift")
    if best == 0 or ok != [0]:
        print("FAIL keying")
        bad += 1
print(f"{bad} FAIL")
sys.exit(1 if bad else 0)

"""Post-route audit beyond DRC: LVDS pair lengths/skew/vias, minimum width on power nets, RGB bus lengths.

Run with KiCad's bundled Python from PCB/Dash_Combo:  .../python3 tools/audit_pcb.py  -> reports/audit.txt
"""
import collections
import os

import pcbnew

b = pcbnew.LoadBoard("Dash_Combo.kicad_pcb")
T = pcbnew.ToMM
length = collections.Counter()
vias = collections.Counter()
minw = {}
layers = collections.defaultdict(set)
for t in b.GetTracks():
    n = t.GetNetname().split("/")[-1]
    if t.GetClass() == "PCB_VIA":
        vias[n] += 1
    else:
        length[n] += T(t.GetLength())
        minw[n] = min(minw.get(n, 99), T(t.GetWidth()))
        layers[n].add(t.GetLayerName())

out = []
bad = 0
out.append("LVDS pairs (U101 -> J102): length P / N, skew, vias P/N, layers")
for pair in ("Y0", "Y1", "Y2", "Y3", "CLK"):
    p, nn = f"LVDS_{pair}_P", f"LVDS_{pair}_N"
    skew = abs(length[p] - length[nn])
    out.append(f"  {pair:4} {length[p]:6.2f} / {length[nn]:6.2f} mm  skew {skew:5.2f} mm ({skew * 6.7:4.0f} ps)  "
               f"vias {vias[p]}/{vias[nn]}  {sorted(layers[p] | layers[nn])}")
out.append("  Bit time at 40.5 MHz x 7 = 3.53 ns; FR-4 ~6.7 ps/mm, so 1 mm skew = 0.2 % of a bit.")
out.append("")
out.append("Power nets: minimum routed width (mm), total length (mm), vias")
need = {"VBAT_RAW": 0.8, "VIN_F": 0.8, "LCD_12V": 0.8, "+12V": 0.5, "VIN_7V3": 0.5, "VIN_PROT": 0.5, "FAN_IN": 0.4, "FAN_12V": 0.4, "DB_SW": 0.4,
        "FB_SW": 0.4, "VIN_BL": 0.4, "BL_SW": 0.4, "VBOOST": 0.4, "BUCK_SW": 0.4, "3V3_BUCK": 0.4, "LCD_VDD": 0.3, "DISCO_3V3": 0.25,
        "LVDS_Y0_P": 0.3, "LVDS_CLK_P": 0.3, "LED_K1": 0.3, "LED_K2": 0.3, "LED_K3": 0.3, "LED_K4": 0.3}
assert set(need) <= {n.split("/")[-1] for n in map(str, b.GetNetsByName().keys())}, "net renamed: update this list"
for n, w in need.items():
    mw = minw.get(n)
    flag = "" if mw is None or mw >= w - 1e-6 else "   (necked down)"
    out.append(f"  {n:10} min {mw if mw is not None else '-':>5}  (class {w})  len {length[n]:6.1f}  vias {vias[n]}{flag}")
out.append("")
rgb = [f"LCD_{c}{i}" for c in "RGB" for i in range(8)] + ["LCD_HSYNC", "LCD_VSYNC", "LCD_DE", "LCD_CLK"]
ls = [(length[n], n) for n in rgb]
out.append(f"RGB bus J101 -> U101: shortest {min(ls)[1]} {min(ls)[0]:.1f} mm, longest {max(ls)[1]} {max(ls)[0]:.1f} mm, "
           f"spread {max(ls)[0] - min(ls)[0]:.1f} mm (= {(max(ls)[0] - min(ls)[0]) * 6.7:.0f} ps; setup margin ~11.8 ns)")
out.append(f"Vias total: {sum(vias.values())}")
out.append("")
out.append("Supply layout: distance between the pads that carry switched current or feedback (mm), limit")
for u, vin, sw, fb, boot, cin, d, l, cb, rb in (("U4", 2, 8, 5, 1, "C11", "D8", "L2", "C12", "R13"), ("U1", 2, 8, 5, 1, "C3", "D1", "L1", "C4", "R5"), ("U103", 5, 6, 3, 1, "C103", "D103", "L102", "C104", "R103")):
    at = lambda r, p: b.FindFootprintByReference(r).FindPadByNumber(str(p)).GetPosition()
    for what, a, c, lim in (("input cap", (u, vin), (cin, 1), 3), ("diode", (u, sw), (d, 1), 4), ("coil", (u, sw), (l, 1), 7), ("boot cap", (u, boot), (cb, 1), 4), ("feedback", (u, fb), (rb, 1), 3)):
        q = at(*a) - at(*c)
        dist = (T(q.x) ** 2 + T(q.y) ** 2) ** 0.5
        assert dist <= lim, f"{u} {what} {dist:.1f} mm away (limit {lim})"
        out.append(f"  {u:5} {what:10} {dist:4.1f}  ({lim})")
for what, p1, p2, lim in (("diode", ("U102", 18), ("D104", 2), 5), ("coil", ("U102", 18), ("L101", 2), 7), ("output cap", ("D104", 1), ("C130", 1), 5), ("input cap", ("U102", 20), ("C125", 1), 4)):
    q = b.FindFootprintByReference(p1[0]).FindPadByNumber(str(p1[1])).GetPosition() - b.FindFootprintByReference(p2[0]).FindPadByNumber(str(p2[1])).GetPosition()
    dist = (T(q.x) ** 2 + T(q.y) ** 2) ** 0.5
    bad += dist > lim
    out.append(f"  U102  {what:10} {dist:4.1f}  ({lim}){'   FAIL' if dist > lim else ''}")
for n in ("DB_SW", "FB_SW", "BUCK_SW", "BL_SW"):
    bad += vias[n] > 0
    out.append(f"  {n:8} {length[n]:5.1f} mm of track, {vias[n]} vias{'   FAIL: no vias on a switching node' if vias[n] else ''}")
out.append("")
out.append("Track current, IPC-2221, 20 C rise, outer copper 35 um, inner 15 um: worst segment of each net (A)")
AMPS = {"VBAT_RAW": 1.6, "VIN_F": 0.75, "+12V": 0.75, "LCD_12V": 0.92, "VIN_PROT": 0.92, "VIN_BL": 0.8, "VIN_7V3": 0.5, "FAN_IN": 0.12, "FAN_12V": 0.12, "DB_SW": 0.65, "FB_SW": 0.65,
        "BUCK_SW": 0.6, "BL_SW": 1.5, "VBOOST": 0.4, "3V3_BUCK": 0.4, "LCD_VDD": 0.3, "LED_K1": 0.1, "LED_K2": 0.1, "LED_K3": 0.1, "LED_K4": 0.1}
for n, amps in AMPS.items():
    worst = min((((0.024 if t.GetLayer() == pcbnew.In2_Cu else 0.048) * 20 ** 0.44 * (T(t.GetWidth()) * (0.015 if t.GetLayer() == pcbnew.In2_Cu else 0.035) * 1550) ** 0.725,
                  t.GetLayerName(), T(t.GetWidth())) for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname().split("/")[-1] == n), default=(0, "none", 0))
    bad += worst[0] < amps
    out.append(f"  {n:9} needs {amps:4.2f}, carries {worst[0]:4.2f} ({worst[2]:.2f} mm on {worst[1]}){'   FAIL' if worst[0] < amps else ''}")
os.makedirs("reports", exist_ok=True)
open("reports/audit.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
raise SystemExit(1 if bad else 0)

"""Post-route audit beyond DRC: LVDS pair lengths/skew/vias, minimum width on power nets, RGB bus lengths.

Run with KiCad's bundled Python from PCB/LCD_Adapter:  .../python3 tools/audit_pcb.py  -> reports/audit.txt
"""
import collections
import os

import pcbnew

b = pcbnew.LoadBoard("LCD_Adapter.kicad_pcb")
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
out.append("LVDS pairs (U1 -> J2): length P / N, skew, vias P/N, layers")
for pair in ("Y0", "Y1", "Y2", "Y3", "CLK"):
    p, nn = f"LVDS_{pair}_P", f"LVDS_{pair}_N"
    skew = abs(length[p] - length[nn])
    out.append(f"  {pair:4} {length[p]:6.2f} / {length[nn]:6.2f} mm  skew {skew:5.2f} mm ({skew * 6.7:4.0f} ps)  "
               f"vias {vias[p]}/{vias[nn]}  {sorted(layers[p] | layers[nn])}")
out.append("  Bit time at 40.5 MHz x 7 = 3.53 ns; FR-4 ~6.7 ps/mm, so 1 mm skew = 0.2 % of a bit.")
out.append("")
out.append("Power nets: minimum routed width (mm), total length (mm), vias")
need = {"VIN_12V": 0.8, "VIN_PROT": 0.5, "VIN_BL": 0.4, "BL_SW": 0.4, "VBOOST": 0.4, "BUCK_SW": 0.4, "3V3_BUCK": 0.4,
        "LCD_VDD": 0.3, "DISCO_3V3": 0.25, "LVDS_Y0_P": 0.3, "LVDS_CLK_P": 0.3, "LED_K1": 0.3, "LED_K2": 0.3, "LED_K3": 0.3, "LED_K4": 0.3}
for n, w in need.items():
    mw = minw.get(n)
    flag = "" if mw is None or mw >= w - 1e-6 else "   <-- below class width"
    out.append(f"  {n:10} min {mw if mw is not None else '-':>5}  (class {w})  len {length[n]:6.1f}  vias {vias[n]}{flag}")
out.append("")
rgb = [f"LCD_{c}{i}" for c in "RGB" for i in range(8)] + ["LCD_HSYNC", "LCD_VSYNC", "LCD_DE", "LCD_CLK"]
ls = [(length[n], n) for n in rgb]
out.append(f"RGB bus J1 -> U1: shortest {min(ls)[1]} {min(ls)[0]:.1f} mm, longest {max(ls)[1]} {max(ls)[0]:.1f} mm, "
           f"spread {max(ls)[0] - min(ls)[0]:.1f} mm (= {(max(ls)[0] - min(ls)[0]) * 6.7:.0f} ps; setup margin ~11.8 ns)")
out.append(f"Vias total: {sum(vias.values())}")
os.makedirs("reports", exist_ok=True)
open("reports/audit.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))

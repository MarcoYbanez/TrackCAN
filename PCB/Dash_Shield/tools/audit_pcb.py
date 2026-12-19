"""Post-route audit beyond DRC: width and length of every net, and the current each power net must carry.
Run with KiCad's bundled Python from PCB/Dash_Shield:  .../python3 tools/audit_pcb.py  -> reports/audit.txt
IPC-2221 external layer, 1 oz (35 um), 10 C rise: I = 0.048 * dT^0.44 * A^0.725 (A in mil^2).
"""
import collections
import os

import pcbnew

b = pcbnew.LoadBoard("Dash_Shield.kicad_pcb")
T = pcbnew.ToMM
length, minw, vias = collections.Counter(), {}, collections.Counter()
for t in b.GetTracks():
    n = t.GetNetname().split("/")[-1]
    if t.GetClass() == "PCB_VIA":
        vias[n] += 1
    else:
        length[n] += T(t.GetLength())
        minw[n] = min(minw.get(n, 99), T(t.GetWidth()))


def amps(width_mm):
    area = (width_mm / 0.0254) * 1.378          # mil^2 for 35 um copper
    return 0.048 * (10 ** 0.44) * area ** 0.725


need = {"VBAT_RAW": 1.2, "VIN_F": 0.3, "+12V": 0.3, "+5V": 0.6, "LCD_12V": 1.0, "GND": 1.2, "+3V3": 0.05,
        "CANH": 0.05, "CANL": 0.05, "RPM_IN": 0.01, "RPM_OUT": 0.01,
        "FAN_IN": 0.12, "FAN_12V": 0.1, "PWM_FAN": 0.002, "TACH_F": 0.001}
out = ["net            min width  IPC-2221 capacity  need     length   vias"]
for n, i in need.items():
    w = minw.get(n)
    cap = amps(w) if w else None
    flag = "" if w is None or cap >= i else "   <-- below need"
    out.append(f"{n:14} {w if w else '-':>8} mm   {cap:6.2f} A         {i:5.2f} A  {length[n]:6.1f} mm  {vias[n]:3d}{flag}" if w else f"{n:14} (no track: plane/pour or direct pad)")
out.append("")
out.append("F1 1 A T (Discovery via OKI 5 V: <= 0.5 A at 5 V -> about 0.25 A at 12 V). F2 2 A T (LCD adapter: 0.69 A at 12 V, 0.92 A at 9 V). VBAT_RAW carries both.")
os.makedirs("reports", exist_ok=True)
open("reports/audit.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))

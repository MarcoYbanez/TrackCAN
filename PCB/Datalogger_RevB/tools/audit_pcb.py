"""Post-route audit beyond DRC: width and length of every net, and the current each power net must carry.
Run with KiCad's bundled Python from PCB/Datalogger_RevB:  .../python3 tools/audit_pcb.py  -> reports/audit.txt
IPC-2221 external layer, 1 oz (35 um), 10 C rise: I = 0.048 * dT^0.44 * A^0.725 (A in mil^2).
"""
import collections
import os

import pcbnew

b = pcbnew.LoadBoard("Datalogger_RevB.kicad_pcb")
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


need = {"VBAT_RAW": 0.5, "VIN_F": 0.5, "+12V": 0.5, "VREG5": 0.5, "+5V": 0.5, "+3V3": 0.15, "GND": 0.5,
        "CANH": 0.05, "CANL": 0.05, "LAMP1": 0.01, "OPT1": 0.01, "AIN1": 0.01}
out = ["net            min width  IPC-2221 capacity  need     length   vias"]
for n, i in need.items():
    w = minw.get(n)
    cap = amps(w) if w else None
    flag = "" if w is None or cap >= i else "   <-- below need"
    out.append(f"{n:14} {w if w else '-':>8} mm   {cap:6.2f} A         {i:5.2f} A  {length[n]:6.1f} mm  {vias[n]:3d}{flag}" if w else f"{n:14} (no track: plane/pour or direct pad)")
out.append("")
out.append("Fuse F1 1 A slow-blow. Supply estimate 0.1-0.3 A at 12 V: Teensy 4.1 ~100 mA at 5 V (PJRC), SD writes, MCP3208/MCP2562 a few mA, 12 lamp LEDs <= 48 mA from +12V. TCAN-45 adds on +5V (behind D1) the GNSS about 125 mA [derived, module current not published] and on +3V3 the IMU about 3 mA; not in the 12 V estimate above.")
os.makedirs("reports", exist_ok=True)
open("reports/audit.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))

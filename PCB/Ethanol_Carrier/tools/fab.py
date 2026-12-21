"""Manufacturing and hand-build outputs. Run from PCB/Ethanol_Carrier after a clean DRC:  python3 tools/fab.py

  fab/Ethanol_Carrier_gerbers.zip   2-layer Gerbers + Excellon drill (bare board, JLCPCB "PCB only": no assembly, no BOM/CPL)
  fab/Ethanol_Carrier_BOM.csv       every part: reference, value, footprint, MPN, owned/buy, DNP, note (for the hand build)
  fab/to_buy.csv                    only what still has to be bought, grouped, with quantities
"""
import csv
import os
import shutil
import subprocess
import zipfile

import design

K = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FAB = "fab"


def run(*args):
    r = subprocess.run([K, *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)


def refkey(r):
    head = r.rstrip("0123456789")
    return (head, int(r[len(head):] or 0))


def gerbers():
    tmp = os.path.join(FAB, "gerbers")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    run("pcb", "export", "gerbers", "--layers", "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts",
        "--subtract-soldermask", "--no-x2", "-o", tmp + "/", "Ethanol_Carrier.kicad_pcb")
    run("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
        "-o", tmp + "/", "Ethanol_Carrier.kicad_pcb")
    z = os.path.join(FAB, "Ethanol_Carrier_gerbers.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for fn in sorted(os.listdir(tmp)):
            f.write(os.path.join(tmp, fn), fn)
    return z, sorted(os.listdir(tmp))


EXTRAS = [   # not board parts: what you need to connect and mount it (quantities are minimums)
    (1, "Molex KK 254 housing 22-01-3047 (4-pos) [DigiKey WM2002-ND, 43996 in stock 2026-12-20]", "mates J1", "12 V + CAN pigtail"),
    (3, "Molex KK 254 housing 22-01-3037 (3-pos)", "mates J2, J3, J5", "sensor, ECU, DAC out pigtails (same family: colour-code and tag the three, see design-notes 6.3)"),
    (14, "Molex KK 254 crimp terminal 08-50-0032 [DigiKey WM2623-ND, series KK254 4809, 22-30 AWG tin, 192289 in stock 2026-12-20]", "13 for the housings + 1 spare", "all KK housings (J1 4, J2 3, J3 3, J5 3). Pairing with the 22-01-30x7 housings is [doc: DigiKey series data], check it on Molex's terminal-housing sheet. A KK crimp tool is not on any invoice"),
    (6, "M3 standoffs + screws", "4 board corners, 2 DFR0971", "mounting (module holes are 3.1 mm)"),
    (0, "Deutsch DTM/WM housings and AT60/AT62-20-0222 contacts: OWNED (invoice 125791760), do not re-buy", "", "harness side. Crimp tool for the STAMPED AT60/AT62 contacts: UNVERIFIED, open question (do not buy HDT-48-00 blindly)"),
    (1, "Wire for pigtails (22-24 AWG, automotive)", "", "J1/J2/J3/J5 pigtails"),
    (1, "R12 LINK, MUST BE FITTED: 0.8 mm tinned wire (or a 0 ohm resistor / lead offcut)", "", "R12 default. If it is forgotten the sensor (J2 pin 1) has NO 12 V: check before first power-up"),
    (0, "CONFIRM YOU OWN: Adafruit RP2040 CAN Bus Feather (product 5724)", "", "not on any invoice and not on this list"),
    (0, "CONFIRM YOU OWN: DFRobot Gravity 4-pin I2C cable (module socket is PH2.0, J4 is a 2.54 mm header; or use the cable in the DFR0971 box / dupont wires)", "", "not on any invoice; cannot verify it came with the module"),
    (0, "FIT-IF-NEEDED, only if the bench short test (to-do) shows F1 opens first: Yageo RSF3WSJT-73-100R (DigiKey 13-RSF3WSJT-73-100RCT-ND), 100 ohm 3 W, 5.00 x 15.50 mm, metal oxide, $0.33, 3246 in stock 2026-12-20", "", "R12. Do not buy before the bench test"),
]


def boms():
    ps = [p for p in design.parts if p["sym"] != "Connector:TestPoint"]
    with open(os.path.join(FAB, "Ethanol_Carrier_BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Ref", "Value", "Footprint", "MPN / what to buy", "Owned?", "Fitted?", "Note"])
        for p in sorted(ps, key=lambda p: refkey(p["ref"])):
            w.writerow([p["ref"], p["value"], p["fp"].split(":")[1], p["mpn"], {"have": "have (your DigiKey orders)", "buy": "BUY", "": "-"}[p["own"]],
                        "DNP (footprint only)" if p["dnp"] else "fit", p["note"]])
    groups = {}
    for p in ps:
        if p["own"] == "buy" and not p["dnp"] or (p["own"] == "buy" and p["ref"] == "ZD1"):
            groups.setdefault((p["mpn"] or p["value"], p["value"]), []).append(p["ref"])
    with open(os.path.join(FAB, "to_buy.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Qty", "What", "Value", "Used for", "Verified on DigiKey?"])
        for (mpn, value), refs in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
            w.writerow([len(refs), mpn, value, ", ".join(sorted(refs, key=refkey)), "No: search the MPN (DigiKey blocks automated lookups)"])
        for qty, what, value, used in EXTRAS:
            w.writerow([qty, what, value, used, "No: check against your existing stock first" if qty else "Not a purchase (owned / confirm / optional)"])
    return len(ps), len(groups)


if __name__ == "__main__":
    os.makedirs(FAB, exist_ok=True)
    z, files = gerbers()
    print(z, files)
    print("BOM parts %d, buy-list lines %d" % boms())

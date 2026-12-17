"""Manufacturing and hand-build outputs. Run from PCB/Dash_Shield after a clean DRC:  python3 tools/fab.py

  fab/Dash_Shield_gerbers.zip   2-layer Gerbers + Excellon drill (bare board, JLCPCB "PCB only": no assembly, no BOM/CPL)
  fab/Dash_Shield_BOM.csv       every part: reference, value, footprint, MPN, owned/buy, DNP, note (for the hand build)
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
        "--subtract-soldermask", "--no-x2", "-o", tmp + "/", "Dash_Shield.kicad_pcb")
    run("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
        "-o", tmp + "/", "Dash_Shield.kicad_pcb")
    z = os.path.join(FAB, "Dash_Shield_gerbers.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for fn in sorted(os.listdir(tmp)):
            f.write(os.path.join(tmp, fn), fn)
    return z, sorted(os.listdir(tmp))


EXTRAS = [   # not board parts: what you need to connect and mount it (quantities are minimums)
    (2, "Spare 1 A time-lag 5x20 fuses (e.g. Schurter 0034.3117)", "F1 spares", "keep in the car"),
    (2, "Spare 2 A time-lag 5x20 fuses (e.g. Schurter 0034.3120)", "F2 spares", "keep in the car"),
    (1, "Molex KK 254 housing 22-01-3047 (4-pos)", "mates J1", "trunk tap"),
    (1, "Molex KK 254 housing 22-01-3027 (2-pos)", "mates J3", "LCD adapter 12 V lead (both ends: the adapter's J3 is KK 2-pin too)"),
    (1, "Molex KK 254 housing 22-01-3037 (3-pos)", "mates J6", "RPM / speed lead"),
    (12, "Molex KK crimp terminals 08-50-0114 (or the ones you already use)", "9 for the housings + spares", "all KK housings"),
    (1, "Short USB-A to Micro-B cable (power)", "J4 to the Discovery's CN15", "set the Discovery's JP8 jumper to USBPWR"),
    (2, "2.54 mm jumper shunts", "JP1", "CAN termination (only at a bus end)"),
    (1, "Female 3-pin 2.54 mm jumper lead", "J5 to the Discovery's CAN connector", "check that connector's pinout first"),
    (4, "M3 standoffs + screws", "the 4 Uno mounting holes", "mounting in the enclosure"),
]


def boms():
    ps = [p for p in design.parts if p["sym"] != "Connector:TestPoint"]
    with open(os.path.join(FAB, "Dash_Shield_BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Ref", "Value", "Footprint", "MPN / what to buy", "Owned?", "Fitted?", "Note"])
        for p in sorted(ps, key=lambda p: refkey(p["ref"])):
            w.writerow([p["ref"], p["value"], p["fp"].split(":")[1], p["mpn"], {"have": "have (your DigiKey orders / v1 stock)", "buy": "BUY", "": "-"}[p["own"]],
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
            w.writerow([qty, what, value, used, "No: check against your existing stock first"])
    return len(ps), len(groups)


if __name__ == "__main__":
    os.makedirs(FAB, exist_ok=True)
    z, files = gerbers()
    print(z, files)
    print("BOM parts %d, buy-list lines %d" % boms())

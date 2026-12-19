"""Manufacturing and hand-build outputs. Run from PCB/Datalogger_RevB after a clean DRC:  python3 tools/fab.py

  fab/Datalogger_RevB_gerbers.zip   2-layer Gerbers + Excellon drill (JLCPCB PCB + assembly of D8 only)
  fab/Datalogger_RevB_BOM.csv       every part: reference, value, footprint, MPN, owned/buy, DNP, note (for the hand build)
  fab/Datalogger_RevB_JLC_BOM.csv / _JLC_CPL.csv   JLC assembly files for D8 only (LCSC C15771)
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
        "--subtract-soldermask", "--no-x2", "-o", tmp + "/", "Datalogger_RevB.kicad_pcb")
    run("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
        "-o", tmp + "/", "Datalogger_RevB.kicad_pcb")
    z = os.path.join(FAB, "Datalogger_RevB_gerbers.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for fn in sorted(os.listdir(tmp)):
            f.write(os.path.join(tmp, fn), fn)
    return z, sorted(os.listdir(tmp))


EXTRAS = [   # not board parts: what you need to connect and mount it (quantities are minimums)
    (2, "Spare 1 A time-lag 5x20 fuses (e.g. Schurter 0034.3117)", "F1 spares", "keep in the car"),
    (1, "Molex KK 254 housing 22-01-3047 (4-pos)", "mates J1", "12 V + CAN pigtail"),
    (4, "Molex KK 254 housing 22-01-3067 (6-pos)", "mates J2, J4, J5, J6", "sensor and lamp pigtails"),
    (30, "Molex KK crimp terminals 08-50-0114 (or the ones you already use)", "28 for the housings + spares", "all KK housings"),
    (13, "2.54 mm jumper shunts", "JP1 + JP2-JP13", "CAN termination and lamp HI/LO selection"),
    (2, "Sullins 1x24 female headers 2.54 mm (as v1)", "Teensy sockets", "confirm: not on invoices (Rev A buy list only); skip if you already hold them"),
    (4, "M3 standoffs + screws", "4 corner holes", "mounting in the enclosure"),
]


SPARE = {"Microchip MCP2562FD-E/P": 1}        # extra pieces on top of one per reference


VERIFIED = {"Microchip MCP2562FD-E/P": "Listing exists (digikey.com product 4842807, seen in a web search 2026-12-19); the -ND code was not read: search the MPN"}


def boms():
    ps = [p for p in design.parts if p["sym"] != "Connector:TestPoint"]
    with open(os.path.join(FAB, "Datalogger_RevB_BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Ref", "Value", "Footprint", "MPN / what to buy", "Owned?", "Fitted?", "Note"])
        for p in sorted(ps, key=lambda p: refkey(p["ref"])):
            w.writerow([p["ref"], p["value"], p["fp"].split(":")[1], p["mpn"], {"have": "have (your DigiKey orders / v1 stock)", "buy": "BUY", "jlc": "JLC assembles (LCSC C15771)", "": "-"}[p["own"]],
                        "DNP (footprint only)" if p["dnp"] else "fit", p["note"]])
    groups = {}
    for p in ps:
        if p["own"] == "buy" and not p["dnp"] or (p["own"] == "buy" and p["ref"] == "ZD1"):
            groups.setdefault((p["mpn"] or p["value"], p["value"]), []).append(p["ref"])
    with open(os.path.join(FAB, "to_buy.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Qty", "What", "Value", "Used for", "Verified on DigiKey?"])
        for (mpn, value), refs in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
            w.writerow([len(refs) + SPARE.get(mpn, 0), mpn, value, ", ".join(sorted(refs, key=refkey)), VERIFIED.get(mpn, "No: search the MPN (DigiKey blocks automated lookups)")])
        for qty, what, value, used in EXTRAS:
            w.writerow([qty, what, value, used, "No: check against your existing stock first"])
    jlc_files()
    return len(ps), len(groups)


def jlc_files():
    """JLCPCB assembly files for the SMD parts only (D8). BOM: Comment, Designator, Footprint, LCSC. CPL from kicad-cli, JLC columns (as Dash_Shield)."""
    smd = [p for p in design.parts if p["own"] == "jlc"]
    with open(os.path.join(FAB, "Datalogger_RevB_JLC_BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for p in smd:
            w.writerow([p["mpn"], p["ref"], p["fp"].split(":")[1], p["lcsc"]])
    tmp = os.path.join(FAB, "_pos.csv")
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "--smd-only", "-o", tmp, "Datalogger_RevB.kicad_pcb")
    rows = list(csv.DictReader(open(tmp)))
    os.remove(tmp)
    assert [r["Ref"] for r in rows] == [p["ref"] for p in smd], "SMD parts on the board differ from design.py"
    with open(os.path.join(FAB, "Datalogger_RevB_JLC_CPL.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in rows:
            w.writerow([r["Ref"], r["PosX"] + "mm", r["PosY"] + "mm", "Top", r["Rot"]])


if __name__ == "__main__":
    os.makedirs(FAB, exist_ok=True)
    z, files = gerbers()
    print(z, files)
    print("BOM parts %d, buy-list lines %d" % boms())

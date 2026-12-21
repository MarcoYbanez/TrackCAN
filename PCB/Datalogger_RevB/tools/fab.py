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
    (30, "Molex KK crimp terminals 08-50-0032 (DigiKey WM2623-ND, KK254 series 4809, 22-30 AWG) or the ones you already use", "28 for the housings + spares", "all KK housings",
     "Crimp pairing from DigiKey series data [doc], not Molex's sheet: confirm on the Molex sheet or with a test crimp. DigiKey WM2623-ND $0.109 at 100, 192k in stock (lookup 2026-12-20). NOT Molex 16-02-0086 (series SL 70058, the wrong family for KK254 housings); 08-50-0114 is obsolete"),
    (13, "2.54 mm jumper shunts", "JP1 + JP2-JP13", "CAN termination and lamp HI/LO selection"),
    (2, "Sullins 1x24 female headers 2.54 mm (as v1)", "Teensy sockets", "confirm: not on invoices (Rev A buy list only); skip if you already hold them"),
    (4, "M3 standoffs + screws", "4 corner holes (H1-H4); the top corners H5, H6 are spare", "mounting in the enclosure"),
    (8, "Harwin R30-6701194 nylon round spacer M3, 11.0 mm long, 5.0 mm OD (DigiKey 952-1532-ND)", "module posts H7-H14", "4 under the GNSS, 4 under the IMU",
     "Yes: DigiKey MCP 2026-12-20, $0.75 each, 5110 in stock. 5.0 mm OD leaves only 0.04 mm to the header bodies (design notes section 6)"),
    (4, "M3 x 16 mm screws (stack 14.2 + 2.4 nut = 16.6 mm)", "GNSS posts H7-H10", "from the module side", "No DigiKey hit for M3 x 16: check your stock"),
    (4, "M2.5 x 16 mm screws, Essentra 50M025045K016B (DigiKey 145-50M025045K016B-ND)", "IMU posts H11-H14 (holes are 3.048 mm)", "from the module side",
     "Yes: DigiKey MCP 2026-12-20, $0.16 (1) / $0.12 (10), 2000 in stock; listing gives slotted hex black, material not stated"),
    (4, "M3 nuts (BFirst MHNZ 003, DigiKey H762-ND, zinc, minimum order 100 = $11.42) or your own", "GNSS posts", "under the carrier", "Yes: DigiKey MCP 2026-12-20, 24800 in stock, MOQ 100"),
    (4, "M2.5 nylon hex nuts, Essentra 04M025045HN (DigiKey RPC7085-ND)", "IMU posts", "under the carrier", "Yes: DigiKey MCP 2026-12-20, $0.11 (1) / $0.082 (10), 25435 in stock"),
]


SPARE = {"Microchip MCP2562FD-E/P": 1}        # extra pieces on top of one per reference


DK = "Yes: DigiKey MCP 2026-12-20"
VERIFIED = {"Microchip MCP2562FD-E/P": "Listing exists (digikey.com product 4842807, seen in a web search 2026-12-19); the -ND code was not read: search the MPN",
            "Sullins PPPC071LFBN-RC 1x7 female header (DigiKey S7040-ND)": DK + ", $0.55, 39732 in stock",
            "Sullins PPPC081LFBN-RC 1x8 female header (DigiKey S7041-ND)": DK + ", $0.60, 16181 in stock",
            "Sullins PPPC061LFBN-RC 1x6 female header (DigiKey S7039-ND)": DK + ", $0.48, 33189 in stock",
            "Sullins PPPC021LFBN-RC 1x2 female header (DigiKey S7035-ND)": DK + ", $0.28, 61699 in stock",
            "1/4 W metal film 22 ohm (DigiKey 13-MFR-25FRF52-22RCT-ND)": DK + ", $0.10, 2562 in stock"}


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
        for qty, what, value, used, *ver in EXTRAS:
            w.writerow([qty, what, value, used, ver[0] if ver else "No: check against your existing stock first"])
    gpsimu_rows()
    jlc_files()
    return len(ps), len(groups)


GPSIMU_ROWS = [   # TCAN-45: rows for the running list docs/user-todo/to-buy.csv (PR #40); DigiKey MCP 2026-12-20, US site
    ("J7", "GNSS module top-row socket 1x7 (SparkFun GPS-17285 J1)", "Sullins PPPC071LFBN-RC 1x7 female header", "S7040-ND", 1, 0, 0.55, 39732, "8.51 mm insulation, 3.20 mm post"),
    ("J8", "GNSS module bottom-row socket 1x8", "Sullins PPPC081LFBN-RC 1x8 female header", "S7041-ND", 1, 0, 0.60, 16181, "8.51 mm insulation"),
    ("J9", "IMU module JP1 row socket 1x6 (SparkFun SEN-19764)", "Sullins PPPC061LFBN-RC 1x6 female header", "S7039-ND", 1, 0, 0.48, 33189, "8.51 mm insulation"),
    ("J10", "IMU module JP3 pins 1-2 socket 1x2", "Sullins PPPC021LFBN-RC 1x2 female header", "S7035-ND", 1, 0, 0.28, 61699, "8.51 mm insulation"),
    ("R39", "IMU 3.3 V supply filter (22 ohm + 10 uF)", "YAGEO MFR-25FRF52-22R 22 ohm 1% 1/4 W", "13-MFR-25FRF52-22RCT-ND", 2, 0, 0.10, 2562, "1 needed + 1 spare; $0.042 each at 10"),
    ("H7-H14", "Module posts: 4 under the GNSS, 4 under the IMU", "Harwin R30-6701194 nylon round spacer M3 11.0 mm, 5.0 mm OD", "952-1532-ND", 8, 0, 0.75, 5110, "11.0 mm = female 8.51 + male insulator 2.50; 5.0 mm OD leaves 0.04 mm to the header bodies"),
    ("H7-H10", "Screws for the GNSS posts", "M3 x 16 mm screw", "no DigiKey hit", 4, "check stock", "", "", "stack 1.6 + 11.0 + 1.6 = 14.2 mm + 2.4 mm nut = 16.6 mm"),
    ("H11-H14", "Screws for the IMU posts (holes 3.048 mm)", "Essentra 50M025045K016B M2.5 x 16 mm screw", "145-50M025045K016B-ND", 4, 0, 0.16, 2000, "$0.12 at 10; listing says slotted hex black, material not stated"),
    ("H7-H10", "Nuts for the GNSS posts", "BFirst MHNZ 003 M3 hex nut, zinc", "H762-ND", 4, "check stock", 0.1142, 24800, "minimum order 100 ($11.42): use nuts you own if you have them"),
    ("H11-H14", "Nuts for the IMU posts", "Essentra 04M025045HN M2.5 nylon hex nut", "RPC7085-ND", 4, 0, 0.11, 25435, "$0.082 at 10"),
    ("J7-J10 (modules)", "Male pins for the modules, cut from the strips you own", "Sullins PRPC040SAAN-RC 1x40 male header (owned)", "S1011EC-40-ND", 0, 10, 1.23, 57008,
     "need 6 pins for the GNSS and 8 for the IMU, from 1 strip; DigiKey data: insulator 2.50 mm, mating pin 5.84 mm, post 3.05 mm"),
]


def gpsimu_rows():
    with open(os.path.join(FAB, "to_buy_gpsimu_rows.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Node", "Refdes", "Purpose", "Item", "DigiKey Part Number", "Qty to buy", "Qty owned", "Unit price USD", "Stock", "Notes"])
        for ref, purpose, item, dk, buy, owned, price, stock, note in GPSIMU_ROWS:
            w.writerow(["Datalogger Rev B", ref, purpose, item, dk, buy, owned, price, stock, note])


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

"""Manufacturing and hand-build outputs. Run from PCB/Dash_Shield after a clean DRC:  python3 tools/fab.py

  fab/Dash_Shield_gerbers.zip   2-layer Gerbers + Excellon drill (bare board, JLCPCB "PCB only": no assembly, no BOM/CPL).
                                Every part is through-hole and hand-soldered, EXCEPT D4 (SOT-23 PESD1CAN): the owner has no hot air or microscope,
                                so D4 is placed by JLCPCB assembly (PCB + assembly order, files below)
  fab/Dash_Shield_JLC_BOM.csv / _JLC_CPL.csv   JLC assembly files for D4 only (LCSC C15771)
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
    (3, "Schurter 0034.3112 0.315 A time-lag 5x20 fuse (FST 5x20 datasheet table)", "F3 + 2 spares", "fan branch (TCAN-38)"),
    (2, "Molex KK 254 housing 22-01-3047 (4-pos)", "mates J1 and J7", "trunk tap and fan lead"),
    (4, "Molex KK 254 housing 22-01-3027 (2-pos)", "mates J3 (both ends: the adapter's J3 is KK 2-pin too), J8, J9", "LCD adapter 12 V lead, inlet NTC, LCD NTC lead"),
    (1, "Molex KK 254 housing 22-01-3037 (3-pos)", "mates J6", "RPM / speed lead"),
    (24, "Molex KK crimp terminals 08-50-0114 (or the ones you already use)", "17 for the housings + spares", "all KK housings"),
    (1, "Short USB-A to Micro-B cable (power)", "J4 to the Discovery's CN15", "set the Discovery's JP8 jumper to USBPWR"),
    (2, "2.54 mm jumper shunts", "JP1", "CAN termination (only at a bus end)"),
    (1, "Female 3-pin 2.54 mm jumper lead", "J5 to the Discovery's CAN connector", "check that connector's pinout first"),
    (4, "M3 standoffs + screws", "the 4 Uno mounting holes", "mounting in the enclosure"),
    (4, "M3 standoffs + screws (height OPEN: taller than the tallest shield part, see design notes 9)", "the 4 LCD-adapter holes (TCAN-38 tail)", "the adapter stands on the shield"),
    (1, "Same Sky CFM-6025BG68-135-253-22 fan (DigiKey 2223-CFM-6025BG68-135-253-22-ND, per the fan spec)", "J7", "exhaust fan, 4-wire, 26 AWG leads: crimp KK terminals onto the leads (red, black, yellow, blue)"),
    (2, "Vishay NTCLE100E3103JB0 (10 k, B25/85 3977 K, radial)", "J8 inlet NTC (+1 spare)", "remote inlet sensor, 2 wires to a KK 22-01-3027"),
]


WHY = {   # one line per buy-list part: why it is on the board (TCAN-38 additions marked) and where its datasheet was read
    "F3": "TCAN-38: own current limit for the fan branch (spec section 4: a fan short must not reach the LCD rail or MCU); Schurter FST 5x20 datasheet read",
    "U4": "TCAN-38: regulated 12 V fan rail, 11.4-12.6 V (fan wants 10.8-13.2 V, battery is up to 14.8 V); TI SNVS769J read",
    "J7": "TCAN-38: keyed friction-lock 4-position fan connector; Molex SD-6373-001 drawing read",
    "J8": "TCAN-38: remote inlet NTC input (spec section 6)",
    "J9": "TCAN-38: LCD panel NTC input, new 2-wire lead from the adapter's TP14/TP15 (owner decision OPEN)",
    "Q2": "TCAN-38: open-collector PWM stage so PA6 never touches the fan and the line defaults high in reset; onsemi 2N3904/D read",
    "D7": "TCAN-38: clamps a harness short on the tach wire below PB4's 6 V limit; onsemi 1N52xxB sheet read",
    "D3": "existing TCAN-35: 24 V surge clamp on the 12 V input",
    "F1": "existing TCAN-35", "F2": "existing TCAN-35", "J1": "existing TCAN-35", "J3": "existing TCAN-35", "J4": "existing TCAN-35", "J6": "existing TCAN-35",
    "LED1": "existing TCAN-35",
}
DK = {   # DigiKey codes read from the owner's invoices or the fan spec; everything else: search the MPN
    "J7": "search MPN 22-23-2041 (code not looked up)",
}


def boms():
    ps = [p for p in design.parts if p["sym"] != "Connector:TestPoint"]
    own = {"have": "have (your DigiKey orders / v1 stock)", "buy": "BUY", "jlc": "JLC assembles (LCSC code in the note)", "": "-"}
    with open(os.path.join(FAB, "Dash_Shield_BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Ref", "Value", "Footprint", "MPN / what to buy", "Owned?", "Fitted?", "Solder by", "Note"])
        for p in sorted(ps, key=lambda p: refkey(p["ref"])):
            w.writerow([p["ref"], p["value"], p["fp"].split(":")[1], p["mpn"], own[p["own"]],
                        "DNP (footprint only)" if p["dnp"] else "fit",
                        "JLC assembly (SMD)" if p["own"] == "jlc" else "through-hole: hand", p["note"]])
    groups = {}
    for p in ps:
        if p["own"] == "buy" and not p["dnp"]:
            groups.setdefault((p["mpn"] or p["value"], p["value"]), []).append(p["ref"])
    with open(os.path.join(FAB, "to_buy.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Qty", "What (MPN)", "Value", "Used for", "Why", "DigiKey code / how to find it"])
        for (mpn, value), refs in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
            refs = sorted(refs, key=refkey)
            w.writerow([len(refs), mpn, value, ", ".join(refs), WHY.get(refs[0], "existing TCAN-35 part"),
                        DK.get(refs[0], "search the MPN (DigiKey blocks automated lookups; code not verified)")])
        for qty, what, value, used in EXTRAS:
            w.writerow([qty, what, value, used, "harness / mounting / spare", "check your existing stock first; search the MPN"])
    jlc_files()
    return len(ps), len(groups)


def jlc_files():
    """JLCPCB assembly files for the SMD parts only (D4). BOM: Comment, Designator, Footprint, LCSC. CPL from kicad-cli, JLC columns."""
    smd = [p for p in design.parts if p["own"] == "jlc"]
    with open(os.path.join(FAB, "Dash_Shield_JLC_BOM.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for p in smd:
            w.writerow([p["mpn"], p["ref"], p["fp"].split(":")[1], p["lcsc"]])
    tmp = os.path.join(FAB, "_pos.csv")
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "--smd-only", "-o", tmp, "Dash_Shield.kicad_pcb")
    rows = list(csv.DictReader(open(tmp)))
    os.remove(tmp)
    with open(os.path.join(FAB, "Dash_Shield_JLC_CPL.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in rows:
            w.writerow([r["Ref"], r["PosX"] + "mm", r["PosY"] + "mm", "Top", r["Rot"]])


if __name__ == "__main__":
    os.makedirs(FAB, exist_ok=True)
    z, files = gerbers()
    print(z, files)
    print("BOM parts %d, buy-list lines %d" % boms())

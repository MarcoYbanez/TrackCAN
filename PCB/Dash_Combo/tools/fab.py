"""JLCPCB files. Run with KiCad's Python from PCB/Dash_Combo after a clean DRC:  .../python3 tools/fab.py

fab/Dash_Combo_gerbers.zip, _BOM_JLC.csv, _CPL_JLC.csv, HAND_SOLDER.csv (the through-hole parts the owner solders), ASSEMBLY_CHECK.md (what every
polarised part must look like in JLC's preview), LCD_Flex_gerbers.zip.
Rotations = KiCad + the community correction for the package family (JLCKicadTools cpl_rotations_db.csv, read 2026-12-06; matching rules below).
That list is advice, not JLC data: check every row of ASSEMBLY_CHECK.md in the preview before paying.
"""
import csv
import os
import re
import shutil
import subprocess
import zipfile

import pcbnew

import design

K = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FAB = "fab"
# (regex on the footprint name, rotation offset degrees) - first match wins, same order as the community database
ROT_RULES = [(r"^SOT-23", -90), (r"^TSOT-23", 180), (r"^TSSOP-", 270), (r"^HTSSOP-", 270), (r"^CP_Elec_", 180), (r"^Texas_HSOP-8", 270)]    # HSOP-8: a GUESS, same as SOIC-8, not in the list; SMDIP-6: no rule found, check it in the preview


def jlc_rotation(fp, kicad_rot):
    name = fp.split(":")[-1]
    for pat, off in ROT_RULES:
        if re.match(pat, name):
            return (kicad_rot + off) % 360
    return kicad_rot % 360


def run(*args):
    r = subprocess.run([K, *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)


def gerbers(pcb, name, layers):
    tmp = os.path.join(FAB, name + "_gerbers")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    run("pcb", "export", "gerbers", "--layers", layers, "--subtract-soldermask", "--no-x2", "-o", tmp + "/", pcb)
    run("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--generate-map",
        "--map-format", "gerberx2", "-o", tmp + "/", pcb)
    z = os.path.join(FAB, name + "_gerbers.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for fn in sorted(os.listdir(tmp)):
            f.write(os.path.join(tmp, fn), fn)
    return z, sorted(os.listdir(tmp))


def refkey(r):
    head = r.rstrip("0123456789")
    return (head, int(r[len(head):]))


def bom_cpl():
    pos_csv = os.path.join(FAB, "pos_kicad.csv")
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--exclude-dnp",
        "-o", pos_csv, "Dash_Combo.kicad_pcb")
    pos = {r["Ref"]: r for r in csv.DictReader(open(pos_csv))}
    groups, hand = {}, []
    for p in design.parts:
        if p["dnp"] or p["sym"] == "Connector:TestPoint" or p["ref"].startswith("JP"):
            continue
        if p["own"]:
            hand.append(p)
            continue
        groups.setdefault((p["value"], p["fp"].split(":")[1], p["lcsc"]), []).append(p["ref"])
    with open(os.path.join(FAB, "Dash_Combo_BOM_JLC.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (value, fp, lcsc), refs in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
            w.writerow([value, ",".join(sorted(refs, key=refkey)), fp, lcsc])
    placed = [r for refs in groups.values() for r in refs]
    missing = [r for r in placed if r not in pos]
    assert not missing, f"no placement for {missing}"
    fpof = {p["ref"]: p["fp"] for p in design.parts}
    with open(os.path.join(FAB, "Dash_Combo_CPL_JLC.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for ref in sorted(placed, key=refkey):
            r = pos[ref]
            rot = jlc_rotation(fpof[ref], float(r["Rot"]))
            w.writerow([ref, f'{float(r["PosX"]):.4f}mm', f'{float(r["PosY"]):.4f}mm',
                        "Top" if r["Side"] == "top" else "Bottom", f"{rot:.1f}"])
    with open(os.path.join(FAB, "HAND_SOLDER.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Part", "MPN", "Owned?", "Note"])
        for p in sorted(hand, key=lambda p: refkey(p["ref"])):
            w.writerow([p["ref"], p["value"], p["mpn"], "yes" if p["own"] == "have" else "BUY", p["note"] or ""])
    os.remove(pos_csv)
    return len(groups), len(placed), len(hand)


def assembly_check():
    board, rows = pcbnew.LoadBoard("Dash_Combo.kicad_pcb"), []
    T = pcbnew.ToMM
    for p in sorted(design.parts, key=lambda p: refkey(p["ref"])):
        kind = re.match(r"[A-Z]+", p["ref"])[0]
        if p["own"] or p["dnp"] or not (kind in ("D", "U", "Q", "LED", "J") or p["fp"].split(":")[1].startswith("CP_")):
            continue
        fp = board.FindFootprintByReference(p["ref"])
        c, one = fp.GetCourtyard(pcbnew.F_CrtYd).BBox().Centre(), fp.FindPadByNumber("1").GetPosition()
        dx, dy = T(one.x - c.x), T(one.y - c.y)
        where = " ".join(w for w, on in (("top" if dy < 0 else "bottom", abs(dy) > 0.3), ("left" if dx < 0 else "right", abs(dx) > 0.3)) if on)
        what = {"D": "cathode bar", "LED": "cathode", "C": "PLUS", "J": "pin 1"}.get(kind if p["value"] != "PESD1CAN" else "", "pin 1 dot")
        rows.append(f"| {p['ref']} | {p['value']} | {p['lcsc']} | {T(fp.GetPosition().x):.1f}, {T(fp.GetPosition().y):.1f} | {what} at the **{where}** |")
    with open(os.path.join(FAB, "ASSEMBLY_CHECK.md"), "w") as f:
        f.write("# Compare every row with JLC's assembly preview before paying\n\nPositions in mm from the top-left board corner, seen from the parts side. "
                "If a part is turned, rotate it in JLC's editor until it matches.\nCheck D3, D101 and D102 (power entry) first, then U1, U4, U2, U3: their rotation is not from the community list.\n\n"
                "| Part | Value | LCSC | x, y | Must be |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n")
    with open(os.path.join(FAB, "TEST_POINTS.md"), "w") as f:
        f.write("# Test points (mm from the top-left board corner, seen from the parts side; some names did not fit on the board)\n\n| Point | Net | x, y |\n|---|---|---|\n")
        for p in sorted((p for p in design.parts if p["sym"] == "Connector:TestPoint" or p["ref"].startswith("JP")), key=lambda p: refkey(p["ref"])):
            q = board.FindFootprintByReference(p["ref"]).GetPosition()
            f.write(f"| {p['ref']} | {' / '.join(str(n) for n in p['pins'].values())} | {T(q.x):.1f}, {T(q.y):.1f} |\n")
    return len(rows)


if __name__ == "__main__":
    os.makedirs(FAB, exist_ok=True)
    z, files = gerbers("Dash_Combo.kicad_pcb", "Dash_Combo",
                       "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts")
    print("board:", z, files)
    lines, n, nh = bom_cpl()
    print(f"BOM lines {lines}, placed parts {n}, hand-soldered {nh}")
    print("polarised parts to check:", assembly_check())
    z, files = gerbers("flex/LCD_Flex.kicad_pcb", "LCD_Flex", "F.Cu,F.SilkS,F.Mask,Edge.Cuts,User.1")
    print("flex:", z, files)

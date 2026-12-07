"""Make the JLCPCB manufacturing files: Gerbers + drill (zip), BOM and CPL in JLC's column format.

Run from PCB/LCD_Adapter after a clean DRC:  python3 tools/fab.py
Outputs in fab/: LCD_Adapter_gerbers.zip, LCD_Adapter_BOM_JLC.csv, LCD_Adapter_CPL_JLC.csv, LCD_Flex_gerbers.zip.

What is in the BOM/CPL:
  * SMT parts only. The four through-hole parts (J3 KK254 header, JP1-JP3 jumper headers) are NOT assembled by JLC here:
    the owner hand-solders them (fewer fees and no polarity risk at JLC). They are listed in fab/HAND_SOLDER.csv.
  * DNP parts (R15-R19) and test points are left out.
Rotations: the CPL carries JLC rotations = KiCad orientation + the community correction for the package family
(JLCKicadTools cpl_rotations_db.csv, retrieved 2026-12-06; only the rules that match this board are copied below).
That database is advice, not JLC's own data: ALWAYS check every polarised part and every IC against
fab/ASSEMBLY_CHECK.md in JLC's assembly preview before paying (tools/assembly_guide.py writes the guide).
"""
import csv
import os
import re
import shutil
import subprocess
import zipfile

import design

K = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FAB = "fab"
# (regex on the footprint name, rotation offset degrees) - first match wins, same order as the community database
ROT_RULES = [(r"^SOT-23", -90), (r"^TSOT-23", 180), (r"^TSSOP-", 270), (r"^HTSSOP-", 270), (r"^CP_Elec_6.3x7.7", 180)]


def is_tht(fp):
    return fp.startswith("Connector_Molex") or "PinHeader" in fp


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
        "-o", pos_csv, "LCD_Adapter.kicad_pcb")
    pos = {r["Ref"]: r for r in csv.DictReader(open(pos_csv))}
    groups, hand = {}, []
    for p in design.parts:
        if p["dnp"] or p["sym"] == "Connector:TestPoint":
            continue
        if is_tht(p["fp"]):
            hand.append(p)
            continue
        groups.setdefault((p["value"], p["fp"].split(":")[1], p["lcsc"]), []).append(p["ref"])
    with open(os.path.join(FAB, "LCD_Adapter_BOM_JLC.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (value, fp, lcsc), refs in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
            w.writerow([value, ",".join(sorted(refs, key=refkey)), fp, lcsc])
    placed = [r for refs in groups.values() for r in refs]
    missing = [r for r in placed if r not in pos]
    assert not missing, f"no placement for {missing}"
    fpof = {p["ref"]: p["fp"] for p in design.parts}
    with open(os.path.join(FAB, "LCD_Adapter_CPL_JLC.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for ref in sorted(placed, key=refkey):
            r = pos[ref]
            rot = jlc_rotation(fpof[ref], float(r["Rot"]))
            w.writerow([ref, f'{float(r["PosX"]):.4f}mm', f'{float(r["PosY"]):.4f}mm',
                        "Top" if r["Side"] == "top" else "Bottom", f"{rot:.1f}"])
    with open(os.path.join(FAB, "HAND_SOLDER.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Part", "LCSC Part #", "Note"])
        for p in sorted(hand, key=lambda p: refkey(p["ref"])):
            w.writerow([p["ref"], p["value"], p["lcsc"], p["note"] or ""])
    os.remove(pos_csv)
    return len(groups), len(placed), len(hand)


if __name__ == "__main__":
    os.makedirs(FAB, exist_ok=True)
    z, files = gerbers("LCD_Adapter.kicad_pcb", "LCD_Adapter",
                       "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts")
    print("adapter:", z, files)
    lines, n, nh = bom_cpl()
    print(f"BOM lines {lines}, placed parts {n}, hand-soldered {nh}")
    z, files = gerbers("flex/LCD_Flex.kicad_pcb", "LCD_Flex", "F.Cu,F.SilkS,F.Mask,Edge.Cuts,User.1")
    print("flex:", z, files)

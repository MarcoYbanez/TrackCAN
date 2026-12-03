"""Make the JLCPCB manufacturing files: Gerbers + drill (zip), BOM and CPL in JLC's column format.

Run from PCB/LCD_Adapter after a clean DRC:  python3 tools/fab.py
Outputs in fab/: LCD_Adapter_gerbers.zip, LCD_Adapter_BOM_JLC.csv, LCD_Adapter_CPL_JLC.csv, and the same for the flex.
DNP parts (R11, C21, R15-R19) and test points are left out of BOM and CPL.
Rotations: KiCad's footprint orientation. JLC's library sometimes uses a different zero for a package; check
every part in JLC's assembly preview before paying (see docs/user-todo/lcd-adapter-todo.md).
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


def bom_cpl():
    pos_csv = os.path.join(FAB, "pos_kicad.csv")
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--exclude-dnp",
        "-o", pos_csv, "LCD_Adapter.kicad_pcb")
    pos = {r["Ref"]: r for r in csv.DictReader(open(pos_csv))}
    groups = {}
    for p in design.parts:
        if p["dnp"] or p["sym"] == "Connector:TestPoint":
            continue
        key = (p["value"], p["fp"].split(":")[1], p["lcsc"])
        groups.setdefault(key, []).append(p["ref"])
    with open(os.path.join(FAB, "LCD_Adapter_BOM_JLC.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (value, fp, lcsc), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
            w.writerow([value, ",".join(sorted(refs, key=lambda r: (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):])))), fp, lcsc])
    placed = [r for refs in groups.values() for r in refs]
    missing = [r for r in placed if r not in pos]
    assert not missing, f"no placement for {missing}"
    with open(os.path.join(FAB, "LCD_Adapter_CPL_JLC.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for ref in sorted(placed):
            r = pos[ref]
            w.writerow([ref, f'{float(r["PosX"]):.4f}mm', f'{float(r["PosY"]):.4f}mm',
                        "Top" if r["Side"] == "top" else "Bottom", f'{float(r["Rot"]):.1f}'])
    os.remove(pos_csv)
    return len(groups), len(placed)


if __name__ == "__main__":
    os.makedirs(FAB, exist_ok=True)
    z, files = gerbers("LCD_Adapter.kicad_pcb", "LCD_Adapter",
                       "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts")
    print("adapter:", z, files)
    lines, n = bom_cpl()
    print(f"BOM lines {lines}, placed parts {n}")
    z, files = gerbers("flex/LCD_Flex.kicad_pcb", "LCD_Flex", "F.Cu,F.SilkS,F.Mask,Edge.Cuts,User.1")
    print("flex:", z, files)

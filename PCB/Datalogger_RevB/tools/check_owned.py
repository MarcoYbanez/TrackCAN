"""Every part design.py marks owned ("have") must be on one of the owner's DigiKey invoices, in enough quantity (TCAN-36 audit B2).
Invoices are private: they are read only from the main checkout (/Users/openinvite/Documents/TrackCAN/assets/invoices) with pypdf; only part
numbers and quantities are used or printed. If the folder or pypdf is missing this prints WARN and exits 0.   python3 tools/check_owned.py
"""
import glob
import os
import re
import sys

import design

INV = "/Users/openinvite/Documents/TrackCAN/assets/invoices"
R = "13-MFR-25FRF52-%sCT-ND"
CODE = {   # (ref letters, design value) -> (DigiKey code on the invoice, quantity owned per the invoice line)
    ("R", "120"): (R % "120R", 50), ("R", "4.7k"): (R % "4K7", 25), ("R", "10k"): (R % "10K", 50), ("R", "1k"): (R % "1K", 25),
    ("R", "2.2k"): (R % "2K2", 25), ("R", "470"): (R % "470R", 25),
    ("C", "100nF"): ("56-1C10X7R104K050RCT-ND", 50), ("C", "1uF"): ("445-8356-ND", 25),
    ("C", "100uF 50V"): ("1189-50YXJ100MTA8X11.5CT-ND", 10), ("C", "10uF 50V"): ("1189-50YXM10MEFRTA5X11CT-ND", 10),
    ("D", "1N5819"): ("1N5819GOS-ND", 10), ("D", "1N5245B 15V"): ("1N5245BFS-ND", 10), ("D", "PESD1CAN"): ("5272-PESD1CANCT-ND", 10),
    ("Q", "FQP47P06"): ("FQP47P06-ND", 5), ("U", "OKI-78SR-5/1.5-W36-C"): ("811-2196-5-ND", 1), ("U", "MCP3208-CI/P"): ("MCP3208-CI/P-ND", 3),
    ("U", "Teensy_4.1"): ("1568-20360-ND", 1),
    ("J", "CONSOLE"): ("S1011EC-40-ND", 10), ("J", "CAN_TERM"): ("S1011EC-40-ND", 10),     # 1x40 strips, cut to length
}
need = {}
bad = []
for p in design.parts:
    if p["own"] != "have":
        continue
    key = (p["ref"].rstrip("0123456789"), p["value"])
    if key[0] == "JP":
        key = ("J", p["value"])
    if key not in CODE:
        bad.append(f'{p["ref"]} ({p["value"]}): marked owned but no invoice code known')
        continue
    code, qty = CODE[key]
    need.setdefault(code, [qty, []])[1].append(p["ref"])
for code, (qty, refs) in sorted(need.items()):
    if code != "S1011EC-40-ND" and len(refs) > qty:
        bad.append(f"{code}: needs {len(refs)} ({', '.join(refs)}), invoices show {qty}")
try:
    import pypdf
    text = ""
    for f in glob.glob(os.path.join(INV, "*.pdf")):
        text += "\n".join(pg.extract_text() or "" for pg in pypdf.PdfReader(f).pages)
    text = re.sub(r"\s+", "", text)
    if not text:
        raise FileNotFoundError(INV)
    for code in need:
        if re.sub(r"\s+", "", code) not in text:
            bad.append(f"{code}: not found on any invoice")
    print(f"checked {len(need)} DigiKey codes for {sum(len(r) for _, r in need.values())} owned parts against the invoices (part numbers only)")
except (ImportError, FileNotFoundError, OSError):
    print("WARN  invoices or pypdf not available here: invoice presence not checked (quantities were)")
for b in bad:
    print("FAIL  " + b)
print(f"{len(bad)} FAIL")
sys.exit(1 if bad else 0)

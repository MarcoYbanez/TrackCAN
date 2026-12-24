"""Cross-check design.py against the manufacturer documents stored in the repo (independent of the hand-typed maps):
  1. J2 vs the ET088BA01-GL CN1 pin table (assets/documentation/ET088BA01-GL.pdf, section 4.1)
  2. J1 vs the Discovery LCD connector table (assets/documentation/um2488-stm32h745.pdf, Table 11)
  3. the serializer bit map vs the panel's LVDS input format (S1 fig. 5.2) and TI's serial slot table (SLLS992B 7.7)
Run from PCB/Dash_Combo: python3 tools/check_pinmaps.py   (needs pypdf)
"""
import os
import re
import sys

import pypdf

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402

DOC = os.path.join(os.path.dirname(__file__), "..", "..", "..", "assets", "documentation")
LOCAL = [DOC] + [f"/Users/openinvite/Documents/{d}/assets/documentation" for d in ("TrackCAN", "TrackCAN-lcd-adapter")]   # vendor PDFs are not in git


def text(pdf):
    path = next(p for p in (os.path.join(d, pdf) for d in LOCAL) if os.path.exists(p))
    return "\n".join(p.extract_text() or "" for p in pypdf.PdfReader(path).pages)


def pins(ref):
    return [p for p in design.parts if p["ref"] == ref][0]["pins"]


bad = 0
# 1. panel
t = text("ET088BA01-GL.pdf")
seg = t[t.find("4.1 CN1"):t.find("5. SIGNAL TIMING")]
rows = dict(re.findall(r"\n(\d{1,2}) ([A-Z_0-9+\-]+) ", seg))
exp = {"GND": "GND", "VCC": "LCD_VDD", "NC": None, "FAIL_DET": "PANEL_FAIL_DET", "RESET": "PANEL_RESET",
       "STBYB": "PANEL_STBYB", "RL": "PANEL_RL", "TB": "PANEL_TB", "NTC1": "NTC_LCD_ADC", "NTC2": "GND",
       "LEDA": "VBOOST", "SELB": "PANEL_SELB", "ERXCLKIN+": "LVDS_CLK_P", "ERXCLKIN-": "LVDS_CLK_N"}
exp.update({f"ERXIN{i}{s}": f"LVDS_Y{i}_{'P' if s == '+' else 'N'}" for i in range(4) for s in "+-"})
exp.update({f"LEDK{i}": f"LED_K{i}" for i in range(1, 5)})
j2 = {str(61 - int(k)): v for k, v in pins("J102").items() if k != "MP"}   # position proof: check_mech.py
for n in range(1, 61):
    if j2[str(n)] != exp.get(rows.get(str(n)), "?"):
        bad += 1
        print("J102 MISMATCH pin", n, rows.get(str(n)), j2[str(n)])
print(f"J102 (pad n = panel pin 61-n) vs panel table: {len(rows)} rows read")
# 2. Discovery
t = text("um2488-stm32h745.pdf")
seg = t[t.rfind("Table 11. RGB LCD connector"):]          # last hit = the table itself (first is the list of tables)
seg = seg[:seg.find("UM2488 - Rev")]                         # stop at the page footer (next table follows)
tab = {}
for n, name, _ in re.findall(r"(\d{1,2}) (LCD_\w+|GND|VDD) (\S+)", seg):
    tab.setdefault(int(n), name)
exp = {"GND": "GND", "VDD": "DISCO_3V3", "LCD_BL_K": None, "LCD_BL_A": None, "LCD_DISP": "DISP_IN",
       "LCD_RST": "RST_IN", "LCD_INT": "PANEL_PWR_EN", "LCD_SCL": "BL_PWM_N", "LCD_SDA": "BL_FAULT_N"}
j1 = pins("J101")
for n in range(1, 41):
    name = tab.get(n)
    if j1[str(n)] != exp.get(name, name):
        bad += 1
        print("J101 MISMATCH pin", n, name, j1[str(n)])
print(f"J101 vs UM2488 Table 11: {len(tab)} rows read")
# 3. bit map: TI serial slots t0..t6 per output (SLLS992B 7.7) vs the panel's lane diagram (bits after CLK rises)
slot = {0: [1, 0, 7, 6, 4, 3, 2], 1: [9, 8, 18, 15, 14, 13, 12], 2: [20, 19, 26, 25, 24, 22, 21], 3: [5, 27, 23, 17, 16, 11, 10]}
panel = {0: "R1 R0 G0 R5 R4 R3 R2", 1: "G2 G1 B1 B0 G5 G4 G3", 2: "B3 B2 DE VS HS B5 B4", 3: "R7 R6 - B7 B6 G7 G6"}
short = {"LCD_HSYNC": "HS", "LCD_VSYNC": "VS", "LCD_DE": "DE", "GND": "-"}
for lane in range(4):
    for k, d in enumerate(slot[lane]):
        sig = design.dmap[d]
        if short.get(sig, sig.replace("LCD_", "")) != panel[lane].split()[k]:
            bad += 1
            print("BIT MAP MISMATCH lane", lane, "slot", k, "D", d, sig)
print("bit map: 28 slots checked")
# 4. TI's own reference wiring (SN65LVDS93A Figure 15, FORMAT1 = 2 MSBs on Y3) parsed from the datasheet text
t = text("sn65lvds93a.pdf")
page = t[t.find("24-bpc GPU"):]
names = re.findall(r"^(R[0-7]|G[0-7]|B[0-7]|HSYNC|VSYNC|ENABLE|RSVD)(?:\(|\s|$)", page[:page.find("FORMAT1")], re.M)
ds = re.findall(r"^D(\d+)$", page[page.find("FORMAT1"):page.find("CLKIN")], re.M)
assert len(names) == 28 and len(ds) == 28, (len(names), len(ds))
ti = {int(d): {"HSYNC": "LCD_HSYNC", "VSYNC": "LCD_VSYNC", "ENABLE": "LCD_DE", "RSVD": "GND"}.get(n, "LCD_" + n)
      for n, d in zip(names, ds)}
for d, sig in ti.items():
    if design.dmap[d] != sig:
        bad += 1
        print("TI FIG.15 MISMATCH D%d: design %s, TI %s" % (d, design.dmap[d], sig))
print("TI Figure 15 FORMAT1 wiring: 28 inputs checked")
print("ALL OK" if not bad else f"{bad} MISMATCH(ES)")
sys.exit(1 if bad else 0)

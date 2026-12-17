"""JLCPCB parts-library check for every part this board has JLC place (design.py own == "jlc": D4 only): exists, stock, library type.
Same API call as PCB/LCD_Adapter/tools/check_bom.py. Needs network; a network failure is a WARN, a part that is missing is a FAIL.
Writes reports/jlc_stock.json.   python3 tools/check_jlc.py
"""
import json
import os
import subprocess
import sys

import design

URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"
out, bad = {}, False
for p in (q for q in design.parts if q["own"] == "jlc"):
    body = json.dumps({"keyword": p["mpn"].split(" (")[0].replace("Nexperia ", ""), "currentPage": 1, "pageSize": 10})
    raw = subprocess.run(["curl", "-s", "-m", "30", "-X", "POST", URL, "-H", "Content-Type: application/json", "-A", "Mozilla/5.0", "-d", body],
                         capture_output=True, text=True).stdout
    try:
        rows = ((json.loads(raw).get("data") or {}).get("componentPageInfo") or {}).get("list") or []
    except ValueError:
        print(f"WARN  {p['ref']} {p['lcsc']}: JLC API unreachable, stock not checked")
        continue
    hit = [r for r in rows if r.get("componentCode") == p["lcsc"]]
    if not hit:
        print(f"FAIL  {p['ref']} {p['lcsc']}: not found in the JLC library for keyword {body}")
        bad = True
        continue
    r = hit[0]
    out[p["lcsc"]] = dict(ref=p["ref"], mpn=r.get("componentModelEn"), pkg=r.get("componentSpecificationEn"), stock=r.get("stockCount"),
                          lib=r.get("componentLibraryType"), price=(r.get("componentPrices") or [{}])[0].get("productPrice"))
    print(f"PASS  {p['ref']} {p['lcsc']} {r.get('componentModelEn')} {r.get('componentSpecificationEn')} stock {r.get('stockCount')} {r.get('componentLibraryType')}")
os.makedirs("reports", exist_ok=True)
json.dump(out, open("reports/jlc_stock.json", "w"), indent=1)
sys.exit(1 if bad else 0)

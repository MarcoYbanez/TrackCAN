"""JLCPCB parts-library check for every part JLC places (own == "" and fitted, with an LCSC code): exists, stock, library type, price.
Needs network. Writes reports/jlc_stock.json.   python3 tools/check_jlc.py [boards]
"""
import collections
import concurrent.futures as cf
import json
import os
import subprocess
import sys

import design

URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"
BOARDS = int(sys.argv[1]) if len(sys.argv) > 1 else 5
use = collections.defaultdict(list)
bad = 0
for p in design.parts:
    if p["own"] == "" and not p["dnp"] and p["sym"] != "Connector:TestPoint" and not p["ref"].startswith("JP"):
        if p["lcsc"]:
            use[p["lcsc"]].append(p["ref"])
        else:
            bad += 1
            print("FAIL ", p["ref"], "JLC should place it but it has no LCSC code")


def ask(code):
    body = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 10})
    raw = subprocess.run(["curl", "-s", "-m", "30", "-X", "POST", URL, "-H", "Content-Type: application/json", "-A", "Mozilla/5.0", "-d", body],
                         capture_output=True, text=True).stdout
    try:
        rows = ((json.loads(raw).get("data") or {}).get("componentPageInfo") or {}).get("list") or []
    except ValueError:
        return None
    return next((r for r in rows if r.get("componentCode") == code), {})


out, cost, ext = {}, 0, 0
with cf.ThreadPoolExecutor(6) as ex:
    got = dict(zip(use, ex.map(ask, use)))
for code, refs in sorted(use.items(), key=lambda kv: kv[1][0]):
    r = got[code]
    if r is None:
        bad += 1
        print("FAIL ", code, refs, "no answer from JLC: not checked")
        continue
    stock, need = r.get("stockCount") or 0, len(refs) * BOARDS
    price = (r.get("componentPrices") or [{}])[0].get("productPrice") or 0
    ok = bool(r) and stock >= need
    bad += not ok
    ext += r.get("componentLibraryType") != "base"
    cost += price * need
    out[code] = dict(refs=refs, mpn=r.get("componentModelEn"), pkg=r.get("componentSpecificationEn"), stock=stock, lib=r.get("componentLibraryType"), price=price)
    print("PASS " if ok else "FAIL ", code, ",".join(refs)[:40], r.get("componentModelEn"), r.get("componentSpecificationEn"), "stock", stock, "need", need, r.get("componentLibraryType"), price,
          "LOW STOCK" if ok and stock < 20 * need else "")
os.makedirs("reports", exist_ok=True)
json.dump(out, open("reports/jlc_stock.json", "w"), indent=1)
print(f"{len(use)} different parts, {ext} not 'basic' (each adds a loading fee), parts for {BOARDS} boards about ${cost:.0f} at the smallest price break; {bad} FAIL")
sys.exit(1 if bad else 0)

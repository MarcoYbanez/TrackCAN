"""Verify every LCSC code in design.py against the official JLCPCB parts API: exists, stock, basic/extended, and
that the catalog description matches the intended value/MPN. Writes build/jlc_stock.json and prints a table.
Run from PCB/LCD_Adapter: python3 tools/check_bom.py
"""
import json
import os
import subprocess
import time

import design

URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"


def lookup(code):
    body = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 5})
    out = subprocess.run(["curl", "-s", "-m", "30", "-X", "POST", URL, "-H", "Content-Type: application/json",
                          "-A", "Mozilla/5.0", "-d", body], capture_output=True, text=True).stdout
    rows = ((json.loads(out).get("data") or {}).get("componentPageInfo") or {}).get("list") or []
    for r in rows:
        if r.get("componentCode") == code:
            return r
    return None


def main():
    codes = {}
    for p in design.parts:
        if p["lcsc"] and not p["dnp"]:
            codes.setdefault(p["lcsc"], []).append(p)
    result = {}
    for code, ps in sorted(codes.items()):
        r = lookup(code)
        time.sleep(0.3)
        if not r:
            result[code] = dict(found=False)
            print(f"{code:>9}  NOT FOUND  ({', '.join(p['ref'] for p in ps)})")
            continue
        info = dict(found=True, mpn=r.get("componentModelEn"), pkg=r.get("componentSpecificationEn"),
                    stock=r.get("stockCount"), lib=r.get("componentLibraryType"), desc=r.get("describe", "")[:140],
                    refs=[p["ref"] for p in ps], value=ps[0]["value"], qty=len(ps),
                    price=(r.get("componentPrices") or [{}])[0].get("productPrice"))
        result[code] = info
        print(f"{code:>9}  {info['mpn'][:24]:24} {str(info['pkg'])[:14]:14} stock {info['stock']:>8} {info['lib']:6} "
              f"x{info['qty']:<2} want '{info['value']}' | {info['desc'][:70]}")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "jlc_stock.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(result, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()

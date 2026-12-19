"""Summarise reports/drc.json: counts by type, every non-silkscreen item, every unconnected pair, parity issues."""
import collections
import json

d = json.load(open("reports/drc.json"))
print("violations:", dict(collections.Counter(v["type"] for v in d["violations"])))
print("parity:", dict(collections.Counter(p["type"] for p in d.get("schematic_parity", []))))
for p in d.get("schematic_parity", [])[:15]:
    print("  PARITY", p["type"], "|", p["description"][:110], [i["description"] for i in p["items"]][:2])
for u in d["unconnected_items"]:
    print("  UNCONN", " | ".join(i["description"] for i in u["items"]))
for v in d["violations"]:
    if not v["type"].startswith("silk"):
        print("  ", v["severity"], v["type"], [i["description"] for i in v["items"]])

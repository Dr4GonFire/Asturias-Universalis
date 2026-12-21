#!/usr/bin/env python3
"""Build data/processed/concejos_78.csv: the 78 province-level units.
Inputs: data/raw/concejos_pop_2026.csv (INE 2026, '.' thousands), data/raw/concejos_capitals_2024.geojson,
        .  Run: python3 -I tools/build_concejos.py"""
import csv, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
pop = {}
for l in open(ROOT / "data/raw/concejos_pop_2026.csv", encoding="utf-8").read().splitlines()[1:]:
    if not l.strip(): continue
    m, _, _, t = l.split(";"); code, name = m.split(" ", 1)
    if code == "33": total = int(t.replace(".", "")); continue
    pop[int(code)] = (name, int(t.replace(".", "")))
cap = {}
for f in json.load(open(ROOT / "data/raw/concejos_capitals_2024.geojson", encoding="utf-8", errors="replace"))["features"]:
    p = f["properties"]; cap[p["COD_INE"] // 10**6] = p
rows = []
for code in sorted(pop):
    rows.append(dict(province_seq=len(rows) + 1, ine_code=code, concejo=pop[code][0], pop_2026=pop[code][1],
                     capital_lat=cap[code]["latETR89"], capital_lon=cap[code]["lonETR89"]))
with open(ROOT / "data/processed/concejos_78.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
s = sum(r["pop_2026"] for r in rows)
print("concejos", len(rows), "| sum 2026:", s, "| file total:", total, "| match:", s == total)
print("pop share of top 8:", round(sum(sorted((r["pop_2026"] for r in rows), reverse=True)[:8]) / s * 100, 1), "%")
print("sorted by pop, 10 smallest:", [(r["concejo"], r["pop_2026"]) for r in sorted(rows, key=lambda r: r["pop_2026"])[:5]])

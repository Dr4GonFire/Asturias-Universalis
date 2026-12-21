#!/usr/bin/env python3
"""Compare province-count scenarios for the Asturias mod.

Inputs : data/raw/concejos_2024.csv, data/processed/settlements_1k_draft.csv
Outputs: data/processed/province_plan_draft.csv  + a summary on stdout

Rule for the recommended (hybrid) plan: start from 1 province per concejo,
then add provinces for population and for known very large rural concejos.
Everything here is a DRAFT knob - edit TIERS / OVERRIDES and re-run.
Run:  python3 -I tools/province_scenarios.py
"""
import csv, collections, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
TIERS = [(200_000, 4), (50_000, 3), (30_000, 2), (10_000, 2), (0, 1)]  # (min pop, provinces)
OVERRIDES = {  # manual geography/history adjustments
    "Avilés": 2,                 # compact but a major port and industrial centre
    "Mieres": 3,                 # long valley, many distinct mining districts
    "Cangas del Narcea": 3,      # largest concejo (~824 km2)
    "Tineo": 2,                  # second largest (~541 km2)
    "Grado": 2,
    "Aller": 2,                  # long valley, ~376 km2
}

def tier(pop):
    for lo, n in TIERS:
        if pop >= lo:
            return n

concejos = list(csv.DictReader(open(ROOT / "data/raw/concejos_2024.csv", encoding="utf-8")))
sett = list(csv.DictReader(open(ROOT / "data/processed/settlements_1k_draft.csv", encoding="utf-8")))
by_concejo = collections.Counter(s["concejo"] for s in sett)

rows, total = [], 0
for c in concejos:
    pop = int(c["population_2024"])
    n = OVERRIDES.get(c["concejo"], tier(pop))
    total += n
    rows.append({"concejo": c["concejo"], "population_2024": pop,
                 "listed_1k_settlements_draft": by_concejo.get(c["concejo"], 0),
                 "provinces": n})
out = ROOT / "data/processed/province_plan_draft.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)

under_1k = [c for c in concejos if int(c["population_2024"]) < 1000]
no_listed = [r for r in rows if r["listed_1k_settlements_draft"] == 0]
print(f"concejos: {len(concejos)} | pop total: {sum(int(c['population_2024']) for c in concejos):,}")
print(f"concejos under 1,000 residents in TOTAL (cannot hold a 1k town): {len(under_1k)}")
print(f"draft 1k settlements listed: {len(sett)} in {len(by_concejo)} concejos")
print(f"concejos with no listed 1k settlement: {len(no_listed)}")
print("--- scenarios (land provinces) ---")
print(f"A  strict 1k-settlement rule (draft list): {len(sett)}  (+{len(no_listed)} concejos left empty)")
print(f"A+ 1k rule, but every concejo kept (min 1 each): {len(sett) + len(no_listed)}")
print(f"B  one province per concejo: {len(concejos)}")
print(f"C  hybrid plan (recommended): {total}")
dist = collections.Counter(r['provinces'] for r in rows)
print("C breakdown (provinces per concejo -> #concejos):", dict(sorted(dist.items())))

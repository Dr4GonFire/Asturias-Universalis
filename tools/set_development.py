#!/usr/bin/env python3
"""Sets the development of every parroquia province from its population. Safe to rerun.

Usage: python3 -I tools/set_development.py
Data: data/raw/sadei_population_parroquias_2025.csv (SADEI, residents on 1 July 2025), data/processed/parroquias.csv.
Development = square root of the population / DIVISOR, never below 3 (1/1/1).
"""
import csv, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
HISTORY = ROOT / "mod/asturias_universalis/history/provinces"
DIVISOR = 5             # lower it for more development everywhere above the minimum
KEYS = ("base_tax", "base_production", "base_manpower")
COVADONGA = 87          # the sanctuary keeps its hand-set development

rows = csv.reader((ROOT / "data/raw/sadei_population_parroquias_2025.csv").open(encoding="latin-1"), delimiter=";")
population = {r[0][:4]: int(r[1]) for r in rows if len(r) > 1 and r[0][:4].isdigit()}
parroquias = list(csv.DictReader((ROOT / "data/processed/parroquias.csv").open(encoding="utf-8")))
people = {int(p["province_id"]): population[p["code"][:4]] for p in parroquias}

# SADEI leaves two built-up areas outside every parroquia (codes xx99).
# Langreo city: La Felguera 18,083 (SADEI, by district), Sama about 10,000 (estimate);
# no figure for the other four districts, so they share the rest equally.
city, felguera, sama = population["3199"], 18083, 10000
people[688] += felguera
people[31] += sama
for pid in (687, 689, 690, 686):    # Ciañu, Lada, Riañu, Barros
    people[pid] += (city - felguera - sama) // 4
# Raíces - La Cruz d'Illes: to the Castrillón capital
people[16] += population["1699"]

total = 0
for pid, n in people.items():
    if pid == COVADONGA:
        continue
    dev = max(3, round(n ** 0.5 / DIVISOR))
    values = [dev // 3 + (i < dev % 3) for i in range(3)]
    path, = HISTORY.glob(f"{pid} - *.txt")
    data = path.read_bytes()
    for key, value in zip(KEYS, values):
        data, found = re.subn(rb"(?m)^(" + key.encode() + rb"\s*=\s*)\d+", rb"\g<1>%d" % value, data, count=1)
        assert found == 1, (path, key)
    path.write_bytes(data)
    total += dev
print(len(people), "parroquias, total development", total)

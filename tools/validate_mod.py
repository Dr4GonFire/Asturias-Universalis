#!/usr/bin/env python3
"""Consistency checks for the mod (no game needed). Usage: python3 -I tools/validate_mod.py"""
import re, pathlib, csv, sys
import numpy as np
from PIL import Image
R = pathlib.Path(__file__).resolve().parent.parent / "mod/asturias_universalis"; M = R / "map"; bad = []
def rd(p): return p.read_text(encoding="latin-1")
def chk(c, m):
    if not c: bad.append(m)
# provinces.bmp vs definition.csv
im = np.array(Image.open(M / "provinces.bmp").convert("RGB")); cols = {tuple(c) for c in np.unique(im.reshape(-1, 3), axis=0).tolist()}
d = {}
for l in rd(M / "definition.csv").splitlines()[1:]:
    p = l.split(";")
    if len(p) > 3: d[int(p[0])] = tuple(map(int, p[1:4]))
chk(cols == set(d.values()) and len(set(d.values())) == len(d), "province colours != definition.csv")
chk(sorted(d) == list(range(1, 93)), "definition ids not 1..92")
chk(re.search(r"max_provinces\s*=\s*93", rd(M / "default.map")), "max_provinces != 93")
pos = set(map(int, re.findall(r"^(\d+)=\{", rd(M / "positions.txt"), re.M))); chk(pos == set(range(1, 93)), "positions.txt ids")
# tags / countries / history
tags = dict(re.findall(r'^([A-Z]{3}) = "countries/([^"]+)"', rd(R / "common/country_tags/00_countries.txt"), re.M))
chk(len(tags) == 82, f"{len(tags)} tags")
hist = {f.name.split(" - ")[0]: f for f in (R / "history/countries").glob("*.txt")}
cult_txt = rd(R / "common/cultures/00_cultures.txt"); cultures = set(re.findall(r"^\t(\w+) = \{\n\t\tprimary", cult_txt, re.M))
chk(len(cultures) == 78, f"{len(cultures)} cultures")
loc = (R / "localisation/asturias_universalis_l_english.yml").read_text(encoding="utf-8")
keys = re.findall(r"^ ([A-Za-z0-9_.-]+):\d", loc, re.M); low = [k.lower() for k in keys]
chk(len(low) == len(set(low)), "duplicate/case-colliding localisation keys: " + str({k for k in low if low.count(k) > 1}))
for t, f in tags.items():
    chk((R / "common/countries" / f).exists(), f"missing common/countries/{f}")
    if t in ("REB", "PIR", "NAT"): continue
    chk(t in hist, f"missing history for {t}")
    if t in hist:
        h = rd(hist[t]); cap = int(re.search(r"^capital = (\d+)", h, re.M).group(1))
        pc = re.search(r"^primary_culture = (\w+)", h, re.M).group(1); chk(pc in cultures, f"{t}: culture {pc}")
        ph = [x for x in (R / "history/provinces").glob(f"{cap} - *.txt")]; chk(len(ph) == 1, f"{t}: capital {cap} history")
        if ph: chk(re.search(rf"^owner = {t}$", rd(ph[0]), re.M), f"{t} does not own capital {cap}")
        for k in re.findall(r"culture = (\w+)", h): chk(k in cultures, f"{t}: monarch culture {k}")
chk(len(list((R / "common/countries").glob("*.txt"))) == 82, "common/countries count")
for f in (R / "history/provinces").glob("*.txt"):
    t = rd(f)
    for k in re.findall(r"^culture = (\w+)", t, re.M): chk(k in cultures, f"{f.name}: culture {k}")
    for k in re.findall(r"^owner = (\w+)", t, re.M): chk(k in tags, f"{f.name}: owner {k}")
chk(len(list((R / "history/provinces").glob("*.txt"))) == 79, "province history count")
# areas / regions / trade
areas = re.findall(r"^(\w+) = \{\n\s*([\d ]+)\n\}", rd(M / "area.txt"), re.M); allp = sorted(int(x) for a in areas for x in a[1].split())
chk(allp == list(range(1, 79)) + [79, 80, 81, 82, 83, 92] or allp == sorted(list(range(1, 84)) + [92]), "areas do not cover land+sea exactly once")
tn = rd(R / "common/tradenodes/00_tradenodes.txt"); mem = sorted(int(x) for b in re.findall(r"members=\{([\d\s]+)\}", tn) for x in b.split())
chk(mem == sorted(list(range(1, 84)) + [92]), "trade node members")
chk(tn.count("end=yes") == 1, "exactly one end node")
for name in re.findall(r'name="(\w+)"', tn): chk(re.search(rf"^{name}=\{{", tn, re.M), f"outgoing target {name} undefined")
print("OK" if not bad else "\n".join(bad)); sys.exit(1 if bad else 0)

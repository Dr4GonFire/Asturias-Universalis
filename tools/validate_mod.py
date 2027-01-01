#!/usr/bin/env python3
"""Consistency checks for the mod (no game needed). Usage: python3 -I tools/validate_mod.py"""
import re, pathlib, csv, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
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
SEAS = [int(v) for v in re.search(r"sea_starts = \{([^}]*)\}", (M / "default.map").read_text(encoding="latin-1"))[1].split()]; LAND = list(range(1, 79)) + [87] + list(range(378, 1156))
LAST = max(int(l.split(";")[0]) for l in rd(M / "definition.csv").splitlines()[1:] if ";" in l)
RANGES = [88] + list(range(98, 119))               # mountain wastelands
LAKES = [119, 120, 121]                           # reservoirs of the Navia
WASTE = [84, 85, 86] + RANGES
chk(sorted(d) == list(range(1, LAST + 1)), "definition ids have gaps")
dm = rd(M / "default.map"); chk(int(re.search(r"max_provinces\s*=\s*(\d+)", dm).group(1)) > LAST, "max_provinces too low")
pos = set(map(int, re.findall(r"^(\d+)=\{", rd(M / "positions.txt"), re.M))); chk(pos == set(range(1, LAST + 1)), "positions.txt ids")
# tags / countries / history
tags = dict(re.findall(r'^([A-Z][A-Z0-9]{2}) = "countries/([^"]+)"', rd(R / "common/country_tags/00_countries.txt"), re.M))
chk(len(tags) == 863, f"{len(tags)} tags")
hist = {f.name.split(" - ")[0]: f for f in (R / "history/countries").glob("*.txt")}
cult_txt = rd(R / "common/cultures/00_cultures.txt"); cultures = set(re.findall(r"^\t(\w+) = \{\n\t\tprimary", cult_txt, re.M))
chk(len(cultures) == 78, f"{len(cultures)} cultures")
loc = (R / "localisation/replace/asturias_universalis_l_english.yml").read_text(encoding="utf-8")
keys = re.findall(r"^ ([A-Za-z0-9_.-]+):\d", loc, re.M); low = [k.lower() for k in keys]
chk(len(low) == len(set(low)), "duplicate/case-colliding localisation keys: " + str({k for k in low if low.count(k) > 1}))
for t, f in tags.items():
    chk((R / "common/countries" / f).exists(), f"missing common/countries/{f}")
    chk(t in hist, f"missing history for {t}")
    chk((R / f"gfx/flags/{t}.tga").exists() or t in ("REB", "PIR", "NAT", "PAP", "ASU"), f"missing flag {t}")
    if f.startswith("Parroquia_"):                   # owns its parroquia from the 1445 bookmark
        cap = int(re.search(r"^capital = (\d+)", rd(hist[t]), re.M).group(1))
        (ph,) = (R / "history/provinces").glob(f"{cap} - *.txt")
        chk(re.search(rf"^1445\.1\.1 = \{{\n\towner = {t}$", rd(ph), re.M), f"{t} never owns {cap}")
        continue
    if t in ("REB", "PIR", "NAT", "ASU", "CAS", "EON"): continue   # formables and releasables own nothing at the start
    if t in hist:
        h = rd(hist[t]); cap = int(re.search(r"^capital = (\d+)", h, re.M).group(1))
        pc = re.search(r"^primary_culture = (\w+)", h, re.M).group(1); chk(pc in cultures, f"{t}: culture {pc}")
        ph = [x for x in (R / "history/provinces").glob(f"{cap} - *.txt")]; chk(len(ph) == 1, f"{t}: capital {cap} history")
        if ph: chk(re.search(rf"^owner = {t}$", rd(ph[0]), re.M), f"{t} does not own capital {cap}")
        for k in re.findall(r"culture = (\w+)", h): chk(k in cultures, f"{t}: monarch culture {k}")
chk(len(list((R / "common/countries").glob("*.txt"))) == 863, "common/countries count")
for f in (R / "history/provinces").glob("*.txt"):
    t = rd(f)
    for k in re.findall(r"^culture = (\w+)", t, re.M): chk(k in cultures, f"{f.name}: culture {k}")
    for k in re.findall(r"^owner = (\w+)", t, re.M): chk(k in tags, f"{f.name}: owner {k}")
# areas / regions / trade
areas = re.findall(r"^(\w+) = \{\n\s*([\d ]+)\n\}", rd(M / "area.txt"), re.M); allp = sorted(int(x) for a in areas for x in a[1].split())
assert len(LAND) == 857
chk(allp == list(range(1, LAST + 1)), "areas do not cover every province exactly once")
tn = rd(R / "common/tradenodes/00_tradenodes.txt"); mem = sorted(int(x) for b in re.findall(r"members=\{([\d\s]+)\}", tn) for x in b.split())
chk(mem == LAND, "trade node members")        # sea zones belong to no node
chk(tn.count("end=yes") == 1, "exactly one end node")
for name in re.findall(r'name="(\w+)"', tn): chk(re.search(rf"^{name}=\{{", tn, re.M), f"outgoing target {name} undefined")
# ---- bitmap rules the game is strict about
W, H = im.shape[1], im.shape[0]
chk(W % 256 == 0 and H % 256 == 0, "map size not a multiple of 256")
def bmp(name, bits, size):
    b = (M / name).read_bytes()[:30]
    got = (int.from_bytes(b[18:22], "little"), int.from_bytes(b[22:26], "little", signed=True), int.from_bytes(b[28:30], "little"))
    chk(b[:2] == b"BM" and got == (*size, bits), f"{name}: {got}, expected {(*size, bits)}")
for n, bits in (("provinces.bmp", 24), ("heightmap.bmp", 8), ("terrain.bmp", 8), ("rivers.bmp", 8)): bmp(n, bits, (W, H))
bmp("world_normal.bmp", 24, (W // 2, H // 2)); bmp("trees.bmp", 8, (W * 75 // 256, H * 75 // 256))
ids = np.zeros((H, W), int)
for i, c in d.items(): ids[(im == c).all(-1)] = i
nxt = np.roll(ids, -1, 1); q = [ids[:-1], nxt[:-1], ids[1:], nxt[1:]]; x4 = np.ones_like(q[0], bool)
for i in range(4):
    for j in range(i + 1, 4): x4 &= q[i] != q[j]
chk(not x4.any(), f"{x4.sum()} points where 4 provinces meet")
for i in SEAS + LAKES:
    n = ndi.label(ids == i)[1]; chk(n == 1, f"province {i} is in {n} pieces")
sea = np.isin(ids, SEAS + LAKES); h = np.array(Image.open(M / "heightmap.bmp")); r = np.array(Image.open(M / "rivers.bmp")); tr = np.array(Image.open(M / "terrain.bmp"))
# land stays above water, so the game draws the rivers (moving water) and borders never cross a flooded channel
chk((h[sea] < 95).all() and (h[~sea] >= 95).all(), "heightmap land/water does not match provinces")
chk(((r == 254) == sea).all(), "rivers.bmp sea mask does not match provinces")
chk(((tr == 15) == sea).all(), "terrain.bmp ocean does not match provinces")
chk(sorted(int(f.name.split()[0]) for f in (R / "history/provinces").glob("*.txt")) == list(range(1, LAST + 1)), "every province needs exactly one history file")
for i in [79, 83] + list(range(89, 98)) + [122, 123, 124] + list(range(125, 132)): chk((ndi.binary_dilation(ids == i) & ~sea).any(), f"sea zone {i} touches no land")
pos_txt = rd(M / "positions.txt")
for i, body in re.findall(r"^(\d+)=\{\n\tposition=\{\n\t\t([^\n]+)", pos_txt, re.M):
    x, y = map(float, body.split()[:2]); chk(ids[H - int(y), int(x)] == int(i), f"city position of {i} is outside the province")
for i, body in re.findall(r"^(\d+)=\{\n\tposition=\{\n\t\t([^\n]+)", pos_txt, re.M):
    i = int(i); v = body.split(); x, y = int(float(v[6])), H - 1 - int(float(v[7]))
    if i in LAND and (ndi.binary_dilation(ids == i) & np.isin(ids, SEAS)).any(): chk(np.isin(ids[y, x], SEAS), f"port of {i} is not on a sea pixel")
# province ids hardcoded by the base game must be overridden with ids that exist here
ip = R / "common/institutions/00_Core.txt"; chk(ip.exists(), "vanilla institutions not replaced")
if ip.exists():
    for k in re.findall(r"(?:historical_start_province|province_id) = (\d+)", rd(ip)): chk(1 <= int(k) <= 87, f"institutions: province {k}")
nat = R / "common/natives/00_natives.txt"; chk(nat.exists() and 'replace_path="common/natives"' in rd(R / "descriptor.mod"), "base game natives (vanilla province ids) not overridden")
lua = rd(R / "common/defines.lua")
clim = rd(M / "climate.txt"); chk("equator_y_on_province_image" in clim, "climate.txt has no equator")
shared = set(re.findall(r"\d+", rd(R / "common/colonial_regions/asturias_placeholder.txt").split("provinces")[1].split("}")[0])) & set(re.findall(r"\d+", rd(R / "common/trade_companies/00_trade_companies.txt").split("provinces")[1].split("}")[0]))
chk(not shared, f"province in both a colonial region and a trade company: {shared}")
for n in range(1, 7):
    m = re.search(rf"CIRCUMNAVIGATION_PROVINCE_{n} = (\d+)", lua); chk(m and 1 <= int(m.group(1)) <= 87, f"CIRCUMNAVIGATION_PROVINCE_{n} not overridden")
# map rules from the EU4 wiki (Map modding)
for f in sorted((M / "terrain").glob("colormap_*.dds")):
    b = f.read_bytes()[:128]; dim = (int.from_bytes(b[16:20], "little"), int.from_bytes(b[12:16], "little"))
    chk(dim == (W // 2, H // 2) and b[84:88] == b"DXT1", f"{f.name}: {dim} {b[84:88]}, expected half the map size in DXT1")
adj = [l.split(";") for l in rd(M / "adjacencies.csv").splitlines()[1:] if l and not l.startswith("-1")]
chk(adj, "adjacencies.csv needs at least one entry")
for a_ in adj: chk(all(1 <= int(a_[k]) <= LAST for k in (0, 1, 3)), f"adjacency with unknown province: {a_}")
chk((r == 0).sum() >= 1, "rivers.bmp needs a river with its source pixel")
imp = set(map(int, re.search(r"impassable = \{([^}]*)\}", rd(M / "climate.txt")).group(1).split()))
lk = re.search(r"lakes = \{([^}]*)\}", dm).group(1).split(); chk(sorted(map(int, lk)) == LAKES, "default.map lakes")
chk(imp == set(WASTE), "climate.txt impassable list != wastelands")
for a_ in adj: chk(not {int(a_[0]), int(a_[1])} & imp, "strait ends in a wasteland")
print("OK" if not bad else "\n".join(bad)); sys.exit(1 if bad else 0)

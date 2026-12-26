#!/usr/bin/env python3
"""Rebuild everything around the 78 concejos: sea zones, the three neighbour wastelands and Covadonga.

Usage: python3 -I tools/build_surroundings.py      (then: python3 -I tools/build_text_files.py)

Reads the concejo pixels (ids 1-78) from map/provinces.bmp and leaves them as they are. Every other pixel is rebuilt
from data/raw/neighbour_regions.geojson (IGN boundaries). Safe to run repeatedly.
ids: 1-78 concejos, 79-83 sea, 84 Galicia, 85 Cantabria, 86 Castilla y Leon, 87 Covadonga.
The relief outside Asturias is invented (smooth slopes towards a typical regional altitude), not measured.
"""
import csv, json, pathlib
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAP = ROOT / "mod/asturias_universalis/map"
W, H = 5632, 2048
X0, Y1, RES = 580478.0, 4867994.5, 62.5           # EPSG:25829 of the top-left canvas corner (fitted to the concejos)
SEA = list(range(79, 84))
REGIONS = {84: ("Galicia", 450), 85: ("Cantabria", 500), 86: ("Castilla y León", 950)}   # id: (name, typical altitude m)
WASTE = list(REGIONS); COV = 87; LAST = COV
CX, CY, R, PARENT = 3826, 1075, 18, 12            # Covadonga sanctuary, cut out of Cangas de Onis
NAMES = {**{s: f"Cantabrian Sea {s - 78}" for s in SEA}, **{k: v[0] for k, v in REGIONS.items()}, COV: "Covadonga"}
CROSS = ndi.generate_binary_structure(2, 1)
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
def nearest(mask_from, values):
    """For every pixel, the value of the closest pixel inside mask_from."""
    i = ndi.distance_transform_edt(~mask_from, return_distances=False, return_indices=True)
    return values[tuple(i)]

# ---- concejo pixels from the current map
im = np.array(Image.open(MAP / "provinces.bmp").convert("RGB"))
ids = np.zeros((H, W), np.int32)
for i in range(1, 79): ids[(im == rgb(i)).all(-1)] = i
yy, xx = np.mgrid[0:H, 0:W]
disc = (xx - CX) ** 2 + (yy - CY) ** 2 <= R * R
ids[disc & (ids == 0)] = PARENT                  # an earlier Covadonga cut goes back before re-cutting
concejo = ids > 0

# ---- neighbour regions
tf = Transformer.from_crs(4258, 25829, always_xy=True)
geo = json.load(open(ROOT / "data/raw/neighbour_regions.geojson", encoding="utf-8"))
def raster(name):
    m = Image.new("1", (W, H)); d = ImageDraw.Draw(m)
    feat = next(f for f in geo["features"] if f["properties"]["name"] == name)
    for poly in feat["geometry"]["coordinates"]:
        for k, ring in enumerate(poly):
            x, y = tf.transform(*np.array(ring).T)
            if len(x) > 2: d.polygon(list(zip((x - X0) / RES, (Y1 - y) / RES)), fill=0 if k else 1)
    return np.array(m)
for pid, (name, _) in REGIONS.items(): ids[raster(name) & (ids == 0)] = pid
asturias = raster("Principado de Asturias")

# ---- sea: unassigned water connected to the northern edge; thin slivers along land borders are not sea
free = (ids == 0) & ~asturias
water = ndi.binary_opening(free, CROSS, iterations=2) | (free & (yy < 2))
lab, _ = ndi.label(water, CROSS)
sea = np.isin(lab, [v for v in np.unique(lab[0]) if v])
# whatever is still unassigned is a gap: inside Asturias it joins a concejo, outside it joins a neighbour region
gap = (ids == 0) & ~sea
ids[gap & asturias] = nearest(concejo, ids)[gap & asturias]
rest = (ids == 0) & ~sea
ids[rest] = nearest(np.isin(ids, WASTE), ids)[rest]
concejo = (ids >= 1) & (ids <= 78)
edges = np.linspace(0, W, len(SEA) + 1).astype(int)
for k, s in enumerate(SEA):
    band = np.zeros((H, W), bool); band[:, edges[k]:edges[k + 1]] = True
    ids[sea & band] = s

# ---- Covadonga: enclave strictly inside Cangas de Onis
cut = disc & (ids == PARENT) & ~ndi.binary_dilation(ids != PARENT, iterations=2)
lab, n = ndi.label(cut, CROSS); assert n
ids[lab == 1 + np.argmax(ndi.sum(cut, lab, range(1, n + 1)))] = COV

# ---- sea zones and wastelands: detached fragments join the neighbour they share most border with
def tidy():
    for pid in SEA + WASTE:
        lab, n = ndi.label(ids == pid, CROSS)
        if n <= 1: continue
        keep = 1 + np.argmax(ndi.sum(ids == pid, lab, range(1, n + 1)))
        for j, box in enumerate(ndi.find_objects(lab), 1):
            if j == keep: continue
            box = tuple(slice(max(0, s.start - 1), s.stop + 1) for s in box)
            frag = lab[box] == j; view = ids[box]
            ring = view[ndi.binary_dilation(frag, CROSS) & ~frag]
            ring = ring[ring != pid]
            if len(ring): view[frag] = np.bincount(ring).argmax()
# ---- no point where four provinces meet (checked across the east-west wrap too)
def crossings():
    a = ids; b = np.roll(ids, -1, 1)
    q = [a[:-1], b[:-1], a[1:], b[1:]]
    d = np.ones_like(q[0], bool)
    for i in range(4):
        for j in range(i + 1, 4): d &= q[i] != q[j]
    return np.argwhere(d)
for _ in range(20):
    tidy()
    xc = crossings()
    if not len(xc): break
    for y, x in xc:
        cells = [(y, x), (y, (x + 1) % W), (y + 1, x), (y + 1, (x + 1) % W)]
        t = next((c for c in cells if ids[c] > 78 and ids[c] != COV), cells[3])
        other = next(c for c in cells if c != t and (c[0] == t[0] or c[1] == t[1]))
        ids[t] = ids[other]
assert not len(crossings()) and (ids > 0).all()

# ---- provinces.bmp, definition.csv
lut = np.array([(0, 0, 0)] + [rgb(i) for i in range(1, LAST + 1)], np.uint8)
assert len({tuple(c) for c in lut.tolist()}) == LAST + 1
Image.fromarray(lut[ids]).save(MAP / "provinces.bmp")
old = (MAP / "definition.csv").read_text(encoding="latin-1").splitlines()
names = {int(l.split(";")[0]): l.split(";")[4] for l in old[1:] if l and int(l.split(";")[0]) <= 78}
names.update(NAMES)
(MAP / "definition.csv").write_text("province;red;green;blue;x;x\n" + "".join(
    f"{i};{';'.join(map(str, rgb(i)))};{names[i]};x\n" for i in range(1, LAST + 1)), encoding="latin-1")

# ---- heightmap (EU4 sea level is about 95): concejos keep their relief, neighbours get smooth invented slopes
land = ~np.isin(ids, SEA); sea = ~land
hm = np.array(Image.open(MAP / "heightmap.bmp").convert("L")).astype(float)
def level(m): return 96 + 159 * (m / 2650) ** 0.75
core = concejo | (ids == COV)
dist = ndi.distance_transform_edt(~core)
border = ndi.gaussian_filter(nearest(ndi.binary_erosion(core, iterations=3), hm), 12)
target = np.zeros((H, W))
for pid, (_, alt) in REGIONS.items(): target[ids == pid] = level(alt)
target = ndi.gaussian_filter(np.where(target > 0, target, nearest(target > 0, target)), 30)
rng = np.random.default_rng(11)
noise = sum(a * ndi.gaussian_filter(rng.standard_normal((H, W)), s) * s * 3.5 for s, a in ((24, 9), (7, 5), (2, 2)))
w = np.exp(-dist / 90)
out = w * border + (1 - w) * target + noise * (1 - np.exp(-dist / 25))
out = np.minimum(out, 97 + ndi.distance_transform_edt(land) * 1.2)         # slope down to the coast
waste = np.isin(ids, WASTE)
hm[waste] = out[waste]
seam = waste & (dist <= 4); hm[seam] = ndi.gaussian_filter(hm, 2)[seam]
hm = np.where(land, np.clip(hm, 96, 255), 90)
Image.fromarray(np.rint(hm).astype(np.uint8), "L").save(MAP / "heightmap.bmp")

# ---- terrain.bmp (0 grassland, 1 hills, 23 highlands, 6 mountain, 15 ocean) and rivers.bmp (254 sea, 255 land)
metres = 2650 * (np.clip(hm - 96, 0, None) / 159) ** (1 / 0.75)
timg = Image.open(MAP / "terrain.bmp"); pal = timg.getpalette(); ter = np.array(timg)
fresh = np.select([metres >= 1300, metres >= 800, metres >= 300], [6, 23, 1], 0).astype(np.uint8)
ter = np.where(core & (ter != 15), ter, fresh).astype(np.uint8); ter[sea] = 15
timg = Image.fromarray(ter, "P"); timg.putpalette(pal); timg.save(MAP / "terrain.bmp")
rpal = Image.open(MAP / "rivers.bmp").getpalette()
rimg = Image.fromarray(np.where(sea, 254, 255).astype(np.uint8), "P"); rimg.putpalette(rpal); rimg.save(MAP / "rivers.bmp")

import runpy
runpy.run_path(str(ROOT / "tools/add_river.py"))              # EU4 wants at least one river

# ---- default.map, climate.txt
import re
p = MAP / "default.map"; t = p.read_text(encoding="utf-8")
t = re.sub(r"max_provinces\s*=\s*(\d+)", lambda m: f"max_provinces = {max(int(m.group(1)), LAST + 1)}", t)
t = re.sub(r"sea_starts\s*=\s*\{[^}]*\}", "sea_starts = {\n\t" + " ".join(map(str, SEA)) + "\n}", t)
p.write_text(t, encoding="utf-8", newline="\n")
p = MAP / "climate.txt"; t = p.read_text(encoding="utf-8")
p.write_text(re.sub(r"impassable\s*=\s*\{[^}]*\}", "impassable = {\n\t" + " ".join(map(str, WASTE)) + "\n}", t), encoding="utf-8", newline="\n")

# ---- province table and preview
tab = list(csv.DictReader(open(ROOT / "data/processed/provinces_78.csv", encoding="utf-8")))
for r in tab:
    y, x = np.nonzero(ids == int(r["province_id"]))
    r.update(pixels=len(y), area_km2=round(len(y) * (RES / 1000) ** 2, 1), centroid_x=int(x.mean()), centroid_y=int(y.mean()))
with open(ROOT / "data/processed/provinces_78.csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, tab[0].keys()); wr.writeheader(); wr.writerows(tab)
pv = lut[ids]; line = (ids != np.roll(ids, -1, 0)) | (ids != np.roll(ids, -1, 1)); line[-1] = line[:, -1] = False
pv = pv.copy(); pv[line] = (30, 30, 30); pv = Image.fromarray(pv); d = ImageDraw.Draw(pv)
for i in range(1, LAST + 1):
    y, x = np.nonzero(ids == i); d.text((int(x.mean()) - 18, int(y.mean()) - 4), names[i][:16], fill=(0, 0, 0))
pv.save(ROOT / "docs/img/provinces_preview.png")
print("provinces:", LAST, "| pixels:", {names[i]: int((ids == i).sum()) for i in SEA + WASTE + [COV]})

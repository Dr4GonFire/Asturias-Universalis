#!/usr/bin/env python3
"""Build the core EU4 map files for the 78-concejo Asturias map (first pass).

Usage: python3 -I tools/build_map_core.py DEM.tif SIMPLIFIED_SHP_BASE VANILLA_DIR
  DEM.tif            merged 100 m DEM in EPSG:25829 (tools/merge_dem.py)
  SIMPLIFIED_SHP_BASE path without extension of the IGN municipal shapefile (all Spain is fine; ES12 is selected)
  VANILLA_DIR        folder containing the vanilla terrain.bmp and rivers.bmp (only their palettes are read)
Writes mod/asturias_universalis/map/{provinces.bmp,definition.csv,heightmap.bmp,terrain.bmp,rivers.bmp,default.map,climate.txt}
plus data/processed/provinces_78.csv and docs/img/provinces_preview.png.
Run tools/build_surroundings.py afterwards: it replaces the rough sea/wasteland layout made here.
Layout: ids 1-78 land (INE order), then sea zones, then wasteland blobs.
"""
import sys, csv, pathlib, numpy as np, rasterio, shapefile
from rasterio.features import rasterize
from rasterio.transform import from_origin
from pyproj import Transformer
from shapely.geometry import shape, mapping
from shapely.ops import transform as shp_transform
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
ROOT = pathlib.Path(__file__).resolve().parent.parent
dem_path, shp_base, vdir = sys.argv[1:4]
W, H, RES = 2560, 1280, 100
OX, OY = 82, 80                       # where the DEM grid sits on the canvas
N_SEA, N_WASTE = 5, 8
MAPDIR = ROOT / "mod/asturias_universalis/map"; MAPDIR.mkdir(parents=True, exist_ok=True)

# --- DEM onto the canvas
with rasterio.open(dem_path) as r:
    dem = r.read(1); x0, y1 = r.transform.c, r.transform.f
valid_dem = np.zeros((H, W), bool); elev = np.zeros((H, W), np.float32)
h, w = dem.shape
v = dem > -9000
valid_dem[OY:OY + h, OX:OX + w] = v
elev[OY:OY + h, OX:OX + w] = np.where(v, dem, 0)
canvas_tr = from_origin(x0 - OX * RES, y1 + OY * RES, RES, RES)

# --- concejo polygons -> labels
rd = shapefile.Reader(shp_base, encoding="latin-1")
tf = Transformer.from_crs(4258, 25829, always_xy=True).transform
shapes, names = [], {}
for i, rec in enumerate(rd.records()):
    if rec[7] != "ES12": continue
    code = 33000 + int(rec[4][-3:]); g = shp_transform(tf, shape(rd.shape(i).__geo_interface__)); names[code] = rec[5]
    shapes.append((code, g))
shapes.sort(key=lambda t: t[0]); assert len(shapes) == 78
pid = {code: k + 1 for k, (code, _) in enumerate(shapes)}
lab = rasterize([(mapping(g), pid[c]) for c, g in shapes], out_shape=(H, W), transform=canvas_tr, dtype="int32")
# close hairline gaps between simplified polygons (only holes inside the union)
union = ndi.binary_closing(lab > 0, iterations=2)
union = ndi.binary_fill_holes(union)
gap = union & (lab == 0)
idx = ndi.distance_transform_edt(lab == 0, return_distances=False, return_indices=True)
lab[gap] = lab[tuple(i[gap] for i in idx)]
land = lab > 0

# --- sea: non-Asturias pixels that are water in the DEM, plus the canvas above the DEM's northern edge
sea = (~land) & valid_dem & (elev <= 0.5)
top = np.full(W, OY)
for x in range(W):
    col = valid_dem[:, x]
    top[x] = col.argmax() if col.any() else OY
cols = np.arange(W); xi = np.clip(cols, OX, OX + w - 1)
for x in range(W):
    t = top[xi[x]]
    if t > 0 and not land[:t, x].any(): sea[:t, x] = True
lbl, n = ndi.label(sea); sizes = ndi.sum(sea, lbl, range(1, n + 1))
big = np.argmax(sizes) + 1
sea = lbl == big                       # keep the connected Cantabrian Sea only
other = (~land) & (~sea)

# --- sea zones: vertical bands over the Asturias x-range
xs = np.where(land.any(0))[0]; xmin, xmax = xs.min(), xs.max()
edges = np.linspace(xmin, xmax + 1, N_SEA + 1)[1:-1]   # N_SEA-1 inner edges -> bands 0..N_SEA-1
band = np.digitize(np.arange(W), edges)         # 0..N_SEA-1
ids = lab.copy(); first_sea = 79
for b in range(N_SEA):
    m = sea & (band[None, :] == b); ids[m] = first_sea + b
# --- wasteland: k-means blobs over everything else
ys, xs_ = np.nonzero(other); pts = np.c_[xs_, ys].astype(float)
rng = np.random.default_rng(7); cent = pts[rng.choice(len(pts), N_WASTE, replace=False)]
for _ in range(25):
    d = ((pts[:, None, :] - cent[None]) ** 2).sum(2); a = d.argmin(1)
    cent = np.array([pts[a == k].mean(0) if (a == k).any() else cent[k] for k in range(N_WASTE)])
first_waste = first_sea + N_SEA
ids[ys, xs_] = first_waste + a
last_id = first_waste + N_WASTE - 1

# --- clean specks: tiny disconnected fragments take the id of the neighbour that surrounds them
for pidv in range(1, last_id + 1):
    m = ids == pidv; lb, k = ndi.label(m)
    if k <= 1: continue
    sz = ndi.sum(m, lb, range(1, k + 1)); keep = np.argmax(sz) + 1
    for j in range(1, k + 1):
        if j != keep and sz[j - 1] < 60:
            frag = lb == j; ring = ndi.binary_dilation(frag) & ~frag
            vals = ids[ring]; ids[frag] = np.bincount(vals).argmax()
# --- no 4-province junctions (EU4 "X crossings")
def xcross(a):
    b = [a[:-1, :-1], a[:-1, 1:], a[1:, :-1], a[1:, 1:]]
    d = (b[0] != b[1]) & (b[0] != b[2]) & (b[0] != b[3]) & (b[1] != b[2]) & (b[1] != b[3]) & (b[2] != b[3])
    return np.argwhere(d)
for it in range(10):
    xc = xcross(ids)
    if not len(xc): break
    for y, x in xc: ids[y + 1, x + 1] = ids[y + 1, x]
print("X crossings left:", len(xcross(ids)))

# --- province colours + definition.csv
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
cols_ = {i: rgb(i) for i in range(1, last_id + 1)}
assert len(set(cols_.values())) == last_id and (0, 0, 0) not in cols_.values()
lut = np.zeros((last_id + 1, 3), np.uint8)
for i, c in cols_.items(): lut[i] = c
Image.fromarray(lut[ids]).save(MAPDIR / "provinces.bmp")
pop = {int(r["ine_code"]): int(r["pop_2026"]) for r in csv.DictReader(open(ROOT / "data/processed/concejos_78.csv", encoding="utf-8"))}
rows = []
with open(MAPDIR / "definition.csv", "w", encoding="latin-1", newline="") as f:
    f.write("province;red;green;blue;x;x\n")
    for code, i in pid.items():
        f.write(f"{i};{cols_[i][0]};{cols_[i][1]};{cols_[i][2]};{names[code]};x\n")
    for b in range(N_SEA): f.write(f"{first_sea + b};{cols_[first_sea + b][0]};{cols_[first_sea + b][1]};{cols_[first_sea + b][2]};Cantabrian Sea {b + 1};x\n")
    for k in range(N_WASTE): f.write(f"{first_waste + k};{cols_[first_waste + k][0]};{cols_[first_waste + k][1]};{cols_[first_waste + k][2]};Wasteland {k + 1};x\n")
with open(ROOT / "data/processed/provinces_78.csv", "w", newline="", encoding="utf-8") as f:
    wtr = csv.writer(f); wtr.writerow(["province_id", "ine_code", "concejo", "pop_2026", "area_km2", "pixels", "centroid_x", "centroid_y", "r", "g", "b"])
    for code, i in pid.items():
        yy, xx = np.nonzero(ids == i)
        wtr.writerow([i, code, names[code], pop[code], round(len(yy) * RES * RES / 1e6, 1), len(yy), int(xx.mean()), int(yy.mean()), *cols_[i]])

# --- heightmap (sea level 95 in EU4 - verify in game)
e = elev.copy()
e[~valid_dem & ~sea & ~land] = np.nan
fill = ndi.distance_transform_edt(np.isnan(e), return_distances=False, return_indices=True)
e = e[tuple(fill)]
hm = 96 + 159 * (np.clip(e, 0, 2650) / 2650) ** 0.75
hm[ids >= first_sea] = np.where(sea[ids >= first_sea], 90, hm[ids >= first_sea])
hm = ndi.gaussian_filter(hm, 1.0); hm[sea] = np.minimum(hm[sea], 94)
Image.fromarray(np.clip(hm, 0, 255).astype(np.uint8), "L").save(MAPDIR / "heightmap.bmp")

# --- terrain.bmp (indices from vanilla terrain.txt; palette copied from vanilla)
tpal = Image.open(pathlib.Path(vdir) / "terrain.bmp").getpalette()
t = np.zeros((H, W), np.uint8)
t[:] = 0; t[e >= 300] = 1; t[e >= 800] = 23; t[e >= 1300] = 6; t[sea] = 15
timg = Image.fromarray(t, "P"); timg.putpalette(tpal); timg.save(MAPDIR / "terrain.bmp")
# --- rivers.bmp: no rivers yet; sea 254, land 255
rpal = Image.open(pathlib.Path(vdir) / "rivers.bmp").getpalette()
rv = np.full((H, W), 255, np.uint8); rv[sea] = 254
rimg = Image.fromarray(rv, "P"); rimg.putpalette(rpal); rimg.save(MAPDIR / "rivers.bmp")

# --- default.map and climate.txt
seas = " ".join(str(first_sea + b) for b in range(N_SEA))
(MAPDIR / "default.map").write_text(f"""width = {W}
height = {H}

max_provinces = {last_id + 1}
sea_starts = {{
\t{seas}
}}

only_used_for_random = {{
}}

lakes = {{
}}

force_coastal = {{
}}

definitions = "definition.csv"
provinces = "provinces.bmp"
positions = "positions.txt"
terrain = "terrain.bmp"
rivers = "rivers.bmp"
terrain_definition = "terrain.txt"
heightmap = "heightmap.bmp"
tree_definition = "trees.bmp"
continent = "continent.txt"
adjacencies = "adjacencies.csv"
climate = "climate.txt"
region = "region.txt"
superregion = "superregion.txt"
area = "area.txt"
provincegroup = "provincegroup.txt"
ambient_object = "ambient_object.txt"
seasons = "seasons.txt"
trade_winds = "trade_winds.txt"

# Define which indices in trees.bmp palette should count as trees for automatic terrain assignment
tree = {{ 3 4 7 10 }}
""", encoding="utf-8")
waste = " ".join(str(first_waste + k) for k in range(N_WASTE))
(MAPDIR / "climate.txt").write_text(f"tropical = {{\n}}\narid = {{\n}}\narctic = {{\n}}\nmild_winter = {{\n}}\nnormal_winter = {{\n}}\nsevere_winter = {{\n}}\nimpassable = {{\n\t{waste}\n}}\nmild_monsoon = {{\n}}\nnormal_monsoon = {{\n}}\nsevere_monsoon = {{\n}}\n", encoding="utf-8")

# --- preview
pv = Image.fromarray(lut[ids]); dr = ImageDraw.Draw(pv)
brd = np.zeros((H, W), bool); brd[:-1, :] |= ids[:-1, :] != ids[1:, :]; brd[:, :-1] |= ids[:, :-1] != ids[:, 1:]
arr = np.array(pv); arr[brd] = (30, 30, 30); pv = Image.fromarray(arr); dr = ImageDraw.Draw(pv)
for code, i in pid.items():
    yy, xx = np.nonzero(ids == i); dr.text((int(xx.mean()) - 18, int(yy.mean()) - 4), names[code][:14], fill=(0, 0, 0))
pv.crop((60, 60, 2500, 1100)).save(ROOT / "docs/img/provinces_preview.png")
print("size", W, H, "| land", len(pid), "sea", N_SEA, "waste", N_WASTE, "| max_provinces", last_id + 1)
small = sorted(((int((ids == i).sum()), names[c]) for c, i in pid.items()))[:4]
print("smallest land provinces (px):", small)

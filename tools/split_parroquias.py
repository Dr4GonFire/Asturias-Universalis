#!/usr/bin/env python3
"""One-shot conversion of the 78-concejo map into one province per parroquia.

Usage: python3 -I tools/split_parroquias.py     (run once, on the concejo version of the mod)

Source: data/raw/parroquias.geojson (Principado de Asturias, SITPA-IDEAS, CC-BY 4.0).
Only pixels that belonged to a concejo or to Covadonga are repartitioned; sea, lakes, wastelands, terrain,
heightmap and rivers are not touched. Each concejo keeps its province id on its capital parroquia.
Bookmark 1444.11.11: every concejo owns its parroquias. Bookmark 1445.1.1: every parroquia is its own country.
"""
import csv, json, math, pathlib, re, shutil, sys, random
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from pyproj import Transformer
from shapely.geometry import shape, Point, mapping
from shapely.ops import transform
from rasterio.features import rasterize
from rasterio.transform import Affine

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
W, H = 5632, 2048
X0, Y1, RES = 580478.0, 4867994.5, 62.5
COV, COV_CODE, CANGAS_ONIS = 87, "120400", 12
NEW_DATE = "1445.1.1"
MIN_PX = 40
CROSS = ndi.generate_binary_structure(2, 1)

def read(p, enc="latin-1"): return p.read_text(encoding=enc)
def write(p, text, enc="latin-1"): p.write_text(text, encoding=enc, newline="\n")

defs = [l.split(";") for l in read(MAP / "definition.csv").splitlines()[1:] if ";" in l]
if len(defs) > 377: sys.exit("already split")
colour = {int(d[0]): tuple(map(int, d[1:4])) for d in defs}
LAST_OLD = max(colour)

# ---------------- names
SMALL = {"de", "del", "la", "las", "los", "el", "y", "d'"}
def title(s):
    words = s.lower().split()
    out = []
    for k, w in enumerate(words):
        if w.startswith("d'") : w = "d'" + w[2:].capitalize()
        elif w.startswith("l'"): w = "L'" + w[2:].capitalize()
        elif k and w in SMALL: pass
        else: w = w[0].upper() + w[1:]
        out.append(w)
    return " ".join(out)
def nice(raw):
    parts = []
    for p in raw.split(" / "):
        if ", " in p:
            a, b = p.split(", ", 1)
            p = b + ("" if b.endswith("'") else " ") + a
        parts.append(title(p))
    for p in parts:
        if p in ("Gijón", "Cangas de Onís"): return p
    return parts[0]

# ---------------- parroquias
tf = Transformer.from_crs(4326, 25829, always_xy=True).transform
def to_px(x, y, z=None):
    X, Y = tf(x, y); return (np.asarray(X) - X0) / RES, (Y1 - np.asarray(Y)) / RES
par = []
for f in json.load(open(ROOT / "data/raw/parroquias.geojson", encoding="utf-8"))["features"]:
    p = f["properties"]
    if p["code"].endswith("9900"): continue          # the two patches that belong to no parroquia
    par.append(dict(code=p["code"], conc=int(p["code"][:2]), name=nice(p["topo_ofi"]),
                    geom=transform(to_px, shape(f["geometry"])).buffer(0)))
par.sort(key=lambda r: r["code"])
for r in par:
    r["name"] = {"020300": "Cabañaquinta", "120400": "Covadonga", "370600": "Extrarradio de Mieres"}.get(r["code"], r["name"])
assert len(par) == 857 and len({r["code"] for r in par}) == 857

# capital parroquia of each concejo = the one containing the official capital
capgeo = json.load(open(ROOT / "data/raw/concejos_capitals_2024.geojson", encoding="utf-8", errors="replace"))["features"]
capital_of = {}
for f in capgeo:
    p = f["properties"]; c = p["COD_INE"] // 10**6 - 33000
    x, y = to_px(*Transformer.from_crs(4258, 4326, always_xy=True).transform(p["lonETR89"], p["latETR89"]))
    own = [r for r in par if r["conc"] == c]
    capital_of[c] = min(own, key=lambda r: r["geom"].distance(Point(float(x), float(y))))
assert len(capital_of) == 78
# the capital coordinates of Aller fall in Soto; its capital is Cabañaquinta, which has its own parroquia
capital_of[2] = next(r for r in par if r["code"] == "020300")
nxt = LAST_OLD + 1
for r in par:
    r["capital"] = capital_of[r["conc"]] is r
    if r["capital"]: r["id"] = r["conc"]
    elif r["code"] == COV_CODE: r["id"] = COV
    else: r["id"] = nxt; nxt += 1
assert not capital_of[CANGAS_ONIS]["code"] == COV_CODE
LAST = nxt - 1
byid = {r["id"]: r for r in par}
LAND = sorted(byid)
assert len(LAND) == 857

# ---------------- pixels
im = np.array(Image.open(MAP / "provinces.bmp").convert("RGB"))
assert im.shape[:2] == (H, W)
key = (im[..., 0].astype(np.int32) << 16) | (im[..., 1].astype(np.int32) << 8) | im[..., 2]
lut = np.zeros(1 << 24, np.int32)
for i, c in colour.items(): lut[(c[0] << 16) | (c[1] << 8) | c[2]] = i
old = lut[key]; assert (old > 0).all()
ids = old.copy()
concmask = {c: old == c for c in range(1, 79)}
concmask[CANGAS_ONIS] |= old == COV
repart = np.zeros((H, W), bool)
for m in concmask.values(): repart |= m

# the official boundaries decide the concejo of every pixel (e.g. the Noreña exclave inside Siero)
official = rasterize([(mapping(r["geom"]), r["conc"]) for r in par], out_shape=old.shape, fill=0, dtype="int32")
newconc = np.where(old == COV, CANGAS_ONIS, np.where(old <= 78, old, 0))
newconc = np.where(repart & (official > 0), official, newconc)
concmask = {c: repart & (newconc == c) for c in range(1, 79)}
grown, iou = [], {}
for c, M in concmask.items():
    ys, xs = np.nonzero(M); y0, y1, x0, x1 = ys.min() - 2, ys.max() + 3, xs.min() - 2, xs.max() + 3
    m = M[y0:y1, x0:x1]
    own = [r for r in par if r["conc"] == c]
    lab = rasterize([(mapping(r["geom"]), r["id"]) for r in own], out_shape=m.shape, fill=0,
                    transform=Affine(1, 0, x0, 0, 1, y0), dtype="int32")
    iou[c] = ((lab > 0) & m).sum() / m.sum()
    lab[~m] = 0
    # uncovered pixels of the concejo: grow inside the concejo, then nearest
    while True:
        todo = m & (lab == 0)
        d = ndi.grey_dilation(lab, footprint=CROSS)
        hit = todo & (d > 0)
        if not hit.any(): break
        lab[hit] = d[hit]
    todo = m & (lab == 0)
    if todo.any():
        idx = ndi.distance_transform_edt(lab == 0, return_distances=False, return_indices=True)
        lab[todo] = lab[idx[0][todo], idx[1][todo]]
    # parroquias mostly hidden under wasteland or very small still need a clickable province
    for r in own:
        n = int((lab == r["id"]).sum())
        if n >= MIN_PX: continue
        p = r["geom"].representative_point()
        yy, xx = np.nonzero(m)
        k = np.argmin((xx + x0 + .5 - p.x) ** 2 + (yy + y0 + .5 - p.y) ** 2)
        seed = np.zeros_like(m); seed[yy[k], xx[k]] = True
        seed |= lab == r["id"]
        size = {q["id"]: int((lab == q["id"]).sum()) for q in own}
        for _ in range(60):
            if seed.sum() >= MIN_PX: break
            ring = ndi.binary_dilation(seed, CROSS) & m & ~seed
            for y, x in zip(*np.nonzero(ring)):
                v = lab[y, x]
                if size.get(v, 0) > 2 * MIN_PX and seed.sum() < MIN_PX: seed[y, x] = True; size[v] -= 1
        lab[seed] = r["id"]
        grown.append((r["name"], c, n, int(seed.sum())))
    # small detached fragments join the neighbouring parroquia of the same concejo
    for _ in range(3):
        for r in own:
            lb, k = ndi.label(lab == r["id"], CROSS)
            if k <= 1: continue
            sz = ndi.sum(lab == r["id"], lb, range(1, k + 1)); keep = int(np.argmax(sz)) + 1
            for j in range(1, k + 1):
                if j == keep or sz[j - 1] >= 60: continue
                frag = lb == j
                ring = ndi.binary_dilation(frag, CROSS) & ~frag & m
                if ring.any(): lab[frag] = np.bincount(lab[ring]).argmax()
    sub = ids[y0:y1, x0:x1]; sub[m] = lab[m]

# slivers left along borders join whichever land province surrounds them
for i, sl in enumerate(ndi.find_objects(ids), 1):
    if sl is None or i not in byid: continue
    win = tuple(slice(max(0, a.start - 1), a.stop + 1) for a in sl)
    sub = ids[win]; lb, k = ndi.label(sub == i, CROSS)
    if k <= 1: continue
    sz = ndi.sum(sub == i, lb, range(1, k + 1)); keep = int(np.argmax(sz)) + 1
    for j in range(1, k + 1):
        if j == keep or sz[j - 1] >= 30: continue
        frag = lb == j
        ring = ndi.binary_dilation(frag, CROSS) & ~frag & repart[win]
        if ring.any(): sub[frag] = np.bincount(sub[ring]).argmax()
assert (ids[~repart] == old[~repart]).all()
assert np.isin(ids[repart], LAND).all()

# ---------------- no point where four provinces meet (only parroquia pixels may change)
def xcross(a):
    b = [a[:-1, :-1], a[:-1, 1:], a[1:, :-1], a[1:, 1:]]
    d = np.ones_like(b[0], bool)
    for i in range(4):
        for j in range(i + 1, 4): d &= b[i] != b[j]
    return np.argwhere(d)
rng = random.Random(1)
for it in range(60):
    xc = xcross(ids)
    if not len(xc): break
    for y, x in xc:
        cells = [(y, x), (y, x + 1), (y + 1, x), (y + 1, x + 1)]
        if len({ids[c] for c in cells}) < 4: continue
        land = [c for c in cells if repart[c]]
        assert len(land) >= 2
        a, b = rng.sample(land, 2); ids[a] = ids[b]
assert not len(xcross(ids))
counts = np.bincount(ids.ravel(), minlength=LAST + 1)
assert all(counts[i] >= 8 for i in LAND), [(byid[i]["name"], int(counts[i])) for i in LAND if counts[i] < 8]

# ---------------- colours, provinces.bmp, definition.csv
used = set(colour.values()) | {(0, 0, 0), (255, 255, 255)}
for i in LAND:
    if i in colour: continue
    while True:
        c = (rng.randrange(1, 255), rng.randrange(1, 255), rng.randrange(1, 255))
        if c not in used: break
    used.add(c); colour[i] = c
pal = np.zeros((LAST + 1, 3), np.uint8)
for i, c in colour.items(): pal[i] = c
Image.fromarray(pal[ids]).save(MAP / "provinces.bmp")
oldnames = {int(d[0]): d[4] for d in defs}
write(MAP / "definition.csv", "province;red;green;blue;x;x\n" + "".join(
    f"{i};{colour[i][0]};{colour[i][1]};{colour[i][2]};{byid[i]['name'] if i in byid else oldnames[i]};x\n" for i in range(1, LAST + 1)))

# ---------------- country tags (capital parroquias keep the concejo tag, Covadonga stays papal)
tags_txt = read(MOD / "common/country_tags/00_countries.txt")
tagfile = dict(re.findall(r'^([A-Z]{3}) = "countries/([^"]+)"', tags_txt, re.M))
conctag, hist = {}, {}
for c in range(1, 79):
    t = read(MOD / f"history/provinces/{next((MOD / 'history/provinces').glob(f'{c} - *.txt')).name}")
    hist[c] = t
    conctag[c] = re.search(r"^owner = (\w+)", t, re.M)[1]
newtags = (f"{L}{n:02d}" for L in "GHJPQRSU" for n in range(100))
for r in par:
    r["tag"] = conctag[r["conc"]] if r["capital"] else "PAP" if r["id"] == COV else next(newtags)
newpar = [r for r in par if not r["capital"] and r["id"] != COV]
write(MOD / "common/country_tags/00_countries.txt", tags_txt.rstrip("\n") + "\n\n# one country per parroquia (bookmark 1445.1.1)\n"
      + "".join(f'{r["tag"]} = "countries/Parroquia_{r["tag"]}.txt"\n' for r in newpar))
for k, r in enumerate(newpar):
    body = read(MOD / "common/countries" / tagfile[conctag[r["conc"]]])
    hue = (k * 0.61803398875) % 1
    import colorsys
    rgb = [int(v * 255) for v in colorsys.hsv_to_rgb(hue, 0.45 + 0.15 * (k % 4), 0.55 + 0.11 * (k % 5))]
    body = re.sub(r"^color = \{[^}]*\}", "color = { %d %d %d }" % tuple(rgb), body, flags=re.M)
    write(MOD / f"common/countries/Parroquia_{r['tag']}.txt", body)
    ct = read(next((MOD / "history/countries").glob(f"{conctag[r['conc']]} - *.txt")))
    keep = {kk: re.search(rf"^{kk} = (\w+)", ct, re.M)[1] for kk in
            ("government", "add_government_reform", "primary_culture", "religion", "technology_group")}
    write(MOD / f"history/countries/{r['tag']} - Parroquia.txt",
          "".join(f"{a} = {b}\n" for a, b in keep.items()) + f"capital = {r['id']}\nfixed_capital = {r['id']}\n")
    shutil.copyfile(MOD / f"gfx/flags/{conctag[r['conc']]}.tga", MOD / f"gfx/flags/{r['tag']}.tga")

# ---------------- province history
sea_ids = [int(v) for v in re.search(r"sea_starts = \{([^}]*)\}", read(MAP / "default.map"))[1].split()]
coastal = set(np.unique(ids[ndi.binary_dilation(np.isin(ids, sea_ids), CROSS)]).tolist())
def pick(conc, cname):
    (m,) = [r for r in par if r["conc"] == conc and r["name"] == cname]; return m
STEEL = [pick(31, "La Felguera"), pick(24, "Veriña"), pick(20, "Trasona")]
FELGUERA = STEEL[0]["id"]
dev = {}
for c in range(1, 79):
    own = [r for r in par if r["conc"] == c]
    rest = [r for r in own if not r["capital"] and r["id"] != COV]
    area = sum(int(counts[r["id"]]) for r in rest) or 1
    for k in ("base_tax", "base_production", "base_manpower"):
        total = int(re.search(rf"^{k} = (\d+)", hist[c], re.M)[1])
        cap = total if not rest else math.ceil(total / 2)
        dev[(capital_of[c]["id"], k)] = cap
        for r in rest: dev[(r["id"], k)] = max(1, round((total - cap) * int(counts[r["id"]]) / area))
for p in (MOD / "history/provinces").glob("*.txt"):
    if int(p.name.split()[0]) in byid and int(p.name.split()[0]) != COV: p.unlink()
for r in par:
    i, c = r["id"], r["conc"]
    fname = MOD / f"history/provinces/{i} - {r['name']}.txt"
    if i == COV:
        t = read(next((MOD / "history/provinces").glob(f"{COV} - *.txt")))
        write(fname, t); continue
    base = hist[c]
    conc_good = re.search(r"^trade_goods = (\w+)", base, re.M)[1]
    if r["capital"]:
        t = re.sub(r"^#.*", f"#{i} - {r['name']}", base, count=1)
        t = re.sub(r'^capital = ".*"', f'capital = "{r["name"]}"', t, flags=re.M)
        if c == 31: t = re.sub(r"add_province_triggered_modifier = felguera_\d\n", "", t)
    else:
        good = conc_good
        if good == "steel": good = "livestock"
        if good in ("fish", "orizios") and i not in coastal: good = "livestock"
        if r in STEEL: good = "steel"
        t = f"#{i} - {r['name']}\n\nowner = {conctag[c]}\ncontroller = {conctag[c]}\n"
        t += "".join(l + "\n" for l in re.findall(r"^add_core = \w+", base, re.M))
        for k in ("culture", "religion", "hre"): t += re.search(rf"^{k} = \w+", base, re.M)[0] + "\n"
        t += "".join(f"{k} = {dev[(i, k)]}\n" for k in ("base_tax", "base_production", "base_manpower"))
        t += f"trade_goods = {good}\n"
        lat = re.search(r"^latent_trade_goods = \{[^}]*\}\n", base, re.M)
        if lat: t += lat[0]
        t += f'capital = "{r["name"]}"\nis_city = yes\n'
        t += "".join(l + "\n" for l in re.findall(r"^discovered_by = \w+", base, re.M))
        if i == FELGUERA: t += "\n" + "".join(f"add_province_triggered_modifier = felguera_{n}\n" for n in (1, 2, 3))
        t += (f"\n{NEW_DATE} = {{\n\towner = {r['tag']}\n\tcontroller = {r['tag']}\n\tadd_core = {r['tag']}\n"
              f"\tremove_core = {conctag[c]}\n}}\n")
    if r["capital"]:
        for k in ("base_tax", "base_production", "base_manpower"):
            t = re.sub(rf"^{k} = \d+", f"{k} = {dev[(i, k)]}", t, flags=re.M)
    write(fname, t)
coal = MOD / "common/province_triggered_modifiers/zz_asturias_coal.txt"
write(coal, read(coal).replace("province_id = 31 }", f"province_id = {FELGUERA} }}"))

# ---------------- monuments go to the parroquia where their 3D model stands
def at(x, y_up): return int(ids[H - int(y_up), int(x)])
amb = read(MAP / "ambient_object.txt")
moved = {}
for name in ("prerromanico", "santa_cristina_de_lena", "santianes_de_pravia", "valdedios"):
    x, _, y = map(float, re.search(rf'name="{name}"\s+hidden_on_start=no\s+position=\{{\s*([\d.\- ]+)', amb)[1].split())
    moved[name] = at(x, y)
# Santianes de Pravia belongs in the parroquia of Santianes
sid = pick(51, "Santianes")["id"]
sy, sx = np.nonzero(ids == sid); k = ((sx - sx.mean()) ** 2 + (sy - sy.mean()) ** 2).argmin()
amb = re.sub(r'(name="santianes_de_pravia"\s+hidden_on_start=no\s+position=\{\s*)[\d.]+ [\d.]+ [\d.]+',
             lambda m: f"{m[1]}{sx[k]:.3f} 0.000 {H - sy[k]:.3f}", amb)
write(MAP / "ambient_object.txt", amb)
moved["santianes_de_pravia"] = sid
for f in (MOD / "common/great_projects").glob("*.txt"):
    t = read(f)
    for name, i in moved.items():
        t = re.sub(rf"(^{name} = \{{[^\n]*\n(?:[^\n]*\n){{0,3}}?\s*start = )\d+", rf"\g<1>{i}", t, flags=re.M)
    write(f, t)

# ---------------- every list of land provinces
def by_conc(c): return [r["id"] for r in par if r["conc"] == c and r["id"] != COV]
def extend(text, members):
    """In a block of ids, follow each concejo id with its other parroquias."""
    out = []
    for tok in members:
        out.append(tok)
        if 1 <= tok <= 78: out += [i for i in by_conc(tok) if i != tok]
    return out
def sub_lists(path, pattern):
    t = read(path)
    t = re.sub(pattern, lambda m: m[1] + " ".join(map(str, extend(t, [int(v) for v in m[2].split()]))) + m[3], t)
    write(path, t)
sub_lists(MAP / "area.txt", r"(_area = \{\s*)([\d ]+)(\s*\})")
sub_lists(MAP / "continent.txt", r"(europe = \{\s*)([\d ]+)(\s*\})")
sub_lists(MAP / "provincegroup.txt", r"(asturias_all = \{\s*)([\d ]+)(\s*\})")
sub_lists(MAP / "climate.txt", r"((?:mild|normal|severe)_winter = \{\s*)([\d ]+)(\s*\})")
sub_lists(MOD / "common/tradenodes/00_tradenodes.txt", r"(members=\{\s*)([\d\s]*\d)(\s*\})")

# ---------------- positions: new points for every land province, others unchanged
pt = read(MAP / "positions.txt")
blocks = {int(m[1]): m[0] for m in re.finditer(r"(?:#[^\n]*\n)?(\d+)=\{.*?\n\}\n", pt, re.S)}
assert len(blocks) == LAST_OLD
sea = np.isin(ids, sea_ids)
near_sea = ndi.binary_dilation(sea, CROSS)
slices = ndi.find_objects(ids)
for i in LAND:
    sl = slices[i - 1]; m = ids[sl] == i
    d = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]
    yy, xx = np.nonzero(m); cx, cy = xx.mean(), yy.mean()
    good = d[yy, xx] >= min(3, d.max())
    yy, xx = yy[good], xx[good]
    k = ((xx - cx) ** 2 + (yy - cy) ** 2).argmin()
    x, y = float(xx[k] + sl[1].start), float(yy[k] + sl[0].start)
    px, py, prot = x, y, 0.0
    if i in coastal:
        y0, x0 = max(0, sl[0].start - 2), max(0, sl[1].start - 2)
        win = ids[y0:sl[0].stop + 2, x0:sl[1].stop + 2]
        s = sea[y0:sl[0].stop + 2, x0:sl[1].stop + 2] & ndi.binary_dilation(win == i, CROSS)
        sy, sx = np.nonzero(s)
        k = ((sx + x0 - x) ** 2 + (sy + y0 - y) ** 2).argmin(); px, py = float(sx[k] + x0), float(sy[k] + y0)
        ly, lx = np.nonzero(ids[int(py) - 3:int(py) + 4, int(px) - 3:int(px) + 4] == i)
        if len(ly): prot = math.atan2(ly.mean() - 3, -(lx.mean() - 3))
    Y = H - y
    p = [x, Y, x + 1, Y - 1, x, Y + 2, px + 0.5, H - py - 0.5, x, Y, x - 1, Y - 1, 0, 0]
    blocks[i] = (f"#{byid[i]['name']}\n{i}={{\n\tposition={{\n\t\t" + " ".join(f"{v:.3f}" for v in p) +
                 f" \n\t}}\n\trotation={{\n\t\t0.000 0.000 0.000 {prot:.3f} 0.000 0.000 0.000 \n\t}}\n\theight={{\n\t\t"
                 "0.000 0.000 1.000 0.000 0.000 0.000 0.000 \n\t}\n}\n")
write(MAP / "positions.txt", "".join(blocks[i] for i in sorted(blocks)))

# ---------------- straits: same coordinates, now between the parroquias under their ends
rows = read(MAP / "adjacencies.csv").splitlines()
for n, line in enumerate(rows[1:], 1):
    f = line.split(";")
    if f[0] == "-1": continue
    for col, xi, yi in ((0, 4, 5), (1, 6, 7)):
        c = int(f[col]); m = np.isin(ids, by_conc(c))
        yy, xx = np.nonzero(m); k = ((xx - int(f[xi])) ** 2 + (yy - (H - int(f[yi]))) ** 2).argmin()
        f[col] = str(ids[yy[k], xx[k]])
    rows[n] = ";".join(f)
write(MAP / "adjacencies.csv", "\n".join(rows) + "\n")

# ---------------- localisation
lp = MOD / "localisation/replace/asturias_universalis_l_english.yml"
loc = lp.read_text(encoding="utf-8-sig")
for r in par:
    if r["id"] <= 78 or r["id"] == COV:
        loc = re.sub(rf'^ PROV{r["id"]}:0 ".*"', f' PROV{r["id"]}:0 "{r["name"]}"', loc, flags=re.M)
adj = {c: re.search(rf'^ {conctag[c]}_ADJ:0 "(.*)"', loc, re.M)[1] for c in range(1, 79)}
loc = loc.rstrip("\n") + "\n"
for r in newpar:
    loc += f' PROV{r["id"]}:0 "{r["name"]}"\n {r["tag"]}:0 "{r["name"]}"\n {r["tag"]}_ADJ:0 "{adj[r["conc"]]}"\n'
loc += ' ASTURIAS_PARROQUIES_NAME:0 "Parroquies d\'Asturies"\n ASTURIAS_PARROQUIES_DESC:0 "Every parroquia of Asturias stands on its own."\n'
loc = re.sub(r'^ ASTURIAS_2026_DESC:0 ".*"', ' ASTURIAS_2026_DESC:0 "The 78 concejos of Asturias, each ruling its parroquias."', loc, flags=re.M)
lp.write_text("\ufeff" + loc, encoding="utf-8", newline="\n")

# ---------------- second bookmark
def capt(c): return conctag[c]
write(MOD / "common/bookmarks/asturias_parroquies.txt",
      'bookmark = {\n\tname = "ASTURIAS_PARROQUIES_NAME"\n\tdesc = "ASTURIAS_PARROQUIES_DESC"\n\tdate = ' + NEW_DATE +
      "\n\n\tcenter = 44\n\n" + "".join(f"\tcountry = {capt(c)}\n" for c in (44, 24, 4, 31, 37, 11, 73, 36)) +
      "\n" + "".join(f"\teasy_country = {capt(c)}\n" for c in (44, 24, 31)) + "}\n")

with open(ROOT / "data/processed/parroquias.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["province_id", "code", "parroquia", "concejo_id", "capital", "tag", "pixels"])
    for r in sorted(par, key=lambda r: r["id"]):
        w.writerow([r["id"], r["code"], r["name"], r["conc"], int(r["capital"]), r["tag"], int(counts[r["id"]])])
print("last id", LAST, "| new tags", len(newpar))
print("polygon coverage per concejo: min %.3f median %.3f" % (min(iou.values()), float(np.median(list(iou.values())))))
print("grown to minimum size:", len(grown), grown)
print("smallest:", sorted((int(counts[i]), byid[i]["name"]) for i in LAND)[:8])
print("monuments:", {k: byid[v]["name"] for k, v in moved.items()}, "| felguera", FELGUERA)
print("capitals:", [capital_of[c]["name"] for c in range(1, 79)])

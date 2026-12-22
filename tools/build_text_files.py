#!/usr/bin/env python3
"""Generate the text/data layer of the mod from data/processed/provinces_78.csv and the map bitmaps.
Usage: python3 -I tools/build_text_files.py [VANILLA_FORMAT_DIR]
VANILLA_FORMAT_DIR (optional, git-ignored copy of vanilla map text files) supplies seasons.txt and reference/vanilla/terrain.txt.
Writes map/*.txt, map/trees.bmp, map/world_normal.bmp, map/terrain/colormap_*.dds, common/, history/, localisation/.
"""
import csv, re, sys, math, colorsys, unicodedata, pathlib, struct
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
VAN = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("/tmp/u/claudio")
BOM = "\ufeff"
def w(path, text, enc="utf-8"):
    p = MOD / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding=enc, newline="\n")
def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")

rows = list(csv.DictReader(open(ROOT / "data/processed/provinces_78.csv", encoding="utf-8")))
N = len(rows); SEA = list(range(79, 84)); WASTE = list(range(84, 92)); LAST = 91
# ---- decode provinces.bmp
img = np.array(Image.open(MAP / "provinces.bmp").convert("RGB")); H, W, _ = img.shape
key = (img[..., 0].astype(np.int32) << 16) | (img[..., 1].astype(np.int32) << 8) | img[..., 2]
col = {}
for i in range(1, LAST + 1): col[((i * 67) % 256 << 16) | ((i * 131) % 256 << 8) | ((i * 193) % 256)] = i
lut = {k: v for k, v in col.items()}
ids = np.zeros((H, W), np.int32)
for k, v in lut.items(): ids[key == k] = v
assert (ids > 0).all()
sea_mask = np.isin(ids, SEA); land_mask = (ids >= 1) & (ids <= 78)

# ---- tags: 3 letters, unique, derived from the concejo name
tags, used = {}, {"REB", "PIR", "NAT"}
for r in rows:
    base = slug(r["concejo"]).replace("_", "").upper()
    cands = [base[:3]] + [base[0] + base[i] + base[j] for i in range(1, len(base)) for j in range(i + 1, len(base))]
    for c in cands:
        if len(c) == 3 and c.isalpha() and c not in used: used.add(c); tags[int(r["province_id"])] = c; break
    else: raise SystemExit("no tag for " + r["concejo"])
names = {int(r["province_id"]): r["concejo"] for r in rows}
sl = {i: slug(n) for i, n in names.items()}

# ---- map files
w("map/continent.txt", "europe = {\n\t" + " ".join(str(i) for i in range(1, 79)) + "\n}\n")
areas = "".join(f"{sl[i]}_area = {{\n\t{i}\n}}\n\n" for i in range(1, 79))
w("map/area.txt", "# One area per concejo for now (comarca grouping = open decision D7)\n\n"
  "cantabrian_sea_area = {\n\t" + " ".join(map(str, SEA)) + "\n}\n\n" + areas)
w("map/region.txt", "random_new_world_region = {\n}\n\nasturias_region = {\n\tareas = {\n" + "".join(f"\t\t{sl[i]}_area\n" for i in range(1, 79)) + "\t}\n}\n\n"
  "cantabrian_sea_region = {\n\tareas = {\n\t\tcantabrian_sea_area\n\t}\n}\n")
w("map/superregion.txt", "asturias_superregion = {\n\tasturias_region\n\tcantabrian_sea_region\n}\n")
w("map/provincegroup.txt", "")
w("map/adjacencies.csv", "From;To;Type;Through;start_x;start_y;stop_x;stop_y;Comment\n-1;-1;;-1;-1;-1;-1;-1;-1\n", "latin-1")
w("map/ambient_object.txt", "")
w("map/trade_winds.txt", "# province id = rotation in degrees (none for now)\n")
if (VAN / "seasons.txt").exists(): w("map/seasons.txt", (VAN / "seasons.txt").read_text(encoding="latin-1"))
# terrain.txt: vanilla definitions with every terrain_override emptied
tv = ROOT / "reference/vanilla/terrain.txt"
if tv.exists():
    t = re.sub(r"terrain_override\s*=\s*\{[^{}]*\}", "terrain_override = { }", tv.read_text(encoding="latin-1"))
    w("map/terrain.txt", t, "latin-1")
else: print("skip terrain.txt (no reference/vanilla/terrain.txt; committed copy kept)")

# ---- positions.txt (EU4 y axis is bottom-up)
dist_sea = ndi.distance_transform_edt(~sea_mask)
def inside_point(i):
    m = ids == i; yy, xx = np.nonzero(m); cx, cy = xx.mean(), yy.mean()
    d = (xx - cx) ** 2 + (yy - cy) ** 2; k = d.argmin(); return float(xx[k]), float(yy[k])
out = []
for i in range(1, LAST + 1):
    x, y = inside_point(i); Y = H - y
    px, py, prot = x, y, 0.0
    if i <= 78:
        m = (ids == i) & (dist_sea <= 1.5)
        if m.any():
            yy, xx = np.nonzero(m); k = ((xx - x) ** 2 + (yy - y) ** 2).argmin(); px, py = float(xx[k]), float(yy[k])
            sy, sx = np.nonzero(sea_mask[max(0, int(py) - 3):int(py) + 4, max(0, int(px) - 3):int(px) + 4])
            if len(sy):
                dx = sx.mean() + max(0, int(px) - 3) - px; dy = -(sy.mean() + max(0, int(py) - 3) - py); prot = math.atan2(dy, dx)
    nm = names.get(i, "Cantabrian Sea" if i in SEA else "Wasteland")
    p = [x, Y, x + 3, Y - 3, x, Y + 4, px, H - py, x, Y, x - 3, Y - 3, 0, 0]
    out.append(f"#{nm}\n{i}={{\n\tposition={{\n\t\t" + " ".join(f"{v:.3f}" for v in p) + " \n\t}\n\trotation={\n\t\t"
               f"0.000 0.000 0.000 {prot:.3f} 0.000 0.000 0.000 \n\t}}\n\theight={{\n\t\t0.000 0.000 1.000 0.000 0.000 0.000 0.000 \n\t}}\n}}\n")
w("map/positions.txt", "".join(out), "latin-1")

# ---- trees.bmp (quarter resolution, indexed): woods on mid-altitude land, noise-broken. First pass, no land-cover data yet.
hm = np.array(Image.open(MAP / "heightmap.bmp").convert("L")).astype(float)
ter = np.array(Image.open(MAP / "terrain.bmp"))
rng = np.random.default_rng(3)
noise = ndi.gaussian_filter(rng.random((H, W)), 6); noise = (noise - noise.min()) / np.ptp(noise)
treeish = land_mask & (ter != 6) & (hm < 200) & (noise > 0.42)
tr = np.zeros((H // 4, W // 4), np.uint8)
tr_full = treeish[::4, ::4]; tr[tr_full] = 4
tr[(~land_mask[::4, ::4])] = 0
pal = np.zeros((256, 3), np.uint8); pal[0] = (255, 255, 255); pal[3] = (0, 120, 0); pal[4] = (0, 160, 0); pal[7] = (0, 100, 60); pal[10] = (60, 160, 60)
ti = Image.fromarray(tr, "P"); ti.putpalette(pal.flatten().tolist()); ti.save(MAP / "trees.bmp")

# ---- world_normal.bmp from heightmap
hs = ndi.gaussian_filter(hm, 0.8)
gx = ndi.sobel(hs, axis=1) / 8; gy = ndi.sobel(hs, axis=0) / 8
nz = np.full_like(gx, 1.0 / 1.2); n = np.stack([-gx, gy, nz], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(MAP / "world_normal.bmp")

# ---- colormaps (uncompressed 32-bit DDS, 2560x1280 -> same size as the map)
def dds_old(path, rgb):
    h, w_, _ = rgb.shape
    bgra = np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], np.full((h, w_), 255, np.uint8)]).astype(np.uint8)
    hdr = b"DDS " + struct.pack("<7I", 124, 0x100F, h, w_, w_ * 4, 0, 1) + b"\0" * 44 + struct.pack("<2I4s4I", 32, 0x41, b"\0\0\0\0", 32, 0xFF0000, 0xFF00, 0xFF) \
          + struct.pack("<I", 0xFF000000) + struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True); open(path, "wb").write(hdr + bgra.tobytes())
def dds(path, rgb):
    """DXT1 DDS, 2048x1024 (vanilla colormap size), full mip chain down to 1x1."""
    import io
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    im = Image.fromarray(rgb, "RGB").resize((2048, 1024), Image.LANCZOS)
    levels = []; w_, h_ = im.size
    while True:
        b = io.BytesIO(); im.save(b, format="DDS", pixel_format="DXT1"); levels.append(b.getvalue()[128:])
        if w_ == 1 and h_ == 1: break
        w_, h_ = max(1, w_ // 2), max(1, h_ // 2); im = im.resize((w_, h_), Image.LANCZOS)
    hdr = b"DDS " + struct.pack("<7I", 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000, 1024, 2048, len(levels[0]), 0, len(levels)) \
          + b"\0" * 44 + struct.pack("<2I4s5I", 32, 0x4, b"DXT1", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x401008, 0, 0, 0, 0)
    assert len(hdr) == 128
    open(path, "wb").write(hdr + b"".join(levels))
base = np.zeros((H, W, 3), np.float32)
for idx, c in {0: (96, 140, 70), 1: (120, 130, 80), 23: (130, 120, 95), 6: (150, 140, 125), 15: (70, 110, 150)}.items(): base[ter == idx] = c
shade = np.clip(0.75 + (-gx + gy) * 0.02, 0.5, 1.2)[..., None]
sea_rgb = np.zeros((H, W, 3), np.float32); sea_rgb[:] = (60, 100, 140)
for season, tint in {"spring": (1.0, 1.05, 0.95), "summer": (1.05, 1.02, 0.9), "autumn": (1.15, 0.95, 0.8), "winter": (1.1, 1.1, 1.15)}.items():
    dds(MAP / "terrain" / f"colormap_{season}.dds", np.clip(base * shade * np.array(tint), 0, 255).astype(np.uint8))
dds(MAP / "terrain" / "colormap_water.dds", np.clip(sea_rgb * (1.0 + 0 * shade), 0, 255).astype(np.uint8))

# ---- tags, countries
def colour(i): r, g, b = colorsys.hsv_to_rgb((i * 0.61803) % 1, 0.55 + 0.25 * ((i * 7) % 3) / 2, 0.75 + 0.2 * ((i * 5) % 2)); return int(r * 255), int(g * 255), int(b * 255)
tagl = ['REB = "countries/Rebels.txt"', 'PIR = "countries/Pirates.txt"', 'NAT = "countries/Natives.txt"', 'PAP = "countries/Papal.txt"', ""]
tagl += [f'{tags[i]} = "countries/{sl[i]}.txt"' for i in range(1, 79)]
w("common/country_tags/00_countries.txt", "\n".join(tagl) + "\n", "latin-1")
tmpl = (ROOT / "tools/templates/country.txt").read_text(encoding="utf-8")
for i in range(1, 79):
    r, g, b = colour(i); body = tmpl.replace("@COLOR@", f"{r} {g} {b}")
    w(f"common/countries/{sl[i]}.txt", body, "latin-1")
NAMES10 = " ".join(f"Name{k}" for k in range(1, 13))
for nm, c in (("Rebels", (128, 128, 128)), ("Pirates", (30, 30, 30)), ("Natives", (200, 200, 200)), ("Papal", (255, 230, 120))):
    mn = '"Juan #0" = 1 "Pedro #0" = 1' if nm != "Rebels" else ""
    w(f"common/countries/{nm}.txt", f"graphical_culture = westerngfx\n\ncolor = {{ {c[0]} {c[1]} {c[2]} }}\n\nrevolutionary_colors = {{ 15 0 8 }}\n\nhistorical_idea_groups = {{\n}}\n\nhistorical_units = {{\n\twestern_medieval_infantry\n}}\n\nmonarch_names = {{\n\t{mn}\n}}\n\nleader_names = {{\n\tAlfa Beta Gamma Delta Epsilon Zeta Eta Theta Iota Kappa Lambda Mu\n}}\n\nship_names = {{\n\tAlfa Beta Gamma Delta Epsilon Zeta Eta Theta Iota Kappa Lambda Mu\n}}\n\narmy_names = {{\n\t\"Army of $PROVINCE$\"\n}}\n\nfleet_names = {{\n\t\"Fleet of $PROVINCE$\"\n}}\n", "latin-1")
w("history/countries/PAP - Papal.txt", "government = theocracy\nprimary_culture = oviedo\nreligion = catholic\ntechnology_group = western\ncapital = 44\n", "latin-1")
for i in range(1, 79):
    w(f"history/countries/{tags[i]} - {sl[i]}.txt", f"government = monarchy\nadd_government_reform = feudalism_reform\nprimary_culture = {sl[i]}\nreligion = catholic\ntechnology_group = western\ncapital = {i} #{names[i]}\n", "latin-1")

# ---- provinces history (development scaled from 2026 population; first-pass placeholder values)
pops = {int(r["province_id"]): int(r["pop_2026"]) for r in rows}
for i in range(1, 79):
    d = max(3, int(round(math.sqrt(pops[i]) / 6)))       # sqrt scaling: Gijon ~ 50, Pesoz 3
    tx = max(1, d // 3 + d % 3); pr = max(1, d // 3); mp = max(1, d - tx - pr)
    w(f"history/provinces/{i} - {names[i]}.txt",
      f"#{i} - {names[i]}\n\nowner = {tags[i]}\ncontroller = {tags[i]}\nadd_core = {tags[i]}\nculture = {sl[i]}\nreligion = catholic\nhre = no\n"
      f"base_tax = {tx}\nbase_production = {pr}\nbase_manpower = {mp}\ntrade_goods = livestock\ncapital = \"{names[i]}\"\nis_city = yes\n"
      f"discovered_by = western\ndiscovered_by = eastern\ndiscovered_by = muslim\ndiscovered_by = ottoman\n", "latin-1")

# ---- cultures: one Asturian group, one culture per concejo
male = "Alfonso Fernando Sancho Ramiro Juan Felipe Carlos Enrique Pedro Alonso Álvaro Bernardo Diego Domingo Esteban García Gonzalo Lope Miguel Nuño Rodrigo Tomás Pelayo Favila Silo Mauregato Bermudo Ordoño Froila"
female = "Isabel Juana María Urraca Jimena Leonor Sancha Teresa Mencía Elvira Munia Gaudiosa"
dyn = '"de Valdés" "de Miranda" "de Quirós" "de Navia" "de Bernaldo" "de Llano" "de Argüelles" "de Cienfuegos" "de Carreño" "de Solís" "de Valdés-Salas" "de Tineo" "de Lena" "de Estrada"'
cl = "asturian = {\n\tgraphical_culture = westerngfx\n\n\tmale_names = { " + male + " }\n\tfemale_names = { " + female + " }\n\tdynasty_names = { " + dyn + " }\n\n"
for i in range(1, 79):
    cl += f"\t{sl[i]} = {{\n\t\tprimary = {tags[i]}\n\t\tcountry = {{ }}\n\t\tprovince = {{ }}\n\t}}\n"
cl += "}\n"
w("common/cultures/00_cultures.txt", cl, "latin-1")

# ---- trade node: a single node holding everything
# two trade nodes (land -> sea end node) so the trade graph has at least one link
_pair = {}
for dy, dx in ((0, 1), (1, 0)):
    A = ids[: H - dy, : W - dx]; B = ids[dy:, dx:]
    m = (A != B) & (land_mask[: H - dy, : W - dx] & sea_mask[dy:, dx:])
    for a_ in A[m]: pass
    for a_, b_ in zip(A[m].tolist(), B[m].tolist()): _pair[(a_, b_)] = _pair.get((a_, b_), 0) + 1
    m = (A != B) & (sea_mask[: H - dy, : W - dx] & land_mask[dy:, dx:])
    for a_, b_ in zip(B[m].tolist(), A[m].tolist()): _pair[(a_, b_)] = _pair.get((a_, b_), 0) + 1
(_land, _sea), _ = max(_pair.items(), key=lambda kv: kv[1])
def _cen(i):
    yy, xx = np.nonzero(ids == i); return float(xx.mean()), float(H - yy.mean())
_lx, _ly = _cen(_land); _sx, _sy = _cen(_sea); _mx, _my = (_lx + _sx) / 2, (_ly + _sy) / 2
_land_members = " ".join(str(i) for i in range(1, 79)); _sea_members = " ".join(str(i) for i in SEA)
w("common/tradenodes/00_tradenodes.txt",
  f"asturias_node={{\n\tlocation={_land}\n\tcolor={{\n\t\t57 168 220 \n\t}}\n\toutgoing={{\n\t\tname=\"cantabrian_node\"\n\t\tpath={{\n\t\t\t{_land} {_sea} \n\t\t}}\n\t\tcontrol={{\n\t\t\t{_lx:.6f} {_ly:.6f} {_mx:.6f} {_my:.6f} {_sx:.6f} {_sy:.6f} \n\t\t}}\n\t}}\n\tmembers={{\n\t\t{_land_members} \n\t}}\n}}\n"
  f"cantabrian_node={{\n\tlocation={_sea}\n\tcolor={{\n\t\t30 90 160 \n\t}}\n\tmembers={{\n\t\t{_sea_members} \n\t}}\n\tend=yes\n}}\n")
print("trade nodes: land", _land, "sea", _sea)

# ---- localisation
loc = [BOM + "l_english:"]
for i in range(1, 79):
    loc += [f' PROV{i}:0 "{names[i]}"', f' {sl[i]}_area:0 "{names[i]}"', f' {tags[i]}:0 "{names[i]}"', f' {tags[i]}_ADJ:0 "{names[i]}"', f' {sl[i]}:0 "{names[i]}"']
for i in SEA: loc.append(f' PROV{i}:0 "Cantabrian Sea {i - 78}"')
for i in WASTE: loc.append(f' PROV{i}:0 "Wasteland {i - 83}"')
loc += [' cantabrian_sea_area:0 "Cantabrian Sea"', ' asturias_region:0 "Asturias"', ' cantabrian_sea_region:0 "Cantabrian Sea"', ' asturias_superregion:0 "Asturias"',
        ' asturian:0 "Asturian"', ' asturias_node:0 "Asturias"', ' cantabrian_node:0 "Cantabrian Sea"', ' PAP:0 "Holy See"', ' PAP_ADJ:0 "Papal"', ' REB:0 "Rebels"', ' PIR:0 "Pirates"', ' NAT:0 "Natives"', ' REB_ADJ:0 "Rebel"', ' PIR_ADJ:0 "Pirate"', ' NAT_ADJ:0 "Native"']
(MOD / "localisation").mkdir(parents=True, exist_ok=True)
(MOD / "localisation/asturias_universalis_l_english.yml").write_text("\n".join(loc) + "\n", encoding="utf-8", newline="\n")
print("tags", len(tags), "| provinces history", N, "| first tags:", [tags[i] for i in range(1, 9)])

# ---- religions: vanilla file with Rome / Mecca / holy sites moved onto province 44 (Oviedo)
rel = pathlib.Path("/mnt/user-data/uploads/ce0eb618-00_religion.txt")
for cand in (ROOT / "reference/vanilla/00_religion.txt", rel):
    if cand.exists():
        r = cand.read_text(encoding="utf-8")
        r = re.sub(r"center_of_religion = \d+", "center_of_religion = 44", r)
        r = re.sub(r"seat_of_papacy = \d+", "seat_of_papacy = 44", r)
        r = re.sub(r"\n\s*holy_sites = \{[^{}]*\}", "", r)
        w("common/religions/00_religion.txt", r, "latin-1" if False else "utf-8"); print("religion patched from", cand); break

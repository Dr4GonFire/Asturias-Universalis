#!/usr/bin/env python3
"""Generate the text/data layer of the mod from data/processed/provinces_78.csv and the map bitmaps.
Usage: python3 -I tools/build_text_files.py [VANILLA_FORMAT_DIR]
VANILLA_FORMAT_DIR (optional, git-ignored copy of vanilla map text files) supplies seasons.txt and reference/vanilla/terrain.txt.
Writes map/*.txt, map/trees.bmp, map/world_normal.bmp, map/terrain/colormap_*.dds, common/, history/, localisation/.
"""
import csv, re, sys, math, colorsys, unicodedata, pathlib, struct
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import concejo_data as CD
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
N = len(rows); SEA = list(range(79, 84)); WASTE = [84, 85, 86]; COV = 87; LAST = 87
# ---- decode provinces.bmp
img = np.array(Image.open(MAP / "provinces.bmp").convert("RGB")); H, W, _ = img.shape
key = (img[..., 0].astype(np.int32) << 16) | (img[..., 1].astype(np.int32) << 8) | img[..., 2]
col = {}
for i in range(1, LAST + 1): col[((i * 67) % 256 << 16) | ((i * 131) % 256 << 8) | ((i * 193) % 256)] = i
lut = {k: v for k, v in col.items()}
ids = np.zeros((H, W), np.int32)
for k, v in lut.items(): ids[key == k] = v
assert (ids > 0).all()
sea_mask = np.isin(ids, SEA); land_mask = ((ids >= 1) & (ids <= 78)) | (ids == COV)

# ---- tags: 3 letters, unique, derived from the concejo name
tags, used = {}, {"REB", "PIR", "NAT"}
for r in rows:
    base = slug(r["concejo"]).replace("_", "").upper()
    cands = [base[:3]] + [base[0] + base[i] + base[j] for i in range(1, len(base)) for j in range(i + 1, len(base))]
    for c in cands:
        if len(c) == 3 and c.isalpha() and c not in used: used.add(c); tags[int(r["province_id"])] = c; break
    else: raise SystemExit("no tag for " + r["concejo"])
names = {int(r["province_id"]): r["concejo"] for r in rows}
sl = {i: slug(n) for i, n in names.items()}           # slug of the concejo (areas, localisation keys)
names[COV] = "Covadonga"; sl[COV] = "covadonga"
cult = {i: slug(CD.DEMONYM[names[i]]) for i in range(1, 79)}   # culture key = slug of the demonym
cult_name = {i: CD.DEMONYM[names[i]] for i in range(1, 79)}
fname = {i: CD.ascii_name(names[i]) for i in range(1, 79)}     # "Cangas de Onis"
tags[15] = "CSO"                                      # CAS is Castile
CASTILIAN = {46, 47, 55}
# start from clean country dirs so old lowercase file names do not linger
for d_ in ("common/countries", "history/countries"):
    for f_ in (MOD / d_).glob("*.txt"): f_.unlink()

# ---- map files
w("map/continent.txt", "europe = {\n\t" + " ".join(str(i) for i in list(range(1, 79)) + WASTE + [COV]) + "\n}\n")
areas = "".join(f"{sl[i]}_area = {{\n\t{i}\n}}\n\n" for i in list(range(1, 79)) + [COV])
w("map/area.txt", "# One area per concejo for now (comarca grouping = open decision D7)\n\n"
  "cantabrian_sea_area = {\n\t" + " ".join(map(str, SEA)) + "\n}\n\n" + areas
  + "# Impassable neighbours: every province needs an area\nneighbour_wasteland_area = {\n\t" + " ".join(map(str, WASTE)) + "\n}\n")
w("map/region.txt", "random_new_world_region = {\n}\n\nasturias_region = {\n\tareas = {\n" + "".join(f"\t\t{sl[i]}_area\n" for i in list(range(1, 79)) + [COV]) + "\t\tneighbour_wasteland_area\n\t}\n}\n\n"
  "cantabrian_sea_region = {\n\tareas = {\n\t\tcantabrian_sea_area\n\t}\n}\n")
w("map/superregion.txt", "asturias_superregion = {\n\tasturias_region\n\tcantabrian_sea_region\n}\n")
w("map/provincegroup.txt", "# Province groups (vanilla/Anbennar ship many; one trivial group so the file is not empty)\nasturias_all = {\n\t" + " ".join(str(i) for i in list(range(1, 79)) + [COV]) + "\n}\n")
w("map/adjacencies.csv", "From;To;Type;Through;start_x;start_y;stop_x;stop_y;Comment\n-1;-1;;-1;-1;-1;-1;-1;-1\n", "latin-1")
w("map/ambient_object.txt", "type={\n\ttype=\"eagle\"\n\tuse_animation=yes\n\tscale=0.300000\n\ttime_duration=300.000000\n\tobject={\n\t\tname=\"Eagle_Asturias\"\n\t\thidden_on_start=no\n\t\tposition={\n\t\t\t3808.000 15.000 1024.000 \n\t\t}\n\t\trotation={\n\t\t\t0.000 45.000 0.000 \n\t\t}\n\t}\n}\n" +
  'type={\n\ttype="covadonga_basilica_entity"\n\tuse_animation=no\n\tscale=0.800000\n\ttime_duration=300.000000\n\tobject={\n\t\tname="basilica_de_santa_maria_la_real_de_covadonga"\n\t\thidden_on_start=no\n\t\tposition={\n\t\t\t3826.000 0.000 983.000 \n\t\t}\n\t\trotation={\n\t\t\t0.000 0.000 0.000 \n\t\t}\n\t}\n}\n')
w("map/trade_winds.txt", "# province id = rotation in degrees, 0 is pointing right, then ccw\n79 = 180\n80 = 180\n81 = 180\n82 = 180\n83 = 180\n")
if (VAN / "seasons.txt").exists(): w("map/seasons.txt", (VAN / "seasons.txt").read_text(encoding="latin-1"))
# terrain.txt: vanilla definitions with every terrain_override emptied
tv = ROOT / "reference/vanilla/terrain.txt"
if tv.exists():
    t = re.sub(r"terrain_override\s*=\s*\{[^{}]*\}", "terrain_override = { }", tv.read_text(encoding="latin-1"))
    w("map/terrain.txt", t, "latin-1")
else: print("skip terrain.txt (no reference/vanilla/terrain.txt; committed copy kept)")

# ---- positions.txt (EU4 y axis is bottom-up)
def inside_point(i):
    m = ids == i; yy, xx = np.nonzero(m); cx, cy = xx.mean(), yy.mean()
    d = (xx - cx) ** 2 + (yy - cy) ** 2; k = d.argmin(); return float(xx[k]), float(yy[k])
out = []
for i in range(1, LAST + 1):
    x, y = inside_point(i); Y = H - y
    px, py, prot = x, y, 0.0
    if i not in SEA:
        # the port marker of a coastal province goes on the sea pixel beside its coast, as in EU40K
        m = sea_mask & ndi.binary_dilation(ids == i, ndi.generate_binary_structure(2, 1))
        if m.any():
            yy, xx = np.nonzero(m); k = ((xx - x) ** 2 + (yy - y) ** 2).argmin(); px, py = float(xx[k]), float(yy[k])
            sy, sx = np.nonzero((ids == i)[max(0, int(py) - 3):int(py) + 4, max(0, int(px) - 3):int(px) + 4])
            if len(sy):
                dx = sx.mean() + max(0, int(px) - 3) - px; dy = -(sy.mean() + max(0, int(py) - 3) - py); prot = math.atan2(-dy, -dx)   # faces away from the land
    nm = names.get(i, "Cantabrian Sea" if i in SEA else {84: "Galicia", 85: "Cantabria", 86: "Castilla y Leon"}.get(i))
    p = [x, Y, x + 3, Y - 3, x, Y + 4, px + 0.5, H - py - 0.5, x, Y, x - 3, Y - 3, 0, 0]
    out.append(f"#{nm}\n{i}={{\n\tposition={{\n\t\t" + " ".join(f"{v:.3f}" for v in p) + " \n\t}\n\trotation={\n\t\t"
               f"0.000 0.000 0.000 {prot:.3f} 0.000 0.000 0.000 \n\t}}\n\theight={{\n\t\t0.000 0.000 1.000 0.000 0.000 0.000 0.000 \n\t}}\n}}\n")
w("map/positions.txt", "".join(out), "latin-1")

# ---- trees.bmp (75/256 of the map size like vanilla, indexed): woods on mid-altitude land, noise-broken. First pass, no land-cover data yet.
hm = np.array(Image.open(MAP / "heightmap.bmp").convert("L")).astype(float)
ter = np.array(Image.open(MAP / "terrain.bmp"))
rng = np.random.default_rng(3)
noise = ndi.gaussian_filter(rng.random((H, W)), 6); noise = (noise - noise.min()) / np.ptp(noise)
treeish = land_mask & (ter != 6) & (hm < 200) & (noise > 0.42)
tr = np.zeros((H // 4, W // 4), np.uint8)
tr_full = treeish[::4, ::4]; tr[tr_full] = 4
tr[(~land_mask[::4, ::4])] = 0
pal = [int(v) for v in (ROOT / "data/raw/trees_palette.txt").read_text().split()]   # palette of the trees.bmp in EU40K
ti = Image.fromarray(tr, "P").resize((W * 75 // 256, H * 75 // 256), Image.NEAREST); ti.putpalette(pal); ti.save(MAP / "trees.bmp")

# ---- world_normal.bmp from heightmap
hs = ndi.gaussian_filter(hm, 0.8)
gx = ndi.sobel(hs, axis=1) / 8; gy = ndi.sobel(hs, axis=0) / 8
nz = np.full_like(gx, 1.0 / 1.2); n = np.stack([-gx, gy, nz], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS).save(MAP / "world_normal.bmp")

# ---- colormaps
def bc1(rgb):
    """BC1/DXT1 blocks for an RGB image (bounding-box endpoints, nearest of the four colours)."""
    h, w_ = rgb.shape[:2]
    a = np.pad(rgb, ((0, -h % 4), (0, -w_ % 4), (0, 0)), "edge").astype(np.int32)
    b = a.reshape(a.shape[0] // 4, 4, a.shape[1] // 4, 4, 3).swapaxes(1, 2).reshape(-1, 16, 3)
    def to565(c): return ((c[:, 0] * 31 + 127) // 255 << 11) | ((c[:, 1] * 63 + 127) // 255 << 5) | ((c[:, 2] * 31 + 127) // 255)
    def from565(v): return np.stack([(v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31], 1)
    c0, c1 = to565(b.max(1)), to565(b.min(1))          # c0 >= c1; equal means a flat block, index 0
    e0, e1 = from565(c0), from565(c1)
    pal = np.stack([e0, e1, (2 * e0 + e1) // 3, (e0 + 2 * e1) // 3], 1)
    idx = ((b[:, :, None] - pal[:, None]) ** 2).sum(-1).argmin(-1)
    idx[c0 == c1] = 0
    out = np.empty(len(b), dtype=[("c0", "<u2"), ("c1", "<u2"), ("idx", "<u4")])
    out["c0"], out["c1"], out["idx"] = c0, c1, (idx.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1)
    return out.tobytes()
def colormap(path, rgb):
    """Half the default.map resolution, DXT1 with mipmaps (Map modding wiki; same format as Iberia Universalis)."""
    im = Image.fromarray(rgb, "RGB").resize((W // 2, H // 2), Image.LANCZOS)
    levels = [bc1(np.array(im))]
    while max(im.size) > 1:
        im = im.resize((max(1, im.width // 2), max(1, im.height // 2)), Image.BOX); levels.append(bc1(np.array(im)))
    hdr = b"DDS " + struct.pack("<7I", 124, 0xA1007, H // 2, W // 2, len(levels[0]), 0, len(levels)) + b"\0" * 44 \
          + struct.pack("<2I4s5I", 32, 0x4, b"DXT1", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x401008, 0, 0, 0, 0)
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True); open(path, "wb").write(hdr + b"".join(levels))
# seasonal colour maps: colour by altitude (from the heightmap), hill shading, noise; snow on high ground in winter
metres = 2650 * (np.clip(hm - 96, 0, None) / 159) ** (1 / 0.75)
rng = np.random.default_rng(5)
grain = sum(a * ndi.gaussian_filter(rng.standard_normal((H, W)), s) * s for s, a in ((12, 1.0), (3, 0.7), (1, 0.4))) * 3.5
relief = ndi.gaussian_filter(metres + grain * 25, 1.5)
shade = np.clip(0.95 + (gx + gy) * 0.035, 0.6, 1.25)[..., None]                 # light from the north-west
HEIGHTS = [0, 200, 500, 900, 1300, 1800, 2650]
PALETTES = {
    "spring": [(86, 122, 54), (76, 112, 46), (66, 98, 42), (98, 106, 60), (126, 114, 82), (142, 134, 118), (212, 214, 216)],
    "summer": [(104, 122, 56), (86, 108, 46), (74, 96, 42), (120, 110, 66), (138, 116, 82), (148, 138, 120), (172, 168, 160)],
    "autumn": [(108, 112, 54), (124, 102, 46), (130, 88, 40), (120, 94, 58), (128, 108, 82), (146, 136, 120), (206, 206, 208)],
    "winter": [(92, 104, 70), (96, 96, 68), (104, 94, 74), (130, 124, 112), (168, 168, 168), (204, 206, 212), (232, 236, 242)],
}
SNOWLINE = {"winter": 850, "spring": 1700, "autumn": 1900}                     # metres
sea_rgb = np.array((66, 96, 130), np.float32)
def water():
    depth = np.clip(ndi.distance_transform_edt(sea_mask) / 400, 0, 1)[..., None]     # darker away from the coast
    return (1 - depth) * np.array((88, 132, 152)) + depth * np.array((40, 66, 104)) + grain[..., None] * 1.5
for season, pal_ in PALETTES.items():
    rgb = np.stack([np.interp(relief, HEIGHTS, [c[k] for c in pal_]) for k in range(3)], -1)
    if season in SNOWLINE:
        snow = np.clip((relief - SNOWLINE[season] + grain * 40) / 350, 0, 1)[..., None]
        rgb = rgb * (1 - snow) + np.array((234, 238, 244)) * snow
    rgb = rgb * shade + grain[..., None] * 2.0
    rgb[sea_mask] = sea_rgb
    colormap(MAP / "terrain" / f"colormap_{season}.dds", np.clip(rgb, 0, 255).astype(np.uint8))
colormap(MAP / "terrain" / "colormap_water.dds", np.clip(water(), 0, 255).astype(np.uint8))

# ---- climate.txt: winter severity follows the average altitude of each province
core_ids = list(range(1, 79)) + [COV]
alt = dict(zip(core_ids, ndi.mean(metres, ids, core_ids)))
mild = [i for i in core_ids if alt[i] < 800]
normal = [i for i in core_ids if alt[i] >= 800]
def block(name, items=()): return f"{name} = {{\n" + ("\t" + " ".join(map(str, items)) + "\n" if items else "") + "}\n\n"
w("map/climate.txt", block("tropical") + block("arid") + block("arctic") + block("mild_winter", mild) + block("normal_winter", normal)
  + block("severe_winter") + block("impassable", WASTE) + block("mild_monsoon") + block("normal_monsoon") + block("severe_monsoon")
  + "# the whole map is north of the equator\nequator_y_on_province_image = 0\n", "latin-1")
print("winter: mild", len(mild), "| normal", len(normal))

# ---- tags, countries
def colour(i): r, g, b = colorsys.hsv_to_rgb((i * 0.61803) % 1, 0.55 + 0.25 * ((i * 7) % 3) / 2, 0.75 + 0.2 * ((i * 5) % 2)); return int(r * 255), int(g * 255), int(b * 255)
tagl = ['REB = "countries/Rebels.txt"', 'PIR = "countries/Pirates.txt"', 'NAT = "countries/Natives.txt"', 'PAP = "countries/Papal.txt"', ""]
tagl += [f'{tags[i]} = "countries/{fname[i]}.txt"' for i in range(1, 79)]
tagl += ['CAS = "countries/Castile.txt"', 'EON = "countries/Eonavia.txt"']
w("common/country_tags/00_countries.txt", "\n".join(tagl) + "\n", "latin-1")
tmpl = (ROOT / "tools/templates/country.txt").read_text(encoding="utf-8")
for i in range(1, 79):
    r, g, b = colour(i); body = tmpl.replace("@COLOR@", f"{r} {g} {b}")
    w(f"common/countries/{fname[i]}.txt", body, "latin-1")
for nm, c in (("Castile", "193 171 8"), ("Eonavia", "56 150 40")):
    w(f"common/countries/{nm}.txt", tmpl.replace("@COLOR@", c), "latin-1")
for tag, nm, c, tg, cap in (("CAS", "Castile", "castillian", "western", 46), ("EON", "Eonavia", "naviego", "eastern", 41)):
    w(f"history/countries/{tag} - {nm}.txt", f"government = monarchy\nadd_government_reform = feudalism_reform\nprimary_culture = {c}\nreligion = catholic\ntechnology_group = {tg}\ncapital = {cap}\n", "latin-1")
NAMES10 = " ".join(f"Name{k}" for k in range(1, 13))
for nm, c in (("Rebels", (128, 128, 128)), ("Pirates", (30, 30, 30)), ("Natives", (200, 200, 200)), ("Papal", (255, 230, 120))):
    mn = '"Juan #0" = 1 "Pedro #0" = 1' if nm != "Rebels" else ""
    w(f"common/countries/{nm}.txt", f"graphical_culture = westerngfx\n\ncolor = {{ {c[0]} {c[1]} {c[2]} }}\n\nrevolutionary_colors = {{ 15 0 8 }}\n\nhistorical_idea_groups = {{\n}}\n\nhistorical_units = {{\n\twestern_medieval_infantry\n}}\n\nmonarch_names = {{\n\t{mn}\n}}\n\nleader_names = {{\n\tAlfa Beta Gamma Delta Epsilon Zeta Eta Theta Iota Kappa Lambda Mu\n}}\n\nship_names = {{\n\tAlfa Beta Gamma Delta Epsilon Zeta Eta Theta Iota Kappa Lambda Mu\n}}\n\narmy_names = {{\n\t\"Army of $PROVINCE$\"\n}}\n\nfleet_names = {{\n\t\"Fleet of $PROVINCE$\"\n}}\n", "latin-1")
# Rebels, pirates and natives need a history file too (the game log reports each one that is missing)
for tag, nm in (("REB", "Rebels"), ("PIR", "Pirates"), ("NAT", "Natives")):
    w(f"history/countries/{tag} - {nm}.txt", "technology_group = western\n", "latin-1")
w("history/countries/PAP - Papal.txt", f"government = theocracy\nprimary_culture = {cult[12]}\nreligion = catholic\ntechnology_group = western\ncapital = {COV} #Covadonga\nfixed_capital = {COV} #Covadonga\n", "latin-1")
RIVAL = {tags[24]: tags[44], tags[44]: tags[24]}    # Gijon <-> Oviedo (user-set historical rivalry)
for i in range(1, 79):
    mayor = CD.MAYORS[names[i]]; first, last = CD.split_name(mayor)
    h = sum(ord(ch) for ch in mayor)
    adm, dip, mil = 2 + h % 4, 2 + (h // 4) % 4, 2 + (h // 16) % 4
    if i == 44: adm, dip, mil = 2, 2, 5                   # keep the stats the user chose for Oviedo
    fem = "\t\tfemale = yes\n" if first.split()[0] in CD.FEMALE else ""
    txt = (f"government = monarchy\nadd_government_reform = feudalism_reform\nprimary_culture = {cult[i]}\nreligion = catholic\ntechnology_group = {'eastern' if names[i] in CD.EONAVIAN else 'western'}\n"
           f"capital = {i} #{names[i]}\nfixed_capital = {i} #{names[i]}\n")
    if tags[i] in RIVAL: txt += f"historical_rival = {RIVAL[tags[i]]}\n"
    txt += (f"\n1444.11.11 = {{\n\tmonarch = {{\n\t\tname = \"{first}\"\n\t\tdynasty = \"{last}\"\n\t\tadm = {adm}\n\t\tdip = {dip}\n\t\tmil = {mil}\n"
            f"\t\tculture = {cult[i]}\n\t\treligion = catholic\n{fem}\t}}\n}}\n")
    w(f"history/countries/{tags[i]} - {fname[i]}.txt", txt, "latin-1")

# ---- provinces history (development scaled from 2026 population; first-pass placeholder values)
pops = {int(r["province_id"]): int(r["pop_2026"]) for r in rows}
for i in range(1, 79):
    d = max(3, int(round(math.sqrt(pops[i]) / 6)))       # sqrt scaling: Gijon ~ 50, Pesoz 3
    tx = max(1, d // 3 + d % 3); pr = max(1, d // 3); mp = max(1, d - tx - pr)
    w(f"history/provinces/{i} - {names[i]}.txt",
      f"#{i} - {names[i]}\n\nowner = {tags[i]}\ncontroller = {tags[i]}\nadd_core = {tags[i]}\n{'add_core = CAS' + chr(10) if i in CASTILIAN else ''}culture = {'castillian' if i in CASTILIAN else cult[i]}\nreligion = catholic\nhre = no\n"
      f"base_tax = {tx}\nbase_production = {pr}\nbase_manpower = {mp}\ntrade_goods = livestock\ncapital = \"{names[i]}\"\nis_city = yes\n"
      ("discovered_by = eastern\n" if names[i] in CD.EONAVIAN else "discovered_by = western\ndiscovered_by = muslim\ndiscovered_by = ottoman\n"), "latin-1")

w(f"history/provinces/{COV} - Covadonga.txt",
  f"#{COV} - Covadonga\n\nowner = PAP\ncontroller = PAP\nadd_core = PAP\nculture = {cult[12]}\nreligion = catholic\nhre = no\n"
  f"base_tax = 6\nbase_production = 4\nbase_manpower = 4\ntrade_goods = livestock\ncapital = \"Covadonga\"\nis_city = yes\n"
  f"discovered_by = western\ndiscovered_by = muslim\ndiscovered_by = ottoman\n", "latin-1")

# ---- cultures: Asturian and Eonavian groups, one culture per demonym
male = "Alfonso Fernando Sancho Ramiro Juan Felipe Carlos Enrique Pedro Alonso Álvaro Bernardo Diego Domingo Esteban García Gonzalo Lope Miguel Nuño Rodrigo Tomás Pelayo Favila Silo Mauregato Bermudo Ordoño Froila"
female = "Isabel Juana María Urraca Jimena Leonor Sancha Teresa Mencía Elvira Munia Gaudiosa"
dyn = '"de Valdés" "de Miranda" "de Quirós" "de Navia" "de Bernaldo" "de Llano" "de Argüelles" "de Cienfuegos" "de Carreño" "de Solís" "de Valdés-Salas" "de Tineo" "de Lena" "de Estrada"'
cl = ""
prim = {}                                               # concejos sharing a demonym share one culture
for i in range(1, 79): prim.setdefault(cult[i], i)
for group, eo in (("asturian", False), ("eonavian", True)):
    cl += group + " = {\n\tgraphical_culture = westerngfx\n\n\tmale_names = { " + male + " }\n\tfemale_names = { " + female + " }\n\tdynasty_names = { " + dyn + " }\n\n"
    for key, i in sorted(prim.items(), key=lambda kv: kv[1]):
        if (names[i] in CD.EONAVIAN) == eo: cl += f"\t{key} = {{\n\t\tprimary = {tags[i]}\n\t\tcountry = {{ }}\n\t\tprovince = {{ }}\n\t}}\n"
    cl += "}\n\n"
cl += "iberian = {\n\tgraphical_culture = latingfx\n\n\tcastillian = {\n\t\tprimary = CAS\n\t\tcountry = { }\n\t\tprovince = { }\n\t}\n}\n"
w("common/cultures/00_cultures.txt", cl.rstrip("\n") + "\n", "latin-1")

# ---- trade nodes: one per comarca, everything flows into the Musel (Gijon) end node
adj = {}
for dy, dx in ((0, 1), (1, 0)):
    A = ids[: H - dy, : W - dx]; B = ids[dy:, dx:]
    m = (A != B) & land_mask[: H - dy, : W - dx] & land_mask[dy:, dx:]
    for a_, b_ in set(zip(A[m].tolist(), B[m].tolist())): adj.setdefault(a_, set()).add(b_); adj.setdefault(b_, set()).add(a_)
def bfs(src, dst):
    prev = {src: None}; q = [src]
    while q:
        u = q.pop(0)
        if u == dst: break
        for v in sorted(adj[u]):
            if v not in prev: prev[v] = u; q.append(v)
    path = []; u = dst
    while u is not None: path.append(u); u = prev[u]
    return path[::-1]
def _cen(i):
    yy, xx = np.nonzero(ids == i); return float(xx.mean()), float(H - yy.mean())
by_name = {names[i]: i for i in range(1, 79)}
members = {k: sorted(by_name[n] for n in v[2]) for k, v in CD.COMARCAS.items()}
members["oriente"].append(COV)
members["musel"] += SEA                                  # the Cantabrian Sea belongs to the end node
assert sorted(sum((v for v in members.values()), [])) == sorted(list(range(1, 79)) + [COV] + SEA)
tn = []
for key, (title, loc, _) in CD.COMARCAS.items():
    assert loc in members[key]
    col = {"cuencas_mineras": "120 120 120", "centro": "200 160 60", "oriente": "90 170 90", "occidente": "150 100 170", "musel": "57 168 220"}[key]
    t = f"{key}_node={{\n\tlocation={loc}\n\tcolor={{\n\t\t{col} \n\t}}\n"
    if key != "musel":
        path = bfs(loc, CD.COMARCAS["musel"][1]); cs = [_cen(q) for q in path]; ctrl = []
        for j, c_ in enumerate(cs):
            ctrl.append(c_)
            if j + 1 < len(cs): ctrl.append(((c_[0] + cs[j + 1][0]) / 2, (c_[1] + cs[j + 1][1]) / 2))
        t += (f"\toutgoing={{\n\t\tname=\"musel_node\"\n\t\tpath={{\n\t\t\t{' '.join(map(str, path))} \n\t\t}}\n\t\tcontrol={{\n\t\t\t"
              + " ".join(f"{x:.6f} {y:.6f}" for x, y in ctrl) + " \n\t\t}\n\t}\n")
    t += "\tmembers={\n\t\t" + " ".join(map(str, members[key])) + " \n\t}\n" + ("\tend=yes\n" if key == "musel" else "") + "}\n"
    tn.append(t)
w("common/tradenodes/00_tradenodes.txt", "".join(tn))
print("trade nodes:", {k: len(v) for k, v in members.items()})

# ---- localisation
loc = [BOM + "l_english:"]
for i in range(1, 79):
    loc += [f' PROV{i}:0 "{names[i]}"', f' {sl[i]}_area:0 "{names[i]}"', f' {tags[i]}:0 "{names[i]}"', f' {tags[i]}_ADJ:0 "{cult_name[i]}"', f' {cult[i]}:0 "{cult_name[i]}"']
loc += [f' PROV{COV}:0 "Covadonga"', f' covadonga_area:0 "Covadonga"']
for i in SEA: loc.append(f' PROV{i}:0 "Cantabrian Sea {i - 78}"')
loc += [' PROV84:0 "Galicia"', ' PROV85:0 "Cantabria"', ' PROV86:0 "Castilla y León"']
loc += [' neighbour_wasteland_area:0 "Neighbouring Lands"', ' cantabrian_sea_area:0 "Cantabrian Sea"', ' asturias_region:0 "Asturias"', ' cantabrian_sea_region:0 "Cantabrian Sea"', ' asturias_superregion:0 "Asturias"',
        ' asturian:0 "Asturian"', ' eonavian:0 "Eonavian"', ' cuencas_mineras_node:0 "Cuencas Mineras"', ' centro_node:0 "Centro"', ' oriente_node:0 "Oriente"', ' occidente_node:0 "Occidente"', ' musel_node:0 "Musel"', ' ASTURIAS_2026_NAME:0 "Asturias (2026 data)"', ' ASTURIAS_2026_DESC:0 "Provisional 1444.11.11 start date with 2026 data: the 78 concejos of Asturias."', ' PAP:0 "Holy See"', ' PAP_ADJ:0 "Papal"', ' REB:0 "Rebels"', ' PIR:0 "Pirates"', ' NAT:0 "Natives"', ' REB_ADJ:0 "Rebel"', ' PIR_ADJ:0 "Pirate"', ' NAT_ADJ:0 "Native"']
loc += [' CAS:0 "Castile"', ' CAS_ADJ:0 "Castilian"', ' iberian:0 "Iberian"', ' castillian:0 "Castilian"', ' EON:0 "Eonavia"', ' EON_ADJ:0 "Eonavian"']
loc = list(dict.fromkeys(loc))                          # shared cultures are listed once
(MOD / "localisation/replace").mkdir(parents=True, exist_ok=True)
(MOD / "localisation/replace/asturias_universalis_l_english.yml").write_text("\n".join(loc) + "\n", encoding="utf-8", newline="\n")
print("tags", len(tags), "| provinces history", N, "| first tags:", [tags[i] for i in range(1, 9)])

# ---- religions: vanilla file with Rome / Mecca / holy sites moved onto province 92 (Covadonga)
rel = pathlib.Path("/mnt/user-data/uploads/ce0eb618-00_religion.txt")
for cand in (ROOT / "reference/vanilla/00_religion.txt", rel):
    if cand.exists():
        r = cand.read_text(encoding="utf-8")
        r = re.sub(r"center_of_religion = \d+", "center_of_religion = 87", r)
        r = re.sub(r"seat_of_papacy = \d+", "seat_of_papacy = 87", r)
        r = re.sub(r"\n\s*holy_sites = \{[^{}]*\}", "", r)
        w("common/religions/00_religion.txt", r, "latin-1" if False else "utf-8"); print("religion patched from", cand); break

#!/usr/bin/env python3
"""One-off: remove the Cares lake and strait, sink every river into a wide water channel, add La Colladona (88).

The channels are terrain below sea level (heightmap) only: provinces.bmp keeps them as concejo land, so nothing is cut
off and armies cross them as before. rivers.bmp still gives the river-crossing penalty.
La Colladona is an uncolonised province covering the Aller-Laviana border, with the only strait of the map through it.

Usage: python3 -I tools/add_channels_colladona.py   (refuses to run twice; needs the git history for commit a19c562)
"""
import io, pathlib, re, runpy, struct, subprocess
import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
Image.MAX_IMAGE_PIXELS = None
BEFORE = "a19c562"                      # last commit without the Cares lake
NEW, NAME, ALLER, LAVIANA = 88, "La Colladona", 2, 32
SEA = list(range(79, 84))
HALF, BAND = 5, 16                      # channel half width (the old strait's), half width of La Colladona
X0, Y1, RES = 580478.0, 4867994.5, 62.5
CROSS = ndi.generate_binary_structure(2, 1)
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)

def parse_bmp(b):
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18); n = struct.unpack_from("<H", b, 28)[0] // 8
    a = np.frombuffer(b, np.uint8, offset=off, count=(w * n + 3) // 4 * 4 * h).reshape(h, -1)[::-1, :w * n]
    return (a if n == 1 else a.reshape(h, w, n)).copy(), b[:off]
def read_bmp(p): return parse_bmp(p.read_bytes())
def old_bmp(name):
    return parse_bmp(subprocess.check_output(["git", "-C", str(ROOT), "show", f"{BEFORE}:{(MAP / name).relative_to(ROOT).as_posix()}"]))[0]
def write_bmp(p, a, head):
    data = np.pad(a.reshape(a.shape[0], -1)[::-1], ((0, 0), (0, -(a.size // a.shape[0]) % 4))).tobytes()
    p.write_bytes(head + data)
def text(p): return p.read_bytes().decode("utf-8", "surrogateescape")
def save(p, t): p.write_bytes(t.encode("utf-8", "surrogateescape"))
def sub(p, pattern, repl, count=1):
    t, k = re.subn(pattern, repl, text(p)); assert k == count, (p.name, pattern, k); save(p, t)
def ids_of(bgr):
    ids = np.zeros(bgr.shape[:2], np.int32)
    for i in range(1, NEW + 1): ids[(bgr == rgb(i)[::-1]).all(-1)] = i
    assert (ids > 0).all()
    return ids

if "Cares" not in text(MAP / "definition.csv"): raise SystemExit("already applied")

# ---- remove the lake: its pixels, relief and terrain go back to what they were
prov, phead = read_bmp(MAP / "provinces.bmp")
ids = ids_of(prov); H, W = ids.shape
lake = ids == NEW
ids[lake] = ids_of(old_bmp("provinces.bmp"))[lake]
ring = (ndi.distance_transform_edt(~lake) <= 20) & (lake | np.isin(ids, [8, 46]))
hm, hhead = read_bmp(MAP / "heightmap.bmp"); ter, thead = read_bmp(MAP / "terrain.bmp")
hm[ring] = old_bmp("heightmap.bmp")[ring]; ter[ring] = old_bmp("terrain.bmp")[ring]
sea = np.isin(ids, SEA)

# ---- La Colladona
a, l = ids == ALLER, ids == LAVIANA
border = a & ndi.binary_dilation(l, CROSS)
col = (a | l) & (ndi.distance_transform_edt(~border) <= BAND)
lab, n = ndi.label(col, CROSS); col = lab == 1 + np.argmax(ndi.sum(col, lab, range(1, n + 1)))
ids[col] = NEW
for pid in (ALLER, LAVIANA):                                  # no cut-off scraps
    lab, n = ndi.label(ids == pid, CROSS)
    keep = 1 + np.argmax(ndi.sum(ids == pid, lab, range(1, n + 1)))
    ids[(lab > 0) & (lab != keep)] = NEW
def crossings():
    q = np.stack([ids[:-1, :-1], ids[:-1, 1:], ids[1:, :-1], ids[1:, 1:]])
    return np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
while len(c := crossings()):
    for y, x in c: ids[y + 1, x + 1] = ids[y + 1, x]
assert not (ndi.binary_dilation(ids == ALLER, np.ones((3, 3))) & (ids == LAVIANA)).any(), "Aller still touches Laviana"
assert ndi.label(ids == NEW, CROSS)[1] == 1
colours = np.array([(0, 0, 0)] + [rgb(i)[::-1] for i in range(1, NEW + 1)], np.uint8)
write_bmp(MAP / "provinces.bmp", colours[ids], phead)

# ---- redraw the 1 px river lines on the restored relief, then cut the channels along them
_, rhead = read_bmp(MAP / "rivers.bmp")
write_bmp(MAP / "rivers.bmp", np.where(sea, 254, 255).astype(np.uint8), rhead)
write_bmp(MAP / "heightmap.bmp", hm, hhead)
runpy.run_path(str(ROOT / "tools/add_river.py"))
riv, _ = read_bmp(MAP / "rivers.bmp")
d = ndi.distance_transform_edt(~(riv < 12))
channel = ~sea & (d <= HALF)
dc = ndi.distance_transform_edt(~channel)
bank = ~sea & ~channel & (dc <= 30)                           # slope the banks up from the water
hm[bank] = np.maximum(96, np.minimum(hm[bank], 96 + (dc[bank] - 1) * 8)).astype(np.uint8)
hm[channel] = 88
write_bmp(MAP / "heightmap.bmp", hm, hhead)
write_bmp(MAP / "terrain.bmp", ter, thead)

# ---- positions: keep every marker (except ports) on dry land inside its province
def nearest_in(mask, x, y):
    yy, xx = np.nonzero(mask); k = ((xx + 0.5 - x) ** 2 + (H - yy - 0.5 - y) ** 2).argmin()
    return xx[k] + 0.5, H - yy[k] - 0.5
dry = ~channel & (dc > 3)
moved = []
def position(m):
    i = int(m[2]); v = [float(q) for q in m[3].split()]; assert len(v) == 14
    if i in SEA: return m[0]
    for k in (0, 1, 2, 4, 5):
        x, y = v[2 * k], v[2 * k + 1]; r, c = H - 1 - int(y), int(x)
        if ids[r, c] != i or not dry[r, c]:
            mask = (ids == i) & dry
            if i == NEW: mask &= ndi.binary_erosion(ids == i, CROSS, iterations=6)
            v[2 * k], v[2 * k + 1] = nearest_in(mask, x, y); moved.append((i, k))
    return m[1] + " ".join(f"{q:.3f}" for q in v) + m[4]
p = MAP / "positions.txt"
yy, xx = np.nonzero(ids == NEW); j = ((xx - xx.mean()) ** 2 + (yy - yy.mean()) ** 2).argmin()
cx, cy = xx[j] + 0.5, H - yy[j] - 0.5
centre = " ".join(f"{q:.3f}" for q in [cx, cy] * 6 + [0, 0])
pos = text(p).replace("#Cares", "#" + NAME)
pos, k = re.subn(r"(\b88=\{\s*position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda m: m[1] + centre + m[2], pos); assert k == 1
pos, k = re.subn(r"((\d+)=\{\s*position=\{\s*)([^\r\n]*?)([ \t]*\r?\n)", position, pos); assert k == NEW
save(p, pos)

# ---- the one strait: Laviana (Tolivia side) to Aller (Cabanaquinta side) through La Colladona
tf = Transformer.from_crs(4258, 25829, always_xy=True)
def pixel(lon, lat):
    x, y = tf.transform(lon, lat); return (x - X0) / RES, (Y1 - y) / RES
tol, cab = pixel(-5.555, 43.22), pixel(-5.625, 43.16)         # approximate village positions
mx, my = (tol[0] + cab[0]) / 2, (tol[1] + cab[1]) / 2
def bank_point(pid, x, y):
    yy, xx = np.nonzero(ndi.binary_erosion(ids == pid, CROSS, iterations=3) & dry)
    k = ((xx - x) ** 2 + (yy - y) ** 2).argmin(); return int(xx[k]), int(yy[k])
yy, xx = np.nonzero(ids == NEW); j = ((xx - mx) ** 2 + (yy - my) ** 2).argmin()
start = bank_point(LAVIANA, xx[j], yy[j]); stop = bank_point(ALLER, xx[j], yy[j])
save(MAP / "adjacencies.csv",
     "From;To;Type;Through;start_x;start_y;stop_x;stop_y;Comment\n"
     f"{LAVIANA};{ALLER};sea;{NEW};{start[0]};{H - 1 - start[1]};{stop[0]};{H - 1 - stop[1]};{NAME}\n"
     "-1;-1;;-1;-1;-1;-1;-1;-1\n")

# ---- other text files
sub(MAP / "definition.csv", r"(?m)^(88;8;8;88;)Cares;", rf"\g<1>{NAME};")
sub(MAP / "default.map", r"lakes\s*=\s*\{[^}]*\}", "lakes = {\n}")
sub(MAP / "area.txt", r"cares_area(\s*=\s*\{)", r"la_colladona_area\1")
sub(MAP / "region.txt", r"\r?\n\t+cares_area", "")
sub(MAP / "region.txt", r"(\t+)covadonga_area(\r?\n)", r"\1covadonga_area\2\1la_colladona_area\2")
for f, pat in [("continent.txt", r"(europe = \{[^}]*?)(\s*\})"), ("provincegroup.txt", r"(asturias_all = \{[^}]*?)(\s*\})"),
               ("climate.txt", r"(normal_winter = \{[^}]*?)(\s*\})")]:
    sub(MAP / f, pat, rf"\1 {NEW}\2")
sub(MOD / "common/tradenodes/00_tradenodes.txt", r"(members=\{\s*2 6 15[0-9 ]*?)(\s*\})", rf"\1 {NEW}\2")
(MOD / "history/provinces/88 - Cares.txt").unlink()
(MOD / f"history/provinces/88 - {NAME}.txt").write_text(f"""#{NEW} - {NAME} (uncolonised)

culture = lavianes
religion = catholic
hre = no
base_tax = 1
base_production = 1
base_manpower = 1
trade_goods = unknown
capital = "{NAME}"
native_size = 0
native_ferocity = 0
native_hostileness = 0
discovered_by = western
discovered_by = eastern
discovered_by = muslim
discovered_by = ottoman
""", encoding="utf-8", newline="\n")
for f in (MOD / "history/provinces").glob("8[456] - *.txt"):  # wastelands: nobody has discovered them
    f.write_text(f"#{f.stem} (wasteland)\n", encoding="utf-8", newline="\n")
loc = MOD / "localisation/asturias_universalis_l_english.yml"
sub(loc, r' PROV88:0 "Cares"', f' PROV88:0 "{NAME}"\n la_colladona_area:0 "{NAME}"')
(MOD / "localisation/replace").mkdir(exist_ok=True)           # replace/ wins over vanilla keys (tags, PROVn)
loc.rename(MOD / "localisation/replace" / loc.name)

# ---- trees, world normal, colormaps: the same recipe as build_text_files.py
wet = sea | channel
src = (ROOT / "tools/build_text_files.py").read_text(encoding="utf-8")
src = src[src.index("# ---- trees.bmp"):src.index("# ---- climate.txt")]
exec(src, dict(np=np, Image=Image, ndi=ndi, struct=struct, pathlib=pathlib, ROOT=ROOT, MAP=MAP, H=H, W=W,
               ids=ids, sea_mask=wet, land_mask=~wet & ~np.isin(ids, [84, 85, 86])))

frac = {i: channel[ids == i].mean() for i in range(1, NEW + 1) if i not in SEA}
top = sorted(frac, key=frac.get, reverse=True)[:5]
print("La Colladona px", int((ids == NEW).sum()), "| strait", start, "->", stop, "| markers moved", len(moved))
print("most flooded provinces", [(i, f"{frac[i]:.0%}") for i in top])

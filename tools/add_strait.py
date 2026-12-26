#!/usr/bin/env python3
"""Widen the river between Cabrales (8) and Penamellera Alta (46) into a water province (88, lake) with a strait across it,
then regenerate trees, world normal and colormaps from the new bitmaps.

Run order: build_surroundings.py, build_text_files.py (if wanted), add_strait.py. The first two rebuild a map without the lake.
"""
import pathlib, re, struct
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
Image.MAX_IMAGE_PIXELS = None
A, B, LAKE, NAME, HALF = 8, 46, 88, "Cares", 5
SEA = list(range(79, 84)); CROSS = ndi.generate_binary_structure(2, 1)
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)

def read_bmp(p):
    b = p.read_bytes(); off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18); n = struct.unpack_from("<H", b, 28)[0] // 8
    a = np.frombuffer(b, np.uint8, offset=off, count=(w * n + 3) // 4 * 4 * h).reshape(h, -1)[::-1, :w * n]
    return (a if n == 1 else a.reshape(h, w, n)).copy(), b[:off]

def write_bmp(p, a, head):
    data = np.pad(a.reshape(a.shape[0], -1)[::-1], ((0, 0), (0, -(a.size // a.shape[0]) % 4))).tobytes()
    p.write_bytes(head + data)

def text(p): return p.read_bytes().decode("utf-8", "surrogateescape")
def save(p, t): p.write_bytes(t.encode("utf-8", "surrogateescape"))

# ---- provinces
prov, phead = read_bmp(MAP / "provinces.bmp")                              # BGR
H, W = prov.shape[:2]
ids = np.zeros((H, W), np.int32)
for i in range(1, LAKE + 1): ids[(prov == rgb(i)[::-1]).all(-1)] = i
assert (ids > 0).all()
if (ids == LAKE).any(): raise SystemExit("strait already added")
a, b = ids == A, ids == B
border = a & ndi.binary_dilation(b, CROSS)
by, bx = np.nonzero(border); assert len(by)
water = (a & (ndi.distance_transform_edt(~b) <= HALF)) | (b & (ndi.distance_transform_edt(~a) <= HALF))
lab, n = ndi.label(water, CROSS)
water = lab == 1 + np.argmax(ndi.sum(water, lab, range(1, n + 1)))
ids[water] = LAKE
for pid in (A, B):                                                         # no cut-off scraps
    lab, n = ndi.label(ids == pid, CROSS)
    keep = 1 + np.argmax(ndi.sum(ids == pid, lab, range(1, n + 1)))
    ids[(lab > 0) & (lab != keep)] = LAKE
assert not (ndi.binary_dilation(ids == A, np.ones((3, 3))) & (ids == B)).any(), "banks still touch"
def crossings():
    q = np.stack([ids[:-1, :-1], ids[:-1, 1:], ids[1:, :-1], ids[1:, 1:]])
    return np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
while len(c := crossings()):
    for y, x in c: ids[y + 1, x + 1] = ids[y + 1, x]
colours = np.array([(0, 0, 0)] + [rgb(i)[::-1] for i in range(1, LAKE + 1)], np.uint8)
prov = colours[ids]
write_bmp(MAP / "provinces.bmp", prov, phead)
lake = ids == LAKE; sea = np.isin(ids, SEA); wet = lake | sea

# ---- heightmap: the channel sits under sea level (94) so water shows, with sloping banks
hm, hhead = read_bmp(MAP / "heightmap.bmp")
d = ndi.distance_transform_edt(~lake)
near = ~wet & (d <= 14)
hm[near] = np.maximum(96, np.minimum(hm[near], 96 + (d[near] - 1) * 8)).astype(np.uint8)
hm[lake] = 88
write_bmp(MAP / "heightmap.bmp", hm, hhead)

# ---- terrain (17 = inland ocean)
ter, thead = read_bmp(MAP / "terrain.bmp")
ter[lake] = 17
write_bmp(MAP / "terrain.bmp", ter, thead)

# ---- rivers: water is 254; a river leaving the lake gets a new green source at the outlet
riv, rhead = read_bmp(MAP / "rivers.bmp")
riv[lake] = 254
def degree(m):
    p = np.pad(m, 1).astype(np.uint8)
    return p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]
m = riv < 12
lab, n = ndi.label(m, CROSS)
shore = ndi.binary_dilation(lake, CROSS)
for k in range(1, n + 1):
    part = lab == k
    if not (part & shore).any(): continue
    if part.sum() < 8: riv[part] = 255; continue
    if (riv[part] == 0).any(): continue
    ends = np.argwhere(part & shore & (degree(part) == 1))
    assert len(ends), "river cut off from its source without an end on the lake"
    riv[tuple(ends[0])] = 0
write_bmp(MAP / "rivers.bmp", riv, rhead)

# ---- text files
def sub(p, pattern, repl, count=1):
    t, k = re.subn(pattern, repl, text(p)); assert k == count, (p.name, pattern, k); save(p, t)
p = MAP / "definition.csv"; t = text(p)
if f"\n{LAKE};" not in t:
    nl = "\r\n" if "\r\n" in t else "\n"
    save(p, t.rstrip("\r\n") + nl + f"{LAKE};{';'.join(map(str, rgb(LAKE)))};{NAME};x" + nl)
sub(MAP / "default.map", r"max_provinces\s*=\s*(\d+)", lambda m: f"max_provinces = {max(int(m[1]), LAKE + 1)}")
sub(MAP / "default.map", r"lakes\s*=\s*\{[^}]*\}", f"lakes = {{\n\t{LAKE}\n}}")
p = MAP / "area.txt"
if "cares_area" not in text(p): save(p, text(p).rstrip() + f"\n\ncares_area = {{\n\t{LAKE}\n}}\n")
p = MAP / "region.txt"
if "cares_area" not in text(p): sub(p, r"(\t+)cantabrian_sea_area(\r?\n)", r"\1cantabrian_sea_area\2\1cares_area\2")
p = next((MOD / "localisation").glob("*_l_english.yml"))
if f"PROV{LAKE}:" not in text(p): sub(p, r'( PROV87:0 "Covadonga"(\r?\n))', rf'\1 PROV{LAKE}:0 "{NAME}"\2')

# ---- strait across the middle of the channel (coordinates count y from the bottom)
cy = by[np.argsort(by)[len(by) // 2]]
cx = int(np.median(bx[by == cy]))
def bank(pid):
    yy, xx = np.nonzero(ndi.binary_erosion(ids == pid, CROSS, iterations=2))
    k = ((xx - cx) ** 2 + (yy - cy) ** 2).argmin(); return int(xx[k]), int(yy[k])
(ax, ay), (ex, ey) = bank(A), bank(B)
line = f"{A};{B};sea;{LAKE};{ax};{H - 1 - ay};{ex};{H - 1 - ey};{NAME} crossing"
save(MAP / "adjacencies.csv", f"From;To;Type;Through;start_x;start_y;stop_x;stop_y;Comment\n{line}\n-1;-1;;-1;-1;-1;-1;-1;-1\n")
print(line, "| lake px", int(lake.sum()))

# ---- positions: the lake, the wastelands, the sea zones, and any marker that now falls outside
def pick(mask, x, y):
    yy, xx = np.nonzero(mask); k = ((xx - x) ** 2 + (H - 1 - yy - y) ** 2).argmin(); return float(xx[k]), float(H - 1 - yy[k])
def inside(i):
    deep = ndi.distance_transform_edt(ids == i) >= min(12, ndi.distance_transform_edt(ids == i).max())
    yy, xx = np.nonzero(ids == i); return pick(deep, xx.mean(), H - 1 - yy.mean())
def fresh(i):
    x, y = inside(i)
    port = (x, y + 0)
    if i not in SEA and i != LAKE and (m := sea & ndi.binary_dilation(ids == i, CROSS)).any(): port = pick(m, x, y)
    return [x, y, x + 3, y - 3, x, y + 4, port[0], port[1], x, y, x - 3, y - 3, 0, 0]
pos = text(MAP / "positions.txt")
redo = {84, 85, 86, *SEA}
def position(m):
    i = int(m[2]); v = [float(q) for q in m[3].split()]
    if i in redo: v = fresh(i)
    else:
        for k in range(6):
            x, y = v[2 * k], v[2 * k + 1]; at = ids[H - 1 - int(y), int(x)]
            coast = sea & ndi.binary_dilation(ids == i, CROSS) if k == 3 else None
            if coast is not None and coast.any():
                if at not in SEA: v[2 * k], v[2 * k + 1] = pick(coast, x, y)
            elif at != i: v[2 * k], v[2 * k + 1] = pick(ids == i, x, y); print("marker moved", i, k)
    return m[1] + " ".join(f"{q:.3f}" for q in v) + m[4]
pos, k = re.subn(r"((\d+)=\{\s*position=\{\s*)([^\r\n]*?)([ \t]*\r?\n)", position, pos); assert k >= 87
if f"\n{LAKE}={{" not in pos:
    nl = "\r\n" if "\r\n" in pos else "\n"
    block = pos[pos.index("87={"):]
    block = block.replace("87={", f"#{NAME}{nl}{LAKE}={{", 1)
    block = re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda m: m[1] + " ".join(f"{q:.3f}" for q in fresh(LAKE)) + m[2], block, count=1)
    pos = pos.rstrip() + nl + block.rstrip() + nl
save(MAP / "positions.txt", pos)

# ---- trees, world normal, colormaps: the same recipe as build_text_files.py
src = (ROOT / "tools/build_text_files.py").read_text(encoding="utf-8")
src = src[src.index("# ---- trees.bmp"):src.index("# ---- climate.txt")]
exec(src, dict(np=np, Image=Image, ndi=ndi, struct=struct, pathlib=pathlib, ROOT=ROOT, MAP=MAP, H=H, W=W,
               ids=ids, sea_mask=wet, land_mask=~wet & ~np.isin(ids, [84, 85, 86])))

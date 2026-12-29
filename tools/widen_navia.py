#!/usr/bin/env python3
"""One-off: reshape the Navia and rename Tapia Bay to Navia Bay.

- Arbon dam to the sea: an estuary (water of Navia Bay) that widens to the mouth, a little thinner than the Nalon's.
- Salime, Doiras and Arbon reservoirs: lake provinces, widening towards each dam, with dry land at the dams.
- Navia city on the right (east) bank of the estuary, its port on the water beside it.
Usage: python3 -I tools/widen_navia.py      (refuses to run twice)
"""
import pathlib, re, struct
from collections import deque
import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
Image.MAX_IMAGE_PIXELS = None
X0, Y1, RES = 580478.0, 4867994.5, 62.5
SEAS = [79, 80, 81, 82, 83] + list(range(89, 98)); BAY, NAVIA = 89, 41
LAKES = {119: "Embalse de Salime", 120: "Embalse de Doiras", 121: "Embalse de Arbón"}
CROSS = ndi.generate_binary_structure(2, 1)
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
def read_bmp(p):
    b = p.read_bytes(); off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18); n = struct.unpack_from("<H", b, 28)[0] // 8
    a = np.frombuffer(b, np.uint8, offset=off, count=(w * n + 3) // 4 * 4 * h).reshape(h, -1)[::-1, :w * n]
    return (a if n == 1 else a.reshape(h, w, n)).copy(), b[:off]
def write_bmp(p, a, head):
    p.write_bytes(head + np.pad(a.reshape(a.shape[0], -1)[::-1], ((0, 0), (0, -(a.size // a.shape[0]) % 4))).tobytes())
def text(p): return p.read_bytes().decode("utf-8", "surrogateescape")
def save(p, t): p.write_bytes(t.encode("utf-8", "surrogateescape"))
def sub(p, pattern, repl):
    t, k = re.subn(pattern, repl, text(p)); assert k == 1, (p.name, pattern, k); save(p, t)

if b"Navia Bay" in (MAP / "definition.csv").read_bytes(): raise SystemExit("already applied")
prov, phead = read_bmp(MAP / "provinces.bmp"); H, W = prov.shape[:2]
ids = np.zeros((H, W), np.int32)
for i in range(1, 119): ids[(prov == rgb(i)[::-1]).all(-1)] = i
assert (ids > 0).all()
before = ids.copy()
hm, hhead = read_bmp(MAP / "heightmap.bmp")
rivers, rhead = read_bmp(MAP / "rivers.bmp")
tf = Transformer.from_crs(4258, 25829, always_xy=True)
def pixel(lon, lat):
    x, y = tf.transform(lon, lat); return int((Y1 - y) // RES), int((x - X0) // RES)

# ---- the Navia's own line in rivers.bmp, from the upper valley to the sea
line = rivers < 12
def nearest_line(p):
    yy, xx = np.nonzero(line); k = np.hypot(yy - p[0], xx - p[1]).argmin(); return int(yy[k]), int(xx[k])
start, end = nearest_line(pixel(-6.90, 43.08)), nearest_line(pixel(-6.723, 43.556))
prev = {start: None}; todo = deque([start])
while todo:
    y, x = todo.popleft()
    for q in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
        if q not in prev and line[q]: prev[q] = (y, x); todo.append(q)
path = [end]
while prev[path[-1]]: path.append(prev[path[-1]])
path = np.array(path[::-1])
sea = np.isin(ids, SEAS)
while not sea[tuple(path[-1])]:                                  # carry the line on into the sea
    path = np.vstack([path, path[-1] + (-1, 0)])
def along(lon, lat):
    p = pixel(lon, lat); d = np.hypot(*(path - p).T); assert d.min() < 25, (lon, lat, d.min()); return int(d.argmin())
salime, doiras, arbon = along(-6.8501, 43.2378), along(-6.8250, 43.3878), along(-6.7282, 43.4787)
head = along(-6.87, 43.13)
assert head < salime < doiras < arbon
print("path px", len(path), "| head", head, "dams", salime, doiras, arbon)

# ---- widths: the reservoir swells towards its dam, and more where the valley floor is open
floor = ndi.gaussian_filter(hm.astype(float), 1)
open_ = np.array([(floor[max(y - 9, 0):y + 10, max(x - 9, 0):x + 10] <= floor[y, x] + 4).mean() for y, x in path])
open_ = ndi.uniform_filter1d(open_, 9, mode="nearest")
shape = np.clip(open_ / np.median(open_[head:]), 0.75, 1.3)
mid = ndi.uniform_filter1d(path.astype(float), 7, axis=0, mode="nearest")
yy, xx = np.mgrid[-14:15, -14:15]
def water(a, b, half):
    out = np.zeros((H, W), bool)
    for (y, x), v in zip(np.rint(mid[a:b]).astype(int), half):
        out[y - 14:y + 15, x - 14:x + 15] |= yy * yy + xx * xx <= v * v
    core = np.zeros((H, W), bool); core[tuple(path[a:b].T)] = True
    return out | ndi.binary_dilation(core, CROSS)
def profile(a, b, w0, w1):
    t = np.linspace(0, 1, b - a); return (w0 + (w1 - w0) * t * t) * shape[a:b]
gy, gx = np.ogrid[:H, :W]
dams = np.zeros((H, W), bool)
for k in (salime, doiras, arbon):
    dams |= np.hypot(gy - path[k][0], gx - path[k][1]) <= (8.5 if k == arbon else 5.5)
inland = ~sea & ~np.isin(ids, [84])
for lake, a, b, w0, w1 in ((119, head, salime, 1.3, 5.0), (120, salime + 6, doiras, 1.3, 4.3), (121, doiras + 6, arbon, 1.6, 4.0)):
    m = water(a, b, profile(a, b, w0, w1)) & inland & ~dams
    lab, n = ndi.label(m, CROSS); assert n
    ids[lab == np.argmax(ndi.sum(m, lab, range(1, n + 1))) + 1] = lake

# ---- estuary: Arbon to the sea, half width 3.5 px -> 8.5 px (the Nalon's mouth is about 10)
a = arbon + 9; t = np.linspace(0, 1, len(path) - a)
half = 3.3 + (8.6 - 3.3) * t ** 1.3
half = half * (1 + (shape[a:] - 1) * (1 - t) * 0.6)
est = water(a, len(path), half) & ~sea & ~dams
lab, n = ndi.label(est | (ids == BAY), CROSS)
main = np.bincount(lab[ids == BAY]).argmax()
ids[est & (lab == main)] = BAY

# the Arbon dam is the crossing between Coana (left bank) and Villayon (right bank)
tan = (path[arbon + 12] - path[arbon - 12]).astype(float); tan /= np.hypot(*tan)
normal_east = np.array((-tan[1], tan[0]))                          # (row, column); points to the column side
if normal_east[1] < 0: normal_east = -normal_east
oy, ox = gy - path[arbon][0], gx - path[arbon][1]
crest = (np.hypot(oy, ox) <= 10) & ~np.isin(ids, SEAS + list(LAKES))
ids[crest & (oy * normal_east[0] + ox * normal_east[1] > 0)] = 77
ids[crest & (oy * normal_east[0] + ox * normal_east[1] <= 0)] = 18
# the little piece of Boal left across the reservoir joins Villayon
lab, n = ndi.label(ids == 7, CROSS)
sizes = ndi.sum(ids == 7, lab, range(1, n + 1))
ids[np.isin(lab, np.nonzero(sizes < 600)[0] + 1)] = 77

# ---- tidy: stray crumbs of land join their neighbour; no four provinces at a point
water_ids = SEAS + list(LAKES)
for pid in range(1, 119):
    if pid in SEAS or not (before == pid).any(): continue
    lab, n = ndi.label(ids == pid, CROSS)
    if n < 2: continue
    sizes = ndi.sum(ids == pid, lab, range(1, n + 1))
    for j in np.nonzero(sizes < 40)[0] + 1:
        frag = lab == j
        other = ids[ndi.binary_dilation(frag, CROSS) & ~frag]
        land = other[(other != pid) & ~np.isin(other, water_ids)]
        other = land if len(land) else other[other != pid]
        if len(other): ids[frag] = np.bincount(other).argmax()
for _ in range(20):
    q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
    xc = np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
    if not len(xc): break
    for y, x in xc:
        x1 = (x + 1) % W
        cells = [(y, x), (y, x1), (y + 1, x), (y + 1, x1)]
        for u, v in ((0, 1), (2, 3), (0, 2), (1, 3)):            # merge two of the same kind (water or land)
            if (ids[cells[u]] in water_ids) == (ids[cells[v]] in water_ids): ids[cells[v]] = ids[cells[u]]; break
assert not len(xc)
sea = np.isin(ids, SEAS); lake = np.isin(ids, list(LAKES)); wet = sea | lake
new = wet & ~np.isin(before, SEAS)
assert all(ndi.label(ids == z, CROSS)[1] == 1 for z in [BAY, *LAKES])

colours = np.zeros((122, 3), np.uint8)
for i in range(1, 122): colours[i] = rgb(i)[::-1]
assert len({tuple(c) for c in colours}) == 122
write_bmp(MAP / "provinces.bmp", colours[ids], phead)

# ---- relief, terrain, rivers
d = ndi.distance_transform_edt(~new)
bank = ~wet & (d <= 8) & new.any()
hm[bank] = np.maximum(96, np.minimum(hm[bank], 96 + (d[bank] - 1) * 4)).astype(np.uint8)
hm[new] = 88
write_bmp(MAP / "heightmap.bmp", hm, hhead)
terrain, thead = read_bmp(MAP / "terrain.bmp"); terrain[new] = 15; write_bmp(MAP / "terrain.bmp", terrain, thead)

# above the reservoirs the river itself is drawn wider (index 3 narrowest .. 11 widest)
for k, (y, x) in enumerate(path[:head]): rivers[y, x] = max(rivers[y, x], 7 + 2 * k // max(head, 1)) if rivers[y, x] >= 3 else rivers[y, x]
rivers[new] = 254
# a river leaving a dam starts again from a source pixel; a tributary now ending in a lake loses its red join
for k in (salime, doiras):
    for y, x in path[k - 8:k + 14]:
        if not wet[y, x] and rivers[y, x] < 12:
            rivers[y, x] = 0; break
for y, x in np.argwhere(rivers == 1):
    if not any(rivers[q] < 12 for q in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))): rivers[y, x] = 6
# every piece of river needs one source: a tributary cut off by a lake gets one at its highest end
lab, n = ndi.label(rivers < 12, CROSS)
touch = ndi.convolve((rivers < 12).astype(np.uint8), CROSS.astype(np.uint8), mode="constant") - 1
for j in range(1, n + 1):
    piece = lab == j
    if (rivers[piece] == 0).any(): continue
    ends = np.argwhere(piece & (touch <= 1))
    y, x = ends[np.argmax(hm[tuple(ends.T)])]
    rivers[y, x] = 0
write_bmp(MAP / "rivers.bmp", rivers, rhead)

# ---- normal map and trees, only where the ground changed
_, nhead = read_bmp(MAP / "world_normal.bmp"); normal = read_bmp(MAP / "world_normal.bmp")[0]
hs = ndi.gaussian_filter(hm.astype(float), 0.8)
sx = ndi.sobel(hs, axis=1) / 8; sy = ndi.sobel(hs, axis=0) / 8
nz = np.stack([-sx, sy, np.full_like(sx, 1 / 1.2)], -1); nz /= np.linalg.norm(nz, axis=-1, keepdims=True)
nz = np.array(Image.fromarray(((nz * 0.5 + 0.5) * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS))[..., ::-1]
near = np.array(Image.fromarray((d <= 10).astype(np.uint8) * 255).resize((W // 2, H // 2), Image.BILINEAR)) > 0
normal[near] = nz[near]
write_bmp(MAP / "world_normal.bmp", normal, nhead)
trees, trhead = read_bmp(MAP / "trees.bmp")
trees[np.array(Image.fromarray(new.astype(np.uint8)).resize(trees.shape[::-1], Image.NEAREST)) > 0] = 0
write_bmp(MAP / "trees.bmp", trees, trhead)

# ---- positions
dry = ~wet & (ndi.distance_transform_edt(~wet) > 2) & (ndi.distance_transform_edt(~(rivers < 12)) > 2)
def nearest_in(mask, x, y):
    my, mx = np.nonzero(mask); k = ((mx + .5 - x) ** 2 + (H - my - .5 - y) ** 2).argmin()
    return mx[k] + .5, H - my[k] - .5
# the town: right bank of the estuary at Navia's latitude
row, col = pixel(-6.7230, 43.5385)
east_edge = int(np.nonzero(ids[row, col - 30:col + 30] == BAY)[0].max()) + col - 30
city = nearest_in((ids == NAVIA) & dry, east_edge + 3.5, H - row - .5)
port = nearest_in((ids == BAY) & ndi.binary_dilation(ids == NAVIA, CROSS), city[0] - 3, city[1])
print("Navia city", city, "port", port)
def position(m):
    i = int(m[2]); v = [float(q) for q in m[3].split()]; assert len(v) == 14
    mine = ids == i
    if i == NAVIA:
        v[0], v[1] = city; v[6], v[7] = port
    for k in (0, 1, 2, 4, 5):
        x, y = v[2 * k], v[2 * k + 1]
        if ids[H - 1 - int(y), int(x)] != i:
            v[2 * k], v[2 * k + 1] = nearest_in(mine & dry if (mine & dry).any() else mine, x, y)
    shore = sea & ndi.binary_dilation(mine, CROSS)
    if not mine[sea].any() and i not in (84, 85, 86) and shore.any() and not sea[H - 1 - int(v[7]), int(v[6])]:
        v[6], v[7] = nearest_in(shore, v[0], v[1])
    return m[1] + " ".join(f"{q:.3f}" for q in v) + m[4]
pos, k = re.subn(r"((\d+)=\{\s*position=\{\s*)([^\r\n]*?)([ \t]*\r?\n)", position, text(MAP / "positions.txt")); assert k == 118
block = re.search(r"^88=\{.*?^\}[ \t]*\r?\n", pos, re.M | re.S)[0]
for i, name in LAKES.items():
    dist = ndi.distance_transform_edt(np.pad(ids == i, 1))[1:-1, 1:-1]
    y, x = np.unravel_index(dist.argmax(), dist.shape)
    marks = " ".join(f"{q:.3f}" for q in [x + .5, H - y - .5] * 6 + [0, 0])
    b = re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda m: m[1] + marks + m[2], block, count=1)
    pos = pos.rstrip() + f"\n#{name}\n" + b.replace("88={", f"{i}={{", 1)
save(MAP / "positions.txt", pos)

# ---- text files
sub(MAP / "definition.csv", "Tapia Bay;x", "Navia Bay;x")
defs = text(MAP / "definition.csv").rstrip("\r\n")
for i, name in LAKES.items():
    defs += "\n" + ";".join(map(str, (i, *rgb(i), name.encode("latin-1").decode("utf-8", "surrogateescape"), "x")))
save(MAP / "definition.csv", defs + "\n")
new_ids = " ".join(map(str, LAKES))
sub(MAP / "default.map", r"lakes = \{\s*\}", f"lakes = {{\n\t{new_ids}\n}}")
save(MAP / "area.txt", text(MAP / "area.txt").rstrip() + f"\n\n# Reservoirs of the Navia\nembalses_del_navia_area = {{\n\t{new_ids}\n}}\n")
loc = MOD / "localisation/replace/asturias_universalis_l_english.yml"
sub(loc, ' PROV89:0 "Tapia Bay"', ' PROV89:0 "Navia Bay"' + "".join(f'\n PROV{i}:0 "{n}"' for i, n in LAKES.items())
    + '\n embalses_del_navia_area:0 "Embalses del Navia"')
for i, name in LAKES.items():
    (MOD / f"history/provinces/{i} - {name}.txt").write_text(f"#{i} - {name} (lake)\n", encoding="utf-8", newline="\n")

# ---- report
def touching(a):
    out = set()
    for u, w in ((a[1:], a[:-1]), (a[:, 1:], a[:, :-1])):
        m = u != w; out |= {tuple(sorted(x)) for x in zip(u[m].tolist(), w[m].tolist())}
    return {p for p in out if all(1 <= v <= 78 or v == 87 for v in p)}
def coast(a): return set(np.unique(a[ndi.binary_dilation(np.isin(a, SEAS), CROSS) & ~np.isin(a, SEAS)]).tolist())
print("newly coastal", sorted(coast(ids) - coast(before)), "| no longer neighbours", sorted(touching(before) - touching(ids)))
print("land lost", {i: f"{1 - (ids == i).sum() / (before == i).sum():.0%}" for i in (7, 18, 27, 29, 41, 48, 77)})
print("pieces", {i: ndi.label(ids == i, CROSS)[1] for i in (7, 18, 27, 29, 41, 48, 77)})

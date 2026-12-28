#!/usr/bin/env python3
"""One-off: mountain ranges between concejos become impassable wastelands with gaps at passes and river valleys.

Also removes the La Colladona province and its strait (id 88 becomes a range), adds the Muros de Nalon -
Soto del Barco strait, and rebuilds the relief from the DEM.
Usage: python3 -I tools/add_mountain_wastelands.py asturias_dem_100m.tif   (EPSG:25829; refuses to run twice)
"""
import pathlib, re, struct, sys
import numpy as np, tifffile
from PIL import Image
from pyproj import Transformer
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
Image.MAX_IMAGE_PIXELS = None
X0, Y1, RES = 580478.0, 4867994.5, 62.5          # map grid in UTM 29N
DX0, DY1 = 636700.0, 4860000.0                   # DEM origin, 100 m pixels
SEAS = [79, 80, 81, 82, 83] + list(range(89, 98)); OUTSIDE = [84, 85, 86]
CROSS = ndi.generate_binary_structure(2, 1); SQUARE = np.ones((3, 3))
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)

# Province ids are INE order (see definition.csv). Range name, concejo borders it closes, passes (name, pair, lon, lat).
# lon/lat are approximate: each pass snaps to the lowest point of that border within 2 km.
RANGES = [
    ("Sierra del Rebuyu", [(31, 37)], [("Santo Emiliano", (31, 37), -5.712, 43.272), ("San Tirso", (31, 37), -5.742, 43.297)]),
    ("Cordal del Padrun", [(37, 44)], [("El Padrun", (37, 44), -5.790, 43.300)]),
    ("Cordal de Urbies", [(37, 60), (32, 37)], [("La Colladiella", (37, 60), -5.660, 43.262)]),
    ("Cordal de Longalendo", [(2, 37), (2, 33)], []),
    ("Cordal de La Colladona", [(2, 32), (2, 67)], [("La Colladona", (2, 32), -5.555, 43.192)]),
    ("Sierra de Pena Mayor", [(32, 40), (6, 32), (32, 49), (32, 67)], []),
    ("Sierra del Aramo", [(53, 58), (38, 53), (33, 58), (33, 53)],
     [("La Cobertoria", (33, 53), -5.900, 43.188), ("El Cordal", (33, 58), -5.868, 43.200)]),
    ("Sierra de Sobia", [(53, 72)], []),
    ("Sierra de Somiedo", [(68, 72), (11, 68), (68, 73)], [("San Lorenzo", (68, 72), -6.190, 43.128)]),
    ("Sierra de Tameza", [(72, 78), (26, 72), (52, 78), (52, 72)], [("Marabio", (52, 72), -6.110, 43.215)]),
    ("Sierra de la Manteca", [(5, 68), (5, 26)], []),
    ("Sierra del Ranadoiro", [(11, 22), (11, 28), (1, 28)],
     [("Ranadoiro", (11, 22), -6.625, 43.005), ("Pozo de las Mujeres Muertas", (11, 28), -6.720, 43.060)]),
    ("Sierra del Palo", [(1, 27)], [("Allande - Grandas", (1, 27), -6.750, 43.240)]),
    ("Sierra de Carondio", [(1, 29), (1, 77)], []),
    ("Sierra de Tineo", [(1, 73), (1, 11)], [("Allande - Tineo", (1, 73), -6.560, 43.310), ("Allande - Cangas", (1, 11), -6.580, 43.230)]),
    ("Sierra de la Bobia", [(29, 75), (29, 77)], [("La Garganta", (29, 75), -6.920, 43.330)]),
    ("Sierra de Ouroso", [(71, 75), (74, 75)], [("Taramundi - Villanueva", (71, 75), -7.050, 43.320)]),
    ("Sierra del Cuera", [(8, 36), (36, 46), (36, 43)], [("La Torneria", (8, 36), -4.855, 43.370)]),
    ("Picos de Europa", [(8, 43), (12, 43)], [("Ortiguero", (8, 43), -4.940, 43.340), ("Cangas - Onis", (12, 43), -5.030, 43.345)]),
    ("Sierra del Sueve", [(19, 45), (13, 45), (19, 49)], [("El Fito", (19, 45), -5.200, 43.430), ("Colunga - Pilona", (19, 49), -5.290, 43.445)]),
    ("Sierra de Ponga", [(15, 50), (3, 50), (49, 50)], [("Pilona - Ponga", (49, 50), -5.210, 43.250)]),
    ("Sierra de Aves", [(15, 49), (2, 15)], [("Arnicio", (15, 49), -5.320, 43.215)]),
]
ACCENT = {"Padrun": "Padrún", "Urbies": "Urbiés", "Pena": "Peña", "Ranadoiro": "Rañadoiro"}
def accented(s): return " ".join(ACCENT.get(w, w) for w in s.split())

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
def sub(p, pattern, repl, count=1):
    t, k = re.subn(pattern, repl, text(p)); assert k == count, (p.name, pattern, k); save(p, t)

defs = (MAP / "definition.csv").read_bytes().decode("latin-1")
if "La Colladona;x" not in defs: raise SystemExit("already applied")

prov, phead = read_bmp(MAP / "provinces.bmp"); H, W = prov.shape[:2]
ids = np.zeros((H, W), np.int32)
for i in range(1, 98): ids[(prov == rgb(i)[::-1]).all(-1)] = i
assert (ids > 0).all()
sea = np.isin(ids, SEAS)

# ---- La Colladona goes back to Aller and Laviana
col = ids == 88
near = ndi.distance_transform_edt(~np.isin(ids, [2, 32]), return_distances=False, return_indices=True)
ids[col] = ids[tuple(i[col] for i in near)]
before = ids.copy()

# ---- DEM on the map grid
with tifffile.TiffFile(sys.argv[1]) as t: dem = t.pages[0].asarray()
valid_dem = dem > -9000
filled = dem[tuple(ndi.distance_transform_edt(~valid_dem, return_distances=False, return_indices=True))]
rows = (DY1 - (Y1 - (np.arange(H) + .5) * RES)) / 100 - .5
cols = (X0 + (np.arange(W) + .5) * RES - DX0) / 100 - .5
grid = np.meshgrid(rows, cols, indexing="ij")
elev = ndi.map_coordinates(filled, grid, order=1, mode="nearest").astype(np.float32)
valid = ndi.map_coordinates(valid_dem.astype(np.float32), grid, order=1, mode="constant") > 0.5
tf = Transformer.from_crs(4258, 25829, always_xy=True)
def pixel(lon, lat):
    x, y = tf.transform(lon, lat); return int((Y1 - y) / RES), int((x - X0) / RES)
# Puerto de Pajares is outside the DEM: put its summit (1378 m) back
pr, pc = pixel(-5.758, 42.993)
yy, xx = np.ogrid[:H, :W]
weight = np.clip(1 - np.hypot(yy - pr, xx - pc) / 30, 0, 1) * ~valid
elev = elev * (1 - weight) + 1378 * weight
elev[pr - 1:pr + 2, pc - 1:pc + 2] = 1378

rivers, rhead = read_bmp(MAP / "rivers.bmp")
# a river crossing a range below 750 m is a valley people travel through
valley = ndi.distance_transform_edt(~((rivers < 12) & (elev < 750))) <= 7

boxes = ndi.find_objects(before)
def around(a, b, pad):
    u, v = boxes[a - 1], boxes[b - 1]
    return tuple(slice(max(min(p.start, q.start) - pad, 0), max(p.stop, q.stop) + pad) for p, q in zip(u, v))
def border(a, b):
    box = around(a, b, 2); A, B = before[box] == a, before[box] == b
    out = np.zeros((H, W), bool)
    out[box] = (A & ndi.binary_dilation(B, CROSS)) | (B & ndi.binary_dilation(A, CROSS))
    return out

# ---- passes
def corridor(a, b, r, c, half_width=7, reach=48):
    """A road through the range: square to the border at (r, c), long enough to clear the whole strip."""
    by, bx = np.nonzero(border(a, b)); k = np.hypot(by - r, bx - c) <= 18
    pts = np.c_[by[k], bx[k]] - (r, c)
    along = np.linalg.eigh(pts.T @ pts)[1][:, -1]                  # direction of the border here
    u = (yy - r) * along[0] + (xx - c) * along[1]; v = (yy - r) * -along[1] + (xx - c) * along[0]
    return (np.abs(u) <= half_width) & (np.abs(v) <= reach)

gap = valley.copy(); passes = []
for name, plist_pairs, plist in RANGES:
    for label, pair, lon, lat in plist:
        by, bx = np.nonzero(border(*pair)); assert len(by), ("no border", label, pair)
        r, c = pixel(lon, lat); d = np.hypot(by - r, bx - c)
        k = np.nonzero(d <= (np.inf if label == "La Colladona" else max(32, d.min() + 4)))[0]
        # stay clear of the ends of the border, where a third concejo's range would seal the road again
        clear = ndi.distance_transform_edt(np.isin(before, pair) | sea)[by[k], bx[k]]
        if (clear > 35).any(): k = k[clear > 35]
        j = k[np.argmin(elev[by[k], bx[k]])]
        r, c = int(by[j]), int(bx[j])
        gap |= corridor(*pair, r, c) & np.isin(before, pair)
        passes.append((label, pair, r, c, int(elev[r, c]), int(d[j] * RES)))

# ---- ranges: a strip along each closed border, wider where the ground is higher
claim = np.full((H, W), -1, np.int16); best = np.full((H, W), np.inf, np.float32)
closed = [p for _, pairs, _ in RANGES for p in pairs]
for n, (name, pairs, _) in enumerate(RANGES):
    for a, b in pairs:
        line = border(a, b)
        if not line.any(): print("not neighbours, skipped", name, (a, b)); continue
        by, bx = np.nonzero(line)
        box = (slice(max(by.min() - 25, 0), by.max() + 26), slice(max(bx.min() - 25, 0), bx.max() + 26))
        dist, idx = ndi.distance_transform_edt(~line[box], return_indices=True)
        crest = ndi.gaussian_filter(elev[box], 3)[tuple(idx)]
        half = 5 + 11 * np.clip((crest - 300) / 1500, 0, 1)
        # widen over high shoulders: ground near the crest height gets up to half as much again
        half = half * np.where(elev[box] >= 0.85 * crest, 1.35, 1.0)
        score = (dist / half).astype(np.float32)
        if 43 in (a, b): score = score / 0.65                  # Onis is narrow: thinner ranges
        take = (score <= 1) & (score < best[box]) & np.isin(before[box], [a, b]) & ~gap[box]
        best[box][take] = score[take]; claim[box][take] = n
mount = (claim >= 0) & ~sea & (ndi.distance_transform_edt(~sea) > 6)

RID = [88] + list(range(98, 98 + len(RANGES) - 1))
for n, i in enumerate(RID): ids[mount & (claim == n)] = i

def concejo(i): return 1 <= i <= 78 or i == 87
def tidy():
    for _ in range(12):
        changed = False
        for pid, box in enumerate(ndi.find_objects(ids), 1):     # one body per concejo
            if box is None or not concejo(pid): continue
            box = tuple(slice(max(0, s.start - 1), s.stop + 1) for s in box)
            view = ids[box]; lab, n = ndi.label(view == pid, CROSS)
            was = ndi.label(before == pid, CROSS)[1]
            if n <= was: continue
            sizes = ndi.sum(view == pid, lab, range(1, n + 1))
            for j in np.argsort(sizes)[: n - was] + 1:
                frag = lab == j
                other = view[ndi.binary_dilation(frag, CROSS) & ~frag]
                other = other[(other != pid) & ~np.isin(other, SEAS)]
                if len(other): view[frag] = np.bincount(other).argmax(); changed = True
        for i in RID if not _ else []:                          # no crumbs of mountain (first pass only)
            lab, n = ndi.label(ids == i, CROSS)
            sizes = ndi.sum(ids == i, lab, range(1, n + 1))
            for j in np.nonzero(sizes < 250)[0] + 1:
                frag = lab == j; ids[frag] = before[frag]; changed = True
        for a, b in closed:                                      # closed borders must not leak outside passes
            box = around(a, b, 45); view, open_ = ids[box], gap[box]
            A, B = view == a, view == b
            leak = A & ndi.binary_dilation(B, SQUARE)
            if leak.any(): leak &= ~ndi.binary_dilation(open_, SQUARE, 2)
            if leak.any():
                n = next(k for k, r in enumerate(RANGES) if (a, b) in r[1])
                view[ndi.binary_dilation(leak, CROSS) & (A | B) & ~open_] = RID[n]; changed = True
        q = np.stack([ids[:-1, :-1], ids[:-1, 1:], ids[1:, :-1], ids[1:, 1:]])
        xc = np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
        for y, x in xc:
            if not sea[y + 1, x + 1] and not sea[y + 1, x]: ids[y + 1, x + 1] = ids[y + 1, x]
            else: ids[y, x] = ids[y, x + 1]
        if not changed and not len(xc): return
        if _ > 8: print("  tidy pass", _, "changed", changed, "junctions", len(xc))
    print("warning: tidy did not settle")
def pairs_of(a):
    out = set()
    for u, w in ((a[1:], a[:-1]), (a[:, 1:], a[:, :-1])):
        m = u != w
        out |= {tuple(sorted(x)) for x in zip(u[m].tolist(), w[m].tolist())}
    return {p for p in out if concejo(p[0]) and concejo(p[1])}
base = ids.copy()
tidy()
# a strip may clip a border it was never meant to close: cut a way through at its lowest point
for _ in range(3):
    lost = [p for p in pairs_of(before) - pairs_of(ids) if p not in closed]
    if not lost: break
    print("reopening", sorted(lost))
    for a, b in lost:
        by, bx = np.nonzero(border(a, b)); j = np.argmin(elev[by, bx])
        gap |= corridor(a, b, int(by[j]), int(bx[j])) & np.isin(before, (a, b))
    ids = base.copy(); ids[gap] = before[gap]; base = ids.copy()
    tidy()
# where ranges meet, a corridor can still end in a pocket: clear a wider saddle there
for radius in (30, 45, 60):
    shut = [p for p in passes if p[1] not in pairs_of(ids)]
    if not shut: break
    for label, pair, r, c, _, _ in shut:
        print("widening", label, radius)
        disc = (np.hypot(yy - r, xx - c) <= radius) & np.isin(before, pair)
        gap |= disc; ids[disc] = before[disc]
    tidy()
# Onis is narrow: it keeps its real outline, and the ranges round it are a thin rim on the neighbours' side
onis = before == 43
from_onis = ndi.distance_transform_edt(~onis)
ids[onis & np.isin(ids, RID)] = 43
spare = np.isin(ids, RID) & (from_onis > 9) & (from_onis <= 45)
ids[spare] = before[spare]
tidy()
print("Onis keeps", f"{(ids == 43).sum() / onis.sum():.1%}", "| neighbours", sorted(p for p in pairs_of(ids) if 43 in p))
assert (sea == np.isin(ids, SEAS)).all()
used = [i for i in RID if (ids == i).any()]
assert used == RID, ("ranges with no pixels", [RANGES[n][0] for n, i in enumerate(RID) if i not in used])
LAST = RID[-1]
assert len({rgb(i) for i in range(1, LAST + 1)}) == LAST
colours = np.array([(0, 0, 0)] + [rgb(i)[::-1] for i in range(1, LAST + 1)], np.uint8)
write_bmp(MAP / "provinces.bmp", colours[ids], phead)
mount = np.isin(ids, RID); waste = mount | np.isin(ids, OUTSIDE)

# ---- relief from the DEM; ranges stand a little prouder, passes keep their real height
old_hm, hhead = read_bmp(MAP / "heightmap.bmp")
lift = ndi.gaussian_filter(mount.astype(np.float32), 5) * 9
hm = 96 + 159 * (np.clip(elev, 0, 2650) / 2650) ** 0.78
hm = ndi.gaussian_filter(hm + lift, 0.7)
hm = np.where(sea, old_hm, np.clip(np.rint(hm), 96, 255)).astype(np.uint8)
write_bmp(MAP / "heightmap.bmp", hm, hhead)

terrain, thead = read_bmp(MAP / "terrain.bmp")
terrain[mount] = 6
terrain[~sea & (elev >= 1900)] = 16
write_bmp(MAP / "terrain.bmp", terrain, thead)

_, nhead = read_bmp(MAP / "world_normal.bmp")
hs = ndi.gaussian_filter(hm.astype(float), 0.8)
gx = ndi.sobel(hs, axis=1) / 8; gy = ndi.sobel(hs, axis=0) / 8
nz = np.stack([-gx, gy, np.full_like(gx, 1 / 1.2)], -1); nz /= np.linalg.norm(nz, axis=-1, keepdims=True)
nz = np.array(Image.fromarray(((nz * 0.5 + 0.5) * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS))
write_bmp(MAP / "world_normal.bmp", nz[..., ::-1], nhead)

trees, trhead = read_bmp(MAP / "trees.bmp")
bare = Image.fromarray(((elev >= 1700) & ~sea).astype(np.uint8)).resize(trees.shape[::-1], Image.NEAREST)
trees[np.array(bare) > 0] = 0
write_bmp(MAP / "trees.bmp", trees, trhead)

# ---- colormaps: add the change in hill shading, rocky tone on the ranges, snow on the summits
def bc1(a):
    h, w = a.shape[:2]
    a = np.pad(a, ((0, -h % 4), (0, -w % 4), (0, 0)), "edge").astype(np.int32)
    b = a.reshape(a.shape[0] // 4, 4, a.shape[1] // 4, 4, 3).swapaxes(1, 2).reshape(-1, 16, 3)
    def to565(c): return ((c[:, 0] * 31 + 127) // 255 << 11) | ((c[:, 1] * 63 + 127) // 255 << 5) | ((c[:, 2] * 31 + 127) // 255)
    def from565(v): return np.stack([(v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31], 1)
    c0, c1 = to565(b.max(1)), to565(b.min(1)); e0, e1 = from565(c0), from565(c1)
    pal = np.stack([e0, e1, (2 * e0 + e1) // 3, (e0 + 2 * e1) // 3], 1)
    idx = ((b[:, :, None] - pal[:, None]) ** 2).sum(-1).argmin(-1); idx[c0 == c1] = 0
    out = np.empty(len(b), dtype=[("c0", "<u2"), ("c1", "<u2"), ("idx", "<u4")])
    out["c0"], out["c1"], out["idx"] = c0, c1, (idx.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1)
    return out.tobytes()
size = (W // 2, H // 2)
def half(a): return np.array(Image.fromarray(a.astype(np.float32), "F").resize(size, Image.BILINEAR))
def shade(h):
    h = ndi.gaussian_filter(half(h), 1.5)
    return np.clip((ndi.sobel(h, 1) + ndi.sobel(h, 0)) * 0.25, -14, 14)
delta = ((shade(hm) - shade(old_hm)) * (half(sea) < .5))[..., None]
rock = np.clip(ndi.gaussian_filter(half(mount), 1.5), 0, 1)[..., None] * 0.45
snow = np.clip((half(elev) - 1900) / 400, 0, 1)[..., None] * (half(sea) < .5)[..., None]
for p in sorted((MAP / "terrain").glob("colormap_*.dds")):
    if p.name == "colormap_water.dds": continue
    head = bytearray(p.read_bytes()[:128])
    a = np.array(Image.open(p).convert("RGB")).astype(float) + delta
    a = a * (1 - rock) + np.array((122, 98, 72)) * rock
    a = a * (1 - snow) + np.array((232, 232, 228)) * snow
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGB")
    levels = [bc1(np.array(im))]
    while max(im.size) > 1:
        im = im.resize((max(im.width // 2, 1), max(im.height // 2, 1)), Image.BOX); levels.append(bc1(np.array(im)))
    struct.pack_into("<I", head, 28, len(levels))
    p.write_bytes(bytes(head) + b"".join(levels))

# ---- the one strait: Muros de Nalon - Soto del Barco across the estuary
dry = ~sea & (ndi.distance_transform_edt(~sea) > 2) & (ndi.distance_transform_edt(~(rivers < 12)) > 2)
ay, ax = np.nonzero((ids == 39) & dry); by, bx = np.nonzero((ids == 69) & dry)
pairs_ = []
from scipy.spatial import cKDTree
tree = cKDTree(np.c_[by, bx]); d, j = tree.query(np.c_[ay, ax])
for k in np.argsort(d):
    y0, x0, y1, x1 = ay[k], ax[k], by[j[k]], bx[j[k]]
    line = [(round(y0 + (y1 - y0) * f), round(x0 + (x1 - x0) * f)) for f in np.linspace(0, 1, 80)]
    crossed = [ids[p] for p in line]
    zones = {int(z) for z in crossed if z in SEAS}
    if len(zones) == 1 and set(map(int, crossed)) <= zones | {39, 69}:
        through = zones.pop(); break
else: raise SystemExit("no strait found")
strait = (int(x0), int(H - 1 - y0), int(x1), int(H - 1 - y1))
save(MAP / "adjacencies.csv", "From;To;Type;Through;start_x;start_y;stop_x;stop_y;Comment\n"
     f"39;69;sea;{through};{strait[0]};{strait[1]};{strait[2]};{strait[3]};Barra del Nalon\n-1;-1;;-1;-1;-1;-1;-1;-1\n")

# ---- positions: markers back inside their province; new ones for the ranges
def inner(i):
    d = ndi.distance_transform_edt(np.pad(ids == i, 1))[1:-1, 1:-1]
    y, x = np.unravel_index(np.argmax(d), d.shape); return x + .5, H - y - .5
def nearest_in(mask, x, y):
    my, mx = np.nonzero(mask); k = ((mx + .5 - x) ** 2 + (H - my - .5 - y) ** 2).argmin()
    return mx[k] + .5, H - my[k] - .5
def marks(i):
    x, y = inner(i); return " ".join(f"{q:.3f}" for q in [x, y] * 6 + [0, 0])
def position(m):
    i = int(m[2]); v = [float(q) for q in m[3].split()]; assert len(v) == 14
    if i == 88: return m[1] + marks(88) + m[4]
    if not concejo(i): return m[0]
    for k in (0, 1, 2, 4, 5):
        x, y = v[2 * k], v[2 * k + 1]
        if ids[H - 1 - int(y), int(x)] != i:
            mask = (ids == i) & dry
            v[2 * k], v[2 * k + 1] = nearest_in(mask, x, y)
    return m[1] + " ".join(f"{q:.3f}" for q in v) + m[4]
pos = text(MAP / "positions.txt").replace("#La Colladona", "#" + accented(RANGES[0][0]))
pos, k = re.subn(r"((\d+)=\{\s*position=\{\s*)([^\r\n]*?)([ \t]*\r?\n)", position, pos); assert k == 97
block = re.search(r"^88=\{.*?^\}[ \t]*\r?\n", pos, re.M | re.S)[0]
for n, i in enumerate(RID[1:], 1):
    b = re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda m: m[1] + marks(i) + m[2], block, count=1)
    pos = pos.rstrip() + f"\n#{accented(RANGES[n][0])}\n" + b.replace("88={", f"{i}={{", 1)
save(MAP / "positions.txt", pos)

# ---- text files
new = " ".join(map(str, RID[1:])); everything = " ".join(map(str, RID))
d = defs.replace("La Colladona;x", accented(RANGES[0][0]) + ";x").rstrip("\r\n")
for n, i in enumerate(RID[1:], 1): d += "\n" + ";".join(map(str, (i, *rgb(i), accented(RANGES[n][0]), "x")))
(MAP / "definition.csv").write_bytes((d + "\n").encode("latin-1"))
sub(MAP / "area.txt", r"la_colladona_area\s*=\s*\{[^}]*\}", "# Mountain ranges between concejos (impassable)\ncordilleras_area = {\n\t" + everything + "\n}")
sub(MAP / "region.txt", r"la_colladona_area", "cordilleras_area")
sub(MAP / "continent.txt", r"(europe = \{[^}]*?)(\s*\})", rf"\1 {new}\2")
sub(MAP / "provincegroup.txt", r"(asturias_all = \{[^}]*?) 88\b", r"\1")
sub(MAP / "climate.txt", r"(normal_winter = \{[^}]*?) 88\b", r"\1")
sub(MAP / "climate.txt", r"(impassable = \{[^}]*?)(\s*\})", rf"\1 {everything}\2")
sub(MOD / "common/tradenodes/00_tradenodes.txt", r"(members=\{\s*2 6 15[0-9 ]*?) 88\b", r"\1")
(MOD / "history/provinces/88 - La Colladona.txt").unlink()
loc = MOD / "localisation/replace/asturias_universalis_l_english.yml"
sub(loc, r' PROV88:0 "La Colladona"', f' PROV88:0 "{accented(RANGES[0][0])}"')
sub(loc, r' la_colladona_area:0 "La Colladona"', ' cordilleras_area:0 "Cordilleras"'
    + "".join(f'\n PROV{i}:0 "{accented(RANGES[n][0])}"' for n, i in enumerate(RID[1:], 1)))
for n, i in enumerate(RID):
    name = accented(RANGES[n][0])
    (MOD / f"history/provinces/{i} - {name}.txt").write_text(f"#{i} - {name} (wasteland)\n", encoding="utf-8", newline="\n")

# ---- report
def touching(a):
    out = set()
    for u, w in ((a[1:], a[:-1]), (a[:, 1:], a[:, :-1])):
        m = u != w
        out |= {tuple(sorted(x)) for x in zip(u[m].tolist(), w[m].tolist())}
    return {p for p in out if concejo(p[0]) and concejo(p[1])}
now = touching(ids); was = touching(before)
for label, pair, r, c, m, off in passes:
    print(f"pass {label}: {pair} {m} m, {off} m from the guess, {'open' if pair in now else 'CLOSED'}")
print("no longer neighbours:", sorted(was - now))
seen, todo = {1}, [1]
while todo:
    u = todo.pop()
    for a, b in now | {(39, 69)}:
        for v in ((b,) if a == u else (a,) if b == u else ()):
            if v not in seen: seen.add(v); todo.append(v)
print("unreachable concejos:", sorted(set(range(1, 79)) - seen))
loss = sorted(((1 - (ids == i).sum() / (before == i).sum()), i) for i in range(1, 79))[::-1][:8]
print("most ground lost to mountains:", [(i, f"{v:.0%}") for v, i in loss])
print("ranges", len(RID), "last id", LAST, "| strait", strait, "through", through)

# ---- trade routes that ran over a range now go round it
def route(a, b):
    prev = {a: None}; queue = [a]
    for u in queue:
        for v in sorted(w for p in now for w in p if u in p and w != u):
            if v not in prev: prev[v] = u; queue.append(v)
    out = [b]
    while out[-1] != a: out.append(prev[out[-1]])
    return out[::-1]
def centre(i):
    cy, cx = np.nonzero(ids == i); return cx.mean(), H - cy.mean()
def reroute(m):
    path = list(map(int, m[2].split()))
    if all(tuple(sorted(p)) in now for p in zip(path, path[1:])): return m[0]
    full = [path[0]]
    for a, b in zip(path, path[1:]): full += route(a, b)[1:]
    points = [centre(full[0])]
    for a, b in zip(full, full[1:]):
        (ax_, ay_), (bx_, by_) = centre(a), centre(b); points += [((ax_ + bx_) / 2, (ay_ + by_) / 2), (bx_, by_)]
    print("trade route", path, "->", full)
    return m[1] + " ".join(map(str, full)) + m[3] + " ".join(f"{x:.6f} {y:.6f}" for x, y in points) + m[5]
p = MOD / "common/tradenodes/00_tradenodes.txt"
save(p, re.sub(r"(path=\{\s*)([\d ]+?)(\s*\}\s*control=\{\s*)([\d. ]+?)(\s*\})", reroute, text(p)))

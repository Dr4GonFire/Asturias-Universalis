#!/usr/bin/env python3
"""One-off: the Ria del Eo, from Porto de Abaixo to the sea, at its real width, with a coast for Vegadeo.

The shore is data/raw/eo_ria_mask.png (black = water), traced from a street map screenshot. It is georeferenced with
two town centres (Castropol and Vegadeo), so one game pixel is 62.5 m on the ground: no exaggeration.
The water joins Navia Bay (89). Usage: python3 -I tools/widen_eo.py      (refuses to run twice)
"""
import pathlib, re, runpy, struct
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"; TER = MAP / "terrain"
Image.MAX_IMAGE_PIXELS = None
X0, Y1, RES = 580478.0, 4867994.5, 62.5
SEAS = [79, 80, 81, 82, 83] + list(range(89, 98)); LAKES = [119, 120, 121]; BAY = 89
CROSS = ndi.generate_binary_structure(2, 1)
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
def read_bmp(p):
    b = p.read_bytes(); off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18); n = struct.unpack_from("<H", b, 28)[0] // 8
    a = np.frombuffer(b, np.uint8, offset=off, count=(w * n + 3) // 4 * 4 * h).reshape(h, -1)[::-1, :w * n]
    return (a if n == 1 else a.reshape(h, w, n)).copy(), b[:off]
def write_bmp(p, a, head):
    p.write_bytes(head + np.pad(a.reshape(a.shape[0], -1)[::-1], ((0, 0), (0, -(a.size // a.shape[0]) % 4))).tobytes())

prov, phead = read_bmp(MAP / "provinces.bmp"); H, W = prov.shape[:2]
ids = np.zeros((H, W), np.int32)
for i in range(1, 122): ids[(prov == rgb(i)[::-1]).all(-1)] = i
assert (ids > 0).all()
before = ids.copy()

# ---- the traced shore, moved onto the map grid
img = Image.open(ROOT / "data/raw/eo_ria_mask.png").convert("L")
# the short tidal arm up to Vegadeo is too thin on the screenshot to be traced: add it (about 250 m wide)
ImageDraw.Draw(img).line([(252, 752), (262, 778), (268, 800), (274, 822)], fill=0, width=18, joint="curve")
# smooth away the nicks left by road shields and labels on the screenshot
shore = ndi.median_filter(np.array(img), 9) < 128
utm = Transformer.from_crs(4258, 25829, always_xy=True); geo = Transformer.from_crs(25829, 4258, always_xy=True)
# screenshot pixel -> town centre (lon, lat); the screenshot is north-up Web Mercator
towns = (((385, 352), (-7.03005, 43.52757)), ((277, 838), (-7.05066, 43.46465)))
(pa, ga), (pb, gb) = towns
xa, ya = utm.transform(*ga); xb, yb = utm.transform(*gb)
scale = np.hypot(xa - xb, ya - yb) / np.hypot(pa[0] - pb[0], pa[1] - pb[1])      # metres per screenshot pixel
px, py = np.mean([pa[0], pb[0]]), np.mean([pa[1], pb[1]])
lon0, lat0 = np.mean([ga[0], gb[0]]), np.mean([ga[1], gb[1]])
k = scale / 111320.0
cols, rows = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
box = (slice(560, 960), slice(1150, 1400))
lon, lat = geo.transform(X0 + cols[box] * RES, Y1 - rows[box] * RES)
sx = px + (lon - lon0) * np.cos(np.radians(lat0)) / k
sy = py - (lat - lat0) / k
frac = ndi.map_coordinates(ndi.gaussian_filter(shore.astype(float), 1.5), [sy - 0.5, sx - 0.5], order=1, cval=0)
ria = np.zeros((H, W), bool); ria[box] = frac > 0.5
print(f"screenshot scale {scale:.1f} m/px")

sea0 = np.isin(ids, SEAS)
lab, n = ndi.label(ria | (ids == BAY), CROSS)
new = ria & (lab == np.bincount(lab[ids == BAY]).argmax()) & ~sea0
ids[new] = BAY

# ---- land cut off by the water joins the province beside it on its own bank
for pid in np.unique(before[ndi.binary_dilation(new, CROSS, iterations=3)]):
    if pid in SEAS or pid in LAKES: continue
    lab, n = ndi.label(ids == pid, CROSS)
    if n < 2: continue
    sizes = ndi.sum(ids == pid, lab, range(1, n + 1))
    for j in np.argsort(sizes)[:-1] + 1:
        frag = lab == j
        other = ids[ndi.binary_dilation(frag, CROSS) & ~frag]
        land = other[(other != pid) & ~np.isin(other, SEAS)]
        if len(land): ids[frag] = np.bincount(land).argmax()
        elif sizes[j - 1] < 30: ids[frag] = BAY
for _ in range(20):                                                  # no four provinces at a point
    q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
    xc = np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
    if not len(xc): break
    for y, x in xc:
        cells = [(y, x), (y, (x + 1) % W), (y + 1, x), (y + 1, (x + 1) % W)]
        for u, v in ((0, 1), (2, 3), (0, 2), (1, 3)):
            if (ids[cells[u]] in SEAS) == (ids[cells[v]] in SEAS): ids[cells[v]] = ids[cells[u]]; break
assert not len(xc)
sea = np.isin(ids, SEAS); new = sea & ~sea0; wet = sea | np.isin(ids, LAKES)
assert not (sea0 & ~sea).any() and ndi.label(ids == BAY, CROSS)[1] == 1
colours = np.zeros((122, 3), np.uint8)
for i in range(1, 122): colours[i] = rgb(i)[::-1]
write_bmp(MAP / "provinces.bmp", colours[ids], phead)

# ---- relief, terrain
hm, hhead = read_bmp(MAP / "heightmap.bmp")
d = ndi.distance_transform_edt(~new)
bank = ~wet & (d <= 8)
hm[bank] = np.maximum(96, np.minimum(hm[bank], 96 + (d[bank] - 1) * 4)).astype(np.uint8)
hm[new] = 88
write_bmp(MAP / "heightmap.bmp", hm, hhead)
terrain, thead = read_bmp(MAP / "terrain.bmp"); terrain[new] = 15; write_bmp(MAP / "terrain.bmp", terrain, thead)

# ---- the river now ends where the ria starts: drop everything downstream of its first touch of the water
rivers, rhead = read_bmp(MAP / "rivers.bmp")
line = rivers < 12
lab, n = ndi.label(line, CROSS)
eo = [j for j in range(1, n + 1) if ((lab == j) & new).any()]
assert len(eo) == 1, eo
piece = lab == eo[0]
(source,) = [tuple(p) for p in np.argwhere(piece & (rivers == 0))]
keep = np.zeros_like(piece); keep[source] = True
reach = ndi.binary_dilation(new, CROSS)
while not (keep & reach).any():                                      # grow from the source until the shore
    grown = ndi.binary_dilation(keep, CROSS) & piece & ~new
    assert (grown != keep).any(); keep = grown
rivers[piece & ~keep] = 255
rivers[new] = 254
write_bmp(MAP / "rivers.bmp", rivers, rhead)
print("river px removed", int((piece & ~keep).sum()), "kept", int(keep.sum()))

# ---- normal map and trees, only where the ground changed
_, nhead = read_bmp(MAP / "world_normal.bmp"); normal = read_bmp(MAP / "world_normal.bmp")[0]
hs = ndi.gaussian_filter(hm.astype(float), 0.8)
gx = ndi.sobel(hs, axis=1) / 8; gy = ndi.sobel(hs, axis=0) / 8
nz = np.stack([-gx, gy, np.full_like(gx, 1 / 1.2)], -1); nz /= np.linalg.norm(nz, axis=-1, keepdims=True)
nz = np.array(Image.fromarray(((nz * 0.5 + 0.5) * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS))[..., ::-1]
near = np.array(Image.fromarray((d <= 10).astype(np.uint8) * 255).resize((W // 2, H // 2), Image.BILINEAR)) > 0
normal[near] = nz[near]
write_bmp(MAP / "world_normal.bmp", normal, nhead)
trees, trhead = read_bmp(MAP / "trees.bmp")
trees[np.array(Image.fromarray(new.astype(np.uint8)).resize(trees.shape[::-1], Image.NEAREST)) > 0] = 0
write_bmp(MAP / "trees.bmp", trees, trhead)

# ---- colormaps: give the new water the open sea's tone, rewriting only the DXT1 blocks it touches
src = (ROOT / "tools/import_orbis.py").read_text(encoding="utf-8")
env = dict(np=np); exec(src[src.index("def bc("):src.index("def dds(")], env)
def decode(buf, bw, bh):
    b = np.frombuffer(buf, dtype=[("c0", "<u2"), ("c1", "<u2"), ("idx", "<u4")])
    def c(v): v = v.astype(int); return np.stack([(v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31], 1)
    e0, e1 = c(b["c0"]), c(b["c1"])
    pal = np.stack([e0, e1, (2 * e0 + e1) // 3, (e0 + 2 * e1) // 3], 1)
    i = (b["idx"][:, None] >> (2 * np.arange(16, dtype=np.uint32))) & 3
    px_ = pal[np.arange(len(b))[:, None], i]
    return px_.reshape(bh, bw, 4, 4, 3).swapaxes(1, 2).reshape(bh * 4, bw * 4, 3)
for f in sorted(TER.glob("colormap_*.dds")):
    data = bytearray(f.read_bytes())
    h, w = struct.unpack_from("<II", data, 12); levels = max(struct.unpack_from("<I", data, 28)[0], 1); at = 128
    for level in range(levels):
        lw, lh = max(w >> level, 1), max(h >> level, 1); bw, bh = (lw + 3) // 4, (lh + 3) // 4
        m = np.array(Image.fromarray(new.astype(np.uint8) * 255).resize((lw, lh), Image.BOX)) > 127
        if m.any():
            a = decode(bytes(data[at:at + bw * bh * 8]), bw, bh)[:lh, :lw].astype(float)
            open_sea = np.array(Image.fromarray(sea0.astype(np.uint8) * 255).resize((lw, lh), Image.BOX)) > 250
            _, near_ = ndi.distance_transform_edt(~ndi.binary_erosion(open_sea, iterations=2 if level < 2 else 0) if level < 2 else ~open_sea, return_indices=True)
            tone = np.median(a[open_sea], 0)
            a[m] = tone + (a[tuple(i[m] for i in near_)] - tone) * 0.3
            for by, bx in {(y // 4, x // 4) for y, x in np.argwhere(m)}:
                tile = a[by * 4:by * 4 + 4, bx * 4:bx * 4 + 4]
                tile = np.pad(tile, ((0, 4 - tile.shape[0]), (0, 4 - tile.shape[1]), (0, 0)), "edge")
                rgba = np.dstack([tile.clip(0, 255), np.full((4, 4), 255)]).astype(np.uint8)
                p = at + (by * bw + bx) * 8; data[p:p + 8] = env["bc"](rgba, False)
        at += bw * bh * 8
    f.write_bytes(bytes(data))

# ---- positions: markers back on their own dry land, ports on the ria
dry = ~wet & (ndi.distance_transform_edt(~wet) > 2) & (ndi.distance_transform_edt(~(rivers < 12)) > 2)
def nearest_in(mask, x, y):
    my, mx = np.nonzero(mask); j = ((mx + .5 - x) ** 2 + (H - my - .5 - y) ** 2).argmin()
    return mx[j] + .5, H - my[j] - .5
def town(lonlat):
    x, y = utm.transform(*lonlat); return (x - X0) / RES, H - (Y1 - y) / RES
ports = {i: town(g) for i, g in ((17, ga), (74, gb))}
def position(m):
    i = int(m[2]); v = [float(q) for q in m[3].split()]; assert len(v) == 14
    mine = ids == i
    if i not in SEAS and i not in LAKES:
        for j in (0, 1, 2, 4, 5):
            x, y = v[2 * j], v[2 * j + 1]
            if ids[H - 1 - int(y), int(x)] != i: v[2 * j], v[2 * j + 1] = nearest_in(mine & dry, x, y)
    if i in ports:
        v[6], v[7] = nearest_in(new & ndi.binary_dilation(mine, CROSS), *ports[i])
    return m[1] + " ".join(f"{q:.3f}" for q in v) + m[4]
p = MAP / "positions.txt"
pos, count = re.subn(r"((\d+)=\{\s*position=\{\s*)([^\r\n]*?)([ \t]*\r?\n)", position, p.read_bytes().decode("utf-8", "surrogateescape"))
assert count == 121
p.write_bytes(pos.encode("utf-8", "surrogateescape"))

# ---- report
def coast(a): return set(np.unique(a[ndi.binary_dilation(np.isin(a, SEAS), CROSS) & ~np.isin(a, SEAS)]).tolist())
print("new water px", int(new.sum()), "| newly coastal", sorted(coast(ids) - coast(before)))
for i in (17, 74, 84):
    print(" ", i, int((before == i).sum()), "->", int((ids == i).sum()), "| pieces", ndi.label(ids == i, CROSS)[1],
          "| coast px", int((ndi.binary_dilation(sea, CROSS) & (ids == i)).sum()))
width = [(r, int(new[r].sum())) for r in range(740, 860, 10)]
print("water width by row (m):", [(r, int(n * RES)) for r, n in width])

#!/usr/bin/env python3
"""One-off: redraw Gijon Bay after real life (El Musel, Cimadevilla, the beaches of Poniente and San Lorenzo),
traced from data/raw/gijon_bay_mask.png, and clear the trees standing in the water there and in the Nalon estuary.
Scale is about 1.35x real life so the landmarks read on the map. Usage: python3 -I tools/reshape_gijon_bay.py
"""
import pathlib, struct, re
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"; TER = MAP / "terrain"
Image.MAX_IMAGE_PIXELS = None
CROSS = ndi.generate_binary_structure(2, 1)
def rd(p, enc="utf-8"): return p.read_bytes().decode(enc, "surrogateescape")
def wr(p, t, enc="utf-8"): p.write_bytes(t.encode(enc, "surrogateescape"))
def sub(p, pattern, repl, enc="utf-8"):
    t, k = re.subn(pattern, repl, rd(p, enc)); assert k == 1, (p.name, pattern, k); wr(p, t, enc)
def read_bmp(p):
    b = p.read_bytes(); off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18); n = struct.unpack_from("<H", b, 28)[0] // 8
    a = np.frombuffer(b, np.uint8, offset=off, count=(w * n + 3) // 4 * 4 * h).reshape(h, -1)[::-1, :w * n]
    return (a if n == 1 else a.reshape(h, w, n)).copy(), b[:off]
def write_bmp(p, a, head):
    p.write_bytes(head + np.pad(a.reshape(a.shape[0], -1)[::-1], ((0, 0), (0, -(a.size // a.shape[0]) % 4))).tobytes())

defs = rd(MAP / "definition.csv", "cp1252")
prov, phead = read_bmp(MAP / "provinces.bmp"); H, W = prov.shape[:2]
code = prov[..., 2].astype(np.int32) << 16 | prov[..., 1].astype(np.int32) << 8 | prov[..., 0]
ids = np.zeros((H, W), np.int32); colour = {}
for line in defs.splitlines()[1:]:
    f = line.split(";"); i = int(f[0]); colour[i] = tuple(map(int, f[1:4]))
    ids[code == (colour[i][0] << 16 | colour[i][1] << 8 | colour[i][2])] = i
assert (ids > 0).all()
before = ids.copy()
dm = rd(MAP / "default.map")
SEAS = [int(v) for v in re.search(r"sea_starts = \{([^}]*)\}", dm)[1].split()]
LAKES = [int(v) for v in re.search(r"lakes = \{([^}]*)\}", dm)[1].split()]
sea0 = np.isin(ids, SEAS)
ZONES = [93, 97, 376, 377]

# ---- screenshot -> map: map = S * pixel + T (checked against the Aboño and Piles river mouths)
S, T = 0.15, np.array((2935.5, 576.75))
def at(x, y): return S * np.array((x, y), float) + T
m = Image.open(ROOT / "data/raw/gijon_bay_mask.png").convert("L")
d = ImageDraw.Draw(m)
for box in ((480, 0, 600, 510), (600, 500, 750, 523), (835, 395, 925, 436), (990, 420, 1017, 445)):
    d.rectangle(box, fill=0)                         # ferry line and place names lying on the water
shot = np.array(m) > 127                             # True = land
yy, xx = np.mgrid[0:H, 0:W]
box = (slice(570, 690), slice(2955, 3090))
sx = (xx[box] + .5 - T[0]) / S; sy = (yy[box] + .5 - T[1]) / S
frac = ndi.map_coordinates(ndi.gaussian_filter(shot.astype(float), 2.5), [sy - .5, sx - .5], order=1, mode="nearest")
land = np.zeros((H, W), bool); land[box] = frac > .5
def shape(points, width=None):
    im = Image.new("1", (W, H)); dr = ImageDraw.Draw(im)
    pts = [tuple(at(*p)) for p in points]
    dr.line(pts, fill=1, width=width) if width else dr.polygon(pts, fill=1)
    return np.array(im)
# thin works that would break up at this size, and a slightly fuller Cimadevilla
for line, w in (([(320, 135), (475, 70)], 5), ([(470, 72), (482, 135)], 3), ([(320, 135), (345, 230), (330, 280)], 7),
                ([(330, 280), (425, 252)], 5), ([(420, 250), (472, 236)], 2), ([(345, 505), (420, 395), (400, 362)], 6)):
    land |= shape(line, w)
land |= shape([(548, 515), (556, 488), (575, 474), (597, 482), (608, 505), (603, 525), (585, 540), (560, 540)])
# no one-pixel slips, islets or ragged docks
port_box = np.zeros_like(land); port_box[590:668, 2965:3012] = True
land[port_box] = ndi.binary_closing(land, np.ones((3, 3)))[port_box]
land = ndi.median_filter(land.astype(np.uint8), 3) > 0
# only the coast inside this outline changes
area = shape([(225, 25), (520, 25), (700, 300), (985, 385), (985, 600), (760, 640), (420, 640), (230, 520), (160, 300), (200, 150)])
dry = area & land; wet_new = area & ~land

# ---- hand the changed pixels over
new_land = dry & np.isin(ids, ZONES)
near = ndi.distance_transform_edt(np.isin(ids, SEAS + LAKES), return_distances=False, return_indices=True)
ids[new_land] = ids[tuple(near)][new_land]
new_water = wet_new & ~np.isin(ids, SEAS)
near = ndi.distance_transform_edt(~np.isin(ids, ZONES), return_distances=False, return_indices=True)
ids[new_water] = ids[tuple(near)][new_water]

def tidy():
    for z in ZONES + [24, 14]:
        lab, n = ndi.label(ids == z, CROSS)
        if n < 2: continue
        sizes = ndi.sum(ids == z, lab, range(1, n + 1))
        for j in np.argsort(sizes)[:-1] + 1:
            frag = lab == j
            ring = ids[ndi.binary_dilation(frag, CROSS) & ~frag]
            same = ring[(ring != z) & (np.isin(ring, SEAS) == (z in SEAS))]
            assert sizes[j - 1] < 600, (z, int(sizes[j - 1]))
            ids[frag] = np.bincount(same if len(same) else ring[ring != z]).argmax()
tidy()
for _ in range(30):
    q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
    xc = np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
    if not len(xc): break
    for y, x in xc:
        cells = [(y, x), (y, x + 1), (y + 1, x), (y + 1, x + 1)]
        for u, v in ((0, 1), (2, 3), (0, 2), (1, 3)):
            if (ids[cells[u]] in SEAS) == (ids[cells[v]] in SEAS): ids[cells[v]] = ids[cells[u]]; break
    tidy()
assert not len(xc)
for z in SEAS: assert ndi.label(ids == z, CROSS)[1] == 1, z
for z in (97, 376, 377):
    n = int(((ids == 93) & ndi.binary_dilation(ids == z, CROSS)).sum()); print("Gijon Bay borders", z, "along", n, "px"); assert n >= 3
sea = np.isin(ids, SEAS); wet = sea | np.isin(ids, LAKES)
new = sea & ~sea0; gone = sea0 & ~sea
lut = np.zeros((max(colour) + 1, 3), np.uint8)
for i, c in colour.items(): lut[i] = c[::-1]
write_bmp(MAP / "provinces.bmp", lut[ids], phead)

# ---- rivers: trimmed where the water advanced, carried to the new shore where it retreated
rivers, rhead = read_bmp(MAP / "rivers.bmp")
mouths = [p for p in np.argwhere((rivers < 12) & ndi.binary_dilation(sea0, CROSS)) if area[tuple(p)] or ndi.binary_dilation(area, iterations=3)[tuple(p)]]
rivers[new] = 254
rivers[gone] = 255
for y, x in mouths:
    if wet[y, x] or wet[y - 1:y + 2, x].any() or wet[y, x - 1:x + 2].any(): continue
    dist, idx = ndi.distance_transform_edt(~wet, return_indices=True)
    ty, tx = idx[0][y, x], idx[1][y, x]; width = rivers[y, x]; cy, cx = y, x
    while abs(cy - ty) + abs(cx - tx) > 1:
        if abs(cy - ty) >= abs(cx - tx): cy += np.sign(ty - cy)
        else: cx += np.sign(tx - cx)
        rivers[cy, cx] = width
    print("river carried to the shore from", (x, y), "to", (cx, cy))
write_bmp(MAP / "rivers.bmp", rivers, rhead)

# ---- relief and terrain
hm, hhead = read_bmp(MAP / "heightmap.bmp")
terrain, thead = read_bmp(MAP / "terrain.bmp")
near = ndi.distance_transform_edt(before != 0, return_distances=False, return_indices=True)
_, near = ndi.distance_transform_edt(sea0 | gone, return_indices=True)
terrain[gone] = terrain[tuple(near)][gone]
terrain[new] = 15
dist = ndi.distance_transform_edt(~wet)
coast = area & ~wet
hm[coast] = np.minimum(np.where(hm[coast] < 96, 96, hm[coast]), 96 + np.minimum(dist[coast] - 1, 30) * 4).astype(np.uint8)
hill = shape([(556, 505), (570, 482), (592, 484), (600, 505), (585, 522), (565, 522)]) & ~wet
hm[hill] = np.maximum(hm[hill], 104)              # Santa Catalina hill
hm[new] = 88
write_bmp(MAP / "heightmap.bmp", hm, hhead)
write_bmp(MAP / "terrain.bmp", terrain, thead)
normal, nhead = read_bmp(MAP / "world_normal.bmp")
hs = ndi.gaussian_filter(hm.astype(float), 0.8)
gx = ndi.sobel(hs, axis=1) / 8; gy = ndi.sobel(hs, axis=0) / 8
nz = np.stack([-gx, gy, np.full_like(gx, 1 / 1.2)], -1); nz /= np.linalg.norm(nz, axis=-1, keepdims=True)
nz = np.array(Image.fromarray(((nz * 0.5 + 0.5) * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS))[..., ::-1]
touched = np.array(Image.fromarray((ndi.binary_dilation(area, iterations=4)).astype(np.uint8) * 255).resize((W // 2, H // 2), Image.BILINEAR)) > 0
normal[touched] = nz[touched]
write_bmp(MAP / "world_normal.bmp", normal, nhead)

# ---- trees: none within reach of the water of Gijon Bay or the Nalon estuary, none on the city front
trees, trhead = read_bmp(MAP / "trees.bmp")
water = sea & (np.isin(ids, [93]) | (ids == 124))
reach = ndi.distance_transform_edt(~water) <= 12
reach |= ndi.binary_dilation(area, iterations=4)
cells = np.array(Image.fromarray(reach.astype(np.uint8) * 255).resize(trees.shape[::-1], Image.BOX)) > 0
print("tree cells cleared", int((trees[cells] > 0).sum()))
trees[cells] = 0
write_bmp(MAP / "trees.bmp", trees, trhead)

# ---- colormaps: sea tone on new water; sand on the beaches, stone on the port, warm roofs in the old town
shore = ~wet & (ndi.distance_transform_edt(~wet) <= 5.5)     # a sand band along the two beaches only
beaches = shore & (shape([(440, 500), (540, 500), (540, 580), (440, 580)]) | shape([(598, 515), (750, 515), (750, 600), (598, 600)]))
port = shape([(230, 25), (490, 40), (490, 300), (445, 420), (330, 520), (270, 330), (300, 130)])
town = shape([(550, 520), (557, 488), (575, 473), (598, 482), (610, 505), (600, 535), (560, 545)])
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
paints = [(beaches & ~wet, (236, 208, 140), 1.0), (port & ~wet, (150, 145, 135), .85), (town & ~wet, (168, 112, 86), .8)]
for f in sorted(TER.glob("colormap_*.dds")):
    data = bytearray(f.read_bytes())
    h, w = struct.unpack_from("<II", data, 12); levels = max(struct.unpack_from("<I", data, 28)[0], 1); pos = 128
    for level in range(levels):
        lw, lh = max(w >> level, 1), max(h >> level, 1); bw, bh = (lw + 3) // 4, (lh + 3) // 4
        def small(mask): return np.array(Image.fromarray(mask.astype(np.uint8) * 255).resize((lw, lh), Image.BOX)) / 255
        water_, land_ = small(new) > .5, small(gone) > .5
        layers = [(small(k), c, s) for k, c, s in paints]
        changed = water_ | land_
        for k, _, _ in layers: changed |= k > .25
        if changed.any() and level < 4:
            a = decode(bytes(data[pos:pos + bw * bh * 8]), bw, bh)[:lh, :lw].astype(float)
            old_sea, old_land = small(sea0 & sea) > .99, small(~sea0 & ~sea) > .99
            for mask, source in ((water_, old_sea), (land_, old_land)):
                if mask.any() and source.any():
                    _, n_ = ndi.distance_transform_edt(~source, return_indices=True)
                    a[mask] = a[tuple(i[mask] for i in n_)]
            for k, c, s in layers:
                alpha = (np.clip(k * 1.6, 0, 1) * s)[..., None]
                a = a * (1 - alpha) + np.array(c) * alpha
            for by, bx in {(y // 4, x // 4) for y, x in np.argwhere(changed)}:
                tile = a[by * 4:by * 4 + 4, bx * 4:bx * 4 + 4]
                tile = np.pad(tile, ((0, 4 - tile.shape[0]), (0, 4 - tile.shape[1]), (0, 0)), "edge")
                rgba = np.dstack([tile.clip(0, 255), np.full((4, 4), 255)]).astype(np.uint8)
                p = pos + (by * bw + bx) * 8; data[p:p + 8] = env["bc"](rgba, False)
        pos += bw * bh * 8
    f.write_bytes(bytes(data))

# ---- positions
pos = rd(MAP / "positions.txt", "cp1252")
def block(z): return re.search(rf"^{z}=\{{.*?^\}}", pos, re.M | re.S)[0]
def values(z): return [float(v) for v in re.search(r"position=\{\s*([^\r\n]+)", block(z))[1].split()]
def put(z, v):
    global pos
    line = " ".join(f"{q:.3f}" for q in v)
    pos = pos.replace(block(z), re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda g: g[1] + line + g[2], block(z), count=1))
inland = ~wet & (ndi.distance_transform_edt(~wet) > 2) & (ndi.distance_transform_edt(~(rivers < 12)) > 2)
def nearest(mask, p):
    my, mx = np.nonzero(mask); j = ((mx + .5 - p[0]) ** 2 + (my + .5 - p[1]) ** 2).argmin()
    return mx[j] + .5, H - my[j] - .5
def usable(z, v, j): return ids[H - 1 - int(v[2 * j + 1]), int(v[2 * j])] == z
v = values(24)
v[0], v[1] = nearest(inland & (ids == 24), at(590, 640))                       # the city, behind Cimadevilla
for j in (1, 2, 4, 5):
    if not usable(24, v, j): v[2 * j], v[2 * j + 1] = nearest(inland & (ids == 24), (v[2 * j], H - v[2 * j + 1]))
v[6], v[7] = nearest((ids == 93) & ndi.binary_dilation(ids == 24, CROSS), at(385, 330))   # the port: El Musel
put(24, v)
v = values(14)
for j in (0, 1, 2, 4, 5):
    if not usable(14, v, j): v[2 * j], v[2 * j + 1] = nearest(inland & (ids == 14), (v[2 * j], H - v[2 * j + 1]))
if not (ndi.binary_dilation(ids == 14, CROSS) & sea)[H - 1 - int(v[7]), int(v[6])]: print("check port of 14")
put(14, v)
for z in (93, 97):
    v = values(z)
    if z == 93 or not all(usable(z, v, j) for j in range(6)):
        k = ndi.distance_transform_edt(np.pad(ids == z, 1))[1:-1, 1:-1]
        r, c = np.unravel_index(k.argmax(), k.shape); put(z, [c + .5, H - r - .5] * 6 + [0, 0])
wr(MAP / "positions.txt", pos, "cp1252")
for z in (93, 97, 376, 377, 24, 14): print(z, int((before == z).sum()), "->", int((ids == z).sum()), "px")

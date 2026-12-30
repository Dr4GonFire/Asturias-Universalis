#!/usr/bin/env python3
"""One-off: finer Gijon waterfront (Arbeyal, the piers, Poniente, the marina, Cimadevilla with its west arm, San Lorenzo).
The northern port stays as it is. Run once, after reshape_gijon_bay.py. Usage: python3 -I tools/detail_gijon_front.py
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

# ---- the south waterfront, drawn by hand on a closer screenshot; points are screenshot pixels
# x is stretched piece by piece and y about twice life size, so that each landmark is wide enough to show
def at(x, y): return (float(np.interp(x, [60, 560, 830, 1085, 1202], [2981, 2999, 3016, 3032, 3039])), 663 + (y - 700) * .085)
yy, xx = np.mgrid[0:H, 0:W]
def draw_map(points, width=None):
    im = Image.new("1", (W, H)); dr = ImageDraw.Draw(im)
    dr.line(points, fill=1, width=width, joint="curve") if width else dr.polygon(points, fill=1)
    return np.array(im)
def shape(points, width=None): return draw_map([at(*p) for p in points], width)

COAST = [(120, 640), (150, 668), (200, 672), (235, 668), (250, 705), (300, 712), (330, 670),          # Arbeyal
         (400, 662), (465, 668), (462, 728), (568, 732), (590, 690), (568, 672),          # Coroña, aquarium basin
         (610, 640), (622, 688), (655, 718), (705, 730), (755, 720), (786, 694), (792, 660), (832, 638),  # Poniente
         (848, 688), (885, 695), (915, 662), (912, 622), (895, 590), (888, 555),                       # marina
         (885, 520), (895, 490), (915, 470), (950, 462), (985, 478), (1035, 478), (1062, 495), (1055, 525),
         (1090, 540), (1085, 575), (1050, 590), (1055, 625), (1065, 655)]                              # Cimadevilla
LORENZO = [(3034, 663), (3038, 666), (3042, 668), (3047, 668), (3052, 664), (3056, 656), (3059, 648)]
drawn = draw_map([(2978, 651), at(*COAST[0])] + [at(*p) for p in COAST] + LORENZO + [(3064, 648), (3064, 685), (2978, 685)])
west_arm = shape([(905, 545), (860, 548), (822, 568), (790, 594)], 3)
pier = shape([(420, 668), (495, 645), (575, 612)], 3)
drawn |= draw_map([(2980, 646), (2997, 646), (2993, 650), (2985, 657), (2980, 656)]) | west_arm | pier | shape([(212, 640), (230, 668)], 2)

area = draw_map([(2978, 649), (3003, 649), (3003, 635), (3059, 635), (3059, 676), (2978, 676)])
land = ~np.isin(ids, SEAS + LAKES)
land[area] = drawn[area]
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
hill = shape([(915, 485), (960, 475), (1030, 490), (1040, 530), (980, 545), (925, 525)]) & ~wet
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
reach = ndi.binary_dilation(area, iterations=4)
cells = np.array(Image.fromarray(reach.astype(np.uint8) * 255).resize(trees.shape[::-1], Image.BOX)) > 0
print("tree cells cleared", int((trees[cells] > 0).sum()))
trees[cells] = 0
write_bmp(MAP / "trees.bmp", trees, trhead)

# ---- colormaps: sea tone on new water; sand on the beaches, stone on the port, warm roofs in the old town
shore = ~wet & (ndi.distance_transform_edt(~wet) <= 4.5)
beaches = shore & (shape([(600, 600), (800, 600), (800, 760), (600, 760)]) | shape([(130, 600), (240, 600), (240, 690), (130, 690)])
                   | draw_map([(3031, 652), (3056, 652), (3056, 675), (3031, 675)]))
town = shape([(886, 520), (915, 470), (1035, 478), (1090, 540), (1045, 625), (1000, 660), (930, 640), (900, 580)])
port = west_arm | pier | shape([(230, 660), (480, 650), (560, 700), (460, 760), (250, 720)])
reset = area & ~wet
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
        water_, land_ = small(new) > .5, small(gone | reset) > .5
        layers = [(small(k), c, s) for k, c, s in paints]
        changed = water_ | land_
        for k, _, _ in layers: changed |= k > .25
        if changed.any() and level < 4:
            a = decode(bytes(data[pos:pos + bw * bh * 8]), bw, bh)[:lh, :lw].astype(float)
            old_sea, old_land = small(sea0 & sea) > .99, small(~sea0 & ~sea & ~ndi.binary_dilation(area, iterations=6)) > .99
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
for z in (24, 93):
    v = values(z)
    if z == 24:
        for j in (0, 1, 2, 4, 5):
            if not usable(z, v, j): v[2 * j], v[2 * j + 1] = nearest(inland & (ids == z), (v[2 * j], H - v[2 * j + 1])); print("moved marker", j)
        if not ((ids == 93) & ndi.binary_dilation(ids == 24, CROSS))[H - 1 - int(v[7]), int(v[6])]:
            v[6], v[7] = nearest((ids == 93) & ndi.binary_dilation(ids == 24, CROSS), (v[6], H - v[7])); print("moved port")
    elif not all(usable(z, v, j) for j in range(6)):
        k = ndi.distance_transform_edt(np.pad(ids == z, 1))[1:-1, 1:-1]
        r, c = np.unravel_index(k.argmax(), k.shape); v = [c + .5, H - r - .5] * 6 + [0, 0]
    put(z, v)
wr(MAP / "positions.txt", pos, "cp1252")
for z in (93, 24): print(z, int((before == z).sum()), "->", int((ids == z).sum()), "px")

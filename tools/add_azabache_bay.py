#!/usr/bin/env python3
"""One-off: Azabache Bay (377), cut from Villaviciosa Bay (94) as drawn on screenshots, and the Ria de Villaviciosa
as part of Villaviciosa Bay (no new zone for it), traced from data/raw/villaviciosa_ria_mask.png.
The small lobe of 94 north-west of the drawn line joins Cantabrian Sea 376; Azabache keeps a strip to Gijon Bay.
Usage: python3 -I tools/add_azabache_bay.py      (refuses to run twice)
"""
import pathlib, re, struct
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"; TER = MAP / "terrain"
Image.MAX_IMAGE_PIXELS = None
CROSS = ndi.generate_binary_structure(2, 1)
NEW_ZONE, NAME, BAY, OPEN, GIJON, PORT_OF = 377, "Azabache Bay", 94, 376, 93, 76
X0, Y1, RES = 580478.0, 4867994.5, 62.5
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
if re.search(rf"^{NEW_ZONE};", defs, re.M): raise SystemExit("already applied")
prov, phead = read_bmp(MAP / "provinces.bmp"); H, W = prov.shape[:2]
code = prov[..., 2].astype(np.int32) << 16 | prov[..., 1].astype(np.int32) << 8 | prov[..., 0]
ids = np.zeros((H, W), np.int32); colour = {}
for line in defs.splitlines()[1:]:
    f = line.split(";"); i = int(f[0]); colour[i] = tuple(map(int, f[1:4]))
    ids[code == (colour[i][0] << 16 | colour[i][1] << 8 | colour[i][2])] = i
assert (ids > 0).all()
before = ids.copy()
colour[NEW_ZONE] = (NEW_ZONE * 67 % 256, NEW_ZONE * 131 % 256, (NEW_ZONE * 193 + NEW_ZONE // 256 * 101) % 256)
assert len(set(colour.values())) == len(colour)
OLD_SEAS = [int(v) for v in re.search(r"sea_starts = \{([^}]*)\}", rd(MAP / "default.map"))[1].split()]
SEAS = OLD_SEAS + [NEW_ZONE]
LAKES = [int(v) for v in re.search(r"lakes = \{([^}]*)\}", rd(MAP / "default.map"))[1].split()]
sea0 = np.isin(ids, OLD_SEAS)

# ---- the two drawn lines, in provinces.bmp pixels (row 0 = top)
WEST = [(3070, 622), (3077, 630), (3090, 626), (3106, 617), (3116, 614), (3134, 604), (3141, 594), (3143, 581), (3149, 568), (3160, 562), (3165, 530)]
EAST = [(3390, 530), (3388, 557), (3376, 580), (3360, 596), (3352, 613), (3350, 629), (3350, 700)]
poly = Image.new("1", (W, H)); ImageDraw.Draw(poly).polygon(WEST + EAST + [(3070, 700)], fill=1)
ids[(before == BAY) & np.array(poly)] = NEW_ZONE
yy, xx = np.mgrid[0:H, 0:W]
ids[(ids == BAY) & (xx < 3200)] = OPEN

# ---- the ria: the traced water, plus a centre line so the narrow reaches stay visible on the map
TOWNS = (((345, 617), (-5.4348, 43.4814)), ((502, 108), (-5.3995, 43.5475)))   # screenshot pixel -> lon, lat
utm = Transformer.from_crs(4258, 25829, always_xy=True)
def grid(lonlat):
    x, y = utm.transform(*lonlat); return np.array([(x - X0) / RES, (Y1 - y) / RES])
(pa, ga), (pb, gb) = TOWNS
ma, mb = grid(ga), grid(gb)
scale = np.linalg.norm(ma - mb) / np.linalg.norm(np.subtract(pa, pb))
shift = (ma + mb) / 2 - scale * np.add(pa, pb) / 2
shot = np.array(Image.open(ROOT / "data/raw/villaviciosa_ria_mask.png").convert("L")) < 128
shot[:165] = False                                  # open sea is already on the map
shot[:, :380] = False; shot[:, 700:] = False
shot = ndi.binary_closing(shot, iterations=3)
box = (slice(600, 780), slice(3300, 3450))
sx = (xx[box] + .5 - shift[0]) / scale; sy = (yy[box] + .5 - shift[1]) / scale
frac = ndi.map_coordinates(ndi.gaussian_filter(shot.astype(float), 1.5), [sy - .5, sx - .5], order=1, cval=0)
ria = np.zeros((H, W), bool); ria[box] = frac > .4
CENTRE = [(625, 160), (630, 195), (633, 225), (629, 252), (612, 278), (592, 300), (586, 330), (566, 358), (525, 376), (482, 386), (450, 397), (431, 412), (423, 440), (412, 460)]
pts = [scale * np.array(p) + shift for p in CENTRE]
line = Image.new("1", (W, H)); draw = ImageDraw.Draw(line)
for k, (a, b) in enumerate(zip(pts, pts[1:])):
    draw.line([tuple(a), tuple(b)], fill=1, width=6 if k < 7 else 5 if k < 10 else 4)
ria |= np.array(line)
ria = ndi.binary_fill_holes(ria | sea0) & ~sea0
lab, n = ndi.label(ria | (ids == BAY), CROSS)
new = ria & (lab == np.bincount(lab[ids == BAY]).argmax())
assert set(np.unique(before[new]).tolist()) == {PORT_OF}, np.unique(before[new])
ids[new] = BAY

# ---- tidy: stray crumbs, land cut off by the water, no four provinces at a point
for z in (BAY, NEW_ZONE, OPEN, PORT_OF):
    lab, n = ndi.label(ids == z, CROSS)
    if n < 2: continue
    sizes = ndi.sum(ids == z, lab, range(1, n + 1))
    for j in np.argsort(sizes)[:-1] + 1:
        frag = lab == j
        ring = ids[ndi.binary_dilation(frag, CROSS) & ~frag]
        ring = ring[(ring != z) & (ring != GIJON) & (np.isin(ring, SEAS) == (z in SEAS))]
        assert sizes[j - 1] < 400, (z, int(sizes[j - 1]))
        ids[frag] = np.bincount(ring).argmax() if len(ring) else BAY
for _ in range(20):
    q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
    xc = np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
    if not len(xc): break
    for y, x in xc:
        cells = [(y, x), (y, x + 1), (y + 1, x), (y + 1, x + 1)]
        for u, v in ((0, 1), (2, 3), (0, 2), (1, 3)):
            if (ids[cells[u]] in SEAS) == (ids[cells[v]] in SEAS) and ids[cells[v]] != GIJON: ids[cells[v]] = ids[cells[u]]; break
assert not len(xc) and ((before == GIJON) == (ids == GIJON)).all()
sea = np.isin(ids, SEAS); new = sea & ~sea0; wet = sea | np.isin(ids, LAKES)
assert not (sea0 & ~sea).any()
for z in SEAS: assert ndi.label(ids == z, CROSS)[1] == 1, z
strip = int(((ids == GIJON) & ndi.binary_dilation(ids == NEW_ZONE, CROSS)).sum())
assert strip >= 5; print("Azabache Bay borders Gijon Bay along", strip, "px")
lut = np.zeros((NEW_ZONE + 1, 3), np.uint8)
for i, c in colour.items(): lut[i] = c[::-1]
write_bmp(MAP / "provinces.bmp", lut[ids], phead)

# ---- relief, terrain
hm, hhead = read_bmp(MAP / "heightmap.bmp")
d = ndi.distance_transform_edt(~new)
bank = ~wet & (d <= 8)
hm[bank] = np.maximum(96, np.minimum(hm[bank], 96 + (d[bank] - 1) * 4)).astype(np.uint8)
hm[new] = 88
write_bmp(MAP / "heightmap.bmp", hm, hhead)
terrain, thead = read_bmp(MAP / "terrain.bmp"); terrain[new] = 15; write_bmp(MAP / "terrain.bmp", terrain, thead)

# ---- the river now ends where the ria starts
rivers, rhead = read_bmp(MAP / "rivers.bmp")
lab, n = ndi.label(rivers < 12, CROSS)
(no,) = [j for j in range(1, n + 1) if ((lab == j) & new).any()]
piece = lab == no
(source,) = [tuple(p) for p in np.argwhere(piece & (rivers == 0))]
keep = np.zeros_like(piece); keep[source] = True
reach = ndi.binary_dilation(new, CROSS)
while not (keep & reach).any():
    grown = ndi.binary_dilation(keep, CROSS) & piece
    assert (grown != keep).any(); keep = grown
keep &= ~new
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

# ---- positions
pos = rd(MAP / "positions.txt", "cp1252")
def block(z): return re.search(rf"^{z}=\{{.*?^\}}", pos, re.M | re.S)[0]
def values(z): return [float(v) for v in re.search(r"position=\{\s*([^\r\n]+)", block(z))[1].split()]
def setmarks(text, v):
    line = " ".join(f"{q:.3f}" for q in v)
    return re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda g: g[1] + line + g[2], text, count=1)
def marks(z):
    d = ndi.distance_transform_edt(np.pad(ids == z, 1))[1:-1, 1:-1]
    r, c = np.unravel_index(d.argmax(), d.shape)
    return [c + .5, H - r - .5] * 6 + [0, 0]
for z in (BAY, OPEN):
    v = values(z)
    if any(ids[H - 1 - int(v[k + 1]), int(v[k])] != z for k in range(0, 12, 2)):
        pos = pos.replace(block(z), setmarks(block(z), marks(z))); print("moved markers of", z)
dry = (ids == PORT_OF) & (ndi.distance_transform_edt(~wet) > 2) & (ndi.distance_transform_edt(~(rivers < 12)) > 2)
def nearest_in(mask, x, y):
    my, mx = np.nonzero(mask); j = ((mx + .5 - x) ** 2 + (H - my - .5 - y) ** 2).argmin()
    return mx[j] + .5, H - my[j] - .5
v = values(PORT_OF)
for j in (0, 1, 2, 4, 5):
    if ids[H - 1 - int(v[2 * j + 1]), int(v[2 * j])] != PORT_OF:
        v[2 * j], v[2 * j + 1] = nearest_in(dry, v[2 * j], v[2 * j + 1]); print("moved marker", j, "of", PORT_OF)
# the port: on the west bank of the ria, about halfway up
x, y = scale * np.array((575, 320)) + shift
v[6], v[7] = nearest_in((ids == BAY) & ~sea0 & ndi.binary_dilation(ids == PORT_OF, CROSS), x, H - y)
pos = pos.replace(block(PORT_OF), setmarks(block(PORT_OF), v))
pos = pos.rstrip() + f"\n#{NAME}\n" + setmarks(block(BAY), marks(NEW_ZONE)).replace(f"{BAY}={{", f"{NEW_ZONE}={{", 1) + "\n"
wr(MAP / "positions.txt", pos, "cp1252")

# ---- text files and history
wr(MAP / "definition.csv", defs.rstrip("\r\n") + "\n" + ";".join(map(str, (NEW_ZONE, *colour[NEW_ZONE], NAME, "x"))) + "\n", "cp1252")
sub(MAP / "default.map", r"(sea_starts = \{[^}]*?376)", rf"\1 {NEW_ZONE}")
sub(MAP / "area.txt", r"(cantabrian_sea_area = \{[^}]*?376)", rf"\1 {NEW_ZONE}", "cp1252")
wr(MAP / "trade_winds.txt", rd(MAP / "trade_winds.txt").rstrip() + f"\n{NEW_ZONE} = 180\n")
sub(MOD / "localisation/replace/asturias_universalis_l_english.yml", r'( PROV376:0 "[^"]*")', rf'\1\n PROV{NEW_ZONE}:0 "{NAME}"')
hist = MOD / "history/provinces"
(hist / f"{NEW_ZONE} - {NAME}.txt").write_bytes(next(hist.glob(f"{BAY} - *.txt")).read_bytes())
for z in (BAY, OPEN, NEW_ZONE, PORT_OF): print(z, int((before == z).sum()), "->", int((ids == z).sum()), "px")

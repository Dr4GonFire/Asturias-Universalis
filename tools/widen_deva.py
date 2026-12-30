#!/usr/bin/env python3
"""One-off: the Ria de Tina Mayor, the Deva estuary between Ribadedeva and Cantabria, as part of Llanes Bay (96).
It follows the river line from the coast and stops well short of Penamellera Baja, which stays landlocked.
No new zone, ports unchanged. Usage: python3 -I tools/widen_deva.py      (refuses to run twice)
"""
import pathlib, re, runpy, struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"; TER = MAP / "terrain"
Image.MAX_IMAGE_PIXELS = None
SEAS = [79, 80, 81, 82, 83] + list(range(89, 98)) + [122, 123, 124]; LAKES = [119, 120, 121]; BAY = 96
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
for i in range(1, 125): ids[(prov == rgb(i)[::-1]).all(-1)] = i
assert (ids > 0).all()
before = ids.copy()

# ---- the river line from the coast up to HEAD, widened: MOUTH px wide at the sea, NECK px at its head
HEAD, MOUTH, NECK = 908, 15.0, 6.0
rivers, rhead = read_bmp(MAP / "rivers.bmp")
line = rivers < 12
sea0 = np.isin(ids, SEAS)
lab, n = ndi.label(line, CROSS)
(piece_no,) = [j for j in np.unique(lab[850:HEAD, 4480:4545]) if j]
piece = lab == piece_no
path = [min((tuple(p) for p in np.argwhere(piece & ndi.binary_dilation(ids == BAY, CROSS))), key=lambda p: p[0])]
seen = set(path)
while path[-1][0] < HEAD:                                            # walk upstream
    y, x = path[-1]
    (nxt,) = [q for q in ((y + 1, x), (y, x - 1), (y, x + 1), (y - 1, x)) if piece[q] and q not in seen]
    path.append(nxt); seen.add(nxt)
pts = ndi.gaussian_filter1d(np.array(path, float), 4, axis=0, mode="nearest")
pts = np.vstack([pts[0] - (np.arange(6, 0, -1)[:, None] * [1.0, 0.0]), pts])      # open the mouth into the sea
yy, xx = np.mgrid[0:H, 0:W][:, 830:940, 4470:4560]
water = np.zeros(yy.shape, bool)
for t, (y, x) in zip(np.linspace(0, 1, len(pts)), pts):
    radius = (NECK + (MOUTH - NECK) * (1 - t) ** 1.5) / 2
    water |= (yy - y) ** 2 + (xx - x) ** 2 <= radius ** 2
ria = np.zeros((H, W), bool); ria[830:940, 4470:4560] = water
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
colours = np.zeros((125, 3), np.uint8)
for i in range(1, 125): colours[i] = rgb(i)[::-1]
write_bmp(MAP / "provinces.bmp", colours[ids], phead)

# ---- relief, terrain
hm, hhead = read_bmp(MAP / "heightmap.bmp")
d = ndi.distance_transform_edt(~new)
bank = ~wet & (d <= 8)
hm[bank] = np.maximum(96, np.minimum(hm[bank], 96 + (d[bank] - 1) * 4)).astype(np.uint8)
hm[new] = 88
write_bmp(MAP / "heightmap.bmp", hm, hhead)
terrain, thead = read_bmp(MAP / "terrain.bmp"); terrain[new] = 15; write_bmp(MAP / "terrain.bmp", terrain, thead)

# ---- the river now ends where the ria starts
(source,) = [tuple(p) for p in np.argwhere(piece & (rivers == 0))]
lab, _ = ndi.label(piece & ~new, CROSS)          # the river above the ria, tributaries included
keep = lab == lab[source]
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

# ---- report (positions are left alone: check none of them ended up in the water)
def coast(a): return set(np.unique(a[ndi.binary_dilation(np.isin(a, SEAS), CROSS) & ~np.isin(a, SEAS)]).tolist())
assert coast(ids) == coast(before) and 47 not in coast(ids)
pos = (MAP / "positions.txt").read_bytes().decode("utf-8", "surrogateescape")
for i in (55, 47, 85):
    v = [float(q) for q in re.search(rf"^{i}=\{{\s*position=\{{\s*([^\r\n]+)", pos, re.M)[1].split()]
    for j in range(6):
        x, y = v[2 * j], v[2 * j + 1]
        at = ids[H - 1 - int(y), int(x)]
        if at != i: print("marker off its province", i, j, x, y, "->", at, "was", before[H - 1 - int(y), int(x)])
    print(i, int((before == i).sum()), "->", int((ids == i).sum()), "| pieces", ndi.label(ids == i, CROSS)[1])
gap = ndi.distance_transform_edt(~new)[ids == 47].min()
print("new water px", int(new.sum()), "| rows", np.nonzero(new)[0].min(), np.nonzero(new)[0].max(), "| px to Penamellera Baja", round(float(gap), 1))

#!/usr/bin/env python3
"""One-off: Gijon Bay goes back to the water inside its two headlands, and the open Cantabrian Sea is cut into many tiles.
Candas and Villaviciosa bays meet in front of Gijon's mouth, so both border it; the rest of the old northern part is open sea.
Usage: python3 -I tools/tile_open_sea.py   (refuses to run twice)
"""
import pathlib, re, struct, subprocess, io
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

ROOT = pathlib.Path(__file__).resolve().parent.parent
REL = "mod/asturias_universalis/map/provinces.bmp"
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
CROSS = ndi.generate_binary_structure(2, 1)
SPACING = 125          # pixels between tile centres: keeps one step under about a month of sailing
STRIP = 30             # depth of the Candas / Villaviciosa water in front of Gijon's mouth
MIN_TILE = 6000        # smaller scraps join a neighbour, so every tile has room for its name
OPEN = [79, 80, 81, 82, 83]; GIJON, VILLAVICIOSA, CANDAS = 93, 94, 97; LAST = 131

def rgb(i):            # the old formula repeats after 255, so later ids get their blue shifted
    return ((i * 67) % 256, (i * 131) % 256, (i * 193 + (i // 256) * 101) % 256)
def rd(p, enc="utf-8"): return p.read_bytes().decode(enc, "surrogateescape")
def wr(p, t, enc="utf-8"): p.write_bytes(t.encode(enc, "surrogateescape"))
def sub(p, pattern, repl, enc="utf-8"):
    t, k = re.subn(pattern, repl, rd(p, enc)); assert k == 1, (p.name, pattern, k); wr(p, t, enc)

if re.search(rf"^132;", rd(MAP / "definition.csv", "cp1252"), re.M): raise SystemExit("already applied")
def load(raw):
    off = struct.unpack_from("<I", raw, 10)[0]; W, H = struct.unpack_from("<ii", raw, 18)
    px = np.frombuffer(raw, np.uint8, offset=off, count=W * 3 * H).reshape(H, W, 3)[::-1]
    code = px[..., 2].astype(np.int32) << 16 | px[..., 1].astype(np.int32) << 8 | px[..., 0]
    ids = np.zeros((H, W), np.int32)
    for i in range(1, LAST + 1):
        r, g, b = rgb(i); ids[code == (r << 16 | g << 8 | b)] = i
    return ids, off, W, H
raw = (MAP / "provinces.bmp").read_bytes()
ids, off, W, H = load(raw); assert (ids > 0).all()
# Gijon Bay as it was before the bays were redrawn
old = load(subprocess.run(["git", "-C", str(ROOT), "show", f"a16d50a:{REL}"], capture_output=True, check=True).stdout)[0]
harbour = old == GIJON
north = (ids == GIJON) & ~harbour
assert harbour.sum() > 2000 and north.sum() > 3000

# ---- the strip in front of the mouth, halved between the two neighbouring bays
near = ndi.distance_transform_edt(~harbour)
strip = north & (near <= STRIP)
mouth = harbour & ndi.binary_dilation(north, CROSS)
my, mx = np.nonzero(mouth)
axis = np.array([np.ptp(mx), np.ptp(my) * np.sign(np.corrcoef(mx, my)[0, 1])], float); axis /= np.linalg.norm(axis)
y, x = np.nonzero(strip)
west = (x - mx.mean()) * axis[0] + (y - my.mean()) * axis[1] < 0
ids[y[west], x[west]] = CANDAS; ids[y[~west], x[~west]] = VILLAVICIOSA
rest = north & ~strip

# ---- open sea: a relaxed honeycomb of centres over all the offshore water
sea = np.isin(ids, OPEN) | rest
ys, xs = np.nonzero(sea); pts = np.c_[xs, ys].astype(float)
step_y = SPACING * np.sqrt(3) / 2
ncol = round(W / SPACING); step_x = W / ncol            # whole columns, so the tiles match across the map's edge
seeds = []
for row, cy in enumerate(np.arange(step_y / 2, ys.max() + step_y / 2, step_y)):
    for col in range(ncol):
        cx = (col + 0.5 + 0.5 * (row % 2)) * step_x % W
        iy = min(int(cy), H - 1)
        if sea[iy, int(cx)]: seeds.append((cx, cy))
ry, rx = np.nonzero(rest); gij = np.array([rx.mean(), ry.mean() - 25])
seeds = [s for s in seeds if np.hypot(s[0] - gij[0], s[1] - gij[1]) > SPACING * 0.7]
seeds = np.array([gij] + seeds)                        # seed 0: the tile cut from Gijon's old bay
for it in range(6):
    lab = cKDTree(seeds, boxsize=[W, 10 * H]).query(pts, workers=-1)[1]
    n = np.bincount(lab, minlength=len(seeds))
    for axis_, period in ((0, W), (1, 0)):
        if period:
            d = (pts[:, 0] - seeds[lab, 0] + W / 2) % W - W / 2
            mean = (seeds[:, 0] + np.bincount(lab, d, len(seeds)) / np.maximum(n, 1)) % W
        else:
            mean = np.where(n > 0, np.bincount(lab, pts[:, 1], len(seeds)) / np.maximum(n, 1), seeds[:, 1])
        seeds[1:, axis_] = mean[1:]
tile = np.zeros((H, W), np.int32); tile[sea] = cKDTree(seeds, boxsize=[W, 10 * H]).query(pts, workers=-1)[1] + 1

# keep each tile in one piece; scraps and undersized tiles join the neighbour they share the longest border with
def neighbours(m, sl):
    grown = ndi.binary_dilation(m, CROSS) & ~m
    c = tile[sl][grown]; return c[c > 0]
pieces = []
for t, sl in enumerate(ndi.find_objects(tile), 1):
    if sl is None: continue
    sl = tuple(slice(max(s.start - 1, 0), s.stop + 1) for s in sl)
    lab, n = ndi.label(tile[sl] == t, CROSS)
    if n > 1:
        main = np.bincount(lab.ravel())[1:].argmax() + 1
        for j in range(1, n + 1):
            if j != main:
                m = lab == j; c = neighbours(m, sl); c = c[c != t]; assert c.size
                v = tile[sl]; v[m] = np.bincount(c).argmax()
while True:
    size = np.bincount(tile.ravel(), minlength=len(seeds) + 1)
    small = [t for t in range(2, len(size)) if 0 < size[t] < MIN_TILE]   # tile 1 (Gijon) stays
    if not small: break
    t = min(small, key=lambda t: size[t])
    sl = ndi.find_objects((tile == t).astype(int))[0]
    sl = tuple(slice(max(s.start - 1, 0), s.stop + 1) for s in sl)
    c = neighbours(tile[sl] == t, sl); c = c[c != t]
    if not c.size: raise SystemExit(f"tile {t} has no neighbour")
    tile[tile == t] = np.bincount(c).argmax()

# ---- ids: 79-83 keep a spread of tiles (the base game's circumnavigation points), Gijon's cut is 132
used = [t for t in np.unique(tile) if t]
cen = {t: (xy[1], xy[0]) for t, xy in zip(used, ndi.center_of_mass(sea, tile, used))}
coast = set(np.unique(tile[ndi.binary_dilation(~np.isin(ids, OPEN + [89, 90, 91, 92, 93, 94, 95, 96, 97, 122, 123, 124] + list(range(125, 132))), CROSS)]).tolist()) - {0}
assign = {1: 132}
def take(z, pool, x, y):
    t = min((t for t in pool if t not in assign), key=lambda t: (cen[t][0] - x) ** 2 + (cen[t][1] - y) ** 2)
    assign[t] = z
take(79, coast, 0, H); take(83, coast, W, H)
for z, fx in ((80, .25), (81, .5), (82, .75)): take(z, used, W * fx, 0)
nxt = 133
for t in sorted(used, key=lambda t: (int(cen[t][1] // step_y), cen[t][0])):
    if t not in assign: assign[t] = nxt; nxt += 1
lut = np.zeros(max(used) + 1, np.int32)
for t, z in assign.items(): lut[t] = z
ids[sea] = lut[tile[sea]]
NEW = list(range(132, nxt)); LAST_NEW = nxt - 1; TILES = OPEN + NEW
BAYS = [*range(89, 98), *range(122, 132)]; seas = TILES + BAYS

def crossings():
    q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
    return np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
def orphans():
    """Loose crumbs of a sea zone (left by the four-corner fix) join the water next to them."""
    for z, sl in enumerate(ndi.find_objects(ids), 1):
        if z not in seas or sl is None: continue
        sl = tuple(slice(max(s.start - 1, 0), s.stop + 1) for s in sl)
        v = ids[sl]; lab, n = ndi.label(v == z, CROSS)
        if n < 2: continue
        main = np.bincount(lab.ravel())[1:].argmax() + 1
        for j in set(range(1, n + 1)) - {main}:
            m = lab == j; c = v[ndi.binary_dilation(m, CROSS) & ~m]; c = c[np.isin(c, seas) & (c != z)]
            assert c.size and m.sum() < 60, (z, int(m.sum()))
            v[m] = np.bincount(c).argmax()
rng = np.random.default_rng(1)
for _ in range(40):
    for y, x in crossings():
        c4 = ((y, x), (y, (x + 1) % W), (y + 1, (x + 1) % W), (y + 1, x))          # round the corner
        pairs = [(c4[a], c4[b]) for a in range(4) for b in ((a + 1) % 4, (a + 3) % 4) if ids[c4[a]] in seas and ids[c4[b]] in seas]
        to, frm = pairs[rng.integers(len(pairs))]
        ids[to] = ids[frm]
    orphans()
    if not len(crossings()): break
assert not len(crossings())
for z, sl in enumerate(ndi.find_objects(ids), 1):
    if z in seas: assert ndi.label(ids[sl] == z, CROSS)[1] == 1, z
for other in (VILLAVICIOSA, CANDAS):
    border = int((harbour & ndi.binary_dilation(ids == other, CROSS)).sum())
    assert border >= 15, (other, border); print("Gijon Bay borders", other, "along", border, "px")
assert ((ids == GIJON) == harbour).all()

colours = np.zeros((LAST_NEW + 1, 3), np.uint8)
for i in range(1, LAST_NEW + 1): colours[i] = rgb(i)[::-1]
assert len({tuple(c) for c in colours[1:]}) == LAST_NEW and not (colours[1:] == 0).all(1).any() and not (colours[1:] == 255).all(1).any()
(MAP / "provinces.bmp").write_bytes(raw[:off] + colours[ids][::-1].tobytes() + raw[off + W * 3 * H:])

# ---- markers in the middle of every redrawn zone
pos = rd(MAP / "positions.txt", "cp1252")
slices = ndi.find_objects(ids)
def marks(z):
    sl = slices[z - 1]; m = ids[sl] == z
    d = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]
    r, c = np.unravel_index(d.argmax(), d.shape)
    return " ".join(f"{v:.3f}" for v in [sl[1].start + c + .5, H - sl[0].start - r - .5] * 6 + [0, 0])
def block(z): return re.search(rf"^{z}=\{{.*?^\}}", pos, re.M | re.S)[0]
def setmarks(text, line):
    return re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda g: g[1] + line + g[2], text, count=1)
template = block(79)
for z in OPEN + [GIJON, VILLAVICIOSA, CANDAS]: pos = pos.replace(block(z), setmarks(block(z), marks(z)))
pos = pos.rstrip() + "".join("\n#Cantabrian Sea\n" + setmarks(template, marks(z)).replace("79={", f"{z}={{", 1) for z in NEW) + "\n"
wr(MAP / "positions.txt", pos, "cp1252")

# ---- text files and history
NAME = "Cantabrian Sea"
wr(MAP / "definition.csv", rd(MAP / "definition.csv", "cp1252").rstrip("\r\n") + "\n"
   + "".join(";".join(map(str, (z, *rgb(z), f"{NAME} {z}", "x"))) + "\n" for z in NEW), "cp1252")
ids_txt = " ".join(map(str, NEW))
sub(MAP / "default.map", r"(sea_starts = \{[^}]*?131)", rf"\1 {ids_txt}")
sub(MAP / "area.txt", r"(cantabrian_sea_area = \{[^}]*?131)", rf"\1 {ids_txt}", "cp1252")
wr(MAP / "trade_winds.txt", rd(MAP / "trade_winds.txt").rstrip() + "".join(f"\n{z} = 180" for z in NEW) + "\n")
loc = MOD / "localisation/replace/asturias_universalis_l_english.yml"
sub(loc, r'( PROV131:0 "[^"]*")', lambda g: g[1] + "".join(f'\n PROV{z}:0 "{NAME}"' for z in NEW))
hist = MOD / "history/provinces"
seafile = (hist / "79 - Cantabrian Sea.txt").read_bytes()
for z in NEW: (hist / f"{z} - {NAME}.txt").write_bytes(seafile)

# ---- report: size of tiles and length of one step
size = np.bincount(ids.ravel())
c = {z: np.array(list(map(float, marks(z).split()[:2]))) for z in TILES}
pairs = set()
for a, b in ((ids[:, :-1], ids[:, 1:]), (ids[:-1], ids[1:])):
    k = a != b; pairs |= set(zip(a[k].tolist(), b[k].tolist()))
steps = [np.hypot((c[a][0] - c[b][0] + W / 2) % W - W / 2, c[a][1] - c[b][1]) for a, b in pairs if a in c and b in c]
print(f"{len(TILES)} open-sea tiles, ids up to {LAST_NEW}; px per tile min/median {min(size[z] for z in TILES)}/{int(np.median([size[z] for z in TILES]))};"
      f" step between neighbours median {np.median(steps):.0f} px, longest {max(steps):.0f} px")

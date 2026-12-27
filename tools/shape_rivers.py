#!/usr/bin/env python3
"""Rivers that widen downstream and concejo borders snapped to them.

The land stays dry: like the base game, rivers live only in rivers.bmp, where the engine draws them as moving water
whose width follows the colour index. Water cut into the heightmap would hide that and show borders across the sea. Starts from fixed commits, so it is safe to re-run.
Usage: python3 -I tools/shape_rivers.py      (needs the full git history)
"""
import pathlib, re, runpy, struct, subprocess
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
Image.MAX_IMAGE_PIXELS = None
BASE = "76fb7a9"            # 1.1: provinces and positions before this script
DRY = "cb093c2"             # 1.0: relief before the wide channels
SEA = list(range(79, 84)); LAST = 88
CROSS = ndi.generate_binary_structure(2, 1)
SQUARE = np.ones((3, 3))
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)

def old(commit, name):
    return subprocess.check_output(["git", "-C", str(ROOT), "show", f"{commit}:{(MAP / name).relative_to(ROOT).as_posix()}"])
def parse_bmp(b):
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18); n = struct.unpack_from("<H", b, 28)[0] // 8
    a = np.frombuffer(b, np.uint8, offset=off, count=(w * n + 3) // 4 * 4 * h).reshape(h, -1)[::-1, :w * n]
    return (a if n == 1 else a.reshape(h, w, n)).copy(), b[:off]
def write_bmp(p, a, head):
    data = np.pad(a.reshape(a.shape[0], -1)[::-1], ((0, 0), (0, -(a.size // a.shape[0]) % 4))).tobytes()
    p.write_bytes(head + data)

# ---- base data
prov, phead = parse_bmp(old(BASE, "provinces.bmp"))
base = np.zeros(prov.shape[:2], np.int32)
for i in range(1, LAST + 1): base[(prov == rgb(i)[::-1]).all(-1)] = i
assert (base > 0).all()
H, W = base.shape; sea = np.isin(base, SEA); ids = base.copy()
colours = np.array([(0, 0, 0)] + [rgb(i)[::-1] for i in range(1, LAST + 1)], np.uint8)
write_bmp(MAP / "provinces.bmp", colours[ids], phead)
hm, hhead = parse_bmp(old(DRY, "heightmap.bmp"))
wet = ~sea & (hm < 96)                                        # the old strait: fill from the land around it
if wet.any():
    near = ndi.distance_transform_edt(wet | sea, return_distances=False, return_indices=True)
    hm[wet] = np.maximum(96, hm[tuple(i[wet] for i in near)])
write_bmp(MAP / "heightmap.bmp", hm, hhead)

# ---- river lines
riv = runpy.run_path(str(ROOT / "tools/add_river.py"))
paths, flows, parents = riv["paths"], riv["flows"], riv["parents"]
line = np.zeros((H, W), bool)
for path in paths.values():
    for p in path: line[p] = True

# ---- the ground each river claims when settling borders: wider with the square root of the flow, more at estuaries
FLARE = {"Eo": 7, "Navia": 3, "Nalon": 3, "Aviles": 5, "Villaviciosa": 6, "Sella": 2}
radius = np.zeros((H, W))
for name, path in paths.items():
    w = 0.75 * np.sqrt(flows[name]) - 1.2
    if not parents[name] and name in FLARE:
        w = w + FLARE[name] * np.clip(1 - np.arange(len(path))[::-1] / 50, 0, 1)
    for p, v in zip(path, w): radius[p] = max(radius[p], v)
channel = np.zeros((H, W), bool)
for level in np.arange(1.0, radius.max() + 0.5, 0.5):
    seed = radius >= level
    if seed.any(): channel |= ndi.distance_transform_edt(~seed) <= level
channel &= ~sea

# ---- borders: a strip of a province left on the far bank goes to the province on that bank
def reassign(barrier, max_px, max_share, max_reach, only=None):
    dline = ndi.distance_transform_edt(~line)
    moved = 0
    for pid, box in enumerate(ndi.find_objects(ids, LAST), 1):
        if pid in SEA or box is None or only and pid not in only: continue
        box = tuple(slice(max(0, s.start - 1), s.stop + 1) for s in box)
        view, bar = ids[box], barrier[box]
        mine = view == pid
        lab, n = ndi.label(mine & ~bar, CROSS)
        if n < 2: continue
        sizes = ndi.sum(mine & ~bar, lab, range(1, n + 1)); keep = 1 + np.argmax(sizes)
        total = mine.sum()
        for j in range(1, n + 1):
            frag = lab == j
            if j == keep or sizes[j - 1] > max_px or sizes[j - 1] > max_share * total or dline[box][frag].max() > max_reach:
                continue
            ring = ndi.binary_dilation(frag, CROSS) & ~frag & ~bar
            other = view[ring]; other = other[(other != pid) & ~np.isin(other, SEA)]
            if len(other): view[frag] = np.bincount(other).argmax(); moved += int(sizes[j - 1])
    return moved

def settle_line():
    """Pixels under the river line or channel take the province most common around them."""
    for _ in range(12):
        nb = np.stack([np.roll(ids, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))])
        lone = line & ~sea & ((nb == ids).sum(0) <= 1)
        if not lone.any(): break
        for y, x in np.argwhere(lone):
            v = nb[:, y, x]; v = v[~np.isin(v, SEA)]
            if len(v): ids[y, x] = np.bincount(v).argmax()

def pieces(a, i): return ndi.label(a == i, SQUARE)[1]
def crossings():
    b = np.roll(ids, -1, 1)
    q = np.stack([ids[:-1], b[:-1], ids[1:], b[1:]])
    return np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
def tidy():
    """Every province keeps one body (as many as it had before); no four provinces meet at a point."""
    for _ in range(20):
        for pid, box in enumerate(ndi.find_objects(ids, LAST), 1):
            if pid in SEA: continue
            box = tuple(slice(max(0, s.start - 1), s.stop + 1) for s in box)
            view = ids[box]; lab, n = ndi.label(view == pid, CROSS)
            if n <= pieces(base, pid): continue
            sizes = ndi.sum(view == pid, lab, range(1, n + 1))
            for j in np.argsort(sizes)[: n - pieces(base, pid)] + 1:
                frag = lab == j
                other = view[ndi.binary_dilation(frag, CROSS) & ~frag]; other = other[(other != pid) & ~np.isin(other, SEA)]
                if len(other): view[frag] = np.bincount(other).argmax()
        xc = crossings()
        if not len(xc): return
        for y, x in xc:
            if not sea[y + 1, x + 1] and not sea[y + 1, x]: ids[y + 1, x + 1] = ids[y + 1, x]
            else: ids[y, x] = ids[y, x + 1]

# only thin strips: a concejo the river really flows through keeps both banks. San Tirso de Abres is the exception:
# the mod gives everything it has beyond the Eo to Galicia.
print("snapped px", reassign(line, 3000, 0.15, 20), "| San Tirso", reassign(line, 9000, 0.40, 60, only={63}))
settle_line(); tidy()
print("slivers px", reassign(line | channel, 600, 0.10, 20))
settle_line(); tidy()
assert not len(crossings()) and ((ids > 0).all()) and (np.isin(ids, SEA) == sea).all()
assert (np.bincount(ids.ravel(), minlength=LAST + 1)[1:] > 0).all()
assert not (ndi.binary_dilation(ids == 2, SQUARE) & (ids == 32)).any(), "Aller touches Laviana: the strait is pointless"
write_bmp(MAP / "provinces.bmp", colours[ids], phead)

# ---- positions: every marker (ports apart) on dry land inside its province
dry = ~sea & (ndi.distance_transform_edt(~line) > 3)          # keep markers off the river
def nearest_in(mask, x, y):
    yy, xx = np.nonzero(mask); k = ((xx + 0.5 - x) ** 2 + (H - yy - 0.5 - y) ** 2).argmin()
    return xx[k] + 0.5, H - yy[k] - 0.5
def position(m):
    i = int(m[2]); v = [float(q) for q in m[3].split()]; assert len(v) == 14
    if i in SEA: return m[0]
    for k in (0, 1, 2, 4, 5):
        x, y = v[2 * k], v[2 * k + 1]; r, c = H - 1 - int(y), int(x)
        if ids[r, c] != i or not dry[r, c]: v[2 * k], v[2 * k + 1] = nearest_in((ids == i) & dry, x, y)
    return m[1] + " ".join(f"{q:.3f}" for q in v) + m[4]
text = old(BASE, "positions.txt").decode("utf-8", "surrogateescape")
text, k = re.subn(r"((\d+)=\{\s*position=\{\s*)([^\r\n]*?)([ \t]*\r?\n)", position, text); assert k == LAST
(MAP / "positions.txt").write_bytes(text.encode("utf-8", "surrogateescape"))
for line_ in (MAP / "adjacencies.csv").read_text().splitlines()[1:]:          # strait ends stay on dry land
    f = line_.split(";")
    if f[0] != "-1":
        for pid, x, y in ((int(f[0]), int(f[4]), int(f[5])), (int(f[1]), int(f[6]), int(f[7]))):
            assert ids[H - 1 - y, x] == pid and dry[H - 1 - y, x], ("strait end", pid)

# ---- trees, world normal, colormaps: the same recipe as build_text_files.py
src = (ROOT / "tools/build_text_files.py").read_text(encoding="utf-8")
src = src[src.index("# ---- trees.bmp"):src.index("# ---- climate.txt")]
recipe = dict(np=np, Image=Image, ndi=ndi, struct=struct, pathlib=pathlib, ROOT=ROOT, MAP=MAP, H=H, W=W,
              ids=ids, sea_mask=sea, land_mask=~sea & ~np.isin(ids, [84, 85, 86]))
exec(src, recipe)

print("moved px", int((ids != base).sum()))

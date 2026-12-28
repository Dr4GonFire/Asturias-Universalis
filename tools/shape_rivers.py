#!/usr/bin/env python3
"""Rivers that widen downstream and concejo borders snapped to them.
Then turns the lower Nalon (from the Narcea down) and the Sella mouth into estuaries that belong to the sea zones,
so they are wide water and no concejo border crosses them.

The Ribadesella ria is traced from a street map, and the sea is split into named bays with open sea beyond.

Everywhere else the land stays dry: like the base game, rivers live only in rivers.bmp, where the engine draws them as moving water
whose width follows the colour index. Water cut into the heightmap would hide that and show borders across the sea. Starts from fixed commits, so it is safe to re-run.
Usage: python3 -I tools/shape_rivers.py      (needs the full git history)
"""
import pathlib, re, runpy, struct, subprocess
import numpy as np
from PIL import Image, ImageDraw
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
for name in ("rivers.bmp", "terrain.bmp"):     # the router reads the sea mask: undo any estuaries from a previous run
    (MAP / name).write_bytes(old(BASE, name))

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

# ---- estuaries: real sea (not sunken concejo land), widening to the mouth
before = ids.copy()
def smooth(t): return t * t * (3 - 2 * t)
def estuary(name, start, w0, w1, mouth, east=0):
    """Water along paths[name][start:]: half width w0 -> w1, plus `mouth` over the last pixels."""
    path = np.array(paths[name][start:]); mid = ndi.uniform_filter1d(path.astype(float), 15, axis=0, mode="nearest")
    f = np.linspace(0, 1, len(path))
    mid[:, 1] += east * np.clip((f - 0.7) / 0.2, 0, 1)                # lean the mouth away from a small concejo
    half = w0 + (w1 - w0) * smooth(f) + mouth * np.clip((f - 0.8) / 0.2, 0, 1)
    water = np.zeros((H, W), bool); yy, xx = np.mgrid[-20:21, -20:21]
    for (y, x), v in zip(np.rint(mid).astype(int), half):
        water[y - 20:y + 21, x - 20:x + 21] |= yy * yy + xx * xx <= v * v
    core = np.zeros((H, W), bool); core[tuple(path[2:].T)] = True      # the old line itself never stays dry
    water |= ndi.binary_dilation(core, CROSS, iterations=2)
    water &= ~np.isin(before, SEA)
    zone = before[tuple(i[path[-1][0], path[-1][1]] for i in ndi.distance_transform_edt(
        ~np.isin(before, SEA), return_distances=False, return_indices=True))]
    ids[water] = zone
narcea = paths["Narcea"][-1]
confluence = min(range(len(paths["Nalon"])), key=lambda k: abs(paths["Nalon"][k][0] - narcea[0]) + abs(paths["Nalon"][k][1] - narcea[1]))
estuary("Nalon", confluence + 10, 2.5, 9, 4, east=6)       # Muros de Nalon is tiny, Soto del Barco is not
estuary("Sella", len(paths["Sella"]) - 40, 1.8, 3.5, 0)
# the ria de Aviles: a narrow tidal inlet from the river mouth up to the town
town = (653, 2690)
head = min(range(len(paths["Aviles"])), key=lambda k: np.hypot(paths["Aviles"][k][0] - town[0], paths["Aviles"][k][1] - town[1]))
estuary("Aviles", head, 2.2, 3.2, 1.0)

# Ribadesella, traced from a street map of the town (image pixels), about twice life size so it reads in game
def ria(points):
    img = Image.new("1", (W, H))
    ImageDraw.Draw(img).polygon([(3806 + 0.22 * (x - 475), 771 + 0.22 * (y - 170)) for x, y in points], fill=1)
    return np.array(img)
ZONE = 82; RIA_ID = 56
beach_bay = ria([(215, 40), (480, 40), (480, 90), (470, 150), (462, 180), (430, 194), (370, 196), (300, 178), (250, 152)])
channel_ = ria([(448, 150), (466, 185), (470, 215), (462, 245), (448, 262), (425, 296), (405, 330), (440, 345), (495, 320), (522, 285), (528, 235), (515, 195),
                (495, 165), (485, 140), (480, 90), (445, 90)])
headland = ria([(398, 146), (412, 126), (440, 120), (475, 132), (520, 150), (575, 168), (640, 200), (600, 225), (545, 215),
                (512, 180), (492, 158), (455, 152), (420, 156)])
ids[(beach_bay | channel_) & ~headland & ~np.isin(ids, SEA)] = ZONE
raised = headland & np.isin(ids, SEA) & ~channel_
ids[raised] = RIA_ID
sea = np.isin(ids, SEA)
for pid in range(1, LAST + 1):                                        # land cut off by the water joins its own bank
    if pid in SEA: continue
    lab, n = ndi.label(ids == pid, CROSS)
    if n <= pieces(base, pid): continue
    sizes = ndi.sum(ids == pid, lab, range(1, n + 1))
    for j in np.argsort(sizes)[: n - pieces(base, pid)] + 1:
        frag = lab == j
        other = ids[ndi.binary_dilation(frag, CROSS) & ~frag]; near_sea = other[np.isin(other, SEA)]
        other = other[(other != pid) & ~np.isin(other, SEA)]
        ids[frag] = np.bincount(other if len(other) else near_sea).argmax()
tidy(); sea = np.isin(ids, SEA)
assert not len(crossings()) and (np.bincount(ids.ravel(), minlength=LAST + 1)[1:] > 0).all()
write_bmp(MAP / "provinces.bmp", colours[ids], phead)
new = sea & ~np.isin(before, SEA)
raised = ~sea & np.isin(before, SEA)
hm[raised] = (96 + np.minimum(ndi.distance_transform_edt(~sea)[raised] * 3, 14)).astype(np.uint8)
de = ndi.distance_transform_edt(~new)
hm[~sea & (de <= 8)] = np.maximum(96, np.minimum(hm[~sea & (de <= 8)], 96 + (de[~sea & (de <= 8)] - 1) * 3)).astype(np.uint8)
hm[new] = 88
write_bmp(MAP / "heightmap.bmp", hm, hhead)
terrain, thead = parse_bmp(old(BASE, "terrain.bmp"))
land_near = ndi.distance_transform_edt(np.isin(before, SEA), return_distances=False, return_indices=True)
terrain[raised] = terrain[tuple(i[raised] for i in land_near)]
terrain[sea] = 15
write_bmp(MAP / "terrain.bmp", terrain, thead)
rivers, rhead = parse_bmp((MAP / "rivers.bmp").read_bytes()); rivers[sea] = 254; rivers[raised] = 255      # the river ends where the estuary starts
write_bmp(MAP / "rivers.bmp", rivers, rhead)
line &= ~sea

# ---- sea zones: a bay along each stretch of the Asturian coast, open Cantabrian Sea (79-83) beyond
BAYS = {89: (1250, 1700), 90: (1700, 2200), 91: (2200, 2620), 92: (2620, 2790), 97: (2790, 3043), 93: (3005, 3084),
        94: (3043, 3600), 95: (3600, 3950), 96: (3950, 4560)}          # columns of the map, west to east
asturias = ~sea & ~np.isin(ids, [84, 85, 86])
inshore = sea & (ndi.distance_transform_edt(~asturias) <= 80)
column = np.arange(W)[None, :]
for bay, (west, east) in BAYS.items():
    ids[inshore & (column >= west) & (column < east) & (bay != 93)] = bay
# Gijon Bay is only the water inside a straight line between its two headlands
row = np.arange(H)[:, None]
inside = inshore & (row > np.interp(column, [3005, 3084], [590, 634])) & (column <= 3084) & (column >= 2963)
lab, n = ndi.label(inside, CROSS)
ids[lab == np.argmax(ndi.sum(inside, lab, range(1, n + 1))) + 1] = 93
ids[(ids == 80) & (column < BAYS[89][0])] = 79         # off Galicia the water belongs to the westernmost zone
SEA = SEA + list(BAYS); LAST = max(SEA)
colours = np.array([(0, 0, 0)] + [rgb(i)[::-1] for i in range(1, LAST + 1)], np.uint8)
for z in SEA:                                                          # one piece per zone
    lab, n = ndi.label(ids == z, CROSS)
    if n < 2: continue
    sizes = ndi.sum(ids == z, lab, range(1, n + 1))
    for j in np.argsort(sizes)[:-1] + 1:
        frag = lab == j
        other = ids[ndi.binary_dilation(frag, CROSS) & ~frag]; other = other[np.isin(other, SEA) & (other != z)]
        assert len(other), ("cut-off water in zone", z)
        ids[frag] = np.bincount(other).argmax()
for _ in range(10):                                                    # no four provinces at a point
    xc = crossings()
    if not len(xc): break
    for y, x in xc:
        if sea[y, x] and sea[y, x + 1]: ids[y, x] = ids[y, x + 1]
        elif sea[y + 1, x] and sea[y + 1, x + 1]: ids[y + 1, x + 1] = ids[y + 1, x]
        elif sea[y, x] == sea[y + 1, x]: ids[y, x] = ids[y + 1, x]
        else: ids[y, x + 1] = ids[y + 1, x + 1]
assert not len(crossings()) and (sea == np.isin(ids, SEA)).all()
assert all(ndi.label(ids == z, CROSS)[1] == 1 for z in SEA)
write_bmp(MAP / "provinces.bmp", colours[ids], phead)

# ---- positions: every marker (ports apart) on dry land inside its province
dry = ~sea & (ndi.distance_transform_edt(~line) > 3)          # keep markers off the river
def nearest_in(mask, x, y):
    yy, xx = np.nonzero(mask); k = ((xx + 0.5 - x) ** 2 + (H - yy - 0.5 - y) ** 2).argmin()
    return xx[k] + 0.5, H - yy[k] - 0.5
def sea_markers(z):
    inner = ndi.distance_transform_edt(np.pad(ids == z, 1))[1:-1, 1:-1]
    y, x = np.unravel_index(np.argmax(inner), inner.shape); x, y = x + 0.5, H - y - 0.5
    pts = (x, y, x + 3, y - 3, x, y + 4, x, y, x, y, x - 3, y - 3, 0, 0)
    return " ".join(f"{q:.3f}" for q in pts)
sella = np.array(paths["Sella"]); east = np.zeros((H, W), bool)         # right bank of the Sella
for row in range(H):
    near = sella[np.abs(sella[:, 0] - row) <= 3]
    at = near[:, 1].max() if len(near) else 3806
    east[row, at + 5:] = True
def position(m):
    i = int(m[2]); v = [float(q) for q in m[3].split()]; assert len(v) == 14
    if i in SEA: return m[1] + sea_markers(i) + m[4]
    if i == RIA_ID:                                                    # the town side: east of the river
        for k, (x, row) in {0: (3824, 789), 1: (3834, 795), 2: (3834, 808), 4: (3822, 797), 5: (3836, 786)}.items():
            v[2 * k], v[2 * k + 1] = nearest_in((ids == i) & dry & east, x, H - row)
        v[6], v[7] = nearest_in(sea & ndi.binary_dilation(ids == i, CROSS), 3808, H - 776)
    if i == 4:
        for k, (x, row) in {0: (2680, 652), 1: (2678, 662)}.items():
            v[2 * k], v[2 * k + 1] = nearest_in((ids == i) & dry, x, H - row)
        v[6], v[7] = nearest_in(sea & ndi.binary_dilation(ids == i, CROSS), 2687, H - 650)
    for k in (0, 1, 2, 4, 5):
        x, y = v[2 * k], v[2 * k + 1]; r, c = H - 1 - int(y), int(x)
        if ids[r, c] != i or not dry[r, c]: v[2 * k], v[2 * k + 1] = nearest_in((ids == i) & dry, x, y)
    mine = ids == i
    if i < 84 or i > 86:                                              # a coastal province needs its port on water
        shore = sea & ndi.binary_dilation(mine, CROSS)
        if shore.any() and not sea[H - 1 - int(v[7]), int(v[6])]: v[6], v[7] = nearest_in(shore, v[0], v[1])
    return m[1] + " ".join(f"{q:.3f}" for q in v) + m[4]
text = old(BASE, "positions.txt").decode("utf-8", "surrogateescape")
text, k = re.subn(r"((\d+)=\{\s*position=\{\s*)([^\r\n]*?)([ \t]*\r?\n)", position, text); assert k == 88
for z in BAYS:
    block = re.search(r"^83=\{.*?^\}[ \t]*\r?\n", text, re.M | re.S)[0]
    block = re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda m: m[1] + sea_markers(z) + m[2], block, count=1)
    text = text.rstrip() + "\n" + block.replace("83={", f"{z}={{", 1)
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

def touching(a):
    pairs = set()
    for u, w in ((a[1:], a[:-1]), (a[:, 1:], a[:, :-1])):
        m = (u != w) & ~np.isin(u, SEA) & ~np.isin(w, SEA)
        pairs |= {tuple(sorted(x)) for x in zip(u[m].tolist(), w[m].tolist())}
    return pairs
def coast(a): return set(np.unique(a[ndi.binary_dilation(np.isin(a, SEA), CROSS) & ~np.isin(a, SEA)]).tolist())
print("estuary px", int(new.sum()), "| newly coastal", sorted(coast(ids) - coast(before)),
      "| no longer neighbours", sorted(touching(before) - touching(ids)))
for i in sorted(coast(ids) - coast(before) | {39, 56}): print("  land px", i, int((before == i).sum()), "->", int((ids == i).sum()))

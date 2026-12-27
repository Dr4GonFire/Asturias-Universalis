#!/usr/bin/env python3
"""Draw the Asturian rivers into map/rivers.bmp, following the base game's conventions.

1 px wide, 4-connected. Each river system has one green source (0) and ends at the coast; a tributary is a blue line
whose last pixel, touching the river it joins, is red (1). The blue index grows with the flow. 254 sea, 255 land.
Courses follow the valleys of heightmap.bmp between hand-picked, approximate waypoints (lon, lat); where a concejo
border runs along a valley floor the river follows it, because those borders are usually the real river. Not surveyed data.
`paths` and `flows` (per river) are left behind for tools/shape_rivers.py.
"""
import pathlib
import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

MAP = pathlib.Path(__file__).resolve().parent.parent / "mod/asturias_universalis/map"
X0, Y1, RES = 580478.0, 4867994.5, 62.5
Image.MAX_IMAGE_PIXELS = None

def pts(s): return [tuple(map(float, p.split(","))) for p in s.split()]
# name, river it joins (None: flows to the sea), waypoints from the headwater down
RIVERS = [
    ("Eo", None, "-7.19,43.09 -7.19,43.35 -7.14,43.41 -7.05,43.47 -7.03,43.60"),
    ("Porcia", None, "-6.84,43.44 -6.88,43.51 -6.89,43.62"),
    ("Navia", None, "-6.97,42.91 -6.91,43.10 -6.87,43.21 -6.85,43.34 -6.81,43.40 -6.74,43.50 -6.72,43.62"),
    ("Negro", None, "-6.56,43.47 -6.535,43.53 -6.535,43.62"),
    ("Esva", None, "-6.44,43.33 -6.47,43.43 -6.46,43.50 -6.45,43.62"),
    ("Nalon", None, "-5.23,43.11 -5.35,43.18 -5.45,43.22 -5.56,43.25 -5.69,43.31 -5.78,43.31 -5.87,43.31 -5.97,43.35 "
                    "-6.05,43.39 -6.11,43.49 -6.07,43.62"),
    ("Aviles", None, "-5.99,43.50 -5.92,43.555 -5.93,43.65"),
    ("Abono", None, "-5.84,43.46 -5.74,43.54 -5.72,43.65"),
    ("Piles", None, "-5.61,43.47 -5.64,43.54 -5.64,43.65"),
    ("Villaviciosa", None, "-5.50,43.42 -5.43,43.48 -5.39,43.62"),
    ("Sella", None, "-5.04,43.14 -5.10,43.24 -5.13,43.35 -5.18,43.39 -5.06,43.46 -5.06,43.55"),
    ("Bedon", None, "-4.95,43.37 -4.87,43.50"),
    ("Puron", None, "-4.75,43.38 -4.70,43.50"),
    ("Deva", None, "-4.62,43.15 -4.58,43.33 -4.52,43.39 -4.51,43.46"),
    ("Ibias", "Navia", "-6.66,42.99 -6.87,43.04 -6.90,43.13"),
    ("Agueira", "Navia", "-7.03,43.26 -6.94,43.25 -6.85,43.27"),
    ("Narcea", "Nalon", "-6.54,42.99 -6.55,43.17 -6.41,43.25 -6.25,43.36 -6.16,43.41 -6.07,43.43"),
    ("Naviego", "Narcea", "-6.45,43.00 -6.50,43.08 -6.55,43.17"),
    ("Piguena", "Narcea", "-6.27,43.05 -6.22,43.20 -6.25,43.36"),
    ("Somiedo", "Piguena", "-6.33,43.04 -6.26,43.10 -6.22,43.20"),
    ("Cubia", "Nalon", "-6.15,43.27 -6.07,43.39"),
    ("Trubia", "Nalon", "-6.00,43.07 -6.09,43.15 -6.03,43.25 -5.97,43.35"),
    ("Quiros", "Trubia", "-5.90,43.09 -5.97,43.15 -6.04,43.22"),
    ("Caudal-Lena", "Nalon", "-5.77,43.01 -5.83,43.16 -5.77,43.25 -5.86,43.31"),
    ("Aller", "Caudal-Lena", "-5.42,43.07 -5.58,43.16 -5.73,43.17 -5.82,43.19"),
    ("Nora", "Nalon", "-5.55,43.41 -5.66,43.39 -5.81,43.41 "
                     "-5.934,43.394 -5.929,43.387 -5.929,43.377 -5.938,43.371 -5.948,43.375 -5.957,43.373 -5.962,43.373 -5.964,43.379 -5.972,43.383 -5.976,43.384"),
    ("Norena", "Nora", "-5.71,43.34 -5.71,43.40"),
    ("Pilona", "Sella", "-5.55,43.39 -5.36,43.35 -5.18,43.39"),
    ("Ponga", "Sella", "-5.16,43.12 -5.16,43.22 -5.11,43.28"),
    ("Guena", "Sella", "-4.93,43.34 -5.01,43.35 -5.10,43.355"),
    ("Dobra", "Sella", "-4.98,43.19 -5.06,43.28 -5.13,43.33"),
    ("Cares", "Deva", "-4.93,43.16 -4.84,43.26 -4.81,43.31 -4.58,43.33"),
    ("Duje", "Cares", "-4.79,43.19 -4.84,43.26"),
    ("Casano", "Cares", "-4.92,43.28 -4.81,43.31"),
]

img = Image.open(MAP / "rivers.bmp"); pal = img.getpalette(); r = np.array(img)
H, W = r.shape
r[r < 254] = 255
sea = r == 254
hm = np.array(Image.open(MAP / "heightmap.bmp").convert("L")).astype(float)
# cheap on valley floors, dear on slopes and ridges
cost = 0.2 + np.exp(np.clip(hm - ndi.minimum_filter(hm, 41), 0, 60) / 5.0)
# approximate mean flow (m3/s) each river adds on its own, without its tributaries: relative sizes, not gauge data
LOCAL = {"Eo": 20, "Porcia": 3, "Navia": 50, "Negro": 2, "Esva": 10, "Nalon": 28, "Aviles": 2, "Abono": 3, "Piles": 1.5,
         "Villaviciosa": 3, "Sella": 14, "Bedon": 4, "Puron": 1.5, "Deva": 14, "Ibias": 12, "Agueira": 5, "Narcea": 22,
         "Naviego": 5, "Piguena": 8, "Somiedo": 6, "Cubia": 3, "Trubia": 8, "Quiros": 8, "Caudal-Lena": 14, "Aller": 10,
         "Nora": 8, "Norena": 1, "Pilona": 10, "Ponga": 6, "Dobra": 6, "Guena": 4, "Cares": 12, "Duje": 4, "Casano": 3}
# concejo borders attract the line (ridge borders stay dear: the slope cost dwarfs the discount)
prov = np.array(Image.open(MAP / "provinces.bmp").convert("RGB")).astype(np.int32)
key = prov[..., 0] << 16 | prov[..., 1] << 8 | prov[..., 2]
border = (key != np.roll(key, 1, 0)) | (key != np.roll(key, 1, 1))
cost = np.where(border & ~sea, cost * 0.15, cost)
tf = Transformer.from_crs(4258, 25829, always_xy=True)
def pixel(p):
    x, y = tf.transform(*p)
    return (int(np.clip((Y1 - y) // RES, 1, H - 2)), int(np.clip((x - X0) // RES, 1, W - 2)))

def route(a, b, margin=60):
    y0, x0 = min(a[0], b[0]) - margin, min(a[1], b[1]) - margin
    y0, x0 = max(y0, 0), max(x0, 0)
    c = cost[y0:max(a[0], b[0]) + margin, x0:max(a[1], b[1]) + margin]
    h, w = c.shape; n = np.arange(h * w).reshape(h, w)
    src, dst, val = [], [], []
    for u, v in ((n[:, :-1], n[:, 1:]), (n[:-1], n[1:])):
        for s, d in ((u, v), (v, u)):
            src.append(s.ravel()); dst.append(d.ravel()); val.append(c.ravel()[d.ravel()])
    g = coo_matrix((np.concatenate(val), (np.concatenate(src), np.concatenate(dst))), shape=(h * w, h * w)).tocsr()
    start, k = n[a[0] - y0, a[1] - x0], n[b[0] - y0, b[1] - x0]
    _, prev = dijkstra(g, indices=start, return_predecessors=True)
    out = []
    while k != start: out.append((y0 + k // w, x0 + k % w)); k = prev[k]
    return [a] + [(int(y), int(x)) for y, x in out[::-1]]

def beside(p): return [(p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1)]

def unloop(path):
    """Cut every place where the line comes back to touch itself."""
    at = {p: n for n, p in enumerate(path)}; out = [path[0]]; n = 0
    while n < len(path) - 1:
        n = max(at[q] for q in beside(path[n]) if q in at and at[q] > n)
        out.append(path[n])
    return out

def join(cut, parent):
    """End a tributary on a pixel that touches exactly one river pixel, belonging to its parent."""
    for back in range(1, min(80, len(cut))):
        head = cut[:-back]; seen = set(head) | {cut[-back]}; blocked = set(head[:-1])
        queue = [(cut[-back], [cut[-back]])]
        for p, way in queue:
            touch = [q for q in beside(p) if q in river]
            if touch:
                if len(touch) == 1 and river[touch[0]] == parent: return head + way
                continue
            if len(way) > back + 40: continue
            for q in beside(p):
                if q in seen or q in river or sea[q]: continue
                if any(s in blocked or s in way[:-1] for s in beside(q)): continue   # no touching itself
                seen.add(q); queue.append((q, way + [q]))
    return []

river = {}                                   # pixel -> name
paths, parents = {}, {}
for name, parent, spec in RIVERS:
    way = [pixel(p) for p in pts(spec)]
    path = [way[0]]
    for a, b in zip(way, way[1:]): path += route(a, b)[1:]
    if parent and river:                     # make sure the line reaches its parent: aim at the closest point of it
        goal = min((q for q, n in river.items() if n == parent), key=lambda q: (q[0] - path[-1][0]) ** 2 + (q[1] - path[-1][1]) ** 2, default=None)
        if goal: path += route(path[-1], goal)[1:]
    path = unloop(path)
    cut, hit = [], False
    for p in path:
        if sea[p]: break
        if p in river or any(q in river for q in beside(p)):
            hit = True
            break                                  # never cross another line
        cut.append(p)
    if parent:
        cut = join(cut, parent) if hit else []
        ok = bool(cut)
    else:
        ok = bool(cut) and any(sea[q] for q in beside(cut[-1]))
    if not ok or len(cut) < 8:
        print("SKIPPED", name, "(did not reach", parent or "the sea", ")"); continue
    for p in cut: river[p] = name
    paths[name] = cut; parents[name] = parent
    print(f"{name}: {len(cut)} px" + (f", joins {parent}" if parent else ", to the sea"))

# flow along each river: its own water grows from the source down, a tributary adds its whole flow where it joins
def total(name): return LOCAL[name] + sum(total(n) for n, p in parents.items() if p == name)
flows = {}
for name, path in paths.items():
    q = LOCAL[name] * np.linspace(0.02, 1, len(path))
    for trib, par in parents.items():
        if par != name: continue
        end = paths[trib][-1]
        at = min(range(len(path)), key=lambda k: abs(path[k][0] - end[0]) + abs(path[k][1] - end[1]))
        q[at:] += total(trib)
    flows[name] = q
    for p, v in zip(path, q): r[p] = 3 + int(np.searchsorted([5, 10, 18, 28, 42, 60, 85, 110], v))
    if parents[name]: r[path[-1]] = 1
    else: r[path[0]] = 0

out = Image.fromarray(r, "P"); out.putpalette(pal); out.save(MAP / "rivers.bmp")

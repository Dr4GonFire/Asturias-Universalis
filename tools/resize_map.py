#!/usr/bin/env python3
"""One-off: 2560x1280 -> 5632x2048 without stretching (x1.6, then 768 px of edge columns on each side).

Usage: python3 -I tools/resize_map.py (refuses to run twice). Rivers are redrawn by add_river.py.
"""
import pathlib, re, runpy, struct
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
W, H, SW, PAD = 5632, 2048, 4096, 768
SEA = list(range(79, 84))
Image.MAX_IMAGE_PIXELS = None

def read_bmp(p):
    """Raw pixels (top row first) and the header + palette, so both survive unchanged."""
    b = p.read_bytes(); off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18); n = struct.unpack_from("<H", b, 28)[0] // 8
    a = np.frombuffer(b, np.uint8, offset=off, count=(w * n + 3) // 4 * 4 * h).reshape(h, -1)[::-1, :w * n]
    return (a if n == 1 else a.reshape(h, w, n)).copy(), b[:off]

def write_bmp(p, a, head):
    h, w = a.shape[:2]; row = a.reshape(h, -1)[::-1]
    data = np.pad(row, ((0, 0), (0, -row.shape[1] % 4))).tobytes()
    head = bytearray(head)
    struct.pack_into("<I", head, 2, len(head) + len(data)); struct.pack_into("<ii", head, 18, w, h)
    struct.pack_into("<I", head, 34, len(data))
    p.write_bytes(bytes(head) + data)

def nearest(a, w, h):
    y = ((np.arange(h) + 0.5) * a.shape[0] / h).astype(int); x = ((np.arange(w) + 0.5) * a.shape[1] / w).astype(int)
    return a[y][:, x]

def widen(a, pad=PAD): return np.pad(a, ((0, 0), (pad, pad)) + ((0, 0),) * (a.ndim - 2), mode="edge")

def smooth(a):
    """Shave stair steps: a pixel takes a neighbouring value that holds at least 5 of its 8 neighbours."""
    p = np.pad(a, 1, mode="edge")
    nb = [p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
    out = a.copy()
    for c in nb:
        m = (c != out) & (sum((n == c).astype(np.uint8) for n in nb) >= 5); out[m] = c[m]
    return out

def crossings(a):
    q = np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, :-1], a[1:, 1:]]); s = np.sort(q, 0)
    return np.argwhere((np.diff(s, axis=0) != 0).all(0))

def pieces(a):
    return {int(i): ndi.label(a[sl] == i, np.ones((3, 3)))[1] for i, sl in enumerate(ndi.find_objects(a), 1) if sl}

# ---- provinces
prov, phead = read_bmp(MAP / "provinces.bmp")
if prov.shape[:2] != (1280, 2560): raise SystemExit("already resized")
key = prov[..., 0].astype(np.int32) | prov[..., 1].astype(np.int32) << 8 | prov[..., 2].astype(np.int32) << 16   # BGR
lut = {}
for l in (MAP / "definition.csv").read_text(encoding="latin-1").splitlines()[1:]:
    f = l.split(";")
    if len(f) > 3: lut[int(f[0])] = (int(f[3]), int(f[2]), int(f[1]))
ids0 = np.zeros(key.shape, np.int32)
for i, (b, g, r) in lut.items(): ids0[key == (b | g << 8 | r << 16)] = i
assert (ids0 > 0).all()
ids = smooth(widen(nearest(ids0, SW, H)))
while len(c := crossings(ids)):
    for y, x in c: ids[y + 1, x + 1] = ids[y + 1, x]
before, after = pieces(ids0), pieces(ids)
assert before == after, {i: (before[i], after.get(i)) for i in before if before[i] != after.get(i)}
colours = np.zeros((max(lut) + 1, 3), np.uint8)
for i, c in lut.items(): colours[i] = c
write_bmp(MAP / "provinces.bmp", colours[ids], phead)
sea = np.isin(ids, SEA)

# ---- terrain (same indices; sea kept in step with the provinces)
ter0, thead = read_bmp(MAP / "terrain.bmp")
ter = smooth(widen(nearest(ter0, SW, H)))
ter[sea] = 15
bad = ~sea & (ter == 15)
near = ndi.distance_transform_edt(sea | bad, return_distances=False, return_indices=True)
ter[bad] = ter[near[0][bad], near[1][bad]]
write_bmp(MAP / "terrain.bmp", ter, thead)

# ---- heightmap: sea level is 94
hm0, hhead = read_bmp(MAP / "heightmap.bmp")
hm = widen(np.array(Image.fromarray(hm0.astype(np.float32), "F").resize((SW, H), Image.BICUBIC)))
hm = np.rint(np.where(sea, np.clip(hm, 0, 93), np.clip(hm, 96, 255))).astype(np.uint8)
write_bmp(MAP / "heightmap.bmp", hm, hhead)

# ---- world normal (same recipe as build_text_files.py)
_, nhead = read_bmp(MAP / "world_normal.bmp")
hs = ndi.gaussian_filter(hm.astype(float), 0.8)
gx = ndi.sobel(hs, axis=1) / 8; gy = ndi.sobel(hs, axis=0) / 8
n = np.stack([-gx, gy, np.full_like(gx, 1 / 1.2)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
n = np.array(Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS))
write_bmp(MAP / "world_normal.bmp", n[..., ::-1], nhead)

# ---- trees: 75/256 of the map, palette kept
tr0, trhead = read_bmp(MAP / "trees.bmp")
tr = widen(nearest(tr0, SW * 75 // 256, H * 75 // 256), PAD * 75 // 256)
tr[nearest(sea, W * 75 // 256, H * 75 // 256)] = 0
write_bmp(MAP / "trees.bmp", tr, trhead)

# ---- colormaps: DXT1 with mipmaps, half the map size
def bc1(rgb):
    h, w = rgb.shape[:2]
    a = np.pad(rgb, ((0, -h % 4), (0, -w % 4), (0, 0)), "edge").astype(np.int32)
    b = a.reshape(a.shape[0] // 4, 4, a.shape[1] // 4, 4, 3).swapaxes(1, 2).reshape(-1, 16, 3)
    def to565(c): return ((c[:, 0] * 31 + 127) // 255 << 11) | ((c[:, 1] * 63 + 127) // 255 << 5) | ((c[:, 2] * 31 + 127) // 255)
    def from565(v): return np.stack([(v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31], 1)
    c0, c1 = to565(b.max(1)), to565(b.min(1))
    e0, e1 = from565(c0), from565(c1)
    pal = np.stack([e0, e1, (2 * e0 + e1) // 3, (e0 + 2 * e1) // 3], 1)
    idx = ((b[:, :, None] - pal[:, None]) ** 2).sum(-1).argmin(-1)
    idx[c0 == c1] = 0
    out = np.empty(len(b), dtype=[("c0", "<u2"), ("c1", "<u2"), ("idx", "<u4")])
    out["c0"], out["c1"], out["idx"] = c0, c1, (idx.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1)
    return out.tobytes()

for p in sorted((MAP / "terrain").glob("colormap_*.dds")):
    head = bytearray(p.read_bytes()[:128])
    src = np.array(Image.open(p).convert("RGB").resize((SW // 2, H // 2), Image.LANCZOS))
    im = Image.fromarray(widen(src, PAD // 2))
    levels = [bc1(np.array(im))]
    while max(im.size) > 1:
        im = im.resize((max(im.width // 2, 1), max(im.height // 2, 1)), Image.BOX); levels.append(bc1(np.array(im)))
    struct.pack_into("<III", head, 12, H // 2, W // 2, len(levels[0])); struct.pack_into("<I", head, 28, len(levels))
    p.write_bytes(bytes(head) + b"".join(levels))

# ---- rivers: blank sea/land canvas with the same header and palette, then redraw
_, rhead = read_bmp(MAP / "rivers.bmp")
write_bmp(MAP / "rivers.bmp", np.where(sea, 254, 255).astype(np.uint8), rhead)
runpy.run_path(str(ROOT / "tools/add_river.py"))

# ---- coordinates (EU4 counts y from the bottom): new_x = 1.6x + 768, new_y = 1.6y
def nx(x): return 1.6 * x + PAD
def ny(y): return 1.6 * y
def edit(p, pattern, repl, count, enc="latin-1"):
    t = p.read_bytes().decode(enc); t, k = re.subn(pattern, repl, t)
    assert k == count, (p.name, k, count); p.write_bytes(t.encode(enc))

def nearest_in(mask, x, y):
    yy, xx = np.nonzero(mask); k = ((xx + 0.5 - x) ** 2 + (H - yy - 0.5 - y) ** 2).argmin()
    return xx[k] + 0.5, H - yy[k] - 0.5

def position(m):
    i = int(m[2]); v = m[3].split(); assert len(v) == 14
    for k in range(6):                       # city, unit, text, port, trade, combat; the 7th pair is an unused 0 0
        x, y = nx(float(v[2 * k])), ny(float(v[2 * k + 1]))
        at = ids[H - 1 - int(y), int(x)]
        coastal = (ndi.binary_dilation(ids == i) & sea).any() if k == 3 and i not in SEA else False
        if coastal:
            if at not in SEA: x, y = nearest_in(sea & ndi.binary_dilation(ids == i), x, y); print("port moved", i)
        elif at != i: x, y = nearest_in(ids == i, x, y); print("marker moved", i, k)
        v[2 * k], v[2 * k + 1] = f"{x:.3f}", f"{y:.3f}"
    return m[1] + " ".join(v) + m[4]
edit(MAP / "positions.txt", r"((\d+)=\{\s*position=\{\s*)([^\r\n]*?)([ \t]*\r?\n)", position, 87)

def pairs(m):
    v = [float(a) for a in m[2].split()]
    return m[1] + " ".join(f"{nx(a) if k % 2 == 0 else ny(a):.6f}" for k, a in enumerate(v)) + m[3]
for p in (MOD / "common/tradenodes").glob("*.txt"):
    edit(p, r"(control=\{\s*)([0-9. ]+?)(\s*\})", pairs, p.read_text(encoding="latin-1").count("control="))

def strait(m):
    x0, y0, x1, y1 = (int(m[k]) for k in range(2, 6))
    return f"{m[1]}{round(nx(x0))};{round(ny(y0))};{round(nx(x1))};{round(ny(y1))}"
edit(MAP / "adjacencies.csv", r"(?m)^(\d+;\d+;sea;\d+;)(\d+);(\d+);(\d+);(\d+)", strait, 1)
edit(MAP / "ambient_object.txt", r"(position=\{\s*)([\d.]+) ([\d.]+) ([\d.]+)",
     lambda m: f"{m[1]}{nx(float(m[2])):.3f} {m[3]} {ny(float(m[4])):.3f}", 1)
edit(MAP / "default.map", r"width = 2560(\r?\n)height = 1280", lambda m: f"width = {W}{m[1]}height = {H}", 1)
print("resized to", W, H)

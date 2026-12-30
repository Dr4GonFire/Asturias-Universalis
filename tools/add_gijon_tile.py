#!/usr/bin/env python3
"""One-off: a Cantabrian Sea tile (376) in front of Gijon Bay, shaped as drawn on a screenshot.
It takes water from Candas (97), Villaviciosa (94) and tile 132 only; a short stretch at each end of Gijon's mouth
stays with Candas and Villaviciosa so ships can still sail between them and the bay.
Usage: python3 -I tools/add_gijon_tile.py   (refuses to run twice)
"""
import pathlib, re, struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
CROSS = ndi.generate_binary_structure(2, 1)
NEW, NAME = 376, "Cantabrian Sea"
OUTLINE = [(3016.3, 595.6), (3018.1, 590.7), (3018.2, 583.6), (3017.5, 573.0), (3017.7, 565.9), (3016.3, 558.0), (3013.3, 548.2), (3012.2, 539.4), (3012.6, 532.3), (3014.9, 527.0), (3018.9, 524.4), (3026.0, 523.5), (3034.8, 525.3), (3050.6, 529.7), (3061.2, 531.4), (3073.5, 532.9), (3085.8, 537.1), (3098.2, 541.5), (3112.3, 548.2), (3124.6, 553.6), (3134.8, 559.2), (3134.4, 565.9), (3132.9, 573.0), (3131.1, 582.7), (3129.9, 588.9), (3128.6, 595.1), (3126.0, 600.4), (3121.9, 606.6), (3118.4, 609.8), (3114.0, 611.9), (3108.7, 612.1), (3104.3, 611.0), (3099.0, 608.4), (3093.8, 604.8), (3088.0, 601.5), (3086.7, 601.0), (3081.4, 602.7), (3077.0, 606.3), (3074.6, 610.2), (3073.9, 619.0), (3073.2, 627.1), (3071.8, 630.5), (3050.6, 619.9), (3033.0, 611.0), (3021.6, 605.7), (3016.3, 598.7)]   # provinces.bmp pixels, row 0 = top

def rd(p, enc="utf-8"): return p.read_bytes().decode(enc, "surrogateescape")
def wr(p, t, enc="utf-8"): p.write_bytes(t.encode(enc, "surrogateescape"))
def sub(p, pattern, repl, enc="utf-8"):
    t, k = re.subn(pattern, repl, rd(p, enc)); assert k == 1, (p.name, pattern, k); wr(p, t, enc)

defs = rd(MAP / "definition.csv", "cp1252")
if re.search(rf"^{NEW};", defs, re.M): raise SystemExit("already applied")
raw = (MAP / "provinces.bmp").read_bytes(); off = struct.unpack_from("<I", raw, 10)[0]
W, H = struct.unpack_from("<ii", raw, 18)
px = np.frombuffer(raw, np.uint8, offset=off, count=W * 3 * H).reshape(H, W, 3)[::-1].copy()
code = px[..., 2].astype(np.int32) << 16 | px[..., 1].astype(np.int32) << 8 | px[..., 0]
ids = np.zeros((H, W), np.int32); colour = {}
for line in defs.splitlines()[1:]:
    f = line.split(";"); i = int(f[0]); colour[i] = tuple(map(int, f[1:4]))
    ids[code == (colour[i][0] << 16 | colour[i][1] << 8 | colour[i][2])] = i
assert (ids > 0).all()
before = ids.copy()
colour[NEW] = (NEW * 67 % 256, NEW * 131 % 256, (NEW * 193 + NEW // 256 * 101) % 256)
assert len(set(colour.values())) == len(colour)

GIVERS = [94, 97, 132]
poly = Image.new("1", (W, H)); ImageDraw.Draw(poly).polygon(OUTLINE, fill=1)
ids[np.array(poly) & np.isin(before, GIVERS)] = NEW
# thin leftovers of tile 132 between the drawn line and its old edge join the new tile
rest = ids == 132
core = ndi.binary_opening(rest, iterations=7)
lab, n = ndi.label(core, CROSS); core = lab == np.bincount(lab.ravel())[1:].argmax() + 1
ids[rest & ~ndi.binary_dilation(core, iterations=8, mask=rest)] = NEW
seas = [int(v) for v in re.search(r"sea_starts = \{([^}]*)\}", rd(MAP / "default.map"))[1].split()] + [NEW]
def crossings():
    q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
    return np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
def crumbs():
    for z in GIVERS + [NEW]:
        lab, n = ndi.label(ids == z, CROSS)
        if n > 1:
            main = np.bincount(lab.ravel())[1:].argmax() + 1
            for j in set(range(1, n + 1)) - {main}:
                m = lab == j; ring = ids[ndi.binary_dilation(m, CROSS) & ~m]
                ring = ring[np.isin(ring, seas) & (ring != z) & (ring != 93)]
                assert ring.size and m.sum() < 400, (z, int(m.sum()))
                ids[m] = np.bincount(ring).argmax()
crumbs()
for _ in range(20):
    for y, x in crossings():
        for c in ((y, x), (y, x + 1), (y + 1, x), (y + 1, x + 1)):
            if ids[c] in GIVERS + [NEW]:
                other = [o for o in ((y, x), (y, x + 1), (y + 1, x), (y + 1, x + 1)) if o != c and ids[o] in seas and ids[o] != 93 and abs(o[0] - c[0]) + abs(o[1] - c[1]) == 1]
                if other: ids[c] = ids[other[0]]; break
    crumbs()
    if not len(crossings()): break
assert not len(crossings())
changed = before != ids
assert np.isin(before[changed], GIVERS).all() and not ((before == 93) != (ids == 93)).any()
for z in (94, 97):
    border = int(((ids == 93) & ndi.binary_dilation(ids == z, CROSS)).sum())
    assert border >= 4, (z, border); print("Gijon Bay still borders", z, "along", border, "px")

lut = np.zeros((NEW + 1, 3), np.uint8)
for i, c in colour.items(): lut[i] = c[::-1]
px[changed] = lut[ids[changed]]
(MAP / "provinces.bmp").write_bytes(raw[:off] + px[::-1].tobytes() + raw[off + W * 3 * H:])

# ---- markers: the new tile, and any zone whose old marker now lies outside it
pos = rd(MAP / "positions.txt", "cp1252")
def marks(z):
    d = ndi.distance_transform_edt(np.pad(ids == z, 1))[1:-1, 1:-1]
    r, c = np.unravel_index(d.argmax(), d.shape)
    return " ".join(f"{v:.3f}" for v in [c + .5, H - r - .5] * 6 + [0, 0])
def block(z): return re.search(rf"^{z}=\{{.*?^\}}", pos, re.M | re.S)[0]
def setmarks(text, line):
    return re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda g: g[1] + line + g[2], text, count=1)
for z in GIVERS:
    v = list(map(float, re.search(r"position=\{\s*([^\r\n]+)", block(z))[1].split()))
    if any(ids[H - 1 - int(v[k + 1]), int(v[k])] != z for k in range(0, 12, 2)):
        pos = pos.replace(block(z), setmarks(block(z), marks(z))); print("moved markers of", z)
pos = pos.rstrip() + f"\n#{NAME}\n" + setmarks(block(132), marks(NEW)).replace("132={", f"{NEW}={{", 1) + "\n"
wr(MAP / "positions.txt", pos, "cp1252")

wr(MAP / "definition.csv", defs.rstrip("\r\n") + "\n" + ";".join(map(str, (NEW, *colour[NEW], f"{NAME} {NEW}", "x"))) + "\n", "cp1252")
sub(MAP / "default.map", r"(sea_starts = \{[^}]*?375)", rf"\1 {NEW}")
sub(MAP / "area.txt", r"(cantabrian_sea_area = \{[^}]*?375)", rf"\1 {NEW}", "cp1252")
wr(MAP / "trade_winds.txt", rd(MAP / "trade_winds.txt").rstrip() + f"\n{NEW} = 180\n")
sub(MOD / "localisation/replace/asturias_universalis_l_english.yml", r'( PROV375:0 "[^"]*")', rf'\1\n PROV{NEW}:0 "{NAME}"')
hist = MOD / "history/provinces"
(hist / f"{NEW} - {NAME}.txt").write_bytes((hist / f"132 - {NAME}.txt").read_bytes())
for z in GIVERS + [NEW]: print(z, int((before == z).sum()), "->", int((ids == z).sum()), "px")

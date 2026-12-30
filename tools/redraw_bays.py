#!/usr/bin/env python3
"""One-off: redraw the inner coastal sea zones along concejo borders and capes (89-97 reshaped, 125-131 new).
DIVIDERS are the borders drawn by hand on screenshots, in provinces.bmp pixels (row 0 = top), coast end first.
Usage: python3 -I tools/redraw_bays.py   (refuses to run twice)
"""
import pathlib, re, struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
CROSS = ndi.generate_binary_structure(2, 1)

DIVIDERS = [
    ("tapia|blanco", [(1455, 679), (1454, 672), (1451, 665), (1449, 658), (1448, 651), (1448, 644), (1448, 636), (1449, 629), (1450, 623), (1453, 616), (1453, 609), (1451, 603), (1448, 596), (1445, 590)]),
    ("blanco|navia", [(1654, 680), (1655, 672), (1655, 666), (1654, 659), (1654, 652), (1654, 645), (1653, 638), (1653, 632), (1652, 626), (1650, 620), (1649, 614), (1648, 607), (1648, 600), (1648, 593)]),
    ("navia|luarca", [(1797, 671), (1797, 664), (1798, 657), (1800, 650), (1801, 643), (1803, 636), (1805, 629), (1806, 623), (1807, 616), (1808, 609), (1808, 602), (1810, 595), (1810, 588), (1809, 581)]),
    ("luarca|busto", [(1981, 652), (1981, 647), (1981, 642), (1982, 637), (1983, 632), (1984, 628), (1986, 622), (1987, 616), (1987, 609), (1986, 603), (1986, 596), (1985, 590), (1984, 585), (1983, 579)]),
    ("busto|cudillero", [(2271, 601), (2272, 595), (2273, 590), (2273, 584), (2272, 578), (2272, 573), (2271, 567), (2270, 562), (2270, 556), (2270, 551), (2271, 546), (2273, 541), (2276, 536), (2277, 532)]),
    ("cudillero|castrillon", [(2496, 642), (2495, 635), (2494, 627), (2493, 620), (2492, 613), (2492, 606), (2493, 600), (2494, 593), (2494, 587), (2493, 580), (2493, 573), (2492, 566), (2490, 559), (2490, 551)]),
    ("castrillon|aviles", [(2659, 601), (2653, 596), (2647, 592), (2641, 587), (2636, 581), (2632, 574), (2630, 567), (2631, 559), (2631, 552), (2628, 545), (2624, 538), (2620, 531), (2616, 524), (2612, 518)]),
    ("aviles|penas", [(2764, 481), (2758, 479), (2752, 478), (2745, 477), (2739, 476), (2733, 473), (2728, 470), (2723, 466), (2720, 462), (2716, 458), (2711, 453), (2707, 450), (2701, 446), (2697, 442)]),
    ("penas|candas", [(2820, 496), (2824, 491), (2829, 486), (2835, 482), (2842, 480), (2848, 478), (2855, 475), (2862, 473), (2867, 469), (2872, 464), (2876, 458), (2878, 451), (2879, 444), (2881, 437)]),
    ("candas|gijon", [(3016, 597), (3016, 590), (3014, 584), (3012, 578), (3010, 571), (3009, 564), (3007, 558), (3006, 551), (3007, 544), (3008, 538), (3009, 531), (3011, 524), (3013, 518), (3014, 511)]),
    ("gijon|villaviciosa", [(3072, 629), (3080, 626), (3088, 624), (3096, 623), (3104, 622), (3111, 618), (3117, 613), (3123, 607), (3129, 601), (3134, 595), (3139, 589), (3142, 581), (3145, 574), (3149, 567)]),
    ("villaviciosa|colunga", [(3477, 659), (3478, 652), (3478, 645), (3478, 638), (3478, 632), (3479, 625), (3481, 618), (3484, 612), (3487, 606), (3489, 600), (3491, 594), (3493, 587), (3496, 581), (3498, 575)]),
    ("colunga|ribadesella", [(3610, 762), (3611, 755), (3612, 747), (3613, 740), (3615, 733), (3616, 725), (3617, 718), (3619, 711), (3620, 704), (3622, 696), (3623, 689), (3624, 682), (3625, 675), (3627, 668)]),
    ("ribadesella|llanes", [(3916, 770), (3915, 764), (3915, 758), (3915, 751), (3915, 745), (3916, 739), (3916, 733), (3916, 727), (3917, 721), (3917, 715), (3918, 709), (3918, 702), (3918, 696), (3918, 690)]),
    ("llanes|ribadedeva", [(4447, 861), (4447, 854), (4447, 848), (4447, 841), (4447, 835), (4446, 828), (4445, 822), (4445, 815), (4445, 809), (4445, 802), (4444, 796), (4444, 789), (4445, 783), (4444, 777)]),
]
# west to east, one more than there are dividers
ZONES = [(125, "Tapia Bay"), (126, "Cabo Blanco"), (89, "Navia Bay"), (90, "Luarca Bay"), (127, "Cabo Busto"),
         (91, "Cudillero Bay"), (128, "Castrillón Bay"), (92, "Avilés Bay"), (129, "Cabo Peñas"), (97, "Candás Bay"),
         (93, "Gijón Bay"), (94, "Villaviciosa Bay"), (130, "Colunga Bay"), (95, "Ribadesella Bay"),
         (96, "Llanes Bay"), (131, "Ribadedeva Bay")]
OLD = list(range(89, 98)); NEW = list(range(125, 132)); LAST = 131

def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
def rd(p, enc="utf-8"): return p.read_bytes().decode(enc, "surrogateescape")
def wr(p, t, enc="utf-8"): p.write_bytes(t.encode(enc, "surrogateescape"))
def sub(p, pattern, repl, enc="utf-8"):
    t, k = re.subn(pattern, repl, rd(p, enc)); assert k == 1, (p.name, pattern, k); wr(p, t, enc)

if b"Cabo Blanco" in (MAP / "definition.csv").read_bytes(): raise SystemExit("already applied")
b = (MAP / "provinces.bmp").read_bytes(); off = struct.unpack_from("<I", b, 10)[0]
W, H = struct.unpack_from("<ii", b, 18)
prov = np.frombuffer(b, np.uint8, offset=off, count=W * 3 * H).reshape(H, W, 3)[::-1].copy()
ids = np.zeros((H, W), np.int32)
for i in range(1, 125): ids[(prov == rgb(i)[::-1]).all(-1)] = i
assert (ids > 0).all()
water = np.isin(ids, OLD)          # only these pixels change hands: coastline, estuaries and open sea stay
harbour = ids == 93                # Gijon's harbour, behind its mouth line, stays with Gijon Bay whole
water &= ~harbour

# ---- cut the band along the dividers, each one stretched until it leaves the band at both ends
def stretch(line):
    pts = [np.array(p, float) for p in line]
    for end, back in ((0, 3), (-1, -4)):
        d = pts[end] - pts[back]; d /= np.hypot(*d); p = pts[end].copy()
        for _ in range(60):
            p += d
            x, y = np.round(p).astype(int)
            if not water[y, x]: break
        p += 2 * d
        pts.insert(0 if end == 0 else len(pts), p)
    return [tuple(np.round(p).astype(int).tolist()) for p in pts]
cut = Image.new("1", (W, H)); draw = ImageDraw.Draw(cut)
for _, line in DIVIDERS: draw.line(stretch(line), fill=1, width=2)
cut = np.array(cut)
lab, n = ndi.label(water & ~cut, CROSS)
size = ndi.sum_labels(np.ones_like(lab), lab, range(1, n + 1))
parts = [j + 1 for j in range(n) if size[j] > 1500]
# order the pieces west to east
parts.sort(key=lambda j: np.nonzero(lab == j)[1].mean())
assert len(parts) == len(ZONES), [(int(size[j - 1]), int(np.nonzero(lab == j)[1].mean())) for j in parts]
new = np.zeros_like(ids)
for j, (z, _) in zip(parts, ZONES): new[lab == j] = z
near = ndi.distance_transform_edt(new == 0, return_distances=False, return_indices=True)
new[water] = new[tuple(near)][water]
ids[water] = new[water]
water |= harbour; ids[harbour] = 93
for z, _ in ZONES:                 # crumbs cut off by a line go to the neighbour they touch most
    lab, n = ndi.label(ids == z, CROSS)
    if n > 1:
        main = np.bincount(lab.ravel())[1:].argmax() + 1
        for j in set(range(1, n + 1)) - {main}:
            m = lab == j; ring = ids[ndi.binary_dilation(m, CROSS) & ~m & water]
            assert m.sum() < 400 and ring.size, (z, int(m.sum()))
            ids[m] = np.bincount(ring).argmax()

seas = [79, 80, 81, 82, 83] + OLD + [122, 123, 124] + NEW
def crossings():
    q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
    return np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
for y, x in crossings():
    wet = [c for c in ((y, x), (y, x + 1), (y + 1, x), (y + 1, x + 1)) if ids[c] in seas]
    ids[wet[1]] = ids[wet[0]]
assert not len(crossings())
for z in seas: assert ndi.label(ids == z, CROSS)[1] == 1, z
colours = np.zeros((LAST + 1, 3), np.uint8)
for i in range(1, LAST + 1): colours[i] = rgb(i)[::-1]
assert len({tuple(c) for c in colours}) == LAST + 1
(MAP / "provinces.bmp").write_bytes(b[:off] + colours[ids][::-1].tobytes() + b[off + W * 3 * H:])

# ---- sea zone markers in the middle of each zone
pos = rd(MAP / "positions.txt", "cp1252")
def marks(z):
    d = ndi.distance_transform_edt(np.pad(ids == z, 1))[1:-1, 1:-1]
    r, c = np.unravel_index(d.argmax(), d.shape)
    return " ".join(f"{v:.3f}" for v in [c + .5, H - r - .5] * 6 + [0, 0])
def block(z): return re.search(rf"^{z}=\{{.*?^\}}", pos, re.M | re.S)[0]
def setmarks(text, line):
    return re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda g: g[1] + line + g[2], text, count=1)
template = block(89)
for z, name in ZONES:
    if z in OLD:
        pos = re.sub(rf"#[^\n]*(\r?\n){z}=\{{", lambda g: f"#{name}{g[1]}{z}={{", pos)
        pos = pos.replace(block(z), setmarks(block(z), marks(z)))
for z, name in sorted(ZONES):
    if z in NEW:
        pos = pos.rstrip() + f"\n#{name}\n" + setmarks(template, marks(z)).replace("89={", f"{z}={{", 1) + "\n"
wr(MAP / "positions.txt", pos, "cp1252")

# ---- text files and history
names = dict(ZONES)
lines = rd(MAP / "definition.csv", "cp1252").rstrip("\r\n").split("\n")
for k, line in enumerate(lines):
    f = line.split(";")
    if f[0].isdigit() and int(f[0]) in OLD: f[4] = names[int(f[0])]; lines[k] = ";".join(f)
lines += [";".join(map(str, (z, *rgb(z), names[z], "x"))) for z in NEW]
wr(MAP / "definition.csv", "\n".join(lines) + "\n", "cp1252")
ids_txt = " ".join(map(str, NEW))
sub(MAP / "default.map", r"(sea_starts = \{[^}]*?124)", rf"\1 {ids_txt}")
sub(MAP / "area.txt", r"(cantabrian_sea_area = \{[^}]*?124)", rf"\1 {ids_txt}", "cp1252")
wr(MAP / "trade_winds.txt", rd(MAP / "trade_winds.txt").rstrip() + "".join(f"\n{z} = 180" for z in NEW) + "\n")
loc = MOD / "localisation/replace/asturias_universalis_l_english.yml"
for z in OLD: sub(loc, rf'( PROV{z}:0 )"[^"]*"', rf'\g<1>"{names[z]}"')
sub(loc, r'( PROV124:0 "[^"]*")', lambda g: g[1] + "".join(f'\n PROV{z}:0 "{names[z]}"' for z in NEW))
hist = MOD / "history/provinces"
seafile = next(hist.glob("89 - *.txt")).read_bytes()
for z, name in ZONES:
    for old in hist.glob(f"{z} - *.txt"): old.unlink()
    (hist / f"{z} - {name}.txt").write_bytes(seafile)
for z, name in ZONES: print(z, name, int((ids == z).sum()), "px")

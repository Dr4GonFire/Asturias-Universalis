#!/usr/bin/env python3
"""One-off: the Navia (123) and Nalon (124) estuaries become their own sea zones; a strait joins Navia and Coana.
The Nalon strait now crosses the new zone. Usage: python3 -I tools/split_navia_nalon.py   (refuses to run twice)
"""
import pathlib, re, struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
CROSS = ndi.generate_binary_structure(2, 1)
SEAS = [79, 80, 81, 82, 83] + list(range(89, 98)) + [122]
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
def text(p): return p.read_bytes().decode("utf-8", "surrogateescape")
def save(p, t): p.write_bytes(t.encode("utf-8", "surrogateescape"))
def sub(p, pattern, repl):
    t, k = re.subn(pattern, repl, text(p)); assert k == 1, (p.name, pattern, k); save(p, t)

if b"Navia Estuary" in (MAP / "definition.csv").read_bytes(): raise SystemExit("already applied")
b = (MAP / "provinces.bmp").read_bytes(); off = struct.unpack_from("<I", b, 10)[0]
W, H = struct.unpack_from("<ii", b, 18)
prov = np.frombuffer(b, np.uint8, offset=off, count=W * 3 * H).reshape(H, W, 3)[::-1].copy()
ids = np.zeros((H, W), np.int32)
for i in range(1, 123): ids[(prov == rgb(i)[::-1]).all(-1)] = i
assert (ids > 0).all()
def nearest(mask, x, row):
    r, c = np.nonzero(mask); k = ((c - x) ** 2 + (r - row) ** 2).argmin(); return int(c[k]), int(r[k])

# new zone: (name, bay it is cut from, mouth line as (province, column, row) x2, a point up the estuary)
NEW = {123: ("Navia Estuary", 89, (18, 1647, 678), (41, 1661, 679), (1652, 765)),
       124: ("Nalon Estuary", 91, (39, 2483, 643), (69, 2509, 637), (2492, 736))}
for z, (name, bay, w, e, seed) in NEW.items():
    a, c = nearest(ids == w[0], *w[1:]), nearest(ids == e[0], *e[1:])
    cut = Image.new("1", (W, H)); ImageDraw.Draw(cut).line([a, c], fill=1); cut = np.array(cut)
    lab, _ = ndi.label((ids == bay) & ~cut, CROSS)
    sx, sr = nearest(ids == bay, *seed)
    inner = lab == lab[sr, sx]
    assert 500 < inner.sum() < 8000, (name, inner.sum())
    ids[inner | (cut & (ids == bay) & ndi.binary_dilation(inner, CROSS))] = z
    lab, n = ndi.label(ids == bay, CROSS)                 # crumbs of the bay left behind the line
    for j in range(1, n + 1):
        if (lab == j).sum() < 60: ids[lab == j] = z
    assert ndi.label(ids == z, CROSS)[1] == 1 and ndi.label(ids == bay, CROSS)[1] == 1, name
    print(name, "mouth", a, c, "px", int((ids == z).sum()))
wet_ids = SEAS + [123, 124]
def crossings():
    q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
    return np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0))
for y, x in crossings():
    wet = [c for c in ((y, x), (y, x + 1), (y + 1, x), (y + 1, x + 1)) if ids[c] in wet_ids]
    ids[wet[1]] = ids[wet[0]]
assert not len(crossings())
colours = np.zeros((125, 3), np.uint8)
for i in range(1, 125): colours[i] = rgb(i)[::-1]
assert len({tuple(c) for c in colours}) == 125
(MAP / "provinces.bmp").write_bytes(b[:off] + colours[ids][::-1].tobytes() + b[off + W * 3 * H:])

# ---- sea zone markers: new ones for the estuaries, and for a bay whose old markers fell into one
pos = text(MAP / "positions.txt")
def marks(z):
    d = ndi.distance_transform_edt(np.pad(ids == z, 1))[1:-1, 1:-1]
    r, c = np.unravel_index(d.argmax(), d.shape)
    return " ".join(f"{v:.3f}" for v in [c + .5, H - r - .5] * 6 + [0, 0])
def setmarks(block, line):
    return re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda g: g[1] + line + g[2], block, count=1)
def block_of(i): return re.search(rf"^{i}=\{{.*?^\}}", pos, re.M | re.S)[0]
for bay in (89, 91):
    v = list(map(float, re.search(r"position=\{\s*([^\r\n]+)", block_of(bay))[1].split()))
    if any(ids[H - 1 - int(v[k + 1]), int(v[k])] != bay for k in range(0, 12, 2)):
        pos = pos.replace(block_of(bay), setmarks(block_of(bay), marks(bay))); print("moved markers of", bay)
for z, (name, bay, *_) in NEW.items():
    pos = pos.rstrip() + f"\n#{name}\n" + setmarks(block_of(bay), marks(z)).replace(f"{bay}={{", f"{z}={{", 1) + "\n"
save(MAP / "positions.txt", pos)

# ---- straits: Coana - Navia at Navia town; the Nalon one now runs through its estuary
def bank(row):
    """Land pixels 3 px in from each bank of the Navia estuary on this row."""
    xs = np.nonzero(ids[row, 1600:1720] == 123)[0] + 1600
    return (int(xs.min()) - 3, row), (int(xs.max()) + 3, row)
port_row = H - 1 - int(float(re.search(r"position=\{\s*([^\r\n]+)", block_of(41))[1].split()[7]))
for row in sorted(range(port_row - 25, port_row + 26), key=lambda r: abs(r - port_row - 6)):
    if not (ids[row] == 123).any(): continue
    (x0, r0), (x1, r1) = bank(row)
    if ids[r0, x0] == 18 and ids[r1, x1] == 41 and (ids[row, x0 + 3:x1 - 2] == 123).all(): break
else: raise SystemExit("no place for the Navia strait")
strait = f"18;41;sea;123;{x0};{H - 1 - row};{x1};{H - 1 - row};Ria de Navia"
sub(MAP / "adjacencies.csv", r"(39;69;sea;)91(;[^\r\n]*)(\r?\n)", rf"\g<1>124\2\g<3>{strait}\g<3>")
for line in text(MAP / "adjacencies.csv").splitlines()[1:]:
    f = line.split(";")
    if f[0] != "-1":
        for pid, x, y in ((f[0], f[4], f[5]), (f[1], f[6], f[7])): assert ids[H - 1 - int(y), int(x)] == int(pid), line
print("strait", strait)

# ---- text files
new_ids = " ".join(map(str, NEW))
save(MAP / "definition.csv", text(MAP / "definition.csv").rstrip("\r\n") + "\n"
     + "".join(";".join(map(str, (z, *rgb(z), n[0], "x"))) + "\n" for z, n in NEW.items()))
sub(MAP / "default.map", r"(sea_starts = \{[^}]*?122)", rf"\1 {new_ids}")
sub(MAP / "area.txt", r"(cantabrian_sea_area = \{[^}]*?122)", rf"\1 {new_ids}")
save(MAP / "trade_winds.txt", text(MAP / "trade_winds.txt").rstrip() + "".join(f"\n{z} = 180" for z in NEW) + "\n")
loc = MOD / "localisation/replace/asturias_universalis_l_english.yml"
sub(loc, r'( PROV122:0 "Eo Estuary")', r'\1\n PROV123:0 "Navia Estuary"\n PROV124:0 "Nalón Estuary"')
for z, n in NEW.items():
    (MOD / f"history/provinces/{z} - {n[0]}.txt").write_bytes((MOD / "history/provinces/122 - Eo Estuary.txt").read_bytes())

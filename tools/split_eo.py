#!/usr/bin/env python3
"""One-off: the Ria del Eo becomes its own sea zone (122), Castropol and Vegadeo markers move to the real towns,
and the minimap is repainted from the current coastline. Usage: python3 -I tools/split_eo.py   (refuses to run twice)
"""
import math, pathlib, re, struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"
Image.MAX_IMAGE_PIXELS = None
BAY, EO = 89, 122
SEAS = [79, 80, 81, 82, 83] + list(range(89, 98))
CROSS = ndi.generate_binary_structure(2, 1)
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
def text(p): return p.read_bytes().decode("utf-8", "surrogateescape")
def save(p, t): p.write_bytes(t.encode("utf-8", "surrogateescape"))
def sub(p, pattern, repl):
    t, k = re.subn(pattern, repl, text(p)); assert k == 1, (p.name, pattern, k); save(p, t)

if b"Eo Estuary" in (MAP / "definition.csv").read_bytes(): raise SystemExit("already applied")
b = (MAP / "provinces.bmp").read_bytes(); off = struct.unpack_from("<I", b, 10)[0]
W, H = struct.unpack_from("<ii", b, 18)
prov = np.frombuffer(b, np.uint8, offset=off, count=W * 3 * H).reshape(H, W, 3)[::-1].copy()
ids = np.zeros((H, W), np.int32)
for i in range(1, 122): ids[(prov == rgb(i)[::-1]).all(-1)] = i
assert (ids > 0).all()

# ---- the mouth line: Castropol's north-west corner to the Galician point across the water
def nearest(mask, x, row):
    r, c = np.nonzero(mask); k = ((c - x) ** 2 + (r - row) ** 2).argmin(); return int(c[k]), int(r[k])
a, z = nearest(ids == 17, 1267, 690), nearest(ids == 84, 1247, 712)
cut = Image.new("1", (W, H)); ImageDraw.Draw(cut).line([a, z], fill=1, width=1); cut = np.array(cut)
lab, n = ndi.label((ids == BAY) & ~cut, CROSS)
inner = lab == lab[np.nonzero(ids == BAY)[0].max(), np.nonzero(ids[np.nonzero(ids == BAY)[0].max()] == BAY)[0][0]]
ria = inner | (cut & (ids == BAY) & ndi.binary_dilation(inner, CROSS))
ids[ria] = EO
assert ndi.label(ids == EO, CROSS)[1] == 1 and ndi.label(ids == BAY, CROSS)[1] == 1
q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
for y, x in np.argwhere((np.diff(np.sort(q, 0), axis=0) != 0).all(0)):
    cells = [(y, x), (y, x + 1), (y + 1, x), (y + 1, x + 1)]
    wet = [c for c in cells if ids[c] in SEAS + [EO]]
    ids[wet[1]] = ids[wet[0]]
q = np.stack([ids[:-1], np.roll(ids, -1, 1)[:-1], ids[1:], np.roll(ids, -1, 1)[1:]])
assert not (np.diff(np.sort(q, 0), axis=0) != 0).all(0).any()
print("mouth line", a, z, "| Eo px", int((ids == EO).sum()), "| Navia Bay px", int((ids == BAY).sum()))
colours = np.zeros((123, 3), np.uint8)
for i in range(1, 123): colours[i] = rgb(i)[::-1]
assert len({tuple(c) for c in colours}) == 123
(MAP / "provinces.bmp").write_bytes(b[:off] + colours[ids][::-1].tobytes() + b[off + W * 3 * H:])

# ---- positions (y counts from the bottom)
sea = np.isin(ids, SEAS + [EO])
riv = np.array(Image.open(MAP / "rivers.bmp"))
dry = ~sea & (ndi.distance_transform_edt(~sea) > 3) & (ndi.distance_transform_edt(~(riv < 12)) > 3)
def pt(mask, x, row):
    c, r = nearest(mask, x, row); return c + 0.5, H - r - 0.5
def facing(pid, x, y):                          # same rule as build_text_files.py: the dock faces away from the land
    c, r = int(x), H - 1 - int(y)
    yy, xx = np.nonzero(ids[r - 3:r + 4, c - 3:c + 4] == pid)
    return math.atan2(yy.mean() - 3, -(xx.mean() - 3))
def markers(pid, town):
    mine = ids == pid; shore = (ids == EO) & ndi.binary_dilation(mine, CROSS)
    city = pt(mine & dry, *town)
    cx, cr = city[0], H - city[1]
    port = pt(shore, cx, cr)
    unit = pt(mine & dry & (np.hypot(*np.ogrid[-cr:H - cr, -cx:W - cx]) >= 9), cx + 10, cr + 3)
    fight = pt(mine & dry & (np.hypot(*np.ogrid[-cr:H - cr, -cx:W - cx]) >= 9)
               & (np.hypot(*np.ogrid[unit[1] - H:unit[1], -unit[0]:W - unit[0]]) >= 8), cx + 2, cr + 11)
    return city, unit, port, fight
pos = text(MAP / "positions.txt")
for pid, town in ((17, (1259, 749)), (74, (1234, 862))):       # Castropol and A Veiga/Vegadeo town centres
    city, unit, port, fight = markers(pid, town)
    m = re.search(rf"^{pid}=\{{.*?^\}}", pos, re.M | re.S); block = m[0]
    old = re.search(r"position=\{\s*([^\r\n]+)", block)[1].split()
    label = (float(old[4]), float(old[5]))
    new = [*city, *unit, *label, *port, *city, *fight, 0, 0]
    block2 = re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda g: g[1] + " ".join(f"{v:.3f}" for v in new) + g[2], block, count=1)
    block2 = re.sub(r"(rotation=\{\s*)[^\r\n]*?([ \t]*\r?\n)",
                    lambda g: g[1] + f"0.000 0.000 0.000 {facing(pid, *port):.3f} 0.000 0.000 0.000" + g[2], block2, count=1)
    pos = pos[:m.start()] + block2 + pos[m.end():]
    print(pid, "city", city, "unit", unit, "port", port, "combat", fight, "dock", round(facing(pid, *port), 3))
dist = ndi.distance_transform_edt(np.pad(ids == EO, 1))[1:-1, 1:-1]
r, c = np.unravel_index(dist.argmax(), dist.shape)
marks = " ".join(f"{v:.3f}" for v in [c + .5, H - r - .5] * 6 + [0, 0])
block = re.search(r"^89=\{.*?^\}", pos, re.M | re.S)[0]
block = re.sub(r"(position=\{\s*)[^\r\n]*?([ \t]*\r?\n)", lambda g: g[1] + marks + g[2], block, count=1)
save(MAP / "positions.txt", pos.rstrip() + "\n#Eo Estuary\n" + block.replace("89={", f"{EO}={{", 1) + "\n")

# ---- text files
save(MAP / "definition.csv", text(MAP / "definition.csv").rstrip("\r\n") + "\n" + ";".join(map(str, (EO, *rgb(EO), "Eo Estuary", "x"))) + "\n")
sub(MAP / "default.map", r"(sea_starts = \{[^}]*?97)", rf"\1 {EO}")
sub(MAP / "area.txt", r"(cantabrian_sea_area = \{[^}]*?97)", rf"\1 {EO}")
save(MAP / "trade_winds.txt", text(MAP / "trade_winds.txt").rstrip() + f"\n{EO} = 180\n")
loc = MOD / "localisation/replace/asturias_universalis_l_english.yml"
sub(loc, r'( PROV89:0 "Navia Bay")', rf'\1\n PROV{EO}:0 "Eo Estuary"')
(MOD / f"history/provinces/{EO} - Eo Estuary.txt").write_bytes((MOD / "history/provinces/89 - Tapia Bay.txt").read_bytes())

# ---- Langreo: dutch_republic is a republic reform, not a government type
lan = MOD / "history/countries/LAN - Langreo.txt"
sub(lan, r"government = dutch_republic(\r?\n)add_government_reform = feudalism_reform", r"government = republic\1add_government_reform = dutch_republic")

# ---- minimap: import_orbis.py's recipe, which only needs our own terrain.bmp
src = (ROOT / "tools/import_orbis.py").read_text(encoding="utf-8")
env = dict(np=np, Image=Image, struct=struct)
exec(src[src.index("def bc("):src.index("# ---- terrain atlas")], env)
mini = MOD / "gfx/interface/minimap.dds"
h, w = struct.unpack_from("<II", mini.read_bytes(), 12)
water = (np.array(Image.open(MAP / "terrain.bmp")) == 15).astype(np.uint8) * 255
s = np.array(Image.fromarray(water).resize((2816, 1024), Image.BILINEAR))
s = np.array(Image.fromarray(s).resize((w, h), Image.LANCZOS))[..., None] / 255.0
mm = np.array((106, 88, 48)) * (1 - s) + np.array((168, 148, 102)) * s
env["dds"](mini, np.dstack([mm, np.full((h, w), 255)]).clip(0, 255).astype(np.uint8), True)
print("minimap", w, h)

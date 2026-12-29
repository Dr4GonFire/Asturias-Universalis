#!/usr/bin/env python3
"""One-off: remove the streaks in the Galicia, Cantabria and Castilla y Leon wastelands (ids 84-86).

add_mountain_wastelands.py rebuilt the relief from a DEM that only covers Asturias, so the edge values were
smeared outwards. This puts the earlier smooth relief, terrain and colormaps back outside Asturias, blended
over the first pixels of the border, and recomputes the normal map.
Usage: python3 -I tools/restore_outer_relief.py <good-revision>      (here: 867d2fb)
"""
import io, pathlib, struct, subprocess, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = pathlib.Path(__file__).resolve().parent.parent
REL = "mod/asturias_universalis/map"; MAP = ROOT / REL
Image.MAX_IMAGE_PIXELS = None
FEATHER = 24                                                     # pixels, about 1.5 km

def old(name): return subprocess.check_output(["git", "-C", str(ROOT), "show", f"{sys.argv[1]}:{REL}/{name}"])
def parse(b):
    off = struct.unpack_from("<I", b, 10)[0]; w, h = struct.unpack_from("<ii", b, 18)
    n = struct.unpack_from("<H", b, 28)[0] // 8
    a = np.frombuffer(b, np.uint8, offset=off, count=(w * n + 3) // 4 * 4 * h).reshape(h, -1)[::-1, :w * n]
    return (a if n == 1 else a.reshape(h, w, n)).copy(), b[:off]
def write_bmp(p, a, head):
    p.write_bytes(head + np.pad(a.reshape(a.shape[0], -1)[::-1], ((0, 0), (0, -(a.size // a.shape[0]) % 4))).tobytes())

prov = parse((MAP / "provinces.bmp").read_bytes())[0]; H, W = prov.shape[:2]
outer = np.zeros((H, W), bool)
for i in (84, 85, 86):
    outer |= (prov == (((i * 193) % 256), ((i * 131) % 256), ((i * 67) % 256))).all(-1)
assert outer.any()
sea = np.zeros((H, W), bool)
for i in [79, 80, 81, 82, 83] + list(range(89, 98)):
    sea |= (prov == (((i * 193) % 256), ((i * 131) % 256), ((i * 67) % 256))).all(-1)
# blend only along the border with Asturian land, not along the coast
weight = (np.clip(ndi.distance_transform_edt(outer | sea) / FEATHER, 0, 1) * outer).astype(np.float32)

hm, hhead = parse((MAP / "heightmap.bmp").read_bytes())
before = parse(old("heightmap.bmp"))[0]
hm = np.rint(hm * (1 - weight) + before * weight).astype(np.uint8)
write_bmp(MAP / "heightmap.bmp", hm, hhead)

terrain, thead = parse((MAP / "terrain.bmp").read_bytes())
terrain[outer] = parse(old("terrain.bmp"))[0][outer]
write_bmp(MAP / "terrain.bmp", terrain, thead)

# same normal map recipe as add_mountain_wastelands.py
_, nhead = parse((MAP / "world_normal.bmp").read_bytes())
hs = ndi.gaussian_filter(hm.astype(float), 0.8)
gx = ndi.sobel(hs, axis=1) / 8; gy = ndi.sobel(hs, axis=0) / 8
nz = np.stack([-gx, gy, np.full_like(gx, 1 / 1.2)], -1); nz /= np.linalg.norm(nz, axis=-1, keepdims=True)
nz = np.array(Image.fromarray(((nz * 0.5 + 0.5) * 255).astype(np.uint8)).resize((W // 2, H // 2), Image.LANCZOS))
write_bmp(MAP / "world_normal.bmp", nz[..., ::-1], nhead)

# colormaps (DXT1): only blocks that change are re-encoded at full size; mipmaps are rebuilt
def bc1(a):
    h, w = a.shape[:2]
    a = np.pad(a, ((0, -h % 4), (0, -w % 4), (0, 0)), "edge").astype(np.int32)
    b = a.reshape(a.shape[0] // 4, 4, a.shape[1] // 4, 4, 3).swapaxes(1, 2).reshape(-1, 16, 3)
    def to565(c): return ((c[:, 0] * 31 + 127) // 255 << 11) | ((c[:, 1] * 63 + 127) // 255 << 5) | ((c[:, 2] * 31 + 127) // 255)
    def from565(v): return np.stack([(v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31], 1)
    c0, c1 = to565(b.max(1)), to565(b.min(1)); e0, e1 = from565(c0), from565(c1)
    pal = np.stack([e0, e1, (2 * e0 + e1) // 3, (e0 + 2 * e1) // 3], 1)
    idx = ((b[:, :, None] - pal[:, None]) ** 2).sum(-1).argmin(-1); idx[c0 == c1] = 0
    out = np.empty(len(b), dtype=[("c0", "<u2"), ("c1", "<u2"), ("idx", "<u4")])
    out["c0"], out["c1"], out["idx"] = c0, c1, (idx.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1)
    return out.tobytes()
size = (W // 2, H // 2)
half = np.array(Image.fromarray(weight, "F").resize(size, Image.BILINEAR))
assert size[0] % 4 == 0 and size[1] % 4 == 0
changed = (half.reshape(size[1] // 4, 4, size[0] // 4, 4) > 0).any((1, 3)).ravel()
for p in sorted((MAP / "terrain").glob("colormap_*.dds")):
    if p.name == "colormap_water.dds": continue
    raw = p.read_bytes(); head = bytearray(raw[:128])
    now = np.array(Image.open(io.BytesIO(raw)).convert("RGB")).astype(np.float32)
    was = np.array(Image.open(io.BytesIO(old("terrain/" + p.name))).convert("RGB")).astype(np.float32)
    mix = np.rint(now * (1 - half[..., None]) + was * half[..., None]).astype(np.uint8)
    n = changed.size
    blocks = np.frombuffer(raw, "<u8", n, 128).copy()
    blocks[changed] = np.frombuffer(bc1(mix), "<u8")[changed]
    im = Image.fromarray(mix, "RGB"); levels = [blocks.tobytes()]
    while max(im.size) > 1:
        im = im.resize((max(im.width // 2, 1), max(im.height // 2, 1)), Image.BOX); levels.append(bc1(np.array(im)))
    struct.pack_into("<I", head, 28, len(levels))
    p.write_bytes(bytes(head) + b"".join(levels))
print("restored", f"{outer.mean():.1%}", "of the map")

#!/usr/bin/env python3
"""One-off: enlarge the 2560x1280 concejo map to 5632x2048 (x1.6, centred), keeping the shape of every border.

Usage: python3 -I tools/resize_map.py, then build_surroundings.py and build_text_files.py.
Only the concejos matter here: build_surroundings.py rebuilds everything around them on the wider canvas.
"""
import pathlib
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

MAP = pathlib.Path(__file__).resolve().parent.parent / "mod/asturias_universalis/map"
W, H, PAD = 5632, 2048, 768                       # 2560x1280 -> 4096x2048, then 768 px of new ground on each side
Image.MAX_IMAGE_PIXELS = None
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
src = np.array(Image.open(MAP / "provinces.bmp").convert("RGB"))
if src.shape[:2] != (1280, 2560): raise SystemExit("already resized")
ids = np.zeros((1280, 2560), np.int32)
for i in list(range(1, 79)) + [87]: ids[(src == rgb(i)).all(-1)] = 12 if i == 87 else i   # Covadonga is re-cut later
def up(a, order): return ndi.zoom(a, 1.6, order=order, mode="nearest", grid_mode=True)
best = up((ids == 0).astype(np.float32), 1); out = np.zeros((2048, 4096), np.int32)
for i in range(1, 79):
    s = up((ids == i).astype(np.float32), 1); m = s > best; out[m] = i; best[m] = s[m]
def canvas(a, fill):
    c = np.full((H, W), fill, a.dtype); c[:, PAD:PAD + a.shape[1]] = a; return c
full = canvas(out, 0)
lut = np.array([(0, 0, 0)] + [rgb(i) for i in range(1, 79)], np.uint8)
Image.fromarray(lut[full]).save(MAP / "provinces.bmp")
hm = np.array(Image.open(MAP / "heightmap.bmp").convert("L"))
Image.fromarray(np.pad(up(hm, 1), ((0, 0), (PAD, PAD)), mode="edge"), "L").save(MAP / "heightmap.bmp")
t = Image.open(MAP / "terrain.bmp"); pal = t.getpalette()
big = Image.fromarray(canvas(up(np.array(t), 0), 0), "P"); big.putpalette(pal); big.save(MAP / "terrain.bmp")
print("resized to", W, H)

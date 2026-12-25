#!/usr/bin/env python3
"""Draw the Nalon into map/rivers.bmp: 1 px wide, 4-connected, one source, ending at the coast.

The course is approximate (hand-picked waypoints), not surveyed data.
Palette indices: 0 source (green), 3 and 4 widths (blues), 254 sea, 255 land.
"""
import pathlib
import numpy as np
from PIL import Image
from pyproj import Transformer

PATH = pathlib.Path(__file__).resolve().parent.parent / "mod/asturias_universalis/map/rivers.bmp"
X0, Y1, RES = 628478.0, 4867994.5, 100
POINTS = [(-5.23, 43.11), (-5.40, 43.19), (-5.56, 43.25), (-5.69, 43.30), (-5.84, 43.31),   # lon, lat
          (-5.97, 43.34), (-6.05, 43.39), (-6.11, 43.49), (-6.08, 43.56), (-6.08, 43.62)]

img = Image.open(PATH); pal = img.getpalette(); r = np.array(img)
r[r < 254] = 255
tf = Transformer.from_crs(4258, 25829, always_xy=True)
pts = [(int((Y1 - y) // RES), int((x - X0) // RES)) for x, y in (tf.transform(*p) for p in POINTS)]
path = [pts[0]]
for (y1, x1) in pts[1:]:
    y0, x0 = path[-1]; dy, dx = abs(y1 - y0), abs(x1 - x0); iy = ix = 0
    while (iy, ix) != (dy, dx):                       # one orthogonal step at a time along the straight line
        if iy == dy or (ix < dx and (ix + 0.5) * dy < (iy + 0.5) * dx): ix += 1
        else: iy += 1
        path.append((y0 + iy * np.sign(y1 - y0), x0 + ix * np.sign(x1 - x0)))
# stop on the last land pixel before the sea
end = next(n for n, p in enumerate(path) if r[p] == 254)
path = path[:end]
for n, p in enumerate(path): r[p] = 0 if n == 0 else 3 if n < len(path) // 2 else 4
# validate: every pixel touches only its neighbours in the path (no branches, loops or 2x2 blocks)
cells = set(path)
for n, (y, x) in enumerate(path):
    touching = sum(c in cells for c in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)))
    assert touching == (1 if n in (0, len(path) - 1) else 2), (n, y, x)
out = Image.fromarray(r, "P"); out.putpalette(pal); out.save(PATH)
print("river:", len(path), "px, source", path[0], "mouth", path[-1])

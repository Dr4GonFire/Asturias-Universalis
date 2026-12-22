#!/usr/bin/env python3
"""Cut province 92 (Covadonga, Papal State) out of Cangas de Onis (province 12) in provinces.bmp.
Run after tools/build_map_core.py (which only knows the 78 concejos + sea + wasteland). Idempotent.
Position: Santuario de Nuestra Senora de Covadonga, 43.3086 N 5.0556 W -> pixel (1911, 672) on the 2560x1280 canvas
(georeference recovered by matching the INE concejo capitals to the province polygons; approximate, 100 m per pixel).
Usage: python3 -I tools/add_covadonga.py
"""
import pathlib, re
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
ROOT = pathlib.Path(__file__).resolve().parent.parent
MAP = ROOT / "mod/asturias_universalis/map"
CX, CY, R, NEW, PARENT = 1911, 672, 11, 92, 12
def rgb(i): return ((i * 67) % 256, (i * 131) % 256, (i * 193) % 256)
im = np.array(Image.open(MAP / "provinces.bmp").convert("RGB"))
H, W, _ = im.shape
new_c = np.array(rgb(NEW), np.uint8)
if (im == new_c).all(-1).any():
    print("province 92 already present"); raise SystemExit
parent = (im == np.array(rgb(PARENT), np.uint8)).all(-1)
yy, xx = np.mgrid[0:H, 0:W]
disc = (xx - CX) ** 2 + (yy - CY) ** 2 <= R * R
cut = disc & parent
# keep it an enclave of Cangas de Onis: drop pixels touching any other province
other = ~parent
touch = ndi.binary_dilation(other, iterations=2)
cut &= ~touch
lb, n = ndi.label(cut); assert n >= 1
cut = lb == (np.argmax(ndi.sum(cut, lb, range(1, n + 1))) + 1)
im[cut] = new_c
Image.fromarray(im).save(MAP / "provinces.bmp")
print("Covadonga pixels:", int(cut.sum()), "(~%.2f km2)" % (cut.sum() / 100))
c = rgb(NEW)
p = MAP / "definition.csv"; t = p.read_text(encoding="latin-1")
if not re.search(r"^92;", t, re.M): p.write_text(t.rstrip("\n") + f"\n{NEW};{c[0]};{c[1]};{c[2]};Covadonga;x\n", encoding="latin-1")
p = MAP / "default.map"; t = p.read_text(encoding="latin-1")
p.write_text(re.sub(r"max_provinces\s*=\s*\d+", "max_provinces = 93", t), encoding="latin-1")

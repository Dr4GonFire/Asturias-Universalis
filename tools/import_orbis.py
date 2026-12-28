#!/usr/bin/env python3
"""Merge the Orbis Terranum graphics mod into ours and fit its textures to the Asturias map.

Usage: python3 -I tools/import_orbis.py path/to/unpacked/Orbis_Terranum

- copies its shaders, models, interface art and terrain textures (not the macfix copies)
- atlas0/atlas_normal0: filters out the printed dot grid (it shows as a checkered pattern) and
  scales to the 2048 px its shader assumes
- colormap_*.dds and minimap.dds: repainted from our own geography (the originals are a picture of Earth)
Re-run it after the coastline changes.
"""
import pathlib, runpy, shutil, struct, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"; MAP = MOD / "map"; TER = MAP / "terrain"
SRC = pathlib.Path(sys.argv[1]).resolve()
rng = np.random.default_rng(17)

for f in sorted(SRC.rglob("*")):
    rel = f.relative_to(SRC)
    if f.is_file() and "macfix" not in rel.parts and not f.name.startswith(("colormap_", "atlas")) and f.name != "minimap.dds":
        (MOD / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, MOD / rel)

# ---- DDS writers
def bc(rgba, alpha):
    """BC1 blocks, or BC3 with alpha (bounding-box endpoints)."""
    h, w = rgba.shape[:2]
    a = np.pad(rgba, ((0, -h % 4), (0, -w % 4), (0, 0)), "edge").astype(np.int32)
    b = a.reshape(a.shape[0] // 4, 4, a.shape[1] // 4, 4, 4).swapaxes(1, 2).reshape(-1, 16, 4)
    c = b[:, :, :3]
    def to565(v): return ((v[:, 0] * 31 + 127) // 255 << 11) | ((v[:, 1] * 63 + 127) // 255 << 5) | ((v[:, 2] * 31 + 127) // 255)
    def from565(v): return np.stack([(v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31], 1)
    c0, c1 = to565(c.max(1)), to565(c.min(1)); e0, e1 = from565(c0), from565(c1)
    pal = np.stack([e0, e1, (2 * e0 + e1) // 3, (e0 + 2 * e1) // 3], 1)
    ci = ((c[:, :, None] - pal[:, None]) ** 2).sum(-1).argmin(-1); ci[c0 == c1] = 0
    out = np.empty(len(b), dtype=([("alpha", "<u8")] if alpha else []) + [("c0", "<u2"), ("c1", "<u2"), ("idx", "<u4")])
    out["c0"], out["c1"] = c0, c1
    out["idx"] = (ci.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1)
    if alpha:
        al = b[:, :, 3]; a0, a1 = al.max(1), al.min(1)
        apal = np.stack([a0, a1] + [((7 - k) * a0 + k * a1) // 7 for k in range(1, 7)], 1)
        ai = np.abs(al[:, :, None] - apal[:, None]).argmin(-1); ai[a0 == a1] = 0
        abits = (ai.astype(np.uint64) << (3 * np.arange(16, dtype=np.uint64))).sum(1)
        out["alpha"] = a0.astype(np.uint64) | (a1.astype(np.uint64) << np.uint64(8)) | (abits << np.uint64(16))
    return out.tobytes()

def dds(path, rgba, alpha):
    im = Image.fromarray(rgba, "RGBA"); w, h = im.size; levels = []
    while True:
        levels.append(bc(np.asarray(im), alpha))
        if max(im.size) == 1: break
        im = Image.merge("RGBA", [c.resize((max(im.width // 2, 1), max(im.height // 2, 1)), Image.BOX) for c in im.split()])
    hdr = b"DDS " + struct.pack("<7I", 124, 0xA1007, h, w, len(levels[0]), 0, len(levels)) + b"\0" * 44 \
          + struct.pack("<2I4s5I", 32, 0x4, b"DXT5" if alpha else b"DXT1", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x401008, 0, 0, 0, 0)
    path.write_bytes(hdr + b"".join(levels))

# ---- terrain atlas: find the dot lattice in the plain cell (row 2, column 0) and notch it out of every tile
def lattice(a):
    """(fy, fx) spectral peaks, in cycles per source pixel, of the dot grid."""
    q = a.shape[0] // 4
    c = a[2 * q + 100:2 * q + 612, 100:612, :3].mean(-1)
    F = np.abs(np.fft.fft2((c - c.mean()) * np.outer(np.hanning(512), np.hanning(512))))
    f = np.fft.fftfreq(512); radius = np.hypot(f[:, None], f[None])
    peaks = (F == ndi.maximum_filter(F, 5, mode="wrap")) & (radius > 0.06) & (F > 12 * np.median(F))
    return [(f[y], f[x]) for y, x in np.argwhere(peaks)]

def declattice(a, peaks):
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.fftfreq(a.shape[1])[None]
    keep = np.ones(a.shape)
    for y0, x0 in peaks:
        keep *= 1 - np.exp(-((fy - y0) ** 2 + (fx - x0) ** 2) / (2 * 0.005 ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * keep))

for name in ("atlas0", "atlas_normal0"):
    a = np.asarray(Image.open(SRC / f"map/terrain/{name}.dds").convert("RGBA")).astype(float)
    edge = [round(i * a.shape[0] / 4) for i in range(5)]
    out = np.zeros((2048, 2048, 4), np.uint8)
    peaks = lattice(a); print(name, len(peaks), "lattice peaks")
    for j in range(4):
        for i in range(4):
            t = a[edge[j]:edge[j + 1], edge[i]:edge[i + 1]].copy()
            for c in range(3): t[..., c] = declattice(t[..., c], peaks)
            pad = 24
            big = Image.fromarray(np.pad(t, ((pad, pad), (pad, pad), (0, 0)), "wrap").clip(0, 255).astype(np.uint8), "RGBA")
            k = 512 / t.shape[0]; side = round(big.width * k); off = round(pad * k)
            small = [ch.resize((side, side), Image.LANCZOS) for ch in big.split()]   # per channel: alpha is data
            out[j * 512:(j + 1) * 512, i * 512:(i + 1) * 512] = np.asarray(Image.merge("RGBA", small))[off:off + 512, off:off + 512]
    dds(TER / f"{name}.dds", out, True)

# ---- colormaps: Orbis Terranum's parchment tones on our coastline
H, W = 1024, 2816
terr = np.array(Image.open(MAP / "terrain.bmp"))
sea = np.array(Image.fromarray((terr == 15).astype(np.uint8) * 255).resize((W, H), Image.BILINEAR)) / 255.0

def paper(name):
    """(land tone, sea tone) sampled from one of the source colormaps."""
    a = np.asarray(Image.open(SRC / f"map/terrain/{name}.dds").convert("RGB").resize((W, H), Image.LANCZOS)).astype(float)
    def box(x, y): return a[int(y * H):int(y * H) + 64, int(x * W):int(x * W) + 64].reshape(-1, 3)
    return np.median(box(0.66, 0.22), 0), np.median(box(0.40, 0.45), 0)   # central Asia, mid Atlantic

grain = ndi.gaussian_filter(rng.standard_normal((H, W)), 0.7)
grain *= 3 / grain.std()
mottle = ndi.zoom(ndi.gaussian_filter(rng.standard_normal((H // 8, W // 8)), 4), 8, order=1)
mottle *= 4 / mottle.std()
hm = ndi.gaussian_filter(np.array(Image.open(MAP / "heightmap.bmp").resize((W, H), Image.BILINEAR)).astype(float), 1.5)
shade = np.clip((ndi.sobel(hm, 1) + ndi.sobel(hm, 0)) * 0.25, -9, 9) * (1 - sea)
coast = ndi.binary_dilation(sea > 0.5) & (sea <= 0.5)
ink = np.clip(ndi.gaussian_filter(coast.astype(float), 0.8) * 2.2, 0, 1)

for season in ("spring", "summer", "autumn", "winter", "water"):
    land, water = paper(f"colormap_{season}")
    base = land * (1 - sea[..., None]) + water * sea[..., None] + (grain + mottle)[..., None]
    if season == "water":
        base += (np.array((150, 126, 88)) - base) * (ink * 0.75)[..., None]
    else:
        base += shade[..., None]
    rgba = np.dstack([base.clip(0, 255), np.full((H, W), 255)]).astype(np.uint8)
    dds(TER / f"colormap_{season}.dds", rgba, False)
    if season == "summer": summer = rgba

# ---- minimap: same size and framing as the original
w, h = Image.open(SRC / "gfx/interface/minimap.dds").size
s = np.array(Image.fromarray((sea * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS))[..., None] / 255.0
mm = np.array((106, 88, 48)) * (1 - s) + np.array((168, 148, 102)) * s
dds(MOD / "gfx/interface/minimap.dds", np.dstack([mm, np.full((h, w), 255)]).clip(0, 255).astype(np.uint8), True)
print("Orbis Terranum merged")

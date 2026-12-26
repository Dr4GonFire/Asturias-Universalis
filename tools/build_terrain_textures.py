#!/usr/bin/env python3
"""Generate the mod's own terrain textures (procedural, no vanilla or third-party pixels).

Writes map/terrain/{atlas0,atlas_normal0,reflection}.dds (DXT5 with mipmaps) and waternormal.bmp.
The atlas is a 4x4 grid of 512 px tiles in the base game's cell order; every tile wraps seamlessly.
"""
import pathlib, struct
import numpy as np
from PIL import Image

OUT = pathlib.Path(__file__).resolve().parent.parent / "mod/asturias_universalis/map/terrain"
T = 512
rng = np.random.default_rng(17)

def noise(size, beta):
    """Seamless 1/f^beta noise, mean 0, standard deviation 1."""
    f = np.hypot(np.fft.fftfreq(size)[:, None], np.fft.fftfreq(size)[None]); f[0, 0] = 1
    a = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) / f ** beta))
    return (a - a.mean()) / a.std()

def mix(a, b, m): return a * (1 - m[..., None]) + b * m[..., None]
def step(a, edge, soft=0.3): return np.clip((a - edge) / soft + 0.5, 0, 1)
def flat(c): return np.ones((T, T, 3)) * c

def normals(height, strength):
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return (n * 127 + 128).clip(0, 255)

# cell: (base colour, patch colour, patch cover 0..1, stone colour, stone cover, relief, alpha mean)
CELLS = {
    0: ((92, 112, 52), (112, 128, 62), 0.5, (128, 124, 100), 0.03, 1.0, 56),     # grass
    1: ((108, 104, 90), (88, 108, 52), 0.4, (136, 130, 116), 0.30, 2.5, 119),    # grass and rock (hills)
    2: ((110, 104, 92), (96, 90, 80), 0.4, (140, 134, 122), 0.35, 3.0, 119),     # broken rock
    3: ((130, 123, 110), (138, 130, 114), 0.5, (116, 108, 96), 0.02, 0.6, 5),    # bare earth
    4: ((114, 118, 70), (132, 122, 90), 0.5, (140, 132, 112), 0.04, 1.0, 63),    # dry grass
    5: ((50, 54, 58), (60, 62, 64), 0.5, (70, 72, 74), 0.05, 0.3, 254),          # sea floor
    6: ((104, 98, 88), (84, 80, 74), 0.5, (138, 130, 118), 0.40, 4.0, 255),      # mountain rock
    7: ((128, 122, 108), (116, 108, 94), 0.4, (154, 148, 134), 0.20, 2.0, 63),   # gravel
    8: ((94, 106, 60), (108, 112, 68), 0.5, (148, 144, 128), 0.10, 1.8, 63),     # stony grass
    9: ((52, 72, 80), (104, 120, 56), 0.6, (60, 80, 70), 0.02, 0.8, 99),         # marsh
    12: ((74, 86, 48), (96, 104, 64), 0.5, (138, 134, 122), 0.08, 2.0, 99),      # heath
}
atlas = np.zeros((4 * T, 4 * T, 4)); atlas[:] = (129, 129, 129, 56)
normal = np.zeros((4 * T, 4 * T, 4)); normal[:] = (128, 128, 255, 255)
for cell, (base, patch, cover, stone, stones, relief, alpha) in CELLS.items():
    big, mid, fine = noise(T, 1.6), noise(T, 1.1), noise(T, 0.4)
    m = step(big + 0.5 * mid, np.quantile(big + 0.5 * mid, 1 - cover), 0.8)
    rocks = noise(T, 1.4) + 0.4 * mid
    s = step(rocks, np.quantile(rocks, 1 - stones), 0.25)
    rgb = mix(mix(flat(base), flat(patch), m), flat(stone), s) + (fine * 8 + mid * 4)[..., None]
    height = mid * 0.5 + fine * 0.25 + s * 2
    y, x = cell // 4 * T, cell % 4 * T
    atlas[y:y + T, x:x + T, :3] = rgb.clip(0, 255)
    atlas[y:y + T, x:x + T, 3] = (alpha + noise(T, 1.0) * min(alpha, 255 - alpha, 60)).clip(0, 255)
    normal[y:y + T, x:x + T, :3] = normals(height, relief * 0.25)

def bc3(rgba):
    """BC3/DXT5 blocks (bounding-box endpoints)."""
    h, w = rgba.shape[:2]
    a = np.pad(rgba, ((0, -h % 4), (0, -w % 4), (0, 0)), "edge").astype(np.int64)
    b = a.reshape(a.shape[0] // 4, 4, a.shape[1] // 4, 4, 4).swapaxes(1, 2).reshape(-1, 16, 4)
    al, c = b[:, :, 3], b[:, :, :3]
    a0, a1 = al.max(1), al.min(1)
    apal = np.stack([a0, a1] + [((7 - k) * a0 + k * a1) // 7 for k in range(1, 7)], 1)
    ai = np.abs(al[:, :, None] - apal[:, None]).argmin(-1); ai[a0 == a1] = 0
    abits = (ai.astype(np.uint64) << (3 * np.arange(16, dtype=np.uint64))).sum(1)
    def to565(v): return ((v[:, 0] * 31 + 127) // 255 << 11) | ((v[:, 1] * 63 + 127) // 255 << 5) | ((v[:, 2] * 31 + 127) // 255)
    def from565(v): return np.stack([(v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31], 1)
    c0, c1 = to565(c.max(1)), to565(c.min(1)); e0, e1 = from565(c0), from565(c1)
    pal = np.stack([e0, e1, (2 * e0 + e1) // 3, (e0 + 2 * e1) // 3], 1)
    ci = ((c[:, :, None] - pal[:, None]) ** 2).sum(-1).argmin(-1); ci[c0 == c1] = 0
    out = np.empty(len(b), dtype=[("alpha", "<u8"), ("c0", "<u2"), ("c1", "<u2"), ("idx", "<u4")])
    out["alpha"] = a0.astype(np.uint64) | (a1.astype(np.uint64) << np.uint64(8)) | (abits << np.uint64(16))
    out["c0"], out["c1"] = c0, c1
    out["idx"] = (ci.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1)
    return out.tobytes()

def dds(path, rgba):
    im = np.rint(rgba).astype(np.float64); h, w = im.shape[:2]; levels = []
    while True:
        levels.append(bc3(np.rint(im).astype(np.uint8)))
        if max(im.shape[:2]) == 1: break
        ih, iw = max(1, im.shape[0] // 2), max(1, im.shape[1] // 2)
        fy, fx = im.shape[0] // ih, im.shape[1] // iw
        im = im[:ih * fy, :iw * fx].reshape(ih, fy, iw, fx, 4).mean((1, 3))
    hdr = b"DDS " + struct.pack("<7I", 124, 0xA1007, h, w, len(levels[0]), 0, len(levels)) + b"\0" * 44 \
          + struct.pack("<2I4s5I", 32, 0x4, b"DXT5", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x401008, 0, 0, 0, 0)
    path.write_bytes(hdr + b"".join(levels))

OUT.mkdir(parents=True, exist_ok=True)
dds(OUT / "atlas0.dds", atlas)
dds(OUT / "atlas_normal0.dds", normal)

# reflection: soft Cantabrian sky, pale at the horizon, with cloud
n = 1024
g = np.linspace(0, 1, n)[:, None] * np.ones((1, n))
sky = mix(np.ones((n, n, 3)) * (96, 130, 170), np.ones((n, n, 3)) * (168, 184, 196), g)
sky = mix(sky, np.ones((n, n, 3)) * (206, 210, 214), step(noise(n, 1.8), 0.4, 1.6))
dds(OUT / "reflection.dds", np.dstack([sky, np.full((n, n), 255)]))

# water normal map: seamless ripples
ripples = noise(T, 1.8) + 0.25 * noise(T, 1.0)
Image.fromarray(np.rint(normals(ripples, 1.2)).astype(np.uint8), "RGB").save(OUT / "waternormal.bmp")
print("terrain textures written")

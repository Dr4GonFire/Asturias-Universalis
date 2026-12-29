#!/usr/bin/env python3
"""Builds the Covadonga monument assets from the reference photo (tools/templates/covadonga.jpg):
   the 300x150 monument image, a low-poly 3D model (.mesh) and its textures."""
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"
NAME = "basilica_de_santa_maria_la_real_de_covadonga"
photo = Image.open(ROOT / "tools/templates/covadonga.jpg").convert("RGB")
if photo.size != (1659, 2212):   # the crop coordinates below assume this size
    photo = photo.resize((1659, 2212), Image.LANCZOS)

# ---- monument image: whole building in the middle, blurred surroundings at the sides
def monument_image():
    bg = photo.crop((0, 560, 1659, 1390)).resize((300, 150), Image.LANCZOS).filter(ImageFilter.GaussianBlur(3))
    fg = photo.crop((0, 0, 1659, 2000))
    fg = fg.resize((round(fg.width * 150 / fg.height), 150), Image.LANCZOS)
    bg.paste(fg, ((300 - fg.width) // 2, 0))
    out = MOD / "gfx/interface/great_projects"
    out.mkdir(parents=True, exist_ok=True)
    bg.convert("RGBA").save(out / f"great_project_{NAME}.dds")

# ---- texture atlas (512x512); regions are (x0, y0, x1, y1)
REG = {"tower_l": (0, 0, 128, 384), "tower_r": (128, 0, 256, 384), "centre": (256, 0, 384, 288), "gable": (256, 288, 384, 384),
       "side": (384, 0, 512, 192), "stone": (384, 192, 512, 384), "roof": (0, 384, 128, 512),
       "slate": (128, 384, 256, 512), "belfry": (256, 384, 384, 512), "dark": (384, 384, 512, 512)}

def atlas():
    tex = Image.new("RGB", (512, 512))
    def quad(reg, ul, ll, lr, ur):
        x0, y0, x1, y1 = REG[reg]
        tex.paste(photo.transform((x1 - x0, y1 - y0), Image.QUAD, (*ul, *ll, *lr, *ur), Image.BICUBIC), (x0, y0))
    quad("tower_l", (275, 1095), (213, 1900), (500, 1905), (525, 1075))
    quad("tower_r", (810, 980), (815, 1905), (1165, 1905), (1175, 1020))
    quad("centre", (508, 1100), (495, 1905), (815, 1905), (815, 1100))
    quad("gable", (522, 905), (522, 1062), (815, 1062), (815, 905))
    quad("side", (1230, 1475), (1232, 1855), (1610, 1845), (1600, 1570))
    quad("belfry", (812, 725), (822, 960), (1160, 970), (1150, 745))
    quad("stone", (880, 1220), (880, 1420), (1020, 1420), (1020, 1220))
    d = ImageDraw.Draw(tex)
    for reg, base, line, step in (("roof", (196, 92, 52), (160, 68, 40), 10), ("slate", (112, 108, 106), (78, 76, 78), 12)):
        x0, y0, x1, y1 = REG[reg]
        d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=base)
        for y in range(y0, y1, step):
            d.line((x0, y, x1 - 1, y), fill=line, width=2)
            for x in range(x0 + (step // 2 if (y // step) % 2 else 0), x1, step):
                d.line((x, y, x, min(y + step, y1 - 1)), fill=line)
    d.rectangle((384, 384, 511, 511), fill=(52, 44, 40))
    return tex

# ---- geometry. Y is up, the facade faces -Z (south, towards the camera). One unit = one map pixel.
P, N, T, U, TRI = [], [], [], [], []

def face(pts, uvs, reg):
    """Flat triangle or quad; cross(p1-p0, p2-p0) must point outwards (in the game's left-handed space).
    uvs are 0..1 inside the region, written as if right-handed, hence the flip of u."""
    pts = [np.array(p, float) for p in pts]
    n = np.cross(pts[1] - pts[0], pts[2] - pts[0]); n /= np.linalg.norm(n)
    t = np.cross((0, 1, 0), n) if abs(n[1]) < 0.99 else np.array((1.0, 0, 0))
    t /= np.linalg.norm(t)
    x0, y0, x1, y1 = REG[reg]
    base = len(P)
    for p, (u, v) in zip(pts, uvs):
        P.append(p); N.append(n); T.append((*t, 1.0))
        U.append(((x0 + 1 + (1 - u) * (x1 - x0 - 2)) / 512, (y0 + 1 + v * (y1 - y0 - 2)) / 512))
    for i in range(1, len(pts) - 1):
        TRI.append((base, base + i, base + i + 1))

Q = [(0, 1), (1, 1), (1, 0), (0, 0)]   # bottom-left, bottom-right, top-right, top-left

def box(x0, x1, y0, y1, z0, z1, front="stone", side="stone", back=None, top="stone"):
    face([(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], Q, front)
    face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], Q, back or side)
    face([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], Q, side)
    face([(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], Q, side)
    face([(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], Q, top)

def pyramid(cx, cz, r, y0, y1, reg="slate"):
    c = [(cx - r, y0, cz - r), (cx + r, y0, cz - r), (cx + r, y0, cz + r), (cx - r, y0, cz + r)]
    for i in range(4):
        face([c[(i + 1) % 4], c[i], (cx, y1, cz)], [(0, 1), (1, 1), (0.5, 0)], reg)

def gabled(x0, x1, z0, z1, eave, ridge, along_z, front="stone", back="stone"):
    """Pitched roof with its two gable ends."""
    if along_z:
        mx = (x0 + x1) / 2
        face([(x0, eave, z0), (x0, eave, z1), (mx, ridge, z1), (mx, ridge, z0)], Q, "roof")
        face([(x1, eave, z1), (x1, eave, z0), (mx, ridge, z0), (mx, ridge, z1)], Q, "roof")
        face([(x1, eave, z0), (x0, eave, z0), (mx, ridge, z0)], [(0, 1), (1, 1), (0.5, 0)], front)
        face([(x0, eave, z1), (x1, eave, z1), (mx, ridge, z1)], [(0, 1), (1, 1), (0.5, 0)], back)
    else:
        mz = (z0 + z1) / 2
        face([(x1, eave, z0), (x0, eave, z0), (x0, ridge, mz), (x1, ridge, mz)], Q, "roof")
        face([(x0, eave, z1), (x1, eave, z1), (x1, ridge, mz), (x0, ridge, mz)], Q, "roof")
        face([(x0, eave, z0), (x0, eave, z1), (x0, ridge, mz)], [(0, 1), (1, 1), (0.5, 0)], "stone")
        face([(x1, eave, z1), (x1, eave, z0), (x1, ridge, mz)], [(0, 1), (1, 1), (0.5, 0)], "stone")

def build():
    box(-2.0, 2.0, -1.5, 0.25, -2.6, 3.0)                       # terrace, sunk into the slope
    # looking north +X is the viewer's right, where the taller tower stands
    for cx, reg, h in ((-1.15, "tower_l", 3.5), (1.15, "tower_r", 3.8)):
        box(cx - 0.6, cx + 0.6, 0.25, h, -2.4, -1.2, front=reg, side=reg)
        box(cx - 0.5, cx + 0.5, h, h + 1.0, -2.3, -1.3, front="belfry", side="belfry")
        pyramid(cx, -1.8, 0.45, h + 1.0, h + 3.2)
        for dx in (-0.42, 0.42):
            for dz in (-0.42, 0.42):
                pyramid(cx + dx, -1.8 + dz, 0.11, h + 1.0, h + 1.75)
        box(cx - 0.03, cx + 0.03, h + 3.15, h + 3.55, -1.83, -1.77, "slate", "slate")   # cross
        box(cx - 0.14, cx + 0.14, h + 3.35, h + 3.41, -1.83, -1.77, "slate", "slate")
    box(-0.55, 0.55, 0.25, 2.8, -2.2, -1.3, front="centre")
    gabled(-0.55, 0.55, -2.2, -1.3, 2.8, 3.55, True, front="gable")
    box(-1.3, 1.3, 0.25, 1.7, -1.2, 2.2, side="side")           # aisles
    box(-0.75, 0.75, 1.7, 2.45, -1.3, 2.2, side="side")         # nave
    gabled(-0.75, 0.75, -1.3, 2.2, 2.45, 3.05, True)
    box(-1.75, 1.75, 0.25, 2.2, 0.8, 1.8, front="side", side="side", back="side")        # transept
    gabled(-1.75, 1.75, 0.8, 1.8, 2.2, 2.85, False)
    box(-0.55, 0.55, 0.25, 1.6, 2.2, 2.8, side="side")          # apse
    pyramid(0, 2.5, 0.55, 1.6, 2.15, "roof")

# ---- Clausewitz binary mesh (layout as written by ross-g/io_pdx_mesh)
def prop(name, values):
    out = b"!" + struct.pack("b", len(name)) + name.encode()
    if isinstance(values, str):
        s = values.encode() + b"\0"
        return out + b"s" + struct.pack("<ii", 1, len(s)) + s
    kind = "i" if isinstance(values[0], int) else "f"
    return out + kind.encode() + struct.pack(f"<i{len(values)}{kind}", len(values), *values)

def obj(depth, name):
    return b"[" * depth + name.encode() + b"\0"

def write_mesh(path):
    pts = np.array(P)
    lo, hi = pts.min(0), pts.max(0)
    flat = lambda a: [float(v) for row in a for v in row]
    data = b"@@b@" + prop("pdxasset", [1, 0]) + obj(1, "object") + obj(2, "covadongaShape") + obj(3, "mesh")
    data += prop("p", flat(P)) + prop("n", flat(N)) + prop("ta", flat(T)) + prop("u0", flat(U))
    # index order as used by the engine: the cross product of each triangle points outwards
    data += prop("tri", [int(i) for t in TRI for i in t])
    data += obj(4, "aabb") + prop("min", [float(v) for v in lo]) + prop("max", [float(v) for v in hi])
    data += obj(4, "material") + prop("shader", "PdxMeshStandard") + prop("diff", "covadonga_diffuse.dds")
    data += prop("n", "covadonga_normal.dds") + prop("spec", "covadonga_spec.dds")
    data += obj(1, "locator")
    path.write_bytes(data)

if __name__ == "__main__":
    monument_image()
    out = MOD / "gfx/models/covadonga"
    out.mkdir(parents=True, exist_ok=True)
    atlas().convert("RGBA").save(out / "covadonga_diffuse.dds")
    Image.new("RGBA", (16, 16), (128, 128, 255, 128)).save(out / "covadonga_normal.dds")
    Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(out / "covadonga_spec.dds")
    build()
    write_mesh(out / "covadonga.mesh")
    print(len(P), "vertices", len(TRI), "triangles", np.array(P).min(0), np.array(P).max(0))

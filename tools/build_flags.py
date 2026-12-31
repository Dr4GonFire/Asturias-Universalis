#!/usr/bin/env python3
"""Placeholder flags, one per concejo: original geometric designs in the country colour, NOT the real coats of arms.

128x128 24-bit TGA in gfx/flags/<TAG>.tga. Replace any file by hand with proper artwork of the same format.
"""
import math, pathlib, re
from PIL import Image, ImageDraw

MOD = pathlib.Path(__file__).resolve().parent.parent / "mod/asturias_universalis"
S = 4; N = 128 * S                                   # drawn 4x larger, then reduced
LIGHT, DARK, GOLD = (240, 236, 224), (32, 36, 52), (232, 190, 60)

def lum(c): return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]

def field(d, kind, b):
    h = N // 2; t = N // 4
    if kind == 1: d.rectangle([h, 0, N, N], fill=b)                       # split left/right
    elif kind == 2: d.rectangle([0, h, N, N], fill=b)                     # split top/bottom
    elif kind == 3: d.polygon([(0, N), (N, 0), (N, N)], fill=b)           # diagonal
    elif kind == 4: d.rectangle([h, 0, N, h], fill=b); d.rectangle([0, h, h, N], fill=b)   # quarters
    elif kind == 5: d.rectangle([0, 0, t, N], fill=b); d.rectangle([N - t, 0, N, N], fill=b)   # side bands

def regular(c, r, n, start=-90):
    return [(c + r * math.cos(math.radians(start + i * 360 / n)), c + r * math.sin(math.radians(start + i * 360 / n))) for i in range(n)]

def charge(d, kind, f, e):
    c = N // 2; r = N * 0.27
    def star(n, inner):
        o, i = regular(c, r * 1.15, n), regular(c, r * inner, n, -90 + 180 / n)
        d.polygon([p for pair in zip(o, i) for p in pair], fill=f, outline=e, width=2 * S)
    def poly(pts): d.polygon([(c + x * r, c + y * r) for x, y in pts], fill=f, outline=e, width=2 * S)
    if kind == 0: d.ellipse([c - r, c - r, c + r, c + r], fill=f, outline=e, width=3 * S)
    elif kind == 1: star(5, 0.45)
    elif kind == 2: star(8, 0.55)
    elif kind == 3: poly([(-.3, -1), (.3, -1), (.3, -.3), (1, -.3), (1, .3), (.3, .3), (.3, 1), (-.3, 1), (-.3, .3), (-1, .3), (-1, -.3), (-.3, -.3)])
    elif kind == 4: poly([(0, -1.2), (.85, 0), (0, 1.2), (-.85, 0)])
    elif kind == 5: poly([(0, -1), (1.1, .8), (-1.1, .8)])
    elif kind == 6: poly([(-.8, 1), (-.8, -1), (-.48, -1), (-.48, -.65), (-.16, -.65), (-.16, -1), (.16, -1), (.16, -.65), (.48, -.65), (.48, -1), (.8, -1), (.8, 1)])   # tower
    elif kind == 7: poly([(-1.15, .75), (-.45, -.6), (-.1, 0), (.35, -.95), (1.15, .75)])              # mountains
    elif kind == 8:
        d.ellipse([c - r, c - r, c + r, c + r], fill=f, outline=e, width=3 * S)
        d.ellipse([c - r / 2, c - r / 2, c + r / 2, c + r / 2], fill=e)
    elif kind == 9: poly([(-1.1, .1), (0, -.8), (1.1, .1), (1.1, .75), (0, -.15), (-1.1, .75)])        # chevron
    elif kind == 10: star(4, 0.3)
    elif kind == 11: poly([(x, y) for x, y in ((math.cos(math.radians(a)), math.sin(math.radians(a))) for a in range(0, 360, 60))])
    elif kind == 12:
        for dy in (-.6, .1, .8):                                                                         # waves
            pts = [(c + r * (x / 20), c + r * (dy + .18 * math.sin(x / 20 * math.pi * 2.5)) - r * .1) for x in range(-24, 25)]
            d.line(pts, fill=e, width=15 * S, joint="curve"); d.line(pts, fill=f, width=10 * S, joint="curve")

tags = re.findall(r'^([A-Z]{3}) = "(countries/[^"]+)"', (MOD / "common/country_tags/00_countries.txt").read_text(encoding="latin-1"), re.M)
concejos = [(t, f) for t, f in tags if t not in ("REB", "PIR", "NAT", "PAP", "CAS", "EON")]
assert len(concejos) == 78
out = MOD / "gfx/flags"; out.mkdir(parents=True, exist_ok=True)
for n, (tag, f) in enumerate(concejos):
    a = tuple(map(int, re.search(r"^color\s*=\s*\{\s*(\d+)\s+(\d+)\s+(\d+)", (MOD / "common" / f).read_text(encoding="latin-1"), re.M).groups()))
    b = DARK if lum(a) > 110 else LIGHT
    fill = GOLD if n % 2 and abs(lum(GOLD) - lum(a)) > 40 else (LIGHT if lum(a) < 170 else DARK)
    edge = DARK if fill != DARK else LIGHT
    im = Image.new("RGB", (N, N), a); d = ImageDraw.Draw(im)
    field(d, n % 6, b); charge(d, n % 13, fill, edge)          # 6 and 13 are coprime: 78 different layout/charge pairs
    im.resize((128, 128), Image.LANCZOS).save(out / f"{tag}.tga", compression=None)
print(len(concejos), "flags")

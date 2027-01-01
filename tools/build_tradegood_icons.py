#!/usr/bin/env python3
"""Draw the Asturian trade good icons and rebuild resources.dds / resources_small.dds.

The first 32 frames (vanilla) of each strip are kept; the frames after them are redrawn in
the order the goods appear in 00_tradegoods.txt after `unknown`. Needs cairosvg and Pillow.
"""
import io, math, random, re, struct
from pathlib import Path
import cairosvg
from PIL import Image, ImageFilter

MOD = Path(__file__).resolve().parents[1] / "mod" / "asturias_universalis"
VANILLA_FRAMES = 32


def lg(i, a, b, x2=0, y2=1):
    return (f'<linearGradient id="{i}" x1="0" y1="0" x2="{x2}" y2="{y2}">'
            f'<stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>')


def dots(n, cx, cy, rx, ry, colours, r0, r1, seed):
    rnd, out = random.Random(seed), ""
    for _ in range(n):
        a, d = rnd.uniform(0, 6.283), math.sqrt(rnd.random())
        out += (f'<ellipse cx="{cx + rx * d * math.cos(a):.1f}" cy="{cy + ry * d * math.sin(a):.1f}" '
                f'rx="{rnd.uniform(r0, r1):.1f}" ry="{rnd.uniform(r0, r1):.1f}" fill="{rnd.choice(colours)}"/>')
    return out


def cheese():
    return (lg("p", "#f6efd0", "#d8c98f") + lg("r", "#3a342f", "#121010") +
            # blue cheese wedge with its dark wrapped rind
            '<path d="M5 42 L34 9 L46 16 L44 52 Z" fill="url(#p)"/>'
            '<path d="M34 9 L46 16 L60 30 L59 45 L44 52 L46 16Z" fill="url(#r)"/>'
            '<path d="M45 33 L59.6 35 L59.3 42 L44.6 44Z" fill="#a8301f"/>'
            '<ellipse cx="52" cy="38.5" rx="5" ry="3.6" fill="#e3b53a"/>'
            + dots(28, 31, 35, 11, 12, ["#4f7069", "#6d8b80", "#33504f"], .7, 2.1, 4) +
            '<path d="M5 42 L34 9" stroke="#b9a15c" stroke-width="2.2" fill="none"/>'
            '<path d="M8 51 l6-4 6 3 -2 6 -8 1Z" fill="#eee3b4"/><circle cx="13" cy="52" r="1.4" fill="#4f7069"/>'
            '<path d="M23 56 l5-3 4 3 -3 4 -5-1Z" fill="#e6d9a6"/>')


def chosco():
    def slice_(cx, cy):
        return (f'<ellipse cx="{cx}" cy="{cy}" rx="12" ry="17" fill="#8a3a1e"/>'
                f'<ellipse cx="{cx + 1}" cy="{cy}" rx="10" ry="15" fill="#f1cdb9"/>'
                + dots(11, cx + 1, cy, 7, 11, ["#c45a5c", "#b4464e", "#d4747a"], 1.8, 4, int(cx)))
    return (lg("m", "#b9602f", "#652712") +
            '<path d="M4 31 C6 17 20 12 36 17 L42 49 C24 54 6 50 4 31Z" fill="url(#m)"/>'
            '<path d="M13 16 Q20 33 14 50 M25 15 Q32 32 27 52 M5 28 Q22 34 39 29" stroke="#d9583a" stroke-width="1.4" fill="none"/>'
            '<path d="M5 30 l-3-5 M5 30 l-4 2" stroke="#d9583a" stroke-width="1.4"/>'
            + slice_(38, 34) + slice_(49, 39))


def fabes():
    rnd, beans = random.Random(7), ""

    def bean(x, y, a):
        return (f'<g transform="rotate({a} {x} {y})"><ellipse cx="{x}" cy="{y}" rx="6" ry="3.4" '
                f'fill="url(#b)" stroke="#9c8c66" stroke-width=".7"/></g>')
    top = "".join(bean(x, y, rnd.randint(-45, 45)) for x, y in
                  [(20, 17), (29, 14), (37, 17), (16, 22), (25, 21), (34, 22), (41, 23), (29, 25)])
    beans = "".join(bean(x, y, rnd.randint(-40, 40)) for x, y in
                    [(45, 43), (40, 50), (50, 49), (56, 54), (34, 56), (45, 56), (53, 43), (26, 57)])
    weave = "".join(f'<path d="M{x} 30 L{x - 2} 53" stroke="#8d6d3e" stroke-width=".8"/>' for x in range(15, 45, 4))
    weave += "".join(f'<path d="M11 {y} Q28 {y + 3} 45 {y}" stroke="#d8bd87" stroke-width=".8" fill="none"/>' for y in range(34, 52, 4))
    return (lg("s", "#c9a76b", "#8c6a3a", 1, 1) + lg("b", "#fffdf2", "#ddd0aa") +
            '<path d="M14 25 C6 38 5 52 13 55 L40 55 C50 51 47 36 42 25Z" fill="url(#s)"/>' + weave +
            '<ellipse cx="28" cy="23" rx="17" ry="8" fill="#6d5230"/>' + top +
            '<path d="M11 24 Q28 38 45 24 L45 29 Q28 43 11 29Z" fill="#c2a064"/>' + beans)


def sidra():
    # escanciador: bottle held high over the head, thin glass held low, cider falling between them
    return (lg("g", "#57c35a", "#11601f", 1, 1) + lg("c", "#ffd85a", "#d39413") +
            # legs, shirt, vest, sash
            '<path d="M29 45 L27 62 L32 62 L34 49 L37 62 L42 62 L40 45Z" fill="#23232c"/>'
            '<path d="M27 25 Q34 21 42 25 L40 45 L29 45Z" fill="#f3f0e6"/>'
            '<path d="M29 25 L33 27 L33 43 L29 43Z M40 25 L37 27 L37 43 L40 43Z" fill="#2b2b34"/>'
            '<rect x="29" y="43" width="11" height="3.5" fill="#b3271e"/>'
            # head
            '<circle cx="35" cy="19" r="5.6" fill="#e5ad80"/>'
            '<path d="M29.4 19 Q29 11.5 36 12.5 Q42 13 40.6 20 Q38 14.5 29.4 19Z" fill="#33241a"/>'
            # raised arm, lowered arm
            '<path d="M40 27 L49 20 L48 8" stroke="#f3f0e6" stroke-width="4.6" fill="none" stroke-linejoin="round"/>'
            '<path d="M29 27 L21 37 L17 45" stroke="#f3f0e6" stroke-width="4.6" fill="none" stroke-linejoin="round"/>'
            # bottle
            '<g transform="rotate(-16 40 8)"><path d="M24 7 L31 6.4 Q34 3.5 38 3.5 L55 3.5 Q58 8 55 12.5 L38 12.5 Q34 12.5 31 9.6 L24 9Z" fill="url(#g)"/>'
            '<path d="M38 5.5 L52 5.5" stroke="#c4f5b0" stroke-width="1.4"/></g>'
            '<circle cx="48" cy="8" r="3.2" fill="#e5ad80"/>'
            # the falling cider
            '<path d="M24.5 12.5 C14 16 10 30 13 46" stroke="url(#c)" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
            '<path d="M7 42 L19 42 L17 57 L9 57Z" fill="#dcecf2" fill-opacity=".75" stroke="#f4fbff" stroke-width="1"/>'
            '<path d="M8.4 50 L17.6 50 L16.8 56 L9.2 56Z" fill="url(#c)"/>'
            '<circle cx="17" cy="46" r="2.9" fill="#e5ad80"/>'
            '<circle cx="7" cy="39" r="1" fill="#ffd85a"/><circle cx="19" cy="38" r="1.1" fill="#ffd85a"/>')


def cow_head(x, y):
    return (f'<g transform="translate({x} {y})">'
            '<path d="M-7 -6 C-14 -8 -14 -14 -11 -17 C-11 -12 -8 -10 -4 -10Z M7 -6 C14 -8 14 -14 11 -17 C11 -12 8 -10 4 -10Z" fill="#e8dfc4"/>'
            '<path d="M-7 -6 L-16 -6 Q-13 1 -6 0Z M7 -6 L16 -6 Q13 1 6 0Z" fill="#8c4c1f"/>'
            '<path d="M-8 -9 Q0 -13 8 -9 L6 7 Q0 12 -6 7Z" fill="url(#h)"/>'
            '<ellipse cx="0" cy="8" rx="6" ry="4.6" fill="#e8cfae"/><ellipse cx="0" cy="8.6" rx="4.4" ry="3" fill="#3b2a24"/>'
            '<circle cx="-4.6" cy="-2" r="1.5" fill="#1c120c"/><circle cx="4.6" cy="-2" r="1.5" fill="#1c120c"/></g>')


def vaques():
    # Asturian de los valles cow, side on, head turned to the viewer
    return (lg("h", "#cd8138", "#8a4a1c") +
            '<path d="M18 38 L16 57 L21 57 L25 42Z M48 38 L51 57 L56 57 L55 36Z" fill="#7a3f18"/>'
            '<path d="M17 27 Q30 22 55 22 Q62 24 60 38 Q54 47 38 45 Q22 47 18 40Z" fill="url(#h)"/>'
            '<path d="M24 40 L24 58 L29 58 L32 43Z M42 42 L43 58 L48 58 L50 40Z" fill="url(#h)"/>'
            '<path d="M59 27 Q64 38 59 49" stroke="#8a4a1c" stroke-width="2" fill="none"/><ellipse cx="59" cy="49" rx="2" ry="3.5" fill="#5c2f12"/>'
            '<ellipse cx="42" cy="46" rx="5" ry="3.4" fill="#e2a892"/>'
            '<path d="M24 57 h5 v3 h-5Z M43 57 h5 v3 h-5Z M16 56 h5 v3 h-5Z M51 56 h5 v3 h-5Z" fill="#2b1a10"/>'
            + cow_head(19, 26))


def ternera():
    # calf: short legs apart, big head and ears, no horns, tufts of grass
    return (lg("h", "#e0a05a", "#ac672c") +
            '<path d="M26 38 L23 57 L28 57 L32 40Z M48 38 L52 57 L57 57 L54 36Z" fill="#96551f"/>'
            '<path d="M24 31 Q36 27 53 29 Q59 33 55 42 Q40 47 27 43Z" fill="url(#h)"/>'
            '<path d="M31 41 L32 58 L37 58 L38 42Z M44 41 L43 58 L48 58 L51 40Z" fill="url(#h)"/>'
            '<path d="M55 31 Q60 38 58 45" stroke="#96551f" stroke-width="1.8" fill="none"/>'
            '<g transform="translate(22 27) scale(1.08)"><path d="M-7 -5 Q-19 -10 -19 -3 Q-14 4 -6 0Z M7 -5 Q19 -10 19 -3 Q14 4 6 0Z" fill="#a8622a"/>'
            '<path d="M-14 -4 L-7 -3 M14 -4 L7 -3" stroke="#e9b99a" stroke-width="2.4"/>'
            '<path d="M-8 -8 Q0 -14 8 -8 L6 8 Q0 13 -6 8Z" fill="url(#h)"/>'
            '<ellipse cx="0" cy="8" rx="6.5" ry="5" fill="#f0dcc0"/><ellipse cx="-2.4" cy="8.4" rx="1.2" ry="1.7" fill="#4a2c22"/><ellipse cx="2.4" cy="8.4" rx="1.2" ry="1.7" fill="#4a2c22"/>'
            '<circle cx="-4.4" cy="-1" r="2" fill="#1c120c"/><circle cx="4.4" cy="-1" r="2" fill="#1c120c"/><circle cx="-3.9" cy="-1.6" r=".7" fill="#fff"/><circle cx="4.9" cy="-1.6" r=".7" fill="#fff"/></g>'
            '<path d="M18 61 l2-8 2 7 2-9 2 10Z M52 61 l2-7 2 6 3-8 0 9Z M38 61 l2-6 2 6Z" fill="#7d9a3a"/>')


def gochu():
    # gochu asturcelta: pink with dark patches, long snout, upright ears
    return (lg("k", "#f4b9b6", "#d7817f") +
            '<ellipse cx="33" cy="56" rx="27" ry="4.5" fill="#a5793f"/>'
            '<path d="M24 38 L22 56 L27 56 L30 42Z M47 38 L49 56 L54 56 L55 36Z" fill="#b5686a"/>'
            '<path d="M60 27 q5-2 3-6 q-4-1-2 4" stroke="#d7817f" stroke-width="1.6" fill="none"/>'
            '<path d="M19 25 Q30 16 50 20 Q63 24 60 37 Q55 47 40 45 Q26 46 20 40Z" fill="url(#k)"/>'
            '<path d="M41 19.5 Q52 20 55 27 Q48 33 42 27Z" fill="#716a70"/>'
            '<path d="M29 40 L30 57 L35 57 L37 43Z M43 42 L43 57 L48 57 L51 38Z" fill="url(#k)"/>'
            '<path d="M13 25 L9 11 L21 21Z M22 22 L27 9 L31 24Z" fill="#6e574e"/>'
            '<path d="M26 22 Q35 30 29 39 Q19 45 5 40 L6 33 Q12 29 15 24 Q20 19 26 22Z" fill="url(#k)"/>'
            '<path d="M26 22 Q33 29 29 37 Q20 39 16 35 Q17 25 26 22Z" fill="#827a81"/>'
            '<ellipse cx="6" cy="36.5" rx="3.2" ry="4.6" fill="#e59a9a" stroke="#8a4c4e" stroke-width=".8"/>'
            '<circle cx="5.6" cy="35" r=".9" fill="#5a2c30"/><circle cx="5.6" cy="38.4" r=".9" fill="#5a2c30"/>'
            '<circle cx="19" cy="28" r="1.8" fill="#14100e"/>'
            '<path d="M29 56 h6 v3 h-6Z M43 56 h6 v3 h-6Z" fill="#5a3a34"/>')


def orizios():
    rnd = random.Random(3)
    spines = ""
    for i in range(110):
        a = i / 110 * 6.283 + rnd.uniform(-.04, .04)
        r = rnd.uniform(26, 31)
        spines += (f'<path d="M{32 + 17 * math.cos(a):.1f} {33 + 16 * math.sin(a):.1f} L{32 + r * math.cos(a):.1f} '
                   f'{33 + r * .92 * math.sin(a):.1f}" stroke="{rnd.choice(["#5b2a63", "#7d3f7f", "#3d1b46", "#93588f"])}" '
                   'stroke-width="1.5" stroke-linecap="round"/>')
    lobes = "".join(f'<g transform="rotate({d} 32 33)"><path d="M29.5 30 Q25 20 28.5 17 Q32 15 35.5 17 Q39 20 34.5 30 Q32 32 29.5 30Z" '
                    'fill="url(#o)"/></g>' for d in range(0, 360, 72))
    return (lg("o", "#ffb02e", "#e0560c") + spines +
            '<circle cx="32" cy="33" r="20" fill="#4a2240"/><circle cx="32" cy="33" r="18" fill="#c9b48c"/>'
            '<circle cx="32" cy="33" r="16.5" fill="#3a231c"/>' + lobes +
            '<path d="M21 27 Q25 20 33 20" stroke="#fff" stroke-opacity=".5" stroke-width="1.6" fill="none"/>')


def manteca():
    return (lg("y", "#fff3ad", "#f0cf55") + lg("d", "#e8be3d", "#b88a1e") +
            '<ellipse cx="32" cy="48" rx="29" ry="11" fill="#9b6a3a"/><ellipse cx="32" cy="46" rx="29" ry="11" fill="#c89357"/>'
            '<path d="M9 31 L36 22 L56 30 L28 40Z" fill="url(#y)"/><path d="M9 31 L28 40 L28 52 L9 43Z" fill="url(#d)"/>'
            '<path d="M28 40 L56 30 L56 41 L28 52Z" fill="#edc84c"/>'
            '<path d="M22 31 q10-8 18-3 q-7-2-10 5Z" fill="#fff8c9"/>'
            '<path d="M41 47 L58 40 L61 44 L46 51Z" fill="#d9dde0"/><path d="M56 41 L63 36 L64 40 L60 45Z" fill="#6b4526"/>')


def miel():
    return (lg("j", "#ffc33a", "#b86607", 1, 1) +
            '<path d="M15 24 Q6 32 11 50 Q14 59 28 59 Q42 59 45 50 Q50 32 41 24Z" fill="url(#j)"/>'
            '<rect x="15" y="18" width="26" height="7" rx="2" fill="#e8a21f"/>'
            '<path d="M13 12 Q28 7 43 12 L45 21 Q40 17 36 21 Q32 17 28 21 Q23 17 19 21 Q15 17 11 21Z" fill="#b8442c"/>'
            '<path d="M14 20 Q28 24 42 20" stroke="#6d4a24" stroke-width="2" fill="none"/>'
            '<path d="M16 33 Q12 43 17 52" stroke="#ffe79a" stroke-width="3" fill="none" stroke-linecap="round"/>'
            '<ellipse cx="29" cy="42" rx="9" ry="8" fill="#f6e7bd"/><path d="M25 38 h8 l4 4 -4 4 h-8 l-4-4Z" fill="#d99312"/>'
            '<path d="M60 8 L47 36" stroke="#a9753c" stroke-width="3.4" stroke-linecap="round"/>'
            '<g transform="rotate(25 47 38)"><ellipse cx="47" cy="40" rx="6.5" ry="9" fill="#c8924f"/>'
            '<path d="M41 36 h12 M40.5 40 h13 M41 44 h12" stroke="#7b5026" stroke-width="1.6"/></g>'
            '<path d="M44 48 q-2 8 1 10 q3-2 1-10Z" fill="#f2a714"/>')


def steel():
    return (lg("t", "#e7ecf2", "#9aa4b0") + lg("u", "#7d8794", "#3f4752") +
            # square tube
            '<path d="M5 30 L35 12 L49 16 L19 35Z" fill="url(#t)"/><path d="M19 35 L49 16 L49 29 L19 49Z" fill="url(#u)"/>'
            '<rect x="5" y="30" width="14" height="19" transform="skewY(0)" fill="#c5ccd5"/><rect x="8" y="33.5" width="8" height="12" fill="#262b33"/>'
            # round tube
            '<path d="M22 37 L47 22 L57 30 L33 49Z" fill="url(#u)"/><path d="M24 38 L49 23" stroke="#dfe5ec" stroke-width="2"/>'
            '<circle cx="27" cy="45" r="8" fill="#cbd2db"/><circle cx="27" cy="45" r="5" fill="#242931"/>'
            # I beam
            '<path d="M36 40 L55 28 L62 30 L44 42Z" fill="url(#t)"/><path d="M40 45 L58 33 L58 48 L40 60Z" fill="url(#u)"/>'
            '<path d="M34 40 L49 42 L49 47 L44 46.4 L44 55 L49 55.6 L49 61 L34 59 L34 53.6 L38.5 54.2 L38.5 45.6 L34 45Z" fill="#d5dce4"/>'
            '<path d="M49 55.6 L62 47 L62 52 L49 61Z" fill="#69727e"/>')


GOODS = [cheese, chosco, fabes, sidra, ternera, vaques, gochu, orizios, manteca, miel, steel]


def render(fn, size):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">{fn()}</svg>'
    im = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=512, output_height=512))).convert("RGBA")
    art = im.resize((size - 4, size - 4), Image.LANCZOS)
    layer = Image.new("RGBA", (size, size))
    layer.paste(art, (2, 2))
    # painterly grain, then the dark rim and soft shadow the vanilla icons have
    rnd = random.Random(fn.__name__)
    px = layer.load()
    for y in range(size):
        for x in range(size):
            r, g, b, a = px[x, y]
            n = rnd.randint(-9, 9) if size > 32 else 0
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)), a)
    alpha = layer.getchannel("A")
    rim = Image.new("RGBA", (size, size), (22, 14, 10, 0))
    rim.putalpha(alpha.filter(ImageFilter.MaxFilter(3)))
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mask = Image.new("L", (size, size))
    mask.paste(alpha, (1, 2))
    shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(1.6 if size > 32 else .8)).point(lambda v: v * 6 // 10))
    shadow.alpha_composite(rim)
    shadow.alpha_composite(layer)
    return shadow


def rebuild(name, size):
    path = MOD / "gfx" / "interface" / name
    raw = path.read_bytes()
    head = bytearray(raw[:128])
    height, width = struct.unpack_from("<II", head, 12)
    assert head[:4] == b"DDS " and height == size and len(raw) == 128 + width * height * 4
    old = Image.frombytes("RGBA", (width, size), raw[128:], "raw", "BGRA")
    count = VANILLA_FRAMES + len(GOODS)
    strip = Image.new("RGBA", (count * size, size))
    strip.paste(old.crop((0, 0, VANILLA_FRAMES * size, size)), (0, 0))
    for i, fn in enumerate(GOODS):
        strip.paste(render(fn, size), ((VANILLA_FRAMES + i) * size, 0))
    struct.pack_into("<II", head, 16, count * size, count * size * 4)  # width, pitch
    path.write_bytes(bytes(head) + strip.tobytes("raw", "BGRA"))
    return strip


def main():
    text = (MOD / "common" / "tradegoods" / "00_tradegoods.txt").read_text(encoding="cp1252")
    order = re.findall(r"^(\w+)\s*=\s*\{", text, re.M)
    assert order[VANILLA_FRAMES - 1] == "unknown"
    assert order[VANILLA_FRAMES:] == [f.__name__ for f in GOODS], order[VANILLA_FRAMES:]
    rebuild("resources.dds", 64)
    rebuild("resources_small.dds", 28)
    print(f"{len(order)} trade goods, strips rebuilt")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Builds the five church great projects: low-poly models, shared textures, ambient objects,
sprites, great project definitions and localisation. Safe to run again.
Usage: python3 -I tools/build_monuments.py  (run from anywhere; does not touch the monument pictures)
"""
import importlib.util, pathlib, re
import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"
spec = importlib.util.spec_from_file_location("bc", ROOT / "tools/build_covadonga.py")
bc = importlib.util.module_from_spec(spec); spec.loader.exec_module(bc)   # geometry helpers: face, box, gabled, pyramid
face, box, gabled, pyramid, Q = bc.face, bc.box, bc.gabled, bc.pyramid, bc.Q

bc.REG.clear()
bc.REG.update({"stone": (0, 0, 256, 256), "roof": (256, 0, 512, 256), "door": (0, 256, 128, 448),
               "window": (128, 256, 256, 448), "arcade": (256, 256, 512, 448), "slate": (0, 448, 128, 512)})

def atlas():
    rng = np.random.default_rng(7)
    tex = Image.new("RGB", (512, 512)); d = ImageDraw.Draw(tex)
    def masonry(x0, y0, x1, y1):
        d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=(128, 110, 86))
        for r, y in enumerate(range(y0, y1, 14)):
            x = x0 - (r % 2) * 13
            while x < x1:
                w = int(rng.integers(18, 34)); s = int(rng.integers(-22, 20))
                if min(x + w, x1) - 1 > max(x, x0) + 1: d.rectangle((max(x, x0) + 1, y + 1, min(x + w, x1) - 1, min(y + 14, y1) - 1), fill=(186 + s, 162 + s, 124 + s))
                x += w
    def arch(x0, y0, x1, y1, fill=(48, 36, 28), rim=(214, 194, 156)):
        r = (x1 - x0) / 2
        for grow, c in ((8, rim), (0, fill)):
            d.pieslice((x0 - grow, y0 - grow, x1 + grow, y0 + 2 * r + grow), 180, 360, fill=c)
            d.rectangle((x0 - grow, y0 + r, x1 + grow, y1 - 1), fill=c)
    for reg in ("stone", "door", "window", "arcade"): masonry(*bc.REG[reg])
    arch(24, 296, 104, 448)
    arch(172, 296, 212, 416)
    for x in (274, 354, 434): arch(x, 290, x + 60, 448)
    x0, y0, x1, y1 = bc.REG["roof"]
    d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=(176, 88, 52))
    for y in range(y0, y1, 18): d.line((x0, y, x1 - 1, y), fill=(122, 58, 38), width=3)
    for x in range(x0, x1, 12): d.line((x, y0, x, y1 - 1), fill=(150, 72, 44), width=2)
    d.rectangle((0, 448, 127, 511), fill=(92, 86, 80))
    return tex

# ---- openings laid just in front of a wall. "front" looks south (-Z), "west"/"east" look -X/+X
def front(x, z, w, h, reg="window", y=0.0):
    z -= 0.02
    face([(x + w / 2, y, z), (x - w / 2, y, z), (x - w / 2, y + h, z), (x + w / 2, y + h, z)], Q, reg)
def west(x, z, w, h, reg="window", y=0.0):
    x -= 0.02
    face([(x, y, z - w / 2), (x, y, z + w / 2), (x, y + h, z + w / 2), (x, y + h, z - w / 2)], Q, reg)
def east(x, z, w, h, reg="window", y=0.0):
    x += 0.02
    face([(x, y, z + w / 2), (x, y, z - w / 2), (x, y + h, z - w / 2), (x, y + h, z + w / 2)], Q, reg)

def base(x, z0, z1): box(-x, x, -1.2, 0.1, z0, z1)        # plinth sunk into the terrain

def bellgable(z, y):
    box(-0.32, 0.32, y, y + 0.75, z, z + 0.18)
    front(0, z, 0.24, 0.5, "window", y + 0.1)
    gabled(-0.32, 0.32, z, z + 0.18, y + 0.75, y + 1.05, True)

def oviedo_cathedral():
    base(2.4, -2.4, 3.0)
    box(-1.0, 1.0, 0.1, 2.8, -1.6, 2.4); gabled(-1.0, 1.0, -1.6, 2.4, 2.8, 3.7, True)
    box(-1.7, -1.0, 0.1, 1.7, -1.4, 2.0); box(1.0, 1.7, 0.1, 1.7, -1.4, 2.0)
    for x, h in ((-1.1, 1.2), (0.0, 1.5)): front(x, -1.6 if x == 0 else -1.4, 0.7 if x == 0 else 0.5, h, "door", 0.1)
    front(0, -1.6, 0.6, 0.8, "window", 1.9)
    for z in (-0.6, 0.4, 1.4): west(-1.7, z, 0.4, 0.9, y=0.5); east(1.7, z, 0.4, 0.9, y=0.5)
    # the single Gothic tower, on the right of the facade
    box(0.9, 2.1, 0.1, 4.2, -2.0, -0.8); front(1.5, -2.0, 0.65, 1.2, "door", 0.1)
    for y in (1.8, 3.0): front(1.5, -2.0, 0.4, 0.85, y=y)
    box(1.0, 2.0, 4.2, 5.4, -1.9, -0.9); front(1.5, -1.9, 0.5, 0.9, y=4.35); east(2.0, -1.4, 0.5, 0.9, y=4.35)
    box(1.15, 1.85, 5.4, 6.0, -1.75, -1.05)
    for dx in (-0.45, 0.45):
        for dz in (-0.45, 0.45): pyramid(1.5 + dx, -1.4 + dz, 0.1, 5.4, 6.2, "stone")
    pyramid(1.5, -1.4, 0.35, 6.0, 8.0, "stone")

def prerromanico():
    base(2.9, -1.6, 2.0)
    # San Miguel de Lillo: tall and narrow, with lower side bays
    box(-2.2, -1.0, 0.1, 2.9, -1.2, 1.2); gabled(-2.2, -1.0, -1.2, 1.2, 2.9, 3.45, True)
    for x0, x1 in ((-2.6, -2.2), (-1.0, -0.6)):
        box(x0, x1, 0.1, 1.8, -0.9, 1.4); gabled(x0, x1, -0.9, 1.4, 1.8, 2.1, True)
    front(-1.6, -1.2, 0.6, 1.2, "door", 0.1); front(-1.6, -1.2, 0.35, 0.6, y=1.8)
    # Santa Maria del Naranco: long two-storey hall seen from its long side
    box(0.0, 2.6, 0.1, 2.5, -0.7, 0.9); gabled(0.0, 2.6, -0.7, 0.9, 2.5, 3.15, False)
    for x in (0.2, 0.95, 1.65, 2.4): box(x - 0.07, x + 0.07, 0.1, 2.3, -0.85, -0.7)
    for x in (0.58, 1.30, 2.02): front(x, -0.7, 0.45, 0.6, "door", 0.1); front(x, -0.7, 0.5, 0.75, y=1.3)
    west(0.0, 0.1, 1.0, 0.8, "arcade", 1.3); east(2.6, 0.1, 1.0, 0.8, "arcade", 1.3)

def santa_cristina_de_lena():
    base(1.8, -1.8, 1.8)
    box(-0.85, 0.85, 0.1, 2.4, -1.0, 1.1); gabled(-0.85, 0.85, -1.0, 1.1, 2.4, 3.1, True)
    box(-0.5, 0.5, 0.1, 1.6, -1.6, -1.0); gabled(-0.5, 0.5, -1.6, -1.0, 1.6, 2.05, True)     # entrance porch
    box(-0.45, 0.45, 0.1, 1.5, 1.1, 1.6); gabled(-0.45, 0.45, 1.1, 1.6, 1.5, 1.9, True)      # apse
    for x0, x1 in ((-1.55, -0.85), (0.85, 1.55)):                                              # side chambers
        box(x0, x1, 0.1, 1.5, -0.45, 0.55); gabled(x0, x1, -0.45, 0.55, 1.5, 1.95, False)
    front(0, -1.6, 0.55, 1.1, "door", 0.1); front(0, -1.0, 0.3, 0.45, y=2.0)
    for x in (-0.82, 0.82): box(x - 0.08, x + 0.08, 0.1, 2.0, -1.12, -1.0)

def santianes_de_pravia():
    base(2.0, -2.0, 2.2)
    box(-0.8, 0.8, 0.1, 2.3, -1.4, 1.6); gabled(-0.8, 0.8, -1.4, 1.6, 2.3, 2.9, True)
    box(-1.6, -0.8, 0.1, 1.4, -1.2, 1.4); box(0.8, 1.6, 0.1, 1.4, -1.2, 1.4)
    gabled(-1.6, -0.8, -1.2, 1.4, 1.4, 1.75, True); gabled(0.8, 1.6, -1.2, 1.4, 1.4, 1.75, True)
    box(-1.8, 1.8, 0.1, 1.9, 0.6, 1.5); gabled(-1.8, 1.8, 0.6, 1.5, 1.9, 2.45, False)       # transept
    front(0, -1.4, 0.6, 1.2, "door", 0.1); front(0, -1.4, 0.25, 0.4, y=1.7)
    for x in (-1.2, 1.2): front(x, -1.2, 0.25, 0.4, y=0.6)
    bellgable(1.4, 2.8)

def valdedios():
    base(2.0, -2.2, 2.4)
    box(-0.75, 0.75, 0.1, 2.9, -1.7, 1.8); gabled(-0.75, 0.75, -1.7, 1.8, 2.9, 3.5, True)
    for x0, x1 in ((-1.45, -0.75), (0.75, 1.45)):
        box(x0, x1, 0.1, 1.6, -1.7, 1.8); gabled(x0, x1, -1.7, 1.8, 1.6, 1.95, True)
    box(1.45, 1.95, 0.1, 1.0, -0.8, 1.2); gabled(1.45, 1.95, -0.8, 1.2, 1.0, 1.35, True)      # south gallery
    front(0, -1.7, 0.65, 1.2, "door", 0.1); front(0, -1.7, 0.55, 0.65, "arcade", 1.8)
    for x in (-1.1, 1.1): front(x, -1.7, 0.22, 0.45, y=0.7)
    for z in (-1.0, 0.0, 1.0): west(-0.75, z, 0.25, 0.45, y=2.1); east(0.75, z, 0.25, 0.45, y=2.1)
    bellgable(-1.7, 3.4)

# key: (builder, map position x/z (z counts from the bottom), province, names, descriptions, tiers 1-3)
SITES = {
 "oviedo_cathedral": (oviedo_cathedral, (2809.7, 1046.7), 44,
    ("Cathedral of San Salvador of Oviedo", "Catedral de San Salvador de Oviedo"),
    ("Home of the Holy Chamber and its relics, the Gothic cathedral with its single tower has drawn pilgrims to Oviedo for centuries.",
     "Sede de la Cámara Santa y sus reliquias, la catedral gótica de torre única atrae peregrinos a Oviedo desde hace siglos."),
    [{"global_unrest": -0.5, "infantry_power": 0.05}, {"global_unrest": -1, "infantry_power": 0.1}, {"global_unrest": -2, "infantry_power": 0.15}]),
 "prerromanico": (prerromanico, (2779.3, 1075.3), 44,
    ("Pre-Romanesque Monuments of Mount Naranco", "Monumentos prerrománicos del Naranco"),
    ("Santa María del Naranco and San Miguel de Lillo, raised for Ramiro I above Oviedo, are the pride of Asturian art.",
     "Santa María del Naranco y San Miguel de Lillo, levantadas para Ramiro I sobre Oviedo, son el orgullo del arte asturiano."),
    [{"core_creation": -0.10}, {"core_creation": -0.20}, {"core_creation": -0.33}]),
 "santa_cristina_de_lena": (santa_cristina_de_lena, (2864.3, 632.0), 33,
    ("Santa Cristina de Lena", "Santa Cristina de Lena"),
    ("A small Pre-Romanesque church on a hill above the road that leads from Asturias to the plateau.",
     "Pequeña iglesia prerrománica en un alto sobre el camino que une Asturias con la Meseta."),
    [{"province_warscore_cost": -0.10, "diplomatic_reputation": 1}, {"province_warscore_cost": -0.15, "diplomatic_reputation": 2},
     {"province_warscore_cost": -0.20, "diplomatic_reputation": 3}]),
 "santianes_de_pravia": (santianes_de_pravia, (2460.3, 1284.0), 51,
    ("Church of Santianes de Pravia", "Iglesia de Santianes de Pravia"),
    ("Founded by King Silo when the court sat at Pravia, it is the oldest of the Asturian royal churches still standing.",
     "Fundada por el rey Silo cuando la corte estaba en Pravia, es la más antigua de las iglesias reales asturianas en pie."),
    [{"tolerance_own": 1, "global_missionary_strength": 0.01}, {"tolerance_own": 2, "global_missionary_strength": 0.02},
     {"tolerance_own": 3, "global_missionary_strength": 0.03}]),
 "valdedios": (valdedios, (3237.8, 1197.5), 76,
    ("San Salvador de Valdediós", "San Salvador de Valdediós"),
    ("Consecrated under Alfonso III in a quiet valley of Villaviciosa, beside what became a great monastery.",
     "Consagrada en tiempos de Alfonso III en un valle tranquilo de Villaviciosa, junto a lo que sería un gran monasterio."),
    [{"global_tax_modifier": 0.05, "development_cost": -0.03}, {"global_tax_modifier": 0.10, "development_cost": -0.05},
     {"global_tax_modifier": 0.15, "development_cost": -0.10}]),
}

def project(key, province, tiers):
    mods = lambda m: "".join(f"\t\t\t{k} = {v}\n" for k, v in m.items())
    out = (f"{key} = {{\n\tstart = {province}\n\tdate = 1444.01.01\n\ttime = {{ months = 0 }}\n\tbuild_cost = 0\n\tcan_be_moved = no\n"
           f"\tmove_days_per_unit_distance = 1\n\tstarting_tier = 1\n\ttype = monument\n\tbuild_trigger = {{ religion = catholic }}\n"
           f"\ton_built = {{ show_ambient_object = {key} }}\n\ton_destroyed = {{ hide_ambient_object = {key} }}\n"
           f"\tcan_use_modifiers_trigger = {{ religion = catholic }}\n\tcan_upgrade_trigger = {{ religion = catholic }}\n\tkeep_trigger = {{ }}\n")
    for t, (months, cost, m) in enumerate(zip((0, 120, 240, 480), (0, 1000, 2500, 5000), [{}] + tiers)):
        out += (f"\ttier_{t} = {{\n\t\tupgrade_time = {{ months = {months} }}\n\t\tcost_to_upgrade = {{ factor = {cost} }}\n"
                f"\t\tprovince_modifiers = {{ }}\n\t\tarea_modifier = {{ }}\n\t\tcountry_modifiers = {{\n{mods(m)}\t\t}}\n\t\ton_upgraded = {{ }}\n\t}}\n")
    return out + "}\n"

def append_once(path, marker, text, enc):
    old = path.read_bytes().decode(enc)
    if marker not in old: path.write_bytes((old.rstrip("\r\n") + "\n" + text).encode(enc))

def write_mesh(path, name):
    pts = np.array(bc.P); lo, hi = pts.min(0), pts.max(0)
    flat = lambda a: [float(v) for row in a for v in row]
    data = b"@@b@" + bc.prop("pdxasset", [1, 0]) + bc.obj(1, "object") + bc.obj(2, name + "Shape") + bc.obj(3, "mesh")
    data += bc.prop("p", flat(bc.P)) + bc.prop("n", flat(bc.N)) + bc.prop("ta", flat(bc.T)) + bc.prop("u0", flat(bc.U))
    data += bc.prop("tri", [int(i) for t in bc.TRI for i in t])
    data += bc.obj(4, "aabb") + bc.prop("min", [float(v) for v in lo]) + bc.prop("max", [float(v) for v in hi])
    data += bc.obj(4, "material") + bc.prop("shader", "PdxMeshStandard") + bc.prop("diff", "churches_diffuse.dds")
    data += bc.prop("n", "churches_normal.dds") + bc.prop("spec", "churches_spec.dds") + bc.obj(1, "locator")
    path.write_bytes(data)

def main():
    out = MOD / "gfx/models/asturias_churches"; out.mkdir(parents=True, exist_ok=True)
    atlas().convert("RGBA").save(out / "churches_diffuse.dds")
    Image.new("RGBA", (16, 16), (128, 128, 255, 128)).save(out / "churches_normal.dds")
    Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(out / "churches_spec.dds")
    projects = ""
    for key, (build, (x, z), province, names, descs, tiers) in SITES.items():
        for lst in (bc.P, bc.N, bc.T, bc.U, bc.TRI): lst.clear()
        build(); write_mesh(out / f"{key}.mesh", key)
        gfx = MOD / "interface/assets/asturias_monuments.gfx"; t = gfx.read_text(encoding="latin-1")
        if f'"{key}_mesh"' not in t:
            t = t.rstrip()[:-1].rstrip() + f'\n\tpdxmesh = {{\n\t\tname = "{key}_mesh"\n\t\tfile = "gfx/models/asturias_churches/{key}.mesh"\n\t\tscale = 1.0\n\t}}\n}}\n'
            gfx.write_text(t, encoding="latin-1")
        append_once(MOD / "gfx/entities/asturias_monuments.asset", f'"{key}_entity"',
                    f'entity = {{\n\tname = "{key}_entity"\n\tpdxmesh = "{key}_mesh"\n}}\n', "latin-1")
        spr = MOD / "interface/asturias_great_projects.gfx"; t = spr.read_text(encoding="latin-1")
        if f'"GFX_great_project_{key}"' not in t:
            t = t.rstrip()[:-1].rstrip() + f'\n\tspriteType = {{\n\t\tname = "GFX_great_project_{key}"\n\t\ttexturefile = "gfx//interface//great_projects//great_project_{key}.dds"\n\t}}\n}}\n'
            spr.write_text(t, encoding="latin-1")
        append_once(MOD / "map/ambient_object.txt", f'"{key}_entity"',
                    f'type={{\n\ttype="{key}_entity"\n\tuse_animation=no\n\tscale=0.800000\n\ttime_duration=300.000000\n\tobject={{\n'
                    f'\t\tname="{key}"\n\t\thidden_on_start=no\n\t\tposition={{\n\t\t\t{x:.3f} 0.000 {z:.3f} \n\t\t}}\n'
                    f'\t\trotation={{\n\t\t\t0.000 0.000 0.000 \n\t\t}}\n\t}}\n}}\n', "latin-1")
        for lang, i in (("english", 0), ("spanish", 1)):
            append_once(MOD / f"localisation/replace/asturias_great_projects_l_{lang}.yml", f" {key}:0 ",
                        f' {key}:0 "{names[i]}"\n {key}_desc:0 "{descs[i]}"\n', "utf-8")
        projects += project(key, province, tiers)
        print(key, len(bc.TRI), "triangles, height", round(float(np.array(bc.P)[:, 1].max()), 2))
    (MOD / "common/great_projects/02_asturias_churches.txt").write_text(projects, encoding="latin-1", newline="\n")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Builds the pozo (mine shaft) province modifiers, their localisation and their icon.

Usage: python3 -I tools/build_pozos.py [photo_of_pozo_candin.jpg]
Data: data/raw/pozos_asturias.csv. The icon is rebuilt only when a photo is given (needs numpy, scipy, Pillow).

They are province triggered modifiers: each one is shown (greyed out) in its province from the start
and takes effect once the province has the flag <id>_restored, which a decision or mission has to set:
    31 = { set_province_flag = pozo_candin_i_santa_eulalia_restored }
"""
import csv, pathlib, re, sys, unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"
PICTURE = "pozo_candin"
PROVINCE = {"Langreo": 31, "San Martín del Rey Aurelio": 60, "Laviana": 32, "Mieres": 37, "Aller": 2,
            "Siero": 66, "Oviedo": 44, "Riosa": 58, "Teverga": 72, "Llanera": 35, "Gijón": 24,
            "Castrillón": 16, "Cabranes": 9}
COAL = {31, 37, 60}     # provinces that produce coal get more goods, the others production efficiency
NOTES = {  # CSV note -> (English, Spanish); internal "check this" remarks are left out
    "Closed 2012; also El Cabritu": ("Also known as El Cabritu. Closed in 2012.", "También llamado El Cabritu. Cerrado en 2012."),
    "One of two headframes left": ("One of its two headframes still stands.", "Conserva uno de sus dos castilletes."),
    "Rectangular shaft 6.90 × 5.75 m": ("Rectangular shaft of 6.90 × 5.75 m.", "Caña rectangular de 6,90 × 5,75 m."),
    "Headframe replaced 1985": ("Headframe replaced in 1985.", "Castillete sustituido en 1985."),
    "BIC, part of mining ecomuseum": ("Listed monument, part of the mining ecomuseum.", "BIC, parte del ecomuseo minero."),
    "Headframe restored 2017–18": ("Headframe restored in 2017–18.", "Castillete restaurado en 2017-18."),
    "Tuilla": ("In Tuilla.", "En Tuilla."),
    "BIC": ("Listed monument.", "Bien de Interés Cultural."),
    "El Entrego": ("In El Entrego.", "En El Entrego."),
    "Beside the Mining Museum": ("Beside the Mining Museum.", "Junto al Museo de la Minería."),
    "Sotrondio": ("In Sotrondio.", "En Sotrondio."),
    "La Güeria de Carrocera": ("In La Güeria de Carrocera.", "En La Güeria de Carrocera."),
    "Closed 1988": ("Closed in 1988.", "Cerrado en 1988."),
    "Coal extraction ended 2018": ("Coal extraction ended in 2018.", "La extracción de carbón terminó en 2018."),
    "Last coal pit, ended Dec 2024": ("The last coal pit: it stopped in December 2024.", "El último pozo de carbón: paró en diciembre de 2024."),
    "Extraction until 1995": ("Worked until 1995.", "En explotación hasta 1995."),
    "Extraction ended 1992": ("Extraction ended in 1992.", "La extracción terminó en 1992."),
    "Closed 2000": ("Closed in 2000.", "Cerrado en 2000."),
    "Ablaña": ("In Ablaña.", "En Ablaña."),
    "Balance shaft": ("A balance shaft.", "Pozo de balance."),
    "Turón; BIC": ("In Turón. Listed monument.", "En Turón. Bien de Interés Cultural."),
    "Headframe restored 2008": ("Headframe restored in 2008.", "Castillete restaurado en 2008."),
    "Restored 2002–03": ("Restored in 2002–03.", "Restaurado en 2002-03."),
    "Figaredo": ("In Figaredo.", "En Figaredo."),
    "Turón": ("In Turón.", "En Turón."),
    "Moreda": ("In Moreda.", "En Moreda."),
    "Caborana": ("In Caborana.", "En Caborana."),
    "Orillés; good state as of 2012": ("In Orillés.", "En Orillés."),
    "Closed 2005; rated deficient": ("Closed in 2005. In poor repair.", "Cerrado en 2005. En estado deficiente."),
    "1989 fire; also Pumarabule 3": ("Also called Pumarabule 3. Burned in 1989.", "También llamado Pumarabule 3. Ardió en 1989."),
    "Solvay": ("Sunk for Solvay.", "Pozo de Solvay."),
    "Solvay; concrete headframe on one shaft": ("Sunk for Solvay.", "Pozo de Solvay."),
    "Check it was coal": ("", ""),
    "In ruins; check it was coal": ("In ruins.", "En ruinas."),
    "Riosa / Morcín; linked to Nicolasa": ("Between Riosa and Morcín, linked to Nicolasa.", "Entre Riosa y Morcín, unido a Nicolasa."),
    "Restored 2004 and 2009": ("Restored in 2004 and 2009.", "Restaurado en 2004 y 2009."),
    "At Villabona": ("At Villabona.", "En Villabona."),
    "Ended 1969": ("Work ended in 1969.", "La actividad terminó en 1969."),
    "Closed 1915; museum": ("Closed in 1915, now a museum.", "Cerrado en 1915, hoy museo."),
    "": ("", ""),
}

def slug(name):
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return "pozo_" + re.sub(r"[^a-z0-9]+", "_", plain).strip("_")

def bonus(depth, province):
    tier = 2 if depth and int(depth) >= 500 else 1 if depth and int(depth) >= 300 else 0
    if province in COAL:
        return "trade_goods_size = %s" % ("0.1", "0.15", "0.2")[tier]
    return "local_production_efficiency = %s" % ("0.05", "0.075", "0.1")[tier]

def build_text():
    rows = list(csv.DictReader((ROOT / "data/raw/pozos_asturias.csv").open(encoding="utf-8-sig")))
    ids = [slug(r["Pozo"]) for r in rows]
    assert len(set(ids)) == len(ids), "two pozos give the same id"
    script = ["# Generated by tools/build_pozos.py - edit the CSV or the script, not this file.",
              "# Shown from the start, active once a decision or mission sets the province flag <id>_restored.", ""]
    loc = {"english": ["l_english:"], "spanish": ["l_spanish:"]}
    for r, key in zip(rows, ids):
        province = PROVINCE[r["Concejo"]]
        script += [f"{key} = {{\t# {r['Concejo']} (province {province})",
                   f"\tpotential = {{ province_id = {province} }}",
                   "\ttrigger = {", "\t\tcustom_trigger_tooltip = {", f"\t\t\ttooltip = {key}_restored_tt",
                   f"\t\t\thas_province_flag = {key}_restored", "\t\t}", "\t}",
                   f"\t{bonus(r['Depth (m)'], province)}", f'\tpicture = "{PICTURE}"', "}", ""]
        for i, (lang, levels, depth) in enumerate((("english", "levels", "deep"), ("spanish", "plantas", "de profundidad"))):
            facts = [r["Concejo"]]
            if r["Depth (m)"]: facts.append(f"{r['Depth (m)']} m {depth}")
            if r["Levels"]: facts.append(f"{r['Levels']} {levels if r['Levels'] != '1' else levels[:-1]}")
            desc = " ".join(x for x in (", ".join(facts) + ".", NOTES[r["Notes"]][i]) if x)
            loc[lang] += [f' {key}:0 "Pozo {r["Pozo"]}"', f' desc_{key}:0 "{desc}"', f' {key}_desc:0 "{desc}"',
                          f' {key}_restored_tt:0 "{("Pozo {} has been restored", "El Pozo {} ha sido restaurado")[i].format(r["Pozo"])}"']
    (MOD / "common/province_triggered_modifiers/zz_asturias_pozos.txt").write_text("\n".join(script), encoding="cp1252")
    for lang, lines in loc.items():
        (MOD / f"localisation/asturias_pozos_l_{lang}.yml").write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    (MOD / "interface/asturias_pozos.gfx").write_text(
        'spriteTypes = {\n\tspriteType = {\n\t\tname = "GFX_%s"\n'
        '\t\ttexturefile = "gfx//interface//ideas_EU4//%s.dds"\n\t\tloadType = "INGAME"\n\t}\n}\n' % (PICTURE, PICTURE))
    add_to_history([(PROVINCE[r["Concejo"]], key) for r, key in zip(rows, ids)])
    return len(rows)

def add_to_history(pozos):
    """Appends the missing add_province_triggered_modifier lines to each province history file."""
    for province in sorted({p for p, _ in pozos}):
        path, = (MOD / "history/provinces").glob(f"{province} - *.txt")
        data = path.read_bytes()
        have = set(re.findall(rb"add_province_triggered_modifier\s*=\s*(\w+)", data))
        new = [b"add_province_triggered_modifier = " + k.encode() for p, k in pozos
               if p == province and k.encode() not in have]
        if new:
            path.write_bytes(data.rstrip() + b"\n\n" + b"\n".join(new) + b"\n")

def build_icon(photo):
    import numpy as np
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
    from scipy import ndimage
    a = np.asarray(Image.open(photo).convert("RGB").crop((130, 150, 1190, 1360))).astype(float)
    yy = np.mgrid[0:a.shape[0], 0:a.shape[1]][0]
    # swap the overcast sky for blue so the headframe stands out at icon size
    sky = (a.max(2) > 135) & (a.max(2) - a.min(2) < 45) & (a[..., 2] >= a[..., 0] - 3) & (yy < 930)
    lab, n = ndimage.label(sky)
    sky = np.isin(lab, np.flatnonzero(ndimage.sum(sky, lab, range(1, n + 1)) > 150) + 1)
    t = (yy / a.shape[0])[..., None]
    blue = np.array([48, 100, 168]) * (1 - t) + np.array([170, 208, 236]) * t
    art = Image.fromarray(np.where(sky[..., None], blue, a * 0.92).astype(np.uint8))
    # 64x64 canvas like the game's idea icons; draw the badge 4x larger, then shrink
    S = 4
    art = art.resize((52 * S, 52 * S), Image.LANCZOS)
    badge = Image.new("RGBA", (64 * S, 64 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge)
    d.rounded_rectangle((3 * S, 3 * S, 61 * S - 1, 61 * S - 1), 9 * S, fill=(38, 28, 16, 255))
    d.rounded_rectangle((4 * S, 4 * S, 60 * S - 1, 60 * S - 1), 8 * S, fill=(212, 174, 90, 255))
    mask = Image.new("L", art.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, art.width - 1, art.height - 1), 6 * S, fill=255)
    badge.paste(art, (6 * S, 6 * S), mask)
    icon = badge.resize((64, 64), Image.LANCZOS).filter(ImageFilter.UnsharpMask(0.6, 90, 1))
    icon = ImageEnhance.Contrast(icon).enhance(1.08)
    out = MOD / f"gfx/interface/ideas_EU4/{PICTURE}.dds"
    out.parent.mkdir(parents=True, exist_ok=True)
    icon.save(out)

if __name__ == "__main__":
    print(build_text(), "pozo modifiers written")
    if len(sys.argv) > 1: build_icon(sys.argv[1]); print("icon written")

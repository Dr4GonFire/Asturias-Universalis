#!/usr/bin/env python3
"""Define empty placeholders for vanilla names that base-game scripts still check.

Usage: python3 -I tools/add_vanilla_stubs.py [error.log]
With a log, the names it reports are added to data/raw/vanilla_stubs.json. Without one, the stored list is used.
Writes a block at the end of 00_cultures.txt, area.txt and region.txt, replacing any earlier one, so it is safe to
rerun (also after build_text_files.py rewrites those files). Stub areas and regions hold no provinces; each stub
culture group holds one culture that no province or country uses.
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / "mod/asturias_universalis"
STORE = ROOT / "data/raw/vanilla_stubs.json"
MARK = "# --- vanilla stubs (tools/add_vanilla_stubs.py) ---"
PATTERNS = {
    "culture_groups": r'Unknown culture group "(\w+)"',
    "areas": r"Unknown Area used in a trigger (\w+_area)|Unknown (?:effect|trigger) type\. Key: (\w+_area):",
    "regions": r"Unknown region used in a trigger (\w+_region)|Unknown (?:effect|trigger) type\. Key: (\w+_region):",
}
FILES = {"culture_groups": MOD / "common/cultures/00_cultures.txt",
         "areas": MOD / "map/area.txt", "regions": MOD / "map/region.txt"}

names = json.loads(STORE.read_text()) if STORE.exists() else {k: [] for k in PATTERNS}
if len(sys.argv) > 1:
    found = {k: set(names[k]) for k in PATTERNS}
    rx = {k: re.compile(v) for k, v in PATTERNS.items()}
    with open(sys.argv[1], encoding="latin-1") as log:
        for line in log:
            if "Unknown" not in line: continue
            for k, r in rx.items():
                m = r.search(line)
                if m: found[k].add(next(g for g in m.groups() if g))
    names = {k: sorted(v) for k, v in found.items()}
    STORE.write_text(json.dumps(names, indent=1) + "\n")

def block(kind, name):
    if kind == "areas": return f"{name} = {{ }}\n"
    if kind == "regions": return f"{name} = {{\n\tareas = {{ }}\n}}\n"
    return f"{name} = {{\n\tgraphical_culture = westerngfx\n\tvanilla_stub_{name} = {{ }}\n}}\n"

for kind, path in FILES.items():
    raw = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    body = raw.decode("latin-1").split(MARK)[0].rstrip() + nl
    defined = set(re.findall(r"^(\w+)\s*=\s*\{", body, re.M))
    add = [n for n in names[kind] if n not in defined]
    out = body + nl + (MARK + "\n" + "".join(block(kind, n) for n in add)).replace("\n", nl)
    path.write_bytes(out.encode("latin-1"))
    print(f"{kind}: {len(add)} stubs")

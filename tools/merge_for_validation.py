#!/usr/bin/env python3
"""Build the folder the game effectively sees (base game + mod), so a validator can check it.

Usage: python tools/merge_for_validation.py "<EU4 install folder>" "<new output folder>"

Copies the base game's data folders, leaves out files in folders the mod lists in replace_path (that folder only,
not its subfolders), then copies the mod on top. Only writes inside the output folder, which must not exist yet.
The output holds Paradox's own files: do not commit or share it.
"""
import pathlib, re, shutil, sys
FOLDERS = ["common", "history", "map", "events", "decisions", "missions", "localisation", "interface", "customizable_localization"]
mod = pathlib.Path(__file__).resolve().parent.parent / "mod/asturias_universalis"
if len(sys.argv) != 3: raise SystemExit(__doc__)
game, out = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
if not (game / "common").is_dir(): raise SystemExit(f"No 'common' folder in {game}: is that the EU4 install folder?")
if out.exists(): raise SystemExit(f"{out} already exists: choose a new folder")
if out.is_relative_to(game) or out.is_relative_to(mod): raise SystemExit("Choose an output folder outside the game and the mod")
replaced = {p.strip("/").lower() for p in re.findall(r'^\s*replace_path\s*=\s*"([^"]+)"', (mod / "descriptor.mod").read_text(encoding="utf-8-sig"), re.M)}
def copy(root, rel):
    (out / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(root / rel, out / rel)
for folder in FOLDERS:
    for f in (game / folder).rglob("*"):
        rel = f.relative_to(game)
        if f.is_file() and rel.parent.as_posix().lower() not in replaced: copy(game, rel)
for f in mod.rglob("*"):
    if f.is_file() and f.name != ".gitkeep": copy(mod, f.relative_to(mod))
print("Merged folder ready:", out)

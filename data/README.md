# Data sources and caveats
| File | Source | Status |
|---|---|---|
| raw/concejos_pop_2026.csv | INE 2026 population by municipio (user supplied; '.' thousands separator) | authoritative |
| raw/concejos_capitals_2024.geojson | concejo capital points (user supplied) | reference points, not polygons |
| raw/asturias_outline.geojson | click_that_hood, generalised | placeholder outline |
| processed/concejos_78.csv | tools/build_concejos.py | 78 rows; sum matches the file total 1,021,412 |
| raw/neighbour_regions.geojson | IGN boundaries (CC BY 4.0) via the `es-atlas` npm package: Galicia, Cantabria, Castilla y León, Asturias | approximate borders, used by tools/build_surroundings.py |
| raw/trees_palette.txt | colour table of trees.bmp in the user's EU40K mod | used by tools/build_text_files.py |

reference/vanilla/ holds Paradox's own files and is git-ignored.

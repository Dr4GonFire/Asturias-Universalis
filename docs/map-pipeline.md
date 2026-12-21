# Map pipeline (planned)

source GIS (concejos/parroquias, DEM, rivers) -> QGIS province plan -> `tools/build_*.py` -> `mod/.../map/*`

| EU4 file | Built from | Notes |
|---|---|---|
| provinces.bmp | final province polygons | 24-bit, unique colours, size multiple of 256 |
| definition.csv | provinces_final.csv | id;r;g;b;name;x - row 0 reserved |
| heightmap.bmp | DEM | 8-bit grayscale, same size as provinces.bmp |
| terrain.bmp | elevation+slope+coast rules | 8-bit indexed, palette per vanilla terrain |
| rivers.bmp | river vectors | 1-px lines, special palette |
| trees.bmp / colormaps / normal map | placeholders first | regenerate later |
| default.map | hand-written | max_provinces, sea_starts, lakes |

Validation checklist: same dimensions everywhere; every colour in provinces.bmp is in definition.csv and vice versa;
no 4-colour junctions; no 1-pixel provinces; max_provinces = highest ID + 1; check EU4 error log after each boot.

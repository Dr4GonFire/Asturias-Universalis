# Asturias Universalis (working title) - Roadmap

An EU4 total-conversion mod where the whole map is Asturias, in the style of Ireland Universalis.
Everything below is a plan to argue with: decisions marked **[D#]** are listed in `docs/decisions.md`.

## The one idea that makes this doable without graphic-design skills

**Treat the map as a build artifact, not a painting.** Province shapes come from real boundary data
(concejos, parroquias) edited in QGIS and a planning CSV; Python scripts in `tools/` rasterise them into
`provinces.bmp`, derive `heightmap.bmp` from a public elevation model, and write `definition.csv`.
You edit data and re-run a script; you never hand-paint 100+ provinces pixel by pixel.
Hand-polishing (rivers, coastlines, terrain) comes last and is optional.

## Design (decided so far)

- **Start date 2026**, modern data. A **1444 start comes later**.
- **Map = Asturias only, exactly 78 provinces, one per concejo** (`data/processed/concejos_78.csv`, INE 2026 population).
  Everything outside Asturias is wasteland/impassable; Cantabrian Sea as sea zones.
- Nations unify upward toward a united Asturias (concejo -> comarca -> Asturias); nation list still open (D2).

## Scope summary (D6 decided: concejo level)

| Item | Estimate |
|---|---|
| Nations at start | open (D2); at most 78 with 78 provinces |
| Land provinces | **78** (one per concejo) |
| Sea zones / wasteland | 3-5 / 6-12 large border blobs |
| Map size | ~2560 x 1280 px at ~100 m/pixel (Asturias ~216 x 87 km); smallest concejo (Norena, 5.7 km2) = ~570 px |
| Effort | Pipeline is automatable; map to first boot ~2-4 weeks with fast feedback loops; content is the long part |

## Milestones

- **M0 Repo and decisions** - done when the repo exists, tooling installed, D1-D4 answered.
- **M1 Data locked** - authoritative settlement list + boundaries + elevation downloaded.
- **M2 Province plan frozen** - every province has an ID, name, concejo/parroquia source, area, region.
- **M3 Bootable map** - game launches, you see the Asturias shape and can click provinces. Ugly is fine.
- **M4 Playable sandbox** - one country, history files, can run 1444-style ticks without errors.
- **M5 Content alpha** - ideas, missions, events, flavour, localisation, balance pass 1.
- **M6 Release 1.0** - polish, Workshop page, changelog.

## Phase 0 - Foundations (1 week)

- [ ] Pick final name, licence (suggest MIT for code/data, CC BY-SA for text), and target EU4 version (1.37.x - confirm current).
- [ ] Answer D1-D4 (start date, playable nations, scale of dev, tone/historicity).
- [ ] Install: Git + Git LFS, QGIS, Python 3.11+, GDAL, an image editor that can save 8-bit indexed BMP (GIMP/Krita), VS Code (+ Paradox script syntax extension), Notepad++.
- [ ] `git lfs install`; confirm `.gitattributes` tracks bmp/png/dds/tga/psd/tif.
- [ ] Create the local `.mod` pointer file (see `docs/modding-notes.md`) and confirm the empty mod shows in the launcher.
- [ ] Study 2-3 total-conversion mods' file lists (replace_path usage) and the Paradox modding wiki.

## Phase 1 - Data (1-2 weeks) -> M1

- [x] INE 2026 concejo populations loaded: `tools/build_concejos.py`.
- [ ] Still needed: **concejo polygons** (SITPA/IGN), a clean Asturias outline, DEM merged from your .tif tiles (see `docs/dem-merge.md`), the vanilla `.bmp` map files (palettes).
- [ ] Download boundaries: concejos + parroquias (Principado SITPA / SADEI / IGN-CNIG), coastline, rivers, lakes.
- [ ] Download elevation: CNIG MDT05 or MDT25 (Spain DEM) or Copernicus GLO-30; clip to Asturias + margin.
- [ ] Historical layer: concejo/comarca history, 1444-era towns, ports, bridges, abbeys, castles, mines, Camino Primitivo route (feeds flavour + development).
- [ ] Record every source and licence in `data/README.md`.

## Phase 2 - Province plan (1-2 weeks) -> M2

- [ ] Province plan = the 78 concejos; decide whether the largest (Gijon, Oviedo, Siero) get splits later.
- [ ] Decide splits in QGIS: cut big concejos along parroquia boundaries (Gijon, Oviedo, Siero, Mieres, Cangas del Narcea, Tineo, Aller).
- [ ] Merge nothing below ~5 km2 unless forced; keep every province >= ~300 px at map scale.
- [ ] Assign IDs (start at 1; ID 0 is reserved), province names (Asturian/Spanish/Latin variants), areas, regions, sea zones.
- [ ] Define the border wasteland provinces and sea zones; plan adjacency (mountain passes: Pajares, Leitariegos, Tarna, San Isidro).
- [ ] Write `data/processed/provinces_final.csv` (id, name, source geometry, colour, area, region, tradegood, terrain, dev).

## Phase 3 - Map pipeline (2-4 weeks) -> M3

Scripts live in `tools/`; see `docs/map-pipeline.md`.
- [ ] `build_provinces.py`: rasterise final polygons -> `provinces.bmp` (24-bit, unique RGB per province, no 4-way "X" junctions, no stray pixels) + `definition.csv`.
- [ ] `build_heightmap.py`: DEM -> 8-bit `heightmap.bmp` (sea level at the EU4 water threshold).
- [ ] `build_terrain.py`: rule-based terrain (elevation, slope, coast, river valleys) -> indexed `terrain.bmp`; `trees.bmp`.
- [ ] `build_rivers.py`: river lines -> 1-px `rivers.bmp` with the required palette.
- [ ] Colormaps and normal map: start from vanilla-style placeholders, regenerate later.
- [ ] `validate_map.py`: checks image sizes match, colours match `definition.csv`, province pixel counts, island/enclave detection, adjacency sanity.
- [ ] Write `default.map` (max_provinces, sea_starts, lakes, etc.), `adjacencies.csv`, `positions.txt` (city/port/unit placement - start auto-generated at province centroids).
- **Exit test:** game boots, map renders, no errors in the log.

## Phase 4 - Map-dependent definitions (1-2 weeks)

- [ ] `area.txt`, `region.txt`, `superregion.txt`, `continent.txt`, `climate.txt`, terrain definitions.
- [ ] Trade nodes and flows; province-to-node assignment.
- [ ] `common/province_names`, `localisation` for provinces/areas/regions.
- [ ] `replace_path` entries in `descriptor.mod` for everything you fully replace (history/provinces, history/countries, common/trade_nodes, etc.) so vanilla nations do not leak in.

## Phase 5 - History and setup (2-3 weeks) -> M4

- [ ] Province history: owner/controller/culture/religion/dev/trade good/buildings (script from population + importance).
- [ ] Countries: tags, colours, graphics, monarch/ruler lists, advisors, starting armies.
- [ ] Diplomacy, wars, rebels, bookmarks/start screen, defines.
- [ ] Strip vanilla world: culture/religion lists trimmed to what exists; handle vanilla missions/events/decisions that reference deleted provinces.

## Phase 6 - Content (4-8 weeks) -> M5

- [ ] National idea sets, missions trees, events (Reconquista, Covadonga legacy, coal/iron/steel era, emigration to the Americas, etc. depending on D1).
- [ ] Unique mechanics (e.g. concejo autonomy, Camino de Santiago pilgrims, cider/fishing/mining economy).
- [ ] Localisation (English first; Spanish and Asturian after).

## Phase 7 - Art and UI (ongoing, optional)

- [ ] Flags, loading screens, bookmark art, thumbnail (required for Workshop).
- [ ] Hand-polish rivers, coast, terrain; custom city/fort models are out of scope for 1.0.

## Phase 8 - Test and release -> M6

- [ ] Run all-AI 1444-1821 soak tests; fix ahistorical runaways.
- [ ] Balance development, trade, manpower; tune AI behaviour on a tiny map.
- [ ] Workshop upload, README, changelog, issue templates.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Binary map files make merges impossible | Generate from data; commit sources + scripts; Git LFS for outputs |
| Vanilla content crashing on missing provinces/tags | `replace_path` aggressively; boot-test after each phase |
| Province count creep | Freeze at M2; changes need a reason in `docs/decisions.md` |
| Tiny provinces unreadable | Minimum area rule; scale choice (100 m/px) validated in M3 |
| Data licensing | Log every source in `data/README.md`; prefer CNIG (CC BY 4.0) and OSM (ODbL, with attribution) |
| Burnout on art | Pipeline-first; art is Phase 7 and optional |

## Repository layout

```
ROADMAP.md  README.md
data/raw/        untouched downloads (small files committed, big ones via LFS or ignored)
data/processed/  CSVs/GeoJSON derived by scripts
docs/            decisions, province-count analysis, map pipeline, EU4 notes
tools/           Python build/validate scripts
assets/source/   layered art sources (LFS)
mod/asturias_universalis/   the actual mod folder (what EU4 reads)
```

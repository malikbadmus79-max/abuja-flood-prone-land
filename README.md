# Did Abuja Grow Onto Flood-Prone Land?
### Urban growth, flood and heat exposure in the FCT, c.1986–2025

Repository: [github.com/malikbadmus79-max/abuja-flood-prone-land](https://github.com/malikbadmus79-max/abuja-flood-prone-land) ·
Policy brief (PDF): [brief/Abuja_Flood_Prone_Land_Brief.pdf](brief/Abuja_Flood_Prone_Land_Brief.pdf)

## Headline
Did Abuja Grow Onto Flood-Prone Land? Mostly no. Since c.1986 about 23% of the FCT's built-up land has sat on flood-prone terrain, and on buildable land new growth slightly avoided it. But the population grew, so people living on such terrain rose from about 73,000 to 0.77–1.19 million (2025, modelled). Shares are highest in Kwali (about 38%) and Gwagwalada (32–35%); by count, the planned city has the most. The terrain map did no better than settled land at locating reported floods.

## Key findings
1. **Built-up land did not move onto flood-prone terrain.** The share of the FCT's built-up land on flood-prone terrain
   stayed at about 23% from c.1986 to 2025.
   On developable land (slope < 15 %, not water, not protected, not yet built) the FCT growth ratio on flood-prone terrain is 0.81–0.89 in every era, and the 2 km block-bootstrap interval excludes 1 in every era (lowest lower bound 0.75, highest upper bound 0.94): on buildable land, growth slightly avoided flood-prone terrain. This partly reflects the slope mask: removing steep land, which is rarely flood-prone, raises the denominator's flood share (from 24 % to 28 %); with a 20 % slope mask the ratio is 0.84–0.91, and on all land 0.93–1.00.
2. **People on flood-prone terrain rose because the population grew.** People living on such terrain rose from about
   73,000 to 0.77–1.19 million (2025, modelled). The rise came mostly from population growth, not from people settling
   more on flood-prone terrain.
3. **By count, the planned city has the most people on flood-prone terrain:** the approximate planned city (Federal
   Capital City, FCC-A) has about 192,000 (GHS-POP) to 323,000 (WorldPop) people on it, more than the rest of AMAC or any
   other council (central variant, 2025). Shares are highest in Kwali (about 38%) and Gwagwalada (32–35%).
   - **Which population share:** people on flood-prone terrain are counted with the *fractional* share (Σ population ×
     flood score ÷ population): 22.7 % of the FCT's people in 2025 (GHS-POP, central; 23.0 % WorldPop). The share living
     in cells with flood score ≥ 0.5 is lower (17.9 %).
4. Kwali is where new building most clearly leaned toward flood-prone terrain (c.1986–2015; holds on most, not all, definitions).
5. **The terrain map did no better than settled land at locating reported floods.** It is a screening layer, not a
   flood forecast or warning.

   > **Flood layer caveat.** The flood zones mark flood-prone terrain; not validated against reported floods (lift 0.91, 0.50–1.25; 12 events). 21 events kept; 12 held-out events tested; 17 checked against radar. See docs/archive/04_validation.md.

## Figures
![Share of built-up land on flood-prone terrain vs share of all land, c.1986–2025](figures/publication/b_share_built_on_flood_prone_16x9.png)

![People living on flood-prone terrain, FCT, c.1986–2025](figures/publication/c_people_on_flood_prone_terrain_16x9.png)

![Share and count of residents on flood-prone terrain by council](figures/publication/e_councils_share_and_count_16x9.png)

All publication figures (16:9 and 4:5, PNG at 2× and SVG) are in [`figures/publication/`](figures/publication/):
built-up area c.1986 vs 2025 (a), the flat share (b), people on flood-prone terrain (c), exposure split by council (d),
councils by share and count (e), Kwali vs FCT growth ratio (f) and the radar check (g).

## Explore
- **Web map:** [`web/`](web/index.html): flood-prone terrain, relative heat hotspots, built-up land c.1986 and 2025,
  council outlines and ward points with people on flood-prone terrain. Published with GitHub Pages at
  https://malikbadmus79-max.github.io/abuja-flood-prone-land/ once the repository is pushed and Pages is enabled
  (`.github/workflows/pages.yml`); to view locally run `python -m http.server -d web` and open http://localhost:8000.
- **Brief:** [brief/Abuja_Flood_Prone_Land_Brief.pdf](brief/Abuja_Flood_Prone_Land_Brief.pdf) (policy brief, 5 pages, December 2026; CC BY-NC-SA 4.0).
- **Methods annex:** [docs/methods_annex.md](docs/methods_annex.md): data, hazard layers, growth, exposure, tests,
  satellite check, ward panel, decision log and limitations in one document.
- **Phase documents (full tables):** [docs/archive/](docs/archive/README.md).
- **Sources, licences and citations:** [docs/sources.md](docs/sources.md). Plan: [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md).
  Literature notes: [docs/literature/notes.md](docs/literature/notes.md).

## How to reproduce
```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Windows path; use .venv/bin on Linux/macOS
# run from the repository root; the full pipeline, phase by phase, is listed under "Phase details" below
.venv/Scripts/python -m src.s49_publication_figures   # figures/publication/ (+ checks.json: label overlaps, sizes, wording)
.venv/Scripts/python -m src.s50_web_data              # web/data/ and web/fonts/
.venv/Scripts/python -m pytest -q
```
Raw downloads (`data/raw/`) and clipped layers (`data/interim/`) are git-ignored; every download is logged in
`docs/download_log.csv`. Flood v2 is frozen (`data/processed/flood_v2_sha256.csv`).

## Limitations
- **No skill against reported city floods.** Against the reported flood events the flood map does no better than
  settled land in general (lift 0.91, 0.50–1.25; 12 events): reported places sit *higher* above drainage than typical
  settled land. Urban flooding (drains, culverts, run-off from paved land) is therefore probably under-represented, and
  exposure in the city is probably understated.
- **Static terrain.** The terrain is FABDEM (Copernicus DEM, acquired 2011–2015). Later grading, filling, canals and
  culverts are not in it, and the same terrain is used for every era.
- **Projected population.** The 2025 population is modelled (GHS-POP 2025 is a projection; WorldPop R2025A is modelled
  too), and the two products disagree on the FCT total by about 1.8 million.
- **Relative heat.** Heat is relative land-surface temperature (hotter or cooler than other settled land in the FCT),
  not air temperature or heat stress. Kwali's heat lead does not survive the elevation check: on elevation-adjusted
  heat it drops to third (GHS-POP) or fourth (WorldPop) place (docs/archive/03_exposure.md, section 5).

## History-rewrite note
Git history was rewritten four times on 17 Dec 2026, before the first push, to remove a victim's name, one missing person's personal details, the URL of an article that names that person, and one file whose licence terms conflicted (OSM road geometry joined to flood scores). Old and new commit hashes are listed under [History rewrite](#history-rewrite) below.

## Licences
- **All flood-derived outputs inherit FABDEM's CC BY-NC-SA 4.0** (non-commercial, attribution, share-alike): every flood
  column in `data/processed/` (including ward rows and the road section table), every figure showing flood zones or
  flood-based counts, and any layer carrying flood scores. No GeoJSON with flood scores is published.
- Ward rows also carry GRID3's CC BY-SA 4.0; road tables credit © OpenStreetMap contributors (ODbL 1.0).
- **Ward maps (Phase 5b decision).** GRID3 ward polygons (CC BY-SA 4.0) and FABDEM-derived values (CC BY-NC-SA 4.0)
  carry two different share-alike terms and are not combined in one published map. Public ward-level outputs are
  tables (no geometry) or maps with one point per ward over geoBoundaries council outlines (CC BY 4.0). No CC BY ward
  boundary was found: geoBoundaries has no Nigeria ADM3 (checked 17 Dec 2026). See `docs/sources.md`, section 16e.
- Outputs using Copernicus EMS GFM (Phase 5 satellite check) carry the notice "Contains modified Copernicus Emergency
  Management Service information 2026" (GFM terms of service read 17 Dec 2026; see `docs/sources.md`, section 16d-1).
- Details and citations: [`docs/sources.md`](docs/sources.md), section 16b.
- **Web map (Phase 6a).** `web/data/` carries the same terms: the flood-prone overlay and the ward numbers are
  FABDEM-derived (CC BY-NC-SA 4.0); ward names and label positions are GRID3 (CC BY-SA 4.0), shown as points only;
  council outlines are geoBoundaries (CC BY 4.0). The overlay is an image of the screening layer; no flood scores are
  published as data. Font: Source Sans 3 (SIL OFL 1.1, `assets/fonts/LICENSE.md`).

---

# Phase details
The material below records each phase: results blocks, reproduction commands and fixes. The
[methods annex](docs/methods_annex.md) gives the same story as one readable document.

## Phase 5 results (generated)
<!-- phase5:start -->
**Phase 5 results** (details in [docs/archive/05_satellite_check.md](docs/archive/05_satellite_check.md) and [docs/archive/05_panel.md](docs/archive/05_panel.md)):
- Satellite radar (rural river valleys only) saw flooding mostly where the map marks flood-prone terrain, but both rely on height above drainage, so this is consistent with the map, not an independent test.
- *Satellite check (pre-registered; radar, rural river valleys only):* flood v2 (fluvial or pluvial): agrees with observed flooding (consistent with; not separable from terrain) (enrichment 1.66, 1.58–1.71); fluvial alone: agrees with observed flooding (consistent with; not separable from terrain) (enrichment 1.83, 1.74–1.89); pluvial alone: agrees with observed flooding (enrichment 2.32, 2.01–2.56). 97 % of radar-flooded cells lie in flood v2 (highest possible enrichment 1.71). Radar cannot see floods in built-up areas, under trees or short flash floods.
- *Post-hoc terrain control (Phase 5b, not pre-registered):* GFM itself uses height above drainage (HAND) to decide where flooding can be detected, and flood v2's fluvial zone is a HAND threshold, so the agreement of flood v2 and its fluvial zone cannot be separated from terrain: 97 % of radar-flooded cells lie where flood v2 covers all land (HAND < 5 m). The few radar-flooded cells above HAND 5 m (175, too few to test) fall in flood v2 *less* often than expected (HAND-stratified enrichment 0.43, 0.00–0.61; descriptive). Compared within HAND bands, the pluvial zone still agrees (HAND-stratified enrichment 1.83, 1.52–2.16). This is a different test from the pre-registered enrichments above, so its value is not comparable with them.
- *Exposure split, c.1986–2025 (GHS-POP):* FCT: mostly population growth (shift −1.9% of the change); Abaji and Gwagwalada: mixed across variants.
- *Approximate planned city (FCC-A) vs satellite towns:* on developable land its growth ratio is 0.93 (0.87–0.98); interval above 1: Kwali.
- *Ward indicator panel (no composite index):* each column is read on its own; docs/archive/05_panel.md, section 3, lists the wards that are 'high' column by column. Wards are not ranked by a count of columns.
<!-- phase5:end -->

## History rewrite
Git history was rewritten four times on 17 Dec 2026, before the first push. First rewrite: a source URL that named a flood victim was removed. Second rewrite (Phase 5c): one missing person's personal details, a street and a nearby landmark were replaced by "one person missing" and "(withheld)" in every commit. Third rewrite: the URL of the article that names the missing person, and its headline, were removed from every commit (the URL is held privately). Fourth rewrite (pre-push): the file data/processed/exposure_major_roads_flood.geojson, deleted in Phase 3b because it joined OSM road geometry (ODbL) to FABDEM-derived flood scores (CC BY-NC-SA 4.0), was removed from every commit. Commit hashes from Phase 3 onward changed (plan commit b0a7e2a, then 3ccf221, then 1d47b25, then 8274c32, is now ff71c8a); the plan commit still contains only the plan file, and the plan block is byte-identical.

| Commit | Original hash | After first rewrite | After second rewrite | After third rewrite | Current hash |
|---|---|---|---|---|---|
| Phase 3: exposure of people, schools, clinics and roads | `bf1505c` | `bf1505c` | `bf1505c` | `bf1505c` | `d806425` |
| Phase 4: validation against reported flood events | `4b85da9` | `30b4f2d` | `7cd4b5c` | `3150972` | `a9648c4` |
| Phase 3b: peer-review revisions | `b64cc0c` | `6a10338` | `9b9857c` | `7b0c1b0` | `e4085ed` |
| Phase 4b: post-hoc layer validation | `ad6dec6` | `6757805` | `bb60442` | `afdc299` | `b6ddd01` |
| Phase 4c: second peer-review fixes | `4bc654e` | `9acb7cd` | `da16c92` | `4b09217` | `ee8d47a` |
| Phase 5 plan: satellite flood check | `b0a7e2a` | `3ccf221` | `1d47b25` | `8274c32` | `ff71c8a` |
| Phase 5: satellite check, exposure split, ward panel | `f5fee55` | `33adcf2` | `98be3fc` | `2787375` | `1a7187d` |
| Record history rewrite, confirm GFM licence, add CEMS caveat | — | `b558084` | `4cdac57` | `8c0094f` | `4fd1e2e` |
| Phase 5b: pre-publication fixes | — | `83f2551` | `388c99e` | `f82d551` | `71a5007` |
| Phase 5c: final pre-publication fixes | — | — | `2a48b9d` | `340a319` | `9b2b3d6` |
| Hold the missing-person article URL privately; neutral citation | — | — | — | `dd62931` | `83402e8` |
| Phase 6a: publication figures, web map, README, methods annex | — | — | — | `809b373` | `802f10d` |
| Prepare first push to github.com/malikbadmus79-max/abuja-flood-prone-land | — | — | — | `7635343` | `5345678` |
| Brief: Kwali heading uses the approved wording | — | — | — | `6197c45` | `09e89dc` |

## Status
Done: Phase 0 (setup, data inventory, literature check), Phases 1 and 1b (flood and heat hazard layers), Phase 2 (urban growth by decade), Phase 3 (present-day exposure), Phase 3b (first peer-review revisions), Phase 4 (validation against reported flood events), Phase 4b (fluvial and pluvial layers validated separately, post-hoc), Phase 4c (second peer-review revisions), Phase 5 (independent satellite check, exposure split, planned city vs satellite towns, ward indicator panel), Phases 5b and 5c (pre-publication fixes) and Phase 6a (publication figures, web map, README, methods annex). Phase documents moved to `docs/archive/` in Phase 6a.

## Reproduce Phase 0
```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Windows path; use .venv/bin on Linux/macOS
# run from the repository root so that `src` is importable
.venv/Scripts/python -m src.s01_boundaries      # FCT, area councils, wards, 5 km buffer
.venv/Scripts/python -m src.s02_ghsl            # GHS-BUILT-S + GHS-POP, 1975-2030
.venv/Scripts/python -m src.s03_worldpop        # WorldPop 2020, 2025
.venv/Scripts/python -m src.s04_aqueduct        # Aqueduct riverine (window reads)
.venv/Scripts/python -m src.s05_dem             # Copernicus DEM GLO-30
.venv/Scripts/python -m src.s06_landsat_inventory && .venv/Scripts/python -m src.s06_landsat_inventory all
.venv/Scripts/python -m src.s07_services        # GRID3 health, schools, settlement extents
.venv/Scripts/python -m src.s08_roads           # OSM roads (HOT Raw Data API)
.venv/Scripts/python -m src.s09_inventory       # inventory CSVs + quick-look PNGs
.venv/Scripts/python -m src.s10_sources_table   # refresh file table in docs/sources.md
.venv/Scripts/python -m pytest -q
```

## Reproduce Phase 1
```bash
.venv/Scripts/python -m src.s08_roads waterways   # OSM waterways (stream-threshold check)
.venv/Scripts/python -m src.s11_flood_hand        # DEM routing, HAND, flood zones (30 m)
.venv/Scripts/python -m src.s12_flood_score       # Aqueduct overlays, 100 m flood scores
.venv/Scripts/python -m src.s13_heat_lst          # Landsat surface heat, hotspots, trend (slow: ~1-2 h)
.venv/Scripts/python -m src.s14_future_heat       # CCKP CMIP6 hot days > 35 C
.venv/Scripts/python -m src.s15_nihsa_afo         # needs the manually downloaded NIHSA PDF
.venv/Scripts/python -m src.s16_sanity_places     # sanity check of known flood places
.venv/Scripts/python -m src.s17_phase1_summary    # shares table + figures/phase1/
.venv/Scripts/python -m pytest -q
```
Raw downloads go to `data/raw/` and clipped layers to `data/interim/`. Both are git-ignored. Every download is
logged in `docs/download_log.csv`.

## Reproduce Phase 1b (flood v2, heat v2)
```bash
.venv/Scripts/python -m src.s18_fct_flood_guide   # secondary FCT flood guide (NIHSA AFO 2026 summary) -> CSV with page refs
.venv/Scripts/python -m src.s19_fabdem            # FABDEM V1-2 tiles (range requests, 30 s apart)
.venv/Scripts/python -m src.s16_sanity_places     # sanity places (Trademore re-geocoded)
.venv/Scripts/python -m src.s20_flood_v2          # FABDEM HAND + pluvial (TWI, sinks), flood score v2, comparisons
.venv/Scripts/python -m src.s22_modis_night       # MODIS night LST, dry-season composites (resumable, per season)
.venv/Scripts/python -m src.s23_heat_v2           # urban day heat, night heat, urban-rural contrasts, heat score v2
.venv/Scripts/python -m src.s21_phase1b_figures   # figures/phase1b/
.venv/Scripts/python -m pytest -q
```
FABDEM and everything derived from it are CC BY-NC-SA 4.0 (non-commercial).

## Reproduce Phase 2 (growth by decade)
```bash
.venv/Scripts/python -m src.s24_ndvi              # Landsat dry-season NDVI composites c.1986/2001/2014/2024 (resumable)
.venv/Scripts/python -m src.s25_growth            # GHSL built-up by era, growth ratios on flood-prone terrain, population in flood zones, FCC cross-check
.venv/Scripts/python -m src.s26_green_cover       # vegetation cover by epoch and change (approximate)
.venv/Scripts/python -m src.s27_phase2_figures    # figures/phase2/ and timelapse frames
.venv/Scripts/python -m pytest -q
```
The historical analysis uses flood v2 only. Heat is present-day exposure only and is not used for the past.

## Reproduce Phase 3 (present-day exposure)
```bash
.venv/Scripts/python -m src.s28_exposure          # people, schools, health facilities, roads in flood / heat zones; baselines
.venv/Scripts/python -m src.s29_phase3_figures    # figures/phase3/
.venv/Scripts/python -m src.s30_exposure_doc      # docs/03_exposure.md (tables generated from the CSVs)
.venv/Scripts/python -m pytest -q
```
Needs the Phase 1b flood and heat v2 rasters and the Phase 2 population grids (`data/interim/growth/pop_*_2025_g100.tif`).
Road outputs are derived from OpenStreetMap: © OpenStreetMap contributors, ODbL 1.0. The road section geometry is kept
local (`data/interim/roads/`, git-ignored) because it combines OSM geometry with FABDEM-derived flood scores (see Licences).

## Reproduce Phase 4 (validation against reported flood events)
```bash
.venv/Scripts/python -m src.s31_osm_named         # OSM named points / polygons gazetteer (HOT Raw Data API, resumable)
.venv/Scripts/python -m src.s32_flood_events      # event log: data/processed/flood_events*.csv (hand-coded from the sources)
.venv/Scripts/python -m src.s33_validation        # hit rates, settled share, random baselines, bootstrap, breakdowns, misses
.venv/Scripts/python -m src.s34_kutunku           # Kutunku spot check (Sentinel-2 via Planetary Computer, ward window only)
.venv/Scripts/python -m src.s35_phase4_figures    # figures/phase4/
.venv/Scripts/python -m src.s36_validation_doc    # docs/04_validation.md (tables generated from the CSVs)
.venv/Scripts/python -m pytest -q
```
The event rows, quotes and source URLs are written out in `src/s32_flood_events.py`. Each was read on the source page
in December 2026; pages that refused access are listed and were not used. Outputs: `data/processed/validation/`.
Headline: flood score v2 central, zone within 250 m, places used in tuning (Phase 1b sanity places) left out.

## Reproduce Phase 3b (peer-review revisions)
```bash
.venv/Scripts/python -m src.s28_exposure          # facility heat denominator, FDR / FCR statuses, jitter, coverage, road sections
.venv/Scripts/python -m src.s37_heat_elevation    # heat vs elevation and built density; elevation-adjusted and within-council hotspots
.venv/Scripts/python -m src.s38_growth_variants   # developable-land denominators, no-Aqueduct runs, spatial block bootstrap (slow)
.venv/Scripts/python -m src.s26_green_cover       # NDVI 2014-24 direction table, restricted rank test
.venv/Scripts/python -c "import src.s25_growth as g; g.growth_tables()"   # consistent direction / material flags
.venv/Scripts/python -m src.s27_phase2_figures    # figures/phase2/
.venv/Scripts/python -m src.s29_phase3_figures    # figures/phase3/
.venv/Scripts/python -m src.s30_exposure_doc      # docs/03_exposure.md
.venv/Scripts/python -m src.s39_growth_doc        # generated Phase 3b section of docs/02_growth.md
.venv/Scripts/python -m src.s36_validation_doc    # docs/04_validation.md, incl. the frozen flood v2 SHA-256 hashes
.venv/Scripts/python -m pytest -q
```
The flood v2 layer is frozen: Phase 3b reads it and does not change it (`data/processed/flood_v2_sha256.csv`).

## Reproduce Phase 4b (post-hoc: fluvial and pluvial layers validated separately)
```bash
.venv/Scripts/python -m src.s40_validation_layers # layer hit rates / lift / power / AUC, hand-coded flood type per event row
.venv/Scripts/python -m src.s36_validation_doc    # docs/04_validation.md section 4b and revised summary
.venv/Scripts/python -m pytest -q tests/test_phase4b.py
```
Decided after the Phase 4 results were seen, so every result is post-hoc. Result: neither layer does better than
ordinary settled land, so the earlier note that the fluvial layer "separates hits from misses" is withdrawn
(docs/04_validation.md, section 4b; numbers re-run at event level in Phase 4c).

## Reproduce Phase 4c (second peer-review revisions)
```bash
.venv/Scripts/python -m src.s32_flood_events      # event log clean-up (rules R1-R8, status per row) + crossings snapped (sensitivity)
.venv/Scripts/python -m src.s33_validation        # event-level primary analysis, Wilson intervals, main radius 250 m / street 100 m, reach, snapping
.venv/Scripts/python -m src.s40_validation_layers # Phase 4b at event level, flood types recoded, power with n = events
.venv/Scripts/python -m src.s35_phase4_figures    # figures/phase4/, incl. threshold_free.png
.venv/Scripts/python -m src.s41_facility_heat_block   # facility heat: 2 km block randomisation, built-density-matched baseline
.venv/Scripts/python -m src.s30_exposure_doc      # docs/03_exposure.md
.venv/Scripts/python -m src.s39_growth_doc        # docs/02_growth.md (caveat block and section 3b)
.venv/Scripts/python -m src.s36_validation_doc    # docs/04_validation.md
.venv/Scripts/python -m pytest -q
```
The standard caveat and the growth sentence are generated by `src/caveats.py` from the CSVs; `tests/test_phase4c.py`
checks that this README and docs 02-04 carry the current text. Flood v2 stays frozen.

## Reproduce Phase 5 (satellite check, exposure split, towns, ward panel)
```bash
# the test plan in docs/archive/05_satellite_check.md was committed alone (ff71c8a; was b0a7e2a, then 3ccf221, then 1d47b25, then 8274c32, see "History rewrite" below) before any flood pixel was downloaded
.venv/Scripts/python -m src.s42_gfm               # Copernicus GFM flood extents (public STAC, window reads; ~1-2 h), per-day masks
.venv/Scripts/python -m src.s45_satellite_check   # pre-registered test: enrichment by layer, block bootstrap, verdicts
.venv/Scripts/python -m src.s41_facility_heat_block   # facility heat AND flood tests with the 2 km block randomisation
.venv/Scripts/python -m src.s43_split_towns       # exposure split (growth vs shift); planned city vs satellite towns
.venv/Scripts/python -m src.s44_ward_panel        # ward indicator panel (no composite index) + data dictionary
.venv/Scripts/python -m src.s46_phase5_figures    # figures/phase5/
.venv/Scripts/python -m src.s30_exposure_doc      # docs/03_exposure.md (flood block test added)
.venv/Scripts/python -m src.s47_phase5_doc        # docs/05_panel.md, results section of docs/05_satellite_check.md, README block
.venv/Scripts/python -m pytest -q
```
GFM data: "Contains modified Copernicus Emergency Management Service information 2026". The ward panel keeps ward
identifiers (GRID3, CC BY-SA 4.0), heat columns and flood-derived columns (FABDEM, CC BY-NC-SA 4.0) in separate blocks;
see `data/processed/ward_panel_dictionary.csv`. Flood v2 stays frozen.

CEMS data are for information only and are not an early warning; flood-prone terrain in this project is a screening layer, not a forecast or warning.

**Internal only:** `figures/phase5/ward_high_columns_map.png` is not for public outputs. Counting the columns on which a
ward is "high" acts as a composite index, which this project does not publish.

## Phase 5b (pre-publication fixes)
```bash
.venv/Scripts/python -m src.s48_satellite_hand_control   # POST-HOC: satellite check with a terrain (HAND) control
.venv/Scripts/python -m src.s32_flood_events      # event log (one event's personal details withheld)
.venv/Scripts/python -m src.s33_validation        # validation tables (numbers unchanged)
.venv/Scripts/python -m src.s40_validation_layers
.venv/Scripts/python -c "from src.s43_split_towns import update_areas; update_areas()"   # unit areas from polygons
.venv/Scripts/python -c "from src.s29_phase3_figures import fig_wards; fig_wards()"     # ward map as points
.venv/Scripts/python -c "from src.s34_kutunku import redraw; redraw()"                  # Kutunku figure from cached scenes
.venv/Scripts/python -m src.s46_phase5_figures fig_wards fig_split
.venv/Scripts/python -c "from src.s27_phase2_figures import fig_ratio; fig_ratio()"
.venv/Scripts/python -m src.s39_growth_doc; .venv/Scripts/python -m src.s30_exposure_doc
.venv/Scripts/python -m src.s36_validation_doc; .venv/Scripts/python -m src.s47_phase5_doc
.venv/Scripts/python -m pytest -q
```
- **Satellite check and terrain (post-hoc).** GFM's Exclusion Mask includes a HAND-based sub-layer (HAND ≥ 10 m marked
  "not flood-prone"), and flood v2's fluvial zone is a HAND threshold. Within HAND bands, only the pluvial zone can be
  tested, and it still agrees with radar-observed flooding; for flood v2 and its fluvial zone, the agreement cannot be
  separated from terrain. Details: docs/05_satellite_check.md, "Post-hoc: terrain (HAND) control".
- **Personal details.** One event row gave a missing person's personal details, a street and a nearby landmark. These are
  withheld ("one person missing"; "Gwagwalada town (street withheld)"); the geocoded point and every result are
  unchanged. `tests/test_phase5b.py` fails if victims' ages or names appear.
- **One area per unit.** Unit areas are polygon areas clipped to the FCT (Federal Capital City, FCC-A: 334.2 km²).
- **One start label:** "c.1986" (the GHSL 1985 epoch) everywhere in text and figures.

## Phase 5c (final pre-publication fixes)
```bash
.venv/Scripts/python -c "from src.s27_phase2_figures import fig_ratio; fig_ratio()"     # growth_ratio_flood_prone.png (developable panel added)
.venv/Scripts/python -c "from src.s29_phase3_figures import fig_wards; fig_wards()"
.venv/Scripts/python -c "from src.s34_kutunku import redraw; redraw()"                  # event points rounded to ~100 m
.venv/Scripts/python -m src.s46_phase5_figures fig_wards fig_satellite
.venv/Scripts/python -m src.s39_growth_doc; .venv/Scripts/python -m src.s30_exposure_doc
.venv/Scripts/python -m src.s36_validation_doc; .venv/Scripts/python -m src.s47_phase5_doc
.venv/Scripts/python -m pytest -q
```
- **Renamed:** "Did Abuja Grow Onto Flood-Prone Land?" (new title, Phase 5c); the growth figure is now
  `figures/phase2/growth_ratio_flood_prone.png`. CSV names (`growth_into_risk_*.csv`) are kept so scripts and tests
  still find them.
- **Radar wording:** every pre-registered "agrees" for flood v2 and its fluvial zone is followed by "(consistent with;
  not separable from terrain)". No numbers changed.
- **Ward panel:** no ranking by the number of "high" columns in public text; docs/05_panel.md lists "high" wards column
  by column.
- **Facility tests:** binomial statuses in docs/03_exposure.md, section 4, are labelled as superseded by the block test.
- **Missing-person report:** cited in public docs as "Daily Trust, 10 September 2026, report on flooding in Abuja and
  Abia". Its URL is held privately in `data/private/event_urls.csv` (git-ignored) and was removed from every tracked
  file and from git history (`docs/sources.md`, section 16f). Event points in public figures are rounded to 3 decimals of a degree.
  The analysis keeps the exact geocoded point: rounding it would change the threshold-free validation results.
- **Second history rewrite:** the missing person's details, street and landmark were removed from every commit (see
  "History rewrite" below).

## Phase 6a (publication figures, web map, README, methods annex)
```bash
.venv/Scripts/python -m src.s49_publication_figures   # figures/publication/: 7 figures x (16:9, 4:5) x (PNG 2x, SVG) + checks.json
.venv/Scripts/python -m src.s50_web_data              # web/data/ (overlays, councils, ward points, facility counts), web/fonts/
.venv/Scripts/python -m pytest -q tests/test_phase6a.py
```
- Phase documents moved to `docs/archive/`; generators (s30, s36, s39, s47) now write there. Content unchanged.
- New: `docs/methods_annex.md`, `web/` (Leaflet from a CDN, no API keys, no default basemap), `.github/workflows/pages.yml` (not run).

## Framing
The outputs describe exposure to flood-prone terrain and to relative heat; they do not estimate harm or loss, and the flood layer is not validated against reported city floods. Eras are by decade, and no administration is scored.

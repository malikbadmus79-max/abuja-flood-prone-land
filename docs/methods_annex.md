# Methods annex: Did Abuja Grow Onto Flood-Prone Land?
### Urban growth, flood and heat exposure in the FCT, c.1986–2025

Repository: [github.com/malikbadmus79-max/abuja-flood-prone-land](https://github.com/malikbadmus79-max/abuja-flood-prone-land) · Policy brief:
[brief/Abuja_Flood_Prone_Land_Brief.pdf](../brief/Abuja_Flood_Prone_Land_Brief.pdf)

This annex gathers the methods of every phase in one place. Every number is taken from the phase documents in
[`docs/archive/`](archive/README.md), which keep the full tables. Those documents are generated from the CSVs in
`data/processed/`. No new analysis was done for this annex.

**In one sentence.** Since c.1986 about 23% of the FCT's built-up land has sat on flood-prone terrain. On buildable
land, new growth slightly avoided it. The population grew, so people living on such terrain rose from about 73,000 to
0.77–1.19 million (2025, modelled). The terrain map did no better than settled land at locating reported floods.

**Flood-prone terrain is a screening layer.** It is built from terrain only. It is not a flood forecast or warning, and
it is not a measure of harm or loss.

---

## 1. Data

Full citations, licences and access dates are in [`docs/sources.md`](sources.md). The download log is in
`docs/download_log.csv`.

| Theme | Data | Used for | Licence |
|---|---|---|---|
| Boundaries | geoBoundaries ADM1/ADM2 (FCT, six area councils); GRID3 NGA operational wards v4.0 (62 wards) | units of analysis; council outlines on maps; ward label positions | geoBoundaries CC BY 4.0; GRID3 wards CC BY-SA 4.0 |
| Terrain | FABDEM V1-2 (bare-earth Copernicus DEM, 30 m; elevation from 2011–2015) | flood-prone terrain, slope | **CC BY-NC-SA 4.0** |
| Terrain (Phase 1 only) | Copernicus DEM GLO-30 | first flood layer, later replaced | Copernicus DEM licence (free use with attribution) |
| River flooding | WRI Aqueduct Floods v2, riverine RP100 | overlay in the flood score | CC BY 4.0 |
| Permanent water | JRC Global Surface Water occurrence | water mask | EC JRC/Google |
| Built-up land | GHSL GHS-BUILT-S R2023A, 1975–2030 (2025 and 2030 are projections) | growth by decade | © European Union, CC BY 4.0 |
| Population | GHS-POP R2023A (every 5 years); WorldPop Global2 R2025A (2020, 2025) | people on flood-prone terrain | © European Union, CC BY 4.0; WorldPop CC BY 4.0 |
| Heat | Landsat Collection 2 surface temperature (26 dry-season scenes); MODIS MOD11A2/MYD11A2 night temperature (13 seasons) | relative heat | Landsat: public domain (USGS); MODIS: NASA, no restrictions on use |
| Services | GRID3 health facilities v4.0; GRID3 education facilities | schools and health facilities | CC BY 4.0 |
| Roads, protected areas | OpenStreetMap (HOT Raw Data API) | road exposure; developable-land mask | © OpenStreetMap contributors, ODbL 1.0 |
| Reported floods | news reports and agency statements (12 publishers) | test of the flood map | cited per row in the event log |
| Radar flood maps | Copernicus EMS Global Flood Monitoring (Sentinel-1), five rainy seasons 2020–2026 | satellite check | "Contains modified Copernicus Emergency Management Service information 2026" |

All work is on a 100 m grid and a 30 m grid in UTM zone 32N (EPSG:32632), covering the FCT plus a 5 km buffer.

## 2. Hazard layers

### Flood-prone terrain (flood v2)
Details: [`archive/01b_revisions.md`](archive/01b_revisions.md), which replaces the Phase 1 layer in
[`archive/01_hazards.md`](archive/01_hazards.md).

- **Fluvial zone.**
  - Height above nearest drainage (HAND) from FABDEM.
  - Streams draining at least 1 km². This threshold matches OSM rivers (recall 0.96) and streams (0.80).
  - Zones at HAND ≤ 2 / **5** / 10 m (low / **central** / high).
- **Pluvial zone.**
  - Topographic wetness index (TWI) in the top 5 / **10** / 20 % of FCT land cells, or a depression at least 0.5 m deep.
  - Depressions cover only 0.41 % of the FCT, so the zone is almost entirely TWI.
  - Its FCT share is fixed by the percentile, so only where it falls carries information.
- **Flood v2** = fluvial OR pluvial at 30 m, with permanent water removed. The three variants are nested.
- **Flood score v2** (100 m) = the share of 30 m cells in flood v2, set to 1 where Aqueduct RP100 is wet.
- **Flood-prone terrain on maps** = flood score v2 ≥ 0.5 (central). People are counted with the fractional score
  instead (section 4).
- **Frozen.** The layer has not changed since Phase 3b. Its SHA-256 hashes are in `data/processed/flood_v2_sha256.csv`
  and are checked by the tests.

### Relative heat (heat v2)
- **Settled land** = GHS-BUILT-S 2020 ≥ 1,000 m² per 100 m cell (551 km², 7.2 % of the FCT).
- **Day heat.** Landsat land-surface temperature (LST) relative to the median of settled FCT cells. Averaged over 13
  dry seasons.
- **Night heat.** MODIS night LST relative to the FCT median. Dry-season composites, 13 seasons.
- **Heat score v2** = the mean of the day and night percentile ranks among settled cells.
- **Relative heat hotspots** = the top 10 / **20** / 30 % of settled cells.
- This is relative land-surface temperature: hotter or cooler than other settled land in the FCT. It is not air
  temperature or heat stress, and it is not back-cast to past decades.

## 3. Growth by decade

Details: [`archive/02_growth.md`](archive/02_growth.md).

### Method
- **Built-up cell:** at least 10 % built surface in a 100 m cell; variants 5 % and 20 %.
- **Epochs:** GHSL 1985, 1995, 2005, 2015 and 2025, labelled c.1986 … 2025. GHSL 2025 is a projection.
- **Growth ratio on flood-prone terrain** = the share of new built-up land on flood-prone terrain ÷ the same share for
  the reference land in the same unit.
  - Above 1: new building leaned toward flood-prone terrain.
  - Below 1: it leaned away.
- **Reference land.**
  - All land (Phase 2).
  - Developable land (Phase 3b, the main result): slope < 15 % from FABDEM, not water (JRC GSW), not in OSM protected
    areas, not yet built at the era start.
  - Variants: slope < 20 %, within 1 or 2 km of existing building, and without the Aqueduct overlay.
- **Checks on each ratio.**
  - Consistent direction across 9 variants (3 built-up thresholds × 3 flood variants).
  - Material (all 9 outside 0.9–1.1).
  - Holds under every reference-land variant.
  - A 2 km spatial block bootstrap (2,000 resamples, seed 42).

### Results
- **The share of built-up land on flood-prone terrain is flat at 23–24 %** (central), from c.1986 to 2025.
- **FCT, developable land:** the growth ratio is 0.81–0.89 in every era. The 2 km block-bootstrap interval excludes 1
  in every era (lowest lower bound 0.75, highest upper bound 0.94): on buildable land, growth slightly avoided
  flood-prone terrain.
  - This partly reflects the slope mask. Removing steep land, which is rarely flood-prone, raises the flood share of
    the reference land from 24 % to 28 %.
  - With a 20 % slope mask the ratio is 0.84–0.91; on all land it is 0.93–1.00.
- **Kwali** is where new building most clearly leaned toward flood-prone terrain (c.1986–2015; holds on most, not all,
  definitions). No council result holds under every definition, so none is reported as a firm finding.
- **People on flood-prone terrain rose** from about 73,000 (GHS-POP, c.1986) to 0.77–1.19 million (2025, modelled;
  GHS-POP central to WorldPop high). This is because the population grew, not because the share rose (section 6).

## 4. Present-day exposure

Details: [`archive/03_exposure.md`](archive/03_exposure.md).

- **People.**
  - Estimated people on flood-prone terrain = Σ population × flood score v2. This is a *fractional* share: a cell with
    score 0.4 counts 40 % of its people.
  - FCT, 2025, central: 22.7 % (GHS-POP) and 23.0 % (WorldPop). The share living in cells with score ≥ 0.5 is lower
    (17.9 %).
  - Shares are highest in Kwali (about 38%) and Gwagwalada (32–35%). By count, the planned city has the most: about
    192,000 (GHS-POP) to 323,000 (WorldPop).
- **Schools and health facilities.**
  - A facility counts as on flood-prone terrain when its point falls in a 100 m cell with flood score v2 ≥ 0.5.
    Variants: a 100 m buffer, and a jitter test for position error.
  - FCT, central: 182 of 1,234 schools and 124 of 676 health facilities.
  - Compared with settled land using a 2 km block randomisation, FCT schools show no finding vs settled land. AMAC
    schools are under-exposed.
  - Facilities are reported as council counts only; no facility is named in public outputs.
- **Roads.** OSM road length in flood zones, by council. Road section geometry stays local because it combines OSM
  geometry with FABDEM-derived values.
- **Heat and elevation.** Part of the heat pattern is low ground. Kwali's heat lead does not survive the elevation check.

## 5. Testing the map against reported floods

Details: [`archive/04_validation.md`](archive/04_validation.md).

**Events.**
- Reported flood events were read from 12 publishers and agency statements, 2014–2026.
- After clean-up rules R1–R8, **21 events** are kept. Places used to tune the layer are left out, which leaves
  **12 held-out events** (27 rows) for the test.
- An event is a hit when flood-prone terrain lies within 250 m of the reported place (100 m for street-level places).
  The hit rate is compared with the share of settled land that the same rule would flag.

**Result.**
- Hit rate 59 % (32 %–81 %) against 65 % for settled land: **lift 0.91 (0.50–1.25)**.
- Without any cut-off, reported places are not lower or closer to the zone than population-weighted settled places
  (AUC 0.41 for height above drainage).
- The fluvial and pluvial layers tested separately (post-hoc) do no better.

**What it means.** The terrain map did no better than settled land at locating reported floods. Reported places sit
higher above drainage than typical settled land, so urban flooding (drains, culverts, run-off) is probably
under-represented. With 12 events the test is weak: the smallest lift it could detect is 1.52. This is no evidence of
skill, not evidence that skill is absent.

**Radar comparison.** **17** of the logged events (those with a full date from 2015 onward) were checked against radar.
Radar saw no flooding near any of them, because it cannot see most built-up land.

## 6. Satellite check, and the terrain (circularity) control

Details: [`archive/05_satellite_check.md`](archive/05_satellite_check.md).

**Plan.** The test plan was committed on its own before any radar pixel was downloaded (commit ff71c8a; the plan block
is SHA-256 locked). It used Copernicus EMS Global Flood Monitoring (Sentinel-1 radar), five rainy seasons 2020–2026.
The primary area is the rural river valleys of Gwagwalada, Kwali, Abaji and Kuje.

**Metric.** Enrichment = the share of radar-flooded cells inside a layer ÷ the layer's share of the land radar can
observe, with a 2 km block bootstrap.

**Pre-registered result.**
- Flood v2 1.66 (1.58–1.71); fluvial zone 1.83; pluvial zone 2.32.
- 97 % of radar-flooded cells lie on flood-prone terrain. The highest possible enrichment is 1.71.

**Circularity (post-hoc, Phase 5b).**
- GFM's own exclusion mask uses height above drainage (HAND ≥ 10 m is marked "not flood-prone"), and the fluvial zone
  is a HAND threshold.
- 97 % of radar-flooded cells lie at HAND < 5 m, where flood v2 covers all land. So for flood v2 and its fluvial zone the
  agreement **cannot be separated from terrain**.
- Within HAND bands, only the pluvial zone can be tested. It still agrees (HAND-stratified enrichment 1.83, 1.52–2.16),
  but this is a different test from the pre-registered one.

**Reading.** Satellite radar (rural river valleys only) saw flooding mostly where the map marks flood-prone terrain, but
both rely on height above drainage, so this is consistent with the map, not an independent test. Radar cannot see
floods in built-up areas, under trees, or short flash floods.

## 7. Exposure split, planned city, and ward panel

Details: [`archive/05_panel.md`](archive/05_panel.md).

- **Exposure split.**
  - The change in people on flood-prone terrain is split exactly into a growth part (more people at the same share)
    and a shift part (the share changed).
  - FCT, c.1986–2025, GHS-POP: mostly population growth (shift −1.9% of the change). Abaji and Gwagwalada: mixed
    across variants.
- **Planned city vs satellite towns.**
  - The approximate planned city (FCC-A: GRID3 wards City Center 1, Garki 1, Wuse and Gwarinpa; 334.2 km²) is a
    cross-check extent, not an official boundary.
  - On developable land its growth ratio is 0.93 (0.87–0.98). Only Kwali's interval lies above 1.
- **Ward indicator panel.**
  - One row per ward (62 wards), with one column per indicator.
  - Each column is read on its own, with its range and a class (high / medium / low / uncertain).
  - **No composite index.** Columns are not weighted, added or ranked, and wards are not ranked by how many columns
    they are "high" on.
- **Ward maps.** Public maps show one point per ward (a label position) over geoBoundaries council outlines. GRID3 ward
  polygons are never combined with FABDEM-derived values, because the two licences carry different share-alike terms.

## 8. Decision log

| Choice | Alternatives considered | Why |
|---|---|---|
| Bare-earth FABDEM for terrain (flood v2) | Copernicus DEM (a surface model, Phase 1) | Buildings and trees raise a surface model and hide low ground in town; FABDEM removes them. Its licence (CC BY-NC-SA 4.0) is carried by every flood-derived output. |
| Fluvial OR pluvial zone | fluvial only | Height above drainage alone misses water collecting away from streams (hollows, flat wet land); the pluvial proxy adds it. |
| 1 km² stream threshold | 5 km², 25 km² | Matches OSM rivers and streams (recall 0.96 and 0.80), on FABDEM as on the surface model. |
| Low / central / high variants everywhere | one threshold | Shows how much each result depends on the threshold. |
| Fractional population share | count people in cells with score ≥ 0.5 | Uses the 30 m detail inside each 100 m cell; the ≥ 0.5 count (17.9 %) is reported beside it. |
| Two population products | GHS-POP only | They disagree by about 1.8 million for the FCT; both are shown as a range. |
| Developable land as the main reference land | all land | Land nobody could build on (steep hills, water, already built) should not count against growth. The slope effect is reported. |
| 2 km spatial block bootstrap | cell-level intervals | Neighbouring cells are alike, so cell-level intervals would be too narrow. |
| Event-level test with tuning places left out | row-level test; all places | One large event gave 7 rows; places used to tune the layer cannot test it. |
| Pre-registered satellite test | analyse first, then choose a test | Prevents choosing the test after seeing the result. The plan was committed alone. |
| Terrain (HAND) control added post-hoc | report the pre-registered result only | GFM uses HAND itself, so agreement could come from shared terrain; the control is labelled post-hoc. |
| No composite ward index | a weighted score or ranking | A score hides which indicator drives it and invites ranking places. |
| Ward points, not ward polygons, in public maps | GRID3 polygons | Licence compatibility (CC BY-SA vs CC BY-NC-SA). |
| Heat as relative LST, present day only | air temperature; back-casting | The heat layers measure present-day land cover (2014–2026), so they are not applied to past decades. |
| "Flood-prone terrain", "screening layer" wording | other wording | Says what the layer is (terrain) and what it is not (a forecast or warning). |
| Personal details withheld; one source URL held privately | publish all event details | Reports named victims and a missing person; the project needs places, not people. Git history was rewritten (README). |

## 9. Limitations

- **No skill against reported city floods.** Against reported flood events the map does no better than settled land
  (lift 0.91, 0.50–1.25; 12 events). Urban flooding is probably under-represented, and exposure in the city is
  probably understated.
- **Static terrain.** FABDEM's elevation is from 2011–2015. Later grading, filling, canals and culverts are not in it,
  and the same terrain is used for every era.
- **Projected population.** 2025 population is modelled (GHS-POP 2025 is a projection; WorldPop R2025A is modelled
  too). The two products disagree on the FCT total by about 1.8 million.
- **Relative heat.** Hotter or cooler than other settled land in the FCT, not air temperature or heat stress. Kwali's
  heat lead does not survive the elevation check.
- **Radar sees only open land.** The satellite check covers rural river valleys only and is not independent of terrain.
- **Built-up land is modelled.** GHSL 2025 is a projection, and GHSL epochs are approximate (c.1986 = GHSL 1985).
- **Approximate units.** The planned city (FCC-A) is an approximate extent, not an official boundary.

## 10. Where things are

- Publication figures: `figures/publication/` (script `src/s49_publication_figures.py`).
- Web map: `web/` (data built by `src/s50_web_data.py`).
- Phase documents, tables and every number: [`docs/archive/`](archive/README.md).
- Data sources and licences: [`docs/sources.md`](sources.md).

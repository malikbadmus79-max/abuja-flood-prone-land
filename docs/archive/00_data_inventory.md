# 00 — Data inventory (Phase 0)

Built 13 Dec 2026. Numbers come from `data/processed/inventory_rasters.csv` and `inventory_vectors.csv`
(`src/s09_inventory.py`), the Landsat CSVs (`src/s06_landsat_inventory.py`) and `docs/download_log.csv`.
Quick-looks are in `figures/quicklook/`. Licences and citations are in [sources.md](../sources.md).

**Study area.** FCT boundary from geoBoundaries ADM1 (GRID3, 2022): **7,621 km²** (in EPSG:32632). Published
estimates are 7,315–8,000 km². All layers are clipped to the FCT + **5 km** buffer and keep their native CRS and resolution;
nothing has been resampled yet. "FCT coverage" below means the share of the FCT polygon's bounding box inside the
layer's extent, plus the share of FCT cells holding valid (non-nodata) values.

## Summary table

| # | Layer | CRS | Resolution | Date / epoch | Nodata | FCT coverage | Status |
|---|---|---|---|---|---|---|---|
| 1 | FCT boundary, 6 area councils | EPSG:4326 | vector | boundary year 2022 | — | complete | ✅ |
| 2 | Wards (GRID3 v4.0) | EPSG:4326 | vector | v4.0 (2026) | — | 62 wards; 96.8 % of FCT area (see problems) | ✅ ⚠ |
| 3 | GHS-BUILT-S R2023A | ESRI:54009 (Mollweide) | 100 m | 1975–2030, 5-yearly | 65535 (uint16) | bbox 100 %, valid 100 % | ✅ |
| 4a | GHS-POP R2023A | ESRI:54009 | 100 m | 1975–2030, 5-yearly | −200 (float64) | bbox 100 %, valid 100 % | ✅ ⚠ low vs WorldPop |
| 4b | WorldPop R2025A constrained | EPSG:4326 | 3″ (~93 m) | 2020, 2025 | −99999 | bbox 100 %; valid 27.7 % (2020) / 28.7 % (2025): nodata outside settlements by design | ✅ ⚠ alpha |
| 5 | Aqueduct Floods v2, riverine | EPSG:4326 | 30″ (~0.93 km) | baseline (1980) + 2050 RCP4.5/8.5 × 5 GCMs; RP10/25/100 | −9999 | bbox 100 %, valid 99.98 % | ✅ ⚠ coarse |
| 6 | Copernicus DEM GLO-30 | EPSG:4326 (EGM2008 heights) | 1″ (~31 m) | 2011–2015 acquisitions | −32767 | bbox 100 %, valid 100 % | ✅ |
| 7 | Landsat C2 L2 (inventory only) | UTM 32N (native) | 30 m (ST 100 m resampled to 30) | 1984/85–2026/27 dry seasons | — | path/row 189/054 covers ≥ 99.5 % of FCT | ⚠ gap 1991–98 |
| 8 | OSM roads | EPSG:4326 | vector | snapshot 13 Dec 2026 | — | 69,309 of 79,811 segments in FCT | ✅ |
| 9a | GRID3 health facilities v4.0 | EPSG:4326 | points | 2018–2025 | — | 676 of 682 inside FCT | ✅ ⚠ |
| 9b | GRID3 schools | EPSG:4326 | points | 2020 | — | 1,236 inside FCT (1,635 incl. buffer) | ⚠ dated |
| 9c | GRID3 settlement extents v4.1 | EPSG:4326 | polygons | 2016–2025 inputs | — | 44,563 inside FCT (53,786 incl. buffer) | ✅ |

---

## 1–2. Boundaries
- **Source.** geoBoundaries `NGA-ADM1-27671186` and `NGA-ADM2-84004449`, both from GRID3, boundary year 2022.
  The 6 area councils were picked as ADM2 units whose interior point falls inside the FCT. Names:
  Abaji, Bwari, Gwagwalada, Kuje, Kwali, Municipal Area Council (AMAC).
- **Areas (km², EPSG:32632):** AMAC 1,476 · Bwari 1,031 · Gwagwalada 1,037 · Kuje 1,888 · Kwali 1,242 · Abaji 949.
  Together they cover the FCT to within 1 % (test `test_councils_tile_the_fct`).
- **Wards.** GRID3 Operational Wards v4.0, `statecode = 'FC'`: **62 wards** (AMAC 12; the other councils 10 each).
  Each ward's `lga` attribute matches the ADM2 council containing it (62/62).
- **Problems.**
  - Ward polygons cover **7,467 km²**. **242 km² of the FCT (3.2 %) falls in no ward**, and **88 km² of ward area lies outside the FCT**.
    By council, ward-derived areas differ from ADM2 areas (e.g. Abaji 854 vs 949 km²). Ward-level results must state which
    boundary they use, and ward totals will not add up exactly to council totals.
  - Ward-level numbers are *operational* boundaries (GRID3), not gazetted INEC/OSGOF wards.
- Quick-look: `figures/quicklook/boundaries.png`.

## 3. GHS-BUILT-S R2023A (built-up surface)
- 12 epochs (1975–2030, every 5 years), tile R8_C19. Clipped grid: **1,022 × 1,329 cells** at 100 m (Mollweide), uint16,
  nodata 65535. Values are built-up **surface in m² per 100 m cell** (0–10,000), not a binary built/non-built class.
- **Total built-up surface inside the FCT** (sum of cell values; `sum_in_fct`):

| Epoch | km² | Epoch | km² | Epoch | km² |
|---|---|---|---|---|---|
| 1975 | 21.9 | 1995 | 56.3 | 2015 | 170.4 |
| 1980 | 27.0 | 2000 | 75.7 | 2020 | 187.4 |
| 1985 | 34.0 | 2005 | 97.6 | 2025* | 197.7 |
| 1990 | 41.9 | 2010 | 131.9 | 2030* | 204.2 |

  \* 2025 and 2030 are GHSL model projections, not observations. Totals rise every epoch (test `test_ghsl_built_up_never_decreases`).
  Share of FCT cells with any built-up surface: 3.9 % (1975) → 6.6 % (1990) → 15.7 % (2020).
- **Problems.**
  - Epochs before about 2000 are estimated from sparser Landsat data (and the archive gap in section 7 also affects GHSL's inputs), so treat 1975–1995 as indicative. Check them against Landsat at 1986/1990/1999 (and Mahmoud et al. 2016 for the FCC).
  - The epochs are 1985/1990/1995, not 1986/1996. Decade eras will use the nearest epochs (1985→1995, 1995→2005, 2005→2015, 2015→2025*)
    and say so.
  - Mollweide CRS: reproject to a common 100 m UTM 32N grid in Phase 1 (area-preserving resampling of the m² values).
- Quick-look: `figures/quicklook/ghsl_built_s_epochs.png`.

## 4a. GHS-POP R2023A
- 12 epochs, same grid as GHS-BUILT-S (1,022 × 1,329 at 100 m, Mollweide), float64, nodata −200. Residents per cell.
- **Total inside the FCT:** 1975 **0.16 M** · 1985 0.31 M · 1990 0.46 M · 1995 0.67 M · 2000 0.99 M · 2005 1.44 M ·
  2010 1.85 M · 2015 2.32 M · 2020 **2.90 M** · 2025* 3.39 M · 2030* 3.71 M (\* projected).
- Population sits only in cells with built-up surface: non-zero share matches GHS-BUILT-S to 4 decimals.
- **Problems.**
  - **Large disagreement with WorldPop**: 2020 GHS-POP 2.90 M vs WorldPop R2025A 4.65 M (+60 %). People-exposed counts
    will depend heavily on the product. Phase 3 must report both, or justify one and show the other as a sensitivity.
  - GHS-POP is disaggregated from census totals that are old in Nigeria (last census 2006). Growth after 2006 relies on projections.
- Quick-look: `figures/quicklook/ghsl_pop_epochs.png`.

## 4b. WorldPop Global2 R2025A
- 2020 and 2025, constrained (people assigned only to cells mapped as built settlement), 3″ grid (~93 × 92 m at 9° N),
  EPSG:4326, float32, nodata −99999. Clipped grid **1,243 × 1,297 cells**.
- **Total inside the FCT:** 2020 **4.65 M**, 2025 **5.17 M** (+11 % in 5 years). Max per cell: 148 (2020), 161 (2025).
- Only **27.7 % (2020) / 28.7 % (2025)** of FCT cells hold values. The rest are nodata by design (unsettled land), so treat
  nodata as 0 people, **not** as missing data.
- **Problems.**
  - The provider calls R2025A an **alpha** release that may change. Pin the version in all outputs.
  - Totals are 60 % above GHS-POP for 2020 (see 4a). Neither has been checked against an independent FCT estimate yet
    (NPC projections or the GRID3 bottom-up v2.1 are candidates).
  - The two years come from one modelling run, so their difference is model growth, not observed growth.
- Quick-look: `figures/quicklook/worldpop_2020_2025.png`.

## 5. WRI Aqueduct Floods v2: riverine inundation
- 33 files: baseline (WATCH, labelled 1980) plus 2050 for RCP4.5 and RCP8.5 × 5 GCMs, RP10/25/100.
  Read as windows from `aqueduct.wridata.org`, at **125 × 131 cells**, about 0.93 × 0.92 km each.
- **Wet extent inside the FCT is small and nearly identical across return periods.** Baseline share of FCT cells with
  depth > 0: RP10 **2.09 %**, RP25 **2.12 %**, RP100 **2.16 %** (of 9,010 cells, ≈ 190 cells ≈ 160 km²).
  2050 values are within ±0.02 percentage points.
  Maximum baseline depth in the FCT: RP10 0.70 m, RP25 1.05 m, RP100 1.57 m. Across all 33 files the range is 0.59–4.62 m.
- **Problems.**
  - At ~1 km the model resolves only the main river corridors (the Gurara along the west and the Usuma/Wupa system).
    Small urban streams and pluvial (flash) flooding are **not represented**, and those cause most reported FCT flood damage.
    The plan's HAND-type proxy from the 30 m DEM is therefore essential, not optional.
  - Depths are "flood-protection-free" model output. Use them as relative hazard, not as predicted depths at a site.
  - GCMs disagree. Later outputs should use the median and range across the 5, not one model.
- Quick-look: `figures/quicklook/aqueduct_riverine.png` (GCM medians computed for display only).

## 6. Copernicus DEM GLO-30
- 4 tiles (N08–N09, E006–E007) mosaicked at native 1″: **3,727 × 3,888 cells**, 34 MB (git-ignored).
- Elevation inside the FCT: **55.5–934.6 m**, mean 338.6 m (EGM2008). No voids inside the FCT (100 % valid).
- **Problems.** It is a surface model (DSM), so buildings and trees raise heights in dense AMAC districts and in gallery forest.
  This will bias HAND/flow routing locally. Consider FABDEM (bare earth, CC BY-NC-SA, **non-commercial**) as a sensitivity
  check only, given its licence.
- Quick-look: `figures/quicklook/dem_copernicus_glo30.png`.

## 7. Landsat Collection 2 Level-2 (scene inventory; no imagery downloaded)
Planetary Computer STAC `landsat-c2-l2`. Counts are dry-season (Nov–Mar) scenes covering ≥ 50 % of the FCT
(`data/processed/landsat_dry_season_counts.csv`, chart `figures/quicklook/landsat_scene_availability.png`).

- **One path/row does the job.** WRS-2 **189/054** covers ≥ 99.5 % of the FCT in every era, so no mosaicking across dates is needed.
- **Target years and the best candidates** (cloud ≤ 10 %; ranked by preferred sensor, then a haze proxy, then cloud cover):

| Target | Clear scenes in window | Best scene IDs (cloud %) | Notes |
|---|---|---|---|
| ~1986 | 5 (1984/85–1987/88) | `LT05_L2SP_189054_19860108_02_T1` (0 %), `LT05_L2SP_189054_19861226_02_T1` (3 %), `LT04_L2SP_189054_19871221_02_T1` (0 %) | The 26 Dec 1986 scene is the one Mahmoud et al. (2016) used. 1984/85 has no clear scene. |
| ~1996 | **0 in 1991/92–1997/98** | nearest: `LT04_L2SP_189054_19901127_02_T1` (0 %, Nov 1990); `LT05_L2SP_189054_19990128_02_T1` (3 %, Jan 1999) | **Hard gap**: 7 dry seasons with *no* scenes of any cloud cover. |
| ~2006 | 0 SLC-on, 22 SLC-off in 2003/04–2009/10; 2 SLC-on in 2001/02–2002/03 | SLC-on alternative: `LE07_L2SP_189054_20021230_02_T1` (0 %), `LE07_L2SP_189054_20011227_02_T1` (0 %) | Only Landsat 7 is in the archive for 2003–2012, all SLC-off (≈ 22 % of each scene missing in stripes). No Landsat 5 over the FCT in this period. |
| ~2016 | 28 OLI (2013/14–2017/18) | `LC08_L2SP_189054_20161110_02_T1` (0.01 %), `LC08_L2SP_189054_20171129_02_T1` (0.04 %), `LC08_L2SP_189054_20160111_02_T1` (0.08 %) | Good. |
| ~2026 | 29 OLI/OLI-2 (2023/24–2026/27) | `LC08_L2SP_189054_20251119_02_T1` (0.05 %), `LC08_L2SP_189054_20260106_02_T1` (0.09 %), `LC09_L2SP_189054_20260215_02_T1` (0.44 %); also `LC09_L2SP_189054_20241108_02_T1` (0 %) | Good. 2026/27 is partial (to 13 Dec 2026). |

- **Haze (harmattan).** `eo:cloud_cover` ignores dust haze, and **73 %** of clear scenes fall in Dec–Feb, the harmattan peak.
  As a proxy we read a 1/16 overview of the SR blue band and took the FCT median.
  - Clear November scenes score 0.03–0.04 (e.g. 2016-11-10: 0.033; 2024-11-08: 0.035).
  - Hazier scenes reach **0.08–0.13**: `LE07_L2SP_189054_20030304` 0.129 (4 Mar 2003); `LT04_L2SP_189054_19880106` 0.084; `LE07_L2SP_189054_20010109` 0.082. Values are in `landsat_inventory_scenes.csv`, column `blue_sr_median_fct`.
  - Rule for Phase 1: prefer **November or early March**, and reject scenes with blue SR median > 0.08.
  - The proxy is rough: blue bands differ slightly between TM, ETM+ and OLI.
- **Consequences for the plan.**
  1. A "~1996" Landsat epoch is **not possible**. Options: (a) use **Nov 1990 / Jan 1999** as bracketing dates;
     (b) rely on **GHSL 1990/1995/2000** for the 1986–95 and 1996–2005 eras and use Landsat only as a check at 1986/1990/1999/2002;
     (c) look for SPOT or CORONA/KH-9 for the mid-1990s (not open-licensed in a convenient form). Recommended: (b), with (a) as the check.
  2. ~2006: use the **Dec 2002** SLC-on scene as the mid-era check, or composite several SLC-off scenes to fill the stripes.
  3. Heat trend 2013–2026 (plan): **≥ 4 clear OLI dry-season scenes every season** from 2013/14 to 2025/26. Feasible.
  4. Older TM thermal bands (120 m, 1 overpass) and the 1980s classification accuracy (69 % error-adjusted in Mahmoud et al.)
     mean pre-2000 heat should **not** be compared with OLI-era LST in absolute °C.

## 8. OSM roads
- HOT Raw Data API snapshot, `highway=*` lines, FCT + 5 km polygon: **79,811 segments**, of which **69,309** touch the FCT.
- By class (all segments): residential 56,539 · service 12,936 · unclassified 4,334 · path 1,364 · tertiary 759 · track 678 ·
  secondary 557 · motorway_link 477 · primary 411 · footway 298 · trunk_link 271 · trunk 243 · motorway 239 · construction 216 · …
- Edit timestamps: 2012-06-25 to 2026-12-10.
- **Problems.** Completeness varies: dense residential mapping in AMAC/Bwari, sparse in the rural south. Road-km exposure in
  Kwali, Abaji and Kuje is likely undercounted. Tags arrive as a Python-dict string, not JSON (parse with
  `ast.literal_eval`). `construction` and `proposed` features must be excluded from exposure counts. GRID3 NGA Roads v1.0
  (CC BY-SA) is an alternative for a completeness check.
- Quick-look: `figures/quicklook/osm_roads.png`.

## 9. Critical services and settlements (GRID3)
### 9a. Health facilities v4.0
- 682 facilities (FCT state file), **676** inside the FCT polygon. The 6 outside sit just beyond the boundary: coordinate
  precision versus boundary mismatch.
- Level: Primary 522 · Secondary 99 · Tertiary 8 · blank 53. Functional: Functional 334 · Unknown 295 · blank 53.
  109 facilities carry ≥ 1 QA flag (`flag_count > 0`).
- **Problems.** The provider describes it as *non-exhaustive and non-validated*. Facilities in neighbouring states inside the 5 km ring are
  **not** included (only the FCT state file was taken). Fine for FCT-only exposure, but distances to care near the boundary
  will be overstated.

### 9b. Schools (GRID3 NGA Education Facilities)
- 1,635 points in FCT + 5 km, of which **1,236 inside the FCT** (the rest are in Niger 249, Nasarawa 128, Kaduna 19, Kogi 3).
- Category: Primary 1,175 · Secondary 416 · Mixed 19 · Tertiary 18 · Others 7. Management: Public 1,018 · Private 579 ·
  Faith-based 38. Source: NMIS 1,397 · OSGOF 188 · GRID3 43 · eHealth Africa 7.
- **Problems.** **Dated (2020) and likely incomplete**, especially for private schools in fast-growing peri-urban areas.
  School exposure counts are a lower bound. Look for a newer GRID3 or UBEC release before Phase 3.

### 9c. Settlement extents v4.1
- 53,786 polygons in FCT + 5 km (**44,563** touching the FCT). Types: Built-up Area 39,818 · Small Settlement Area 8,584 · Hamlet 5,384.
- `composite_class` (building density × building size): bd_low_ma_low 30,204 · bd_high_ma_low 17,549 · bd_low_ma_high 4,624 ·
  open space 830 · bd_high_ma_high 579.
  "High density, small buildings" (`bd_high_ma_low`) is the candidate **informal-settlement proxy** named in the plan.
  It is a proxy only, not a validated informality map.
- Licence **CC BY-SA**: derived settlement layers must be shared alike.
- Quick-look: `figures/quicklook/settlement_extents.png`.

---

## Open issues before Phase 1
1. Decide the pre-2000 strategy (GHSL-led growth plus Landsat checks at 1986/1990/1999), given the 1991–98 Landsat gap.
2. Choose the flood baseline: Aqueduct resolves only main rivers, so the HAND proxy and the NIHSA outlook carry the urban signal.
3. Pick one population product for headline numbers (WorldPop R2025A vs GHS-POP R2023A) and use the other as a sensitivity check.
4. Look for a more recent school dataset.
5. Future heat indicator (CCKP or CDS) not yet downloaded.

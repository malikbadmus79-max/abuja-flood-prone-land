# Phase 1b revisions: bare-earth flood, pluvial layer, urban and night heat, FCT 2026 flood guide

*Updates `docs/01_hazards.md`. Every number comes from a CSV in `data/processed/` named in each section. Scripts:
`src/s18_fct_flood_guide.py`, `src/s19_fabdem.py`, `src/s20_flood_v2.py`, `src/s22_modis_night.py`, `src/s23_heat_v2.py`,
`src/s21_phase1b_figures.py`. Grids, the 1 km² stream
threshold, the permanent-water mask (JRC GSW ≥ 75 %) and the Aqueduct overlay are unchanged from Phase 1.
**Flood score v2 and heat score v2 replace the Phase 1 scores for all later phases.***

## 0. Secondary flood outlook: 2026 Flood Guide for the FCT
The official NIHSA 2026 Annual Flood Outlook dataset requires a NIHSA subscription, so it was not used. Instead, a public
**secondary** summary was used: *2026 Flood Guide for the Federal Capital Territory* (17 pages, PDF author "HEDA RC", July 2026).
Its host's robots.txt allows the file; it was downloaded to `data/raw/nihsa/FCT_flood_guide_2026.pdf`. Every row of
`data/processed/fct_flood_guide_2026.csv` is labelled **"secondary, based on NIHSA AFO 2026"** and carries a page number.
The script checks every quoted line against the text of its page.

| Category | Item | Value | Page | Note |
|---|---|---|---|---|
| risk_period | AMJ (April-June) | Low to Medium | 4 | Severity column of the 'Three Flood Periods' table. The p.5 HA-II table gives 'High' for AMJ: the guide is internally inconsistent. |
| risk_period | JAS (July-September) | Medium to High | 4 | 'This is the most dangerous time.' |
| risk_period | ON (October-November) | Medium to High | 4 | Recession flooding from upstream. |
| risk_period_afo | AMJ (April-June) | High; 1,147 communities across HA-II (FCT, Kaduna, Kogi, Kwara, Niger combined) | 5 | Count is for Hydrological Area II, not the FCT alone. |
| risk_period_afo | JAS (July-September) | High; 1,832 communities across HA-II (8 states combined) | 5 | Count is for Hydrological Area II, not the FCT alone. |
| risk_period_afo | ON (October-November) | High; 1,405 communities across HA-II (8 states combined) | 5 | Count is for Hydrological Area II, not the FCT alone. |
| risk_period_afo | Worst period | JAS | 5 |  |
| hydrological_area | FCT hydrological area | Hydrological Area II (Niger Central) | 4 |  |
| roads | Road sections at risk of flooding, FCT | 43 | 5 | Cites AFO Table 4.26; 12th highest in Nigeria. |
| roads | Rank of FCT by road sections at risk | 12th highest in Nigeria | 13 |  |
| river | Usuma River | main flood danger | 6 |  |
| river | Wupa River | named waterway; channelised or built over in places | 6 |  |
| flood_prone_area | Kubwa | low-lying areas near the river | 7 | Guide: 'based on historical records, not directly from the AFO'. Bwari Area Council. |
| flood_prone_area | Gwagwalada | areas near the river | 7 | Not directly from the AFO. Gwagwalada Area Council. |
| flood_prone_area | Karu | low-lying areas | 7 | Not directly from the AFO. Karu town and LGA are mostly in Nasarawa State (outside the FCT); Karu district of AMAC is small. |
| flood_prone_area | Nyanya | low-lying areas | 7 | Not directly from the AFO. AMAC. |
| flood_prone_area | Maitama | some low-lying sections | 7 | Not directly from the AFO. AMAC (city). |
| flood_prone_area | Wuse | areas with poor drainage | 7 | Not directly from the AFO. AMAC (city). |
| flood_prone_area | Garki | areas near the Wupa River | 7 | Not directly from the AFO. AMAC (city). |
| rainfall_outlook | Wet season Apr-Sep 2026, North-Central incl. FCT | Slightly Dry to Normal | 8 |  |
| rainfall_outlook | Dry season Oct 2026-Mar 2027, North-Central incl. FCT | Moderately Dry to Slightly Dry | 8 |  |

Points to note:
- **Road sections:** the guide gives **43 FCT road sections at risk** (citing AFO Table 4.26; 12th highest nationally).
- **Community counts are for Hydrological Area II as a whole** (FCT plus 4–7 states), not for the FCT alone.
- **The two risk tables in the guide disagree** for April–June: "Low to Medium" on p. 4, "High" on p. 5.
- **The flood-prone places are not from the AFO.** The guide says its list is "based on historical records, not directly
  from the AFO". Karu is mostly in Nasarawa State, outside the FCT.
- **The guide names no flood-prone places outside the city corridor and Gwagwalada.** So it can't serve as a test of
  rural areas.

## 1. Bare-earth fluvial layer (FABDEM)
**Data:** FABDEM V1-2, the Copernicus DEM with buildings and forests removed (Hawker et al. 2022), under licence
**CC BY-NC-SA 4.0**. All FABDEM-derived layers inherit these non-commercial, share-alike terms. Four tiles were read from the
University of Bristol repository: only the zip directory and the four members, by range requests spaced 30 s apart per the
site's robots.txt Crawl-delay. Each tile's CRC was checked. No manual download was needed.

**Method:**
- Same pipeline as Phase 1: bilinear resampling to G30 → fill pits → fill depressions → resolve flats → D8 → accumulation.
- Streams ≥ 1 km².
- HAND, with zones at ≤ 2 / 5 / 10 m, minus permanent water.
- The FABDEM stream network matches OSM as well as the DSM network did (`stream_threshold_test_fabdem.csv`): recall of
  OSM rivers 0.958 and streams 0.799, precision 0.130 (DSM: 0.966 / 0.795 / 0.128). So the 1 km² threshold still holds.

## 2. Pluvial proxy
- **Topographic wetness index (TWI)** = ln(a / tan β), at 30 m, from FABDEM:
  - a = (D8 upstream cells + 1) × 30 m;
  - β = slope by central differences;
  - tan β is floored at 0.001.
- **Depression depth** = depression-filled DEM minus pit-filled DEM. Single-cell pits are removed first because at 30 m they are
  mostly DEM noise; counting them would add only 0.01 % of the FCT.
- **Pluvial-prone** = TWI in the top 5 / **10** / 20 % of FCT land cells (low / **central** / high), **or** depression depth ≥ 0.5 m.
  The TWI thresholds are 11.88, 10.48 and 9.41 (`flood_v2_parameters.csv`).
- Depressions ≥ 0.5 m cover only **0.41 % of the FCT**, so the pluvial layer is almost entirely TWI.
- **The pluvial share is relative by construction.** Its FCT share (~5 / 10 / 20 %) is fixed by the percentile, so only its
  distribution across places carries information.

## 3. Flood score v2
At 30 m, **flood v2 = fluvial (FABDEM HAND) OR pluvial**: the maximum of the two zone indicators per cell. Permanent water is excluded,
and the three variants are nested (tested). Flood score v2 at 100 m is the share of 30 m cells in flood v2, set to 1 where
Aqueduct RP100 is wet. As in Phase 1, the baseline and 2050 RCP4.5/8.5 Aqueduct overlays are identical, so the 2050 scores
equal the baseline. Files: `data/interim/flood/flood_score_v2_{low,central,high}[_2050rcp45|_2050rcp85]_g100.tif`.
No 100 m cell inside the FCT needed gap-filling.

## 4. Results

### 4.1 DSM vs bare-earth, and the pluvial addition (`flood_dem_comparison.csv`)
Built-up = GHS-BUILT-S 2020 ≥ 1,000 m² in the 100 m cell (≥ 10 % built). This is 7.2 % of the FCT; Phase 2 will define
settlement properly.

| Layer | low: FCT % | low: built-up % | central: FCT % | central: built-up % | high: FCT % | high: built-up % |
|---|---|---|---|---|---|---|
| fluvial HAND, Copernicus DSM (Phase 1) | 7.4 | 4.3 | 15.4 | 10.5 | 29.9 | 25.8 |
| fluvial HAND, FABDEM | 9.1 | 6.8 | 17.8 | 15.1 | 32.8 | 32.5 |
| pluvial (TWI or sink) | 5.2 | 3.9 | 10.2 | 10.2 | 20.1 | 23.7 |
| flood v2 (fluvial FABDEM OR pluvial) | 11.3 | 8.8 | 22.8 | 21.6 | 41.8 | 45.9 |

What changes:
- **With buildings removed, built-up land becomes more flood-prone.** In the central fluvial variant, built-up land in the zone rises from 10.5 %
  to 15.1 % (+44 % relative), while the FCT share rises only from 15.4 % to 17.8 %. This is the DSM bias that Phase 1 flagged.
- **The two DEMs largely agree away from settlements.** 14.2 % of the FCT is in the central zone under both.
- **Adding pluvial cells** raises the central zone to 22.8 % of the FCT and 21.6 % of built-up land. In the high variant,
  built-up land is now *more* flood-prone than the FCT average: 45.9 % vs 41.8 %.

### 4.2 By area council, central variant unless stated (`phase1b_flood_shares.csv`)
| Unit | Fluvial (FABDEM HAND ≤ 5 m) % | Pluvial (TWI top 10 % or sink ≥ 0.5 m) % | Flood v2 central % | Flood v2 low % | Flood v2 high % | Mean flood score v2 (central) |
|---|---|---|---|---|---|---|
| FCT | 17.8 | 10.2 | 22.8 | 11.3 | 41.8 | 0.239 |
| Abaji | 24.6 | 14.5 | 30.3 | 15.8 | 50.3 | 0.336 |
| Bwari | 13.3 | 7.4 | 17.0 | 9.0 | 31.8 | 0.170 |
| Gwagwalada | 22.6 | 11.7 | 28.9 | 13.3 | 56.0 | 0.313 |
| Kuje | 14.8 | 9.0 | 19.6 | 10.0 | 35.5 | 0.200 |
| Kwali | 19.7 | 11.1 | 25.0 | 12.2 | 44.9 | 0.260 |
| AMAC | 15.3 | 8.8 | 20.1 | 9.8 | 38.8 | 0.204 |

The ordering of councils is unchanged from Phase 1 (Abaji > Gwagwalada > Kwali > AMAC ≈ Kuje > Bwari). Every council
rises by 6–9 points (Gwagwalada most, +9.3).

### 4.3 Sanity check, central variant (`sanity_check_places_v2.csv`)
**Trademore re-geocoded.** The OSM polygon "Trademore Estate" (way 1382348626, 8.97572 N 7.48891 E, near Lokogoma)
contradicts press reports that place the estate on Airport Road, Lugbe. It was replaced by 8.95468 N 7.37191 E: the GPS pin of a
[property listing inside the estate](https://www.naijahouses.com/property-details/trademore-estate-lugbe-abuja-abuja-fct),
accessed 13 Dec 2026. That point lies in Lugbe, south of Airport Road, which fits the press accounts
([Sahara Reporters](https://saharareporters.com/2024/06/24/popular-trademore-estate-abuja-hit-severe-flooding-homes-submerged-residents-stranded),
[ICIR](https://www.icirnigeria.org/flooding-residents-of-trademore-estate-count-losses/),
[Leadership](https://leadership.ng/abuja-trademore-estate-unending-quest-to-end-flood-disaster)).
It is approximate and non-official. The other places are located as in Phase 1.

| Place | Lat | Lon | DSM fluvial (Phase 1) | FABDEM fluvial | Pluvial | Flood v2 | Dist. to v2 zone (m) | v2 share ≤ 250 m | HAND DSM (m) | HAND FABDEM (m) | Location method |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Trademore Estate (Lugbe) | 8.95468 | 7.37191 | no | **yes** | no | **yes** | 0.0 | 0.434 | 8.01 | 4.62 | manual (sourced pin) |
| Lugbe | 8.99104 | 7.35749 | no | no | no | no | 67.0 | 0.145 | 30.55 | 11.14 | OSM fuzzy (90) |
| Lokogoma | 8.96641 | 7.47327 | no | no | no | no | 67.0 | 0.018 | 24.63 | 25.89 | OSM fuzzy (90) |
| Galadimawa | 8.98472 | 7.43056 | no | no | no | no | 192.0 | 0.095 | 16.44 | 14.45 | OSM exact name |
| Yangoji (Kwali) | 8.77504 | 7.05553 | no | no | no | no | 361.0 | 0.0 | 187.02 | 188.99 | GRID3 ward centroid (coarse) |
| Kwali town | 8.82058 | 7.03717 | no | **yes** | no | **yes** | 0.0 | 0.665 | 11.7 | 4.74 | OSM exact name |
| Jabi (underbridge) | 9.06462 | 7.42101 | **yes** | no | no | no | 30.0 | 0.172 | 4.25 | 11.43 | OSM name + suffix |

**Reading:**
- **Two of six places are now inside the zone** (Trademore and Kwali town), against one under the DSM (Jabi). Trademore
  moves in because of both the re-geocoding and FABDEM: HAND 8.0 m → 4.6 m at the new point.
- **Lugbe** and **Lokogoma** are 67 m from the v2 zone; Galadimawa is 192 m.
- **Jabi drops out:** FABDEM gives 11.4 m HAND at the district node against 4.3 m in the DSM. The underbridge itself is a road
  underpass, which neither DEM represents. Why the DSM gave low HAND here is not resolved; surrounding buildings or the road cut may be the cause.
- **No place falls in the pluvial zone at its point.** The point locations are too coarse to test street-scale
  drainage flooding.
- **This remains a plausibility check, not validation.** Phase 4 tests against geolocated flood events.

Figures (`figures/phase1b/`): `flood_hand_dsm_vs_fabdem.png`, `flood_fluvial_pluvial_central.png`, `flood_v2_zones_variants.png`,
`flood_score_v2_central.png`.

## 5. Limitations (in addition to Phase 1)
- **FABDEM** removes buildings and trees with a machine-learning correction. Residual errors remain in dense or tall
  built-up areas and under canopy. The underlying radar data date from 2011–2015, so newer fills, roads and drains are absent.
- **TWI** is a static, steady-state wetness proxy. It ignores rainfall intensity, soil infiltration, paving and drain
  capacity. Computed with D8 at 30 m, it is speckled on flats and ridge-top plateaux, as the pluvial-only cells show.
  Its share is set by a percentile.
- **Depression depth** depends on DEM noise; only 0.41 % of the FCT reaches 0.5 m.
- **The secondary flood guide** is not the AFO. Its place list is from historical records, and its tables disagree on April–June
  risk.

## 6. Heat: measured where people live (Part B)

### 6.1 What changed and why
| Phase 1 | Phase 1b | Why |
|---|---|---|
| Day surface heat relative to the **whole FCT** (Landsat) | Day heat relative to **settled cells only**, plus urban hotspots among settled cells | Phase 1 hotspots were mostly bare dry-season farmland in the west: hot ground with few people. Ranking settled cells against each other shows which *places people live* run hot. |
| No night layer | **Night LST (MODIS, 1 km)**, the main human-exposure heat layer | Heat stress for people is driven by nights that do not cool down. Day LST mostly reflects bare soil and vegetation. |
| Heat score = percentile of day relative heat | **Heat score v2** = mean of night and day-urban percentile ranks for settled cells; day only (flagged) elsewhere | Combines the two signals where people live, without inventing night values at 100 m. |
| Trend reported with p < 0.05 shares | Same trend, labelled **"regional pattern, not significant after FDR"** | No cell passes the Benjamini–Hochberg correction (§3.3 of `01_hazards.md`). |

### 6.2 Method (`src/s22_modis_night.py`, `src/s23_heat_v2.py`)
- **Settled cells:** GHS-BUILT-S 2020 ≥ 1,000 m² in the 100 m cell (≥ 10 % built). This is 551 km², 7.2 % of the FCT. One static
  mask is used for 2014–2026; Phase 2 handles growth.
  - GRID3 settlement extents were not used for the mask. 99.1 % of GHSL-settled cells lie inside GRID3 extents, but only 52 % of
    GRID3 extent cells are GHSL-settled, because GRID3 includes hamlets with little built surface (`heat_v2_summary.csv`).
- **Rural vegetated reference:** cells with < 1 % built that are ESA WorldCover 2021 tree cover, shrubland or grassland
  (100 m mode) and lie within 5 km of a settled cell, inside the FCT.
- **Urban day heat (B1):**
  - For each kept Landsat scene (the 26 scenes of Phase 1), urban relative heat = LST − median LST of settled FCT cells.
    Season = mean of its scenes; the layer is the mean over the 13 seasons.
  - Urban heat hotspots = top 10 / **20** / 30 % of settled FCT cells. The thresholds are +2.01, +1.30 and +0.79 °C above
    the settled median.
- **Day urban–rural contrast:** median LST of settled cells minus median LST of rural vegetated cells, per scene and
  averaged per season. Tree-cover-only reference as a sensitivity.
- **Night heat (B2):**
  - MOD11A2 and MYD11A2 C6.1 (8-day, 1 km), Planetary Computer `modis-11A2-061`, tile h18v08, `LST_Night_1km` with `QC_Night`.
  - QC: good quality, or other quality with LST error ≤ 2 K.
  - Season composite = per-pixel median of all valid 8-day night values (Terra ~22:30 and Aqua ~01:30), 1 Nov–31 Mar, on a 1 km
    grid aligned to G100 (`G1K`).
  - Night relative heat = LST − FCT median, per season, then averaged. It was resampled bilinearly to 100 m for the score.
  - Night urban heat island (UHI) at 1 km = median of urban cells (≥ 10 % built) minus median of rural vegetated 1 km cells
    (< 1 % built, ≥ 50 % vegetated, within 5 km of an urban cell).
  - The download was robust to the unstable connection: each season was cached as soon as it finished and retried up to 6 times.
    **All 13 seasons succeeded.**
- **Heat score v2 (B3):**
  - Settled cells: (percentile rank of night relative heat + percentile rank of day urban relative heat) / 2, with both ranks
    among settled FCT cells.
  - Non-settled cells: the Phase 1 day heat score (rank among all FCT cells), flagged in `heat_score_v2_flag.tif`
    (1 = settled, day + night; 2 = non-settled, day only).
  - Heat hotspots v2 = top 10 / 20 / 30 % of settled FCT cells by heat score v2.
  - Outputs are in `data/interim/heat/v2/`.

| Season (end year) | 8-day items | Terra | Aqua | FCT coverage | FCT median night LST (°C) |
|---|---|---|---|---|---|
| 2014.0 | 40.0 | 20.0 | 20.0 | 1.0 | 21.51 |
| 2015.0 | 40.0 | 20.0 | 20.0 | 1.0 | 20.46 |
| 2016.0 | 40.0 | 20.0 | 20.0 | 1.0 | 19.55 |
| 2017.0 | 48.0 | 24.0 | 24.0 | 1.0 | 20.39 |
| 2018.0 | 40.0 | 20.0 | 20.0 | 1.0 | 20.66 |
| 2019.0 | 48.0 | 24.0 | 24.0 | 1.0 | 19.97 |
| 2020.0 | 40.0 | 20.0 | 20.0 | 1.0 | 20.39 |
| 2021.0 | 40.0 | 20.0 | 20.0 | 1.0 | 20.92 |
| 2022.0 | 43.0 | 22.0 | 21.0 | 1.0 | 20.79 |
| 2023.0 | 34.0 | 16.0 | 18.0 | 1.0 | 20.57 |
| 2024.0 | 39.0 | 20.0 | 19.0 | 1.0 | 21.59 |
| 2025.0 | 39.0 | 19.0 | 20.0 | 1.0 | 21.09 |
| 2026.0 | 34.0 | 17.0 | 17.0 | 1.0 | 22.64 |

The item count varies by season (34–48). The 48-item seasons appear to include duplicate or reprocessed items; a per-pixel median
is robust to this.

### 6.3 Results

**Urban–rural contrasts** (`heat_v2_contrasts_by_season.csv`, `night_uhi_sensitivity.csv`):
- **Day: settled land is +3.6 °C warmer** than nearby rural vegetated land (mean of 13 seasons; range +0.8 to +6.4 °C), and
  +5.2 °C warmer than tree cover.
- **Night urban heat island: +0.36 °C** (range +0.06 to +0.65 °C) with urban = ≥ 10 % built at 1 km. It grows with density:

| Urban = 1 km cells with built fraction ≥ | Urban cells | Rural vegetated cells | Night UHI mean (°C) | Min season | Max season |
|---|---|---|---|---|---|
| 0.1 | 625.0 | 994.0 | 0.362 | 0.055 | 0.65 |
| 0.2 | 347.0 | 577.0 | 0.609 | 0.37 | 0.81 |
| 0.3 | 148.0 | 453.0 | 0.797 | 0.54 | 1.075 |
| 0.4 | 49.0 | 248.0 | 0.926 | 0.71 | 1.245 |

At 1 km, most "urban" cells are a mix of buildings and open land. The denser-core figures (0.6–0.9 °C) are closer to the
city's own night heat island, but they rest on fewer cells.

| Season (end year) | Day: settled − rural vegetated (°C) | Day: settled − rural trees (°C) | Night UHI: urban − rural vegetated, 1 km (°C) | Night FCT median LST (°C) |
|---|---|---|---|---|
| 2014.0 | 1.702 | 3.363 | 0.055 | 21.51 |
| 2015.0 | 5.054 | 6.023 | 0.165 | 20.46 |
| 2016.0 | 4.172 | 5.389 | 0.435 | 19.55 |
| 2017.0 | 4.58 | 6.546 | 0.195 | 20.39 |
| 2018.0 | 3.931 | 5.744 | 0.29 | 20.66 |
| 2019.0 | 4.008 | 4.983 | 0.5 | 19.97 |
| 2020.0 | 3.811 | 5.527 | 0.375 | 20.39 |
| 2021.0 | 2.668 | 4.592 | 0.36 | 20.92 |
| 2022.0 | 0.812 | 2.7 | 0.465 | 20.79 |
| 2023.0 | 6.407 | 7.81 | 0.445 | 20.57 |
| 2024.0 | 4.016 | 5.447 | 0.445 | 21.59 |
| 2025.0 | 4.24 | 5.886 | 0.65 | 21.09 |
| 2026.0 | 1.897 | 3.464 | 0.32 | 22.64 |

**By area council: urban day heat hotspots, central = top 20 % of settled cells** (`phase1b_heat_shares.csv`):

| Unit | Settled area (km²) | Settled share of unit % | Urban day hotspot, top 10 % (% of settled) | **Top 20 %** (central) | Top 30 % | Median urban day rel. heat °C | Median night rel. heat °C |
|---|---|---|---|---|---|---|---|
| FCT | 551.3 | 7.2 | 10.0 | 20.0 | 30.0 | -0.02 | 0.25 |
| Abaji | 16.8 | 1.8 | 34.3 | 54.6 | 68.0 | 1.47 | 0.35 |
| Bwari | 94.9 | 9.2 | 7.3 | 16.6 | 28.1 | 0.05 | -0.04 |
| Gwagwalada | 53.9 | 5.2 | 29.3 | 52.9 | 69.0 | 1.39 | 0.75 |
| Kuje | 40.9 | 2.2 | 8.1 | 19.5 | 29.6 | -0.03 | -0.05 |
| Kwali | 25.0 | 2.0 | 25.5 | 47.8 | 63.7 | 1.22 | 0.5 |
| AMAC | 319.7 | 21.7 | 5.3 | 11.5 | 19.4 | -0.4 | 0.23 |

**Heat hotspots v2 (night + day) and overlap with flood v2**, as shares of each council's settled land:

| Unit | Heat v2 hotspot, top 20 % (% of settled) | Flood v2 central (% of settled) | Both (% of settled) |
|---|---|---|---|
| FCT | 20.0 | 18.5 | 3.5 |
| Abaji | 43.9 | 21.5 | 5.8 |
| Bwari | 23.7 | 17.0 | 2.3 |
| Gwagwalada | 59.7 | 28.5 | 17.0 |
| Kuje | 14.8 | 14.3 | 1.2 |
| Kwali | 54.0 | 32.6 | 18.7 |
| AMAC | 9.0 | 16.5 | 0.6 |

How to read these:
- **The planned city runs cool by day relative to other settlements.** Settled AMAC is 0.40 °C below the settled median, and only 11.5 % of
  its settled land is an urban day hotspot. Irrigated, tree-lined districts likely explain much of this.
- **The hottest settlements are the satellite and peri-urban towns.** Gwagwalada, Kwali and Abaji have about half of their settled land in the
  top 20 %, and the settlements on the eastern border with Nasarawa (the Nyanya–Karu area) are also hot. These are also warmer at night: Gwagwalada's settled cells
  are +0.75 °C above the FCT night median.
- **Gwagwalada and Kwali stand out on both hazards.** 17–19 % of their settled land is both flood-prone (v2) and a heat hotspot (v2),
  against 3.5 % FCT-wide and 0.6 % in AMAC.
- **These are hazard layers only.** Exposure (people) comes in Phase 3.

Figures (`figures/phase1b/`): `heat_night_lst.png`, `heat_urban_day.png`, `flood_v2_heat_hotspots.png`. The Phase 1 trend figure
`figures/phase1/heat_trend.png` is relabelled "regional pattern, not significant after FDR".

### 6.4 Heat limitations
- **This is surface temperature, not air temperature or heat stress.** Night LST is closer to what people feel than day LST, but
  it is still a skin temperature of roofs, roads and ground.
- **MODIS is 1 km.** A single cell mixes buildings, open land and vegetation, so the night UHI is diluted and street-scale
  differences are invisible. Bilinear resampling to 100 m smooths; it does not add detail.
- **Night LST at 1 km also follows terrain:** the hills of Bwari and Kuje are coolest. Part of night "relative heat" is elevation.
- **Satellite overpass times drifted in later years** (Terra earlier, Aqua later after 2020–2022), and Terra and Aqua are
  mixed. Relative measures (minus the FCT median) limit, but do not remove, this effect.
- **The settled mask is static (2020)** and uses a single threshold (10 % built).
- **The rural reference depends on WorldCover classes.** Dry-season grassland is not green, so the tree-only contrast
  (+5.2 °C) is reported alongside the main one (+3.6 °C).
- **The heat score mixes two scales:** settled cells are ranked among settled cells, other cells among all FCT cells. Use the
  flag; do not compare scores across the two groups.

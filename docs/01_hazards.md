# Phase 1: Flood and heat hazard layers

*Every number below comes from a file in `data/processed/` (named in each section) written by the script named
there. Rasters live in `data/interim/flood/` and `data/interim/heat/` (git-ignored; rebuild with the scripts listed in the README).
"Heat" in this document always means **surface heat** (land surface temperature from Landsat), not air temperature.*

## 1. Common grid
| Grid | CRS | Cell | Size (cols × rows) | Origin (x min, y max) | Used for |
|---|---|---|---|---|---|
| G100 | EPSG:32632 (UTM 32N) | 100 m | 1,146 × 1,194 | 250 500, 1 045 500 | flood score, heat, Aqueduct overlay |
| G30 | EPSG:32632 | 30 m | 3,820 × 3,980 | 250 500, 1 045 500 | DEM routing, HAND, flood zones |

Both grids cover the same bounds: the FCT plus a 5 km buffer, with the origin snapped to 300 m so that 30 m cells nest
in 100 m cells. Defined in `src/grid.py`. Statistics count only cells whose centre lies inside the FCT boundary
(geoBoundaries ADM1). FCT area on G100 is 7,621 km².

## 2. Flood

### 2.1 Method
1. **DEM conditioning and routing** (`src/s11_flood_hand.py`, pysheds 0.5): Copernicus DEM GLO-30, resampled
   bilinearly to G30 → fill pits → fill depressions → resolve flats → D8 flow direction → flow accumulation.
2. **Stream threshold test.** Three thresholds of upstream area: 1, 5 and 25 km². Each derived network was compared with OSM
   waterways (617 features: 525 streams, 71 rivers, 11 ditches, 9 drains), with a 90 m tolerance
   (`data/processed/stream_threshold_test.csv`; figure `flood_stream_threshold_test.png`):

   | Threshold | Stream length in FCT (km)* | Density (km/km²) | Recall of OSM rivers | Recall of OSM streams | Precision vs all OSM | HAND ≤ 5 m share of FCT (before water mask) |
   |---|---|---|---|---|---|---|
   | 1 km² | 5,040 | 0.661 | 0.966 | 0.795 | 0.128 | 15.5 % |
   | 5 km² | 2,349 | 0.308 | 0.954 | 0.525 | 0.219 | 8.7 % |
   | 25 km² | 1,096 | 0.144 | 0.894 | 0.251 | 0.361 | 4.9 % |

   \*Cell count × 30 m: an approximation.

   **Chosen: 1 km².** It is the sparsest network that recovers ≥ 95 % of the length of mapped OSM rivers and
   ≥ 75 % of mapped streams. The 5 km² network keeps the rivers (95 %) but misses half the mapped streams, and the
   small streams cause much of the urban flooding in Abuja's districts. Low precision is expected: OSM maps
   few headwater streams outside the city (the red network in the figure is dense only in AMAC/Bwari), so
   "false" derived streams are mostly unmapped real ones. **This choice matters**: HAND-zone area roughly halves
   with each step up in threshold (table, last column).
3. **HAND** (height above nearest drainage) for each threshold: the height of every cell above the stream cell it drains to,
   clipped at ≥ 0 (`hand_{1,5,25}km2.tif`).
4. **Zones** on G30: HAND ≤ 2 m (low variant), ≤ 5 m (central), ≤ 10 m (high). The variants are nested. Permanent water
   was removed using JRC Global Surface Water v1.3 occurrence ≥ 75 % (1984–2020); this is 0.11 % of the FCT, mostly
   the Usuma Dam reservoir.
5. **Aqueduct overlay** (`src/s12_flood_score.py`): WRI Aqueduct Floods v2 riverine, RP100. A cell counts as wet
   where depth > 0, for the baseline and for the 2050 multi-model median (5 GCMs) under RCP4.5 and RCP8.5. Resampled
   to G100 by nearest neighbour (native ≈ 1 km).
6. **Flood score (0–1, G100)** = the share of 30 m flood-prone cells in each 100 m cell, set to 1 where Aqueduct is wet.
   Files: `flood_score_{low,central,high}_g100.tif` (baseline Aqueduct) and `flood_score_central_2050rcp{45,85}_g100.tif`.
   1,608 thirty-metre cells inside the FCT have no HAND value: they drain off the grid or are permanent water. This leaves 71 G100 cells
   per variant without a share; these were filled from the nearest valid cell (count stored in the raster tags).

### 2.2 Results
Shares of each unit's area (`data/processed/phase1_hazard_shares.csv`). HAND shares are computed on G30 and the Aqueduct
share on G100. Councils are assigned by cell centre. AMAC = Abuja Municipal Area Council.

| Unit | Area (km²) | HAND ≤ 2 m (low) % | HAND ≤ 5 m (central) % | HAND ≤ 10 m (high) % | Aqueduct RP100 wet % |
|---|---|---|---|---|---|
| FCT | 7621.3 | 7.4 | 15.4 | 29.9 | 2.2 |
| Abaji | 948.7 | 11.9 | 23.2 | 39.8 | 7.9 |
| Bwari | 1030.8 | 5.6 | 11.0 | 21.3 | 0.0 |
| Gwagwalada | 1036.9 | 8.4 | 19.6 | 41.3 | 3.6 |
| Kuje | 1887.8 | 6.1 | 12.5 | 24.5 | 0.6 |
| Kwali | 1241.5 | 8.3 | 17.4 | 32.8 | 2.8 |
| AMAC | 1475.6 | 5.9 | 12.5 | 25.8 | 0.5 |

Mean flood score over the FCT is 0.090 (low), 0.166 (central) and 0.305 (high).
**The Aqueduct overlay is identical in the baseline and both 2050 scenarios** (2.17 % of the FCT wet in every case).
At ≈ 1 km resolution the wet cells are the main river channels: the Gurara along the western border and its main
tributary through Gwagwalada. The 2050 medians change depth at most, not wet extent. So the 2050 flood scores equal the baseline score. Aqueduct adds very little beyond HAND in the FCT: it
picks up the Gurara floodplain in Abaji, Gwagwalada and Kwali, which HAND mostly covers already.

Figures: `figures/phase1/flood_zones_hand_variants.png`, `flood_aqueduct_overlay.png`, `flood_stream_threshold_test.png`.

### 2.3 Sanity check (not validation)
Place locations are approximate. They come from OSM names via the HOT Raw Data API, or a GRID3 ward centroid where OSM had no match.
Nominatim was not used because its robots.txt disallows `/search`. Output: `data/processed/sanity_check_places.csv`
(`src/s16_sanity_places.py`). Each row gives the matched feature, its coordinates and its source (OpenStreetMap, 13 Dec 2026).

| Place | Match method | Matched OSM/GRID3 name | Lat | Lon | In central zone at point | Central share ≤ 250 m | Central share ≤ 500 m | Distance to zone (m) | HAND at point (m) | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| Trademore Estate (Lugbe) | manual (sourced pin) | Trademore Estate, Lugbe (property listing GPS pin) | 8.95468 | 7.37191 | no | 0.308 | 0.251 | 60.0 | 8.01 | Manual point (Phase 1b). The OSM 'Trademore Estate' polygon (way 1382348626, 8.97572 N 7.48891 E, near Lokogoma) contradicts press reports that place the estate on Airport Road, Lugbe; replaced by a GPS pin from a property listing inside the estate. Approximate, non-official. |
| Lugbe | OSM fuzzy (90) | CBN Quaters Lugbe Phase 2 | 8.99104 | 7.35749 | no | 0.045 | 0.137 | 190.0 | 30.55 | No OSM node for Lugbe district itself; fuzzy match to a named estate inside Lugbe (approximate). |
| Lokogoma | OSM fuzzy (90) | Basic Estate, Lokogoma | 8.96641 | 7.47327 | no | 0.0 | 0.0 | 503.0 | 24.63 | No OSM node for Lokogoma itself; fuzzy match to an estate in Lokogoma (approximate). |
| Galadimawa | OSM exact name | Galadimawa | 8.98472 | 7.43056 | no | 0.032 | 0.171 | 210.0 | 16.44 |  |
| Yangoji (Kwali) | GRID3 ward centroid (coarse) | Yangoji | 8.77504 | 7.05553 | no | 0.0 | 0.0 | 713.0 | 187.02 | Ward centroid only (ward ~100+ km2); sits on high ground (large HAND), not at the flooded settlement. |
| Kwali town | OSM exact name | Kwali | 8.82058 | 7.03717 | no | 0.213 | 0.31 | 150.0 | 11.7 |  |
| Jabi (underbridge) | OSM name + suffix | Jabi District | 9.06462 | 7.42101 | **yes** | 0.389 | 0.238 | 0.0 | 4.25 | District node; the underbridge itself is not a named OSM place. |

*Phase 1b update: Trademore was re-geocoded from the OSM polygon near Lokogoma to a sourced pin in Lugbe (see `docs/01b_revisions.md`); the row above is regenerated from the current `sanity_check_places.csv`.*

**Reading.** Only **Jabi** falls inside the central zone at the point (HAND 4.3 m). Trademore (re-geocoded) is 60 m from it, and Galadimawa, Lugbe and Kwali town
lie 150–210 m from it, with 14–31 % of the land within 500 m in the zone. Lokogoma and the Yangoji ward centroid are
500–700 m away. This is a weak result, and it is expected for three reasons:
- *The points are not the flood sites.* An estate polygon centroid or a ward centroid is not the street that floods.
  Trademore's OSM location was wrong: press reports put it in Lugbe, roughly 12–13 km west of the OSM polygon (fixed in Phase 1b).
  The Yangoji ward centroid sits on a ridge (HAND 187 m).
- *The floods reported in these places are mostly pluvial and drainage-capacity floods.* Examples are blocked
  culverts, a small bridge taking water from upstream districts, and building on drainage channels. HAND
  measures only terrain position relative to a stream.
- *The DEM is a surface model.* In built-up areas building heights raise HAND, so zones shrink exactly where the
  reported floods are.

Phase 4 will test the flood layer properly, against news-coded flood events with hand-checked locations.

## 3. Surface heat

### 3.1 Method (`src/s13_heat_lst.py`)
- **Scenes:** Landsat 8/9 Collection 2 Level-2, path/row 189/054, dry seasons 2013/14–2025/26 (season = Nov–Mar; the
  label is the end year). Candidates had scene cloud ≤ 20 %, ranked November/March first, then December/February, then January,
  with up to 4 tried per season. A scene was kept when ≥ 80 % of FCT cells were valid after masking, and when the median blue surface reflectance
  over the FCT (haze/smoke/Harmattan dust proxy) was ≤ 0.08. Two scenes were kept per season.
- **Mask:** QA_PIXEL bits 0–4 (fill, dilated cloud, cirrus, cloud, cloud shadow), dilated by a further 200 m.
- **LST** = ST_B10 × 0.00341802 + 149.0 − 273.15 (°C), read onto G100 (average resampling).
- **Relative heat** = LST − FCT median LST of the same scene. This removes differences in date and weather between scenes.
  Season value = mean of its scenes. Multi-season mean = mean over the 13 seasons. 126 FCT cells with no valid value
  in any season were filled from the nearest cell.
- **Hotspots** = top 10 / 20 / 30 % of FCT cells by mean relative heat (thresholds +3.11, +2.29 and +1.60 °C above the
  FCT median). **Heat score** = the cell's percentile rank among FCT cells (0–1).
- **Trend** = Theil–Sen slope of the season values, 2014–2026, with a two-sided Mann–Kendall test (normal
  approximation, minimum 9 valid seasons). The slope is in °C/yr *relative to the FCT median*: a positive value
  means the cell warms faster than the FCT as a whole, not absolute warming. Benjamini–Hochberg FDR (q = 0.05) is
  also reported.

### 3.2 Scenes (`data/processed/heat_scenes.csv`)
| Season | Scene ID | Date | Cloud % (scene) | Valid share in FCT | Blue SR median (haze) | FCT median LST °C | Status |
|---|---|---|---|---|---|---|---|
| 2013/14 | LC08_L2SP_189054_20140326_02_T1 | 2014-03-26 | 8.54 | 0.329 | 0.057 | 41.55 | rejected: valid<80% |
| 2013/14 | LC08_L2SP_189054_20131102_02_T1 | 2013-11-02 | 16.69 | 0.74 | 0.0292 | 33.69 | rejected: valid<80% |
| 2013/14 | LC08_L2SP_189054_20140206_02_T1 | 2014-02-06 | 2.36 | 0.928 | 0.0586 | 39.89 | kept |
| 2013/14 | LC08_L2SP_189054_20140222_02_T1 | 2014-02-22 | 5.2 | 0.983 | 0.0613 | 43.24 | kept |
| 2014/15 | LC08_L2SP_189054_20141121_02_T1 | 2014-11-21 | 1.53 | 0.938 | 0.0309 | 34.79 | kept |
| 2014/15 | LC08_L2SP_189054_20141207_02_T1 | 2014-12-07 | 0.41 | 1.0 | 0.0364 | 35.89 | kept |
| 2015/16 | LC08_L2SP_189054_20160315_02_T1 | 2016-03-15 | 1.39 | 1.0 | 0.0566 | 41.9 | kept |
| 2015/16 | LC08_L2SP_189054_20151124_02_T1 | 2015-11-24 | 2.23 | 0.922 | 0.0344 | 33.98 | kept |
| 2016/17 | LC08_L2SP_189054_20161110_02_T1 | 2016-11-10 | 0.01 | 1.0 | 0.0328 | 35.46 | kept |
| 2016/17 | LC08_L2SP_189054_20170318_02_T1 | 2017-03-18 | 5.98 | 0.804 | 0.0668 | 46.57 | kept |
| 2017/18 | LC08_L2SP_189054_20171129_02_T1 | 2017-11-29 | 0.04 | 0.998 | 0.0422 | 38.28 | kept |
| 2017/18 | LC08_L2SP_189054_20180305_02_T1 | 2018-03-05 | 4.31 | 0.975 | 0.0603 | 42.66 | kept |
| 2018/19 | LC08_L2SP_189054_20181116_02_T1 | 2018-11-16 | 9.95 | 0.869 | 0.0326 | 33.66 | kept |
| 2018/19 | LC08_L2SP_189054_20181218_02_T1 | 2018-12-18 | 3.17 | 0.906 | 0.048 | 35.13 | kept |
| 2019/20 | LC08_L2SP_189054_20191119_02_T1 | 2019-11-19 | 2.85 | 0.904 | 0.0305 | 34.11 | kept |
| 2019/20 | LC08_L2SP_189054_20200310_02_T1 | 2020-03-10 | 10.45 | 0.994 | 0.0636 | 47.4 | kept |
| 2020/21 | LC08_L2SP_189054_20210329_02_T1 | 2021-03-29 | 8.61 | 0.985 | 0.0721 | 37.58 | kept |
| 2020/21 | LC08_L2SP_189054_20201223_02_T1 | 2020-12-23 | 1.63 | 0.998 | 0.0523 | 37.97 | kept |
| 2021/22 | LC09_L2SP_189054_20211110_02_T1 | 2021-11-10 | 18.09 | 0.107 | 0.0352 | 33.85 | rejected: valid<80% |
| 2021/22 | LC08_L2SP_189054_20211108_02_T1 | 2021-11-08 | 19.18 | 0.456 | 0.0329 | 36.0 | rejected: valid<80% |
| 2021/22 | LC09_L2SP_189054_20220204_02_T1 | 2022-02-04 | 1.38 | 0.983 | 0.0704 | 38.81 | kept |
| 2021/22 | LC08_L2SP_189054_20220212_02_T1 | 2022-02-12 | 1.72 | 0.981 | 0.0701 | 38.72 | kept |
| 2022/23 | LC09_L2SP_189054_20221119_02_T1 | 2022-11-19 | 0.62 | 0.999 | 0.0419 | 37.65 | kept |
| 2022/23 | LC09_L2SP_189054_20221103_02_T1 | 2022-11-03 | 9.5 | 0.886 | 0.0362 | 36.19 | kept |
| 2023/24 | LC08_L2SP_189054_20240321_02_T1 | 2024-03-21 | 2.89 | 0.996 | 0.0946 | 41.42 | rejected: haze |
| 2023/24 | LC08_L2SP_189054_20231130_02_T1 | 2023-11-30 | 18.34 | 0.906 | 0.0371 | 34.9 | kept |
| 2023/24 | LC08_L2SP_189054_20231216_02_T1 | 2023-12-16 | 0.05 | 0.999 | 0.0458 | 37.3 | kept |
| 2024/25 | LC09_L2SP_189054_20241124_02_T1 | 2024-11-24 | 0.0 | 0.999 | 0.044 | 40.36 | kept |
| 2024/25 | LC08_L2SP_189054_20241116_02_T1 | 2024-11-16 | 0.0 | 1.0 | 0.0393 | 39.53 | kept |
| 2025/26 | LC08_L2SP_189054_20251119_02_T1 | 2025-11-19 | 0.05 | 0.999 | 0.0415 | 38.79 | kept |
| 2025/26 | LC09_L2SP_189054_20260303_02_T1 | 2026-03-03 | 1.08 | 0.995 | 0.0774 | 42.59 | kept |

### 3.3 Results
Hotspot shares (`phase1_hazard_shares.csv`). The FCT shares are 10/20/30 % by construction.

| Unit | Top 10 % hotspot % | Top 20 % hotspot (central) % | Top 30 % hotspot % | Flood (central) + heat (top 20 %) % |
|---|---|---|---|---|
| FCT | 10.0 | 20.0 | 30.0 | 2.6 |
| Abaji | 23.8 | 39.6 | 53.1 | 7.2 |
| Bwari | 2.9 | 6.7 | 11.0 | 0.3 |
| Gwagwalada | 19.4 | 41.9 | 61.6 | 5.8 |
| Kuje | 1.2 | 3.1 | 6.6 | 0.2 |
| Kwali | 15.1 | 28.0 | 38.7 | 3.9 |
| AMAC | 6.4 | 16.1 | 28.9 | 1.0 |

Surface-heat hotspots are concentrated in the west and southwest: Gwagwalada, Abaji and Kwali, where dry-season
cropland and bare, burnt land heat up strongly. The more vegetated, hilly parts of Kuje and Bwari are cool. The central
city (AMAC) is near the FCT median, not a hotspot. Dry-season LST in this savanna landscape is driven more by
bare soil and vegetation than by buildings, so "hotspot" here does not mean "urban heat island".

**Trend 2014–2026: regional pattern, not significant after FDR** (`heat_trend_summary.csv`, `heat_trend_sensitivity.csv`):

| Series | Seasons | Significant relative warming (p < 0.05) | Significant relative cooling (p < 0.05) | After FDR (warming / cooling) |
|---|---|---|---|---|
| Main (all kept scenes) | 13 | **10.5 % of the FCT** | 14.0 % | 0 % / 0 % |
| Sensitivity: Nov/Dec scenes only | 11 | 6.3 % | 10.7 % | n/a |

Median slope over the FCT is −0.027 °C/yr (relative). The warming cells cluster in the east: eastern AMAC and Kuje
along the Nasarawa border, and northeast Bwari. The cooling cells cluster in the west.

How to read the trend:
- With ~760,000 tests, about 2.5 % per direction would pass p < 0.05 by chance. The observed shares are above that,
  but **no cell survives the FDR correction**. With 13 seasons and strong scene-to-scene noise, the trend map shows
  a regional pattern, not proven cell-level change.
- **Scene timing affects the result.** Feb/Mar scenes are hotter (mean FCT median LST 40–43 °C) than Nov/Dec scenes (36–37 °C),
  and three of the last four seasons (2023–2025) have Nov/Dec scenes only. In the main series the slope correlates with
  mean relative heat (r = −0.38): hot western farmland "cools" partly because late-season scenes became rarer.
  The Nov/Dec-only series keeps the same east–west pattern (r = 0.75 with the main slope) but removes the link to
  mean heat (r = −0.05) and lowers the shares. **Use 6–10 % as the range for significant relative warming.**

Figures: `figures/phase1/heat_mean_relative.png`, `heat_trend.png`, and the combined
`flood_heat_hotspots_central.png` (flood score ≥ 0.5 in the central variant, and/or top-20 % heat; 2.6 % of the FCT is both).

## 4. Future heat (`src/s14_future_heat.py`, `data/processed/future_heat_hd35_fct.csv`)
**Source:** World Bank Climate Change Knowledge Portal, CMIP6 0.25° ensemble, indicator `hd35` (days per year with
Tmax > 35 °C), annual-mean climatologies. Files were read from the CCKP public bucket:
`https://wbg-cckp.s3.amazonaws.com/data/cmip6-x0.25/hd35/ensemble-all-{scenario}/climatology-hd35-annual-mean_cmip6-x0.25_ensemble-all-{scenario}_climatology_{median|p10|p90}_{period}.nc`
(the exact URLs are in the CSV). The FCT value is the area-weighted mean of the 19 grid cells of 0.25° that intersect the FCT. For orientation, a Nigeria-wide
mean computed the same way (98.2 / 134.0 / 95.3 days) was within 0.3 days of CCKP's own national API values.

| Period | Scenario | Multi-model median | p10 | p90 | Change of median vs 1995–2014 |
|---|---|---|---|---|---|
| 1995–2014 | historical | 90.6 days | 78.1 | 101.0 | — |
| 2040–2059 | SSP2-4.5 | 133.9 days | 98.6 | 158.9 | **+43.3** |
| 2040–2059 | SSP5-8.5 | 145.7 days | 77.7 | 168.6 | **+55.1** |

Caveats:
- p10/p90 are the 10th and 90th percentiles across models, not a confidence interval. The SSP5-8.5 p10 is below the
  SSP2-4.5 p10, and even below the historical value. This is in CCKP's data, not introduced here; a likely
  cause is that the scenario ensembles differ in which models they include.
- The values vary widely inside the FCT: the historical median ranges from 34.6 to 146.8 days across the 19 cells.
- This is air temperature at 0.25° (~28 km). It does not resolve neighbourhoods and is not comparable with the
  Landsat surface heat above.

## 5. NIHSA Annual Flood Outlook 2026
**Not done.** nihsa.gov.ng's robots.txt disallows the ClaudeBot user agent, so the outlook was not fetched. Once the PDF
is downloaded manually to `data/raw/nihsa/NIHSA_AFO_2026.pdf`, `src/s15_nihsa_afo.py` extracts the FCT lines with their page
numbers to `data/processed/nihsa_afo_2026_fct.csv` (to be checked by hand). Press coverage of the outlook's release:
[ThisDay, 16 Apr 2026](https://www.thisdaylive.com/2026/04/16/fg-unveils-2026-outlook-14000-communities-across-266-lgas-in-33-states-face-high-flood-risk/).

## 6. Limitations
- **Flood:**
  - HAND is a terrain proxy for fluvial flood-proneness. It has no rainfall, return period, depth or drainage
    capacity, so it misses the pluvial and blocked-drain flooding behind many reported Abuja floods.
  - The Copernicus DEM is a surface model (it includes buildings and trees), which biases HAND upward in built-up and
    wooded areas. It also dates from 2011–2015, so newer roads, fills and channels are absent.
  - Zone area depends strongly on the stream threshold (§2.1); this is why three variants are reported.
  - Aqueduct is ≈ 1 km, models riverine floods only, and is identical across scenarios here.
- **Heat:**
  - Surface temperature is not air temperature or human heat stress.
  - Dry-season scenes capture farming and burning cycles, haze and Harmattan dust. The haze screen is a simple
    blue-reflectance threshold.
  - The values are relative to the FCT median, so they say nothing about absolute warming.
  - Two scenes per season is a small sample, and scene timing biases the trend (§3.3).
  - Landsat 9 replaces Landsat 8 in some seasons; both are on the same C2 L2 calibration, and no cross-sensor
    adjustment was applied.
- **Future heat:** coarse grid; percentiles across ensemble members of differing sizes; no bias correction was checked
  here beyond CCKP's own.
- **Sanity check:** the place points are approximate (OSM names, fuzzy matches, a ward centroid). OSM coverage is
  uneven. Trademore's OSM location was wrong and has been replaced by a sourced pin (Phase 1b).
- **Framing:** layers are hazards only. Exposure (population, Phase 3) and growth (Phase 2) come later. No area or
  administration is ranked.

## 7. Files
| Output | Script |
|---|---|
| `data/interim/flood/hand_{1,5,25}km2.tif`, `streams_*.tif`, `flood_zone_{low,central,high}_g30.tif`, `gsw_occurrence_g30.tif` | `s11_flood_hand.py` |
| `data/interim/flood/aqueduct_rp100_*_g100.tif`, `flood_share_*_g100.tif`, `flood_score_*_g100.tif` | `s12_flood_score.py` |
| `data/interim/heat/relheat_mean.tif`, `heat_score.tif`, `heat_hotspot_top{10,20,30}.tif`, `relheat_trend_{slope,p,sig}.tif`, `relheat_season_*.tif`, `scenes/` | `s13_heat_lst.py` |
| `data/processed/stream_threshold_test.csv` | `s11_flood_hand.py` |
| `data/processed/heat_scenes.csv`, `heat_trend_summary.csv`, `heat_trend_sensitivity.csv` | `s13_heat_lst.py` |
| `data/processed/future_heat_hd35_fct.csv` | `s14_future_heat.py` |
| `data/processed/sanity_check_places.csv` | `s16_sanity_places.py` |
| `data/processed/phase1_hazard_shares.csv`, `figures/phase1/*.png` | `s17_phase1_summary.py` |
| tests | `tests/test_phase1.py` |

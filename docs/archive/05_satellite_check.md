# Phase 5: independent satellite check of the flood screening layer

<!-- plan:start -->
## Pre-registered test plan

Written and committed on its own (commit "Phase 5 plan: satellite flood check") **before any satellite flood data
were downloaded**. Before writing it we made metadata-only queries: catalogue, licence and scene counts. No flood
pixels were read. The results section below is generated from CSVs and must follow this plan; any departure is
listed there as a deviation.

### Question
Does land that radar satellites saw flooded in recent rainy seasons fall inside the flood screening layer (flood v2,
frozen since Phase 1b) more often than the layer's share of the land would predict? We ask the same question of the
fluvial (river-valley) zone alone and the pluvial (low-lying / ponding) zone alone.

### Data
| Role | Dataset | Details |
|---|---|---|
| Observed flooding | Copernicus EMS **Global Flood Monitoring (GFM)**, Sentinel-1 IW GRD, ensemble product | Public STAC catalogue `https://stac.eodc.eu/api/v1`, collection `GFM`; Equi7 tile `E039N060T3` (AF020M, 20 m) covers the whole FCT. Layers used: `ensemble_flood_extent` (flood = 1) and `exclusion_mask` (pixels where GFM cannot detect water). No login required (checked on 2026-12-16). |
| Permanent water | JRC Global Surface Water v1.3 occurrence (1984–2020) | Already on the 30 m grid (`data/interim/flood/gsw_occurrence_g30.tif`, Phase 1). |
| Layer tested | Flood v2 zones, 30 m grid (frozen; read only) | `zone_flood_v2_{low,central,high}_g30.tif` (fluvial OR pluvial), `zone_fluvial_fabdem_*_g30.tif`, `zone_pluvial_*_g30.tif`. **Central** is the main variant. |
| River corridor | Stream network, catchment ≥ 25 km² (`streams_25km2.tif`, Phase 1) | Used only for the secondary corridor area. |

**Fallback:** if GFM files cannot be read for a season, use Sentinel-1 RTC (Microsoft Planetary Computer,
`sentinel-1-rtc`, no account needed) for that season only:
- Reference: the median VV backscatter of the dry season (January–March of the same year).
- Flooded pixel: VV < −18 dB **and** at least 3 dB below the reference, on a rainy-season image.

Any season run with the fallback is flagged in the results.

### Dates
- **Rainy seasons:** every GFM acquisition from 1 June to 31 October in **2020, 2022, 2024, 2025 and 2026**. GFM has
  roughly 18–40 items a month over the FCT in these years.
- **Logged events:** every kept event in `flood_events.csv` with a full date from 2015 onward (17 events). For each
  event we take the acquisitions from the event day to 3 days after it.

### Areas
- **Primary:** the four councils along the Gurara and Usuma and their tributaries: **Gwagwalada, Kwali, Abaji and
  Kuje**. A 30 m cell belongs to the area if its centre lies in one of them.
- **Secondary 1:** the whole FCT.
- **Secondary 2:** the river corridor, meaning cells within 2 km of the ≥ 25 km² stream network, inside the four
  councils.

### Processing
1. For each acquisition, read the window of the FCT + 5 km and resample it to the 30 m analysis grid (`G30`) by
   nearest neighbour.
   - *Observed* = the flood-extent value is 0 or 1 (inside the swath) and the exclusion mask is not set.
   - *Flooded* = observed and flood-extent value 1.
   - GFM items from the same day are combined: observed if observed in any item, flooded if flooded in any item.
2. **Permanent water is removed** from everything (numerator and denominator): GSW occurrence > 50 % (the water
   rule of Phase 3b).
3. **Season layers:**
   - *observed* = observed on at least one day;
   - *flooded* = flooded on at least one day (main);
   - *flooded on ≥ 2 days* = sensitivity.

### Metric
For a layer L (central variant), an area A and a season:
- `share_obs_in_L` = flooded cells in A that lie in L ÷ flooded cells in A;
- `share_land_in_L` = observed land cells in A that lie in L ÷ observed land cells in A;
- **enrichment** = `share_obs_in_L` ÷ `share_land_in_L`. A value of 1 means the observed flooding falls in the layer
  only as often as the layer's share of the land.

**Pooled** result (main): counts are summed over the five seasons (cell-seasons). Per-season results are also
reported.

Descriptive only: the share of the layer's observable land seen flooded at least once.

### Uncertainty
**Spatial block bootstrap.** Blocks are 67 × 67 cells of 30 m (2.01 km, the block size used since Phase 3b).
- Blocks inside A are resampled with replacement. A block carries all its seasons together.
- 2,000 resamples, seed 42.
- The interval is the 2.5th–97.5th percentile of the enrichment.
- 5 km blocks are a sensitivity check.

Secondary: the fluvial − pluvial difference in enrichment, using the same paired block resamples.

### Pass rule (decided now; applied per layer, primary area, pooled, central variant, main flooded definition)
- **Not testable (too little detected):** fewer than 1,111 flooded cells (1 km²), or flooded cells in fewer than 10
  blocks. Report this as a result.
- **Agrees with observed flooding:** enrichment > 1 **and** the lower bound of the 2 km bootstrap interval is above 1.
- **Disagrees:** the upper bound of the 2 km interval is below 1.
- **Inconclusive:** anything else.

**Robustness notes** do not change the verdict. They say whether the direction holds under:
- the low and high variants;
- flooded on ≥ 2 days;
- 5 km blocks;
- each secondary area;
- the **channel-removed** run, which also drops cells with any GSW occurrence (> 0) and cells within 60 m of them.
  This removes water inside river channels, which would sit in the fluvial zone trivially.

**Logged events:** descriptive only, with no pass rule. For each event: flooded cells within 2 km of the event's
places in the event window, and how many lie in flood v2.

### What radar cannot see (stated with every result)
Sentinel-1 radar misses:
- floods in **built-up areas**: buildings scatter the signal, and GFM's exclusion mask removes much of the city;
- floods **under trees** or tall crops;
- **short flash floods** that drain before the next pass. The revisit was 6–12 days and only 12 days in 2022–2024
  after Sentinel-1B failed.

It also misses shallow water under vegetation. Wind and smooth dry surfaces can cause false detections. A test of the
flood screening layer against GFM is therefore a test **in the rural river valleys**, not in Abuja city. The urban
reports of Phase 4 cannot be checked this way. If little or nothing is detected, that is reported as the result.

### Licences
GFM: Copernicus Emergency Management Service.
- Free use with the notice "Contains modified Copernicus Emergency Management Service information 2026" (CEMS floods
  licence).
- The GFM terms-of-service page needs a browser and could not be read by a script; see `docs/sources.md`.

JRC GSW: Copernicus / JRC, free with attribution. Flood v2 is derived from FABDEM (CC BY-NC-SA 4.0); maps of it stay
non-commercial and share-alike.
<!-- plan:end -->

## Results (generated from `data/processed/satellite/`; follows the plan above)

**Plan:** committed alone as `ff71c8a` ("Phase 5 plan: satellite flood check", full hash `ff71c8ae77648b7f353eb6d1dd880524b818c885`),
before any flood pixel was downloaded. SHA-256 of the plan block above (line endings normalised):
`e8269c22f6962e2abd6755ff88f9a2c94d58d10856f2c353052ff8b2d47b1487`. `tests/test_phase5.py` checks it is unchanged.

**History rewrite.** Git history was rewritten four times on 17 Dec 2026, before the first push. First rewrite: a source URL that named a flood victim was removed. Second rewrite (Phase 5c): one missing person's personal details, a street and a nearby landmark were replaced by "one person missing" and "(withheld)" in every commit. Third rewrite: the URL of the article that names the missing person, and its headline, were removed from every commit (the URL is held privately). Fourth rewrite (pre-push): the file data/processed/exposure_major_roads_flood.geojson, deleted in Phase 3b because it joined OSM road geometry (ODbL) to FABDEM-derived flood scores (CC BY-NC-SA 4.0), was removed from every commit. Commit hashes from Phase 3 onward changed (plan commit b0a7e2a, then 3ccf221, then 1d47b25, then 8274c32, is now ff71c8a); the plan commit still contains only the plan file, and the plan block is byte-identical.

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

**Licence (update to the plan).** The plan above says the GFM terms-of-service page could not be read by a script. It
was read in a browser on 17 Dec 2026 (https://global-flood.emergency.copernicus.eu/terms-of-service/): it allows
reproduction, distribution, communication to the public, and adaptation or combination with other data; intellectual
property in modified outputs belongs to their creator. Every output here that uses GFM carries the required notice
"Contains modified Copernicus Emergency Management Service information 2026". See `docs/sources.md`, section 16d-1.

**Not a warning.** CEMS data are for information only and are not an early warning; flood-prone terrain in this project is a screening layer, not a forecast or warning.

**Deviations from the plan.**
1. 4 of 582 GFM items have no exclusion mask in the catalogue, so "observed"
   cannot be defined for them and they were skipped. Nothing else changed.
2. The Sentinel-1 fallback was not needed: every season was read from GFM.

### Headline
In the primary area (Gwagwalada, Kwali, Abaji, Kuje), pooled over five rainy seasons, radar saw
**5.19 km²** of flooding (cell-seasons) in 72 of the 2 km blocks.
- **Flood v2 (fluvial or pluvial): agrees with observed flooding (consistent with; not separable from terrain).** Observed flooding falls inside it more often than its share of the land (enrichment 1.66, 2 km interval 1.58–1.71).
- **Fluvial zone alone: agrees with observed flooding (consistent with; not separable from terrain).** Observed flooding falls inside it more often than its share of the land (enrichment 1.83, 2 km interval 1.74–1.89).
- **Pluvial zone alone: agrees with observed flooding.** Observed flooding falls inside it more often than its share of the land (enrichment 2.32, 2 km interval 2.01–2.56). (After the post-hoc terrain control
  it still agrees; see below.)
- **Fluvial vs pluvial:** the pluvial zone's enrichment is higher than the fluvial zone's (difference -0.49, interval -0.72 to -0.21).

**How to read the enrichment.**
- Radar observes mainly low, flat, open land. GFM's exclusion mask removes hills (radar shadow and layover), dense
  vegetation and built-up areas.
- So in the primary area, 59 % of the *observable* land lies in flood v2, against
  25 % of all land in the four councils.
- The enrichment therefore has a ceiling: 1 ÷ the observable share, 1.71 for flood v2.
- Flood v2 reaches 1.66 of that 1.71:
  **97 % of the radar-flooded cells lie inside flood-prone terrain.** The fluvial
  zone holds 97 % of them, and the pluvial zone 47 %.
  The two zones overlap.
- The pluvial zone covers less of the observable land, so its enrichment can be higher while it holds fewer of the
  flooded cells. Enrichment is a ratio of shares, not a ranking of how much flooding each layer catches.

**What this does and does not show.**
- This is a test **in the rural river valleys**, where radar can see open water. It is independent of the news-based
  check of Phase 4, but **not independent of terrain**: GFM itself uses height above drainage (HAND) to decide where
  flooding can be detected, and flood v2's fluvial zone is a HAND threshold. See "Post-hoc: terrain (HAND) control"
  below.
- It says nothing about flooding in Abuja city:
  - GFM's exclusion mask removes most built-up land;
  - across the 17 events checked against radar (the logged events with a full date from 2015 onward), radar
    saw 0 flooded cells within 2 km. 4 events had no acquisition in their window, and around the rest
    little land was observable (events table). Most logged events are urban, and many are short. Radar cannot tell
    whether they flooded.
- Event counts across the project: 21 events kept; 12 held-out events tested; 17 checked against radar.
- Radar misses floods in built-up areas, under trees and tall crops, and short flash floods. Over the FCT the
  exclusion mask hides most of the land on a typical pass.

### Seasons
| season | GFM items | items skipped (no exclusion mask) | acquisition days | days observing the FCT | FCT land observed at least once (km²) | FCT land (km²) | FCT flooded (km²) | primary area observed (km²) | primary area flooded (km²) | primary flooded ≥ 2 days (km²) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2020 | 97 | 0 | 39 | 23 | 1306.9 | 7612.1 | 2.312 | 1050.9 | 2.312 | 0.852 |
| 2022 | 91 | 0 | 35 | 22 | 1306.5 | 7612.1 | 0.877 | 1050.5 | 0.877 | 0.077 |
| 2024 | 95 | 0 | 36 | 23 | 1306.2 | 7612.1 | 0.185 | 1050.2 | 0.185 | 0.077 |
| 2025 | 98 | 2 | 37 | 23 | 1306.4 | 7612.1 | 0.585 | 1050.4 | 0.356 | 0.233 |
| 2026 | 183 | 2 | 71 | 48 | 1306.4 | 7612.1 | 1.869 | 1050.4 | 1.462 | 0.81 |

The primary area had 5.19 km² flooded in total over the five seasons (sum of season extents). The
best-observed single day was **2020-09-05**: 1.31 km² flooded in the primary area, with
1,050 km² observed.

### Test (primary area, pooled, central variant, flooded on ≥ 1 day, GSW > 50 % removed)
| layer | flooded cells (km²) | blocks with flooding | flooded cells in layer | observed land in layer | enrichment | highest possible | 2 km bootstrap 95 % | 5 km bootstrap | verdict |
|---|---|---|---|---|---|---|---|---|---|
| flood v2 (fluvial or pluvial) | 5,768 (5.19) | 72 | 97.1 % | 58.6 % | 1.66 | 1.71 | 1.58–1.71 | 1.57–1.72 | **agrees with observed flooding** (consistent with; not separable from terrain) |
| fluvial alone | 5,768 (5.19) | 72 | 96.9 % | 53.1 % | 1.83 | 1.88 | 1.74–1.89 | 1.72–1.90 | **agrees with observed flooding** (consistent with; not separable from terrain) |
| pluvial alone | 5,768 (5.19) | 72 | 47.0 % | 20.3 % | 2.32 | 4.93 | 2.01–2.56 | 1.97–2.58 | **agrees with observed flooding** |

**Robustness** (enrichment; the verdict uses the main run only):
| layer | low / high variant | flooded ≥ 2 days | FCT | river corridor | channel removed | direction holds in every check |
|---|---|---|---|---|---|---|
| flood v2 (fluvial or pluvial) | 1.42 / 1.10 | 1.69 | 1.61 | 1.60 | 1.67 | yes |
| fluvial alone | 1.30 / 1.14 | 1.86 | 1.76 | 1.73 | 1.84 | yes |
| pluvial alone | 1.89 / 1.91 | 2.10 | 2.32 | 2.24 | 2.90 | yes |

"Channel removed" also drops every cell where JRC GSW ever saw water, plus 60 m around it. It tests whether the result
is just rivers inside their own channels.

**By season** (enrichment; per-season intervals are not computed, so the pooled test is the main result):
| season | flooded km² | flood v2 (fluvial or pluvial) | fluvial alone | pluvial alone |
|---|---|---|---|---|
| 2020 | 2.312 | 1.69 | 1.87 | 2.81 |
| 2022 | 0.877 | 1.71 | 1.88 | 2.36 |
| 2024 | 0.185 | 0.97 | 1.01 | 1.72 |
| 2025 | 0.356 | 1.69 | 1.86 | 1.52 |
| 2026 | 1.462 | 1.65 | 1.82 | 1.77 |

**Fluvial − pluvial difference** (paired block resamples, primary area):
| variant | fluvial | pluvial | difference | 2 km bootstrap 95 % |
|---|---|---|---|---|
| low | 1.30 | 1.89 | -0.59 | -0.93 to -0.20 |
| central | 1.83 | 2.32 | -0.49 | -0.72 to -0.21 |
| high | 1.14 | 1.91 | -0.77 | -0.90 to -0.59 |

### Logged events (descriptive; no pass rule)
| event_id | councils | GFM days (day 0 to +3) | observed land within 2 km (km²) | flooded cells within 2 km | of which in flood v2 | observed share in flood v2 |
|---|---|---|---|---|---|---|
| E2017-06-16 | AMAC | 2017-06-17 | 0.98 | 0 | 0 | 50 % |
| E2017-08-17 | AMAC | none (no GFM acquisition in the window) | 0.0 | 0 | 0 | 0 % |
| E2019-06-06 | AMAC | 2019-06-07 | 1.47 | 0 | 0 | 69 % |
| E2019-07-25 | AMAC | 2019-07-25 | 1.47 | 0 | 0 | 69 % |
| E2019-08-02 | AMAC | none (no GFM acquisition in the window) | 0.0 | 0 | 0 | 0 % |
| E2020-07-25 | AMAC; Gwagwalada | 2020-07-26 | 0.0 | 0 | 0 | 0 % |
| E2020-08-26 | AMAC | 2020-08-29 | 0.0 | 0 | 0 | 0 % |
| E2020-09-20 | AMAC | 2020-09-22 | 0.0 | 0 | 0 | 0 % |
| E2021-09-12 | AMAC | 2021-09-12 | 2.76 | 0 | 0 | 56 % |
| E2022-05-04 | AMAC | 2022-05-05 | 0.0 | 0 | 0 | 0 % |
| E2023-06-23 | AMAC | none (no GFM acquisition in the window) | 0.0 | 0 | 0 | 0 % |
| E2023-07-04 | Kwali | 2023-07-04 | 4.17 | 0 | 0 | 63 % |
| E2023-07-18 | Bwari | 2023-07-21 | 0.0 | 0 | 0 | 0 % |
| E2024-06-24 | AMAC | none (no GFM acquisition in the window) | 0.0 | 0 | 0 | 0 % |
| E2026-08-15 | AMAC | 2026-08-17; 2026-08-18 | 10.97 | 0 | 0 | 65 % |
| E2026-08-18 | AMAC | 2026-08-18; 2026-08-19 | 6.55 | 0 | 0 | 66 % |
| E2026-09-09 | Gwagwalada | 2026-09-10; 2026-09-11; 2026-09-12 | 1.82 | 0 | 0 | 64 % |

0 of 17 logged events have any radar-flooded cell within 2 km in the event window. This was
expected under the plan: the logged events are mostly urban, where radar cannot see water. It is not evidence that
those places did not flood.

![Radar-observed flooding over flood-prone terrain](../../figures/phase5/satellite_flood_over_v2.png)

### Post-hoc: terrain (HAND) control (Phase 5b; not pre-registered)
**Why.** GFM's Product Definition Document (v4.0, 14 Oct 2025, sections 2.2.4 and 4.4) states that the GFM Exclusion
Mask includes a HAND-based sub-layer (HAND-EM): land with HAND ≥ 10 m (HydroSHEDS, from SRTM) is marked "not
flood-prone" and excluded. The DLR and LIST flood algorithms also use HAND to remove false alarms (DLR takes HAND-EM as
an input; LIST removes seeds inside the HAND mask and filters flood objects by their HAND distribution). Flood v2's
fluvial zone is itself a HAND threshold (FABDEM HAND ≤ 5 m, central). So part of the agreement above may come from
both products using height above drainage, not from flood v2 adding information.

**Control.** Same set-up as the main run (primary area, GSW > 50 % removed, flooded on ≥ 1 day, central, five seasons
pooled, 2 km block bootstrap, 2,000 resamples, seed 42), comparing layer and non-layer land *within* 1 m bins of FABDEM
HAND (the HAND flood v2 is built from). HAND-stratified enrichment = observed flooded cells in the layer ÷ the number
expected if, within each HAND bin, flooding fell on layer and non-layer land in proportion to their area; only bins
where the layer covers 5–95 % of the observable land are informative. 1 = the layer adds nothing beyond HAND. Verdict
rule as in the plan, applied post hoc. Script: `src/s48_satellite_hand_control.py`.

| layer | pre-registered enrichment (test above) | HAND bins compared (layer covers 5–95 %) | flooded cells in those bins | HAND-stratified enrichment, post-hoc (2 km interval) | enrichment within those bins | post-hoc verdict |
|---|---|---|---|---|---|---|
| flood v2 (fluvial or pluvial) | 1.66 | 5–inf m | 175 (3 %) | 0.43 (0.00–0.61) | 0.44 (0.00–0.61) | not testable (too little detected) |
| fluvial alone | 1.83 | none | 0 (0 %) | — | — | not testable (the layer is a HAND threshold: no HAND-matched comparison exists) |
| pluvial alone | 2.32 | 0–inf m | 5,766 (100 %) | 1.83 (1.52–2.16) | 2.32 (2.01–2.56) | agrees with observed flooding |

**Result.**
- **Flood v2 and its fluvial zone: the agreement cannot be separated from terrain.** 97 %
  of radar-flooded cells lie at FABDEM HAND < 5 m, where flood v2 covers all land, so there is no like-for-like
  comparison there. The fluvial zone is a pure HAND threshold, so no HAND-matched comparison exists at all. Above 5 m,
  where flood v2 is only the pluvial extension, 175 flooded cells fall: too few to test
  (the plan's minimum is 1,111). Descriptively, those few cells fall in flood v2 *less* often than expected
  (HAND-stratified enrichment 0.43, 0.00–0.61).
  Read the pre-registered "agrees" (consistent with; not separable from terrain) for these two layers as *consistent with* the radar, not as an
  independent test.
- **Pluvial zone: agrees after the HAND control** (HAND-stratified enrichment 1.83,
  1.52–2.16, against its pre-registered 2.32). Within
  the same height above drainage, radar-flooded cells fall more often in the pluvial zone (flat, wet, low-lying cells)
  than on other land. **This is a different test** from the pre-registered enrichments: the
  1.83 here is not comparable with the fluvial zone's pre-registered
  1.83, even though the two numbers may look alike.
- The control's own reproduction of the main run leaves out 7,070 observed
  cell-seasons without a HAND value, so its unstratified enrichments can differ from the test above in the second
  decimal; the table shows the pre-registered values.
- Limits: GFM's HAND-EM uses HydroSHEDS HAND, not FABDEM HAND (14 % of the
  observed land has FABDEM HAND ≥ 10 m), so the control matches on the project's HAND, not on GFM's.


### Outputs
| File | Content |
|---|---|
| `data/processed/satellite/gfm_items.csv` | every GFM item used (window, date, asset URLs; `usable` = has an exclusion mask) |
| `data/processed/satellite/gfm_days.csv` | per acquisition day: items read, observed and flooded km² (FCT + 5 km) |
| `data/processed/satellite/satellite_results.csv` | every area × water rule × definition × block × layer × variant × season |
| `data/processed/satellite/satellite_verdict.csv` | verdict per layer and robustness checks |
| `data/processed/satellite/satellite_fluvial_minus_pluvial.csv` | paired difference with interval |
| `data/processed/satellite/satellite_seasons.csv`, `satellite_events.csv`, `satellite_best_day.csv` | seasons, events, best day |
| `data/processed/satellite/satellite_hand_control.csv`, `satellite_hand_bins.csv` | post-hoc HAND control (Phase 5b) and its 1 m HAND bins |
| `data/processed/satellite/NOTICE.md` | the GFM notice for every CSV in that folder |
| `figures/phase5/satellite_flood_over_v2.png` | best-observed day over flood-prone terrain (notice printed on the figure) |
Built by `src/s42_gfm.py` (download; per-day masks in `data/interim/gfm/`, git-ignored) and
`src/s45_satellite_check.py`. Contains modified Copernicus Emergency Management Service information 2026.

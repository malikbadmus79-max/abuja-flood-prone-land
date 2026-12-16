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

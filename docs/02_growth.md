# Phase 2: Urban growth by decade, and growth into flood zones

*Did Abuja grow into risk? This phase measures where the FCT built up, era by era, and whether new building went
disproportionately onto flood-prone land. Every number comes from a CSV in `data/processed/` named in each section. Scripts:
`src/s24_ndvi.py`, `src/s25_growth.py`, `src/s26_green_cover.py`, `src/s27_phase2_figures.py`. Tests: `tests/test_phase2.py`.*

**Design rule:**
- **Flood:** the historical "growth into risk" analysis uses only the **flood v2** layer (Phase 1b). It is built from terrain
  (bare-earth HAND and pluvial wetness), which changes little over decades, so it can be applied to past growth.
- **Heat:** heat is **not** back-cast. The heat layers measure present-day land cover (2014–2026), so they are used only for
  present-day exposure (Phase 3).
- **Caveat:** the flood layer is "largely" static. Floodplain filling, new drains and channelisation since 1986 are not
  represented, and FABDEM's elevation dates from 2011–2015.

## 1. Method

### 1.1 Built-up by decade
- **Source:** GHS-BUILT-S R2023A (m² of built surface per 100 m cell), resampled to the 100 m study grid with area averaging.
- **Built-up cell:** ≥ 1,000 m² built (≥ **10 %** of the cell). Variants: 5 % and 20 %.
- **Epochs:** GHSL 1985, 1995, 2005, 2015, 2025, labelled c.1986, c.1995, c.2005, c.2015, c.2025.
  **GHSL 2025 is a model projection, not an observation.**
- **New built-up in an era** = built at the end epoch and not at the start. Cells that fell below the threshold would
  count as "lost", but GHSL never decreased here, so loss is 0 in every era.
- **Units:** FCT and the six area councils, with cells assigned by centre.

### 1.2 Growth into flood zones
- **Flood exposure of a set of cells** = mean flood score v2 (baseline): the area-weighted share of their land that is
  flood-prone, with Aqueduct RP100-wet cells counting as fully flood-prone. Variants: low / central / high.
- **Growth-into-risk ratio** = (share of NEW built-up land in flood v2 zones) ÷ (share of ALL land in flood v2 zones),
  within the same unit.
  - **> 1:** new building went disproportionately onto flood-prone land.
  - **< 1:** it avoided flood-prone land.
- **Robust** = the ratio stays on the same side of 1 in all **9** combinations (built-up 5/10/20 % × flood low/central/high).
- **Cumulative:** share of all built-up land in flood v2 zones at each 5-year GHSL epoch, 1975–2030.
- **Population:**
  - **Low estimate:** GHS-POP R2023A, every 5 years 1985–2025.
  - **High estimate:** WorldPop R2025A, 2020 and 2025.
  - Both were reprojected to the 100 m grid with sum resampling, then rescaled so the FCT total equals the source total inside
    the FCT. The rescale factor was 1.0002–1.0017.
  - **People in flood zones** = Σ population × flood score v2.

### 1.3 Green cover (E indicator)
- **Scenes:** Landsat Collection 2 L2 NDVI from one clear **December** scene per epoch, path/row 189/054, with no Landsat 7
  SLC-off scenes. A second December scene fills cloud gaps only.
- **Why December:** clear November or March scenes were not available for every epoch, and keeping the month fixed keeps the
  vegetation stage as similar as possible.
- **Vegetated** = NDVI ≥ 0.30 (variants 0.25 / 0.35), at 100 m.
- **Threshold-free indicator:** the start-epoch NDVI rank of land that later became built-up, ranked within the FCT on the same
  scene. This is unaffected by sensor or date offsets.

| epoch | primary_scene | primary_date | primary_fct_valid | gap_fill_scene | fct_cells_filled | composite_fct_valid | fct_median_ndvi |
|---|---|---|---|---|---|---|---|
| c.1986 | LT05_L2SP_189054_19861226_02_T1 | 19861226 | 0.9757 | LT04_L2SP_189054_19871221_02_T1 | 16076 | 0.9968 | 0.242 |
| c.2001 | LE07_L2SP_189054_20011227_02_T1 | 20011227 | 0.9985 | LE07_L2SP_189054_20021230_02_T1 | 372 | 0.999 | 0.311 |
| c.2014 | LC08_L2SP_189054_20141207_02_T1 | 20141207 | 0.9997 | nan | 0 | 0.9997 | 0.53 |
| c.2024 | LC08_L2SP_189054_20241202_02_T1 | 20241202 | 0.9988 | LC08_L2SP_189054_20231216_02_T1 | 412 | 0.9993 | 0.445 |

These are the same dates Mahmoud et al. (2016) used for 1986, 2001 and 2014.

### 1.4 Cross-check extent: the Federal Capital City (FCC)
- **Mahmoud et al.'s study area:** "the FCC … approximately 400 km²". The paper gives no boundary file.
- **FCC-A (main):** the union of the GRID3 wards that hold the planned city's phases: **City Center 1, Garki 1, Wuse and
  Gwarinpa**, 334 km².
- **FCC-B (wider):** FCC-A plus **Kabusa**, 550 km².
- FCC-A and FCC-B bracket the paper's 400 km². Wards are administrative units, so the match is approximate.

## 2. Results

### 2.1 New built-up area per era, FCT (`growth_built_area_by_era.csv`)
| Era | Built-up at start, km² (10 %) | New built-up, km² (10 %) | New, 5 % variant | New, 20 % variant | Built-up at end, km² (10 %) |
|---|---|---|---|---|---|
| c.1986–1995 | 96.89 | **77.88** | 95.28 | 49.0 | 174.77 |
| c.1995–2005 | 174.77 | **121.33** | 172.02 | 71.16 | 296.1 |
| c.2005–2015 | 296.1 | **200.03** | 199.58 | 181.55 | 496.13 |
| c.2015–2025 | 496.13 | **92.13** | 149.12 | 41.44 | 588.26 |

By area council (km², 10 % threshold):

| Unit | c.1986–1995 | c.1995–2005 | c.2005–2015 | c.2015–2025 |
|---|---|---|---|---|
| FCT | 77.88 | 121.33 | 200.03 | 92.13 |
| AMAC | 49.29 | 72.93 | 115.29 | 48.42 |
| Bwari | 13.37 | 21.75 | 32.75 | 13.97 |
| Gwagwalada | 7.46 | 11.35 | 17.71 | 10.16 |
| Kuje | 3.3 | 7.92 | 18.82 | 9.3 |
| Kwali | 2.84 | 4.57 | 9.23 | 5.86 |
| Abaji | 1.62 | 2.81 | 6.23 | 4.42 |

- **2005–2015 was the largest era:** 200 km² of new built-up land.
- **AMAC took 53–63 % of new built-up land** in every era.
- **The 2015–2025 drop (92 km²) partly reflects GHSL's 2025 projection, not only a slowdown.** Treat that era with caution.

### 2.2 Growth-into-risk ratio by era (`growth_into_risk_ratio.csv`, `growth_into_risk_robustness.csv`)
Each cell shows the central ratio (10 % built-up, flood v2 central) and, in brackets, the range across the 9 variant
combinations. **Bold** = direction robust across all 9.

| Unit | c.1986–1995 | c.1995–2005 | c.2005–2015 | c.2015–2025 |
|---|---|---|---|---|
| FCT | 0.98 (0.78–1.12) | 0.93 (0.74–1.10) | 0.98 (0.73–1.11) | 1.00 (0.78–1.06) |
| AMAC | 1.02 (0.72–1.13) | 0.98 (0.78–1.11) | 1.06 (0.79–1.15) | 1.07 (0.92–1.12) |
| Bwari | **1.36** (1.01–1.49) | 1.16 (0.91–1.37) | 1.22 (0.90–1.34) | 1.26 (0.94–1.26) |
| Gwagwalada | **1.18** (1.05–1.37) | **1.04** (1.03–1.14) | **1.08** (1.02–1.10) | **0.92** (0.84–0.97) |
| Kuje | 1.00 (0.32–1.34) | 0.96 (0.82–1.23) | 1.02 (0.78–1.25) | **1.21** (1.21–1.35) |
| Kwali | **1.56** (1.24–1.59) | **1.69** (1.38–1.87) | **1.49** (1.24–1.67) | 1.20 (0.75–1.29) |
| Abaji | **0.82** (0.51–1.00) | 0.83 (0.53–1.01) | **0.81** (0.54–0.99) | 0.90 (0.70–1.02) |

**What this shows:**
- **FCT-wide: no.** In every era the central ratio is 0.93–1.00, and the direction is not robust. Taken as a whole, the FCT
  built on flood-prone land roughly in proportion to how much of its land is flood-prone. It did not build there
  disproportionately.
- **Kwali: yes, robustly, for three decades.** New building was 1.49–1.69× as likely to be on flood-prone land as land in
  general (c.1986–2015). The 2015–2025 era is still above 1 but not robust.
- **Gwagwalada: yes, robustly, until 2015** (1.04–1.18), then robustly *below* 1 in 2015–2025 (0.92).
- **Kuje:** robustly above 1 only in 2015–2025 (1.21).
- **Bwari:** robustly above 1 in c.1986–1995 (1.36). The central ratio stays above 1 afterwards, but the direction is not robust.
- **AMAC:** close to 1 in every era (0.98–1.07); not robust.
- **Abaji:** below 1 (0.81–0.90), robustly so in two eras.

### 2.3 Cumulative: share of built-up land in flood zones (`growth_cumulative_built_in_flood.csv`)
| Epoch | Built-up km² (10 %) | Share of built-up in flood v2 (central), 5% | Share of built-up in flood v2 (central), 10% | Share of built-up in flood v2 (central), 20% | 10 %, flood low | 10 %, flood high |
|---|---|---|---|---|---|---|
| c.1986 | 96.89 | 23.8 % | 23.5 % | 22.2 % | 11.0 % | 47.6 % |
| 1995 | 174.77 | 23.8 % | 23.5 % | 22.4 % | 10.8 % | 47.5 % |
| 2005 | 296.1 | 23.2 % | 23.0 % | 22.2 % | 10.3 % | 47.0 % |
| 2015 | 496.13 | 23.4 % | 23.2 % | 22.0 % | 10.5 % | 47.0 % |
| 2025 (proj.) | 588.26 | 23.4 % | 23.2 % | 21.9 % | 10.8 % | 46.7 % |

For comparison, the share of all FCT land in flood v2 zones is 12.9 % (low), 23.9 % (central) and 42.3 % (high). In the central
variant, the built-up share stays within about 1 point of the all-land share at every epoch (22.9–24.0 % vs 23.9 %): built-up
land grew sixfold without becoming more, or less, flood-prone on average. The variants disagree on where built-up land sits.
It is under-represented in the low variant (10.3–11.3 % vs 12.9 %: HAND ≤ 2 m, the wettest TWI cells) and over-represented in
the high variant (46.6–48.1 % vs 42.3 %: HAND ≤ 10 m). Settlements sit on gently low ground near streams more than on the lowest
land itself.

By council, c.1986 vs 2025 (10 %, central):

| Unit | Epoch | Built-up km² | Share of built-up in flood v2 | Share of all land in flood v2 |
|---|---|---|---|---|
| FCT | c.1986 | 96.89 | 23.5 % | 23.9 % |
| FCT | 2025 | 588.26 | 23.2 % | 23.9 % |
| AMAC | c.1986 | 50.49 | 20.2 % | 20.4 % |
| AMAC | 2025 | 336.42 | 21.0 % | 20.4 % |
| Bwari | c.1986 | 18.09 | 23.0 % | 17.0 % |
| Bwari | 2025 | 99.93 | 21.3 % | 17.0 % |
| Gwagwalada | c.1986 | 12.36 | 35.4 % | 31.3 % |
| Gwagwalada | 2025 | 59.04 | 33.5 % | 31.3 % |
| Kuje | c.1986 | 6.01 | 14.1 % | 20.0 % |
| Kuje | 2025 | 45.35 | 20.1 % | 20.0 % |
| Kwali | c.1986 | 5.74 | 34.3 % | 26.0 % |
| Kwali | 2025 | 28.24 | 37.3 % | 26.0 % |
| Abaji | c.1986 | 4.2 | 28.3 % | 33.6 % |
| Abaji | 2025 | 19.28 | 28.3 % | 33.6 % |

### 2.4 People living in flood zones (`growth_population_in_flood.csv`)
| Product | Year | FCT population | In flood v2 (central) | Share | low–high variants |
|---|---|---|---|---|---|
| GHS-POP (low) | 1985 | 311,168 | 72,722 | 23.4 % | 34,283–149,501 |
| GHS-POP (low) | 1990 | 455,084 | 107,310 | 23.6 % | 50,045–219,250 |
| GHS-POP (low) | 1995 | 673,543 | 157,215 | 23.3 % | 71,422–322,593 |
| GHS-POP (low) | 2000 | 991,798 | 227,422 | 22.9 % | 100,388–471,507 |
| GHS-POP (low) | 2005 | 1,441,225 | 329,054 | 22.8 % | 143,538–685,012 |
| GHS-POP (low) | 2010 | 1,851,703 | 421,188 | 22.8 % | 182,075–879,648 |
| GHS-POP (low) | 2015 | 2,318,348 | 525,457 | 22.7 % | 226,026–1,099,971 |
| GHS-POP (low) | 2020 | 2,898,958 | 651,647 | 22.5 % | 280,506–1,366,691 |
| GHS-POP (low) | 2025 | 3,393,028 | 768,716 | 22.7 % | 336,715–1,598,804 |
| WorldPop R2025A (high) | 2020 | 4,652,826 | 1,070,572 | 23.0 % | 509,191–2,139,992 |
| WorldPop R2025A (high) | 2025 | 5,169,651 | 1,188,447 | 23.0 % | 565,049–2,376,390 |

By area council, c.1986 vs 2025 (central, with the low–high flood-variant range):

| Unit | c.1986 GHS-POP: people in flood v2 (central) | low–high | 2025 GHS-POP (low est.) | low–high  | 2025 WorldPop (high est.) | low–high   |
|---|---|---|---|---|---|---|
| FCT | 72,722 (23.4 %) | 34,283–149,501 | 768,716 (22.7 %) | 336,715–1,598,804 | 1,188,447 (23.0 %) | 565,049–2,376,390 |
| AMAC | 32,392 (19.0 %) | 13,198–74,825 | 321,179 (19.3 %) | 133,579–710,385 | 632,960 (20.5 %) | 277,127–1,339,326 |
| Bwari | 8,062 (20.6 %) | 3,444–16,449 | 105,940 (20.3 %) | 44,897–220,556 | 201,443 (21.6 %) | 89,983–403,233 |
| Gwagwalada | 17,491 (37.0 %) | 11,541–29,634 | 164,536 (31.8 %) | 80,931–318,018 | 176,777 (35.0 %) | 107,951–302,884 |
| Kuje | 3,304 (14.9 %) | 1,153–8,866 | 52,277 (16.6 %) | 20,750–122,422 | 64,746 (20.0 %) | 31,864–136,015 |
| Kwali | 5,588 (33.4 %) | 2,112–11,105 | 88,338 (37.9 %) | 39,135–160,186 | 75,290 (38.0 %) | 38,720–129,821 |
| Abaji | 5,884 (38.5 %) | 2,836–8,622 | 36,447 (25.2 %) | 17,423–67,237 | 37,231 (28.2 %) | 19,404–65,112 |

- **Central estimate:** about **73,000** people (23.4 %) lived in flood v2 zones c.1986. By 2025 it was **0.77 million**
  (GHS-POP, 22.7 %) to **1.19 million** (WorldPop, 23.0 %).
- **Range:** across flood variants, 2025 spans **0.34–2.38 million**.
- **The number grew about 11-fold on GHS-POP alone** (16-fold if WorldPop 2025 is set against GHS-POP c.1986). **The share stayed about the same:** people in flood zones grew in step with
  population.
- **The highest shares are in Kwali** (38 % in 2025, up from 33 %) **and Gwagwalada** (32 %, down from 37 %).

Population totals match the source totals inside the FCT (`growth_population_totals_check.csv`):

| product | year | fct_total_source | fct_total_g100 | rescale_factor |
|---|---|---|---|---|
| GHS-POP (low) | 1985 | 311168 | 311168 | 1.00167 |
| GHS-POP (low) | 1990 | 455084 | 455084 | 1.00138 |
| GHS-POP (low) | 1995 | 673543 | 673543 | 1.00164 |
| GHS-POP (low) | 2000 | 991799 | 991798 | 1.00146 |
| GHS-POP (low) | 2005 | 1441225 | 1441225 | 1.00094 |
| GHS-POP (low) | 2010 | 1851703 | 1851703 | 1.00065 |
| GHS-POP (low) | 2015 | 2318348 | 2318348 | 1.00046 |
| GHS-POP (low) | 2020 | 2898958 | 2898958 | 1.00036 |
| GHS-POP (low) | 2025 | 3393028 | 3393028 | 1.00026 |
| WorldPop R2025A (high) | 2020 | 4652826 | 4652826 | 1.00024 |
| WorldPop R2025A (high) | 2025 | 5169652 | 5169651 | 1.00023 |

### 2.5 Green cover (approximate) (`green_cover_by_epoch.csv`, `green_cover_change_by_period.csv`, `green_cover_new_built_ndvi_rank.csv`)
| Epoch | Sensor | Vegetated share, NDVI ≥ 0.25 | ≥ 0.30 | ≥ 0.35 | FCT median NDVI |
|---|---|---|---|---|---|
| c.1986 | TM | 40.9 % | 11.8 % | 3.4 % | 0.242 |
| c.2001 | ETM+ | 85.8 % | 56.6 % | 29.4 % | 0.311 |
| c.2014 | OLI | 97.6 % | 96.0 % | 93.5 % | 0.53 |
| c.2024 | OLI | 95.2 % | 91.7 % | 83.8 % | 0.445 |

**Absolute NDVI thresholds are not comparable across these dates.** The vegetated share swings from 12 % (Dec 1986) to 96 %
(Dec 2014). Single-date dry-season NDVI mostly tracks that year's rainfall and senescence timing: Dec 1986 followed the
1980s droughts, and the Dec 2014 scene is much greener than the other three. On top of that, OLI (2014, 2024) reads systematically higher NDVI
than TM/ETM+. So:

- **c.1986 → c.2001 (TM → ETM+, similar sensors):** vegetated area rose sharply at every threshold. That is consistent with the
  post-drought recovery Mahmoud et al. also report for 1986–2001, but the size of the rise reflects the two dates. It is not
  a measured change in cover.
- **c.2001 → c.2014 (ETM+ → OLI):** crosses sensors; **not interpretable as change**. The figures are in the CSV, flagged.
- **c.2014 → c.2024 (OLI → OLI, both early December): the only defensible area change.** Vegetated land fell by
  **323 km²** (95.9 % → 91.7 % of the FCT) at NDVI ≥ 0.30. The range across thresholds is 180–738 km². The loss is
  concentrated around the expanding city edges in AMAC and Bwari (figure `ndvi_change.png`).

| Period | Comparability | NDVI threshold | Veg. start km² | Veg. end km² | Change km² | GHSL period | New built-up km² | New built-up that was vegetated at start | All land vegetated at start |
|---|---|---|---|---|---|---|---|---|---|
| c.1986–c.2001 | same/similar sensor | 0.25 | 3107.0 | 6519.9 | 3412.9 | 1985–2000 | 116.53 | 25.7 % | 40.9 % |
| c.1986–c.2001 | same/similar sensor | 0.3 | 895.2 | 4302.1 | 3407.0 | 1985–2000 | 116.53 | 1.3 % | 11.8 % |
| c.1986–c.2001 | same/similar sensor | 0.35 | 254.9 | 2236.8 | 1981.9 | 1985–2000 | 116.53 | 0.1 % | 3.4 % |
| c.2001–c.2014 | cross-sensor, not interpretable as change | 0.25 | 6535.1 | 7427.7 | 892.7 | 2000–2015 | 282.56 | 54.2 % | 85.8 % |
| c.2001–c.2014 | cross-sensor, not interpretable as change | 0.3 | 4311.6 | 7304.4 | 2992.8 | 2000–2015 | 282.56 | 12.9 % | 56.6 % |
| c.2001–c.2014 | cross-sensor, not interpretable as change | 0.35 | 2241.8 | 7120.2 | 4878.5 | 2000–2015 | 282.56 | 2.0 % | 29.4 % |
| c.2014–c.2024 | same/similar sensor | 0.25 | 7430.4 | 7250.5 | -179.8 | 2015–2025 | 92.13 | 94.3 % | 97.6 % |
| c.2014–c.2024 | same/similar sensor | 0.3 | 7307.0 | 6983.8 | -323.1 | 2015–2025 | 92.13 | 89.3 % | 96.0 % |
| c.2014–c.2024 | same/similar sensor | 0.35 | 7122.8 | 6385.1 | -737.8 | 2015–2025 | 92.13 | 81.3 % | 93.5 % |

**Was the land that became built-up green before? Mostly not, by the threshold-free measure:**

| Period | Sensors | Unit | New built-up km² | Median start-NDVI rank of new built-up (0.5 = typical) | In greenest half | In greenest quarter |
|---|---|---|---|---|---|---|
| c.1986–c.2001 | TM→ETM+ | FCT | 116.53 | 0.385 | 35.3 % | 9.9 % |
| c.1986–c.2001 | TM→ETM+ | Abaji | 2.32 | 0.19 | 23.3 % | 6.9 % |
| c.1986–c.2001 | TM→ETM+ | Bwari | 18.65 | 0.341 | 25.6 % | 6.3 % |
| c.1986–c.2001 | TM→ETM+ | Gwagwalada | 10.42 | 0.252 | 8.3 % | 0.6 % |
| c.1986–c.2001 | TM→ETM+ | Kuje | 4.73 | 0.271 | 8.2 % | 0.6 % |
| c.1986–c.2001 | TM→ETM+ | Kwali | 4.4 | 0.24 | 7.3 % | 0.9 % |
| c.1986–c.2001 | TM→ETM+ | AMAC | 76.01 | 0.461 | 45.1 % | 13.2 % |
| c.2001–c.2014 | ETM+→OLI | FCT | 282.56 | 0.159 | 8.7 % | 1.3 % |
| c.2001–c.2014 | ETM+→OLI | Abaji | 8.34 | 0.158 | 9.0 % | 2.4 % |
| c.2001–c.2014 | ETM+→OLI | Bwari | 49.15 | 0.14 | 8.8 % | 2.0 % |
| c.2001–c.2014 | ETM+→OLI | Gwagwalada | 26.1 | 0.126 | 2.7 % | 0.1 % |
| c.2001–c.2014 | ETM+→OLI | Kuje | 25.31 | 0.209 | 10.3 % | 0.6 % |
| c.2001–c.2014 | ETM+→OLI | Kwali | 12.24 | 0.154 | 7.8 % | 0.7 % |
| c.2001–c.2014 | ETM+→OLI | AMAC | 161.42 | 0.165 | 9.5 % | 1.3 % |
| c.2014–c.2024 | OLI→OLI | FCT | 92.13 | 0.193 | 15.6 % | 4.8 % |
| c.2014–c.2024 | OLI→OLI | Abaji | 4.42 | 0.171 | 10.0 % | 3.9 % |
| c.2014–c.2024 | OLI→OLI | Bwari | 13.97 | 0.178 | 12.3 % | 3.1 % |
| c.2014–c.2024 | OLI→OLI | Gwagwalada | 10.16 | 0.214 | 12.2 % | 1.2 % |
| c.2014–c.2024 | OLI→OLI | Kuje | 9.3 | 0.339 | 23.8 % | 6.5 % |
| c.2014–c.2024 | OLI→OLI | Kwali | 5.86 | 0.151 | 9.6 % | 2.4 % |
| c.2014–c.2024 | OLI→OLI | AMAC | 48.42 | 0.175 | 17.0 % | 6.1 % |

- **Newly built land was less green than the typical FCT cell** at the start of every period. Median start-NDVI rank was
  0.39 (c.1986–2001), 0.16 (c.2001–2014) and 0.19 (c.2014–2024).
- **Only 9–35 % of it came from the greener half of the land.** Building mostly went onto already cleared or farmed land
  next to existing settlements. This agrees with Mahmoud et al.: most new built-up land came from "bare/arable land".
- **By absolute threshold the result looks different.** In c.2014–2024, 89 % of new built-up land had NDVI ≥ 0.30 in Dec 2014,
  but so did 96 % of all land; at that date the threshold says little.

### 2.6 Cross-check with Mahmoud et al. (2016) (`growth_fcc_crosscheck.csv`)
- **What the paper reports:** "urban areas increased by more than 11 % between 1986 and 2001 … 17 % between 2001 and 2014",
  based on its error-adjusted areas.
- **What those numbers mean:** the error-adjusted matrices (their Table 6) give built-up shares of the study area of
  **9.1 % (1986), 20.8 % (2001) and 37.8 % (2014)**. So "11 %" and "17 %" are **percentage-point increases in the built-up
  share**: +11.6 and +17.0. The pixel-count maps give 5.3 %, 20.0 % and 42.9 % (+14.8, +22.8). The text also reports an
  "actual built-up extent in 2014 [of] 40.4 %".
- **A unit problem in the paper:** the absolute areas in its Tables 10 and 12 are labelled "ha" but sum to about 3.46 million,
  roughly 87 times the stated ~400 km² (40,000 ha). Only shares were compared here.

| Extent | Area km² | GHSL epoch | Built-up cells ≥ 5 % | ≥ 10 % | ≥ 20 % | Built surface fraction |
|---|---|---|---|---|---|---|
| FCC-A (4 wards) | 334.2 | 1985 | 15.4 % | 10.8 % | 6.0 % | 3.3 % |
| FCC-A (4 wards) | 334.2 | 1990 | 18.5 % | 13.2 % | 7.6 % | 4.0 % |
| FCC-A (4 wards) | 334.2 | 2000 | 29.8 % | 24.9 % | 18.0 % | 8.0 % |
| FCC-A (4 wards) | 334.2 | 2015 | 51.2 % | 43.6 % | 32.8 % | 14.1 % |
| FCC-B (A + Kabusa) | 549.7 | 1985 | 10.2 % | 6.9 % | 3.9 % | 2.2 % |
| FCC-B (A + Kabusa) | 549.7 | 1990 | 12.4 % | 8.6 % | 4.9 % | 2.6 % |
| FCC-B (A + Kabusa) | 549.7 | 2000 | 20.5 % | 16.7 % | 11.9 % | 5.5 % |
| FCC-B (A + Kabusa) | 549.7 | 2015 | 42.1 % | 35.5 % | 26.5 % | 11.8 % |

| Comparison (percentage points) | 1986→2001 | 2001→2014 | Built-up share at end |
|---|---|---|---|
| Mahmoud et al., error-adjusted | **+11.6** | **+17.0** | 37.8 % (2014) |
| Mahmoud et al., mapped (pixel count) | +14.8 | +22.8 | 42.9 % |
| GHSL, FCC-A, ≥ 10 % (1985→2000→2015) | **+14.1** | **+18.8** | 43.6 % |
| GHSL, FCC-A, ≥ 20 % | +11.9 | +14.8 | 32.8 % |
| GHSL, FCC-B, ≥ 10 % | +9.8 | +18.7 | 35.5 % |

**The two agree well.** GHSL reproduces both the size of the rise and its acceleration after 2001. At the main settings
(FCC-A, 10 %), it gives +14.1 and +18.8 points against the paper's +11.6 and +17.0, and it ends at 43.6 % against 37.8–42.9 %.
The differences sit within the spread created by the FCC extent and the built-up threshold. GHSL epochs are also offset by a
year from the paper's dates.

**Not comparable:** the built *surface* fraction (GHSL m² of roofs, i.e. 14 % of FCC-A in 2015). Mahmoud's "built-up" class is
a land-cover class that includes roads, compounds and mixed pixels, and corresponds to the cell-share measure, not the
surface fraction.

## 3. Robustness, in brief
- **FCT-wide "growth into risk":** not supported. The ratio is about 1 (0.93–1.00), with no robust direction in any era.
  The cumulative share of built-up land in flood zones is flat at 23–24 % (central) from c.1986 to 2025.
- **Council-level "growth into risk":** robust in **Kwali** (three eras), **Gwagwalada** (three eras, reversing after 2015),
  **Bwari** (c.1986–1995) and **Kuje** (2015–2025).
- **Growth away from flood land:** robust in **Abaji** (two eras) and **Gwagwalada** in 2015–2025.
- **The number of people in flood zones grew about 10-fold** (73k → 0.77–1.19 million, central) because the population grew,
  not because the share rose.

## 4. Limitations
- **GHSL is modelled.** GHS-BUILT-S is derived from Landsat and Sentinel-2 with a statistical model, its early epochs
  (1975–1990) rest on sparser imagery, and **2025 is a projection**. GHS-POP is a disaggregation of census data, not a
  count, and its 2025 epoch is projected. WorldPop R2025A is an alpha release.
- **The flood layer is static and present-day.** It uses FABDEM terrain (2011–2015) and 1984–2020 water occurrence. Past
  floodplain filling, drainage works and channelisation are not modelled. A cell's flood-proneness in 1986 is assumed
  equal to today's.
- **Heat is present-day only** (2014–2026 Landsat and MODIS) and is deliberately not used for past eras.
- **NDVI is cross-sensor and single-date.** TM, ETM+ and OLI differ in band response, and dry-season NDVI on one December day
  depends on that year's rains. Area changes are interpretable only within same-sensor pairs, and even then are approximate.
  The threshold-free rank measure is the more reliable result.
- **The FCC extent is approximate:** administrative wards, bracketed by two versions. The comparison uses shares because the
  paper's area units are inconsistent.
- **Small denominators:** in Abaji, Kwali and Kuje, a few km² of new built-up land per era makes ratios noisy. The variant
  range shows this.
- **Framing:** eras are by decade. Nothing here scores or ranks any administration.

## 5. Figures (`figures/phase2/`)
- `built_up_by_decade.png`: built-up cells at c.1986, 1995, 2005, 2015, 2025 (small multiples)
- `growth_new_by_era_flood.png`: new built-up per era, coloured by flood-proneness
- `growth_into_risk_ratio.png`: ratio by era for the FCT and each council, with the variant range
- `population_in_flood_zones.png`: people in flood v2 zones over time (GHS-POP low estimate with variant band; WorldPop high
  estimate)
- `ndvi_change.png`: vegetation change c.1986→c.2001 and c.2014→c.2024 (same-sensor pairs only)
- `timelapse/built_1985.png` … `built_2025.png`: nine frames, one per 5-year epoch, same extent and style (for the web
  map and carousel)

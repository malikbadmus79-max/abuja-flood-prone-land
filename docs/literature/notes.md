# Literature notes

Status: Phase 0 literature check, 13 Dec 2026. Page numbers refer to the PDFs saved in this folder.

---

## 1. Ibenegbu et al. (2026): the closest prior study

**Citation.** Ibenegbu, E. J., Awolu, A. S., Igweamaka, N. O., Omotayo, O. R. & Obi, V. E. (2026).
*Spatiotemporal assessment of compound urban heat and flood exposure in Abuja, Nigeria (2000–2025):
integrating land surface temperature, extreme rainfall, flood susceptibility and population distribution.*
Openscholar Reports R100022. DOI [10.53832/openscholar-reports.r100022](https://doi.org/10.53832/openscholar-reports.r100022).
Zenodo record [24742574](https://zenodo.org/records/24742574). Licence: CC BY 4.0.
File: `Ibenegbu_2026_Abuja_heat_flood_exposure_zenodo24742574.pdf` (38 pp.).

### Data (Sect. 3.3, p. 14)
| Theme | Dataset | Notes |
|---|---|---|
| LULC and LST | Landsat Collection 2 Level-2 (incl. ST product), 2000–2025 | Six observation periods are shown in the figures. Scene IDs, dates and sensors are **not listed**. |
| Rainfall | CHIRPS daily, 0.05°, 2000–2025 | Used for the Rx1day, Rx5day and R95p indices |
| Terrain | "a digital elevation model" | Product and resolution **not named** |
| Drainage, soils | "relevant geospatial datasets" | **Not named** |
| Population | Gridded, "including WorldPop" | Year and version **not stated** |
| Flood records | "Flood occurrence records" | **Not described**. No inventory is shown. |
| Boundary | FCT, 6 area councils | Source not stated. Paper gives the area as "7,315–8,000 km²". |

### Methods (Sect. 3.4–3.8)
- LST from the Landsat C2 L2 ST band (scale/offset applied). Five fixed classes: <29, 29–32, 32–35, 35–37, >37 °C. Also a 2025 "relative heat-hotspot" map in 5 classes; the method isn't stated.
- LULC in 5 classes (built-up, vegetation, bare, water, cropland). Classifier **not stated**, with **no accuracy assessment** (the authors acknowledge this, p. 30).
- Extreme rainfall: Rx1day, Rx5day and R95p, with mean maps and trend maps. **No trend coefficients or significance** (acknowledged, p. 20).
- Flood Susceptibility Index (5 classes) from elevation, slope, drainage, soil, land cover and rainfall. The weighting/combination method is **not stated**.
- Overlay of "high heat" × "high flood" into four classes (heat only / flood only / both / neither). Area share by area council; population density shown on a map.

### Findings with numbers
- Share of each area council's area classed as **both** high heat and high flood susceptibility (Fig. 9, pp. 23–24):
  Gwagwalada **52.71 %**, Abaji **37.15 %**, Kwali **30.83 %**, AMAC **14.51 %**, Kuje **9.01 %**, Bwari **6.93 %**.
- Rainfall index ranges (2000–2025 mean, FCT): Rx1day ≈ **42.3–54.9 mm**; Rx5day ≈ **87.1–115.5 mm**; R95p ≈ **192.3–266.3 mm** (p. 19).
  Increasing trends appear in the north and north-east, decreasing in the south (maps only, p. 20).
- Qualitative findings: built-up land is concentrated in the north and centre; higher LST in the north and west; heat-flood overlap concentrated in the west, north-west and parts of the centre.
- The paper cites Koko et al. (2021) for Abuja Metropolis: mean LST rose from **30.65 °C (1990) to 32.69 °C (2019)** (p. 2).
- **No** class-area statistics, transition matrices, exposed-population counts or validation metrics are reported (pp. 16, 25, 30–31).

### What it does NOT cover (relevant to our plan)
| Gap | In Ibenegbu et al.? | Our plan |
|---|---|---|
| Critical services (schools, health facilities, roads) | **No.** Recommended for the future ("emergency access", p. 30). | GRID3 schools and health facilities, OSM roads (Method 3) |
| Validation against real flood events | **No.** No inventory, hit rate or false-alarm check (acknowledged, pp. 27, 31). | News-coded 2018–2026 events; hit rate vs random baseline (Method 4) |
| Pre-2000 growth | **No.** Starts in 2000. | GHSL 1975–2030; Landsat ~1986 (Method 2) |
| Growth *into* hazard zones (timing of build-up in flood/heat zones) | **No.** Static overlay only. | Share of new built-up per decade in hotspots |
| Exposed population counts | **No.** Density map only (p. 25). | People counts by area council and ward |
| Threshold / weighting sensitivity | **No** (acknowledged, p. 31) | Low / central / high variants; "robust only if all three agree" |
| Modelled flood hazard with return periods | **No.** Index only. | WRI Aqueduct RP10/25/100, baseline + 2050, plus a HAND proxy |
| Future climate | **No** | Aqueduct 2050; one heat indicator for 2050 |
| Open code and data | **No.** No repository, code or data statement found in the PDF. | Open repo, tests, `docs/sources.md` |
| Ward-level results | **No.** Area councils only. | Wards where data allows (GRID3 operational wards) |

### Overlap with our plan
**About 30 %, partial.** Same study area (FCT, 6 area councils), same two hazards, Landsat C2 L2 LST and gridded population.
Our "heat" component (relative dry-season LST) overlaps most. Their area-council percentages are a **benchmark to compare against, not to reproduce**: their flood layer is a susceptibility index with unstated weights, ours is modelled inundation plus HAND.
Everything else in our plan is not in their paper: growth 1986–2000, growth into hazard zones by decade, services and roads, validation, sensitivity, open code. Our positioning in PROJECT_PLAN.md holds.
One point to check later: their high-overlap councils (Gwagwalada, Abaji, Kwali) are mostly peri-urban and rural. Our exposure-weighted (people, services) view may rank areas differently, which is worth reporting neutrally.

---

## 2. Mahmoud et al. (2016)

**Citation.** Mahmoud, M. I., Duker, A., Conrad, C., Thiel, M. & Ahmad, H. S. (2016). Analysis of settlement expansion and
urban growth modelling using geoinformation for assessing potential impacts of urbanization on climate in Abuja City,
Nigeria. *Remote Sensing*, 8(3), 220. DOI [10.3390/rs8030220](https://doi.org/10.3390/rs8030220). Open access, CC BY.
File: `Mahmoud_2016_RemoteSensing_8_220.pdf`.

- Study area: the **Federal Capital City (FCC), ≈ 400 km²**, not the whole FCT (p. 4).
- Data: Landsat 5 TM **26 Dec 1986**, Landsat 7 ETM+ **27 Dec 2001** and Landsat 8 OLI **7 Dec 2014**, all from EarthExplorer (Table 2).
  - The 1986 scene is in our inventory (`LT05_L2SP_189054_19861226_02_T1`, 3 % cloud).
- Method: SVM LULC classification. Overall accuracy **82 / 92 / 92 %** (pixel count) and **69 / 91 / 91 %** (error-adjusted area) for 1986 / 2001 / 2014. Land Change Modeler (IDRISI) projection to 2050.
- Finding: urban area grew **> 11 %** (1986–2001) and **17 %** (2001–2014), error-adjusted.
- Use for us: an independent check on early growth in the FCC (1986 baseline), to compare with GHSL 1985/1990. It also shows that 1986 accuracy is clearly lower (69 % EAA), which matches our "older imagery less accurate" limitation.

## 3. Mshelia et al. (2024)

**Citation.** Mshelia, Y. S., Onywere, S. M. & Letema, S. (2024). Modeling the spatial dynamics of land cover transitions and
vegetation conditions in Abuja city, Nigeria. *Urbanization, Sustainability and Society*, 1(1), 115–132.
DOI [10.1108/USS-12-2023-0026](https://doi.org/10.1108/USS-12-2023-0026). Open access (Emerald, listed in DOAJ).
- From the abstract (full text not yet read): land-cover transitions in Abuja city since 1991, with future projection. NOAA night-time lights for 2014–2022. Vegetation condition: **46.8 %** of the area degraded, **15.10 %** moderate improvement, **38.10 %** no significant change.
- Use for us: context for the "E" indicator (green-cover loss). **To do:** read the full text and add data and method details.

## 4. Cited inside Ibenegbu et al., worth chasing later
- Koko et al. (2021): Abuja Metropolis LULC and surface UHI, 1990–2019 (LST 30.65 → 32.69 °C).
- Adeogun et al. (2021) / "Ahmed et al. (2021)": Abuja rainfall IDF curves from 35 years of NiMet daily data. The paper names this work inconsistently on pp. 7 and 27.
- Fajimi & Ogunlade (2025): flood risk at Trademore Estate, FCT. A possible validation anchor.

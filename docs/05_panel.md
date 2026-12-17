# Phase 5: exposure split, planned city vs satellite towns, ward indicator panel

> **Flood layer caveat.** The flood zones mark flood-prone terrain; not validated against reported floods (lift 0.91, 0.50–1.25; 12 events). 21 events kept; 12 held-out events tested; 17 checked against radar. See docs/04_validation.md.

Phase 5 adds an independent satellite check: see [05_satellite_check.md](05_satellite_check.md).

*Phase 5 is post-hoc analysis of layers frozen in earlier phases (flood v2 since Phase 1b). Everything here describes
where people, services and growth sit relative to flood-prone terrain (screening layer) and relative heat. It does not score or rank
administrations.*

## 0. Leftovers from Phase 4c
- **Project plan:** `docs/PROJECT_PLAN.md` now says "ward-level indicator panel (no composite index)" instead of
  "exposure index".
- **Facility flood tests:** these now have the spatial block test that the heat tests already had. See
  docs/03_exposure.md, section 4, "Clustering (Phase 5)". Findings with the block test, vs settled land: AMAC all schools, AMAC school: primary. Binomial findings that no longer hold: FCT all schools, FCT school: secondary, Bwari health: primary, Gwagwalada all schools.
- **Victim-naming URL:** a Sahara Reporters URL whose address named a victim was removed from the code, the CSV and
  `docs/sources.md`. The publisher and "not accessible" are kept. History was rewritten on 17 Dec 2026 (see README).
- **Kutunku check:** `src/s34_kutunku.py` was re-run, because Planetary Computer was reachable on 2026-12-16. Its
  outputs (`validation/kutunku_*.csv`, `figures/phase4/kutunku_check.jpg`) came out byte-identical. (Phase 5b later
  withheld one event's personal details and replaced the ward outline in the figure by a ward point; see the README.)

## 1. Exposure split: more people, or people settling differently?

People on flood-prone terrain F = population P × share s on flood-prone terrain. The change from c.1986 to 2025 is
split exactly into two parts. There is no residual.
- **Growth part:** (P₁ − P₀) × average share. This is the change if the share had stayed the same.
- **Shift part:** (s₁ − s₀) × average population. This is the change from people settling more, or less, on
  flood-prone terrain.

GHS-POP is the only product with the c.1986 epoch (GHSL 1985; low estimate). WorldPop R2025A has 2020 and 2025 only, so it enters the
2020–2025 split. Flood variants are low / central / high.

The classes were fixed before the numbers were seen. They use the shift part as a share of the change in every
flood variant:
- *mostly growth*: below ±20 %;
- *meaningful shift towards / away from* flood-prone terrain: at least +20 % / at most −20 %;
- *mixed across variants*: anything else.

**c.1986–2025 (GHS-POP):**
| unit | share on flood-prone terrain c.1986 → 2025 | change (people) | growth part | shift part | shift, % of change (low–high) | class |
|---|---|---|---|---|---|---|
| FCT | 23.4 % → 22.7 % | +695,994 | +709,235 | -13,241 | -1.9 % (-6.7 to -1.2) | mostly growth |
| Abaji | 38.5 % → 25.2 % | +30,563 | +41,222 | -10,659 | -34.9 % (-35.8 to -13.6) | mixed across variants |
| Bwari | 20.6 % → 20.3 % | +97,878 | +98,599 | -721 | -0.7 % (-1.2 to +0.4) | mostly growth |
| Gwagwalada | 37.0 % → 31.8 % | +147,045 | +161,760 | -14,715 | -10.0 % (-35.7 to -1.2) | mixed across variants |
| Kuje | 14.9 % → 16.6 % | +48,973 | +46,126 | +2,847 | +5.8 % (-1.7 to +11.9) | mostly growth |
| Kwali | 33.4 % → 37.9 % | +82,750 | +77,123 | +5,627 | +6.8 % (+2.0 to +14.1) | mostly growth |
| AMAC | 19.0 % → 19.3 % | +288,787 | +285,708 | +3,079 | +1.1 % (-1.6 to +2.3) | mostly growth |

**In plain words.**
- In the FCT as a whole, +695,994 people (central) were added on flood-prone terrain, and the rise is
  **mostly growth**. The shift part is -1.9 % of the change (range -6.7
  to -1.2 %).
- Councils whose rise is **mostly growth**: Bwari, Kuje, Kwali, AMAC.
- **Meaningful shift towards** flood-prone terrain: none.
- **Meaningful shift away:** none.
- **Mixed across variants:** Abaji: shift part -36 % to -14 % of the change (central -35 %); Gwagwalada: shift part -36 % to -1 % of the change (central -10 %). In Abaji, Gwagwalada the share on flood-prone terrain fell (central), so settlement moved partly *away* from it. How much depends on the flood variant, so the size of
  the shift part is not robust.

**2020–2025, both products:**
| unit | product | change (people) | growth part | shift part | shift, % of change (low–high) | class |
|---|---|---|---|---|---|---|
| FCT | GHS-POP | +117,069 | +111,498 | +5,571 | +4.8 % (-0.3 to +13.9) | mostly growth |
| Abaji | GHS-POP | +5,635 | +4,986 | +649 | +11.5 % (+3.4 to +31.6) | mixed across variants |
| Bwari | GHS-POP | +15,531 | +15,193 | +338 | +2.2 % (-2.0 to +8.5) | mostly growth |
| Gwagwalada | GHS-POP | +23,103 | +23,554 | -451 | -2.0 % (-3.4 to +1.8) | mostly growth |
| Kuje | GHS-POP | +10,481 | +8,020 | +2,461 | +23.5 % (+7.6 to +41.0) | mixed across variants |
| Kwali | GHS-POP | +12,652 | +12,745 | -93 | -0.7 % (-4.4 to +12.6) | mostly growth |
| AMAC | GHS-POP | +49,667 | +46,542 | +3,125 | +6.3 % (+1.0 to +14.4) | mostly growth |
| FCT | WorldPop R2025A | +117,875 | +118,865 | -990 | -0.8 % (-1.2 to -0.5) | mostly growth |
| Abaji | WorldPop R2025A | +3,408 | +3,479 | -71 | -2.1 % (-3.0 to -1.3) | mostly growth |
| Bwari | WorldPop R2025A | +20,162 | +20,200 | -38 | -0.2 % (-0.2 to +0.1) | mostly growth |
| Gwagwalada | WorldPop R2025A | +16,729 | +17,306 | -577 | -3.4 % (-6.2 to -1.5) | mostly growth |
| Kuje | WorldPop R2025A | +6,823 | +6,628 | +195 | +2.9 % (+1.4 to +5.6) | mostly growth |
| Kwali | WorldPop R2025A | +7,305 | +7,244 | +61 | +0.8 % (+0.8 to +0.9) | mostly growth |
| AMAC | WorldPop R2025A | +63,448 | +63,627 | -179 | -0.3 % (-0.4 to +0.1) | mostly growth |

WorldPop's 2020 and 2025 maps give almost the same share on flood-prone terrain in every unit: the largest change is
0.12 points. Its 2020–2025 split is therefore nearly all growth by construction. It is a check on the
GHS-POP numbers, not independent evidence on where people settled.

![Exposure split by council](../figures/phase5/exposure_split_by_council.png)

## 2. Planned city vs satellite towns

Units:
- the **Federal Capital City** = FCC-A of Phase 2, the GRID3 wards City Center 1, Garki 1, Wuse and Gwarinpa
  (334.2 km², polygon area clipped to the FCT). It approximates the planned core and is a cross-check extent,
  not an official boundary;
- the **rest of AMAC**;
- each **other council**.

Growth ratio = the share of new built-up land on flood-prone terrain (screening layer) ÷ the share of the reference land. "Developable" excludes
slopes ≥ 15 %, water, protected areas and land already built at the start. Values are the 10 % threshold and central
variant; the ranges cover 3 thresholds × 3 flood variants. The 2 km block bootstrap is of the developable ratio
(2,000 draws).

| unit | area km² | new built-up km² (c.1986–2025) | growth ratio, all land (range) | growth ratio, developable (range) | developable, 2 km bootstrap |
|---|---|---|---|---|---|
| Federal Capital City (FCC-A) | 334.2 | 130.1 | 1.02 (0.79–1.10) | 0.93 (0.69–1.03) | 0.87–0.98 |
| Rest of AMAC | 1141.4 | 155.8 | 1.02 (0.77–1.13) | 0.91 (0.68–1.00) | 0.83–0.99 |
| Abaji | 948.7 | 15.1 | 0.84 (0.56–0.99) | 0.75 (0.50–0.89) | 0.63–0.91 |
| Bwari | 1030.8 | 81.8 | 1.23 (0.97–1.36) | 1.13 (0.86–1.22) | 0.99–1.26 |
| Gwagwalada | 1036.8 | 46.7 | 1.05 (1.01–1.12) | 1.00 (0.96–1.07) | 0.85–1.15 |
| Kuje | 1887.8 | 39.3 | 1.05 (0.83–1.24) | 0.83 (0.65–0.99) | 0.72–0.97 |
| Kwali | 1241.5 | 22.5 | 1.47 (1.25–1.61) | 1.27 (1.09–1.40) | 1.09–1.45 |

Developable-land ratio by era (central):
| unit | c.1986–1995 | c.1995–2005 | c.2005–2015 | c.2015–2025 |
|---|---|---|---|---|
| Federal Capital City (FCC-A) | 0.92 | 0.89 | 0.90 | 0.91 |
| Rest of AMAC | 0.81 | 0.82 | 0.93 | 0.97 |
| Abaji | 0.74 | 0.74 | 0.72 | 0.80 |
| Bwari | 1.21 | 1.04 | 1.12 | 1.23 |
| Gwagwalada | 1.12 | 0.98 | 1.03 | 0.88 |
| Kuje | 0.79 | 0.76 | 0.81 | 0.96 |
| Kwali | 1.35 | 1.48 | 1.29 | 1.06 |

- **On developable land, the planned city's new building avoided flood-prone terrain slightly:** ratio
  0.93 (2 km bootstrap 0.87–0.98). The rest of AMAC was similar:
  0.91 (0.83–0.99).
- **Bootstrap interval above 1** (growth leaned *towards* flood-prone terrain): Kwali.
- **Interval below 1:** Federal Capital City (FCC-A), Rest of AMAC, Abaji, Kuje.
- **Interval includes 1:** Bwari, Gwagwalada.
- The ranges over the 9 combinations are wide, and new building outside the FCC and AMAC is small in area (see table).
- Developable ratios are lower than all-land ratios because of the slope mask. Steep land is rarely flood-prone, so
  leaving it out raises the flood share of the reference land, which pulls the ratio down (Phase 3b).

**People on flood-prone terrain, 2025**
| unit | people on flood-prone terrain, GHS-POP (low–high) | share, GHS-POP (low–high) | people, WorldPop (low–high) | share, WorldPop (low–high) |
|---|---|---|---|---|
| Federal Capital City (FCC-A) | 191,626 (80,803–415,082) | 19.9 % (8.4 %–43.1 %) | 323,232 (144,159–664,964) | 21.6 % (9.6 %–44.4 %) |
| Rest of AMAC | 129,553 (52,776–295,303) | 18.5 % (7.5 %–42.2 %) | 309,728 (132,968–674,362) | 19.6 % (8.4 %–42.7 %) |
| Abaji | 36,447 (17,423–67,237) | 25.2 % (12.0 %–46.5 %) | 37,231 (19,404–65,112) | 28.2 % (14.7 %–49.4 %) |
| Bwari | 105,940 (44,897–220,556) | 20.3 % (8.6 %–42.4 %) | 201,443 (89,983–403,233) | 21.6 % (9.7 %–43.3 %) |
| Gwagwalada | 164,536 (80,931–318,018) | 31.8 % (15.6 %–61.4 %) | 176,777 (107,951–302,884) | 35.0 % (21.4 %–59.9 %) |
| Kuje | 52,277 (20,750–122,422) | 16.6 % (6.6 %–38.9 %) | 64,746 (31,864–136,015) | 20.0 % (9.9 %–42.1 %) |
| Kwali | 88,338 (39,135–160,186) | 37.9 % (16.8 %–68.7 %) | 75,290 (38,720–129,821) | 38.0 % (19.6 %–65.6 %) |

- **Counts:** the Federal Capital City (FCC-A) has the most people on flood-prone terrain with both population products. The units with the most people hold the most people on flood-prone terrain.
- **Shares** (fractional share: Σ population × flood score ÷ population, GHS-POP 2025, central): the planned city's
  share is 19.9 %, against 22.7 % for the FCT.
- **Highest shares:** Kwali and Gwagwalada.

**Relative heat** (hotspots = top 20 % of the FCT's settled cells; relative to the FCT, not an absolute temperature)
| unit | settled km² | settled land in hotspots | elevation-adjusted | people in hotspots, GHS-POP / WorldPop | elevation-adjusted, GHS-POP / WorldPop |
|---|---|---|---|---|---|
| Federal Capital City (FCC-A) | 159.1 | 6.6 % | 17.2 % | 7.4 % / 6.5 % | 18.7 % / 16.4 % |
| Rest of AMAC | 160.6 | 11.3 % | 16.6 % | 15.5 % / 15.0 % | 22.0 % / 21.1 % |
| Abaji | 16.8 | 43.9 % | 13.3 % | 45.8 % / 27.2 % | 9.5 % / 5.7 % |
| Bwari | 94.9 | 23.7 % | 31.7 % | 28.0 % / 25.4 % | 35.0 % / 31.7 % |
| Gwagwalada | 53.9 | 59.7 % | 32.4 % | 69.5 % / 57.6 % | 39.5 % / 38.1 % |
| Kuje | 40.9 | 14.8 % | 6.5 % | 13.7 % / 17.2 % | 6.6 % / 9.3 % |
| Kwali | 25.0 | 54.0 % | 15.7 % | 50.9 % / 37.6 % | 20.1 % / 15.9 % |

- With the original definition, the settled land of Gwagwalada and Kwali is most often in
  hotspots, and the planned city least (6.6 %).
- The elevation-adjusted version is a sensitivity check, not a correction. With it the order changes:
  Gwagwalada and Bwari lead, and the planned city rises to
  17.2 %.
- Low-lying southern councils look hot partly because land surface temperature rises as elevation falls (Phase 3b).
  The heat ranking is therefore not robust to the definition.

![Planned vs satellite towns](../figures/phase5/planned_vs_satellite_towns.png)

## 3. Ward indicator panel (no composite index)

`data/processed/ward_panel.csv` has one row per GRID3 ward (62 wards) and `ward_panel_dictionary.csv` describes
every column. **The columns are not weighted, added or ranked into a score.** Each indicator stands alone with:
- its main value and its range over variants;
- a class;
- the share of variant combinations in which the ward is in the top fifth.

`summary_high_columns` only counts how many columns a ward is "high" on, to show breadth.

**Classes.**
- **High:** in the top fifth of wards (at most 20 % of wards have a value ≥ the ward's) in at least
  80 % of the column's variant combinations.
- **Low:** in the bottom two fifths (40 %) in at least 80 %.
- **Medium:** in between in at least 80 %.
- **Uncertain:** otherwise.

Variant combinations:
- people: 3 flood variants × 2 population products;
- heat: top 10 / 20 / 30 % × 2 products;
- facilities on flood-prone terrain: 3 variants × {cell, 100 m buffer};
- facilities in hotspots: top 10 / 20 / 30 %;
- roads: 3 variants;
- growth: 3 built-up thresholds × 3 flood variants. It is computable where at least 0.5 km² of new built-up land lies
  on the ward's developable land, which is 55 of 62 wards in the main combination.

| column | high | medium | low | uncertain | not computable |
|---|---|---|---|---|---|
| people in heat hotspots (share) | 9 | 21 | 18 | 14 | 0 |
| people in heat hotspots, elevation-adjusted (share) | 9 | 16 | 22 | 15 | 0 |
| schools in heat hotspots | 9 | 8 | 21 | 24 | 0 |
| health facilities in heat hotspots | 6 | 10 | 25 | 21 | 0 |
| people on flood-prone terrain | 9 | 19 | 21 | 13 | 0 |
| people on flood-prone terrain (share) | 8 | 16 | 17 | 21 | 0 |
| schools on flood-prone terrain | 6 | 12 | 22 | 22 | 0 |
| health facilities on flood-prone terrain | 4 | 3 | 22 | 33 | 0 |
| major road km on flood-prone terrain | 9 | 22 | 23 | 8 | 0 |
| growth ratio on developable land | 5 | 10 | 12 | 32 | 3 |

**Wards that are "high" on the most columns.** The percentages give the share of variant combinations in the top
fifth: 100 % means every combination agrees.
| ward | council | columns 'high' (of 10) | high on (share of variant combinations in the top fifth) | uncertain on |
|---|---|---|---|---|
| Dutse | Bwari | 6 | schools in heat hotspots (100 %); health facilities in heat hotspots (100 %); people on flood-prone terrain (100 %); schools on flood-prone terrain (100 %); major road km on flood-prone terrain (100 %); growth ratio on developable land (89 %) | people in heat hotspots, elevation-adjusted (share); people on flood-prone terrain (share); health facilities on flood-prone terrain |
| Kubwa | Bwari | 6 | people in heat hotspots (share) (100 %); people in heat hotspots, elevation-adjusted (share) (100 %); schools in heat hotspots (100 %); health facilities in heat hotspots (100 %); people on flood-prone terrain (100 %); schools on flood-prone terrain (83 %) | health facilities on flood-prone terrain |
| Kutunku | Gwagwalada | 5 | people in heat hotspots (share) (100 %); people in heat hotspots, elevation-adjusted (share) (100 %); health facilities in heat hotspots (100 %); people on flood-prone terrain (100 %); people on flood-prone terrain (share) (100 %) | schools in heat hotspots; health facilities on flood-prone terrain |
| Kwali | Kwali | 5 | people in heat hotspots (share) (100 %); people in heat hotspots, elevation-adjusted (share) (100 %); schools in heat hotspots (100 %); people on flood-prone terrain (share) (100 %); growth ratio on developable land (100 %) | people on flood-prone terrain; schools on flood-prone terrain; health facilities on flood-prone terrain |
| Gwarinpa | AMAC | 4 | people on flood-prone terrain (100 %); schools on flood-prone terrain (100 %); health facilities on flood-prone terrain (100 %); major road km on flood-prone terrain (100 %) | schools in heat hotspots; health facilities in heat hotspots; growth ratio on developable land |
| Pai | Kwali | 4 | schools in heat hotspots (100 %); people on flood-prone terrain (share) (100 %); schools on flood-prone terrain (100 %); growth ratio on developable land (100 %) | people in heat hotspots (share); people in heat hotspots, elevation-adjusted (share); health facilities on flood-prone terrain |
| Zuba | Gwagwalada | 4 | people in heat hotspots (share) (100 %); people in heat hotspots, elevation-adjusted (share) (100 %); schools in heat hotspots (100 %); health facilities in heat hotspots (100 %) | people on flood-prone terrain |
| Nyanya 1 | AMAC | 4 | people in heat hotspots (share) (83 %); people in heat hotspots, elevation-adjusted (share) (100 %); schools in heat hotspots (100 %); health facilities in heat hotspots (100 %) | schools on flood-prone terrain; health facilities on flood-prone terrain |
| Usuma | Bwari | 3 | people on flood-prone terrain (100 %); schools on flood-prone terrain (100 %); health facilities on flood-prone terrain (100 %) | health facilities in heat hotspots; people on flood-prone terrain (share); growth ratio on developable land |
| Dobi | Gwagwalada | 3 | schools on flood-prone terrain (100 %); health facilities on flood-prone terrain (100 %); major road km on flood-prone terrain (100 %) | people in heat hotspots (share); schools in heat hotspots; health facilities in heat hotspots; people on flood-prone terrain (share) |
| City Center 1 | AMAC | 3 | people on flood-prone terrain (100 %); health facilities on flood-prone terrain (100 %); major road km on flood-prone terrain (100 %) | people in heat hotspots (share); schools in heat hotspots; schools on flood-prone terrain |
| Kabusa | AMAC | 3 | schools in heat hotspots (100 %); people on flood-prone terrain (100 %); major road km on flood-prone terrain (100 %) | health facilities in heat hotspots; people on flood-prone terrain (share); schools on flood-prone terrain; health facilities on flood-prone terrain |
| Central-Gwa | Gwagwalada | 3 | people in heat hotspots (share) (100 %); people in heat hotspots, elevation-adjusted (share) (100 %); people on flood-prone terrain (share) (100 %) | schools in heat hotspots; health facilities in heat hotspots; people on flood-prone terrain; schools on flood-prone terrain; health facilities on flood-prone terrain; major road km on flood-prone terrain; growth ratio on developable land |
| Byazhin | Bwari | 3 | people in heat hotspots (share) (83 %); people in heat hotspots, elevation-adjusted (share) (100 %); schools in heat hotspots (100 %) | health facilities in heat hotspots; schools on flood-prone terrain |

34 of 62 wards are "high" on no column. Among the wards above:
- **"High" mainly on counts** (people, facilities, road km): Dutse, Kubwa, Gwarinpa, Usuma, Dobi, City Center 1, Kabusa. Counts favour wards
  with many people and facilities.
- **"High" mainly on shares or ratios:** Kutunku, Kwali, Pai, Zuba, Nyanya 1, Central-Gwa, Byazhin.
- **Heat:** 8 of the 9 wards that are "high" on the original heat share are also "high"
  on the elevation-adjusted share (Byazhin, Kubwa, Central-Gwa, Ikwa, Kutunku, Zuba, Kwali, Nyanya 1). For the rest, elevation is a candidate
  explanation.
- **Least settled column:** "health facilities on flood-prone terrain", with 33 wards uncertain.

**Confidence notes (per column):**
| column | confidence note |
|---|---|
| `heat_people_share` | Relative heat (rank among the FCT's settled cells, 2014-2026 dry-season Landsat + MODIS night). Elevation explains part of it: compare the elevation-adjusted column. |
| `heat_people_share_elevadj` | Sensitivity check, not a correction: day and night relative heat with the linear elevation trend removed (Phase 3b). |
| `heat_schools` | GRID3 schools (dataset 2020); only points in settled cells can be in a hotspot. Counts favour large wards. |
| `heat_health` | GRID3 health facilities v4.0; counts favour large wards. |
| `flood_people` | Fractional count (people x share of the cell that is flood-prone). Low-high variants differ ~4x. flood-prone terrain is a screening layer; not validated against reported floods (Phase 4). |
| `flood_people_share` | Share of the ward's people; less sensitive to ward size than the count. flood-prone terrain is a screening layer; not validated against reported floods (Phase 4). |
| `flood_schools` | Point in a cell with flood score >= 0.5. Moving points 100 m changes ~10 % of flags (Phase 3 jitter test). flood-prone terrain is a screening layer; not validated against reported floods (Phase 4). |
| `flood_health` | As schools. flood-prone terrain is a screening layer; not validated against reported floods (Phase 4). |
| `flood_major_road_km` | Trunk + primary centreline km (dual carriageways once) in flood-prone cells; OSM completeness varies (ODbL). flood-prone terrain is a screening layer; not validated against reported floods (Phase 4). |
| `flood_growth_ratio_dev` | New built-up land c.1986-2025 (GHS-BUILT-S; 2025 is a projection) on developable land (slope < 15 %, not water, not protected): share on flood-prone terrain / share of the developable land. Computable where >= 0.5 km2 is new. flood-prone terrain is a screening layer; not validated against reported floods (Phase 4). |

**Licences: columns are kept in separate blocks.**
- `ward_*` (GRID3 wards): GRID3 operational wards v4.0: CC BY-SA 4.0 (ward-level outputs share alike).
- `pop_*`: GHS-POP R2023A: CC BY 4.0 (EC JRC); WorldPop R2025A: CC BY 4.0.
- `heat_*` (no flood input): Landsat C2 L2 (public domain, USGS), MODIS LST (NASA, no restrictions), GHS-BUILT-S (CC BY 4.0), GRID3 facilities (CC BY 4.0); no flood input.
- `flood_*`: flood v2 screening layer derived from FABDEM V1-2: CC BY-NC-SA 4.0 (non-commercial, share alike); plus the inputs named in the description.
- `summary_*`: combines heat and flood classes: CC BY-NC-SA 4.0 (FABDEM terms apply).

Because the ward geometry is share-alike (GRID3) and the flood columns are non-commercial share-alike (FABDEM), the
table is published as a summary table without geometry. GRID3 ward polygons and FABDEM-derived values are not combined
in one published map: ward maps show one point per ward (Phase 5b). The map below is **internal only, not for public
outputs**: counting "high" columns acts as a composite index.

Column blocks:
- ward: `ward_id`, `ward_name`, `ward_council`, `ward_area_km2`
- pop: `pop_2025_ghs`, `pop_2025_wp`
- heat: `heat_n_schools`, `heat_n_health`, `heat_people_share`, `heat_people_share_wp`, `heat_people_share_range`, `heat_people_share_class`, `heat_people_share_top_fifth_share`, `heat_people_share_elevadj`, `heat_people_share_elevadj_wp`, `heat_people_share_elevadj_range`, `heat_people_share_elevadj_class`, `heat_people_share_elevadj_top_fifth_share`, `heat_schools`, `heat_schools_range`, `heat_schools_class`, `heat_schools_top_fifth_share`, `heat_health`, `heat_health_range`, `heat_health_class`, `heat_health_top_fifth_share`
- flood: `flood_people`, `flood_people_wp`, `flood_people_range`, `flood_people_class`, `flood_people_top_fifth_share`, `flood_people_share`, `flood_people_share_wp`, `flood_people_share_range`, `flood_people_share_class`, `flood_people_share_top_fifth_share`, `flood_schools`, `flood_schools_range`, `flood_schools_class`, `flood_schools_top_fifth_share`, `flood_health`, `flood_health_range`, `flood_health_class`, `flood_health_top_fifth_share`, `flood_major_road_km`, `flood_major_road_km_range`, `flood_major_road_km_class`, `flood_major_road_km_top_fifth_share`, `flood_growth_ratio_dev`, `flood_growth_ratio_dev_range`, `flood_growth_ratio_dev_class`, `flood_growth_ratio_dev_top_fifth_share`, `flood_major_road_km_total`, `flood_growth_new_dev_km2`, `flood_growth_computable`
- summary: `summary_high_heat_columns`, `summary_high_flood_columns`, `summary_high_columns`, `summary_high_list`

![INTERNAL ONLY. Ward map: number of 'high' columns](../figures/phase5/ward_high_columns_map.png)

## 4. Limitations
- **Screening layer.** Flood-prone terrain is a terrain-based screening layer. It is not validated against reported
  floods (Phase 4); the satellite check is in 05_satellite_check.md.
- **Modelled inputs.** Population and built-up land are modelled. GHSL 2025 is a projection, and the two population
  products differ by up to ~2× in AMAC and Bwari.
- **Ward edges.** GRID3 ward edges do not match the FCT outline exactly. Border cells go to the nearest ward.
- **Variant agreement is not statistical significance.** "High" means the ranking is stable across variants. It does
  not mean a difference has been tested.
- **No composite.** The columns are deliberately not combined.

## Outputs
| File | Content |
|---|---|
| `data/processed/exposure_split.csv`, `exposure_split_summary.csv` | growth / shift parts by unit, product, period and variant; classes |
| `data/processed/towns_comparison.csv`, `towns_growth_eras.csv` | planned city vs satellite towns |
| `data/processed/ward_panel.csv`, `ward_panel_dictionary.csv`, `ward_panel_classes_long.csv` | ward indicator panel, dictionary, every variant combination |
| `data/processed/exposure_facilities_flood_block.csv` | facility flood tests with the 2 km block test (Phase 5 leftover) |
| `figures/phase5/*.png` | figures |
Built by `src/s43_split_towns.py`, `src/s44_ward_panel.py`, `src/s46_phase5_figures.py`, `src/s47_phase5_doc.py`.

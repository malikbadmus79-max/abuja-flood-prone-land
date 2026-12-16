# Project Plan — Did Abuja Grow Into Risk?

## Title
Did Abuja Grow Into Risk? Urban Growth, Flood and Heat Exposure in the FCT, 1986–2026

## Question
Where in the FCT are people, schools, health facilities and roads most exposed to flooding and extreme heat, and has the city grown into those areas since 1986?

## Scope
FCT, 6 area councils (AMAC, Bwari, Gwagwalada, Kuje, Kwali, Abaji); wards where data allows. Hazards: flood, heat. Driver: urban growth. Eras by decade (1986–95, 1996–2005, 2006–15, 2016–26); no scoring of administrations.

## Framework
IPCC: risk = hazard × exposure × vulnerability. Without strong vulnerability data, the output is a ward-level indicator panel (no composite index) covering hazard and exposure (optional vulnerability proxy: informal settlement extent from GRID3).

## Data
- Growth: GHSL GHS-BUILT-S (multi-epoch); optional own Landsat check.
- Flood: WRI Aqueduct riverine (baseline + 2050; RP10/25/100); HAND-type proxy from Copernicus DEM 30 m; NIHSA 2026 outlook.
- Heat: Landsat 8/9 relative land surface temperature (dry season), trend 2013–2026; one future indicator (e.g. days >35°C by 2050, World Bank CCKP or Copernicus CDS).
- Exposure: GHS-POP / WorldPop; GRID3 schools, health facilities, settlements; OSM roads.
- Validation: flood events 2018–2026 coded from news (location, date, source), as in the Lagos waste audit.
- Context only: 2026 FCT budget (₦2.285trn; ₦758bn engineering services); Ecological Fund ₦1.24bn (2023–25).

## Method
1. Hazard layers at 100 m: flood score (Aqueduct + HAND proxy), relative heat score.
2. Growth: built-up change by decade; share of new built-up area in flood/heat hotspots.
3. Exposure: people, schools, clinics, road km in high-hazard zones, by area council (and ward).
4. Validation: hit rate of real flood events AND share of land flagged, vs a random baseline; note news-reporting bias.
5. Ward-level indicator panel (no composite index), by area council and ward: low / central / high variants (return periods, heat thresholds, HAND cut-offs). A finding is robust only if it holds in all three.
6. Sustainability indicators (not "ESG"): E — green cover loss, floodplain build-up, heat; S — people and services exposed; G — limited, recent (budget transparency, Ecological Fund).

## Literature and positioning
Builds on Ibenegbu et al. (2026, Openscholar; heat+flood exposure 2000–2025), Mahmoud et al. (2016, Remote Sensing 8(3):220), Mshelia et al. (2024, Urbanization, Sustainability and Society). Adds: critical-services exposure, validation against real floods with false-alarm check, 1986–2026 growth into hazard zones, open data/code/tests, and decision-ready outputs.

## Outputs
1. Interactive web map (GitHub Pages): layers, 1986→2026 slider, services at risk, area-council scorecard.
2. 4-page brief (FEMA, AEPB, Development Control, civil society).
3. Carousel + LinkedIn post.
4. Open repo with data sources, code, tests.

## Phases (6–7 weeks)
0. Setup, data inventory, literature check
1. Hazard layers (flood, HAND proxy, heat)
2. Growth analysis by decade
3. Exposure analysis (people, services, roads)
4. Validation (coded flood events)
5. Ward-level indicator panel (no composite index), sensitivity, findings
6. Outputs: map, brief, carousel, README

## Limitations (state up front)
Coarse global flood maps (~1 km); surface heat ≠ air temperature; older imagery less accurate; news-coded events are biased to reported areas; no causal claims about administrations.

## Rules
Claude Code does not push. Never open .cdsapirc. Respect licences. Raw data git-ignored. No email/phone in public outputs. Neutral, place-based framing.

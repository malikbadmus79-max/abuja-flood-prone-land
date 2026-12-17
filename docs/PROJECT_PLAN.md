# Project Plan — Did Abuja Grow Onto Flood-Prone Land?

## Title
Did Abuja Grow Onto Flood-Prone Land? Urban growth, flood and heat exposure in the FCT, c.1986–2025

## Question
Where in the FCT are people, schools, health facilities and roads most exposed to flooding and extreme heat, and has the city grown onto flood-prone land since c.1986?

## Scope
FCT, 6 area councils (AMAC, Bwari, Gwagwalada, Kuje, Kwali, Abaji); wards where data allows. Hazards: flood, heat. Driver: urban growth. Eras by decade (c.1986–1995, 1995–2005, 2005–2015, 2015–2025; GHSL epochs); no scoring of administrations.

## Framework
IPCC: risk = hazard × exposure × vulnerability. Without strong vulnerability data, the output is a ward-level indicator panel (no composite index) covering hazard and exposure (optional vulnerability proxy: informal settlement extent from GRID3).

## Data
- Growth: GHSL GHS-BUILT-S (multi-epoch); optional own Landsat check.
- Flood: WRI Aqueduct riverine (baseline + 2050; RP10/25/100); HAND from FABDEM 30 m (bare-earth Copernicus DEM, CC BY-NC-SA 4.0; flood v2 since Phase 1b) plus a pluvial layer (TWI, sinks); NIHSA 2026 outlook.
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
Builds on Ibenegbu et al. (2026, Openscholar; heat+flood exposure 2000–2025), Mahmoud et al. (2016, Remote Sensing 8(3):220), Mshelia et al. (2024, Urbanization, Sustainability and Society). Adds: critical-services exposure, validation against real floods with false-alarm check, c.1986–2025 growth onto flood-prone terrain, open data/code/tests, and decision-ready outputs.

## Outputs
1. Interactive web map (GitHub Pages): layers, c.1986→2025 slider, services on flood-prone terrain, council indicator tables (no score).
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
Terrain-based flood screening layer (30 m, aggregated to 100 m; not validated against reported city floods); Aqueduct riverine maps are coarse (~1 km) and used only inside the flood score; surface heat ≠ air temperature; older imagery less accurate; news-coded events are biased to reported areas; no causal claims about administrations.

## Rules
Claude Code does not push. Never open .cdsapirc. Respect licences. Raw data git-ignored. No email/phone in public outputs. Neutral, place-based framing.

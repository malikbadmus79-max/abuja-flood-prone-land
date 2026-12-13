# Data sources, licences and citations

Every dataset used in the project is listed here. Downloads are scripted in `src/s0*_*.py`. Each
downloaded file is logged (URL, bytes, UTC time, server `Last-Modified`) in [`download_log.csv`](download_log.csv);
the table at the end is generated from that log by `src/s10_sources_table.py`.
Raw files sit in `data/raw/` (git-ignored). Clipped layers (FCT + 5 km) sit in `data/interim/`.
Access date for all items: **13 Dec 2026**.

Robots/terms check (13 Dec 2026): robots.txt was read for every host. Two hosts were avoided because of it:
- **Geofabrik** disallows `*.osm.pbf` and `*.shp.zip` for automated clients, so its Nigeria extract was **not** used.
- The public **Overpass API** instance refused this client.

OSM roads therefore come from the HOT Raw Data API (see 8). Zenodo disallows `/api` and `/search`, so only the public
record page and file link were used. GRID3's hub (`data.grid3.org`) asks for a 60 s crawl delay. We did not crawl it:
we made 2 search calls and then queried the ArcGIS feature services on `services3.arcgis.com` directly, with 1 s pauses
between pages.

---

## 1. Administrative boundaries
| | |
|---|---|
| **Dataset** | geoBoundaries gbOpen, Nigeria ADM1 (states) and ADM2 (LGAs/area councils) |
| **IDs / version** | `NGA-ADM1-27671186`, `NGA-ADM2-84004449`; boundary year 2022; geoBoundaries build Nov 2026 |
| **Upstream source** | GRID3 Nigeria state and LGA boundaries |
| **URL** | https://www.geoboundaries.org/api/current/gbOpen/NGA/ADM1/ (and `/ADM2/`) |
| **Licence** | CC BY 4.0 |
| **Citation** | Runfola, D. et al. (2020). geoBoundaries: A global database of political administrative boundaries. *PLoS ONE* 15(4): e0231866. https://doi.org/10.1371/journal.pone.0231866. Data: GRID3. |
| **Script** | `src/s01_boundaries.py` → `data/processed/boundaries/fct_adm1.geojson`, `fct_area_councils.geojson`, `fct_buffer5km.geojson` |

## 2. Wards
| | |
|---|---|
| **Dataset** | GRID3 NGA – Operational Wards v4.0 (FCT subset: `statecode='FC'`, 62 wards) |
| **URL** | Feature service: https://services3.arcgis.com/BU6Aadhn6tbBEdyk/arcgis/rest/services/GRID3_NGA_operational_wards_v4_0/FeatureServer · Catalogue: https://data.humdata.org/dataset/grid3-nga-operational-wards-v4-0 |
| **Licence** | CC BY-SA 4.0 (derived ward products must be shared alike) |
| **Citation** | Center for Integrated Earth System Information (CIESIN), Columbia University 2026. GRID3 NGA – Operational Wards v4.0. New York: Columbia University. https://data.humdata.org/dataset/grid3-nga-operational-wards-v4-0. Accessed 13 Dec 2026. |
| **Note** | The national GeoPackage (486 MB) and state zip (159 MB) from HDX timed out on this connection. The feature service serves the same release. |
| **Script** | `src/s01_boundaries.py` → `data/processed/boundaries/fct_wards.geojson` |

## 3. Built-up surface: GHS-BUILT-S R2023A
| | |
|---|---|
| **Dataset** | GHS-BUILT-S R2023A, built-up surface, 100 m, Mollweide (ESRI:54009), epochs 1975–2030 every 5 years (2025 and 2030 are model projections). Tile R8_C19. |
| **URL** | https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A/ |
| **Licence** | CC BY 4.0 (European Commission reuse policy, Decision 2011/833/EU) |
| **Citation** | Pesaresi, M., Politis, P. (2023). GHS-BUILT-S R2023A – GHS built-up surface grid, derived from Sentinel-2 composite and Landsat, multitemporal (1975–2030). European Commission, Joint Research Centre (JRC). https://doi.org/10.2905/9F06F36F-4B11-47EC-ABB0-4F8B7B1D72EA |
| **Script** | `src/s02_ghsl.py` → `data/interim/ghsl/ghs_built_s_E{year}_fct.tif` |

## 4. Population
### 4a. GHS-POP R2023A
| | |
|---|---|
| **Dataset** | GHS-POP R2023A, residential population, 100 m, Mollweide, epochs 1975–2030 (2025, 2030 projected). Tile R8_C19. |
| **URL** | https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/ |
| **Licence** | CC BY 4.0 |
| **Citation** | Schiavina, M., Freire, S., Carioli, A., MacManus, K. (2023). GHS-POP R2023A – GHS population grid multitemporal (1975–2030). European Commission, JRC. https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE |
| **Script** | `src/s02_ghsl.py` → `data/interim/ghsl/ghs_pop_E{year}_fct.tif` |

### 4b. WorldPop Global2 R2025A
| | |
|---|---|
| **Dataset** | Constrained population counts, 3 arc-second (~100 m), Nigeria, 2020 and 2025, R2025A v1 |
| **URL** | https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/{2020,2025}/NGA/v1/100m/constrained/ |
| **Licence** | CC BY 4.0 (https://hub.worldpop.org/data/licence.txt) |
| **Citation** | Bondarenko, M., Priyatikanto, R., Tejedor-Garavito, N., Zhang, W., McKeen, T., Cunningham, A., Woods, T., Hilton, J., Cihan, D., Nosatiuk, B., Brinkhoff, T., Tatem, A., Sorichetta, A. (2025). Constrained estimates of 2015–2030 total number of people per grid square at ~100 m, R2025A v1. WorldPop, University of Southampton. https://doi.org/10.5258/SOTON/WP00839 |
| **Caveat** | The provider labels R2025A an **alpha** release that "may change over the coming year". Record the version in every output. |
| **Script** | `src/s03_worldpop.py` → `data/interim/worldpop/worldpop_nga_pop_{year}_CN_100m_R2025A_fct.tif` |

## 5. Riverine flood hazard: WRI Aqueduct Floods v2
| | |
|---|---|
| **Dataset** | Aqueduct Floods Hazard Maps v2, riverine inundation depth (m), 30 arc-second (~1 km), EPSG:4326. Baseline (`historical`, WATCH forcing, labelled 1980) and 2050 under RCP4.5 and RCP8.5 for 5 GCMs (GFDL-ESM2M, HadGEM2-ES, IPSL-CM5A-LR, MIROC-ESM-CHEM, NorESM1-M); return periods 10, 25, 100 years. 33 files. |
| **URL** | https://aqueduct.wridata.org/AqueductFloods20/index.html. The old `wri-projects.s3.amazonaws.com/AqueductFloodTool/download/v2/` paths now return 404. |
| **Version** | v2. Files corrected 20 Oct 2020 (bias-correction fix). Server `Last-Modified` 27 Mar 2026. |
| **Licence** | CC BY 4.0 (https://datasets.wri.org/datasets/aqueduct-floods-hazard-maps) |
| **Citation** | Ward, P. J., Winsemius, H. C., Kuzma, S., Bierkens, M. F. P., Bouwman, A., de Moel, H., et al. (2020). *Aqueduct Floods Methodology*. Technical Note. Washington, DC: World Resources Institute. https://www.wri.org/publication/aqueduct-floods-methodology |
| **Access** | Only the FCT + 5 km window was read (HTTP range requests via GDAL `/vsicurl/`). The global files (~90 MB each) were not downloaded. |
| **Script** | `src/s04_aqueduct.py` → `data/interim/aqueduct/inunriver_*_fct.tif` |

## 6. Elevation: Copernicus DEM GLO-30
| | |
|---|---|
| **Dataset** | Copernicus DEM GLO-30 (DSM), 1 arc-second, EPSG:4326, heights relative to EGM2008. Tiles N08E006, N08E007, N09E006, N09E007. |
| **URL** | Microsoft Planetary Computer STAC, collection `cop-dem-glo-30`: https://planetarycomputer.microsoft.com/api/stac/v1/collections/cop-dem-glo-30 |
| **Licence** | Copernicus DEM licence: free use with attribution. "© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved." |
| **Citation** | European Space Agency (2024). Copernicus Global Digital Elevation Model. Distributed by OpenTopography / Planetary Computer. https://doi.org/10.5270/ESA-c5d3d65 |
| **Script** | `src/s05_dem.py` → `data/interim/dem/cop_dem_glo30_fct.tif` |

## 7. Landsat Collection 2 Level-2 (inventory only, no imagery downloaded)
| | |
|---|---|
| **Dataset** | Landsat 4/5 TM, 7 ETM+, 8 OLI/TIRS, 9 OLI-2/TIRS-2, Collection 2 Level-2 surface reflectance and surface temperature |
| **URL** | Planetary Computer STAC, collection `landsat-c2-l2`: https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2 |
| **Licence** | Public domain (USGS). Credit: "Landsat imagery courtesy of the U.S. Geological Survey". |
| **Citation** | U.S. Geological Survey (2020–). Landsat Collection 2 Level-2 Science Products. DOIs as recalled (**verify against USGS's DOI list before publication**): Landsat 4–5 TM 10.5066/P9IAXOVV; Landsat 7 ETM+ 10.5066/P9C7I13B; Landsat 8–9 OLI/TIRS 10.5066/P9OGBGM6. |
| **Script** | `src/s06_landsat_inventory.py` → `data/processed/landsat_inventory_scenes.csv`, `landsat_inventory_summary.csv`, `landsat_dry_season_counts.csv` |

## 8. Roads: OpenStreetMap
| | |
|---|---|
| **Dataset** | OSM `highway=*` lines inside the FCT + 5 km polygon, current snapshot (13 Dec 2026) |
| **URL** | HOT OSM Raw Data API, `POST https://api-prod.raw-data.hotosm.org/v1/snapshot/` (no account) |
| **Licence** | Open Database License (ODbL) 1.0. Attribution "© OpenStreetMap contributors". Derived databases must be shared alike. |
| **Why not Geofabrik** | Its robots.txt disallows automated fetching of `*.osm.pbf` / `*.shp.zip` (see above). The HOT national export (`hotosm_nga_roads`, 414 MB) is too large for this connection and needs a Parquet-enabled GDAL. |
| **Script** | `src/s08_roads.py` → `data/interim/roads/osm_roads_fct.gpkg` |

## 9. Critical services and settlements (GRID3 Nigeria)
| Layer | Version | Licence | Citation | Output |
|---|---|---|---|---|
| Health facilities | GRID3 NGA – Health Facilities v4.0 (FCT state file). HDX metadata covers 2018–2025. | CC BY 4.0 | CIESIN, Columbia University 2026. GRID3 NGA – Health Facilities v4.0. New York: Columbia University. https://data.humdata.org/dataset/grid3-nga-health-facilities-v4-0. Accessed 13 Dec 2026. | `data/interim/services/health_facilities_grid3_v4_fct.gpkg` |
| Schools | GRID3 NGA – Education Facilities, `Nigeria_-_Schools.zip`. Dataset date 20 Dec 2020; HDX resource updated 17 Aug 2023. | CC BY 4.0 | GRID3 (2020). GRID3 NGA – Education Facilities. Sources: GRID3, NMIS, OSGOF, eHealth Africa and others. https://data.humdata.org/dataset/nigeria-education-facilities. Accessed 13 Dec 2026. | `data/interim/services/schools_grid3_fct.gpkg` |
| Settlement extents | GRID3 NGA – Settlement Extents v4.1 (feature service, FCT + 5 km envelope, paged) | CC BY-SA 4.0 | CIESIN, Columbia University 2026. GRID3 NGA – Settlement Extents v4.1. New York: Columbia University. https://services3.arcgis.com/BU6Aadhn6tbBEdyk/arcgis/rest/services/GRID3_NGA_settlement_extents_v4_1/FeatureServer. Accessed 13 Dec 2026. | `data/interim/services/settlement_extents_grid3_v4_1_fct.gpkg` |

Script: `src/s07_services.py`.

## 10. Literature (open access PDFs in `docs/literature/`)
| File | Licence | Citation |
|---|---|---|
| `Ibenegbu_2026_Abuja_heat_flood_exposure_zenodo24742574.pdf` | CC BY 4.0 | Ibenegbu, E. J. et al. (2026). Openscholar Reports R100022. https://doi.org/10.53832/openscholar-reports.r100022 (Zenodo 24742574) |
| `Mahmoud_2016_RemoteSensing_8_220.pdf` | CC BY 4.0 | Mahmoud, M. I. et al. (2016). *Remote Sensing* 8(3):220. https://doi.org/10.3390/rs8030220 |
| (not downloaded) | Open access | Mshelia, Y. S., Onywere, S. M., Letema, S. (2024). *Urbanization, Sustainability and Society* 1(1):115–132. https://doi.org/10.1108/USS-12-2023-0026 |

## 11. Planned, not yet downloaded
- NIHSA Annual Flood Outlook 2026 (context and validation).
- World Bank CCKP or Copernicus CDS: future heat indicator (days > 35 °C by 2050). The cdsapi client reads its own config. Claude Code never opens `.cdsapirc`.
- News-coded flood events 2018–2026 (Phase 4).
- 2026 FCT budget and Ecological Fund figures (context only).

---

## Files downloaded (generated from `download_log.csv`)
Window reads (Aqueduct, DEM, settlements) are logged with the size of the clipped output, not of the remote file.

<!-- FILES:START -->
| Dataset | Files | Total size (MB) | Downloaded (UTC) | Server Last-Modified |
|---|---|---|---|---|
| Copernicus DEM GLO-30 (Planetary Computer, window read) | 1 | 34.2 | 2026-12-13 | — |
| GHSL GHS-BUILT-S R2023A (all epochs) | 12 | 172.9 | 2026-12-13 | 24 Sep 2024 |
| GHSL GHS-POP R2023A (all epochs) | 12 | 356.0 | 2026-12-13 | 24 Sep 2024 |
| GRID3 NGA Education Facilities (Nigeria_-_Schools.zip) | 1 | 7.8 | 2026-12-13 | 17 Aug 2023 |
| GRID3 NGA Health Facilities v4.0 (state zip) | 1 | 6.7 | 2026-12-13 | 10 Nov 2026 |
| GRID3 NGA Operational Wards v4.0 (FCT, feature service query) | 1 | 4.9 | 2026-12-13 | 20 Oct 2026 |
| GRID3 NGA Settlement Extents v4.1 (feature service, FCT+5km envelope, paged) | 1 | 46.8 | 2026-12-13 | — |
| Literature: Mahmoud et al. 2016 (CC BY 4.0) | 1 | 8.1 | 2026-12-13 | 11 Mar 2016 |
| Literature: Zenodo 24742574 (CC BY 4.0) | 1 | 15.8 | 2026-12-13 | — |
| OSM roads via HOT Raw Data API (highway=* lines, FCT+5km polygon) | 1 | 7.3 | 2026-12-13 | 13 Dec 2026 |
| WRI Aqueduct Floods v2 riverine (window read) | 33 | 0.1 | 2026-12-13 | — |
| WorldPop Global2 R2025A NGA constrained 2020 | 1 | 152.7 | 2026-12-13 | 07 Aug 2025 |
| WorldPop Global2 R2025A NGA constrained 2025 | 1 | 157.0 | 2026-12-13 | 08 Aug 2025 |
| geoBoundaries NGA ADM1 (NGA-ADM1-27671186) | 1 | 2.3 | 2026-12-13 | — |
| geoBoundaries NGA ADM2 (NGA-ADM2-84004449) | 1 | 9.4 | 2026-12-13 | — |
| **Total** | 69 | 982.2 | | |
<!-- FILES:END -->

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
| **Citation** | U.S. Geological Survey (2020–). Landsat Collection 2 Level-2 Science Products. DOIs (verified 13 Dec 2026 by resolving each through doi.org to the USGS EROS landing page): Landsat 4–5 TM C2 L2 https://doi.org/10.5066/P9IAXOVV; Landsat 7 ETM+ C2 L2 https://doi.org/10.5066/P9C7I13B; Landsat 8–9 OLI/TIRS C2 L2 https://doi.org/10.5066/P9OGBGM6. |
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

## 11. Phase 1 additions

### 11a. Surface water: JRC Global Surface Water v1.3
| | |
|---|---|
| **Dataset** | JRC Global Surface Water, occurrence 1984–2020 (v1.3), 30 m. Planetary Computer item `0E_10Nv1_3_2020`. Cells with occurrence ≥ 75 % count as permanent water and are removed from the flood zones. |
| **URL** | Planetary Computer STAC, collection `jrc-gsw`: https://planetarycomputer.microsoft.com/api/stac/v1/collections/jrc-gsw |
| **Licence** | Free use with attribution (Copernicus/JRC data policy). "Source: EC JRC/Google". |
| **Citation** | Pekel, J.-F., Cottam, A., Gorelick, N., Belward, A. S. (2016). High-resolution mapping of global surface water and its long-term changes. *Nature* 540: 418–422. https://doi.org/10.1038/nature20584 |
| **Script** | `src/s11_flood_hand.py`: window read to the 30 m grid, in memory, no file kept |

### 11b. Landsat 8/9 surface temperature (ST_B10), imagery used
Same product, licence and DOI as section 7 (Landsat 8–9 OLI/TIRS C2 L2, https://doi.org/10.5066/P9OGBGM6). Bands `lwir11`, `blue` and `qa_pixel` were read by window from Planetary Computer onto the 100 m grid. The scene IDs used are in `data/processed/heat_scenes.csv`. Script: `src/s13_heat_lst.py`.

### 11c. Future heat: World Bank Climate Change Knowledge Portal (CMIP6)
| | |
|---|---|
| **Dataset** | CCKP CMIP6 0.25° ensemble, indicator `hd35` (number of days with Tmax > 35 °C), annual mean climatologies. Historical 1995–2014; SSP2-4.5 and SSP5-8.5, 2040–2059. Ensemble statistics: median, p10, p90. |
| **URL** | `https://wbg-cckp.s3.amazonaws.com/data/cmip6-x0.25/hd35/ensemble-all-{scenario}/climatology-hd35-annual-mean_cmip6-x0.25_ensemble-all-{scenario}_climatology_{median,p10,p90}_{period}.nc` (public bucket behind https://climateknowledgeportal.worldbank.org) |
| **Licence** | CC BY 4.0 (World Bank) |
| **Citation** | World Bank Group (2026). Climate Change Knowledge Portal, CMIP6 0.25° downscaled collection. https://climateknowledgeportal.worldbank.org. Accessed 13 Dec 2026. |
| **Script** | `src/s14_future_heat.py` → `data/processed/future_heat_hd35_fct.csv` |

### 11d. OpenStreetMap waterways and named places
| | |
|---|---|
| **Dataset** | OSM `waterway=*` lines (617 features) and named places (`place=*` points and polygons, `landuse=residential` polygons) in the FCT + 5 km polygon, snapshot 13 Dec 2026 |
| **URL** | HOT OSM Raw Data API (as section 8). Nominatim was not used: its robots.txt disallows `/search`. |
| **Licence** | ODbL 1.0, "© OpenStreetMap contributors" |
| **Script** | `src/s08_roads.py waterways` → `data/interim/water/osm_waterways_fct.gpkg`; `src/s16_sanity_places.py` → `data/interim/places/osm_named_places_fct.gpkg` |

### 11e. Software
pysheds 0.5 (GPL-3.0; Bartos, M. (2020) pysheds: simple and fast watershed delineation in python, https://github.com/mdbartos/pysheds) for pit/depression filling, flow direction and accumulation. pypdf (BSD) for the NIHSA outlook text.

### 11f. NIHSA Annual Flood Outlook 2026: official dataset not used
The official NIHSA 2026 Annual Flood Outlook (AFO) dataset requires a NIHSA subscription. nihsa.gov.ng's robots.txt also
disallows the ClaudeBot user agent. `src/s15_nihsa_afo.py` remains available for a manually obtained copy
(`data/raw/nihsa/NIHSA_AFO_2026.pdf`). The secondary summary in 12a is used instead.

## 12. Phase 1b additions

### 12a. 2026 Flood Guide for the FCT (SECONDARY source)
| | |
|---|---|
| **Dataset** | "2026 Flood Guide for the Federal Capital Territory", 17-page PDF, PDF metadata author "HEDA RC", created 10 Jul 2026. A **secondary** summary of the NIHSA AFO 2026 for the FCT (risk periods, Hydrological Area II counts, 43 road sections at risk citing AFO Table 4.26). Its list of flood-prone places is stated as "based on historical records, not directly from the AFO". |
| **URL** | https://ejsdprogram.hedang.org/wp-content/uploads/2026/07/2026-FLOOD-GUIDE-FOR-THE-FEDERAL-CAPITAL-TERRITORY.pdf (robots.txt allows `/wp-content/uploads/`; checked 13 Dec 2026) |
| **Licence** | None stated; public download. Used for facts with page references only; the PDF is not redistributed (`data/raw/` is git-ignored). |
| **Citation** | HEDA Resource Centre / EJSD programme (2026). *2026 Flood Guide for the Federal Capital Territory*. Based on: Nigeria Hydrological Services Agency (2026), *2026 Annual Flood Outlook*. Accessed 13 Dec 2026. |
| **Label in outputs** | "secondary, based on NIHSA AFO 2026" |
| **Script** | `src/s18_fct_flood_guide.py` → `data/processed/fct_flood_guide_2026.csv` (each row's quote is checked against the stated page) |

### 12b. FABDEM V1-2 (bare-earth DEM)
| | |
|---|---|
| **Dataset** | FABDEM V1-2: Copernicus DEM GLO-30 with buildings and forests removed, 1 arc-second, EPSG:4326, EGM2008. Tiles N08E006, N08E007, N09E006, N09E007. |
| **URL** | https://data.bris.ac.uk/datasets/s5hqmjcdj8yo2ibzi9b4ew3sn/N00E000-N10E010_FABDEM_V1-2.zip (University of Bristol data repository; DOI https://doi.org/10.5523/bris.s5hqmjcdj8yo2ibzi9b4ew3sn). Only the zip directory and the four tile members were fetched, by HTTP range requests spaced 30 s apart (the robots.txt Crawl-delay). |
| **Licence** | **CC BY-NC-SA 4.0** (non-commercial; derivatives share-alike). FABDEM-derived layers (HAND v2, TWI, sink depth, flood v2 zones and scores) inherit these terms. |
| **Citation** | Hawker, L., Uhe, P., Paulo, L., Sosa, J., Savage, J., Sampson, C., Neal, J. (2022). A 30 m global map of elevation with forests and buildings removed. *Environmental Research Letters* 17: 024016. https://doi.org/10.1088/1748-9326/ac4d4f |
| **Script** | `src/s19_fabdem.py` → `data/interim/dem/fabdem_v1-2_fct.tif`; used by `src/s20_flood_v2.py` |

### 12c. Trademore Estate location (sanity check)
Manual point 8.9546788 N, 7.3719147 E: the GPS pin of a property listing inside the estate (naijahouses.com,
https://www.naijahouses.com/property-details/trademore-estate-lugbe-abuja-abuja-fct, accessed 13 Dec 2026). This replaces the OSM
polygon near Lokogoma, which contradicts press reports placing the estate on Airport Road, Lugbe. Approximate, non-official.

### 12d. MODIS night land surface temperature (MOD11A2 / MYD11A2 C6.1)
| | |
|---|---|
| **Dataset** | MODIS Terra and Aqua 8-day LST and emissivity, 1 km, Collection 6.1; bands `LST_Night_1km`, `QC_Night`; tile h18v08; dry seasons Nov 2013 – Mar 2026 |
| **URL** | Planetary Computer STAC, collection `modis-11A2-061`: https://planetarycomputer.microsoft.com/api/stac/v1/collections/modis-11A2-061 (window reads, nothing kept but the 1 km composites) |
| **Licence** | NASA EOSDIS data: no restrictions on use; cite the DOI |
| **Citation** | Wan, Z., Hook, S., Hulley, G. (2021). MODIS/Terra Land Surface Temperature/Emissivity 8-Day L3 Global 1km SIN Grid V061, https://doi.org/10.5067/MODIS/MOD11A2.061; and MODIS/Aqua ... V061, https://doi.org/10.5067/MODIS/MYD11A2.061. NASA EOSDIS LP DAAC. |
| **Script** | `src/s22_modis_night.py` → `data/interim/heat/modis/night_lst_{year}.tif`, `data/processed/modis_night_seasons.csv` |

### 12e. ESA WorldCover 2021 v200
| | |
|---|---|
| **Dataset** | ESA WorldCover 10 m 2021 v200, read at 100 m (mode) to define the rural vegetated reference (tree cover, shrubland, grassland) |
| **URL** | Planetary Computer STAC, collection `esa-worldcover`: https://planetarycomputer.microsoft.com/api/stac/v1/collections/esa-worldcover |
| **Licence** | CC BY 4.0 |
| **Citation** | Zanaga, D., Van De Kerchove, R., Daems, D., et al. (2022). ESA WorldCover 10 m 2021 v200. Zenodo. https://doi.org/10.5281/zenodo.7254221 |
| **Script** | `src/s23_heat_v2.py` → `data/interim/heat/worldcover_2021_g100.tif` |

## 13. Phase 2 additions

### 13a. Landsat Collection 2 Level-2 surface reflectance (NDVI epochs)
| | |
|---|---|
| **Dataset** | Landsat 4/5 TM, 7 ETM+ (pre-SLC-off only) and 8 OLI Collection 2 Level-2 surface reflectance, bands red, NIR and QA_PIXEL. Eight December scenes on path/row 189/054 (one main scene and one gap-fill scene per epoch, c.1986, c.2001, c.2014 and c.2024). The scene IDs are in `data/processed/ndvi_scenes.csv`. |
| **URL** | Planetary Computer STAC, collection `landsat-c2-l2`: https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2 |
| **Licence** | USGS public domain (same terms as section 7) |
| **Citation** | Landsat Level-2 Surface Reflectance courtesy of the U.S. Geological Survey. |
| **Script** | `src/s24_ndvi.py` → `data/interim/ndvi/ndvi_c{epoch}.tif`; `src/s26_green_cover.py` → `data/processed/green_cover_*.csv` |

### 13b. GHSL BUILT-S and GHS-POP epochs, WorldPop 2020/2025
These are the files already listed in the Phase 0 sections, now read for every epoch from 1985 to 2025. Their licences and citations are unchanged. `src/s25_growth.py` writes `data/processed/growth_*.csv`.

### 13c. Cross-check literature
Mahmoud et al. (2016) (see the literature table above). It is used only to compare FCC built-up shares in `growth_fcc_crosscheck.csv`. The FCC extent used here is defined in `docs/02_growth.md`.

## 14. Phase 3 additions (no new downloads)

Phase 3 reuses files already listed above. The terms that apply to its outputs:

### 14a. GRID3 schools, health facilities and wards (sections 2 and 9)
| | |
|---|---|
| **Used for** | Facility exposure (`src/s28_exposure.py`); ward totals |
| **Licence** | Health facilities v4.0 and education facilities: CC BY 4.0. Operational wards v4.0: **CC BY-SA 4.0**, so ward-level outputs (ward rows of `exposure_people*.csv`, `wards_people_in_flood_zones.png`) are shared under CC BY-SA 4.0. Attribution as in the citations of sections 2 and 9. |
| **Derived outputs** | `data/processed/exposure_facilities*.csv` (cleaned and tagged points, named list), `exposure_people.csv` (ward rows). Credit: "Facility data: GRID3 Nigeria (CIESIN, Columbia University), CC BY 4.0; ward boundaries: GRID3 NGA Operational Wards v4.0, CC BY-SA 4.0." |
| **Changes made** | 405 points outside the FCT boundary dropped; 2 school records removed as name-variant duplicates within 50 m (listed in `exposure_facilities_removed.csv`); flood and heat flags added. |

### 14b. OpenStreetMap roads (section 8)
| | |
|---|---|
| **Used for** | Road km in flood zones (`exposure_roads_km.csv`) and trunk / primary stretches in flood zones (`exposure_major_roads_flood.geojson`) |
| **Licence** | Open Database License (ODbL) 1.0. https://opendatacommons.org/licenses/odbl/1-0/ |
| **Attribution (required)** | "© OpenStreetMap contributors", with a link to https://www.openstreetmap.org/copyright, on every map, figure and web page that shows these data. Every Phase 3 road figure carries it, and every GeoJSON feature has a `source` field with it. |
| **Share-alike** | `exposure_major_roads_flood.geojson` is a Derivative Database of OSM: it may be shared only under ODbL 1.0. The road-km tables are summary statistics (a Produced Work); credit OSM there too. |
| **Snapshot** | HOT Raw Data API, 13 Dec 2026 |

### 14c. Population (sections 4 and 13b)
GHS-POP R2023A 2025 (a projection; CC BY 4.0, European Commission JRC) and WorldPop R2025A 2025 (CC BY 4.0), as cited
above. They are used as the 100 m files produced in Phase 2.

## 15. Planned, not yet downloaded
- News-coded flood events 2018–2026 (Phase 4).
- 2026 FCT budget and Ecological Fund figures (context only).

---

## Files downloaded (generated from `download_log.csv`)
Window reads (Aqueduct, DEM, settlements) are logged with the size of the clipped output, not of the remote file.

<!-- FILES:START -->
| Dataset | Files | Total size (MB) | Downloaded (UTC) | Server Last-Modified |
|---|---|---|---|---|
| CCKP CMIP6 hd35 historical 1995-2014 median | 1 | 0.4 | 2026-12-13 | 22 Mar 2024 |
| CCKP CMIP6 hd35 historical 1995-2014 p10 | 1 | 0.3 | 2026-12-13 | 22 Mar 2024 |
| CCKP CMIP6 hd35 historical 1995-2014 p90 | 1 | 0.4 | 2026-12-13 | 22 Mar 2024 |
| CCKP CMIP6 hd35 ssp245 2040-2059 median | 1 | 0.4 | 2026-12-13 | 23 Mar 2024 |
| CCKP CMIP6 hd35 ssp245 2040-2059 p10 | 1 | 0.4 | 2026-12-13 | 23 Mar 2024 |
| CCKP CMIP6 hd35 ssp245 2040-2059 p90 | 1 | 0.5 | 2026-12-13 | 23 Mar 2024 |
| CCKP CMIP6 hd35 ssp585 2040-2059 median | 1 | 0.5 | 2026-12-13 | 23 Mar 2024 |
| CCKP CMIP6 hd35 ssp585 2040-2059 p10 | 1 | 0.4 | 2026-12-13 | 23 Mar 2024 |
| CCKP CMIP6 hd35 ssp585 2040-2059 p90 | 1 | 0.5 | 2026-12-13 | 23 Mar 2024 |
| Copernicus DEM GLO-30 (Planetary Computer, window read) | 1 | 34.2 | 2026-12-13 | — |
| FABDEM V1-2 (4 tiles from N00E000-N10E010 zip, range requests) | 1 | 25.1 | 2026-12-13 | 12 Dec 2022 |
| FCT 2026 flood guide (secondary summary of NIHSA AFO 2026), EJSD programme | 1 | 0.2 | 2026-12-13 | 13 Jul 2026 |
| GHSL GHS-BUILT-S R2023A (all epochs) | 12 | 172.9 | 2026-12-13 | 24 Sep 2024 |
| GHSL GHS-POP R2023A (all epochs) | 12 | 356.0 | 2026-12-13 | 24 Sep 2024 |
| GRID3 NGA Education Facilities (Nigeria_-_Schools.zip) | 1 | 7.8 | 2026-12-13 | 17 Aug 2023 |
| GRID3 NGA Health Facilities v4.0 (state zip) | 1 | 6.7 | 2026-12-13 | 10 Nov 2026 |
| GRID3 NGA Operational Wards v4.0 (FCT, feature service query) | 1 | 4.9 | 2026-12-13 | 20 Oct 2026 |
| GRID3 NGA Settlement Extents v4.1 (feature service, FCT+5km envelope, paged) | 1 | 46.8 | 2026-12-13 | — |
| Literature: Mahmoud et al. 2016 (CC BY 4.0) | 1 | 8.1 | 2026-12-13 | 11 Mar 2016 |
| Literature: Zenodo 24742574 (CC BY 4.0) | 1 | 15.8 | 2026-12-13 | — |
| OSM places via HOT Raw Data API (place=* points/polygons, landuse=residential polygons) | 1 | 0.2 | 2026-12-13 | 13 Dec 2026 |
| OSM roads via HOT Raw Data API (highway=* lines, FCT+5km polygon) | 1 | 7.3 | 2026-12-13 | 13 Dec 2026 |
| OSM waterways via HOT Raw Data API (waterway=* lines, FCT+5km polygon) | 1 | 0.2 | 2026-12-13 | 13 Dec 2026 |
| WRI Aqueduct Floods v2 riverine (window read) | 33 | 0.1 | 2026-12-13 | — |
| WorldPop Global2 R2025A NGA constrained 2020 | 1 | 152.7 | 2026-12-13 | 07 Aug 2025 |
| WorldPop Global2 R2025A NGA constrained 2025 | 1 | 157.0 | 2026-12-13 | 08 Aug 2025 |
| geoBoundaries NGA ADM1 (NGA-ADM1-27671186) | 1 | 2.3 | 2026-12-13 | — |
| geoBoundaries NGA ADM2 (NGA-ADM2-84004449) | 1 | 9.4 | 2026-12-13 | — |
| **Total** | 82 | 1011.5 | | |
<!-- FILES:END -->

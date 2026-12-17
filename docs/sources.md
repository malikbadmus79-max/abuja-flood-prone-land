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
| **Licence** | Health facilities v4.0 and education facilities: CC BY 4.0. Operational wards v4.0: **CC BY-SA 4.0**. Ward rows of `exposure_people*.csv` that carry flood columns are summary tables (no geometry) under FABDEM's stricter CC BY-NC-SA 4.0 for those columns (16b). `wards_people_in_flood_zones.png` is **not** simply CC BY-SA: it shows FABDEM-derived values, so it is CC BY-NC-SA 4.0, and since Phase 5b it draws one point per ward instead of GRID3 polygons (16e). Attribution as in the citations of sections 2 and 9. |
| **Derived outputs** | `data/processed/exposure_facilities*.csv` (cleaned and tagged points, named list), `exposure_people.csv` (ward rows). Credit: "Facility data: GRID3 Nigeria (CIESIN, Columbia University), CC BY 4.0; ward boundaries: GRID3 NGA Operational Wards v4.0, CC BY-SA 4.0." |
| **Changes made** | 405 points outside the FCT boundary dropped; 2 school records removed as name-variant duplicates within 50 m (listed in `exposure_facilities_removed.csv`); flood and heat flags added. |

### 14b. OpenStreetMap roads (section 8)
| | |
|---|---|
| **Used for** | Road km in flood zones (`exposure_roads_km.csv`) and major road sections crossing flood-prone terrain (`exposure_major_road_sections.csv`: name, ref, class, council, km; no geometry) |
| **Licence** | Open Database License (ODbL) 1.0. https://opendatacommons.org/licenses/odbl/1-0/ |
| **Attribution (required)** | "© OpenStreetMap contributors", with a link to https://www.openstreetmap.org/copyright, on every map, figure and web page that shows these data. Every Phase 3 road figure carries it. |
| **Share-alike (Phase 3b)** | A GeoJSON joining OSM road geometry (ODbL, share-alike) to flood scores (FABDEM-derived, CC BY-NC-SA 4.0) would carry two incompatible share-alike terms. The first-release `exposure_major_roads_flood.geojson` has therefore been **removed from the repository**; the section geometry is written only locally to `data/interim/roads/major_road_sections_flood.geojson` (git-ignored) and is not published. The road-km and section tables are summary statistics (a Produced Work of OSM): credit OSM, and see 16b for the flood columns. |
| **Snapshot** | HOT Raw Data API, 13 Dec 2026 |

### 14c. Population (sections 4 and 13b)
GHS-POP R2023A 2025 (a projection; CC BY 4.0, European Commission JRC) and WorldPop R2025A 2025 (CC BY 4.0), as cited
above. They are used as the 100 m files produced in Phase 2.

## 15. Phase 4 additions

### 15a. Reported flood events (news and agency statements)
| | |
|---|---|
| **Used for** | Event log `data/processed/flood_events.csv` and the validation in `docs/04_validation.md` (`src/s32_flood_events.py`) |
| **Terms** | News articles are copyrighted by their publishers. The log keeps only facts (date, place, deaths, displacement), a link and a short quote of under 15 words for verification (fair dealing / quotation). No article text is redistributed. |
| **Access** | Read in a normal web fetch, December 2026. Robots.txt and paywalls respected; pages that refused automated access (HTTP 403/404) were **not** used, even where another site quoted them (list below). |
| **Agency statements** | FEMA FCT figures are as reported by ThisDay and Peoples Gazette (NAN); the NEMA statement is from nema.gov.ng. |

Sources read (access date 2026-12-14):

| Publisher | Published | URL | Accessed | Role |
|---|---|---|---|---|
| The Eagle Online (NAN) | 2014-08-22 | https://theeagleonline.com.ng/downpour-abuja-bridge-collapses | 2026-12-14 | event rows |
| Daily Trust | 2017-06-21 | https://dailytrust.com/?p=128111 | 2026-12-14 | event rows |
| ThisDay | 2017-08-18 | https://www.thisdaylive.com/2017/08/18/flood-kills-family-of-three-killed-in-abuja/ | 2026-12-14 | event rows |
| Daily Trust | 2017-08-30 | https://dailytrust.com/?p=137741 | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Nigerian Tribune | 2019-06-23 | https://tribuneonlineng.com/flood-of-fury-fearful-lokogoma-residents-cry-for-help/ | 2026-12-14 | event rows |
| Daily Trust | 2019-07-25 | https://dailytrust.com/?p=703943 | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| TVC News | 2019-07-26 | https://www.tvcnews.tv/flood-destroys-abuja-houses-renders-many-homeless | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Daily Trust | 2019-07-29 | https://dailytrust.com/?p=705200 | 2026-12-14 | event rows |
| Blueprint | 2019-08-03 | https://blueprint.ng/updated-tragedy-in-abuja-as-unidentified-man-car-drown-in-flood/ | 2026-12-14 | event rows |
| BusinessDay | 2020-07-25 | https://businessday.ng/news/article/rain-wreaks-havoc-as-3-people-die-properties-destroyed-in-abuja/ | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Daily Trust | 2020-07-26 | https://dailytrust.com/floods-kill-10-in-suleja-5-in-gwagwalada/ | 2026-12-14 | event rows |
| ThisDay | 2020-07-26 | https://thisdaylive.com/index.php/2020/07/26/flood-submerges-abuja-kills-three-five-missing | 2026-12-14 | event rows |
| Channels TV | 2020-07-27 | https://www.channelstv.com/2020/07/27/mother-four-children-killed-in-abuja-flood/ | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Daily Trust | 2020-08-01 | https://dailytrust.com/?p=838068 | 2026-12-14 | event rows |
| Daily Trust | 2020-08-29 | https://dailytrust.com/agony-of-gwagwalada-flood-victims/ | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Channels TV | 2020-09-01 | https://www.channelstv.com/2020/09/01/photos-flooding-ravages-abuja-community/ | 2026-12-14 | event rows |
| The ICIR | 2021-05-15 | https://www.icirnigeria.org/?p=121288 | 2026-12-14 | event rows |
| Channels TV | 2021-09-13 | https://www.channelstv.com/2021/09/13/three-killed-as-flood-hits-estate-in-abuja/ | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Peoples Gazette | 2021-09-13 | https://gazettengr.com/four-dead-properties-destroyed-as-flood-washes-out-abuja-estate/ | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Daily Trust | 2021-09-14 | https://dailytrust.com/?p=988853 | 2026-12-14 | event rows |
| TheNigeriaLawyer | 2021-09-14 | https://thenigerialawyer.com/four-dead-cars-swept-away-as-flood-wreaks-havoc-in-abuja/ | 2026-12-14 | event rows |
| The Whistler | 2022-05-05 | https://thewhistler.ng/abuja-community-where-flood-kills-residents-every-year-begs-fg-to-come-to-their-aid/ | 2026-12-14 | event rows |
| Peoples Gazette (NAN; FEMA figures) | 2023-01-08 | https://gazettengr.com/about-25000-persons-suffered-flooding-in-2022-fema/ | 2026-12-14 | event rows |
| ThisDay (FEMA figures) | 2023-01-09 | https://www.thisdaylive.com/2023/01/09/24714-persons-affected-by-floods-in-fct-in-2022-says-fema/ | 2026-12-14 | event rows |
| Daily Trust | 2023-06-26 | https://dailytrust.com/?p=1262872 | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| The ICIR | 2023-07-01 | https://www.icirnigeria.org/?p=186677 | 2026-12-14 | event rows |
| Daily Trust | 2023-07-04 | https://dailytrust.com/?p=1266642 | 2026-12-14 | event rows |
| Daily Trust | 2023-07-19 | https://dailytrust.com/?p=1274046 | 2026-12-14 | event rows |
| Daily Trust (NAN) | 2024-06-24 | https://dailytrust.com/?p=1491808 | 2026-12-14 | event rows |
| NEMA | 2025-09-16 | https://nema.gov.ng/nema-coordinates-relief-distribution-for-flood-victims-in-abaji-area-council/ | 2026-12-14 | event rows |
| Daily Trust | 2026-06-02 | https://dailytrust.com/?p=1912280 | 2026-12-14 | event rows |
| Daily Trust | 2026-08-16 | https://dailytrust.com/?p=1941095 | 2026-12-14 | event rows |
| Legit.ng | 2026-08-16 | https://www.legit.ng/nigeria/1725488-floods-submerge-cars-leave-residents-stranded-abuja/ | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Daily Trust | 2026-08-17 | https://dailytrust.com/?p=1941241 | 2026-12-14 | event rows |
| Daily Trust (via AllAfrica) | 2026-08-18 | https://allafrica.com/stories/202608190065.html | 2026-12-14 | read; supports or duplicates kept rows (see rejected list) |
| Vanguard (via AllAfrica) | 2026-08-23 | https://allafrica.com/stories/202608240811.html | 2026-12-14 | event rows |
| Daily Trust | 2026-09-10 | Daily Trust, 10 September 2026, report on flooding in Abuja and Abia (URL held privately; see section 16f) | 2026-12-14 | event rows |
| Daily Trust (via AllAfrica) | — | https://allafrica.com/stories/202604010024.html | 2026-12-14 | read; item rejected (not a flood) |
| Daily Trust | — | https://dailytrust.com/?p=129695 | 2026-12-14 | read; item rejected (too vague) |
| Daily Trust | — | https://dailytrust.com/?p=1714023 | 2026-12-14 | read; item rejected (not a flood) |
| Daily Trust (opinion column) | — | https://dailytrust.com/?p=1946184 | 2026-12-14 | read; item rejected (too vague) |
| Daily Trust | — | https://dailytrust.com/?p=1947881 | 2026-12-14 | read; item rejected (too vague) |
| Daily Trust | — | https://dailytrust.com/?p=282320 | 2026-12-14 | read; item rejected (outside time window) |
| Daily Trust | — | https://dailytrust.com/?p=286524 | 2026-12-14 | read; item rejected (outside time window) |
| Daily Trust | — | https://dailytrust.com/?p=989260 | 2026-12-14 | read; item rejected (too vague) |
| The Sun | — | https://thesun.ng/2-die-in-abuja-flood/ | 2026-12-14 | read; item rejected (outside FCT) |
| The ICIR | — | https://www.icirnigeria.org/flood-series-mapping-out-areas-in-abuja-prone-to-flooding/ | 2026-12-14 | read; item rejected (too vague) |

Pages that refused access and were not used:

| Publisher | URL | HTTP status |
|---|---|---|
| Vanguard | https://www.vanguardngr.com/2024/06/flooding-two-feared-dead-in-early-monday-rain-in-abuja/ | 403 |
| Sahara Reporters | https://saharareporters.com/2024/06/24/popular-trademore-estate-abuja-hit-severe-flooding-homes-submerged-residents-stranded | 403 |
| Sahara Reporters | https://saharareporters.com/2024/07/05/floods-cut-over-10000-residents-nigerian-capital-abuja-amid-loss-lives-property | 403 |
| Sahara Reporters | https://saharareporters.com/2019/07/25/flood-sacks-abuja-residents-paralyses-commercial-activities | 403 |
| Sahara Reporters | https://saharareporters.com/2021/09/13/three-dead-cars-swept-away-flood-wrea%C4%B7s-havoc-abuja | 403 |
| Sahara Reporters | https://saharareporters.com/2023/06/23/communities-nigerias-capital-abuja-lament-flood-submerges-houses-cars-residents-forced | 403 |
| Sahara Reporters | not accessible | 403 |
| Sahara Reporters | https://saharareporters.com/2026/08/17/flood-ravages-abuja-communities-despite-fcts-n2274billion-statutory-allocation | 403 |
| Sahara Reporters | https://saharareporters.com/2026/08/17/exclusive-kano-deputy-gov-ex-igs-homes-hit-flood-abuja-residents-blame-canal-blockage | 403 |
| Sahara Reporters | https://saharareporters.com/2026/09/02/abuja-residents-trapped-vehicles-submerged-flood-takes-over-lugbe-airport-road | 403 |
| TheCable | https://thecable.ng/?p=1027733 | 403 |
| TheCable | https://www.thecable.ng/many-residents-trapped-as-flood-overruns-estate-in-abuja | 403 |
| TheCable | https://thecable.ng/flood-kills-five-submerges-bridge-in-abuja | 403 |
| TheCable | https://www.thecable.ng/?p=372501 | 403 |
| Leadership | https://leadership.ng/residents-trapped-houses-cars-submerged-as-flood-takes-over-abuja-estate | 403 |
| Leadership | https://leadership.ng/updated-1-dies-4-rescued-as-flood-ravages-abuja-estate | 403 |
| The Guardian (Nigeria) | https://guardian.ng/news/nigeria/residents-trapped-as-flood-takes-over-lugbe-community-in-abuja/ | 403 |
| The Guardian (Nigeria) | https://guardian.ng/?p=2909942 | 403 |
| The Guardian (Nigeria) | https://guardian.ng/?p=2899792 | 403 |
| The Guardian (Nigeria) | https://guardian.ng/?p=1530608 | 403 |
| The Guardian (Nigeria) | https://guardian.ng/?p=391294 | 403 |
| The Guardian (Nigeria) | https://guardian.ng/news/flood-destroys-worship-centres-farmlands-houses-in-kuje/amp | 403 |
| ReliefWeb (ECHO Daily Flash) | https://reliefweb.int/report/nigeria/nigeria-floods-fema-abuja-nimet-noaa-cpc-floodlist-echo-daily-flash-16-september-2021 | 403 |
| AllAfrica | https://allafrica.com/stories/202507250644.html | 403 |
| AllAfrica | https://allafrica.com/stories/202406250189.html | 403 |
| AllAfrica | https://allafrica.com/stories/202406240388.html | 403 |
| AllAfrica | https://allafrica.com/stories/202406250446.html | 403 |
| Voice of Nigeria | https://von.gov.ng/?p=268312 | 404 |

### 15b. OpenStreetMap named features (gazetteer)
| | |
|---|---|
| **Used for** | Geocoding event places (`src/s31_osm_named.py` → `data/interim/places/osm_named_all_fct.gpkg`, every named point / polygon in FCT + 5 km) |
| **Source** | HOT Raw Data API snapshot, 14 Dec 2026. https://api-prod.raw-data.hotosm.org/ |
| **Licence** | ODbL 1.0, "© OpenStreetMap contributors". The event coordinates derived from OSM features are credited in `geocode_note`. |

### 15c. GRID3 facility names as village locations
GRID3 school and health-facility points (sections 2 and 9; CC BY 4.0) are used as proxies for villages named in
reports (centroid of the facilities named after the village). Credit as in 14a.

### 15d. Sentinel-2 L2A imagery (Kutunku check)
| | |
|---|---|
| **Citation** | Copernicus Sentinel-2 data (2026), processed by ESA; Level-2A via Microsoft Planetary Computer, collection `sentinel-2-l2a`. https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a |
| **Licence** | Copernicus Sentinel data terms: free, full and open; attribution "Contains modified Copernicus Sentinel data 2026". |
| **Used** | Two scenes of tile 32PKQ (12 Dec 2026 and 28 Oct 2026), ward window only (`data/interim/kutunku/`, git-ignored); `figures/phase4/kutunku_check.jpg`. |

## 16. Phase 3b additions (peer-review revisions)

### 16a. OpenStreetMap protected areas
| | |
|---|---|
| **Dataset** | OSM polygons tagged `boundary=protected_area`, `boundary=national_park` or `leisure=nature_reserve` in the FCT + 5 km, HOT Raw Data API snapshot (same service as section 8). |
| **Licence** | ODbL 1.0, "© OpenStreetMap contributors" |
| **Used for** | Excluding protected land from the "developable land" denominator (`src/s38_growth_variants.py`). OSM maps only 0.1 km² inside the FCT, so the effect is negligible (`growth_variants_masks.csv`). |
| **Files** | `data/raw/places/osm_protected_fct.zip`, `data/interim/places/osm_protected_fct.gpkg` (git-ignored) |

### 16b. Licence of flood-derived outputs
The flood v2 zones and scores are derived from FABDEM V1-2 (**CC BY-NC-SA 4.0**, section 12b). **All flood-derived
outputs inherit CC BY-NC-SA 4.0**: non-commercial use only, with attribution, and adaptations under the same licence.
This covers:
- every flood column of `data/processed/` tables: `growth_*`, `exposure_*` (people, **ward rows**, facilities, the named
  facility list, roads km, **major road sections**), `heat_elev_flood_dependence.csv`, `validation/*`, `flood_*`;
- every figure that shows flood zones or flood-based counts (`figures/phase1b`–`phase4`);
- any GeoJSON or web layer carrying flood scores (such as the local road sections file), which is why no such file is
  published.
Where a table also carries a share-alike term from another source (GRID3 wards: CC BY-SA 4.0; OSM: ODbL), the outputs are
kept as summary tables and the stricter non-commercial share-alike terms of FABDEM apply to the flood columns. Heat-only
and growth-only outputs (no flood column) keep the terms of their own sources.

### 16c. Literature page reference
Mahmoud et al. (2016), section 10 above: the statement that more vegetation in 2001 reflects "annual variation (in 2001
comparatively high precipitation values were recorded) and increasing precipitation trends after the 1980 drought
period" is on **p. 18** of the open-access PDF in `docs/literature/`.

## 16d. Phase 5 additions

### 16d-1. Copernicus EMS Global Flood Monitoring (GFM)
| | |
|---|---|
| **Product** | GFM ensemble flood extent (Sentinel-1 IW GRDH, VV; ensemble of the DLR, LIST and TU Wien algorithms), with its exclusion mask. Equi7 tile `E039N060T3` (AF020M, 20 m). GFM NRT version v3.1.0 tags on the files. |
| **Access** | Public STAC catalogue of EODC: `https://stac.eodc.eu/api/v1`, collection `GFM`. Cloud-optimised GeoTIFFs on `https://data.eodc.eu/collections/GFM_LAYERS/` were read by HTTP range requests (FCT + 5 km window only). **No account or login needed** (checked 2026-12-16). No robots.txt is served on either host. |
| **Accessed** | 2026-12-16 (catalogue queries and file reads). Item list: `data/processed/satellite/gfm_items.csv`. |
| **Licence** | Copernicus Emergency Management Service. The CEMS floods licence (https://ewds.climate.copernicus.eu/licences/cems-floods) grants free reproduction, distribution and adaptation with the notice **"Contains modified Copernicus Emergency Management Service information 2026"**. **GFM terms of service confirmed** (https://global-flood.emergency.copernicus.eu/terms-of-service/, read in a browser on 2026-12-17; the page is rendered by JavaScript and could not be read by a script): they allow reproduction, distribution, communication to the public, and adaptation or combination with other data; intellectual property in modified outputs belongs to their creator. Required notice for modified data: **"Contains modified Copernicus Emergency Management Service information 2026"**, carried by every output that uses GFM (`figures/phase5/satellite_flood_over_v2.png`, `data/processed/satellite/NOTICE.md` for the CSVs, the GeoTIFF tags in `data/interim/gfm/`, `docs/05_satellite_check.md`). CEMS data are for information only and are not an early warning, and come with no warranty. |
| **Citation** | Copernicus Emergency Management Service (2026). Global Flood Monitoring (GFM) ensemble flood extent. European Commission JRC; processed and hosted by EODC. Methods: https://doi.org/10.3390/rs14153673 and the other references listed in the STAC collection. |
| **Used** | `src/s42_gfm.py` (download, per-day observed / flooded masks in `data/interim/gfm/`, git-ignored), `src/s45_satellite_check.py` (pre-registered test), `figures/phase5/satellite_flood_over_v2.png`. Outputs combine GFM with the FABDEM-derived flood layer, so they carry CC BY-NC-SA 4.0 as well. |

### 16d-2. Re-used data (no new downloads)
JRC Global Surface Water v1.3 (permanent water; section 11), GHS-BUILT-S / GHS-POP R2023A, WorldPop R2025A, GRID3
wards and facilities, OSM roads and protected areas, and the frozen flood v2 and heat v2 layers. The ward indicator
panel (`data/processed/ward_panel.csv`) keeps GRID3 ward identifiers (CC BY-SA 4.0), heat-only columns and flood-derived
columns (CC BY-NC-SA 4.0) in separate, prefixed blocks; `ward_panel_dictionary.csv` gives the licence of every column.

The Phase 4 event log lists one Sahara Reporters page (2023) as "not accessible" without its URL. The page's address
named a victim, so it was removed in Phase 5; the publisher and HTTP status are kept.

## 16e. Ward geometry and flood values in one map (Phase 5b decision, 17 Dec 2026)
GRID3 NGA Operational Wards v4.0 are CC BY-SA 4.0; FABDEM-derived values (flood zones, scores, counts) are CC BY-NC-SA
4.0. Both are share-alike with different terms, so a map that combines GRID3 ward polygons with FABDEM-derived values
cannot meet both. **Decision:** no published output combines them.
- Public ward-level outputs are **tables without geometry** (ward rows of `exposure_people*.csv`, `ward_panel.csv`) or
  **maps with one point per ward** (a point inside each GRID3 ward) over geoBoundaries council outlines (CC BY 4.0,
  section 1): `figures/phase3/wards_people_in_flood_zones.png` and `figures/phase4/kutunku_check.jpg` (ward outline
  replaced by a point).
- **Ward points are label positions only:** one point guaranteed to fall inside each ward polygon, used to place a
  symbol. They are not the location of people, facilities or events, and not ward centres.
- **Internal only, not public (Phase 5c):** `figures/phase5/ward_high_columns_map.png`. It also draws one point per
  ward, but a count of "high" columns acts as a composite index, so it is not part of the public outputs.
- **CC BY ward boundaries:** none found. geoBoundaries gbOpen has no Nigeria ADM3 (API `gbOpen/NGA/ADM3/`: "Boundary
  not found", 17 Dec 2026). The OCHA COD-AB for Nigeria was not checked.
- `data/processed/boundaries/fct_wards.geojson` (GRID3 geometry alone, no flood values) stays under CC BY-SA 4.0.

## 16f. One missing-person report: citation without URL (Phase 5c, 17 Dec 2026)
The Daily Trust article of 10 Sep 2026 on a flood in Gwagwalada that left one person missing names that person. In
public docs it is cited as **"Daily Trust, 10 September 2026, report on flooding in Abuja and Abia"**, without its URL or headline. **The URL is held privately**
in `data/private/event_urls.csv`, which is git-ignored, and is in no tracked file. In the code and data
(`src/s32_flood_events.py`, `data/processed/flood_events.csv`, `flood_events_rejected.csv`,
`validation/event_hits.csv`, `validation/kutunku_events.csv`) the URL field reads "Daily Trust, 10 Sep 2026 (URL held
privately; the article names a person)". The URL was also removed from git history (third rewrite, 17 Dec 2026; see
the README). The analysis does not use the URL, so every result is unchanged. The event's street and
landmark are withheld (Phase 5b). Its geocoded point stays exact in the internal data, because rounding it changes the
threshold-free validation results; public figures draw event points rounded to 3 decimals of a degree (about 100 m).

## 17. Planned, not yet downloaded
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
| Copernicus EMS GFM ensemble flood extent + exclusion mask (window reads, FCT + 5 km) | 1 | 0.2 | 2026-12-16 | — |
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
| OSM named points and polygons via HOT Raw Data API (name=*, FCT+5km polygon) | 1 | 0.3 | 2026-12-14 | 14 Dec 2026 |
| OSM places via HOT Raw Data API (place=* points/polygons, landuse=residential polygons) | 1 | 0.2 | 2026-12-13 | 13 Dec 2026 |
| OSM protected areas via HOT Raw Data API (boundary=protected_area/national_park, leisure=nature_reserve) | 1 | 0.0 | 2026-12-15 | 15 Dec 2026 |
| OSM roads via HOT Raw Data API (highway=* lines, FCT+5km polygon) | 1 | 7.3 | 2026-12-13 | 13 Dec 2026 |
| OSM waterways via HOT Raw Data API (waterway=* lines, FCT+5km polygon) | 1 | 0.2 | 2026-12-13 | 13 Dec 2026 |
| Sentinel-2 L2A S2B_MSIL2A_20261212T095329_R079_T32PKQ_20261212T122116 (Kutunku window, Planetary Computer) | 1 | 7.0 | 2026-12-14 | — |
| Sentinel-2 L2A S2C_MSIL2A_20261028T095121_R079_T32PKQ_20261028T152504 (Kutunku window, Planetary Computer) | 1 | 7.2 | 2026-12-14 | — |
| WRI Aqueduct Floods v2 riverine (window read) | 33 | 0.1 | 2026-12-13 | — |
| WorldPop Global2 R2025A NGA constrained 2020 | 1 | 152.7 | 2026-12-13 | 07 Aug 2025 |
| WorldPop Global2 R2025A NGA constrained 2025 | 1 | 157.0 | 2026-12-13 | 08 Aug 2025 |
| geoBoundaries NGA ADM1 (NGA-ADM1-27671186) | 1 | 2.3 | 2026-12-13 | — |
| geoBoundaries NGA ADM2 (NGA-ADM2-84004449) | 1 | 9.4 | 2026-12-13 | — |
| **Total** | 87 | 1026.3 | | |
<!-- FILES:END -->

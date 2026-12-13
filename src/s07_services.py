"""Step 2g: GRID3 Nigeria critical services and settlement extents, FCT + 5 km only.

- Health facilities: GRID3 NGA Health Facilities v4.0 (HDX, CC BY 4.0), per-state zip -> FCT member.
- Schools: GRID3 NGA Education Facilities (HDX, CC BY 4.0), Nigeria_-_Schools.zip -> clipped.
- Settlement extents: GRID3 NGA Settlement Extents v4.1 (CC BY-SA 4.0), queried from GRID3's public ArcGIS
  feature service by the FCT + 5 km envelope (paged, 2000 per page), then clipped to the buffer polygon.
Outputs: data/interim/services/*.gpkg
"""
import sys
import zipfile

import geopandas as gpd

from src.clip import clip_vector, study_area
from src.config import INTERIM, RAW
from src.fetch import download, log_download

HEALTH_ZIP = ("https://data.humdata.org/dataset/8fc250b2-5805-4f7a-8818-031efab5b36c/resource/"
              "3640551f-1f0d-4861-8460-cfccd0235e4a/download/state_grid3_nga_health_facility_v4_0.zip")
SCHOOLS_ZIP = ("https://data.humdata.org/dataset/ec228c18-8edc-4f3c-94c9-a6b946af7229/resource/"
               "8dcb7188-16f2-447a-b006-1895e450bf11/download/nigeria_-_schools.zip")
SETTLEMENTS_FS = ("https://services3.arcgis.com/BU6Aadhn6tbBEdyk/arcgis/rest/services/"
                  "GRID3_NGA_settlement_extents_v4_1/FeatureServer/0/query")

OUT = INTERIM / "services"


def read_member(z, pick):
    with zipfile.ZipFile(z) as zf:
        names = zf.namelist()
    members = [n for n in names if pick(n)]
    print(z.name, "->", members[:5], f"({len(names)} members)")
    return members


def health():
    z = download(HEALTH_ZIP, RAW / "services" / "state_grid3_nga_health_facility_v4_0.zip",
                 "GRID3 NGA Health Facilities v4.0 (state zip)", timeout=300)
    m = read_member(z, lambda n: n.lower().endswith(".gpkg") and any(k in n.lower() for k in ("fct", "federal", "abuja")))
    if not m:  # fall back to all members and filter spatially
        m = read_member(z, lambda n: n.lower().endswith(".gpkg"))
    gdf = gpd.pd.concat([gpd.read_file(f"/vsizip/{z.as_posix()}/{x}") for x in m], ignore_index=True)
    gdf = clip_vector(gpd.GeoDataFrame(gdf, crs=gdf.crs))
    OUT.mkdir(parents=True, exist_ok=True)
    gdf.to_file(OUT / "health_facilities_grid3_v4_fct.gpkg", driver="GPKG")
    print("health facilities:", len(gdf))


def schools():
    z = download(SCHOOLS_ZIP, RAW / "services" / "nigeria_-_schools.zip",
                 "GRID3 NGA Education Facilities (Nigeria_-_Schools.zip)", timeout=300)
    m = read_member(z, lambda n: n.lower().endswith((".shp", ".gpkg", ".geojson")))
    area = study_area()
    gdf = gpd.read_file(f"/vsizip/{z.as_posix()}/{m[0]}", bbox=tuple(area.to_crs(4326).total_bounds))
    gdf = clip_vector(gdf)
    OUT.mkdir(parents=True, exist_ok=True)
    gdf.to_file(OUT / "schools_grid3_fct.gpkg", driver="GPKG")
    print("schools:", len(gdf))


def settlements():
    import time
    import requests
    from src.config import USER_AGENT
    area = study_area(4326)
    xmin, ymin, xmax, ymax = area.total_bounds
    base = {"where": "1=1", "geometry": f"{xmin},{ymin},{xmax},{ymax}", "geometryType": "esriGeometryEnvelope",
            "inSR": 4326, "spatialRel": "esriSpatialRelIntersects", "outFields": "*", "outSR": 4326,
            "orderByFields": "fid", "f": "geojson"}
    raw_dir = RAW / "services" / "settlement_extents_v4_1_pages"
    raw_dir.mkdir(parents=True, exist_ok=True)
    parts, offset = [], 0
    while True:
        page = raw_dir / f"page_{offset:06d}.geojson"
        if not page.exists():
            q = dict(base, resultOffset=offset, resultRecordCount=2000)
            r = requests.get(SETTLEMENTS_FS, params=q, timeout=300, headers={"User-Agent": USER_AGENT})
            r.raise_for_status()
            page.write_bytes(r.content)
            time.sleep(1)
        g = gpd.read_file(page)
        if len(g) == 0:
            break
        parts.append(g)
        print("page", offset, len(g), flush=True)
        offset += len(g)
    gdf = gpd.GeoDataFrame(gpd.pd.concat(parts, ignore_index=True), crs=parts[0].crs)
    gdf = gdf.drop_duplicates("fid")
    gdf = clip_vector(gdf)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "settlement_extents_grid3_v4_1_fct.gpkg"
    gdf.to_file(out, driver="GPKG")
    log_download("GRID3 NGA Settlement Extents v4.1 (feature service, FCT+5km envelope, paged)", out,
                 SETTLEMENTS_FS + "?geometry=<FCT+5km envelope>")
    print("settlement extents:", len(gdf))


if __name__ == "__main__":
    import rasterio
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="5",
                      GDAL_HTTP_RETRY_DELAY="5", CPL_VSIL_CURL_CHUNK_SIZE="1048576"):
        for step in (sys.argv[1:] or ["health", "schools", "settlements"]):
            globals()[step]()

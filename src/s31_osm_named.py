"""Phase 4 geocoding gazetteer: every named OSM point and polygon in the FCT + 5 km (HOT Raw Data API snapshot).

Used only to geocode reported flood places (src/s32_flood_events.py). Same API and terms as section 8 of
docs/sources.md (ODbL, (c) OpenStreetMap contributors). Small single request, resumable download with retries.
Output: data/interim/places/osm_named_all_fct.gpkg
"""
import ast
import json
import time
import zipfile

import geopandas as gpd
import pandas as pd
import requests

from src.clip import study_area
from src.config import INTERIM, RAW, USER_AGENT
from src.fetch import download

API = "https://api-prod.raw-data.hotosm.org/v1"
OUT = INTERIM / "places" / "osm_named_all_fct.gpkg"


def fetch(retries=6):
    area = study_area(4326)
    geom = area.geometry.iloc[0].simplify(0.001)
    body = {"fileName": "osm_named_all_fct", "outputType": "geojson", "geometryType": ["point", "polygon"],
            "geometry": json.loads(gpd.GeoSeries([geom]).to_json())["features"][0]["geometry"],
            "filters": {"tags": {"all_geometry": {"join_or": {"name": []}}}}, "bindZip": True}
    h = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    for attempt in range(retries):
        try:
            task = requests.post(f"{API}/snapshot/", json=body, headers=h, timeout=120).json()
            url = f"{API}/tasks/status/{task.get('task_id') or task.get('taskId')}/"
            for _ in range(120):
                s = requests.get(url, headers=h, timeout=60).json()
                if s.get("status") in ("SUCCESS", "FAILURE"):
                    break
                time.sleep(10)
            if s.get("status") == "SUCCESS":
                break
        except requests.RequestException as e:
            print("retry", attempt, type(e).__name__)
            time.sleep(15 * (attempt + 1))
    z = download(s["result"]["download_url"], RAW / "places" / "osm_named_all_fct.zip",
                 "OSM named points and polygons via HOT Raw Data API (name=*, FCT+5km polygon)", overwrite=True)
    with zipfile.ZipFile(z) as zf:
        names = [n for n in zf.namelist() if n.endswith(".geojson") and "clipping" not in n]
    gdf = pd.concat([gpd.read_file(f"/vsizip/{z.as_posix()}/{n}") for n in names], ignore_index=True)
    gdf = gpd.GeoDataFrame(gdf, crs="EPSG:4326")
    t = gdf["tags"].map(lambda v: ast.literal_eval(v) if isinstance(v, str) else (v or {}))
    gdf["name"] = t.map(lambda d: d.get("name"))
    gdf["kind"] = t.map(lambda d: next((f"{k}={d[k]}" for k in ("place", "amenity", "landuse", "leisure", "shop", "man_made",
                                                                  "military", "building", "highway", "bridge", "tourism",
                                                                  "office", "natural", "waterway") if k in d), ""))
    gdf = gdf[gdf["name"].notna()].copy()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_file(OUT, driver="GPKG")
    print("named features", len(gdf))
    return gdf


if __name__ == "__main__":
    fetch()

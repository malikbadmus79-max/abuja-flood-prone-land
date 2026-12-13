"""Step 2h: OpenStreetMap roads for FCT + 5 km.

Geofabrik's robots.txt disallows automated fetching of *.osm.pbf and *.shp.zip, the public Overpass
instance refused this client, and the HOT national GeoParquet needs a GDAL Parquet driver we do not have.
We therefore use the HOT OSM Raw Data API (api-prod.raw-data.hotosm.org, `POST /v1/snapshot/`, no account),
which extracts current OSM data for a polygon: here the FCT + 5 km buffer, `highway=*` lines only.
OSM data (c) OpenStreetMap contributors, ODbL 1.0.
Output: data/interim/roads/osm_roads_fct.gpkg (+ raw zip in data/raw/roads/)
Also (Phase 1): `waterways` extracts OSM `waterway=*` lines -> data/interim/water/osm_waterways_fct.gpkg,
used only to choose the stream-network threshold for HAND.
"""
import sys
import json
import time
import zipfile

import geopandas as gpd
import requests

from src.clip import clip_vector, study_area
from src.config import INTERIM, RAW, USER_AGENT
from src.fetch import download

API = "https://api-prod.raw-data.hotosm.org/v1"


def main(key="highway", name="osm_roads_fct", subdir="roads", label="OSM roads"):
    area = study_area(4326)
    geom = area.geometry.iloc[0].simplify(0.001)  # ~100 m simplification of the buffer outline
    body = {
        "fileName": name,
        "outputType": "geojson",
        "geometryType": ["line"],
        "geometry": json.loads(gpd.GeoSeries([geom]).to_json())["features"][0]["geometry"],
        "filters": {"tags": {"line": {"join_or": {key: []}}}},
        "bindZip": True,
    }
    h = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    r = requests.post(f"{API}/snapshot/", json=body, headers=h, timeout=120)
    r.raise_for_status()
    task = r.json()
    print("task", task, flush=True)
    status_url = f"{API}/tasks/status/{task.get('task_id') or task.get('taskId')}/"
    for _ in range(120):
        s = requests.get(status_url, headers=h, timeout=60).json()
        if s.get("status") in ("SUCCESS", "FAILURE", "REVOKED"):
            break
        time.sleep(10)
    print("status", json.dumps(s)[:600], flush=True)
    if s.get("status") != "SUCCESS":
        raise RuntimeError(s)
    res = s["result"]
    z = download(res.get("download_url") or res.get("downloadUrl"), RAW / subdir / f"{name}_hotosm_rawdata.zip",
                 f"{label} via HOT Raw Data API ({key}=* lines, FCT+5km polygon)", timeout=900, overwrite=True)
    with zipfile.ZipFile(z) as zf:
        names = zf.namelist()
        meta = [n for n in names if n.endswith(".json") and "geojson" not in n]
        gj = [n for n in names if n.endswith(f"{name}.geojson")][0]
        if meta:
            print("export metadata:", zf.read(meta[0])[:800].decode("utf-8", "replace"))
    gdf = gpd.read_file(f"/vsizip/{z.as_posix()}/{gj}")
    gdf = clip_vector(gdf)
    out = INTERIM / subdir / f"{name}.gpkg"
    out.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_file(out, driver="GPKG")
    print(f"{label}:", len(gdf), "columns:", list(gdf.columns)[:15])


if __name__ == "__main__":
    if "waterways" in sys.argv[1:]:
        main(key="waterway", name="osm_waterways_fct", subdir="water", label="OSM waterways")
    else:
        main()

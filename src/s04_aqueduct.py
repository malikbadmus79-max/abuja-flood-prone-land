"""Step 2d: WRI Aqueduct Floods v2 riverine inundation depth (m), ~1 km (30 arc-sec), EPSG:4326.

Baseline (historical, WATCH 1960-1999, labelled 1980) and 2050 under RCP4.5 and RCP8.5 for all 5 GCMs;
return periods 10, 25, 100 years. Only the FCT + 5 km window is read remotely (HTTP range / GDAL vsicurl).
Clipped GeoTIFFs -> data/interim/aqueduct/.
"""
import re

import rasterio
import requests

from src.clip import clip_raster
from src.config import INTERIM
from src.fetch import log_download

BASE = "https://aqueduct.wridata.org/AqueductFloods20/"
RPS = ["00010", "00025", "00100"]


def file_list():
    html = requests.get(BASE + "index.html", timeout=60).text
    names = sorted(set(re.findall(r"href='(inunriver_[^']+\.tif)'", html)))
    keep = [n for n in names if n.endswith(tuple(f"rp{r}.tif" for r in RPS))
            and ("historical" in n or "_2050_" in n)]
    return keep


def main():
    names = file_list()
    print(len(names), "files")
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="3"):
        for n in names:
            out = INTERIM / "aqueduct" / n.replace(".tif", "_fct.tif")
            if out.exists():
                continue
            url = BASE + n
            clip_raster(f"/vsicurl/{url}", out, {"source_url": url, "units": "m inundation depth"})
            log_download("WRI Aqueduct Floods v2 riverine (window read)", out, url)
            print("clipped", out.name, flush=True)


if __name__ == "__main__":
    main()

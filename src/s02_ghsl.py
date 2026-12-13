"""Step 2b/2c: GHSL R2023A built-up surface (GHS-BUILT-S) and population (GHS-POP), all epochs 1975-2030.

Tile R8_C19 (Mollweide ESRI:54009, 100 m) covers the whole FCT + 5 km buffer.
Raw zips -> data/raw/ghsl/ ; clipped GeoTIFFs -> data/interim/ghsl/ (native CRS, no resampling).
"""
import sys
import zipfile

from src.clip import clip_raster
from src.config import INTERIM, RAW
from src.fetch import download

BASE = "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL"
EPOCHS = list(range(1975, 2031, 5))
TILE = "R8_C19"
PRODUCTS = {
    "BUILT_S": "GHS_BUILT_S_GLOBE_R2023A/GHS_BUILT_S_E{y}_GLOBE_R2023A_54009_100/V1-0/tiles/GHS_BUILT_S_E{y}_GLOBE_R2023A_54009_100_V1_0_{t}.zip",
    "POP": "GHS_POP_GLOBE_R2023A/GHS_POP_E{y}_GLOBE_R2023A_54009_100/V1-0/tiles/GHS_POP_E{y}_GLOBE_R2023A_54009_100_V1_0_{t}.zip",
}


def run(product: str):
    for y in EPOCHS:
        url = f"{BASE}/{PRODUCTS[product].format(y=y, t=TILE)}"
        z = download(url, RAW / "ghsl" / url.rsplit("/", 1)[1], f"GHSL GHS-{product.replace('_', '-')} R2023A E{y}", timeout=900)
        with zipfile.ZipFile(z) as zf:
            tif = [n for n in zf.namelist() if n.endswith(".tif")][0]
        out = INTERIM / "ghsl" / f"ghs_{product.lower()}_E{y}_fct.tif"
        clip_raster(f"/vsizip/{z.as_posix()}/{tif}", out,
                    {"product": f"GHS_{product}_GLOBE_R2023A", "epoch": str(y), "tile": TILE})
        print("clipped", out.name, flush=True)


if __name__ == "__main__":
    for p in (sys.argv[1:] or ["BUILT_S", "POP"]):
        run(p)

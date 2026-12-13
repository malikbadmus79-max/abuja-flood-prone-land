"""Step 2c: WorldPop Global2 R2025A, Nigeria, constrained population counts, 100 m, 2020 and 2025.

The WorldPop server does not support HTTP range requests, so the national GeoTIFFs (~146 MB each) are
downloaded in full to data/raw/worldpop/ (git-ignored) and clipped to FCT + 5 km.
Output: data/interim/worldpop/worldpop_nga_pop_{year}_CN_100m_R2025A_fct.tif
"""
from src.clip import clip_raster
from src.config import INTERIM, RAW
from src.fetch import download

URL = ("https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/{y}/NGA/v1/100m/constrained/"
       "nga_pop_{y}_CN_100m_R2025A_v1.tif")


def main(years=(2020, 2025)):
    for y in years:
        url = URL.format(y=y)
        raw = download(url, RAW / "worldpop" / url.rsplit("/", 1)[1], f"WorldPop Global2 R2025A NGA constrained {y}", timeout=900)
        out = INTERIM / "worldpop" / f"worldpop_nga_pop_{y}_CN_100m_R2025A_fct.tif"
        clip_raster(raw, out, {"source_url": url, "units": "people per 100 m cell"})
        print("clipped", out.name, flush=True)


if __name__ == "__main__":
    main()

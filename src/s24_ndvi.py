"""Phase 2C: dry-season Landsat NDVI at c.1986, c.2001, c.2014, c.2024 on the 100 m grid (green-cover indicator).

Scene choice (from data/processed/landsat_inventory_scenes.csv): path/row 189/054, FCT coverage >= 0.9, land cloud <= 15 %,
no Landsat 7 SLC-off; **December scenes for every epoch** so the vegetation stage is comparable (November/March were
not available clear for every epoch). A second December scene per epoch fills cloud gaps only.
Collection 2 L2 surface reflectance, red and NIR (scale 0.0000275, offset -0.2), read from Planetary Computer onto
G100 with average resampling; QA_PIXEL bits 0-4 (fill, dilated cloud, cirrus, cloud, shadow) masked and dilated 200 m.
NDVI = (NIR - red) / (NIR + red).

Unstable connection: each scene is cached as data/interim/ndvi/ndvi_{scene}.tif once read; up to 8 retries per scene.
Outputs: data/interim/ndvi/ndvi_c{epoch}.tif (composite), data/processed/ndvi_scenes.csv.
Approximate: TM / ETM+ / OLI differ in band response and calibration; one date per epoch.
"""
import time

import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
from odc.geo.geobox import GeoBox
from odc.stac import load
from scipy import ndimage

from src.config import INTERIM, PROCESSED
from src.grid import G100, fct_mask, read, write

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
OUT = INTERIM / "ndvi"
EPOCHS = {  # label: (primary, gap-fill)
    1986: ("LT05_L2SP_189054_19861226_02_T1", "LT04_L2SP_189054_19871221_02_T1"),
    2001: ("LE07_L2SP_189054_20011227_02_T1", "LE07_L2SP_189054_20021230_02_T1"),
    2014: ("LC08_L2SP_189054_20141207_02_T1", "LC08_L2SP_189054_20151210_02_T1"),
    2024: ("LC08_L2SP_189054_20241202_02_T1", "LC08_L2SP_189054_20231216_02_T1"),
}


def scene_ndvi(scene_id):
    f = OUT / f"ndvi_{scene_id}.tif"
    if f.exists():
        return read(f)
    for attempt in range(8):
        try:
            cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
            item = cat.get_collection("landsat-c2-l2").get_item(scene_id)
            gb = GeoBox(G100.shape, G100.transform, G100.crs)
            ds = load([item], bands=["red", "nir08"], geobox=gb, resampling="average", chunks={})
            qa = load([item], bands=["qa_pixel"], geobox=gb, resampling="nearest", chunks={})["qa_pixel"].isel(time=0).values
            red = ds["red"].isel(time=0).values.astype("float32")
            nir = ds["nir08"].isel(time=0).values.astype("float32")
            bad = ((qa.astype("int64") & 0b11111) != 0) | (qa == 0) | (red == 0) | (nir == 0)
            bad = ndimage.binary_dilation(bad, iterations=2)
            red, nir = red * 0.0000275 - 0.2, nir * 0.0000275 - 0.2
            with np.errstate(all="ignore"):
                ndvi = np.where(bad, np.nan, (nir - red) / (nir + red)).astype("float32")
            write(f, ndvi, G100, tags={"scene": scene_id, "definition": "NDVI from C2 L2 SR, 100 m average, QA masked"})
            return ndvi
        except Exception as e:  # noqa: BLE001
            wait = 30 * (attempt + 1)
            print(f"{scene_id}: attempt {attempt} failed ({type(e).__name__}: {str(e)[:100]}); retry in {wait}s", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"{scene_id} failed after retries")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fct = fct_mask(G100)
    rows = []
    for ep, (a, b) in EPOCHS.items():
        na = scene_ndvi(a)
        cov_a = float(np.isfinite(na[fct]).mean())
        comp, filled = na.copy(), 0
        if cov_a < 0.999:
            nb = scene_ndvi(b)
            gap = ~np.isfinite(comp) & np.isfinite(nb)
            filled = int((gap & fct).sum())
            comp[gap] = nb[gap]
        write(OUT / f"ndvi_c{ep}.tif", comp, G100, tags={"primary": a, "gap_fill": b if filled else "", "fct_cells_filled": filled})
        rows.append({"epoch": f"c.{ep}", "primary_scene": a, "primary_date": a[17:25], "primary_fct_valid": round(cov_a, 4),
                     "gap_fill_scene": b if filled else "", "fct_cells_filled": filled,
                     "composite_fct_valid": round(float(np.isfinite(comp[fct]).mean()), 4),
                     "fct_median_ndvi": round(float(np.nanmedian(comp[fct])), 3)})
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(PROCESSED / "ndvi_scenes.csv", index=False)


if __name__ == "__main__":
    main()

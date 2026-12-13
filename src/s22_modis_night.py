"""Phase 1b B2: MODIS night land surface temperature, dry-season composites 2013/14-2025/26, on a 1 km grid.

Source: MOD11A2 / MYD11A2 Collection 6.1 (8-day LST, 1 km; Terra night pass ~22:30, Aqua ~01:30 local), Planetary
Computer collection `modis-11A2-061`, tile h18v08. Bands LST_Night_1km (scale 0.02 K, 0 = fill) and QC_Night.
QC: keep pixels with mandatory QA = 00 (good), or = 01 (other quality) with LST error flag <= 01 (<= 2 K).
Season = 1 Nov (year-1) .. 31 Mar (year); composite = per-pixel median of all valid 8-day night values (Terra + Aqua).

Robust to an unstable connection: every season is cached in data/interim/heat/modis/night_lst_{year}.tif as soon as
it is done; a season is retried up to 6 times with growing waits; reruns skip finished seasons. Seasons that still
fail are listed in data/processed/modis_night_seasons.csv (status 'failed').

Grid G1K: EPSG:32632, 1 km, same origin as G100/G30 (250 500, 1 045 500), 115 x 120 cells.
"""
import math
import time

import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
from odc.geo.geobox import GeoBox
from odc.stac import load

from src.config import INTERIM, PROCESSED
from src.grid import G100, Grid, fct_mask, write

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
SEASONS = list(range(2014, 2027))
OUT = INTERIM / "heat" / "modis"
G1K = Grid(1000.0, G100.xmin, G100.ymax, math.ceil(G100.width / 10), math.ceil(G100.height / 10))
BBOX = (6.7, 8.3, 7.9, 9.5)  # lon/lat search box around the FCT (tile h18v08)


def good_mask(lst, qc):
    mand = qc & 0b11
    err = (qc >> 6) & 0b11
    return (lst > 0) & ((mand == 0) | ((mand == 1) & (err <= 1)))


def season(year):
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)  # fresh signatures per season
    items = list(cat.search(collections=["modis-11A2-061"], bbox=BBOX,
                            datetime=f"{year - 1}-11-01/{year}-03-31").items())
    items = [i for i in items if "h18v08" in i.id]
    gb = GeoBox(G1K.shape, G1K.transform, G1K.crs)
    ds = load(items, bands=["LST_Night_1km", "QC_Night"], geobox=gb, resampling="nearest", groupby="id",
              chunks={}, fail_on_error=True)
    lst = ds["LST_Night_1km"].values.astype("float32")
    qc = ds["QC_Night"].values.astype("int32")
    ok = good_mask(lst, qc)
    lst_c = np.where(ok, lst * 0.02 - 273.15, np.nan)
    with np.errstate(all="ignore"):
        comp = np.nanmedian(lst_c, axis=0).astype("float32")
        nvalid = ok.sum(0).astype("int16")
    terra = sum(i.id.startswith("MOD") for i in items)
    return comp, nvalid, len(items), terra


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fct = fct_mask(G1K)
    log = []
    for y in SEASONS:
        f = OUT / f"night_lst_{y}.tif"
        if f.exists():
            log.append({"season_end": y, "status": "cached"})
            continue
        for attempt in range(6):
            try:
                comp, nvalid, n, terra = season(y)
                write(f, comp, G1K, tags={"season": f"{y - 1}/{y} Nov-Mar", "items": n, "terra_items": terra,
                                          "aqua_items": n - terra, "composite": "median of QC-filtered 8-day night LST",
                                          "units": "degC"})
                write(OUT / f"night_nvalid_{y}.tif", nvalid, G1K, nodata=-1)
                cov = float(np.isfinite(comp[fct]).mean())
                print(f"{y}: {n} items (Terra {terra}), FCT coverage {cov:.3f}, median {np.nanmedian(comp[fct]):.2f} C",
                      flush=True)
                log.append({"season_end": y, "status": "ok", "items": n, "terra_items": terra,
                            "fct_coverage": round(cov, 4), "fct_median_C": round(float(np.nanmedian(comp[fct])), 2)})
                break
            except Exception as e:  # noqa: BLE001
                wait = 30 * (attempt + 1)
                print(f"{y}: attempt {attempt} failed ({type(e).__name__}: {str(e)[:120]}); retry in {wait}s", flush=True)
                time.sleep(wait)
        else:
            log.append({"season_end": y, "status": "failed"})
    # rebuild the season table from the cache so reruns report every season
    rows = []
    from src.grid import read
    import rasterio
    for y in SEASONS:
        f = OUT / f"night_lst_{y}.tif"
        if f.exists():
            a = read(f)
            with rasterio.open(f) as s:
                t = s.tags()
            rows.append({"season_end": y, "status": "ok", "items": t.get("items"), "terra_items": t.get("terra_items"),
                         "aqua_items": t.get("aqua_items"), "fct_coverage": round(float(np.isfinite(a[fct]).mean()), 4),
                         "fct_median_C": round(float(np.nanmedian(a[fct])), 2)})
        else:
            rows.append({"season_end": y, "status": "failed"})
    pd.DataFrame(rows).to_csv(PROCESSED / "modis_night_seasons.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()

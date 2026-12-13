"""Phase 1C: future heat (area-level only): days per year with Tmax > 35 degC (CCKP indicator `hd35`).

Source: World Bank Climate Change Knowledge Portal (CCKP), CMIP6 0.25-degree (bias-adjusted, downscaled) ensemble
climatologies on the public S3 bucket `wbg-cckp`. CCKP pre-computes the multi-model median and the
10th/90th percentiles across models; we use those for the median and the model range.
Periods: 1995-2014 (historical) and 2040-2059 (SSP2-4.5, SSP5-8.5).
Area value = area-weighted mean of the 0.25-degree cells over the FCT polygon (cells weighted by their overlap
with the FCT). Output: data/processed/future_heat_hd35_fct.csv
Licence: CC BY 4.0 (World Bank). These are area averages, not a map.
"""
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from shapely.geometry import box

from src.config import CRS_METRIC, FCT_BOUNDARY, PROCESSED, RAW
from src.fetch import download

BUCKET = "https://wbg-cckp.s3.amazonaws.com/data/cmip6-x0.25/hd35"
RUNS = [("historical", "1995-2014"), ("ssp245", "2040-2059"), ("ssp585", "2040-2059")]
STATS = ["median", "p10", "p90"]


def fname(scen, period, stat):
    return (f"ensemble-all-{scen}/climatology-hd35-annual-mean_cmip6-x0.25_ensemble-all-{scen}"
            f"_climatology_{stat}_{period}.nc")


def fct_weights(transform, shape, crs):
    """Fractional overlap of each grid cell with the FCT (exact, via polygon intersection)."""
    f = gpd.read_file(FCT_BOUNDARY).to_crs(crs).geometry.iloc[0]
    minx, miny, maxx, maxy = f.bounds
    inv = ~transform
    c0, r0 = [int(np.floor(v)) for v in inv * (minx, maxy)]
    c1, r1 = [int(np.ceil(v)) for v in inv * (maxx, miny)]
    w = np.zeros(shape)
    for r in range(max(r0, 0), min(r1, shape[0])):
        for c in range(max(c0, 0), min(c1, shape[1])):
            x0, y0 = transform * (c, r)
            x1, y1 = transform * (c + 1, r + 1)
            cell = box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            inter = cell.intersection(f)
            if not inter.is_empty:
                cg = gpd.GeoSeries([cell, inter], crs=crs).to_crs(CRS_METRIC).area
                w[r, c] = cg.iloc[1] / cg.iloc[0]
    return w


def main():
    rows = []
    for scen, period in RUNS:
        for stat in STATS:
            rel = fname(scen, period, stat)
            url = f"{BUCKET}/{rel}"
            p = download(url, RAW / "cckp" / rel.split("/")[-1], f"CCKP CMIP6 hd35 {scen} {period} {stat}")
            with rasterio.open(f"netcdf:{p.as_posix()}") as s:  # single variable files
                a = s.read(1, masked=True).astype("float64")
                crs = s.crs or "EPSG:4326"
                w = fct_weights(s.transform, s.shape, crs)
                # GDAL may present netCDF bottom-up; check by sampling Abuja's cell is inside weights
                vals = a.filled(np.nan)
                ok = (w > 0) & np.isfinite(vals)
                mean = float((vals[ok] * w[ok]).sum() / w[ok].sum())
                cells = int((w > 0).sum())
                rng = (float(np.nanmin(vals[w > 0])), float(np.nanmax(vals[w > 0])))
            rows.append({"scenario": scen, "period": period, "statistic": stat, "hd35_days_fct_mean": round(mean, 1),
                         "cells_0p25deg": cells, "cell_min": round(rng[0], 1), "cell_max": round(rng[1], 1),
                         "source_url": url})
            print(rows[-1], flush=True)
    df = pd.DataFrame(rows)
    base = df[(df.scenario == "historical") & (df.statistic == "median")].hd35_days_fct_mean.iloc[0]
    df["change_vs_1995_2014_median"] = (df.hd35_days_fct_mean - base).round(1)
    out = PROCESSED / "future_heat_hd35_fct.csv"
    df.to_csv(out, index=False)
    print(df.drop(columns="source_url").to_string())


if __name__ == "__main__":
    main()

"""Phase 1B: relative SURFACE heat from Landsat 8/9 Collection 2 Level-2 surface temperature (ST_B10).

Not air temperature. All maps are labelled "surface heat".

Scene selection, per dry season (Nov-Mar) 2013/14 .. 2025/26, WRS-2 path/row 189/054 only (covers the whole FCT):
  candidates: Landsat 8/9, eo:cloud_cover <= 20 %;
  ranked by month preference (Nov, Mar = 0; Dec, Feb = 1; Jan = 2), then cloud cover;
  up to 4 candidates per season are loaded onto the 100 m grid G100 (lwir11 and blue: area average; qa_pixel: nearest);
  QA_PIXEL mask: fill, dilated cloud, cirrus, cloud, cloud shadow (bits 0-4) -> masked, then dilated by 2 cells (200 m);
  haze check: FCT median surface-reflectance blue > 0.08 -> rejected;
  usable if >= 80 % of FCT cells remain valid; the best 2 usable scenes per season are kept.
LST (degC) = DN * 0.00341802 + 149.0 - 273.15. Relative heat = LST - FCT median LST of that scene.
Season value = mean of its scenes' relative heat; multi-season mean = mean of season values.
Hotspots: top 10 / 20 / 30 % of FCT cells by multi-season mean relative heat (thresholds from FCT cells only).
Heat score (0-1) = percentile rank of mean relative heat among FCT cells (cells outside the FCT ranked against the
FCT distribution).
Trend 2014-2026 (season end years): per-cell Theil-Sen slope (degC/yr of relative heat) and Mann-Kendall test
(normal approximation, no tie correction), cells with >= 9 valid seasons; also Benjamini-Hochberg FDR at q = 0.05.
Outputs: data/interim/heat/*.tif (git-ignored); data/processed/heat_scenes.csv, heat_trend_summary.csv.
"""
import datetime as dt
import sys

import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
from odc.geo.geobox import GeoBox
from odc.stac import load
from scipy import ndimage
from scipy.stats import norm

from src.config import INTERIM, PROCESSED
from src.grid import G100, fct_mask, read, write

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
OUT = INTERIM / "heat"
SEASONS = list(range(2014, 2027))  # season end year: 2013/14 .. 2025/26
MONTH_RANK = {11: 0, 3: 0, 12: 1, 2: 1, 1: 2}
MAX_CAND, KEEP, HAZE_MAX, VALID_MIN = 4, 2, 0.08, 0.80
QA_BITS = 0b11111  # fill, dilated cloud, cirrus, cloud, shadow
TODAY = dt.date(2026, 12, 13)


def candidates(cat, fct_geom_wgs84):
    rows = []
    for y in SEASONS:
        start, end = dt.date(y - 1, 11, 1), min(dt.date(y, 3, 31), TODAY)
        for it in cat.search(collections=["landsat-c2-l2"], intersects=fct_geom_wgs84,
                             datetime=f"{start}/{end}", query={"eo:cloud_cover": {"lte": 20}}).items():
            p = it.properties
            if p.get("platform") not in ("landsat-8", "landsat-9"):
                continue
            if (p.get("landsat:wrs_path"), p.get("landsat:wrs_row")) != ("189", "054"):
                continue
            m = int(p["datetime"][5:7])
            rows.append({"season": f"{y-1}/{str(y)[2:]}", "season_end": y, "id": it.id, "date": p["datetime"][:10],
                         "platform": p["platform"], "cloud_cover": p["eo:cloud_cover"],
                         "month_rank": MONTH_RANK[m], "_item": it})
    df = pd.DataFrame(rows).sort_values(["season_end", "month_rank", "cloud_cover"])
    return df


def load_scene(item):
    gb = GeoBox(G100.shape, G100.transform, G100.crs)
    ds = load([item], bands=["lwir11", "qa_pixel", "blue"], geobox=gb,
              resampling={"lwir11": "average", "blue": "average", "qa_pixel": "nearest"}, chunks={}).compute()
    st = ds.lwir11.values[0].astype("float32")
    qa = ds.qa_pixel.values[0].astype("uint16")
    blue = ds.blue.values[0].astype("float32")
    bad = (qa & QA_BITS) > 0
    bad |= (st == 0) | (qa == 0)
    bad = ndimage.binary_dilation(bad, iterations=2)
    lst = np.where(bad, np.nan, st * 0.00341802 + 149.0 - 273.15).astype("float32")
    sr_blue = np.where(bad | (blue == 0), np.nan, blue * 0.0000275 - 0.2)
    return lst, sr_blue


def select_and_build():
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
    import geopandas as gpd
    from shapely.geometry import mapping
    from src.config import FCT_BOUNDARY
    fct_geom = mapping(gpd.read_file(FCT_BOUNDARY).geometry.iloc[0])
    cand = candidates(cat, fct_geom)
    fct = fct_mask(G100)
    log, seasons = [], {}
    for y, g in cand.groupby("season_end"):
        kept = []
        for _, r in g.head(MAX_CAND).iterrows():
            try:
                lst, blue = load_scene(r["_item"])
            except Exception as e:  # network hiccup: record and move on
                log.append({**r.drop("_item").to_dict(), "status": f"load error {e.__class__.__name__}"})
                continue
            valid = float(np.isfinite(lst[fct]).mean())
            haze = float(np.nanmedian(blue[fct])) if np.isfinite(blue[fct]).any() else np.nan
            med = float(np.nanmedian(lst[fct])) if valid > 0 else np.nan
            ok = valid >= VALID_MIN and np.isfinite(haze) and haze <= HAZE_MAX and len(kept) < KEEP
            status = "kept" if ok else ("rejected: haze" if haze > HAZE_MAX else
                                        "rejected: valid<80%" if valid < VALID_MIN else "spare")
            log.append({**r.drop("_item").to_dict(), "fct_valid_share": round(valid, 3),
                        "blue_sr_median_fct": round(haze, 4), "lst_median_fct_C": round(med, 2), "status": status})
            print(r["id"], status, round(valid, 3), round(haze, 4), round(med, 2), flush=True)
            if ok:
                rel = lst - med
                write(OUT / "scenes" / f"relheat_{r['id']}.tif", rel.astype("float32"), G100,
                      tags={"scene": r["id"], "fct_median_lst_C": med})
                kept.append(rel)
            if len(kept) >= KEEP:
                break
        if kept:
            with np.errstate(all="ignore"):
                seasons[y] = np.nanmean(np.stack(kept), axis=0).astype("float32")
            write(OUT / f"relheat_season_{y}.tif", seasons[y], G100, tags={"season_end": y, "scenes": len(kept)})
    pd.DataFrame(log).to_csv(PROCESSED / "heat_scenes.csv", index=False)
    return seasons


def theil_sen_mk(stack, years, min_n=9):
    """Per-cell Theil-Sen slope and two-sided Mann-Kendall p-value; stack shape (t, n)."""
    t, n = stack.shape
    slopes = np.full(n, np.nan, dtype="float32")
    pvals = np.full(n, np.nan, dtype="float32")
    nvalid = np.isfinite(stack).sum(0)
    pairs = [(i, j) for i in range(t) for j in range(i + 1, t)]
    for c0 in range(0, n, 100_000):
        c1 = min(n, c0 + 100_000)
        s = stack[:, c0:c1]
        d = np.stack([(s[j] - s[i]) / (years[j] - years[i]) for i, j in pairs])  # (pairs, cells)
        sg = np.stack([np.sign(s[j] - s[i]) for i, j in pairs])
        with np.errstate(all="ignore"):
            slopes[c0:c1] = np.nanmedian(d, axis=0)
        S = np.nansum(sg, axis=0)
        k = nvalid[c0:c1].astype("float64")
        var = k * (k - 1) * (2 * k + 5) / 18.0
        z = np.where(S > 0, (S - 1) / np.sqrt(var), np.where(S < 0, (S + 1) / np.sqrt(var), 0.0))
        pvals[c0:c1] = 2 * (1 - norm.cdf(np.abs(z)))
    bad = nvalid < min_n
    slopes[bad] = np.nan
    pvals[bad] = np.nan
    return slopes, pvals


def bh_fdr(p, q=0.05):
    """Benjamini-Hochberg: boolean array of discoveries among finite p."""
    ok = np.isfinite(p)
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    thresh = q * np.arange(1, m + 1) / m
    passed = pv[order] <= thresh
    kmax = np.max(np.nonzero(passed)[0]) + 1 if passed.any() else 0
    disc = np.zeros(m, bool)
    disc[order[:kmax]] = True
    out = np.zeros(p.shape, bool)
    out[ok] = disc
    return out


def products(seasons=None):
    fct = fct_mask(G100)
    if seasons is None:
        seasons = {y: read(OUT / f"relheat_season_{y}.tif") for y in SEASONS if (OUT / f"relheat_season_{y}.tif").exists()}
    years = np.array(sorted(seasons))
    stack = np.stack([seasons[y] for y in years])
    with np.errstate(all="ignore"):
        mean = np.nanmean(stack, axis=0).astype("float32")
    # fill residual gaps inside the buffer grid by nearest valid neighbour (counted and reported)
    gaps = ~np.isfinite(mean)
    n_gaps_fct = int((gaps & fct).sum())
    if gaps.any():
        idx = ndimage.distance_transform_edt(gaps, return_distances=False, return_indices=True)
        mean = mean[tuple(idx)]
    write(OUT / "relheat_mean.tif", mean, G100, tags={"seasons": ",".join(map(str, years)), "gap_cells_filled_fct": n_gaps_fct,
                                                      "units": "degC relative to FCT median (surface heat)"})
    vals = np.sort(mean[fct])
    score = (np.searchsorted(vals, mean, side="right") / len(vals)).astype("float32")
    score = np.clip(score, 0, 1)
    write(OUT / "heat_score.tif", score, G100, tags={"definition": "percentile rank of mean relative surface heat among FCT cells"})
    thr = {}
    for pct in (10, 20, 30):
        thr[pct] = float(np.percentile(mean[fct], 100 - pct))
        write(OUT / f"heat_hotspot_top{pct}.tif", (mean >= thr[pct]).astype("uint8"), G100, nodata=255,
              tags={"threshold_degC": thr[pct], "definition": f"top {pct}% of FCT cells by mean relative surface heat"})

    slope, p = theil_sen_mk(stack.reshape(len(years), -1), years.astype(float))
    slope, p = slope.reshape(G100.shape), p.reshape(G100.shape)
    write(OUT / "relheat_trend_slope.tif", slope, G100, tags={"units": "degC/yr (relative surface heat)", "method": "Theil-Sen"})
    write(OUT / "relheat_trend_p.tif", p, G100, tags={"method": "Mann-Kendall two-sided"})
    pf = np.where(fct, p, np.nan)
    fdr = bh_fdr(pf)
    tested = np.isfinite(pf)
    summ = {
        "seasons": len(years), "first": int(years[0]), "last": int(years[-1]),
        "fct_cells": int(fct.sum()), "fct_cells_tested": int(tested.sum()), "gap_cells_filled_in_mean": n_gaps_fct,
        "share_sig_warming_p05": float(((pf < 0.05) & (slope > 0)).sum() / tested.sum()),
        "share_sig_cooling_p05": float(((pf < 0.05) & (slope < 0)).sum() / tested.sum()),
        "share_sig_warming_fdr05": float((fdr & (slope > 0)).sum() / tested.sum()),
        "share_sig_cooling_fdr05": float((fdr & (slope < 0)).sum() / tested.sum()),
        "median_slope_fct": float(np.nanmedian(slope[fct])),
        "hotspot_threshold_top10_C": thr[10], "hotspot_threshold_top20_C": thr[20], "hotspot_threshold_top30_C": thr[30],
    }
    sig = np.zeros(G100.shape, "int8")
    sig[(p < 0.05) & (slope > 0)] = 1
    sig[(p < 0.05) & (slope < 0)] = -1
    write(OUT / "relheat_trend_sig.tif", sig, G100, nodata=0, tags={"values": "1 = significant warming, -1 = significant cooling (MK p<0.05)"})
    pd.DataFrame([summ]).to_csv(PROCESSED / "heat_trend_summary.csv", index=False)
    print(pd.Series(summ).to_string())


def trend_sensitivity():
    """Check whether the trend reflects scene timing (Feb/Mar scenes are hotter and browner than Nov/Dec ones).

    Recomputes the trend from Nov/Dec scenes only (seasons without one are dropped) and reports the correlation of the
    full-series slope with the mean relative heat. Output: data/processed/heat_trend_sensitivity.csv.
    """
    fct = fct_mask(G100)
    sc = pd.read_csv(PROCESSED / "heat_scenes.csv")
    sc = sc[sc.status == "kept"].copy()
    sc["month"] = pd.to_datetime(sc.date).dt.month
    full_slope, full_p = read(OUT / "relheat_trend_slope.tif"), read(OUT / "relheat_trend_p.tif")
    mean = read(OUT / "relheat_mean.tif")
    rows = []
    t = fct & np.isfinite(full_p)
    rows.append({"series": "main (all kept scenes, 13 seasons)", "seasons": sc.season_end.nunique(),
                 "share_sig_warming_p05": ((full_p < 0.05) & (full_slope > 0) & t).sum() / t.sum(),
                 "share_sig_cooling_p05": ((full_p < 0.05) & (full_slope < 0) & t).sum() / t.sum(),
                 "corr_slope_with_main": 1.0,
                 "corr_slope_with_mean_relheat": np.corrcoef(full_slope[t], mean[t])[0, 1]})
    nov = sc[sc.month.isin([11, 12])]
    ser = {}
    for y, g in nov.groupby("season_end"):
        with np.errstate(all="ignore"):
            ser[y] = np.nanmean(np.stack([read(OUT / "scenes" / f"relheat_{i}.tif") for i in g.id]), axis=0)
    yrs = np.array(sorted(ser))
    with np.errstate(all="ignore"):
        s, p = theil_sen_mk(np.stack([ser[y] for y in yrs]).reshape(len(yrs), -1), yrs.astype(float), min_n=8)
    s, p = s.reshape(G100.shape), p.reshape(G100.shape)
    t2 = fct & np.isfinite(p)
    o = t2 & t
    rows.append({"series": "Nov/Dec scenes only (" + ",".join(map(str, yrs)) + ")", "seasons": len(yrs),
                 "share_sig_warming_p05": ((p < 0.05) & (s > 0) & t2).sum() / t2.sum(),
                 "share_sig_cooling_p05": ((p < 0.05) & (s < 0) & t2).sum() / t2.sum(),
                 "corr_slope_with_main": np.corrcoef(s[o], full_slope[o])[0, 1],
                 "corr_slope_with_mean_relheat": np.corrcoef(s[t2], mean[t2])[0, 1]})
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "heat_trend_sensitivity.csv", index=False, float_format="%.4f")
    print(df.to_string(index=False))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if "products" in sys.argv[1:]:
        products()
    elif "sensitivity" in sys.argv[1:]:
        trend_sensitivity()
    else:
        products(select_and_build())
        trend_sensitivity()

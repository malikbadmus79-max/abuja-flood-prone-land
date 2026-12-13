"""Phase 1b B: heat where people live. Urban day heat (Landsat), night heat (MODIS), heat score v2.

Masks (G100 unless stated)
- settled = GHS-BUILT-S 2020 >= 1,000 m2 in the 100 m cell (>= 10 % built). One static mask for 2014-2026 (GHSL is
  the growth backbone; Phase 2 will treat change). GRID3 settlement extents are not used for the mask: they include
  hamlets with little built surface; their overlap with the GHSL mask is reported.
- rural vegetated (for urban-rural contrasts) = GHS-BUILT-S < 100 m2 (< 1 % built) AND ESA WorldCover 2021 class
  tree cover / shrubland / grassland (10/20/30; 100 m mode) AND within 5 km of a settled cell; inside the FCT.

B1 Urban day heat: per kept Landsat scene, urban relative heat = LST - median LST of settled FCT cells; season = mean
   of its scenes; multi-season mean. Urban heat hotspots = top 10/20/30 % of settled FCT cells.
   Urban-rural day contrast = median LST(settled) - median LST(rural vegetated), per season; mean and range reported.
B2 Night heat (MODIS 1 km, s22): per season, night relative heat = night LST - FCT median; multi-season mean.
   Night urban heat island at 1 km: median night LST of 1 km cells with >= 10 % built minus median of rural vegetated
   1 km cells (< 1 % built, >= 50 % WorldCover vegetated, within 5 km of an urban 1 km cell), per season.
B3 Heat score v2 (0-1): settled cells = mean of the percentile ranks (among settled FCT cells) of night relative heat
   (1 km, bilinear to 100 m) and day urban relative heat. Non-settled cells = Phase 1 day heat score (percentile rank
   of day relative heat among all FCT cells), flagged. Flag raster: 1 = settled, day + night; 2 = non-settled, day
   only; 3 = settled, day only (night missing). Heat hotspots v2 = top 10/20/30 % of settled FCT cells by heat score v2.
"""
import time

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from scipy import ndimage

from src.config import INTERIM, PROCESSED
from src.grid import G100, aggregate_share, council_raster, fct_mask, read, to_grid, write
from src.s22_modis_night import G1K, SEASONS

HT = INTERIM / "heat"
OUT = HT / "v2"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
BUILT_MIN, RURAL_MAX = 1000.0, 100.0  # m2 per 100 m cell
VEG = (10, 20, 30)
NEAR_M = 5000
PCTS = (10, 20, 30)


def worldcover_g100():
    f = HT / "worldcover_2021_g100.tif"
    if f.exists():
        return read(f)
    from odc.geo.geobox import GeoBox
    from odc.stac import load
    for attempt in range(6):
        try:
            cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
            ll = gpd.GeoSeries.from_xy([G100.bounds[0], G100.bounds[2]], [G100.bounds[1], G100.bounds[3]],
                                       crs=G100.crs).to_crs(4326)
            items = [i for i in cat.search(collections=["esa-worldcover"], bbox=(ll.x.min(), ll.y.min(), ll.x.max(), ll.y.max())).items()
                     if "2021" in i.id]
            ds = load(items, bands=["map"], geobox=GeoBox(G100.shape, G100.transform, G100.crs), resampling="mode", chunks={})
            wc = ds["map"].max("time").values.astype("uint8")
            write(f, wc, G100, nodata=0, tags={"source": "ESA WorldCover 2021 v200 via Planetary Computer, mode to 100 m",
                                               "items": ",".join(i.id for i in items)})
            return wc
        except Exception as e:  # noqa: BLE001
            print("worldcover retry", attempt, e, flush=True)
            time.sleep(30 * (attempt + 1))
    raise RuntimeError("WorldCover download failed")


def masks():
    fct = fct_mask(G100)
    built = np.nan_to_num(to_grid(INTERIM / "ghsl" / "ghs_built_s_E2020_fct.tif", G100, Resampling.average))
    settled = built >= BUILT_MIN
    wc = worldcover_g100()
    near = ndimage.distance_transform_edt(~settled) * G100.res <= NEAR_M
    rural = (built < RURAL_MAX) & np.isin(wc, VEG) & near & fct
    rural_trees = (built < RURAL_MAX) & (wc == 10) & near & fct
    return fct, built, settled, wc, rural, rural_trees


def grid3_overlap(settled, fct):
    s = gpd.read_file(INTERIM / "services" / "settlement_extents_grid3_v4_1_fct.gpkg").to_crs(G100.crs)
    g3 = geometry_mask(s.geometry, out_shape=G100.shape, transform=G100.transform, invert=True)
    return {"settled_cells_in_grid3_extents": round(float((settled & g3 & fct).sum() / (settled & fct).sum()), 4),
            "grid3_extent_cells_settled": round(float((settled & g3 & fct).sum() / (g3 & fct).sum()), 4),
            "grid3_extent_share_of_fct": round(float((g3 & fct).sum() / fct.sum()), 4)}


def urban_day(fct, settled, rural, rural_trees):
    sc = pd.read_csv(PROCESSED / "heat_scenes.csv")
    sc = sc[sc.status == "kept"]
    s_fct = settled & fct
    seasons, rows = {}, []
    for y, g in sc.groupby("season_end"):
        arrs, con, con_t = [], [], []
        for i in g.id:
            r = read(HT / "scenes" / f"relheat_{i}.tif")  # LST - FCT median of the scene
            arrs.append(r - np.nanmedian(r[s_fct]))
            con.append(np.nanmedian(r[s_fct]) - np.nanmedian(r[rural]))
            con_t.append(np.nanmedian(r[s_fct]) - np.nanmedian(r[rural_trees]))
        with np.errstate(all="ignore"):
            seasons[y] = np.nanmean(np.stack(arrs), axis=0).astype("float32")
        rows.append({"season_end": y, "day_contrast_settled_minus_rural_veg_C": round(float(np.mean(con)), 3),
                     "day_contrast_settled_minus_rural_trees_C": round(float(np.mean(con_t)), 3)})
    with np.errstate(all="ignore"):
        mean = np.nanmean(np.stack(list(seasons.values())), axis=0).astype("float32")
    gaps = ~np.isfinite(mean)
    if gaps.any():
        idx = ndimage.distance_transform_edt(gaps, return_distances=False, return_indices=True)
        mean = mean[tuple(idx)]
    write(OUT / "urban_day_relheat_mean.tif", mean, G100,
          tags={"definition": "Landsat LST minus median LST of settled FCT cells, mean of dry seasons 2014-2026",
                "settled": "GHS-BUILT-S 2020 >= 1000 m2 per 100 m cell"})
    thr = {}
    for p in PCTS:
        thr[p] = float(np.percentile(mean[s_fct], 100 - p))
        h = ((mean >= thr[p]) & settled).astype("uint8")
        write(OUT / f"urban_heat_hotspot_top{p}.tif", h, G100, nodata=255,
              tags={"definition": f"top {p} % of settled FCT cells by urban day relative heat", "threshold_C": thr[p]})
    return mean, pd.DataFrame(rows), thr


def night(fct, built, wc):
    files = {y: HT / "modis" / f"night_lst_{y}.tif" for y in SEASONS}
    have = {y: f for y, f in files.items() if f.exists()}
    if len(have) < 9:
        return None, None, sorted(set(SEASONS) - set(have))
    fct1k = fct_mask(G1K)
    # 1 km built fraction and vegetated share (100 m -> 1 km area average)
    bfrac = aggregate_share(np.clip(built / 10000.0, 0, 1), G100, G1K)
    veg = aggregate_share(np.isin(wc, VEG).astype("float32"), G100, G1K)
    urban1k = (bfrac >= 0.10) & fct1k
    near1k = ndimage.distance_transform_edt(~urban1k) * G1K.res <= NEAR_M
    rural1k = (bfrac < 0.01) & (veg >= 0.5) & near1k & fct1k
    rel, rows = [], []
    for y, f in sorted(have.items()):
        lst = read(f)
        rel.append(lst - np.nanmedian(lst[fct1k]))
        rows.append({"season_end": y, "night_uhi_C": round(float(np.nanmedian(lst[urban1k]) - np.nanmedian(lst[rural1k])), 3),
                     "night_fct_median_C": round(float(np.nanmedian(lst[fct1k])), 2),
                     "urban_1km_cells": int(urban1k.sum()), "rural_veg_1km_cells": int(rural1k.sum())})
    sens = []
    for t in (0.10, 0.20, 0.30, 0.40):  # sensitivity of the night UHI to the urban (built fraction) threshold
        u = (bfrac >= t) & fct1k
        rr = (bfrac < 0.01) & (veg >= 0.5) & (ndimage.distance_transform_edt(~u) * G1K.res <= NEAR_M) & fct1k
        d = [float(np.nanmedian(read(f)[u]) - np.nanmedian(read(f)[rr])) for f in have.values()]
        sens.append({"urban_built_fraction_min": t, "urban_1km_cells": int(u.sum()), "rural_veg_1km_cells": int(rr.sum()),
                     "night_uhi_mean_C": round(np.mean(d), 3), "night_uhi_min_C": round(min(d), 3),
                     "night_uhi_max_C": round(max(d), 3)})
    pd.DataFrame(sens).to_csv(PROCESSED / "night_uhi_sensitivity.csv", index=False)
    with np.errstate(all="ignore"):
        rel_mean = np.nanmean(np.stack(rel), axis=0).astype("float32")
        lst_mean = np.nanmean(np.stack([read(f) for f in have.values()]), axis=0).astype("float32")
    write(OUT / "night_relheat_mean_1km.tif", rel_mean, G1K, tags={"definition": "MODIS night LST minus FCT median, mean of seasons"})
    write(OUT / "night_lst_mean_1km.tif", lst_mean, G1K, tags={"units": "degC", "seasons": ",".join(map(str, have))})
    write(OUT / "urban_1km.tif", urban1k.astype("uint8"), G1K, nodata=255)
    write(OUT / "rural_veg_1km.tif", rural1k.astype("uint8"), G1K, nodata=255)
    rel100 = to_grid(OUT / "night_relheat_mean_1km.tif", G100, Resampling.bilinear)
    gaps = ~np.isfinite(rel100)
    if gaps.any():
        idx = ndimage.distance_transform_edt(gaps, return_distances=False, return_indices=True)
        rel100 = rel100[tuple(idx)]
    write(OUT / "night_relheat_mean_g100.tif", rel100.astype("float32"), G100,
          tags={"definition": "night relative heat, 1 km bilinear to 100 m"})
    return rel100, pd.DataFrame(rows), sorted(set(SEASONS) - set(have))


def pct_rank(values, ref):
    s = np.sort(ref[np.isfinite(ref)])
    return (np.searchsorted(s, values, side="right") / len(s)).astype("float32")


def heat_score(fct, settled, day_urban, night100):
    s_fct = settled & fct
    day_all = read(HT / "heat_score.tif")  # Phase 1: percentile rank of day relative heat among FCT cells
    r_day = pct_rank(day_urban, day_urban[s_fct])
    if night100 is not None:
        r_night = pct_rank(night100, night100[s_fct])
        settled_score = (r_day + r_night) / 2
        flag_settled = 1
    else:
        settled_score, flag_settled = r_day, 3
    score = np.where(settled, settled_score, day_all).astype("float32")
    score = np.clip(score, 0, 1)
    flag = np.where(settled, flag_settled, 2).astype("uint8")
    write(OUT / "heat_score_v2.tif", score, G100, tags={
        "definition": "settled: mean percentile rank (among settled FCT cells) of night relative heat and day urban "
                      "relative heat; non-settled: Phase 1 day heat score", "range": "0-1"})
    write(OUT / "heat_score_v2_flag.tif", flag, G100, nodata=0,
          tags={"1": "settled, day+night", "2": "non-settled, day only", "3": "settled, day only (night missing)"})
    thr = {}
    for p in PCTS:
        thr[p] = float(np.percentile(score[s_fct], 100 - p))
        write(OUT / f"heat_hotspot_v2_top{p}.tif", ((score >= thr[p]) & settled).astype("uint8"), G100, nodata=255,
              tags={"definition": f"top {p} % of settled FCT cells by heat score v2"})
    return score


def council_table(fct, settled):
    cr, ids = council_raster(G100)
    units = [("FCT", fct)] + [(n.replace("Municipal Area Council", "AMAC"), (cr == i) & fct) for i, n in ids.items()]
    uh = {p: read(OUT / f"urban_heat_hotspot_top{p}.tif") == 1 for p in PCTS}
    hv = {p: read(OUT / f"heat_hotspot_v2_top{p}.tif") == 1 for p in PCTS}
    night = OUT / "night_relheat_mean_g100.tif"
    n100 = read(night) if night.exists() else None
    dmean = read(OUT / "urban_day_relheat_mean.tif")
    flood = read(INTERIM / "flood" / "flood_score_v2_central_g100.tif") >= 0.5  # as in the combined map
    rows = []
    for name, m in units:
        s = settled & m
        r = {"unit": name, "settled_km2": round(s.sum() * 0.01, 1), "settled_share_of_unit": round(float(s.sum() / m.sum()), 4),
             "median_urban_day_relheat_C": round(float(np.median(dmean[s])), 2)}
        if n100 is not None:
            r["median_night_relheat_C_settled"] = round(float(np.median(n100[s])), 2)
        for p in PCTS:
            r[f"urban_day_hotspot_top{p}_share_of_settled"] = round(float((uh[p] & s).sum() / s.sum()), 4)
        for p in PCTS:
            r[f"heat_v2_hotspot_top{p}_share_of_settled"] = round(float((hv[p] & s).sum() / s.sum()), 4)
        r["flood_v2_central_share_of_settled"] = round(float((flood & s).sum() / s.sum()), 4)
        r["flood_v2_and_heat_v2_top20_share_of_settled"] = round(float((flood & hv[20] & s).sum() / s.sum()), 4)
        rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "phase1b_heat_shares.csv", index=False)
    return df


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fct, built, settled, wc, rural, rural_trees = masks()
    write(OUT / "settled_g100.tif", settled.astype("uint8"), G100, nodata=255,
          tags={"definition": "GHS-BUILT-S 2020 >= 1000 m2 per 100 m cell"})
    write(OUT / "rural_veg_g100.tif", rural.astype("uint8"), G100, nodata=255)
    day_urban, day_tab, thr_day = urban_day(fct, settled, rural, rural_trees)
    night100, night_tab, missing = night(fct, built, wc)
    heat_score(fct, settled, day_urban, night100)
    summ = {"settled_cells_fct": int((settled & fct).sum()), "settled_share_fct": round(float((settled & fct).sum() / fct.sum()), 4),
            "rural_veg_cells_fct": int(rural.sum()), "rural_trees_cells_fct": int(rural_trees.sum()),
            **{f"urban_hotspot_top{p}_threshold_C": round(thr_day[p], 3) for p in PCTS},
            "day_contrast_mean_C": round(float(day_tab.day_contrast_settled_minus_rural_veg_C.mean()), 3),
            "day_contrast_min_C": float(day_tab.day_contrast_settled_minus_rural_veg_C.min()),
            "day_contrast_max_C": float(day_tab.day_contrast_settled_minus_rural_veg_C.max()),
            "day_contrast_trees_mean_C": round(float(day_tab.day_contrast_settled_minus_rural_trees_C.mean()), 3),
            "night_seasons_missing": ",".join(map(str, missing)) if missing else "",
            **grid3_overlap(settled, fct)}
    tab = day_tab
    if night_tab is not None:
        tab = day_tab.merge(night_tab, on="season_end", how="left")
        summ.update({"night_uhi_mean_C": round(float(night_tab.night_uhi_C.mean()), 3),
                     "night_uhi_min_C": float(night_tab.night_uhi_C.min()), "night_uhi_max_C": float(night_tab.night_uhi_C.max()),
                     "night_seasons": len(night_tab), "urban_1km_cells": int(night_tab.urban_1km_cells.iloc[0]),
                     "rural_veg_1km_cells": int(night_tab.rural_veg_1km_cells.iloc[0])})
    else:
        summ["night_status"] = "PENDING: MODIS night LST incomplete"
    tab.to_csv(PROCESSED / "heat_v2_contrasts_by_season.csv", index=False)
    pd.Series(summ).to_csv(PROCESSED / "heat_v2_summary.csv", header=["value"])
    print(pd.Series(summ).to_string())
    print(council_table(fct, settled).to_string(index=False))


if __name__ == "__main__":
    main()

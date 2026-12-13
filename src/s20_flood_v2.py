"""Phase 1b A: flood layer v2 = fluvial HAND on a bare-earth DEM (FABDEM) + a pluvial (rainfall/drainage) proxy.

1. FABDEM V1-2 -> G30 (bilinear) -> pysheds conditioning and D8 routing (as s11) -> streams >= 1 km2 (same threshold as
   Phase 1) -> HAND. Stream recall against OSM is re-checked (data/processed/stream_threshold_test_fabdem.csv).
2. Pluvial proxies (both from FABDEM, 30 m):
   - TWI = ln(a / tan(beta)), a = (D8 upstream cells + 1) x 30 m (specific catchment area, m2 per m of contour),
     beta = slope of the bare-earth DEM (central differences), tan(beta) floored at 0.001 to avoid infinite TWI on flats.
   - Depression (sink) depth = depression-filled DEM - pit-filled DEM. Single-cell pits are removed first because at 30 m
     they are mostly DEM noise; the share they would add is reported (sink_depth_with_pits column).
   Pluvial-prone = TWI in the top X % of FCT land cells (X = 5 low / 10 central / 20 high) OR sink depth >= 0.5 m.
3. Zones (G30), all minus permanent water (JRC GSW occurrence >= 75 %), nested low within central within high:
   fluvial_v = HAND_FABDEM <= 2 / 5 / 10 m;  pluvial_v as above;  flood_v = fluvial_v OR pluvial_v.
   Flood score v2 (G100, 0-1) = share of 30 m cells in flood_v (union at 30 m, i.e. the max of the two zone indicators
   per 30 m cell), set to 1 where the Aqueduct RP100 overlay is wet (baseline and 2050 RCP4.5/8.5, as Phase 1).
4. Comparison Copernicus DSM HAND vs FABDEM HAND: share of the FCT and of built-up cells (GHS-BUILT-S 2020 >= 10 % of
   the 100 m cell) in each zone (data/processed/flood_dem_comparison.csv); per-council shares
   (data/processed/phase1b_flood_shares.csv); the sanity places (data/processed/sanity_check_places_v2.csv).
"""
import sys

import numpy as np
import pandas as pd
from rasterio.enums import Resampling
from scipy import ndimage

from src.config import INTERIM, PROCESSED
from src.grid import G30, G100, aggregate_share, council_raster, fct_mask, read, to_grid, write
from src.s11_flood_hand import (CHOSEN_KM2, DEM_NODATA, GSW_PERMANENT, HAND_CUTS, cells_for, route_full,
                                threshold_test)
from src.s16_sanity_places import evaluate, locate_places

FL = INTERIM / "flood"
TWI_TOP = {"low": 5, "central": 10, "high": 20}  # % of FCT land cells
SINK_MIN_M = 0.5
TANB_MIN = 0.001
BUILT_MIN_M2 = 1000  # GHS-BUILT-S m2 per 100 m cell (10 %)
VARIANTS = ("low", "central", "high")


def fabdem_g30():
    dem = to_grid(INTERIM / "dem" / "fabdem_v1-2_fct.tif", G30, Resampling.bilinear)
    dem[~np.isfinite(dem)] = DEM_NODATA
    write(FL / "fabdem_g30.tif", dem, G30, nodata=DEM_NODATA, tags={"source": "FABDEM V1-2, bilinear to G30"})
    return FL / "fabdem_g30.tif"


def hand_and_pluvial(fct):
    r = route_full(fabdem_g30())
    grid, dem, fdir, acc = r["grid"], r["dem"], r["fdir"], r["acc"]
    dem_a = np.asarray(dem, dtype="float32")
    valid = dem_a != DEM_NODATA
    acc_a = np.asarray(acc, dtype="float32")
    threshold_test(acc_a, fct, thresholds=[CHOSEN_KM2], out_csv=PROCESSED / "stream_threshold_test_fabdem.csv")
    streams = acc >= cells_for(CHOSEN_KM2)
    hand = np.asarray(grid.compute_hand(fdir, dem, streams), dtype="float32")
    hand = np.where(valid & np.isfinite(hand), np.clip(hand, 0, None), np.nan).astype("float32")
    write(FL / f"hand_fabdem_{CHOSEN_KM2}km2.tif", hand, G30, tags={"stream_threshold_km2": CHOSEN_KM2, "dem": "FABDEM V1-2"})

    pit = np.asarray(r["pit"], dtype="float32")
    flooded = np.asarray(r["flooded"], dtype="float32")
    sink = np.where(valid, np.clip(flooded - pit, 0, None), np.nan).astype("float32")
    sink_with_pits = np.where(valid, np.clip(flooded - dem_a, 0, None), np.nan).astype("float32")
    write(FL / "sink_depth_fabdem_g30.tif", sink, G30, tags={"definition": "depression-filled minus pit-filled FABDEM", "units": "m"})

    z = np.where(valid, dem_a, np.nan)
    zf = np.where(valid, dem_a, np.nanmean(dem_a[valid]))
    gy, gx = np.gradient(zf, G30.res)
    tanb = np.maximum(np.hypot(gx, gy), TANB_MIN)
    twi = np.where(np.isfinite(z), np.log((acc_a + 1) * G30.res / tanb), np.nan).astype("float32")
    write(FL / "twi_fabdem_g30.tif", twi, G30, tags={"definition": "ln(((acc+1)*30) / max(tan slope, 0.001)), D8"})
    pit_extra = float(((sink_with_pits >= SINK_MIN_M) & ~(sink >= SINK_MIN_M) & fct).sum() / fct.sum())
    return hand, twi, sink, pit_extra


def zones(hand, twi, sink, water, fct):
    land = fct & ~water & np.isfinite(twi)
    thr = {v: float(np.percentile(twi[land], 100 - p)) for v, p in TWI_TOP.items()}
    out = {}
    nodata = ~np.isfinite(twi)
    for v in VARIANTS:
        flu = (hand <= HAND_CUTS[v]) & ~water
        plu = ((twi >= thr[v]) | (sink >= SINK_MIN_M)) & ~water
        comb = flu | plu
        for name, a in (("fluvial_fabdem", flu), ("pluvial", plu), ("flood_v2", comb)):
            u = a.astype("uint8")
            u[nodata] = 255
            write(FL / f"zone_{name}_{v}_g30.tif", u, G30, nodata=255,
                  tags={"variant": v, "hand_cut_m": HAND_CUTS[v], "twi_top_pct": TWI_TOP[v], "twi_threshold": thr[v],
                        "sink_min_m": SINK_MIN_M, "water_mask": f"JRC GSW occurrence >= {GSW_PERMANENT} %"})
            out[(name, v)] = a
    return out, thr


def scores(z):
    fct = fct_mask(G100)
    aq = {t: read(FL / f"aqueduct_rp100_{t}_g100.tif") for t in ("baseline", "2050rcp45", "2050rcp85")}
    filled = {}
    for v in VARIANTS:
        a = z[("flood_v2", v)].astype("float32")
        a[~np.isfinite(read(FL / "twi_fabdem_g30.tif"))] = np.nan
        share = aggregate_share(a, G30, G100)
        gaps = np.isnan(share) & fct
        if gaps.any():
            idx = ndimage.distance_transform_edt(np.isnan(share), return_distances=False, return_indices=True)
            share = np.where(gaps, share[tuple(idx)], share).astype("float32")
        filled[v] = int(gaps.sum())
        write(FL / f"flood_share_v2_{v}_g100.tif", share, G100, tags={"definition": f"share of 30 m cells in flood_v2 '{v}'"})
        for tag, w in aq.items():
            s = np.where(np.nan_to_num(w) == 1, 1.0, share).astype("float32")
            suffix = "" if tag == "baseline" else f"_{tag}"
            write(FL / f"flood_score_v2_{v}{suffix}_g100.tif", s, G100,
                  tags={"definition": f"max(fluvial FABDEM HAND OR pluvial '{v}' share, Aqueduct RP100 {tag} wet)", "range": "0-1"})
    return filled


def built_g30():
    b = to_grid(INTERIM / "ghsl" / "ghs_built_s_E2020_fct.tif", G100, Resampling.average)
    built100 = np.nan_to_num(b) >= BUILT_MIN_M2
    # map each 30 m cell centre to its 100 m parent (grids share the origin)
    rows = ((np.arange(G30.shape[0]) + 0.5) * G30.res // G100.res).astype(int)
    cols = ((np.arange(G30.shape[1]) + 0.5) * G30.res // G100.res).astype(int)
    return built100[np.ix_(np.minimum(rows, G100.shape[0] - 1), np.minimum(cols, G100.shape[1] - 1))]


def compare(z, hand_fab, water, fct, pit_extra, thr, filled):
    hand_cop = read(FL / f"hand_{CHOSEN_KM2}km2.tif")
    built = built_g30() & fct
    rows = []
    for v in VARIANTS:
        layers = {
            "fluvial HAND, Copernicus DSM (Phase 1)": (hand_cop <= HAND_CUTS[v]) & ~water,
            "fluvial HAND, FABDEM": z[("fluvial_fabdem", v)],
            "pluvial (TWI or sink)": z[("pluvial", v)],
            "flood v2 (fluvial FABDEM OR pluvial)": z[("flood_v2", v)],
        }
        for name, a in layers.items():
            rows.append({"variant": v, "layer": name, "share_of_fct": round(float((a & fct).sum() / fct.sum()), 4),
                         "share_of_builtup": round(float((a & built).sum() / built.sum()), 4)})
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "flood_dem_comparison.csv", index=False)
    meta = pd.DataFrame([
        {"item": "built-up cells (GHS-BUILT-S 2020 >= 10 %) share of FCT", "value": round(float(built.sum() / fct.sum()), 4)},
        {"item": "sink depth >= 0.5 m share of FCT", "value": None},
        {"item": "extra share if single-cell pits were counted as sinks", "value": round(pit_extra, 4)},
        *[{"item": f"TWI threshold, top {TWI_TOP[v]} % ({v})", "value": round(thr[v], 3)} for v in VARIANTS],
        *[{"item": f"100 m cells filled inside FCT ({v})", "value": filled[v]} for v in VARIANTS],
        {"item": "1 km2 HAND<=5 m agreement (both DSM and FABDEM) share of FCT",
         "value": round(float((((hand_cop <= 5) & (hand_fab <= 5)) & fct).sum() / fct.sum()), 4)},
    ])
    sink = read(FL / "sink_depth_fabdem_g30.tif")
    meta.loc[1, "value"] = round(float(((sink >= SINK_MIN_M) & fct).sum() / fct.sum()), 4)
    meta.to_csv(PROCESSED / "flood_v2_parameters.csv", index=False)
    print(df.to_string(index=False))
    print(meta.to_string(index=False))


def council_shares(z, fct):
    cr, ids = council_raster(G30)
    units = [("FCT", fct)] + [(n.replace("Municipal Area Council", "AMAC"), (cr == i) & fct) for i, n in ids.items()]
    rows = []
    for name, m in units:
        r = {"unit": name}
        for v in VARIANTS:
            for lay in ("fluvial_fabdem", "pluvial", "flood_v2"):
                r[f"{lay}_{v}_share"] = round(float((z[(lay, v)] & m).sum() / m.sum()), 4)
        rows.append(r)
    fs = {v: read(FL / f"flood_score_v2_{v}_g100.tif") for v in VARIANTS}
    f100 = fct_mask(G100)
    cr100, ids100 = council_raster(G100)
    for r in rows:
        m = f100 if r["unit"] == "FCT" else (cr100 == [i for i, n in ids100.items()
                                                      if n.replace("Municipal Area Council", "AMAC") == r["unit"]][0]) & f100
        for v in VARIANTS:
            r[f"mean_flood_score_v2_{v}"] = round(float(np.nanmean(fs[v][m])), 4)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "phase1b_flood_shares.csv", index=False)
    print(df[["unit", "fluvial_fabdem_central_share", "pluvial_central_share", "flood_v2_central_share",
              "mean_flood_score_v2_central"]].to_string(index=False))


def sanity(z, hand_fab, water):
    pts = locate_places()
    hand_cop = read(FL / f"hand_{CHOSEN_KM2}km2.tif")
    cop = ((hand_cop <= 5) & ~water).astype("uint8")
    parts = [pts.drop(columns=["x", "y", "why_listed"])]
    for prefix, zone, hand in (("dsm_fluvial", cop, hand_cop), ("fabdem_fluvial", z[("fluvial_fabdem", "central")], hand_fab),
                               ("pluvial", z[("pluvial", "central")], None), ("flood_v2", z[("flood_v2", "central")], None)):
        parts.append(evaluate(pts, zone.astype("uint8"), hand, prefix=prefix))
    df = pd.concat(parts, axis=1)
    df.to_csv(PROCESSED / "sanity_check_places_v2.csv", index=False)
    print(df[["place", "in_dsm_fluvial_zone_at_point", "in_fabdem_fluvial_zone_at_point", "in_pluvial_zone_at_point",
              "in_flood_v2_zone_at_point", "dist_to_flood_v2_zone_m", "flood_v2_share_250m", "hand_m_at_point_dsm_fluvial",
              "hand_m_at_point_fabdem_fluvial"]].to_string(index=False))


def main():
    fct = fct_mask(G30)
    water = read(FL / "gsw_occurrence_g30.tif") >= GSW_PERMANENT
    cached = [FL / f"hand_fabdem_{CHOSEN_KM2}km2.tif", FL / "twi_fabdem_g30.tif", FL / "sink_depth_fabdem_g30.tif"]
    if "reuse" in sys.argv[1:] and all(p.exists() for p in cached):
        hand_fab, twi, sink = (read(p) for p in cached)
        pit_extra = float(pd.read_csv(PROCESSED / "flood_v2_parameters.csv").set_index("item").loc[
            "extra share if single-cell pits were counted as sinks", "value"]) if (PROCESSED / "flood_v2_parameters.csv").exists() else np.nan
    else:
        hand_fab, twi, sink, pit_extra = hand_and_pluvial(fct)
    z, thr = zones(hand_fab, twi, sink, water, fct)
    filled = scores(z)
    compare(z, hand_fab, water, fct, pit_extra, thr, filled)
    council_shares(z, fct)
    sanity(z, hand_fab, water)


if __name__ == "__main__":
    main()

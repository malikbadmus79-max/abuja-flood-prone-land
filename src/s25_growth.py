"""Phase 2: urban growth by decade and growth into flood zones (FCT and area councils).

Design rule: the historical growth analysis (growth ratio on flood-prone terrain) uses the FLOOD v2 layer only (terrain-based, largely static).
Heat reflects present-day land cover and is used only for present-day exposure (Phase 3), never back-cast.

A. Built-up: GHS-BUILT-S R2023A (m2 of built surface per 100 m Mollweide cell) -> G100 (average resampling, so values
   stay m2 per 100 m cell). Built-up cell = >= 1,000 m2 (10 %), variants 500 m2 (5 %) and 2,000 m2 (20 %).
   Epochs 1985, 1995, 2005, 2015, 2025 (labelled c.1986 ... c.2025; GHSL 2025 is a model projection).
   New built-up in an era = built at the end epoch and not built at the start epoch (cells that drop below the threshold
   are counted separately as "lost").
B. Flood exposure uses flood score v2 (baseline; 0-1 = share of the 100 m cell in the fluvial-or-pluvial zone, 1 where
   Aqueduct RP100 is wet), variants low / central / high. For a set of cells, "share in flood zones" = mean flood score
   (area-weighted share of their land that is flood-prone).
   Growth ratio on flood-prone terrain = share of NEW built-up land in flood zones / share of ALL land in flood zones, both within the
   same unit (FCT or council). > 1 = new building disproportionately on flood-prone land.
   Consistent direction (called "robust" before Phase 3b) = the ratio is on the same side of 1 for all 9 combinations
   (3 built-up thresholds x 3 flood variants). Material = all 9 ratios outside 0.9-1.1. Alternative denominators,
   the no-Aqueduct overlay and a spatial block bootstrap are in src/s38_growth_variants.py.
   Cumulative: share of all built-up land in flood zones at each epoch 1975-2030 (5-year steps).
   Population: GHS-POP R2023A epochs (low estimate) and WorldPop R2025A 2020/2025 (high estimate) -> G100 with sum
   resampling, rescaled so the FCT total equals the source total inside the FCT; people in flood zones = sum(pop x score).
D. Cross-check with Mahmoud et al. (2016) for the Federal Capital City (FCC; see docs/archive/02_growth.md for the extent).
Outputs: data/processed/growth_*.csv, data/interim/growth/*.tif.
"""
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.warp import reproject

from src.config import FCT_BOUNDARY, FCT_WARDS, INTERIM, PROCESSED
from src.grid import G100, council_raster, fct_mask, read, to_grid, write

GH = INTERIM / "ghsl"
FL = INTERIM / "flood"
OUT = INTERIM / "growth"
THR = {"5%": 500.0, "10%": 1000.0, "20%": 2000.0}
VARIANTS = ("low", "central", "high")
EPOCHS = (1985, 1995, 2005, 2015, 2025)
ALL_EPOCHS = tuple(range(1975, 2031, 5))
ERAS = list(zip(EPOCHS[:-1], EPOCHS[1:]))
LABEL = {1985: "c.1986", 1995: "c.1995", 2005: "c.2005", 2015: "c.2015", 2025: "c.2025"}
FCC_A = ["City Center 1", "Garki 1", "Wuse", "Gwarinpa"]
FCC_B = FCC_A + ["Kabusa"]


def era_label(a, b):
    return f"{LABEL[a]}–{b}"


def built_m2(year):
    f = OUT / f"built_m2_{year}_g100.tif"
    if not f.exists():
        a = np.nan_to_num(to_grid(GH / f"ghs_built_s_E{year}_fct.tif", G100, Resampling.average))
        write(f, a.astype("float32"), G100, tags={"source": f"GHS-BUILT-S R2023A E{year}", "units": "m2 per 100 m cell"})
    return read(f)


def units():
    fct = fct_mask(G100)
    cr, ids = council_raster(G100)
    return [("FCT", fct)] + [(n.replace("Municipal Area Council", "AMAC"), (cr == i) & fct) for i, n in ids.items()]


def flood_scores():
    return {v: read(FL / f"flood_score_v2_{v}_g100.tif") for v in VARIANTS}


def growth_tables(U, fs):
    built = {y: built_m2(y) for y in ALL_EPOCHS}
    rows_area, rows_ratio, rows_cum = [], [], []
    for tname, t in THR.items():
        for (a, b) in ERAS:
            new = (built[b] >= t) & (built[a] < t)
            lost = (built[a] >= t) & (built[b] < t)
            for uname, m in U:
                n_new = int((new & m).sum())
                rows_area.append({"unit": uname, "era": era_label(a, b), "start": a, "end": b, "built_threshold": tname,
                                  "built_start_km2": round((built[a] >= t)[m].sum() * 0.01, 2),
                                  "built_end_km2": round((built[b] >= t)[m].sum() * 0.01, 2),
                                  "new_built_km2": round(n_new * 0.01, 2), "lost_built_km2": round((lost & m).sum() * 0.01, 2)})
                for v in VARIANTS:
                    land = float(fs[v][m].mean())
                    sn = float(fs[v][new & m].mean()) if n_new else np.nan
                    rows_ratio.append({"unit": uname, "era": era_label(a, b), "start": a, "end": b, "built_threshold": tname,
                                       "flood_variant": v, "new_built_km2": round(n_new * 0.01, 2),
                                       "new_built_flood_km2": round(float(fs[v][new & m].sum()) * 0.01, 3),
                                       "share_new_in_flood": round(sn, 4), "share_land_in_flood": round(land, 4),
                                       "growth_into_risk_ratio": round(sn / land, 3) if n_new else np.nan})
        for y in ALL_EPOCHS:
            bm = built[y] >= t
            for uname, m in U:
                for v in VARIANTS:
                    nb = int((bm & m).sum())
                    rows_cum.append({"unit": uname, "epoch": y, "built_threshold": tname, "flood_variant": v,
                                     "built_km2": round(nb * 0.01, 2),
                                     "built_in_flood_km2": round(float(fs[v][bm & m].sum()) * 0.01, 3),
                                     "share_built_in_flood": round(float(fs[v][bm & m].mean()), 4) if nb else np.nan,
                                     "share_land_in_flood": round(float(fs[v][m].mean()), 4)})
    area = pd.DataFrame(rows_area)
    ratio = pd.DataFrame(rows_ratio)
    cum = pd.DataFrame(rows_cum)
    # robustness across the 9 combinations
    rob = []
    for (u, e), g in ratio.groupby(["unit", "era"], sort=False):
        r = g.growth_into_risk_ratio.dropna()
        c = g[(g.built_threshold == "10%") & (g.flood_variant == "central")].growth_into_risk_ratio.iloc[0]
        above = int((r > 1).sum())
        rob.append({"unit": u, "era": e, "ratio_central": c, "ratio_min": round(r.min(), 3), "ratio_max": round(r.max(), 3),
                    "combos": len(r), "combos_above_1": above,
                    "direction": "above 1 (into flood land)" if above == len(r) else
                                 ("below 1 (away from flood land)" if above == 0 else "mixed"),
                    "consistent_direction": above in (0, len(r)) and len(r) == 9,
                    "material": bool(len(r) == 9 and ((r > 1.1).all() or (r < 0.9).all()))})
    rob = pd.DataFrame(rob)
    area.to_csv(PROCESSED / "growth_built_area_by_era.csv", index=False)
    ratio.to_csv(PROCESSED / "growth_into_risk_ratio.csv", index=False)
    rob.to_csv(PROCESSED / "growth_into_risk_robustness.csv", index=False)
    cum.to_csv(PROCESSED / "growth_cumulative_built_in_flood.csv", index=False)
    return area, ratio, rob, cum


def pop_to_g100(src_path):
    """Sum-preserving reprojection to G100, rescaled to the source total inside the FCT (cell centres)."""
    with rasterio.open(src_path) as s:
        a = s.read(1).astype("float64")
        nd = s.nodata
        a[(a == nd) | ~np.isfinite(a) | (a < 0)] = 0
        fct_src = geometry_mask(gpd.read_file(FCT_BOUNDARY).to_crs(s.crs).geometry, out_shape=a.shape,
                                transform=s.transform, invert=True)
        src_total = float(a[fct_src].sum())
        dst = np.zeros(G100.shape, "float64")
        reproject(a, dst, src_transform=s.transform, src_crs=s.crs, dst_transform=G100.transform, dst_crs=G100.crs,
                  resampling=Resampling.sum, src_nodata=None, dst_nodata=None)
    fct = fct_mask(G100)
    k = src_total / dst[fct].sum()
    return (dst * k).astype("float32"), src_total, k


def population(U, fs):
    srcs = [("GHS-POP (low)", y, GH / f"ghs_pop_E{y}_fct.tif") for y in ALL_EPOCHS if 1985 <= y <= 2025] + \
           [("WorldPop R2025A (high)", y, INTERIM / "worldpop" / f"worldpop_nga_pop_{y}_CN_100m_R2025A_fct.tif") for y in (2020, 2025)]
    rows, checks = [], []
    for prod, y, p in srcs:
        f = OUT / f"pop_{'ghs' if prod.startswith('GHS') else 'wp'}_{y}_g100.tif"
        pop, tot, k = pop_to_g100(p)
        write(f, pop, G100, tags={"source": p.name, "fct_total_source": tot, "rescale_factor": k})
        checks.append({"product": prod, "year": y, "fct_total_source": round(tot), "fct_total_g100": round(float(pop[U[0][1]].sum())),
                       "rescale_factor": round(k, 5)})
        for uname, m in U:
            r = {"product": prod, "year": y, "unit": uname, "population": round(float(pop[m].sum()))}
            for v in VARIANTS:
                r[f"pop_in_flood_{v}"] = round(float((pop * fs[v])[m].sum()))
                r[f"share_in_flood_{v}"] = round(float((pop * fs[v])[m].sum() / max(pop[m].sum(), 1)), 4)
            rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "growth_population_in_flood.csv", index=False)
    pd.DataFrame(checks).to_csv(PROCESSED / "growth_population_totals_check.csv", index=False)
    return df


def fcc_crosscheck():
    w = gpd.read_file(FCT_WARDS).to_crs(G100.crs)
    rows = []
    for name, wards in (("FCC-A (4 wards)", FCC_A), ("FCC-B (A + Kabusa)", FCC_B)):
        sel = w[w.ward.isin(wards)]
        assert len(sel) == len(wards), wards
        m = geometry_mask(sel.geometry, out_shape=G100.shape, transform=G100.transform, invert=True)
        area = m.sum() * 0.01
        for y in (1985, 1990, 2000, 2015):
            b = built_m2(y)
            r = {"extent": name, "wards": "; ".join(wards), "area_km2": round(area, 1), "ghsl_epoch": y,
                 "built_surface_fraction": round(float(b[m].sum() / (m.sum() * 1e4)), 4)}
            for tname, t in THR.items():
                r[f"built_cells_share_{tname}"] = round(float((b[m] >= t).mean()), 4)
            rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "growth_fcc_crosscheck.csv", index=False)
    return df


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    U = units()
    fs = flood_scores()
    area, ratio, rob, cum = growth_tables(U, fs)
    print(area[(area.built_threshold == "10%")].pivot(index="unit", columns="era", values="new_built_km2").to_string())
    print(rob.to_string(index=False))
    pop = population(U, fs)
    print(pop[pop.unit == "FCT"].to_string(index=False))
    print(fcc_crosscheck().to_string(index=False))


if __name__ == "__main__":
    main()

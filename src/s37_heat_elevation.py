"""Phase 3b: is the heat v2 hotspot pattern just elevation? Correlations and two alternative hotspot definitions.

Heat score v2 (Phase 1b) ranks settled cells by the mean of two percentile ranks: day relative heat (Landsat LST minus
the settled-cell median) and night relative heat (MODIS, 1 km). Land surface temperature falls with height, and the
FCT drops from ~600 m in the north-east to ~100 m in the south-west, so low-lying councils may rank hot for that reason
alone. The hotspots are therefore described as "relatively hottest settled land", not as urban heat.

1. Spearman correlations within settled cells, FCT and each council: heat score v2, day relative heat and night relative
   heat against FABDEM elevation (30 m mean on the 100 m grid) and built density (GHS-BUILT-S 2020 share of the cell).
2. Variant (a) ELEVATION-ADJUSTED: within settled FCT cells, regress day relative heat on elevation (OLS) and night
   relative heat on elevation; the score is the mean percentile rank of the two residuals; hotspots = top 10 / 20 / 30 %.
3. Variant (b) WITHIN-COUNCIL: hotspots = top 10 / 20 / 30 % of settled cells by heat score v2 ranked within each council
   (each council then has the same hotspot share of its settled land by construction).
4. People in heat hotspots and in both hazards (flood score v2 central x hotspot top 20 %, fractional, as Phase 3) for
   the original definition and both variants, both population products; which councils lead.
5. Flood and heat are not independent: low ground is both flood-prone and (by LST lapse) warm. Reported: Spearman
   correlation of flood score and heat score in settled cells, and the observed overlap vs the overlap expected if the
   two were independent.
The flood v2 layer is read only (frozen). Outputs: data/processed/heat_elev_*.csv; rasters in data/interim/heat/v2b/.
"""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src.config import INTERIM, PROCESSED
from src.grid import G30, G100, aggregate_share, council_raster, fct_mask, read, write
from src.s28_exposure import PRODUCTS, short

HV2 = INTERIM / "heat" / "v2"
OUT = INTERIM / "heat" / "v2b"
FL = INTERIM / "flood"
PCTS = (10, 20, 30)
MAIN = 20
VARIANTS = ("original", "elevation-adjusted", "within-council")


# ---------------------------------------------------------------- helpers (tested)
def pct_rank(values, ref):
    """Percentile rank of each value within ref (0-1], NaN-safe."""
    s = np.sort(np.asarray(ref, float)[np.isfinite(ref)])
    return (np.searchsorted(s, values, side="right") / len(s)).astype("float64")


def ols_residuals(y, x):
    """Residuals of y ~ a + b x (OLS) and the slope b."""
    y, x = np.asarray(y, float), np.asarray(x, float)
    b, a = np.polyfit(x, y, 1)
    return y - (a + b * x), float(b)


def top_share(score, mask, p):
    """Boolean raster: cells in `mask` at or above the (100 - p)th percentile of score within mask."""
    thr = np.percentile(score[mask], 100 - p)
    return (score >= thr) & mask


def within_unit_top(score, settled, units, p):
    """Top p % of settled cells by score, ranked separately within each unit (dict name -> mask)."""
    out = np.zeros(score.shape, bool)
    for m in units.values():
        s = settled & m
        if s.sum():
            out |= top_share(score, s, p)
    return out


def rank_order(values):
    """Names sorted by value, highest first."""
    return [k for k, _ in sorted(values.items(), key=lambda kv: -kv[1])]


# ---------------------------------------------------------------- data
def load():
    fct = fct_mask(G100)
    cr, ids = council_raster(G100)
    units = {short(n): (cr == i) & fct for i, n in ids.items()}
    settled = (read(HV2 / "settled_g100.tif") == 1) & fct
    elev = aggregate_share(np.where(np.isfinite(read(FL / "fabdem_g30.tif")), read(FL / "fabdem_g30.tif"), np.nan), G30, G100)
    built = np.clip(np.nan_to_num(read(INTERIM / "growth" / "built_m2_2020_g100.tif")) / 1e4, 0, 1)
    day = read(HV2 / "urban_day_relheat_mean.tif")
    night = read(HV2 / "night_relheat_mean_g100.tif")
    score = read(HV2 / "heat_score_v2.tif")
    flood = np.nan_to_num(read(FL / "flood_score_v2_central_g100.tif"), nan=0.0)
    pops = {("ghs" if k.startswith("GHS") else "wp"): np.nan_to_num(read(p), nan=0.0).astype("float64") for k, p in PRODUCTS.items()}
    ok = settled & np.isfinite(elev) & np.isfinite(day) & np.isfinite(night) & np.isfinite(score)
    return dict(fct=fct, units=units, settled=ok, elev=elev, built=built, day=day, night=night, score=score, flood=flood, pops=pops)


def correlations(D):
    rows = []
    for unit, m in [("FCT", D["fct"])] + list(D["units"].items()):
        s = D["settled"] & m
        for var in ("score", "day", "night"):
            for against in ("elev", "built"):
                rho = spearmanr(D[var][s], D[against][s]).statistic
                rows.append({"unit": unit, "heat_measure": {"score": "heat score v2", "day": "day relative heat",
                                                           "night": "night relative heat"}[var],
                             "against": {"elev": "FABDEM elevation", "built": "built density"}[against],
                             "spearman_rho": round(float(rho), 3), "settled_cells": int(s.sum())})
        rows.append({"unit": unit, "heat_measure": "flood score v2 (central)", "against": "heat score v2",
                     "spearman_rho": round(float(spearmanr(D["flood"][s], D["score"][s]).statistic), 3), "settled_cells": int(s.sum())})
        rows.append({"unit": unit, "heat_measure": "flood score v2 (central)", "against": "FABDEM elevation",
                     "spearman_rho": round(float(spearmanr(D["flood"][s], D["elev"][s]).statistic), 3), "settled_cells": int(s.sum())})
    return pd.DataFrame(rows)


def hotspot_variants(D):
    s = D["settled"]
    rd, slope_d = ols_residuals(D["day"][s], D["elev"][s])
    rn, slope_n = ols_residuals(D["night"][s], D["elev"][s])
    adj = np.full(D["score"].shape, np.nan)
    adj[s] = (pct_rank(rd, rd) + pct_rank(rn, rn)) / 2
    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT / "heat_score_elevadj.tif", adj.astype("float32"), G100,
          tags={"definition": "mean percentile rank of day and night relative heat residuals after OLS on FABDEM elevation, settled cells"})
    hot = {}
    for p in PCTS:
        hot[("original", p)] = top_share(D["score"], s, p)
        hot[("elevation-adjusted", p)] = top_share(np.nan_to_num(adj, nan=-1), s, p)
        hot[("within-council", p)] = within_unit_top(D["score"], s, D["units"], p)
        for v in VARIANTS[1:]:
            write(OUT / f"hotspot_{'elevadj' if v.startswith('elev') else 'withincouncil'}_top{p}.tif",
                  hot[(v, p)].astype("uint8"), G100, nodata=255)
    fit = pd.DataFrame([{"part": "day relative heat", "slope_C_per_100m": round(slope_d * 100, 3)},
                        {"part": "night relative heat", "slope_C_per_100m": round(slope_n * 100, 3)}])
    return hot, adj, fit


def people_tables(D, hot):
    rows = []
    for v in VARIANTS:
        for unit, m in [("FCT", D["fct"])] + list(D["units"].items()):
            for tag, pop in D["pops"].items():
                tot = float(pop[m].sum())
                r = {"variant": v, "unit": unit, "product": tag, "population": round(tot),
                     "settled_hotspot_share_top20": round(float((hot[(v, MAIN)] & D["settled"] & m).sum() / max((D["settled"] & m).sum(), 1)), 4)}
                for p in PCTS:
                    h = float(pop[hot[(v, p)] & m].sum())
                    r[f"heat_top{p}"], r[f"heat_share_top{p}"] = round(h), round(h / tot, 4)
                b = float((pop * D["flood"] * hot[(v, MAIN)])[m].sum())
                r["both_central"], r["both_share_central"] = round(b), round(b / tot, 4)
                rows.append(r)
    return pd.DataFrame(rows)


def leaders(pt):
    """Per variant and product: council order by share in heat (top 20 %) and in both; do Gwagwalada and Kwali lead?"""
    rows = []
    c = pt[pt.unit != "FCT"]
    for (v, tag), g in c.groupby(["variant", "product"], sort=False):
        for what, col in (("heat (top 20 %)", "heat_share_top20"), ("both (central x top 20 %)", "both_share_central")):
            order = rank_order(dict(zip(g.unit, g[col])))
            rows.append({"variant": v, "product": tag, "measure": what, "order_by_share": " > ".join(order),
                         "gwagwalada_rank": order.index("Gwagwalada") + 1, "kwali_rank": order.index("Kwali") + 1,
                         "gwagwalada_and_kwali_lead": set(order[:2]) == {"Gwagwalada", "Kwali"}})
    return pd.DataFrame(rows)


def dependence(D, hot):
    rows = []
    z = D["flood"] >= 0.5
    for unit, m in [("FCT", D["fct"])] + list(D["units"].items()):
        s = D["settled"] & m
        for v in VARIANTS:
            h = hot[(v, MAIN)] & s
            pf, ph = z[s].mean(), h[s].mean()
            obs = (z & h)[s].mean()
            rows.append({"unit": unit, "variant": v, "settled_in_flood_zone": round(float(pf), 4), "settled_in_hotspot": round(float(ph), 4),
                         "observed_both": round(float(obs), 4), "expected_if_independent": round(float(pf * ph), 4),
                         "observed_over_expected": round(float(obs / (pf * ph)), 3) if pf * ph > 0 else np.nan,
                         "median_elevation_settled_m": round(float(np.median(D["elev"][s])), 1),
                         "median_elevation_hotspots_m": round(float(np.median(D["elev"][h])), 1) if h.any() else np.nan})
    return pd.DataFrame(rows)


def main():
    D = load()
    cor = correlations(D)
    cor.to_csv(PROCESSED / "heat_elev_correlations.csv", index=False)
    hot, adj, fit = hotspot_variants(D)
    fit.to_csv(PROCESSED / "heat_elev_regression.csv", index=False)
    pt = people_tables(D, hot)
    pt.to_csv(PROCESSED / "heat_elev_people.csv", index=False)
    ld = leaders(pt)
    ld.to_csv(PROCESSED / "heat_elev_leaders.csv", index=False)
    dep = dependence(D, hot)
    dep.to_csv(PROCESSED / "heat_elev_flood_dependence.csv", index=False)
    print(cor[cor.against == "FABDEM elevation"].to_string())
    print(fit.to_string())
    print(ld.to_string())
    print(dep[dep.unit == "FCT"].to_string())


if __name__ == "__main__":
    main()

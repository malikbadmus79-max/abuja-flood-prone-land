"""Phase 2C: green cover (E indicator) from dry-season Landsat NDVI (s24), c.1986 / c.2001 / c.2014 / c.2024.

Vegetation = NDVI >= 0.30 (variants 0.25 / 0.35), 100 m cells inside the FCT with valid NDVI in both epochs compared.
Indicators:
  1. vegetated area per epoch and change per period;
  2. land that became built-up (GHSL, 10 % threshold) in the matching GHSL period and was vegetated at the start:
     c.1986->c.2001 ~ GHSL 1985->2000; c.2001->c.2014 ~ GHSL 2000->2015; c.2014->c.2024 ~ GHSL 2015->2025.
  3. threshold-free: the start-epoch NDVI percentile rank (within the FCT, same scene) of land that later became
     built-up; > 0.5 means building replaced greener-than-typical land. Robust to sensor and date offsets.
Comparability: c.1986 (TM) and c.2001 (ETM+) are near-identical sensors; c.2014 and c.2024 are both OLI. The c.2001 ->
c.2014 step crosses from ETM+ to OLI (OLI NDVI is systematically higher) and is flagged 'cross-sensor, not interpretable
as change'. All are single December dates: approximate.
"""
import numpy as np
import pandas as pd

from src.config import INTERIM, PROCESSED
from src.grid import G100, fct_mask, read, write
from src.s25_growth import OUT as GROWTH, built_m2, units

ND = INTERIM / "ndvi"
EPOCHS = [1986, 2001, 2014, 2024]
GHSL_FOR = {1986: 1985, 2001: 2000, 2014: 2015, 2024: 2025}
SENSOR = {1986: "TM", 2001: "ETM+", 2014: "OLI", 2024: "OLI"}
THRS = (0.25, 0.30, 0.35)


def main():
    U = units()
    nd = {e: read(ND / f"ndvi_c{e}.tif") for e in EPOCHS}
    rows_area, rows_period, rows_rank = [], [], []
    for e in EPOCHS:
        for t in THRS:
            v = nd[e] >= t
            for u, m in U:
                ok = m & np.isfinite(nd[e])
                rows_area.append({"epoch": f"c.{e}", "sensor": SENSOR[e], "ndvi_threshold": t, "unit": u,
                                  "veg_km2": round((v & ok).sum() * 0.01, 1), "veg_share": round(float((v & ok).sum() / ok.sum()), 4),
                                  "median_ndvi": round(float(np.nanmedian(nd[e][m])), 3)})
    for a, b in zip(EPOCHS[:-1], EPOCHS[1:]):
        ok = np.isfinite(nd[a]) & np.isfinite(nd[b])
        new_b = (built_m2(GHSL_FOR[b]) >= 1000) & (built_m2(GHSL_FOR[a]) < 1000)
        cross = SENSOR[a] != SENSOR[b] and {SENSOR[a], SENSOR[b]} != {"TM", "ETM+"}
        for t in THRS:
            va, vb = (nd[a] >= t) & ok, (nd[b] >= t) & ok
            for u, m in U:
                mm = m & ok
                nb = new_b & mm
                rows_period.append({
                    "period": f"c.{a}–c.{b}", "sensors": f"{SENSOR[a]}→{SENSOR[b]}",
                    "comparability": "cross-sensor, not interpretable as change" if cross else "same/similar sensor",
                    "ndvi_threshold": t, "unit": u,
                    "veg_start_km2": round(va[mm].sum() * 0.01, 1), "veg_end_km2": round(vb[mm].sum() * 0.01, 1),
                    "veg_change_km2": round((vb[mm].sum() - va[mm].sum()) * 0.01, 1),
                    "veg_lost_km2": round((va & ~vb)[mm].sum() * 0.01, 1), "veg_gained_km2": round((vb & ~va)[mm].sum() * 0.01, 1),
                    "ghsl_period": f"{GHSL_FOR[a]}–{GHSL_FOR[b]}", "new_built_km2": round(nb.sum() * 0.01, 2),
                    "new_built_vegetated_before_km2": round((nb & va).sum() * 0.01, 2),
                    "share_new_built_vegetated_before": round(float((nb & va).sum() / nb.sum()), 4) if nb.sum() else np.nan,
                    "share_all_land_vegetated_at_start": round(float(va[mm].sum() / mm.sum()), 4)})
        # threshold-free: within-epoch NDVI percentile rank (among valid FCT land) of the land that became built-up
        fct = U[0][1]
        ref = np.sort(nd[a][fct & ok])
        rank = np.full(G100.shape, np.nan, "float32")
        rank[ok] = np.searchsorted(ref, nd[a][ok], side="right") / len(ref)
        for u, m in U:
            nb = new_b & m & ok
            rows_rank.append({"period": f"c.{a}–c.{b}", "sensors": f"{SENSOR[a]}→{SENSOR[b]}", "unit": u,
                              "new_built_km2": round(nb.sum() * 0.01, 2),
                              "median_start_ndvi_rank_new_built": round(float(np.nanmedian(rank[nb])), 3) if nb.sum() else np.nan,
                              "share_new_built_in_greenest_half": round(float((rank[nb] > 0.5).mean()), 4) if nb.sum() else np.nan,
                              "share_new_built_in_greenest_quarter": round(float((rank[nb] > 0.75).mean()), 4) if nb.sum() else np.nan})
        if a == 1986 or a == 2014:
            # change map for the same-sensor periods (central threshold): 1 lost, 2 gained, 3 stable vegetated
            va, vb = (nd[a] >= 0.30), (nd[b] >= 0.30)
            ch = np.zeros(G100.shape, "uint8")
            ch[va & ~vb], ch[vb & ~va], ch[va & vb] = 1, 2, 3
            ch[~ok] = 255
            write(GROWTH / f"veg_change_c{a}_c{b}.tif", ch, G100, nodata=255,
                  tags={"1": "vegetation lost", "2": "vegetation gained", "3": "vegetated both", "threshold": 0.30})
    area = pd.DataFrame(rows_area)
    per = pd.DataFrame(rows_period)
    area.to_csv(PROCESSED / "green_cover_by_epoch.csv", index=False)
    rk = pd.DataFrame(rows_rank)
    rk.to_csv(PROCESSED / "green_cover_new_built_ndvi_rank.csv", index=False)
    print(len(rk), "rank rows")
    per.to_csv(PROCESSED / "green_cover_change_by_period.csv", index=False)
    print(area[(area.unit == "FCT")].pivot(index="epoch", columns="ndvi_threshold", values="veg_share").to_string())
    print(per[(per.unit == "FCT")][["period", "comparability", "ndvi_threshold", "veg_start_km2", "veg_end_km2", "veg_change_km2",
                                    "new_built_km2", "share_new_built_vegetated_before", "share_all_land_vegetated_at_start"]].to_string(index=False))


if __name__ == "__main__":
    main()

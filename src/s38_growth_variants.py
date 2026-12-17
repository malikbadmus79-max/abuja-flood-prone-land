"""Phase 3b: growth ratio on flood-prone terrain under alternative denominators, materiality and a spatial block bootstrap.

Phase 2 ratio = share of NEW built-up land in flood zones / share of ALL land in flood zones (same unit). Peer review:
"all land" includes land nobody could build on. Variants (flood v2 is read only: frozen):
(a) DEVELOPABLE land at the era start = inside the unit, not built at the start (same built-up threshold), not water
    (JRC GSW occurrence > 50 % in >= half of the 100 m cell's 30 m pixels: rivers and the Usuma / Lower Usuma
    reservoirs), mean FABDEM slope < 15 % (variant < 20 %), and outside OSM protected areas (boundary=protected_area /
    national_park, leisure=nature_reserve; ODbL). Numerator: new built-up cells inside the same developable mask.
(b) (a) limited to cells within 1 km and within 2 km of built-up land at the era start.
(c) Every denominator without the Aqueduct RP100 overlay: flood_share_v2 (share of 30 m fluvial-or-pluvial cells in the
    100 m cell, before Aqueduct-wet cells are set to 1).
Each variant: 3 built-up thresholds x 3 flood variants (as Phase 2).
Statistics per unit and era:
- consistent direction (renamed from "robust"): the 9 Phase 2 combinations on the same side of 1;
- material: the whole 9-combination range outside 0.9-1.1;
- holds under alternatives: every denominator variant, with and without Aqueduct, has all 9 combinations on the same
  side of 1 as Phase 2;
- spatial block bootstrap (2 km and 5 km blocks, 2,000 resamples, seed 42) of the central ratio (10 %, central) for the
  Phase 2 denominator and developable < 15 %: 95 % interval.
- status: "finding" = consistent direction AND material AND holds under alternatives AND the 2 km bootstrap interval
  excludes 1 (both denominators); "conditional" = consistent direction only (some check fails); else "no consistent
  direction".
Outputs: data/processed/growth_variants_*.csv; masks in data/interim/growth/ (git-ignored).
"""
import ast
import json
import time
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
from rasterio.features import geometry_mask
from scipy import ndimage

from src.config import INTERIM, PROCESSED, RAW, USER_AGENT
from src.grid import G30, G100, aggregate_share, read, write
from src.s25_growth import ERAS, THR, VARIANTS, built_m2, era_label, units

FL = INTERIM / "flood"
OUT = INTERIM / "growth"
API = "https://api-prod.raw-data.hotosm.org/v1"
PROTECTED = INTERIM / "places" / "osm_protected_fct.gpkg"
SLOPES = (15, 20)
NEAR_KM = (1, 2)
BLOCKS_KM = (2, 5)
N_BOOT = 2000
SEED = 42
BAND = (0.9, 1.1)


# ---------------------------------------------------------------- helpers (tested)
def slope_percent(dem, res):
    """Slope in percent (rise / run x 100) from a DEM array with cell size `res` m (NaN-safe at edges)."""
    gy, gx = np.gradient(np.asarray(dem, float), res)
    return 100 * np.hypot(gx, gy)


def ratio(fs, new, den):
    """(mean flood score over new cells) / (mean flood score over denominator cells)."""
    if not new.any() or not den.any():
        return np.nan
    d = float(fs[den].mean())
    return float(fs[new].mean()) / d if d > 0 else np.nan


def side(values):
    """'above' / 'below' if all values are > 1 / < 1, else 'mixed' (NaNs ignored; all-NaN = 'mixed')."""
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if len(v) and np.all(v > 1):
        return "above"
    if len(v) and np.all(v < 1):
        return "below"
    return "mixed"


def is_material(values, band=BAND):
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    return bool(len(v) and (np.all(v > band[1]) or np.all(v < band[0])))


def block_ids(shape, block_cells):
    r, c = np.indices(shape)
    return (r // block_cells) * (shape[1] // block_cells + 1) + (c // block_cells)


def block_bootstrap(fs, new, den, unit, block_cells, n_boot=N_BOOT, seed=SEED):
    """95 % interval of the ratio, resampling spatial blocks (with replacement) within the unit."""
    b = block_ids(fs.shape, block_cells)[unit]
    f, nw, dn = fs[unit], new[unit], den[unit]
    ub, inv = np.unique(b, return_inverse=True)
    S_new = np.bincount(inv, weights=f * nw, minlength=len(ub))
    N_new = np.bincount(inv, weights=nw.astype(float), minlength=len(ub))
    S_den = np.bincount(inv, weights=f * dn, minlength=len(ub))
    N_den = np.bincount(inv, weights=dn.astype(float), minlength=len(ub))
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(ub), np.full(len(ub), 1 / len(ub)), size=n_boot).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = (W @ S_new / (W @ N_new)) / (W @ S_den / (W @ N_den))
    r = r[np.isfinite(r)]
    return (float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))) if len(r) else (np.nan, np.nan)


def verdict(consistent, material, holds, boot_excludes):
    if not consistent:
        return "no consistent direction"
    return "finding" if (material and holds and boot_excludes) else "conditional"


# ---------------------------------------------------------------- masks
def fetch_protected(retries=6):
    """OSM protected areas in the FCT + 5 km (HOT Raw Data API snapshot, ODbL); cached."""
    if PROTECTED.exists():
        return gpd.read_file(PROTECTED)
    from src.clip import study_area
    from src.fetch import download
    geom = study_area(4326).geometry.iloc[0].simplify(0.001)
    body = {"fileName": "osm_protected_fct", "outputType": "geojson", "geometryType": ["polygon"],
            "geometry": json.loads(gpd.GeoSeries([geom]).to_json())["features"][0]["geometry"],
            "filters": {"tags": {"all_geometry": {"join_or": {"boundary": ["protected_area", "national_park"],
                                                              "leisure": ["nature_reserve"]}}}}, "bindZip": True}
    h = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    s = {}
    for attempt in range(retries):
        try:
            task = requests.post(f"{API}/snapshot/", json=body, headers=h, timeout=120).json()
            url = f"{API}/tasks/status/{task.get('task_id') or task.get('taskId')}/"
            for _ in range(120):
                s = requests.get(url, headers=h, timeout=60).json()
                if s.get("status") in ("SUCCESS", "FAILURE"):
                    break
                time.sleep(10)
            if s.get("status") == "SUCCESS":
                break
        except requests.RequestException as e:
            print("retry", attempt, type(e).__name__)
            time.sleep(15 * (attempt + 1))
    z = download(s["result"]["download_url"], RAW / "places" / "osm_protected_fct.zip",
                 "OSM protected areas via HOT Raw Data API (boundary=protected_area/national_park, leisure=nature_reserve)",
                 overwrite=True)
    with zipfile.ZipFile(z) as zf:
        names = [n for n in zf.namelist() if n.endswith(".geojson") and "clipping" not in n]
    parts = [gpd.read_file(f"/vsizip/{z.as_posix()}/{n}") for n in names]
    gdf = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326) if parts else gpd.GeoDataFrame(geometry=[], crs=4326)
    if len(gdf):
        t = gdf["tags"].map(lambda v: ast.literal_eval(v) if isinstance(v, str) else (v or {}))
        gdf["name"] = t.map(lambda d: d.get("name") or "")
        gdf["kind"] = t.map(lambda d: d.get("boundary") or d.get("leisure") or "")
    PROTECTED.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_file(PROTECTED, driver="GPKG")
    return gdf


def static_masks():
    f = OUT / "slope_pct_mean_g100.tif"
    if not f.exists():
        dem = read(FL / "fabdem_g30.tif")
        write(f, aggregate_share(slope_percent(dem, G30.res), G30, G100).astype("float32"), G100,
              tags={"definition": "mean FABDEM slope (percent) of the 30 m cells in the 100 m cell"})
    slope = np.nan_to_num(read(f), nan=0.0)
    gsw = np.nan_to_num(read(FL / "gsw_occurrence_g30.tif"), nan=0.0)
    water = aggregate_share((gsw > 50).astype("float32"), G30, G100) >= 0.5
    pa = fetch_protected()
    prot = np.zeros(G100.shape, bool)
    if len(pa):
        prot = geometry_mask(pa.to_crs(G100.crs).geometry, out_shape=G100.shape, transform=G100.transform, invert=True)
    return slope, water, prot, pa


def denominators(built_start, t, slope, water, prot):
    """Dict name -> boolean mask (unit applied later). 'all land' = Phase 2."""
    not_built = built_start < t
    dist = ndimage.distance_transform_edt(~(built_start >= t)) * G100.res
    out = {"all land (Phase 2)": None}
    for s in SLOPES:
        dev = not_built & ~water & (slope < s) & ~prot
        out[f"developable, slope < {s} %"] = dev
        for k in NEAR_KM:
            out[f"developable, slope < {s} %, within {k} km of built-up"] = dev & (dist <= k * 1000)
    return out


# ---------------------------------------------------------------- analysis
def run():
    U = units()
    slope, water, prot, pa = static_masks()
    fs = {("with Aqueduct", v): np.nan_to_num(read(FL / f"flood_score_v2_{v}_g100.tif"), nan=0.0) for v in VARIANTS}
    fs |= {("without Aqueduct", v): np.nan_to_num(read(FL / f"flood_share_v2_{v}_g100.tif"), nan=0.0) for v in VARIANTS}
    built = {y: built_m2(y) for y in sorted({e for era in ERAS for e in era})}
    rows, boot = [], []
    for tname, t in THR.items():
        for a, b in ERAS:
            new_all = (built[b] >= t) & (built[a] < t)
            dens = denominators(built[a], t, slope, water, prot)
            for uname, m in U:
                for dname, dm in dens.items():
                    den = m if dm is None else (m & dm)
                    new = new_all & m if dm is None else (new_all & den)
                    for (aq, v), f in fs.items():
                        rows.append({"unit": uname, "era": era_label(a, b), "built_threshold": tname, "flood_variant": v,
                                     "aqueduct": aq, "denominator": dname, "new_km2": round(new.sum() * 0.01, 2),
                                     "new_outside_denominator_km2": round((new_all & m & ~den).sum() * 0.01, 2) if dm is not None else 0.0,
                                     "denominator_km2": round(den.sum() * 0.01, 1),
                                     "share_new_in_flood": round(float(f[new].mean()), 4) if new.any() else np.nan,
                                     "share_denominator_in_flood": round(float(f[den].mean()), 4),
                                     "ratio": round(ratio(f, new, den), 4)})
                    if tname == "10%" and dname in ("all land (Phase 2)", "developable, slope < 15 %"):
                        f = fs[("with Aqueduct", "central")]
                        for bk in BLOCKS_KM:
                            lo, hi = block_bootstrap(f, new, den, m, int(bk * 1000 / G100.res))
                            boot.append({"unit": uname, "era": era_label(a, b), "denominator": dname, "block_km": bk,
                                         "ratio_central": round(ratio(f, new, den), 4), "boot_lo": round(lo, 4), "boot_hi": round(hi, 4),
                                         "excludes_1": bool(lo > 1 or hi < 1)})
    allr = pd.DataFrame(rows)
    bt = pd.DataFrame(boot)
    return allr, bt, pa, water, prot, U


def summarise(allr, bt):
    rows = []
    for (u, e), g in allr.groupby(["unit", "era"], sort=False):
        base = g[(g.denominator == "all land (Phase 2)") & (g.aqueduct == "with Aqueduct")]
        d0 = side(base.ratio)
        c = base[(base.built_threshold == "10%") & (base.flood_variant == "central")].ratio.iloc[0]
        alt = {}
        for (dn, aq), h in g.groupby(["denominator", "aqueduct"], sort=False):
            alt[(dn, aq)] = side(h.ratio)
        holds = d0 != "mixed" and all(s == d0 for s in alt.values())
        failing = [f"{dn} / {aq}" for (dn, aq), s in alt.items() if s != d0]
        b2 = bt[(bt.unit == u) & (bt.era == e) & (bt.block_km == 2)]
        boot_ex = bool(b2.excludes_1.all())
        dev = g[(g.denominator == "developable, slope < 15 %") & (g.aqueduct == "with Aqueduct")]
        noaq = g[(g.denominator == "all land (Phase 2)") & (g.aqueduct == "without Aqueduct")]
        rows.append({"unit": u, "era": e, "ratio_central": c, "range_min": base.ratio.min(), "range_max": base.ratio.max(),
                     "consistent_direction": d0, "material": is_material(base.ratio),
                     "dev15_central": dev[(dev.built_threshold == "10%") & (dev.flood_variant == "central")].ratio.iloc[0],
                     "dev15_range": f"{dev.ratio.min():.2f}–{dev.ratio.max():.2f}",
                     "no_aqueduct_central": noaq[(noaq.built_threshold == "10%") & (noaq.flood_variant == "central")].ratio.iloc[0],
                     "holds_under_alternatives": holds,
                     "variants_not_agreeing": len(failing), "first_failing": failing[0] if failing else "",
                     "boot2km_all_land": f"{b2[b2.denominator.str.startswith('all')].boot_lo.iloc[0]:.2f}–{b2[b2.denominator.str.startswith('all')].boot_hi.iloc[0]:.2f}",
                     "boot2km_dev15": f"{b2[b2.denominator.str.startswith('dev')].boot_lo.iloc[0]:.2f}–{b2[b2.denominator.str.startswith('dev')].boot_hi.iloc[0]:.2f}",
                     "boot_excludes_1": boot_ex,
                     "status": verdict(d0 != "mixed", is_material(base.ratio), holds, boot_ex)})
    return pd.DataFrame(rows)


def main():
    allr, bt, pa, water, prot, U = run()
    allr.to_csv(PROCESSED / "growth_variants_ratios.csv", index=False)
    bt.to_csv(PROCESSED / "growth_variants_bootstrap.csv", index=False)
    s = summarise(allr, bt)
    s.to_csv(PROCESSED / "growth_variants_summary.csv", index=False)
    fct = U[0][1]
    pd.DataFrame([{"mask": "water (GSW occurrence > 50 % in >= half the cell)", "fct_km2": round((water & fct).sum() * 0.01, 1)},
                  {"mask": "OSM protected areas", "fct_km2": round((prot & fct).sum() * 0.01, 1), "features": len(pa)}]) \
        .to_csv(PROCESSED / "growth_variants_masks.csv", index=False)
    pd.set_option("display.width", 250)
    print(s.to_string())


if __name__ == "__main__":
    main()

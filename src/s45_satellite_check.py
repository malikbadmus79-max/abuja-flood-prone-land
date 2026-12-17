"""Phase 5 step 2b: the pre-registered satellite check (docs/archive/05_satellite_check.md, plan committed in 3ccf221).

Observed flooding (GFM, src/s42_gfm.py) against the flood v2 screening layer (frozen, read only), its fluvial zone and
its pluvial zone, on the 30 m grid.
- Areas: primary = Gwagwalada, Kwali, Abaji, Kuje; secondary = the FCT; the river corridor (<= 2 km from the >= 25 km2
  stream network) inside the primary area.
- Permanent water (JRC GSW occurrence > 50 %) is removed from numerator and denominator. Channel-removed run: also any
  GSW occurrence > 0 and cells within 60 m of it.
- Per season: observed = observed on >= 1 day; flooded = flooded on >= 1 day (main) or >= 2 days (sensitivity).
- enrichment = (flooded cells in the layer / flooded cells) / (observed land cells in the layer / observed land cells),
  pooled over the five seasons (cell-seasons). 95 % interval: spatial block bootstrap (67 x 67 cells = 2.01 km; 5 km
  = 167 cells as a sensitivity), 2,000 resamples, seed 42; a block carries all its seasons; resamples are shared by
  the layers (paired), so the fluvial - pluvial difference has an interval too.
- Verdict (per layer; primary, pooled, central, main flooded definition, GSW > 50 % rule): not testable if < 1,111
  flooded cells (1 km2) or flooded cells in < 10 blocks; agrees if enrichment > 1 and the 2 km lower bound > 1;
  disagrees if the 2 km upper bound < 1; else inconclusive.
- Logged events (descriptive): flooded cells within 2 km of the event's places in the event window (day 0 to +3).
Outputs: data/processed/satellite/satellite_*.csv.
"""
import numpy as np
import pandas as pd
from scipy import ndimage

from src.config import INTERIM, PROCESSED
from src.grid import G30, council_raster, fct_mask, read
from src.s42_gfm import CACHE, SEASONS, day_file, load_day

FL = INTERIM / "flood"
OUT = PROCESSED / "satellite"
PRIMARY = ("Gwagwalada", "Kwali", "Abaji", "Kuje")
CORRIDOR_M = 2000.0
WATER_OCC = 50.0
CHANNEL_BUFFER_M = 60.0
BLOCKS = {"2km": 67, "5km": 167}
N_BOOT = 2000
SEED = 42
MIN_CELLS = 1111
MIN_BLOCKS = 10
EVENT_RADIUS_M = 2000.0
LAYERS = {"flood v2 (fluvial or pluvial)": "zone_flood_v2_{}_g30.tif", "fluvial alone": "zone_fluvial_fabdem_{}_g30.tif",
          "pluvial alone": "zone_pluvial_{}_g30.tif"}
VARIANTS = ("low", "central", "high")


# ---------------------------------------------------------------- helpers (tested)
def block_ids(shape, k):
    rr, cc = np.indices(shape)
    return (rr // k) * (-(-shape[1] // k)) + cc // k


def block_counts(flooded, observed, layer, blocks):
    """Per-block counts (nO, nOL, nD, nDL) for one season, as arrays indexed by block id."""
    nb = int(blocks.max()) + 1
    b = blocks.ravel()
    o, d, lay = flooded.ravel(), observed.ravel(), layer.ravel()
    c = lambda m: np.bincount(b[m], minlength=nb).astype(float)
    return np.stack([c(o), c(o & lay), c(d), c(d & lay)])


def enrichment(counts):
    """counts = (nO, nOL, nD, nDL) summed: (share of flooded in layer) / (share of observed land in layer)."""
    nO, nOL, nD, nDL = (float(x) for x in counts)
    if nO == 0 or nD == 0 or nDL == 0:
        return np.nan
    return (nOL / nO) / (nDL / nD)


def boot_enrichment(per_block, n_boot=N_BOOT, seed=SEED, weights=None):
    """per_block: dict layer -> (4, n_blocks) counts (blocks of the area only). Shared multinomial block weights.
    Returns dict layer -> array of bootstrap enrichments (NaN where undefined), and the weights used."""
    nb = next(iter(per_block.values())).shape[1]
    if weights is None:
        rng = np.random.default_rng(seed)
        weights = rng.multinomial(nb, np.full(nb, 1 / nb), size=n_boot).astype(float)
    out = {}
    for k, c in per_block.items():
        s = weights @ c.T  # n_boot x 4
        with np.errstate(invalid="ignore", divide="ignore"):
            out[k] = (s[:, 1] / s[:, 0]) / (s[:, 3] / s[:, 2])
    return out, weights


def interval(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return (float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))) if len(x) else (np.nan, np.nan)


def verdict(e, lo, hi, n_cells, n_blocks, min_cells=MIN_CELLS, min_blocks=MIN_BLOCKS):
    if n_cells < min_cells or n_blocks < min_blocks:
        return "not testable (too little detected)"
    if np.isfinite(e) and e > 1 and lo > 1:
        return "agrees with observed flooding"
    if np.isfinite(hi) and hi < 1:
        return "disagrees"
    return "inconclusive"


def dilate(mask, metres, res=G30.res):
    k = int(round(metres / res))
    return ndimage.binary_dilation(mask, iterations=k) if k > 0 else mask


# ---------------------------------------------------------------- inputs
def areas():
    fct = fct_mask(G30)
    cr, ids = council_raster(G30)
    prim = np.isin(cr, [i for i, n in ids.items() if n in PRIMARY]) & fct
    streams = np.nan_to_num(read(FL / "streams_25km2.tif"), nan=0) > 0
    dist = ndimage.distance_transform_edt(~streams) * G30.res
    return {"primary (Gwagwalada, Kwali, Abaji, Kuje)": prim, "FCT": fct,
            "river corridor (<= 2 km of >= 25 km2 streams, primary councils)": prim & (dist <= CORRIDOR_M)}


def water_rules():
    gsw = np.nan_to_num(read(FL / "gsw_occurrence_g30.tif"), nan=0.0)
    perm = gsw > WATER_OCC
    return {"GSW > 50 % removed": perm, "channel removed (GSW > 0 and 60 m)": dilate(gsw > 0, CHANNEL_BUFFER_M) | perm}


def layers():
    return {(name, v): np.nan_to_num(read(FL / f.format(v)), nan=0) > 0 for name, f in LAYERS.items() for v in VARIANTS}


def season_masks(year):
    o = read(CACHE / f"gfm_{year}_observed_days.tif")
    f = read(CACHE / f"gfm_{year}_flooded_days.tif")
    return o, f


# ---------------------------------------------------------------- analysis
def run():
    A, W, Lr = areas(), water_rules(), layers()
    seasons = {y: season_masks(y) for y in SEASONS}
    rows, verdicts, diffs = [], [], []
    for (aname, am) in A.items():
        for wname, wm in W.items():
            land = am & ~wm
            for fdef, kmin in (("flooded >= 1 day", 1), ("flooded >= 2 days", 2)):
                for bname, k in BLOCKS.items():
                    if bname != "2km" and (wname != "GSW > 50 % removed" or kmin != 1):
                        continue
                    blocks = block_ids(G30.shape, k)
                    ab = np.unique(blocks[am])
                    per_season = {}
                    for y, (o, f) in seasons.items():
                        obs = (o >= 1) & land
                        fl = (f >= kmin) & obs
                        per_season[y] = {key: block_counts(fl, obs, lay, blocks)[:, ab] for key, lay in Lr.items()}
                    pooled = {key: sum(per_season[y][key] for y in SEASONS) for key in Lr}
                    boots, _ = boot_enrichment(pooled)
                    for key in Lr:
                        lname, v = key
                        for y in list(SEASONS) + ["pooled"]:
                            c = pooled[key] if y == "pooled" else per_season[y][key]
                            tot = c.sum(1)
                            r = {"area": aname, "water_rule": wname, "flooded_definition": fdef, "block": bname,
                                 "layer": lname, "variant": v, "season": str(y),
                                 "flooded_cells": int(tot[0]), "flooded_km2": round(tot[0] * 9e-4, 3),
                                 "flooded_blocks": int((c[0] > 0).sum()), "observed_land_km2": round(tot[2] * 9e-4, 1),
                                 "share_flooded_in_layer": tot[1] / tot[0] if tot[0] else np.nan,
                                 "share_land_in_layer": tot[3] / tot[2] if tot[2] else np.nan,
                                 "enrichment": enrichment(tot),
                                 "capture": tot[1] / tot[3] if tot[3] else np.nan}
                            if y == "pooled":
                                r["boot_lo"], r["boot_hi"] = interval(boots[key])
                            rows.append(r)
                    if bname == "2km" and kmin == 1:
                        for v in VARIANTS:
                            d = boots[("fluvial alone", v)] - boots[("pluvial alone", v)]
                            ef = enrichment(pooled[("fluvial alone", v)].sum(1))
                            ep = enrichment(pooled[("pluvial alone", v)].sum(1))
                            lo, hi = interval(d)
                            diffs.append({"area": aname, "water_rule": wname, "variant": v, "fluvial": ef, "pluvial": ep,
                                          "difference": ef - ep, "boot_lo": lo, "boot_hi": hi})
    res = pd.DataFrame(rows)
    return res, pd.DataFrame(diffs)


def verdict_table(res):
    main = res[(res.area.str.startswith("primary")) & (res.water_rule == "GSW > 50 % removed") &
               (res.flooded_definition == "flooded >= 1 day") & (res.block == "2km") & (res.season == "pooled")]
    rows = []
    for lname in LAYERS:
        m = main[(main.layer == lname) & (main.variant == "central")].iloc[0]
        v = verdict(m.enrichment, m.boot_lo, m.boot_hi, m.flooded_cells, m.flooded_blocks)
        side = (lambda e: "above 1" if e > 1 else "below 1")(m.enrichment) if np.isfinite(m.enrichment) else "n/a"

        def same(df):
            e = df.enrichment.to_numpy(float)
            return bool(np.isfinite(m.enrichment) and len(e) and np.all(np.isfinite(e)) and
                        np.all((e > 1) == (m.enrichment > 1)))
        q = res[(res.layer == lname) & (res.season == "pooled")]
        checks = {
            "low and high variants": q[q.area.str.startswith("primary") & (q.water_rule == "GSW > 50 % removed") &
                                       (q.flooded_definition == "flooded >= 1 day") & (q.block == "2km")],
            "flooded on >= 2 days": q[q.area.str.startswith("primary") & (q.water_rule == "GSW > 50 % removed") &
                                      (q.flooded_definition == "flooded >= 2 days") & (q.variant == "central")],
            "5 km blocks": q[q.area.str.startswith("primary") & (q.block == "5km") & (q.variant == "central")],
            "FCT": q[(q.area == "FCT") & (q.water_rule == "GSW > 50 % removed") & (q.flooded_definition == "flooded >= 1 day")
                     & (q.block == "2km") & (q.variant == "central")],
            "river corridor": q[q.area.str.startswith("river") & (q.water_rule == "GSW > 50 % removed") &
                                (q.flooded_definition == "flooded >= 1 day") & (q.block == "2km") & (q.variant == "central")],
            "channel removed": q[q.area.str.startswith("primary") & q.water_rule.str.startswith("channel") &
                                 (q.flooded_definition == "flooded >= 1 day") & (q.variant == "central")],
        }
        b5 = checks["5 km blocks"]
        rows.append({"layer": lname, "max_possible_enrichment": 1 / m.share_land_in_layer, "flooded_km2": m.flooded_km2, "flooded_cells": m.flooded_cells,
                     "flooded_blocks": m.flooded_blocks, "share_flooded_in_layer": m.share_flooded_in_layer,
                     "share_land_in_layer": m.share_land_in_layer, "enrichment": m.enrichment,
                     "boot_lo": m.boot_lo, "boot_hi": m.boot_hi,
                     "boot5_lo": b5.boot_lo.iloc[0] if len(b5) else np.nan,
                     "boot5_hi": b5.boot_hi.iloc[0] if len(b5) else np.nan,
                     "verdict": v, "direction": side,
                     **{f"holds_{k.replace(' ', '_').replace('>=', 'ge').replace('=', '')}": same(df) for k, df in checks.items()},
                     "enrichment_low": checks["low and high variants"].set_index("variant").enrichment.get("low", np.nan),
                     "enrichment_high": checks["low and high variants"].set_index("variant").enrichment.get("high", np.nan),
                     "enrichment_2days": checks["flooded on >= 2 days"].enrichment.iloc[0],
                     "enrichment_fct": checks["FCT"].enrichment.iloc[0],
                     "enrichment_corridor": checks["river corridor"].enrichment.iloc[0],
                     "enrichment_channel_removed": checks["channel removed"].enrichment.iloc[0]})
    return pd.DataFrame(rows)


def seasons_table(items, days, A):
    rows = []
    prim = A["primary (Gwagwalada, Kwali, Abaji, Kuje)"]
    fct = A["FCT"]
    perm = water_rules()["GSW > 50 % removed"]
    for y in SEASONS:
        o, f = season_masks(y)
        it = items[items.window == f"season {y}"]
        rows.append({"season": y, "gfm_items": len(it), "items_without_exclusion_mask": int((~it.usable).sum()),
                     "acquisition_days": it.date.nunique(),
                     "days_read": int(days[days.date.isin(it.date) & (days.items_read > 0)].date.nunique()),
                     "days_observing_fct": int(days[days.date.isin(it.date) & (days.observed_km2 > 0)].date.nunique()),
                     "fct_land_observed_km2": round(((o >= 1) & fct & ~perm).sum() * 9e-4, 1),
                     "fct_land_km2": round((fct & ~perm).sum() * 9e-4, 1),
                     "fct_flooded_km2": round(((f >= 1) & fct & ~perm).sum() * 9e-4, 3),
                     "primary_land_observed_km2": round(((o >= 1) & prim & ~perm).sum() * 9e-4, 1),
                     "primary_flooded_km2": round(((f >= 1) & prim & ~perm).sum() * 9e-4, 3),
                     "primary_flooded_2days_km2": round(((f >= 2) & prim & ~perm).sum() * 9e-4, 3)})
    return pd.DataFrame(rows)


def events_table(items, A):
    from src.s32_flood_events import kept_events
    ev = kept_events()
    zone = np.nan_to_num(read(FL / LAYERS["flood v2 (fluvial or pluvial)"].format("central")), nan=0) > 0
    perm = water_rules()["GSW > 50 % removed"]
    rows = []
    from src.s42_gfm import event_windows
    for e, _, _ in event_windows(ev):
        g = items[items.window == f"event {e}"]
        pts = ev[ev.event_id == e]
        near = np.zeros(G30.shape, bool)
        col = np.floor((pts.x.to_numpy() - G30.xmin) / G30.res).astype(int)
        row = np.floor((G30.ymax - pts.y.to_numpy()) / G30.res).astype(int)
        ok = (row >= 0) & (row < G30.height) & (col >= 0) & (col < G30.width)
        near[row[ok], col[ok]] = True
        near = ndimage.distance_transform_edt(~near) * G30.res <= EVENT_RADIUS_M
        obs = np.zeros(G30.shape, bool)
        fl = np.zeros(G30.shape, bool)
        dates = sorted(g[g.usable].date.unique()) if len(g) else []
        for d in dates:
            if day_file(d).exists():
                o, f = load_day(d)
                obs |= o
                fl |= f
        m = near & ~perm
        rows.append({"event_id": e, "event_date": str(pts.event_date.iloc[0]), "places": len(pts),
                     "councils": "; ".join(sorted(set(pts.area_council.fillna("")))),
                     "acquisition_dates": "; ".join(dates) or "none (no GFM acquisition in the window)",
                     "land_within_2km_km2": round(m.sum() * 9e-4, 2),
                     "observed_within_2km_km2": round((obs & m).sum() * 9e-4, 2),
                     "flooded_within_2km_cells": int((fl & obs & m).sum()),
                     "flooded_in_flood_v2_cells": int((fl & obs & m & zone).sum()),
                     "observed_share_in_flood_v2": round(float((obs & m & zone).sum() / max((obs & m).sum(), 1)), 3)})
    return pd.DataFrame(rows).sort_values("event_date")


def best_day(items, A):
    """The acquisition day with the most flooded land in the primary area (for the figure)."""
    prim = A["primary (Gwagwalada, Kwali, Abaji, Kuje)"]
    perm = water_rules()["GSW > 50 % removed"]
    best = None
    for d in sorted(items[items.window.str.startswith("season") & items.usable].date.unique()):
        if not day_file(d).exists():
            continue
        o, f = load_day(d)
        n = int((f & prim & ~perm).sum())
        if best is None or n > best[1]:
            best = (d, n, round(float((o & prim & ~perm).sum() * 9e-4), 1))
    return pd.DataFrame([{"date": best[0], "primary_flooded_cells": best[1], "primary_flooded_km2": round(best[1] * 9e-4, 3),
                          "primary_observed_km2": best[2]}])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = pd.read_csv(OUT / "gfm_items.csv")
    days = pd.read_csv(OUT / "gfm_days.csv")
    A = areas()
    res, diffs = run()
    res.to_csv(OUT / "satellite_results.csv", index=False)
    diffs.to_csv(OUT / "satellite_fluvial_minus_pluvial.csv", index=False)
    vt = verdict_table(res)
    vt.to_csv(OUT / "satellite_verdict.csv", index=False)
    st = seasons_table(items, days, A)
    st.to_csv(OUT / "satellite_seasons.csv", index=False)
    et = events_table(items, A)
    et.to_csv(OUT / "satellite_events.csv", index=False)
    bd = best_day(items, A)
    bd.to_csv(OUT / "satellite_best_day.csv", index=False)
    from src.s42_gfm import write_notice
    write_notice()
    pd.set_option("display.width", 250)
    print(st.to_string())
    print(vt.T.to_string())
    print(diffs.to_string())
    print(et.to_string())
    print(bd.to_string())


if __name__ == "__main__":
    main()

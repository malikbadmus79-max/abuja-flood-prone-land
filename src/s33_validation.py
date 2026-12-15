"""Phase 4 steps 2-4: test the flood map (flood score v2, zone = score >= 0.5) against the reported flood events.

Test unit: one row of data/processed/flood_events.csv (a place in an event). Ward-level rows are kept in the log but not
tested (a ward is too large to test). An exact-point row is a hit if its own 100 m cell is in the zone; a street or
neighbourhood row is a hit if any zone cell lies within the buffer (250 m main, 100 m and 500 m variants).

Comparators, computed with the same rule (same buffer, same mix of precision classes as the tested rows):
- settled share: share of settled 100 m cells in the FCT whose centre would count as a hit (area-weighted);
- random baseline: 10,000 random points on settled land, drawn in proportion to population (GHS-POP and WorldPop
  separately), each placed uniformly inside its 100 m cell.
lift = hit rate / settled share; lift_pop = hit rate / random-baseline hit rate.
95 % intervals: bootstrap (10,000 resamples of the event rows; of the random points for the baseline; seed 42).
Variants: flood low / central / high x buffer 100 / 250 / 500 m x all rows / unique places (one row per geocoded point)
x without / with the places used in tuning. Headline: central, 250 m, all rows, WITHOUT tuning places.
A result is called robust if lift > 1 in every variant (also reported: lower 95 % bound > 1 in every variant).
Outputs in data/processed/validation/.
"""
import hashlib

import numpy as np
import pandas as pd
from scipy.ndimage import distance_transform_edt, maximum_filter

from src.config import PROCESSED
from src.grid import G30, G100, read
from src.s28_exposure import FL, PRODUCTS, SCORE_MIN, VARIANTS, layers, near_mask, sample, wilson

OUT = PROCESSED / "validation"
BUFFERS = (100, 250, 500)
MAIN_BUFFER = 250
MAIN_VARIANT = "central"
TESTABLE = ("exact point", "street", "neighbourhood")
N_RANDOM = 10_000
N_BOOT = 10_000
SEED = 42


# ---------------------------------------------------------------- generic helpers (tested)
def radius_for(precision, buffer_m):
    """Search radius (m) for a row: 0 for an exact point, else the buffer."""
    return 0.0 if precision == "exact point" else float(buffer_m)


def hits(zone, x, y, radii, grid=G100):
    """Hit flag per point: any zone cell within the point's own radius."""
    x, y, radii = np.asarray(x, float), np.asarray(y, float), np.asarray(radii, float)
    out = np.zeros(len(x), bool)
    for r in np.unique(radii):
        m = radii == r
        out[m] = near_mask(zone, x[m], y[m], grid, r)
    return out


def mixed_share(zone, where, weights_by_radius, grid=G100):
    """Share of `where` cells that count as hits, mixing radii by the tested rows' precision mix
    (weights_by_radius: {radius: share of rows})."""
    return float(sum(w * share_at(zone, where, r, grid) for r, w in weights_by_radius.items()))


_SHARE_CACHE = {}


def share_at(zone, where, radius, grid=G100):
    """Share of `where` cells whose centre has a zone cell within `radius` (cached)."""
    key = (hashlib.md5(np.packbits(zone).tobytes()).hexdigest(), hashlib.md5(np.packbits(where).tobytes()).hexdigest(),
           float(radius), grid.res)
    if key not in _SHARE_CACHE:
        rr, cc = np.nonzero(where)
        x = grid.xmin + (cc + 0.5) * grid.res
        y = grid.ymax - (rr + 0.5) * grid.res
        _SHARE_CACHE[key] = float(near_mask(zone, x, y, grid, radius).mean())
    return _SHARE_CACHE[key]


def random_points(weight, where, n, rng, grid=G100):
    """n points drawn on `where` cells with probability proportional to `weight`, placed uniformly inside the cell."""
    w = np.where(where, np.clip(weight, 0, None), 0.0).ravel()
    idx = rng.choice(w.size, size=n, p=w / w.sum())
    rr, cc = np.divmod(idx, grid.width)
    x = grid.xmin + (cc + rng.random(n)) * grid.res
    y = grid.ymax - (rr + rng.random(n)) * grid.res
    return x, y


def boot_mean(flags, n_boot, rng):
    """Bootstrap distribution of the mean of a 0/1 vector. Resampling n values with replacement from a 0/1 vector gives
    a Binomial(n, observed rate) count, so the bootstrap is drawn directly from that distribution (identical, and fast)."""
    flags = np.asarray(flags, float)
    if len(flags) == 0:
        return np.full(n_boot, np.nan)
    return rng.binomial(len(flags), flags.mean(), size=n_boot) / len(flags)


def ci(dist):
    d = np.asarray(dist, float)
    d = d[np.isfinite(d)]
    return (np.nan, np.nan) if not len(d) else (float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5)))


def disk_max(arr, radius, grid=G100):
    """Maximum of `arr` over cells whose centre lies within `radius` of each cell centre (radius 0: the cell itself)."""
    k = int(radius // grid.res)
    if k == 0:
        return arr.copy()
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    return maximum_filter(arr, footprint=(np.hypot(xx, yy) * grid.res <= radius), mode="constant", cval=0)


def auc(event_vals, random_vals):
    """P(event value > random value) + 0.5 P(tie): 0.5 = no better than random, 1 = every event ranks above."""
    e = np.asarray(event_vals, float)
    r = np.sort(np.asarray(random_vals, float))
    below = np.searchsorted(r, e, side="left")
    ties = np.searchsorted(r, e, side="right") - below
    return float(((below + 0.5 * ties) / len(r)).mean())


def unique_places(df):
    """One row per geocoded point (the first in time)."""
    return df.sort_values("row_id").drop_duplicates(["x", "y"])


def distance_to_zone(zone, grid=G100):
    """Distance (m) from each cell centre to the nearest zone cell centre."""
    return distance_transform_edt(~zone) * grid.res


def miss_reason(row):
    """Likely reason for a miss, from the row's own evidence (first matching rule)."""
    cause = str(row.get("reported_cause", "")).lower()
    reasons = []
    if any(w in cause for w in ("drain", "culvert", "canal")):
        reasons.append("drainage (blocked or undersized drains / culverts), a pluvial process finer than the map")
    if any(w in cause for w in ("waterway", "construction", "built on", "illegal development")):
        reasons.append("construction on or along waterways")
    note = str(row["geocode_note"])
    if row["geocode_method"] == "osm" and "District" in note:
        reasons.append("geocoded to a district centre; the flooded spot within the district is unknown (geocoding)")
    elif "Basic Estate" in note:
        reasons.append("geocoded to Basic Estate, Lokogoma (the Phase 1b point); the flooded estates lie along the "
                       "stream, location within Lokogoma unknown (geocoding)")
    elif row["geocode_method"] == "grid3":
        reasons.append("geocoded to the village's school / clinic, which may sit away from the flooded stream bank (geocoding)")
    if row["dist_zone_m"] <= 2 * row["radius_m"]:
        reasons.append(f"near miss: zone cell {row['dist_zone_m']:.0f} m away")
    if row["precision"] == "street":
        reasons.append("street-level flooding (road surface / underpass) the map does not model")
    return "; ".join(reasons) if reasons else "no stated cause; possibly local drainage or geocoding error"


# ---------------------------------------------------------------- main analysis
def load():
    ev = pd.read_csv(PROCESSED / "flood_events.csv")
    L = layers()
    zones = {v: L["fs"][v] >= SCORE_MIN for v in VARIANTS}
    settled = L["settled"] & L["fct"]
    return ev, L, zones, settled


def tag_events(ev, zones):
    """Per-row hit flags for every flood variant and buffer, plus layer flags and distances (main variant)."""
    ev = ev.copy()
    for v in VARIANTS:
        for b in BUFFERS:
            radii = [radius_for(p, b) for p in ev["precision"]]
            ev[f"hit_{v}_{b}"] = hits(zones[v], ev.x, ev.y, radii)
    ev["testable"] = ev["precision"].isin(TESTABLE)
    ev["radius_m"] = [radius_for(p, MAIN_BUFFER) for p in ev["precision"]]
    # which layer caught it (30 m zones, central, main buffer); Aqueduct RP100 (100 m) for reference
    for name, f in [("fluvial", f"zone_fluvial_fabdem_{MAIN_VARIANT}_g30.tif"), ("pluvial", f"zone_pluvial_{MAIN_VARIANT}_g30.tif")]:
        z = read(FL / f) == 1
        ev[f"layer_{name}"] = hits(z, ev.x, ev.y, ev.radius_m, grid=G30)
    aq = np.nan_to_num(read(FL / "aqueduct_rp100_baseline_g100.tif"), nan=0) > 0
    ev["layer_aqueduct_rp100"] = hits(aq, ev.x, ev.y, ev.radius_m)
    ev["caught_by"] = np.select([ev.layer_fluvial & ev.layer_pluvial, ev.layer_fluvial, ev.layer_pluvial],
                                ["both", "fluvial only", "pluvial only"], "neither")
    d = distance_to_zone(zones[MAIN_VARIANT])
    ev["dist_zone_m"] = sample(d, ev.x, ev.y, G100)
    ev["flood_score_at_point"] = sample(np.nan_to_num(read(FL / f"flood_score_v2_{MAIN_VARIANT}_g100.tif"), nan=0), ev.x, ev.y, G100)
    hand = read(FL / "hand_fabdem_1km2.tif")
    ev["hand_m_at_point"] = sample(hand, ev.x, ev.y, G30)
    return ev


def subsets(ev):
    t = ev[ev.testable]
    yield "without tuning", "all rows", t[~t.used_in_tuning]
    yield "without tuning", "unique places", unique_places(t[~t.used_in_tuning])
    yield "with tuning", "all rows", t
    yield "with tuning", "unique places", unique_places(t)


def summary(ev, L, zones, settled, rng):
    rows, rand_rows = [], []
    for v in VARIANTS:
        for b in BUFFERS:
            for tuning, unit, d in subsets(ev):
                mix = d["precision"].map(lambda p: radius_for(p, b)).value_counts(normalize=True).to_dict()
                share = mixed_share(zones[v], settled, mix)
                h = d[f"hit_{v}_{b}"].to_numpy()
                bh = boot_mean(h, N_BOOT, rng)
                r = {"flood_variant": v, "buffer_m": b, "tuning_places": tuning, "unit": unit, "n": len(h), "hits": int(h.sum()),
                     "hit_rate": h.mean(), "hit_lo": ci(bh)[0], "hit_hi": ci(bh)[1], "settled_share": share,
                     "lift": h.mean() / share, "lift_lo": ci(bh / share)[0], "lift_hi": ci(bh / share)[1]}
                for prod, pop in L["pops"].items():
                    key = "ghs" if prod.startswith("GHS") else "wp"
                    rx, ry = random_points(pop, settled, N_RANDOM, np.random.default_rng([SEED, 1 if key == "ghs" else 2, b]))
                    rh = hits(zones[v], rx, ry, [radius_for(p, b) for p in rng.choice(d["precision"].to_numpy(), N_RANDOM)])
                    br = boot_mean(rh, N_BOOT, rng)
                    r |= {f"random_{key}": rh.mean(), f"random_{key}_lo": ci(br)[0], f"random_{key}_hi": ci(br)[1],
                          f"lift_pop_{key}": h.mean() / rh.mean(), f"lift_pop_{key}_lo": ci(bh / br)[0],
                          f"lift_pop_{key}_hi": ci(bh / br)[1]}
                rows.append(r)
    return pd.DataFrame(rows)


def score_auc(ev, L, settled, rng):
    """Supplement without a threshold: does the flood score (max within 0 / 100 / 250 m) rank event places above
    population-weighted random settled points? AUC with a bootstrap interval over events."""
    rows = []
    for v in VARIANTS:
        score = np.nan_to_num(read(FL / f"flood_score_v2_{v}_g100.tif"), nan=0.0)
        for r in (0, 100, 250):
            sm = disk_max(score, r)
            for tuning, unit, d in subsets(ev):
                if unit != "all rows":
                    continue
                e = sample(sm, d.x, d.y, G100)
                for prod, pop in L["pops"].items():
                    key = "ghs" if prod.startswith("GHS") else "wp"
                    rx, ry = random_points(pop, settled, N_RANDOM, np.random.default_rng([SEED, 1 if key == "ghs" else 2, 7]))
                    rv = sample(sm, rx, ry, G100)
                    b = [auc(e[rng.integers(0, len(e), len(e))], rv) for _ in range(2000)]
                    rows.append({"flood_variant": v, "radius_m": r, "tuning_places": tuning, "product": key, "n": len(e),
                                 "event_mean_score": e.mean(), "random_mean_score": rv.mean(), "auc": auc(e, rv),
                                 "auc_lo": ci(b)[0], "auc_hi": ci(b)[1]})
    return pd.DataFrame(rows)


def robustness(s):
    out = []
    for tuning in ("without tuning", "with tuning"):
        d = s[s.tuning_places == tuning]
        for m in ("lift", "lift_pop_ghs", "lift_pop_wp"):
            out.append({"tuning_places": tuning, "measure": m, "variants": len(d), "min": d[m].min(), "max": d[m].max(),
                        "variants_above_1": int((d[m] > 1).sum()), "variants_lower_bound_above_1": int((d[f"{m}_lo"] > 1).sum()),
                        "robust_point_estimate": bool((d[m] > 1).all()), "robust_lower_bound": bool((d[f"{m}_lo"] > 1).all())})
    return pd.DataFrame(out)


def breakdown(ev, col, zones, settled, L, tuning=False):
    """Hit rate (central, 250 m, all rows) by group, with Wilson 95 % interval and the group's own settled share."""
    t = ev[ev.testable & (ev.used_in_tuning == tuning if not tuning else True)]
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"
    rows = []
    for g, d in t.groupby(col):
        where = settled
        if col == "area_council":
            ids = {n: i for i, n in L["ids"].items()}
            where = settled & (L["cr"] == ids[g])
        mix = d["precision"].map(lambda p: radius_for(p, MAIN_BUFFER)).value_counts(normalize=True).to_dict()
        share = mixed_share(zones[MAIN_VARIANT], where, mix)
        k, n = int(d[hcol].sum()), len(d)
        lo, hi = wilson(k, n)
        rows.append({col: g, "tuning_places": "with tuning" if tuning else "without tuning", "n": n, "hits": k,
                     "hit_rate": k / n, "hit_lo": lo, "hit_hi": hi, "settled_share": share, "lift": (k / n) / share if share else np.nan})
    return pd.DataFrame(rows)


def layer_table(ev):
    """Which 30 m layer lies within the buffer, for hits and for misses separately (central, main buffer)."""
    t = ev[ev.testable]
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"
    rows = []
    for tuning, d in (("without tuning", t[~t.used_in_tuning]), ("with tuning", t)):
        for outcome, g in (("hit", d[d[hcol]]), ("miss", d[~d[hcol]])):
            for c in ("fluvial only", "pluvial only", "both", "neither"):
                rows.append({"tuning_places": tuning, "outcome": outcome, "layer_within_buffer": c, "n": int((g.caught_by == c).sum())})
            rows.append({"tuning_places": tuning, "outcome": outcome, "layer_within_buffer": "Aqueduct RP100 (reference)",
                         "n": int(g.layer_aqueduct_rp100.sum())})
    return pd.DataFrame(rows)


def misses(ev):
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"
    m = ev[ev.testable & ~ev[hcol]].copy()
    m["hit_at_500m"] = m[f"hit_{MAIN_VARIANT}_500"]
    m["hit_high_variant"] = m[f"hit_high_{MAIN_BUFFER}"]
    m["likely_reason"] = m.apply(miss_reason, axis=1)
    return m[["row_id", "event_id", "event_date", "place_as_reported", "area_council", "precision", "used_in_tuning",
              "geocode_note", "dist_zone_m", "flood_score_at_point", "hand_m_at_point", "hit_at_500m", "hit_high_variant",
              "reported_cause", "likely_reason"]]


def ward_rows(ev):
    """Ward-level rows (not tested): the flood-zone share of the ward's settled land, for context."""
    return ev[ev.precision == "ward"][["row_id", "event_id", "event_date", "place_as_reported", "area_council", "used_in_tuning"]]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    ev, L, zones, settled = load()
    ev = tag_events(ev, zones)
    ev.to_csv(OUT / "event_hits.csv", index=False)
    s = summary(ev, L, zones, settled, rng)
    s.to_csv(OUT / "validation_summary.csv", index=False)
    robustness(s).to_csv(OUT / "robustness.csv", index=False)
    score_auc(ev, L, settled, rng).to_csv(OUT / "score_auc.csv", index=False)
    pd.concat([breakdown(ev, "area_council", zones, settled, L, t) for t in (False, True)]).to_csv(OUT / "by_council.csv", index=False)
    pd.concat([breakdown(ev, "precision", zones, settled, L, t) for t in (False, True)]).to_csv(OUT / "by_precision.csv", index=False)
    layer_table(ev).to_csv(OUT / "by_layer.csv", index=False)
    misses(ev).to_csv(OUT / "misses.csv", index=False)
    ward_rows(ev).to_csv(OUT / "ward_rows_not_tested.csv", index=False)
    h = s[(s.flood_variant == MAIN_VARIANT) & (s.buffer_m == MAIN_BUFFER) & (s.unit == "all rows")]
    print(h[["tuning_places", "n", "hits", "hit_rate", "settled_share", "lift", "lift_lo", "lift_hi", "random_ghs", "random_wp"]].to_string())
    print(robustness(s).to_string())


if __name__ == "__main__":
    main()

"""Phase 4 steps 2-4 (revised in Phase 4c): test the flood map (flood score v2, zone = score >= 0.5) against the
reported flood events.

Event log: the cleaned log (rows with status 'kept' in data/processed/flood_events.csv; rules R1-R8 in
src/s32_flood_events.py). Ward-level rows are kept in the log but not tested.

Hit rule: an exact-point row is a hit if its own 100 m cell is in the zone; any other row is a hit if any part of a
100 m zone cell lies within the search radius of the point (distance from the point to the cell's square). So with a
250 m radius the centre of the zone cell can be up to 250 + 50 * sqrt(2) = 321 m away (`REACH_EXTRA_M`).
Radii: 100 / 250 / 500 m for every row, and 'main' = 250 m for neighbourhood rows and 100 m for street rows
(Phase 4c: a street row is located to within about 100 m).

Units (Phase 4c): the PRIMARY unit is the event. Each event has weight 1, shared equally among its tested places, so an
event with nine places counts as much as an event with one. Also reported: all rows (each place in each event counts 1)
and unique places (one row per geocoded point).

Comparators, with the same rule and the same weights (same radius mix as the tested rows):
- settled share: share of settled 100 m cells in the FCT whose centre would count as a hit (area-weighted);
- random baseline: 10,000 random points on settled land, drawn in proportion to population (GHS-POP and WorldPop
  separately), each placed uniformly inside its 100 m cell.
lift = hit rate / settled share; lift_pop = hit rate / random-baseline hit rate.

Intervals (Phase 4c): Wilson 95 % intervals for hit rates, with n = number of events for the event unit (an event's hit
share lies in [0, 1], so its variance is at most p(1 - p) and the binomial interval is conservative) and n = rows
otherwise; lift intervals = Wilson bounds / settled share (the settled share comes from ~10^5 cells; its own error is
negligible). Also reported for the event unit: an event-cluster percentile bootstrap (10,000 resamples of events, seed
42). With about a dozen clusters a percentile bootstrap is unstable, so it is shown for comparison only.
Variants: flood low / central / high x radius 100 / 250 / 500 / main x unit x without / with the places used in tuning.
Headline: central, main radius, event unit, WITHOUT tuning places.
Outputs in data/processed/validation/.
"""
import hashlib

import numpy as np
import pandas as pd
from scipy.ndimage import distance_transform_edt, maximum_filter

from src.config import PROCESSED
from src.grid import G30, G100, read
from src.s28_exposure import FL, PRODUCTS, SCORE_MIN, VARIANTS, cell_index, layers, near_mask, sample, wilson
from src.s32_flood_events import kept_events

OUT = PROCESSED / "validation"
BUFFERS = (100, 250, 500, "main")
MAIN_BUFFER = "main"
MAIN_RADIUS = {"exact point": 0.0, "street": 100.0, "neighbourhood": 250.0, "ward": 250.0}  # ward rows are not tested
MAIN_VARIANT = "central"
TESTABLE = ("exact point", "street", "neighbourhood")
UNITS = ("events", "all rows", "unique places")
PRIMARY_UNIT = "events"
N_RANDOM = 10_000
N_BOOT = 10_000
SEED = 42
REACH_EXTRA_M = 50.0 * np.sqrt(2.0)  # half the diagonal of a 100 m cell


# ---------------------------------------------------------------- generic helpers (tested)
def radius_for(precision, buffer_m):
    """Search radius (m) for a row: 0 for an exact point; for buffer 'main' 100 m (street) or 250 m (neighbourhood);
    otherwise the buffer."""
    if precision == "exact point":
        return 0.0
    if buffer_m == "main":
        return MAIN_RADIUS[precision]
    return float(buffer_m)


def buffer_label(b):
    return "main (250 m; street 100 m)" if b == "main" else f"{b} m"


def hits(zone, x, y, radii, grid=G100):
    """Hit flag per point: any zone cell within the point's own radius."""
    x, y, radii = np.asarray(x, float), np.asarray(y, float), np.asarray(radii, float)
    out = np.zeros(len(x), bool)
    for r in np.unique(radii):
        m = radii == r
        out[m] = near_mask(zone, x[m], y[m], grid, r)
    return out


def zone_distances(zone, x, y, grid=G100, max_m=3000.0):
    """Exact distance (m) from each point to the nearest zone cell: to the cell's square ('edge', the quantity the hit
    rule uses) and to the cell's centre. NaN if no zone cell lies within max_m."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    row, col, _ = cell_index(x, y, grid)
    k = int(np.ceil(max_m / grid.res)) + 1
    edge = np.full(len(x), np.inf)
    centre = np.full(len(x), np.inf)
    for i in range(len(x)):
        r0, r1 = max(row[i] - k, 0), min(row[i] + k + 1, grid.height)
        c0, c1 = max(col[i] - k, 0), min(col[i] + k + 1, grid.width)
        rr, cc = np.nonzero(zone[r0:r1, c0:c1])
        if not len(rr):
            continue
        x0 = grid.xmin + (cc + c0) * grid.res
        y1 = grid.ymax - (rr + r0) * grid.res
        dx = np.maximum(np.maximum(x0 - x[i], x[i] - (x0 + grid.res)), 0)
        dy = np.maximum(np.maximum((y1 - grid.res) - y[i], y[i] - y1), 0)
        edge[i] = np.hypot(dx, dy).min()
        centre[i] = np.hypot(x0 + grid.res / 2 - x[i], y1 - grid.res / 2 - y[i]).min()
    edge[edge > max_m] = np.nan
    centre[~np.isfinite(centre)] = np.nan
    return edge, centre


def event_weights(d, unit):
    """Weight per row: 1 / (tested places in the row's event) for the event unit, else 1."""
    if unit == "events":
        return (1.0 / d.groupby("event_id")["row_id"].transform("size")).to_numpy()
    return np.ones(len(d))


def n_units(d, unit):
    return d["event_id"].nunique() if unit == "events" else len(d)


def weighted_rate(flags, w):
    w = np.asarray(w, float)
    return float((np.asarray(flags, float) * w).sum() / w.sum())


def radius_mix(d, b, w):
    """{radius: share of weight} for the rows of d at buffer b."""
    r = d["precision"].map(lambda p: radius_for(p, b)).to_numpy()
    return {float(k): float(w[r == k].sum() / w.sum()) for k in np.unique(r)}


def mixed_share(zone, where, weights_by_radius, grid=G100):
    """Share of `where` cells that count as hits, mixing radii by the tested rows' weights
    (weights_by_radius: {radius: share of weight})."""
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
    """Bootstrap distribution of the mean of a 0/1 vector (drawn directly as Binomial(n, observed rate) / n)."""
    flags = np.asarray(flags, float)
    if len(flags) == 0:
        return np.full(n_boot, np.nan)
    return rng.binomial(len(flags), flags.mean(), size=n_boot) / len(flags)


def cluster_boot_ratio(num, den, n_boot, rng):
    """Event-cluster bootstrap of mean(num) / mean(den) (num, den: one value per event)."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    idx = rng.integers(0, len(num), size=(n_boot, len(num)))
    return num[idx].mean(axis=1) / den[idx].mean(axis=1)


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


def auc_parts(event_vals, random_vals):
    """Per event value: P(event value > random value) + 0.5 P(tie)."""
    e = np.asarray(event_vals, float)
    r = np.sort(np.asarray(random_vals, float))
    below = np.searchsorted(r, e, side="left")
    ties = np.searchsorted(r, e, side="right") - below
    return (below + 0.5 * ties) / len(r)


def auc(event_vals, random_vals, w=None):
    """(Weighted) mean of auc_parts: 0.5 = no better than random, 1 = every event ranks above."""
    a = auc_parts(event_vals, random_vals)
    return float(np.average(a, weights=w))


def auc_event_boot(d, vals, random_vals, n_boot, rng):
    """Event-level AUC (each event weight 1) and its event-cluster bootstrap distribution."""
    a = pd.Series(auc_parts(vals, random_vals), index=d.index).groupby(d["event_id"]).mean().to_numpy()
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    return float(a.mean()), a[idx].mean(axis=1)


def unique_places(df):
    """One row per geocoded point (the first in time)."""
    return df.sort_values("row_id").drop_duplicates(["x", "y"])


def distance_to_zone(zone, grid=G100):
    """Distance (m) from each cell centre to the nearest zone cell centre."""
    return distance_transform_edt(~zone) * grid.res


def geocode_type(row):
    """How precisely the point locates the reported place (from the geocode method and note)."""
    note, m = str(row["geocode_note"]), row["geocode_method"]
    if (m in ("street", "osm_bridge", "mid") or "fuel station" in note or "bus_stop" in note.lower()
            or "landmark withheld" in note):  # Phase 5b: row 61's named spot, withheld (it could identify a person)
        return "street, bridge or named spot"
    if m == "osm" and ("District" in note or "Basic Estate" in note):
        return "district or estate centre"
    if m == "grid3":
        return "village school / clinic proxy"
    if m == "manual":
        return "estate pin"
    return "named place node"


def cause_mention(cause):
    """What the report's stated cause mentions (no interpretation): drainage, river / waterway, both, or none."""
    c = str(cause).lower() if isinstance(cause, str) else ""
    drain = any(w in c for w in ("drain", "culvert", "canal"))
    river = any(w in c for w in ("river", "waterway", "flood plain", "stream"))
    if not c.strip():
        return "no cause stated"
    return "both" if drain and river else "drainage" if drain else "river / waterway" if river else "other (rain only, etc.)"


# ---------------------------------------------------------------- main analysis
def load():
    ev = kept_events()
    L = layers()
    zones = {v: L["fs"][v] >= SCORE_MIN for v in VARIANTS}
    settled = L["settled"] & L["fct"]
    return ev, L, zones, settled


def tag_events(ev, zones, xcol="x", ycol="y"):
    """Per-row hit flags for every flood variant and buffer, plus layer flags and distances (main variant)."""
    ev = ev.copy()
    for v in VARIANTS:
        for b in BUFFERS:
            radii = [radius_for(p, b) for p in ev["precision"]]
            ev[f"hit_{v}_{b}"] = hits(zones[v], ev[xcol], ev[ycol], radii)
    ev["testable"] = ev["precision"].isin(TESTABLE)
    ev["radius_m"] = [radius_for(p, MAIN_BUFFER) for p in ev["precision"]]
    for name, f in [("fluvial", f"zone_fluvial_fabdem_{MAIN_VARIANT}_g30.tif"), ("pluvial", f"zone_pluvial_{MAIN_VARIANT}_g30.tif")]:
        z = read(FL / f) == 1
        ev[f"layer_{name}"] = hits(z, ev[xcol], ev[ycol], ev.radius_m, grid=G30)
    aq = np.nan_to_num(read(FL / "aqueduct_rp100_baseline_g100.tif"), nan=0) > 0
    ev["layer_aqueduct_rp100"] = hits(aq, ev[xcol], ev[ycol], ev.radius_m)
    ev["caught_by"] = np.select([ev.layer_fluvial & ev.layer_pluvial, ev.layer_fluvial, ev.layer_pluvial],
                                ["both", "fluvial only", "pluvial only"], "neither")
    ev["dist_zone_edge_m"], ev["dist_zone_centre_m"] = zone_distances(zones[MAIN_VARIANT], ev[xcol], ev[ycol])
    ev["flood_score_at_point"] = sample(np.nan_to_num(read(FL / f"flood_score_v2_{MAIN_VARIANT}_g100.tif"), nan=0),
                                        ev[xcol], ev[ycol], G100)
    ev["hand_m_at_point"] = sample(read(FL / "hand_fabdem_1km2.tif"), ev[xcol], ev[ycol], G30)
    ev["geocode_type"] = ev.apply(geocode_type, axis=1)
    ev["cause_mention"] = ev["reported_cause"].map(cause_mention)
    return ev


def subsets(ev):
    t = ev[ev.testable]
    for tuning, d in (("without tuning", t[~t.used_in_tuning]), ("with tuning", t)):
        yield tuning, "events", d
        yield tuning, "all rows", d
        yield tuning, "unique places", unique_places(d)


def held_out(ev):
    t = ev[ev.testable]
    return t[~t.used_in_tuning]


def estimate(d, hcol, zone, settled, b, unit, rng=None):
    """Hit rate, settled share, lift with Wilson intervals (and the event-cluster bootstrap for the event unit)."""
    w = event_weights(d, unit)
    h = d[hcol].to_numpy()
    n = n_units(d, unit)
    rate = weighted_rate(h, w)
    share = mixed_share(zone, settled, radius_mix(d, b, w))
    lo, hi = wilson(rate * n, n)
    r = {"n": n, "n_rows": len(d), "n_events": d["event_id"].nunique(), "hits": float((h * w).sum()) if unit == "events" else int(h.sum()),
         "hit_rate": rate, "hit_lo": lo, "hit_hi": hi, "settled_share": share, "lift": rate / share,
         "lift_lo": lo / share, "lift_hi": hi / share, "boot_lift_lo": np.nan, "boot_lift_hi": np.nan}
    if unit == "events" and rng is not None:
        g = d.assign(_h=h * w, _s=[share_at(zone, settled, radius_for(p, b)) * wi for p, wi in zip(d["precision"], w)])
        per = g.groupby("event_id")[["_h", "_s"]].sum()
        r["boot_lift_lo"], r["boot_lift_hi"] = ci(cluster_boot_ratio(per._h, per._s, N_BOOT, rng))
    return r


def summary(ev, L, zones, settled, rng):
    rows = []
    for v in VARIANTS:
        for b in BUFFERS:
            for tuning, unit, d in subsets(ev):
                r = {"flood_variant": v, "buffer_m": b, "tuning_places": tuning, "unit": unit}
                r |= estimate(d, f"hit_{v}_{b}", zones[v], settled, b, unit, rng)
                w = event_weights(d, unit)
                for prod, pop in L["pops"].items():
                    key = "ghs" if prod.startswith("GHS") else "wp"
                    seed = [SEED, 1 if key == "ghs" else 2, 999 if b == "main" else b]
                    rx, ry = random_points(pop, settled, N_RANDOM, np.random.default_rng(seed))
                    prec = rng.choice(d["precision"].to_numpy(), N_RANDOM, p=w / w.sum())
                    rh = hits(zones[v], rx, ry, [radius_for(p, b) for p in prec])
                    rr = rh.mean()
                    r |= {f"random_{key}": rr, f"lift_pop_{key}": r["hit_rate"] / rr,
                          f"lift_pop_{key}_lo": r["hit_lo"] / rr, f"lift_pop_{key}_hi": r["hit_hi"] / rr}
                rows.append(r)
    return pd.DataFrame(rows)


def score_auc(ev, L, settled, rng):
    """Supplement without a threshold: does the flood score (max within 0 / 100 / 250 m) rank event places above
    population-weighted random settled points? Event-level AUC (each event weight 1) with an event-cluster bootstrap."""
    rows = []
    d = held_out(ev)
    for v in VARIANTS:
        score = np.nan_to_num(read(FL / f"flood_score_v2_{v}_g100.tif"), nan=0.0)
        for r in (0, 100, 250):
            sm = disk_max(score, r)
            e = sample(sm, d.x, d.y, G100)
            for prod, pop in L["pops"].items():
                key = "ghs" if prod.startswith("GHS") else "wp"
                rx, ry = random_points(pop, settled, N_RANDOM, np.random.default_rng([SEED, 1 if key == "ghs" else 2, 7]))
                rv = sample(sm, rx, ry, G100)
                a, bs = auc_event_boot(d, e, rv, 2000, rng)
                rows.append({"flood_variant": v, "radius_m": r, "tuning_places": "without tuning", "product": key,
                             "n_events": d.event_id.nunique(), "n_rows": len(d), "event_mean_score": e.mean(),
                             "random_mean_score": rv.mean(), "auc": a, "auc_lo": ci(bs)[0], "auc_hi": ci(bs)[1],
                             "auc_rows": auc(e, rv)})
    return pd.DataFrame(rows)


def robustness(s):
    out = []
    d0 = s[s.tuning_places == "without tuning"]
    for unit in ("events", "all rows"):
        d = d0[d0.unit == unit]
        for m in ("lift", "lift_pop_ghs", "lift_pop_wp"):
            out.append({"unit": unit, "measure": m, "variants": len(d), "min": d[m].min(), "max": d[m].max(),
                        "variants_above_1": int((d[m] > 1).sum()), "variants_lower_bound_above_1": int((d[f"{m}_lo"] > 1).sum()),
                        "robust_point_estimate": bool((d[m] > 1).all()), "robust_lower_bound": bool((d[f"{m}_lo"] > 1).all())})
    return pd.DataFrame(out)


def breakdown(ev, col, zones, settled, L):
    """Hit rate (central, main radius, held-out rows) by group: Wilson interval over rows, the number of events, and
    the group's own settled share."""
    t = held_out(ev)
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"
    rows = []
    for g, d in t.groupby(col):
        where = settled
        if col == "area_council":
            ids = {n: i for i, n in L["ids"].items()}
            where = settled & (L["cr"] == ids[g])
        share = mixed_share(zones[MAIN_VARIANT], where, radius_mix(d, MAIN_BUFFER, np.ones(len(d))))
        k, n = int(d[hcol].sum()), len(d)
        lo, hi = wilson(k, n)
        rows.append({col: g, "n_rows": n, "n_events": d.event_id.nunique(), "hits": k, "hit_rate": k / n, "hit_lo": lo,
                     "hit_hi": hi, "settled_share": share, "lift": (k / n) / share if share else np.nan,
                     "p_all_hit_by_chance": share ** n if k == n else np.nan})
    return pd.DataFrame(rows)


def layer_table(ev):
    """Which 30 m layer lies within the radius, for hits and for misses separately (central, main radius)."""
    d = held_out(ev)
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"
    rows = []
    for outcome, g in (("hit", d[d[hcol]]), ("miss", d[~d[hcol]])):
        for c in ("fluvial only", "pluvial only", "both", "neither"):
            rows.append({"outcome": outcome, "layer_within_buffer": c, "n": int((g.caught_by == c).sum())})
        rows.append({"outcome": outcome, "layer_within_buffer": "Aqueduct RP100 (reference)", "n": int(g.layer_aqueduct_rp100.sum())})
    return pd.DataFrame(rows)


def misses(ev):
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"
    m = ev[ev.testable & ~ev[hcol]].copy()
    m["hit_at_500m"] = m[f"hit_{MAIN_VARIANT}_500"]
    m["hit_high_variant"] = m[f"hit_high_{MAIN_BUFFER}"]
    m["reported_cause"] = m["reported_cause"].fillna("")
    return m[["row_id", "event_id", "event_date", "place_as_reported", "area_council", "precision", "used_in_tuning",
              "geocode_type", "geocode_note", "radius_m", "dist_zone_edge_m", "dist_zone_centre_m", "flood_score_at_point",
              "hand_m_at_point", "hit_at_500m", "hit_high_variant", "reported_cause", "cause_mention"]]


def reach(ev):
    """The real reach of the hit rule: distances of hits and misses to the nearest zone cell (edge and centre)."""
    d = held_out(ev)
    rows = []
    for b in (100, 250, 500, "main"):
        h = d[f"hit_{MAIN_VARIANT}_{b}"]
        rad = d["precision"].map(lambda p: radius_for(p, b))
        rows.append({"buffer_m": b, "hits": int(h.sum()), "max_edge_m_of_hits": d.loc[h, "dist_zone_edge_m"].max(),
                     "max_centre_m_of_hits": d.loc[h, "dist_zone_centre_m"].max(),
                     "hits_with_centre_beyond_radius": int((h & (d.dist_zone_centre_m > rad)).sum()),
                     "centre_reach_limit_m": (rad + REACH_EXTRA_M).max()})
    return pd.DataFrame(rows)


def snap_sensitivity(ev, zones, settled):
    """Sensitivity (not the headline): places named by a bridge / culvert / river crossing snapped to the crossing."""
    t = tag_events(ev, zones, "x_snap", "y_snap")
    rows = []
    for label, e in (("as geocoded", ev), ("snapped to crossing", t)):
        d = held_out(e)
        for unit in ("events", "all rows"):
            r = {"geocode": label, "unit": unit, "rows_snapped": int((d.snap_note.fillna("").str.startswith("nearest")).sum())}
            r |= estimate(d, f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}", zones[MAIN_VARIANT], settled, MAIN_BUFFER, unit)
            rows.append(r)
    moved = held_out(t)[held_out(t).snap_note.fillna("").str.startswith("nearest")]
    base = held_out(ev).set_index("row_id")[f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"]
    detail = moved[["row_id", "place_as_reported", "snap_note"]].assign(
        hit_as_geocoded=moved.row_id.map(base).to_numpy(), hit_snapped=moved[f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"].to_numpy())
    return pd.DataFrame(rows), detail


def threshold_free(ev, L, settled, zones):
    """Event places (with event weights) and population-weighted settled controls: HAND at the point and distance to
    the nearest zone cell. Controls are summarised as weighted quantiles (0.5 % steps) for the figure."""
    d = held_out(ev)
    ev_t = d[["row_id", "event_id", "place_as_reported", "hand_m_at_point", "dist_zone_edge_m"]].assign(
        weight=event_weights(d, "events") / d.event_id.nunique())
    rx, ry = random_points(L["pops"][next(k for k in L["pops"] if k.startswith("GHS"))], settled, N_RANDOM,
                           np.random.default_rng([SEED, 1, 7]))
    hand = sample(read(FL / "hand_fabdem_1km2.tif"), rx, ry, G30)
    dist = zone_distances(zones[MAIN_VARIANT], rx, ry)[0]  # same measure as the event places (point to zone cell)
    dist = np.where(np.isnan(dist), 1e6, dist)
    qs = np.arange(0, 100.5, 0.5)
    ctrl = pd.DataFrame({"quantile_pct": qs, "hand_m": np.nanpercentile(hand, qs), "dist_zone_m": np.nanpercentile(dist, qs)})
    rng = np.random.default_rng([SEED, 9])
    rows = []
    for measure, e, c in (("-HAND at point", -d.hand_m_at_point.to_numpy(), -hand),
                          ("-distance to zone", -d.dist_zone_edge_m.fillna(1e6).to_numpy(), -dist)):
        ok = np.isfinite(c)
        a, bs = auc_event_boot(d, np.nan_to_num(e, nan=-1e6), c[ok], N_BOOT, rng)
        rows.append({"measure": measure, "n_events": d.event_id.nunique(), "n_rows": len(d), "auc_events": a,
                     "auc_lo": ci(bs)[0], "auc_hi": ci(bs)[1], "auc_rows": auc(np.nan_to_num(e, nan=-1e6), c[ok])})
    return ev_t, ctrl, pd.DataFrame(rows)


def ward_rows(ev):
    """Ward-level rows (not tested)."""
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
    breakdown(ev, "area_council", zones, settled, L).to_csv(OUT / "by_council.csv", index=False)
    breakdown(ev, "precision", zones, settled, L).to_csv(OUT / "by_precision.csv", index=False)
    breakdown(ev, "geocode_type", zones, settled, L).to_csv(OUT / "by_geocode_type.csv", index=False)
    layer_table(ev).to_csv(OUT / "by_layer.csv", index=False)
    misses(ev).to_csv(OUT / "misses.csv", index=False)
    reach(ev).to_csv(OUT / "reach.csv", index=False)
    sn, sd = snap_sensitivity(ev, zones, settled)
    sn.to_csv(OUT / "snap_sensitivity.csv", index=False)
    sd.to_csv(OUT / "snap_rows.csv", index=False)
    et, ct, ta = threshold_free(ev, L, settled, zones)
    et.to_csv(OUT / "threshold_free_events.csv", index=False)
    ct.to_csv(OUT / "threshold_free_controls.csv", index=False)
    ta.to_csv(OUT / "threshold_free_auc.csv", index=False)
    ward_rows(ev).to_csv(OUT / "ward_rows_not_tested.csv", index=False)
    h = s[(s.flood_variant == MAIN_VARIANT) & (s.buffer_m.astype(str) == MAIN_BUFFER) & (s.tuning_places == "without tuning")]
    pd.set_option("display.width", 250)
    print(h[["unit", "n", "n_rows", "n_events", "hits", "hit_rate", "hit_lo", "hit_hi", "settled_share", "lift", "lift_lo",
             "lift_hi", "boot_lift_lo", "boot_lift_hi", "random_ghs"]].round(3).to_string())
    print(robustness(s).to_string())
    print(reach(ev).to_string())
    print(sn.round(3).to_string())
    print(ta.round(3).to_string())


if __name__ == "__main__":
    main()

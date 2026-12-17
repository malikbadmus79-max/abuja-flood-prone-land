"""Phase 4b (POST-HOC): validate the fluvial and pluvial layers of flood v2 separately against the reported events.

This follow-up was decided AFTER the Phase 4 results were seen, so every result here is post-hoc. The Phase 4 headline
(flood v2 central, 250 m, tuning places left out) is not changed. Flood v2 is read only (frozen; see docs/archive/04_validation.md).

Layers (from the frozen 30 m zones written by src/s20_flood_v2.py, NO Aqueduct overlay):
- fluvial = FABDEM HAND <= 2 / 5 / 10 m (low / central / high);
- pluvial = TWI in the top 5 / 10 / 20 % of FCT land OR depression depth >= 0.5 m (low / central / high).
On the 100 m grid a cell is in a layer's zone if >= 50 % of its 30 m cells are (the same rule as flood v2: score >= 0.5).
Flood v2 itself (Phase 4 layer) is repeated for comparison.

For each layer x variant x buffer (0 m = point in its own cell, 100 m, 250 m; exact points always 0 m, as in Phase 4):
hit rate, settled-land share flagged by the same rule (same buffer and precision mix), lift = hit rate / settled share,
bootstrap 95 % intervals (10,000 resamples, seed 42), the maximum possible lift (1 / settled share) and the smallest
lift the test could detect (power). Tuning places are held out. Threshold-free check: AUC of event places against
10,000 random settled points (GHS-POP weighted and area weighted), for the layer's 100 m share score and, without any
cut-off at all, for -HAND (fluvial) and TWI (pluvial) at 30 m, each the maximum within 0 / 100 / 250 m.

Event classification (Phase 4c recoding; POST-HOC): hand-coded below from the report text, one row per place in an
event, with the text that decided it, where that text comes from and the rule applied. Classes: river/valley, urban
drainage, mixed (the report names both a river / waterway process and a drainage process), not stated. Rules:
  C1 cause   the report's stated cause names a river / waterway process (river, waterway, flood plain, stream) or a
             drainage process (drain, canal, culvert, runoff from other estates);
  C2 both    it names both: mixed;
  C3 rain    rain words alone are the trigger, not the type: not stated;
  C4 crossing the flood is located at a bridge, culvert or river crossing (a watercourse at a crossing): river/valley,
             unless the row's own cause names drainage: mixed. A road underpass ('Under Bridge') is not a crossing;
  C5 place   the place is described by a river ('by Damagaza River'): river/valley;
  C0 none    nothing stated: not stated.
basis: "own cause" / "own quote or place" = this row's reported_cause / quote / place_as_reported; "same place" =
another row's own text about the same place; "same event" = a cause stated for the whole event (used only if the row
and the place give nothing). Listed in data/processed/validation/event_classes.csv for checking by hand.

Phase 4c: the primary unit is the event (each event weight 1, shared among its places; see src/s33_validation.py);
Wilson intervals; power with n = number of events; the main radius is 250 m (street rows 100 m), with 0 / 100 / 250 m
for every row as before.

Outputs: data/processed/validation/layers_*.csv, event_classes.csv, class_hit_rates.csv, power.csv.
"""
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import binom

from src.config import PROCESSED
from src.grid import G30, G100, aggregate_share, read
from src.s28_exposure import FL, SCORE_MIN, VARIANTS, sample, wilson
from src.s33_validation import (N_BOOT, N_RANDOM, OUT, SEED, auc, auc_event_boot, ci, disk_max, estimate, event_weights,
                                held_out as held_out_rows, hits, load, n_units, radius_for, radius_mix, random_points,
                                share_at, unique_places, mixed_share)

BUFFERS_4B = (0, 100, 250, "main")
MAIN_BUFFER = "main"
UNITS = ("events", "all rows", "unique places")
LAYERS = ("fluvial", "pluvial", "flood v2 (Phase 4)")
CUT = {"fluvial": {"low": "HAND <= 2 m", "central": "HAND <= 5 m", "high": "HAND <= 10 m"},
       "pluvial": {"low": "TWI top 5 % or sink >= 0.5 m", "central": "TWI top 10 % or sink >= 0.5 m",
                   "high": "TWI top 20 % or sink >= 0.5 m"},
       "flood v2 (Phase 4)": {"low": "low", "central": "central", "high": "high"}}
RIVER, URBAN, MIXED, NOT_STATED = "river/valley", "urban drainage", "mixed", "not stated"
CLASS_ORDER = (RIVER, URBAN, MIXED, NOT_STATED)
ALPHA_ONE_SIDED = 0.025  # matches "95 % interval excludes 1"
POWER = 0.8

# ---------------------------------------------------------------- event classification (hand-coded, checked by test)
# row_id: (class, deciding text (verbatim parts, ';'-separated), basis, rule, note)
_DT_ENG = "engineer quoted: clogged drainage; illegal developments on drainage paths"
_VG = "structures built on waterways; outdated, silted drainage"
CLASSES = {
    1: (MIXED, "Tasha 2 bridge; lack of drainage (roads)", "own cause", "C4", "flooded bridge; own cause names drainage"),
    2: (NOT_STATED, "after a heavy downpour", "own quote or place", "C3", "rain only"),
    3: (URBAN, "heavy rainfall overwhelmed the canal", "own cause", "C1", "canal"),
    4: (URBAN, "heavy rainfall overwhelmed the canal", "own cause", "C1", "canal"),
    5: (RIVER, "developers diverted River Kabusa and constricted River Wumba", "own cause", "C1", ""),
    6: (RIVER, "buildings on waterways; unchannelled stream", "own cause", "C1", ""),
    7: (URBAN, "road and gully canal flooded", "own cause", "C1", ""),
    8: (RIVER, "people built on a flood plain", "own cause", "C1", ""),
    9: (RIVER, "overflowing riverbanks", "own cause", "C1", ""),
    10: (RIVER, "overflowing riverbanks", "own cause", "C1", ""),
    11: (RIVER, "overflowing riverbanks", "same event", "C1", "listed with Zuba, Dei-Dei, Giri in the same report"),
    12: (RIVER, "building houses on waterways", "own cause", "C1", "place: close to the river bank"),
    13: (RIVER, "the flood submerged the Gwagwalada Bridge", "own quote or place", "C4", "bridge over the Usuma"),
    14: (RIVER, "building on waterways", "own cause", "C1", ""),
    15: (NOT_STATED, "torrential rainfall hit Trademoore Estate", "own quote or place", "C3", "rain only"),
    16: (RIVER, "river crossing; a massive flood across the river", "own quote or place", "C4",
         "cause also: heavy downpour (trigger)"),
    17: (NOT_STATED, "heavy rainfall", "own cause", "C3", "rain only"),
    18: (NOT_STATED, "heavy rainfall", "same event", "C3", "rain only"),
    19: (NOT_STATED, "heavy rain", "own cause", "C3", "rain only"),
    20: (RIVER, "Ebano Hudu road by Damagaza River", "own quote or place", "C5", "merged into row 19 (R2)"),
    21: (RIVER, "buildings on waterways; unchannelled stream", "same place", "C1", "Efab Estate, row 6"),
    22: (URBAN, "residents: poor drainage; blocked drains", "same place", "C1", "Trademore, row 26"),
    23: (RIVER, "buildings on waterways; unchannelled stream", "same place", "C1", "Efab Estate, row 6; merged (R1)"),
    24: (NOT_STATED, "", "not stated", "C0", "count of people affected only"),
    25: (NOT_STATED, "", "not stated", "C0", "count of people affected only"),
    26: (URBAN, "residents: poor drainage; blocked drains", "own cause", "C1", ""),
    27: (NOT_STATED, "", "not stated", "C0", "houses and farmlands submerged; no cause or water body named"),
    28: (RIVER, "rider tried to cross a culvert used as a makeshift bridge", "own cause", "C4",
         "swept away at a culvert crossing; no drainage cause stated"),
    29: (URBAN, "engineer quoted: clogged drainage", "own cause", "C1", "removed (R5)"),
    30: (URBAN, "engineer quoted: clogged drainage", "same event", "C1", "removed (R5)"),
    31: (URBAN, "engineer quoted: clogged drainage", "same event", "C1", "removed (R5)"),
    32: (URBAN, "residents: water channelled from adjoining estates", "own cause", "C1", "runoff from other estates"),
    33: (NOT_STATED, "", "not stated", "C0", "recent flooding; no cause or water body named"),
    34: (URBAN, "engineer quoted: clogged drainage", "own cause", "C1", "'Under Bridge' is a road underpass, not a crossing"),
    35: (URBAN, "engineer quoted: clogged drainage", "same event", "C1", ""),
    36: (URBAN, "engineer quoted: clogged drainage", "same event", "C1", "own quote: 'waterlogged' (a description)"),
    37: (URBAN, "engineer quoted: clogged drainage", "same event", "C1", "own quote: 'waterlogged' (a description)"),
    38: (URBAN, "engineer quoted: clogged drainage", "same event", "C1", "own quote: 'waterlogged' (a description)"),
    39: (URBAN, _DT_ENG, "same event", "C1", "merged into row 43 (R3)"),
    40: (URBAN, _DT_ENG, "same event", "C1", ""),
    41: (RIVER, "buildings on waterways; unchannelled stream", "same place", "C1", "Efab Estate, row 6"),
    42: (RIVER, "The bridge linking Gaduwa and Durumi was also overwhelmed by floodwater", "own quote or place", "C4",
         "no own cause; the event's drainage cause is not this row's"),
    43: (MIXED, "bridge around the Diamond Bank area; " + _DT_ENG, "own cause", "C4", "flooded bridge; own cause names drainage"),
    **{r: (URBAN, _DT_ENG, "same event", "C1", "") for r in range(44, 54)},
    54: (MIXED, _VG, "own cause", "C2", "waterways and drainage both cited"),
    **{r: (MIXED, _VG, "same event", "C2", "as row 54") for r in range(55, 61)},
    61: (MIXED, "flooded culvert; inadequate drainage", "own cause", "C4", "culvert crossing; own cause names drainage"),
}


# ---------------------------------------------------------------- helpers (tested)
def layer_zone(zone30, threshold=SCORE_MIN):
    """100 m zone from a 30 m 0/1 zone: share of the 100 m cell in the zone >= threshold (NaN = not in zone)."""
    share = np.nan_to_num(aggregate_share((zone30 == 1).astype("float32"), G30, G100), nan=0.0)
    return share >= threshold, share


def min_detectable_lift(n, share, alpha=ALPHA_ONE_SIDED, power=POWER):
    """Smallest lift (true hit rate / share) that an exact one-sided binomial test of H0: hit rate = share, at level
    alpha, detects with the given power. Returns (lift, critical hits); lift is NaN if no hit rate <= 1 suffices."""
    k = int(binom.isf(alpha, n, share)) + 1  # smallest k with P(X >= k | share) <= alpha
    while k > 0 and binom.sf(k - 2, n, share) <= alpha:
        k -= 1
    if k > n or binom.sf(k - 1, n, 1.0) < power:
        return np.nan, k
    p1 = brentq(lambda p: binom.sf(k - 1, n, p) - power, share, 1.0)
    return p1 / share, k


def class_table(ev):
    """One row per event row with its class, the deciding text and the rule (from CLASSES)."""
    rows = []
    for _, r in ev.iterrows():
        c, text, basis, rule, note = CLASSES[int(r.row_id)]
        rows.append({"row_id": r.row_id, "event_id": r.event_id, "event_date": r.event_date,
                     "place_as_reported": r.place_as_reported, "area_council": r.area_council, "precision": r.precision,
                     "used_in_tuning": r.used_in_tuning, "class": c, "rule": rule, "deciding_text": text, "basis": basis,
                     "note": note, "quote": r.quote, "reported_cause": r.reported_cause})
    return pd.DataFrame(rows)


def text_sources(ev, row_id, basis):
    """The text a classification may cite: the row's own fields, another row's own fields (same place), or the
    causes stated for the row's event."""
    r = ev[ev.row_id == row_id].iloc[0]
    own = [str(r.quote), str(r.reported_cause), str(r.place_as_reported)]
    if basis in ("own cause", "own quote or place"):
        return own
    if basis == "same place":
        return [str(v) for _, o in ev[ev.row_id != row_id].iterrows() for v in (o.quote, o.reported_cause, o.place_as_reported)]
    if basis == "same event":
        e = ev[(ev.event_id == r.event_id)]
        return [str(v) for v in pd.concat([e.reported_cause, e.quote])]
    return []


# ---------------------------------------------------------------- analysis
def zones_all(L):
    Z, S = {}, {}
    for v in VARIANTS:
        Z[("fluvial", v)], S[("fluvial", v)] = layer_zone(read(FL / f"zone_fluvial_fabdem_{v}_g30.tif"))
        Z[("pluvial", v)], S[("pluvial", v)] = layer_zone(read(FL / f"zone_pluvial_{v}_g30.tif"))
        Z[("flood v2 (Phase 4)", v)] = L["fs"][v] >= SCORE_MIN
        S[("flood v2 (Phase 4)", v)] = L["fs"][v]
    return Z, S


def tag(ev, Z):
    ev = ev.copy()
    for (lay, v), z in Z.items():
        for b in BUFFERS_4B:
            ev[f"hit|{lay}|{v}|{b}"] = hits(z, ev.x, ev.y, [radius_for(p, b) for p in ev["precision"]])
    return ev


def held_out(ev):
    t = held_out_rows(ev.assign(testable=ev["precision"].isin(("exact point", "street", "neighbourhood"))))
    yield "events", t
    yield "all rows", t
    yield "unique places", unique_places(t)


def summary(ev, Z, settled, rng):
    rows = []
    for (lay, v), z in Z.items():
        for b in BUFFERS_4B:
            for unit, d in held_out(ev):
                r = {"layer": lay, "variant": v, "definition": CUT[lay][v], "buffer_m": b, "unit": unit}
                r |= estimate(d, f"hit|{lay}|{v}|{b}", z, settled, b, unit, rng)
                mde, kcrit = min_detectable_lift(r["n"], r["settled_share"])
                r |= {"max_possible_lift": 1 / r["settled_share"], "min_detectable_lift": mde, "critical_hits": kcrit}
                rows.append(r)
    return pd.DataFrame(rows)


def auc_table(ev, L, S, settled, rng):
    """Event-level AUC (each event weight 1, event-cluster bootstrap) against GHS-POP- and area-weighted settled points."""
    t = next(held_out(ev))[1]
    rand = {"ghs": random_points(L["pops"][next(k for k in L["pops"] if k.startswith("GHS"))], settled, N_RANDOM,
                                 np.random.default_rng([SEED, 1, 7])),
            "area": random_points(settled.astype(float), settled, N_RANDOM, np.random.default_rng([SEED, 3, 7]))}
    hand = read(FL / "hand_fabdem_1km2.tif")
    twi = read(FL / "twi_fabdem_g30.tif")
    cont = {("fluvial", "-HAND (no cut-off)"): np.where(np.isfinite(hand), -hand, -1e6).astype("float32"),
            ("pluvial", "TWI (no cut-off)"): np.where(np.isfinite(twi), twi, -1e6).astype("float32")}
    rows = []

    def add(lay, measure, arr, grid, r):
        sm = disk_max(arr, r, grid)
        e = sample(sm, t.x, t.y, grid)
        for key, (rx, ry) in rand.items():
            rv = sample(sm, rx, ry, grid)
            a, bs = auc_event_boot(t, e, rv, 2000, rng)
            rows.append({"layer": lay, "measure": measure, "radius_m": r, "baseline": key, "n_events": t.event_id.nunique(),
                         "n_rows": len(t), "auc": a, "auc_lo": ci(bs)[0], "auc_hi": ci(bs)[1], "auc_rows": auc(e, rv)})

    for r in (0, 100, 250):
        for (lay, v), s in S.items():
            add(lay, f"100 m share score ({CUT[lay][v]})" if lay != "flood v2 (Phase 4)" else f"flood score v2 ({v})",
                np.nan_to_num(s, nan=0.0).astype("float32"), G100, r)
        for (lay, m), arr in cont.items():
            add(lay, m, arr, G30, r)
    return pd.DataFrame(rows)


def class_rates(ev, cls, settled, Z):
    """Hit rate by flood type (central, main radius): rows, with Wilson intervals over rows and the number of events."""
    t = next(held_out(ev))[1].merge(cls[["row_id", "class"]], on="row_id")
    rows = []
    for lay in LAYERS:
        for b in BUFFERS_4B:
            col = f"hit|{lay}|central|{b}"
            for c in CLASS_ORDER + ("all",):
                d = t if c == "all" else t[t["class"] == c]
                if not len(d):
                    continue
                share = mixed_share(Z[(lay, "central")], settled, radius_mix(d, b, np.ones(len(d))))
                k, n = int(d[col].sum()), len(d)
                lo, hi = wilson(k, n)
                rows.append({"layer": lay, "variant": "central", "buffer_m": b, "class": c, "n_rows": n,
                             "n_events": d.event_id.nunique(), "hits": k, "hit_rate": k / n, "hit_lo": lo, "hit_hi": hi,
                             "settled_share": share, "lift": (k / n) / share})
    return pd.DataFrame(rows)


def power_table(s):
    """Power with n = number of events (the primary unit)."""
    d = s[(s.unit == "events")]
    out = d[["layer", "variant", "definition", "buffer_m", "n", "settled_share", "max_possible_lift", "critical_hits",
             "min_detectable_lift"]].rename(columns={"n": "n_events"}).copy()
    out["detectable_at_all"] = out.min_detectable_lift.notna()
    return out


def fluvial_verdict(s, a):
    """Post-hoc pass rule for the fluvial layer (written with this code; not committed before the results existed, so
    it is post-hoc like the rest of Phase 4b): at the headline setting (central = HAND <= 5 m, main radius) the lift's
    lower 95 % bound is > 1, the point lift is > 1 for all 3 cut-offs x 3 fixed radii (0 / 100 / 250 m), and the
    threshold-free -HAND AUC (250 m, GHS-weighted) has its lower bound > 0.5. Evaluated for the event unit (primary)
    and for rows."""
    out = []
    ha = a[(a.layer == "fluvial") & (a.measure == "-HAND (no cut-off)") & (a.radius_m == 250) & (a.baseline == "ghs")].iloc[0]
    for unit in ("events", "all rows"):
        f = s[(s.layer == "fluvial") & (s.unit == unit)]
        head = f[(f.variant == "central") & (f.buffer_m.astype(str) == MAIN_BUFFER)].iloc[0]
        fixed = f[f.buffer_m.astype(str) != MAIN_BUFFER]
        checks = {"headline lower bound > 1": bool(head.lift_lo > 1), "lift > 1 in all 9": bool((fixed.lift > 1).all()),
                  "-HAND AUC lower bound > 0.5": bool(ha.auc_lo > 0.5)}
        out += [{"unit": unit, "check": k, "passed": v} for k, v in checks.items()]
        out.append({"unit": unit, "check": "PASS (all three)", "passed": all(checks.values())})
    return pd.DataFrame(out)


def main():
    rng = np.random.default_rng(SEED)
    ev, L, _, settled = load()
    Z, S = zones_all(L)
    ev = tag(ev, Z)
    cls = class_table(ev)
    for lay in LAYERS:
        cls[f"hit_{lay.split(' ')[0]}_central_main"] = ev[f"hit|{lay}|central|{MAIN_BUFFER}"].to_numpy()
    cls.to_csv(OUT / "event_classes.csv", index=False)
    s = summary(ev, Z, settled, rng)
    s.to_csv(OUT / "layers_summary.csv", index=False)
    a = auc_table(ev, L, S, settled, rng)
    a.to_csv(OUT / "layers_auc.csv", index=False)
    class_rates(ev, cls, settled, Z).to_csv(OUT / "class_hit_rates.csv", index=False)
    power_table(s).to_csv(OUT / "power.csv", index=False)
    fv = fluvial_verdict(s, a)
    fv.to_csv(OUT / "layers_fluvial_verdict.csv", index=False)
    pd.set_option("display.width", 250)
    print(s[(s.unit == "events") & (s.buffer_m.astype(str) == MAIN_BUFFER)][
        ["layer", "variant", "n", "n_rows", "hits", "hit_rate", "settled_share", "lift", "lift_lo", "lift_hi",
         "min_detectable_lift"]].round(3).to_string())
    print(fv.to_string())


if __name__ == "__main__":
    main()

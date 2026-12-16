"""Phase 4b (POST-HOC): validate the fluvial and pluvial layers of flood v2 separately against the reported events.

This follow-up was decided AFTER the Phase 4 results were seen, so every result here is post-hoc. The Phase 4 headline
(flood v2 central, 250 m, tuning places left out) is not changed. Flood v2 is read only (frozen; see docs/04_validation.md).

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

Event classification ("river/valley" vs "urban drainage/flash"): hand-coded below from the report text, one row per
place in an event, with the text that decided it and where that text comes from. Listed in
data/processed/validation/event_classes.csv for checking by hand.

Outputs: data/processed/validation/layers_*.csv, event_classes.csv, class_hit_rates.csv, power.csv.
"""
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import binom

from src.config import PROCESSED
from src.grid import G30, G100, aggregate_share, read
from src.s28_exposure import FL, SCORE_MIN, VARIANTS, sample, wilson
from src.s33_validation import (N_BOOT, N_RANDOM, OUT, SEED, auc, boot_mean, ci, disk_max, hits, load, mixed_share,
                                radius_for, random_points, share_at, unique_places)

BUFFERS_4B = (0, 100, 250)
MAIN_BUFFER = 250
LAYERS = ("fluvial", "pluvial", "flood v2 (Phase 4)")
CUT = {"fluvial": {"low": "HAND <= 2 m", "central": "HAND <= 5 m", "high": "HAND <= 10 m"},
       "pluvial": {"low": "TWI top 5 % or sink >= 0.5 m", "central": "TWI top 10 % or sink >= 0.5 m",
                   "high": "TWI top 20 % or sink >= 0.5 m"},
       "flood v2 (Phase 4)": {"low": "low", "central": "central", "high": "high"}}
RIVER, URBAN, NOT_STATED = "river/valley", "urban drainage/flash", "not stated"
ALPHA_ONE_SIDED = 0.025  # matches "95 % interval excludes 1"
POWER = 0.8
WIDESPREAD = 0.5  # a layer flagging >= half of settled land cannot show a lift above 2

# ---------------------------------------------------------------- event classification (hand-coded, checked by test)
# row_id: (class, deciding text (verbatim), basis, mixed signals, note)
# basis: "own cause" / "own quote or place" = this row's reported_cause / quote / place_as_reported;
# "same place" = another row's own text about the same place; "same event" = a cause stated for the whole event
# (used only if the row and the place give nothing). Rainfall words alone mark the trigger, not the type; they decide
# only when nothing else does (note "rain only").
CLASSES = {
    1: (URBAN, "lack of drainage (roads)", "own cause", False, "flooded bridge; cause given as drainage"),
    2: (URBAN, "after a heavy downpour", "own quote or place", False, "rain only"),
    3: (URBAN, "heavy rainfall overwhelmed the canal", "own cause", False, ""),
    4: (URBAN, "heavy rainfall overwhelmed the canal", "own cause", False, ""),
    5: (RIVER, "developers diverted River Kabusa and constricted River Wumba", "own cause", False, ""),
    6: (RIVER, "buildings on waterways; unchannelled stream", "own cause", False, ""),
    7: (URBAN, "road and gully canal flooded", "own cause", False, ""),
    8: (RIVER, "people built on a flood plain", "own cause", False, ""),
    9: (RIVER, "overflowing riverbanks", "own cause", False, ""),
    10: (RIVER, "overflowing riverbanks", "own cause", False, ""),
    11: (RIVER, "overflowing riverbanks", "same event", False, "listed with Zuba, Dei-Dei, Giri in the same report"),
    12: (RIVER, "building houses on waterways", "own cause", False, "place: close to the river bank"),
    13: (RIVER, "the flood submerged the Gwagwalada Bridge", "own quote or place", False, "bridge over the Usuma"),
    14: (RIVER, "building on waterways", "own cause", False, ""),
    15: (URBAN, "torrential rainfall hit Trademoore Estate", "own quote or place", False, "rain only"),
    16: (RIVER, "a massive flood across the river", "own quote or place", True, "cause also: heavy downpour"),
    17: (URBAN, "heavy rainfall", "own cause", False, "rain only"),
    18: (URBAN, "heavy rainfall", "same event", False, "rain only"),
    19: (URBAN, "heavy rain", "own cause", False, "rain only"),
    20: (RIVER, "Ebano Hudu road by Damagaza River", "own quote or place", False, ""),
    21: (RIVER, "first flood at Ebano Hudu Road by Damagaza River, Efab Estate", "own quote or place", False, ""),
    22: (URBAN, "residents: poor drainage; blocked drains", "same place", False, "Trademore, row 26"),
    23: (RIVER, "buildings on waterways; unchannelled stream", "same place", False, "Efab Estate, row 6"),
    24: (NOT_STATED, "", "not stated", False, "count of people affected only"),
    25: (NOT_STATED, "", "not stated", False, "count of people affected only"),
    26: (URBAN, "a flash flood in Trademore estate", "own quote or place", False, "cause: poor drainage; blocked drains"),
    27: (NOT_STATED, "", "not stated", False, "houses and farmlands submerged; no cause or water body named"),
    28: (URBAN, "rider tried to cross a culvert", "own cause", True, "culvert used as a bridge over a watercourse"),
    29: (URBAN, "engineer quoted: clogged drainage", "own cause", False, ""),
    30: (URBAN, "road and gully canal flooded", "same place", False, "Galadimawa, row 7"),
    31: (URBAN, "engineer quoted: clogged drainage", "same event", False,
         "Lokogoma's other reports conflict (canal, row 3; rivers, row 5), so the event cause decides"),
    32: (URBAN, "residents: water channelled from adjoining estates", "own cause", False, ""),
    33: (NOT_STATED, "", "not stated", False, "recent flooding; no cause or water body named"),
    34: (URBAN, "engineer quoted: clogged drainage", "own cause", False, ""),
    35: (URBAN, "Recent rains left portions of Jabi Under Bridge, Utako, Wuse", "own quote or place", False,
         "same event cause: clogged drainage"),
    36: (URBAN, "waterlogged", "own quote or place", False, ""),
    37: (URBAN, "waterlogged", "own quote or place", False, ""),
    38: (URBAN, "waterlogged", "own quote or place", False, ""),
    39: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    40: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    41: (RIVER, "buildings on waterways; unchannelled stream", "same place", False, "Efab Estate, row 6"),
    42: (RIVER, "The bridge linking Gaduwa and Durumi was also overwhelmed by floodwater", "own quote or place", False,
         "a bridge over a stream"),
    43: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "own cause", False, ""),
    44: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    45: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    46: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    47: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    48: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    49: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    50: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    51: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    52: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    53: (URBAN, "engineer quoted: clogged drainage; illegal developments on drainage paths", "same event", False, ""),
    54: (RIVER, "structures built on waterways; outdated, silted drainage", "own cause", True,
         "waterways and drainage both cited; first-stated cause decides"),
    55: (RIVER, "structures built on waterways; outdated, silted drainage", "same event", True, "as row 54"),
    56: (RIVER, "structures built on waterways; outdated, silted drainage", "same event", True,
         "as row 54; Lokogoma's other reports conflict"),
    57: (RIVER, "structures built on waterways; outdated, silted drainage", "same event", True, "as row 54"),
    58: (RIVER, "structures built on waterways; outdated, silted drainage", "same event", True, "as row 54"),
    59: (RIVER, "structures built on waterways; outdated, silted drainage", "same event", True, "as row 54"),
    60: (RIVER, "structures built on waterways; outdated, silted drainage", "same event", True, "as row 54"),
    61: (URBAN, "FCTA: inadequate drainage, undersized bridges, obstructed waterways", "own cause", True,
         "drainage first-stated; quote: fell into a flooded culvert"),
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
    """One row per event row with its class and the deciding text (from CLASSES)."""
    rows = []
    for _, r in ev.iterrows():
        c, text, basis, mixed, note = CLASSES[int(r.row_id)]
        rows.append({"row_id": r.row_id, "event_id": r.event_id, "event_date": r.event_date,
                     "place_as_reported": r.place_as_reported, "area_council": r.area_council, "precision": r.precision,
                     "used_in_tuning": r.used_in_tuning, "class": c, "deciding_text": text, "basis": basis,
                     "mixed_signals": mixed, "note": note, "quote": r.quote, "reported_cause": r.reported_cause})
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
    t = ev[ev["precision"].isin(("exact point", "street", "neighbourhood")) & ~ev.used_in_tuning]
    yield "all rows", t
    yield "unique places", unique_places(t)


def summary(ev, Z, settled, rng):
    rows = []
    for (lay, v), z in Z.items():
        for b in BUFFERS_4B:
            plain = share_at(z, settled, float(b))
            for unit, d in held_out(ev):
                mix = d["precision"].map(lambda p: radius_for(p, b)).value_counts(normalize=True).to_dict()
                share = mixed_share(z, settled, mix)
                h = d[f"hit|{lay}|{v}|{b}"].to_numpy()
                bh = boot_mean(h, N_BOOT, rng)
                mde, kcrit = min_detectable_lift(len(h), share)
                rows.append({"layer": lay, "variant": v, "definition": CUT[lay][v], "buffer_m": b, "unit": unit,
                             "n": len(h), "hits": int(h.sum()), "hit_rate": h.mean(), "hit_lo": ci(bh)[0], "hit_hi": ci(bh)[1],
                             "settled_share": share, "settled_share_plain": plain, "lift": h.mean() / share,
                             "lift_lo": ci(bh / share)[0], "lift_hi": ci(bh / share)[1], "max_possible_lift": 1 / share,
                             "min_detectable_lift": mde, "critical_hits": kcrit})
    return pd.DataFrame(rows)


def auc_table(ev, L, S, settled, rng):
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
            bs = [auc(e[rng.integers(0, len(e), len(e))], rv) for _ in range(2000)]
            rows.append({"layer": lay, "measure": measure, "radius_m": r, "baseline": key, "n": len(e), "auc": auc(e, rv),
                         "auc_lo": ci(bs)[0], "auc_hi": ci(bs)[1]})

    for r in BUFFERS_4B:
        for (lay, v), s in S.items():
            add(lay, f"100 m share score ({CUT[lay][v]})" if lay != "flood v2 (Phase 4)" else f"flood score v2 ({v})",
                np.nan_to_num(s, nan=0.0).astype("float32"), G100, r)
        for (lay, m), arr in cont.items():
            add(lay, m, arr, G30, r)
    return pd.DataFrame(rows)


def class_rates(ev, cls, settled, Z):
    t = next(held_out(ev))[1].merge(cls[["row_id", "class"]], on="row_id")
    rows = []
    for lay in LAYERS:
        for b in BUFFERS_4B:
            col = f"hit|{lay}|central|{b}"
            for c in (RIVER, URBAN, NOT_STATED, "all"):
                d = t if c == "all" else t[t["class"] == c]
                if not len(d):
                    continue
                mix = d["precision"].map(lambda p: radius_for(p, b)).value_counts(normalize=True).to_dict()
                share = mixed_share(Z[(lay, "central")], settled, mix)
                k, n = int(d[col].sum()), len(d)
                lo, hi = wilson(k, n)
                rows.append({"layer": lay, "variant": "central", "buffer_m": b, "class": c, "n": n, "hits": k,
                             "hit_rate": k / n, "hit_lo": lo, "hit_hi": hi, "settled_share": share, "lift": (k / n) / share})
    return pd.DataFrame(rows)


def power_table(s):
    d = s[(s.unit == "all rows")]
    out = d[["layer", "variant", "definition", "buffer_m", "n", "settled_share", "max_possible_lift", "critical_hits",
             "min_detectable_lift"]].copy()
    out["detectable_at_all"] = out.min_detectable_lift.notna()
    return out


def fluvial_verdict(s, a):
    """Post-hoc pass rule for the fluvial layer (written with this code; not committed before the results existed, so
    it is post-hoc like the rest of Phase 4b): at the Phase 4 headline setting
    (central = HAND <= 5 m, 250 m, all held-out rows) the lift's lower 95 % bound is > 1, the point lift is > 1 for all
    3 cut-offs x 3 buffers, and the threshold-free -HAND AUC (250 m, GHS-weighted) has its lower bound > 0.5."""
    f = s[(s.layer == "fluvial") & (s.unit == "all rows")]
    head = f[(f.variant == "central") & (f.buffer_m == MAIN_BUFFER)].iloc[0]
    ha = a[(a.layer == "fluvial") & (a.measure == "-HAND (no cut-off)") & (a.radius_m == MAIN_BUFFER) & (a.baseline == "ghs")].iloc[0]
    checks = {"headline lower bound > 1": bool(head.lift_lo > 1), "lift > 1 in all 9": bool((f.lift > 1).all()),
              "-HAND AUC lower bound > 0.5": bool(ha.auc_lo > 0.5)}
    return pd.DataFrame([{"check": k, "passed": v} for k, v in checks.items()] + [{"check": "PASS (all three)", "passed": all(checks.values())}])


def main():
    rng = np.random.default_rng(SEED)
    ev, L, _, settled = load()
    Z, S = zones_all(L)
    ev = tag(ev, Z)
    cls = class_table(ev)
    for lay in LAYERS:
        cls[f"hit_{lay.split(' ')[0]}_central_250"] = ev[f"hit|{lay}|central|{MAIN_BUFFER}"].to_numpy()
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
    print(s[s.unit == "all rows"][["layer", "variant", "buffer_m", "n", "hits", "hit_rate", "settled_share", "lift", "lift_lo",
                                   "lift_hi", "min_detectable_lift"]].round(3).to_string())
    print(fv.to_string())


if __name__ == "__main__":
    main()

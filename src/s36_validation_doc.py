"""Write docs/04_validation.md from the Phase 4 CSVs (every number in the document is read from a file here).

Phase 3b: the flood v2 layer is frozen for validation. `freeze_flood_hashes()` records the SHA-256 of its files once in
data/processed/flood_v2_sha256.csv (never overwritten); tests/test_phase3b.py checks the files still match.
"""
import hashlib

import pandas as pd

from src.config import DOCS, INTERIM, PROCESSED

FLOOD_DIR = INTERIM / "flood"
FROZEN = [f"flood_score_v2_{v}_g100.tif" for v in ("low", "central", "high")] + \
         [f"flood_share_v2_{v}_g100.tif" for v in ("low", "central", "high")] + \
         [f"zone_flood_v2_{v}_g30.tif" for v in ("low", "central", "high")]
HASHES = PROCESSED / "flood_v2_sha256.csv"


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def freeze_flood_hashes():
    """Write the hash manifest once; later calls only read it."""
    if HASHES.exists():
        return pd.read_csv(HASHES)
    df = pd.DataFrame([{"file": f"data/interim/flood/{f}", "bytes": (FLOOD_DIR / f).stat().st_size,
                        "sha256": sha256(FLOOD_DIR / f)} for f in FROZEN])
    df.to_csv(HASHES, index=False)
    return df
from src.s30_exposure_doc import md, pct
from src.s33_validation import BUFFERS, MAIN_BUFFER, MAIN_VARIANT, N_BOOT, N_RANDOM, OUT

V = OUT


def f2(x):
    return f"{x:.2f}"


def iv(lo, hi, f=f2):
    return f"{f(lo)}–{f(hi)}"


def main():
    hz = freeze_flood_hashes()
    ev = pd.read_csv(PROCESSED / "flood_events.csv")
    rej = pd.read_csv(PROCESSED / "flood_events_rejected.csv")
    na = pd.read_csv(PROCESSED / "flood_sources_not_accessible.csv")
    eh = pd.read_csv(V / "event_hits.csv")
    s = pd.read_csv(V / "validation_summary.csv")
    rb = pd.read_csv(V / "robustness.csv")
    bc = pd.read_csv(V / "by_council.csv")
    bp = pd.read_csv(V / "by_precision.csv")
    bl = pd.read_csv(V / "by_layer.csv")
    ms = pd.read_csv(V / "misses.csv")
    au = pd.read_csv(V / "score_auc.csv")
    ks = pd.read_csv(V / "kutunku_scenes.csv")
    kc = pd.read_csv(V / "kutunku_check.csv").set_index("measure").value
    ke = pd.read_csv(V / "kutunku_events.csv")
    ppl = pd.read_csv(PROCESSED / "exposure_people.csv")
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"

    # ---- event log
    t = eh[eh.testable]
    held = t[~t.used_in_tuning]
    years = sorted({str(d)[:4] for d in ev.event_date})
    pubs = ev.publisher.str.replace(r" \(.*\)", "", regex=True).value_counts()
    t_prec = ev.groupby(["precision", "used_in_tuning"]).size().unstack(fill_value=0).rename(
        columns={False: "held out", True: "used in tuning"}).reset_index()
    t_meth = ev.geocode_method.value_counts().rename_axis("geocode method").reset_index(name="rows")
    t_cn = ev.groupby("area_council").agg(events=("event_id", "nunique"), rows=("row_id", "size")).reset_index()
    t_rej = rej.reason.value_counts().rename_axis("reason").reset_index(name="items")
    t_ev = ev[["row_id", "event_date", "place_as_reported", "area_council", "precision", "used_in_tuning", "publisher", "deaths"]] \
        .fillna("").rename(columns={"used_in_tuning": "tuning"})

    # ---- headline
    def row(tun, unit="all rows", v=MAIN_VARIANT, b=MAIN_BUFFER):
        return s[(s.tuning_places == tun) & (s.unit == unit) & (s.flood_variant == v) & (s.buffer_m == b)].iloc[0]

    H, W = row("without tuning"), row("with tuning")
    t_head = pd.DataFrame([{
        "events tested": r.tuning_places, "rows (n)": int(r.n), "hits": int(r.hits),
        "hit rate (95 %)": f"{pct(r.hit_rate, 0)} ({iv(r.hit_lo, r.hit_hi, lambda x: pct(x, 0))})",
        "settled land flagged": pct(r.settled_share, 0), "lift (95 %)": f"{f2(r.lift)} ({iv(r.lift_lo, r.lift_hi)})",
        "random, GHS-POP weighted": pct(r.random_ghs, 0), "random, WorldPop weighted": pct(r.random_wp, 0),
        "lift vs random GHS / WP": f"{f2(r.lift_pop_ghs)} / {f2(r.lift_pop_wp)}"} for r in (H, W)])
    t_all = s.assign(
        **{"hit rate (95 %)": lambda d: [f"{pct(a, 0)} ({iv(b, c, lambda x: pct(x, 0))})" for a, b, c in zip(d.hit_rate, d.hit_lo, d.hit_hi)],
           "settled": lambda d: d.settled_share.map(lambda x: pct(x, 0)),
           "lift (95 %)": lambda d: [f"{f2(a)} ({iv(b, c)})" for a, b, c in zip(d.lift, d.lift_lo, d.lift_hi)],
           "random GHS / WP": lambda d: [f"{pct(a, 0)} / {pct(b, 0)}" for a, b in zip(d.random_ghs, d.random_wp)]})
    t_all = t_all[["flood_variant", "buffer_m", "tuning_places", "unit", "n", "hits", "hit rate (95 %)", "settled", "lift (95 %)", "random GHS / WP"]]
    t_rb = rb.assign(min=rb["min"].map(f2), max=rb["max"].map(f2))[
        ["tuning_places", "measure", "variants", "min", "max", "variants_above_1", "variants_lower_bound_above_1", "robust_point_estimate"]]
    hr = rb[(rb.tuning_places == "without tuning") & (rb.measure == "lift")].iloc[0]
    sw = s[s.tuning_places == "without tuning"]
    dg = sw[sw.lift_lo > 1]
    assert (dg.hit_rate == 1).all()  # the only 'significant' variants are the degenerate ones
    degen = ", ".join(sorted({f"{v} {b} m" for v, b in zip(dg.flood_variant, dg.buffer_m)}))
    others_include_1 = bool(((sw[sw.lift_lo <= 1].lift_hi) >= 1).all())
    assert others_include_1
    au_h = au[(au.tuning_places == "without tuning") & (au["product"] == "ghs")]
    t_auc = au_h.assign(auc=[f"{f2(a)} ({iv(b, c)})" for a, b, c in zip(au_h.auc, au_h.auc_lo, au_h.auc_hi)],
                        mean_score=[f"{f2(a)} vs {f2(b)}" for a, b in zip(au_h.event_mean_score, au_h.random_mean_score)])[
        ["flood_variant", "radius_m", "n", "mean_score", "auc"]].rename(
        columns={"radius_m": "max score within (m)", "mean_score": "mean score: events vs random (GHS-weighted)", "auc": "AUC (95 %)"})

    # ---- breakdowns
    def brk(b, col):
        b = b.copy()
        b["hit rate (Wilson 95 %)"] = [f"{pct(a, 0)} ({iv(x, y, lambda z: pct(z, 0))})" for a, x, y in zip(b.hit_rate, b.hit_lo, b.hit_hi)]
        b["settled flagged"] = b.settled_share.map(lambda x: pct(x, 0))
        b["lift"] = b.lift.map(f2)
        return b[[col, "tuning_places", "n", "hits", "hit rate (Wilson 95 %)", "settled flagged", "lift"]]

    t_bc, t_bp = brk(bc, "area_council"), brk(bp, "precision")
    t_bl = bl.pivot_table(index=["tuning_places", "layer_within_buffer"], columns="outcome", values="n").reset_index()
    t_bl = t_bl[t_bl.tuning_places == "without tuning"][["layer_within_buffer", "hit", "miss"]]
    hit_flu = int(held[held[hcol]].layer_fluvial.sum())
    miss_flu = int(held[~held[hcol]].layer_fluvial.sum())
    t_ms = ms.assign(dist=ms.dist_zone_m.map(lambda x: f"{x:.0f} m"), score=ms.flood_score_at_point.map(f2),
                     tuning=ms.used_in_tuning)[["row_id", "event_date", "place_as_reported", "tuning", "dist", "score", "hit_at_500m", "likely_reason"]] \
        .rename(columns={"dist": "nearest zone cell", "score": "score at point", "hit_at_500m": "hit at 500 m"})
    m_held = ms[~ms.used_in_tuning]
    gw = t[t.area_council == "Gwagwalada"]
    gw_all = all(gw[f"hit_{v}_{b}"].all() for v in ("central", "high") for b in BUFFERS)
    street = t[t.precision == "street"]

    # ---- Phase 4b (post-hoc): fluvial and pluvial layers separately (src/s40_validation_layers.py)
    ls = pd.read_csv(V / "layers_summary.csv")
    la = pd.read_csv(V / "layers_auc.csv")
    lc = pd.read_csv(V / "class_hit_rates.csv")
    lv = pd.read_csv(V / "layers_fluvial_verdict.csv").set_index("check").passed
    lcls = pd.read_csv(V / "event_classes.csv")
    la_all = ls[ls.unit == "all rows"]

    def lrow(lay, v=MAIN_VARIANT, b=MAIN_BUFFER, unit="all rows"):
        return ls[(ls.layer == lay) & (ls.variant == v) & (ls.buffer_m == b) & (ls.unit == unit)].iloc[0]

    FLU, PLU, FV2 = lrow("fluvial"), lrow("pluvial"), lrow("flood v2 (Phase 4)")
    assert (FV2.n, FV2.hits) == (H.n, H.hits)  # 4b reproduces the Phase 4 headline
    FLU_u = lrow("fluvial", unit="unique places")
    lift_iv = lambda r: f"{f2(r.lift)} ({iv(r.lift_lo, r.lift_hi)})"
    t4b_head = pd.DataFrame([{
        "layer": r.layer, "definition": r.definition, "n": int(r.n), "hits": int(r.hits),
        "hit rate (95 %)": f"{pct(r.hit_rate, 0)} ({iv(r.hit_lo, r.hit_hi, lambda x: pct(x, 0))})",
        "settled land flagged": pct(r.settled_share, 0), "lift (95 %)": lift_iv(r),
        "max possible lift": f2(r.max_possible_lift),
        "smallest detectable lift": "none" if pd.isna(r.min_detectable_lift) else f2(r.min_detectable_lift)}
        for r in (FLU, PLU, FV2)])
    t4b_grid = la_all.assign(cell=[f"{f2(a)} ({iv(b, c)})" for a, b, c in zip(la_all.lift, la_all.lift_lo, la_all.lift_hi)]) \
        .pivot_table(index=["layer", "variant", "definition"], columns="buffer_m", values="cell", aggfunc="first", sort=False) \
        .rename(columns=lambda b: f"lift, {b} m (95 %)").reset_index()
    n_lo_above_1 = int((la_all[la_all.layer != "flood v2 (Phase 4)"].lift_lo > 1).sum())
    n_layer_rows = int((la_all.layer != "flood v2 (Phase 4)").sum())
    cont = la[la.measure.isin(["-HAND (no cut-off)", "TWI (no cut-off)"])]
    t4b_auc = cont.assign(auc=[f"{f2(a)} ({iv(b, c)})" for a, b, c in zip(cont.auc, cont.auc_lo, cont.auc_hi)]) \
        .pivot_table(index=["layer", "measure", "radius_m"], columns="baseline", values="auc", aggfunc="first").reset_index() \
        .rename(columns={"radius_m": "max within (m)", "ghs": "AUC vs GHS-POP-weighted (95 %)", "area": "AUC vs area-weighted (95 %)"})
    t4b_auc = t4b_auc[["layer", "measure", "max within (m)", "AUC vs GHS-POP-weighted (95 %)", "AUC vs area-weighted (95 %)"]]
    auc_lo_max = la[la.baseline == "ghs"].auc_lo.max()
    hand_auc = cont[(cont.layer == "fluvial") & (cont.radius_m == MAIN_BUFFER) & (cont.baseline == "ghs")].iloc[0]
    lc_m = lc[lc.buffer_m == MAIN_BUFFER]
    t4b_cls = lc_m.assign(**{"hit rate (Wilson 95 %)": [f"{pct(a, 0)} ({iv(b, c, lambda x: pct(x, 0))})" for a, b, c in
                                                         zip(lc_m.hit_rate, lc_m.hit_lo, lc_m.hit_hi)],
                             "settled flagged": lc_m.settled_share.map(lambda x: pct(x, 0)), "lift": lc_m.lift.map(f2)})[
        ["layer", "class", "n", "hits", "hit rate (Wilson 95 %)", "settled flagged", "lift"]]
    ccount = lcls["class"].value_counts()
    cheld = lc_m[(lc_m.layer == "fluvial")].set_index("class").n
    cflu = lc_m[lc_m.layer == "fluvial"].set_index("class")
    pflu = lc_m[lc_m.layer == "pluvial"].set_index("class")
    t4b_ver = lv.rename_axis("check").reset_index().assign(passed=lambda d: d.passed.map({True: "yes", False: "no"}))

    # ---- Kutunku
    kp = ppl[(ppl.level == "ward") & (ppl.unit == "Kutunku")].set_index("product")
    ghs, wp = [p for p in kp.index if p.startswith("GHS")][0], [p for p in kp.index if p.startswith("World")][0]
    dry, wet = ks[ks.season == "dry"].iloc[0], ks[ks.season == "wet"].iloc[0]
    k_wz = kc["wet scene: share of clear ward pixels in zone that are water (MNDWI > 0)"]
    k_wo = kc["wet scene: share of clear ward pixels outside zone that are water"]

    T = f"""# Phase 4: validation of the flood map against reported flood events

*Generated by `src/s36_validation_doc.py` from the CSVs in `data/processed/` and `data/processed/validation/`.*

## Summary

- **Event log.** {ev.event_id.nunique()} reported flood events in the FCT ({years[0]}–{years[-1]}), {len(ev)} rows
  (one row per place per event), from {pubs.size} publishers and agency statements. {len(rej)} further items were read
  and rejected (outside the FCT, outside 2010–2026, too vague, duplicate, not geocodable, not a flood);
  {len(na)} pages refused automated access (HTTP 403/404) and were **not** used.
- **Headline** (flood score v2 central, zone within {MAIN_BUFFER} m, places used in tuning left out, n = {int(H.n)}):
  hit rate **{pct(H.hit_rate, 0)}** ({iv(H.hit_lo, H.hit_hi, lambda x: pct(x, 0))}); share of settled land flagged by the same
  rule **{pct(H.settled_share, 0)}**; **lift {f2(H.lift)}** ({iv(H.lift_lo, H.lift_hi)}). Population-weighted random settled
  points: {pct(H.random_ghs, 0)} (GHS-POP) and {pct(H.random_wp, 0)} (WorldPop) hit.
- **Not robust.** Lift is above 1 in {int(hr.variants_above_1)} of {int(hr.variants)} variants. Its lower 95 % bound is above 1 in
  {int(hr.variants_lower_bound_above_1)}, but only where every place, event or not, counts as a hit ({degen}: hit rate 100 %, interval
  of zero width, lift {f2(dg.lift.min())}–{f2(dg.lift.max())}); in every other variant the interval includes 1. Reported flood places are **not** distinguishable
  from an ordinary settled place by this test. The threshold-free check (AUC of the flood score) agrees: {f2(au_h.auc.min())}–{f2(au_h.auc.max())}.
- **Layers tested separately (Phase 4b, post-hoc; section 4b).** Neither layer does better than ordinary settled land.
  Fluvial ({FLU.definition}, {MAIN_BUFFER} m): {int(FLU.hits)} of {int(FLU.n)} held-out places, settled land flagged
  {pct(FLU.settled_share, 0)}, **lift {lift_iv(FLU)}**. Pluvial ({PLU.definition}): **lift {lift_iv(PLU)}**. Height above
  drainage with no cut-off gives AUC {f2(hand_auc.auc)} ({iv(hand_auc.auc_lo, hand_auc.auc_hi)}). An earlier version of this
  document said the fluvial layer "separates hits from misses". **That does not hold.** It was a comparison among event
  places only, and a hit is defined by flood v2, which is built partly from the fluvial layer. The test is weak: at this
  setting the smallest lift it could detect is {f2(FLU.min_detectable_lift)} (largest possible {f2(FLU.max_possible_lift)}).
  So this is **no evidence of skill**, not evidence that skill is absent.
- **Misses.** All {len(gw)} Gwagwalada rows are hits {'in every central and high variant' if gw_all else 'in the headline variant'},
  and all {len(street)} street-precision rows are hits. The misses are city-district and estate floods whose reported
  causes are blocked drains, culverts and building on waterways. These are processes the terrain-based map does not represent.
- **Kutunku.** The high exposure is **real in kind, probably overstated in size**: see section 6.

## 1. Event log

`data/processed/flood_events.csv` (one row per place per event), `flood_events_rejected.csv`,
`flood_sources_not_accessible.csv`; built by `src/s32_flood_events.py`. Every row was read on the source page (accessed
14 Dec 2026). Quotes are verbatim and under 15 words. Deaths and displacement are as stated in the source (blank = not stated).

**Search.** Web searches for FCT flood reports 2010–2026 in Nigerian news outlets (including Premium Times, Punch,
Daily Trust, Vanguard, Channels, TheCable), FEMA / NEMA statements and ReliefWeb. The FCT Flood Guide (Phase 1b) is a
forecast and gives no dated events. Kept rows come from: {', '.join(sorted(pubs.index))}. Robots.txt and paywalls were
respected; pages that refused automated access were not used, even when another site quoted them. Every source with
URL and access date is listed in `docs/sources.md` (section 15).

**Coverage is uneven.** Kept events come from {', '.join(years)}. No accessible, dated, geocodable report was found for
2010–2013 or 2015–2016, and many 2024–2026 reports (Sahara Reporters, The Guardian, TheCable, Leadership, AllAfrica
copies) refused access. Reports concentrate on AMAC estates and city districts, where news outlets are, so the log
over-represents urban, drainage-driven flooding and under-represents rural river flooding.

**Geocoding** (method and note recorded per row): OSM named features (HOT Raw Data API snapshot, `src/s31_osm_named.py`,
ODbL); GRID3 school and health-facility points named after the community (centroid after dropping points > 1 km from
the median; a village proxy); a point on a named OSM street nearest the named district; the Phase 1b Trademore pin; the
midpoint of two OSM points for a bridge "linking A and B". **Precision classes:** exact point / street / neighbourhood /
ward. No report gave an exact point. Ward-level rows (a district or town named without a smaller place) stay in the
log but are **not tested**.

**Hold-out.** A row is flagged `used_in_tuning` if it is geocoded to one of the 7 Phase 1b sanity places (Trademore,
Lugbe, Lokogoma, Galadimawa, Yangoji, Kwali, Jabi) or lies within 1 km of one. Results are given with and without
them; the headline uses **without**.

{md(t_prec)}

{md(t_meth)}

{md(t_cn)}

Rejected items:
{md(t_rej)}

All rows:
{md(t_ev)}

## 2. Method

`src/s33_validation.py`. Zone = flood score v2 ≥ 0.5 (low / central / high variants, 100 m). An exact point is a hit
if its own cell is in the zone; a street or neighbourhood row is a hit if any zone cell lies within the buffer
({MAIN_BUFFER} m main; 100 m and 500 m variants).

- **Settled share**: the share of settled 100 m cells in the FCT (GHSL settled mask) whose centre would count as a hit
  under the same rule and the same precision mix. **Lift = hit rate ÷ settled share**.
- **Random baseline**: {N_RANDOM:,} random points on settled land, drawn in proportion to population (GHS-POP and WorldPop
  separately), each placed uniformly inside its cell, tested with the same rule.
- **Intervals**: bootstrap over event rows ({N_BOOT:,} resamples; for a 0/1 outcome this is a binomial draw), and over the
  random points for the baseline.
- **Variants**: 3 flood variants × 3 buffers × all rows / unique places (one row per geocoded point) × with / without
  tuning places. **Robust** = lift > 1 in every variant.
- **Supplement without a threshold**: AUC of the flood score (maximum within 0, 100 or 250 m) at the event places
  against the population-weighted random points (0.5 = no better than random).

## 3. Results

{md(t_head)}

![hit rate vs baselines](../figures/phase4/hit_rate_vs_baselines.png)

### Robustness
{md(t_rb)}

**Why the test cannot separate places.** The zone is a fine network along every valley and run-off path, so
{pct(H.settled_share, 0)} of settled land has a zone cell within {MAIN_BUFFER} m (and
{pct(row('without tuning', b=500).settled_share, 0)} within 500 m in the central variant). A test that almost every place
passes cannot show skill. At 100 m the event hit rate is close to the settled share in the central variant
({pct(row('without tuning', b=100).hit_rate, 0)} vs {pct(row('without tuning', b=100).settled_share, 0)}). Lift is above 1
mainly in the low variant ({f2(row('without tuning', v='low', b=100).lift)} at 100 m), but its interval includes 1.

### Threshold-free check (without tuning places, GHS-POP-weighted random points)
{md(t_auc)}

### All variants
{md(t_all)}

## 4. Breakdowns (central, {MAIN_BUFFER} m)

### By council
{md(t_bc)}

### By precision class
{md(t_bp)}

![hit rate by precision](../figures/phase4/hit_rate_by_precision.png)

### By layer (held-out rows: which 30 m layer lies within the buffer)
{md(t_bl)}

Here a layer counts as present if any one of its 30 m cells lies within {MAIN_BUFFER} m. On that rule the pluvial layer
is present at every tested place. The fluvial layer is present at {hit_flu} of the {int(held[hcol].sum())} held-out hits
and at {miss_flu} of the {len(m_held)} misses. **This does not show that the fluvial layer has skill.** A hit means a
flood v2 zone lies within the buffer, and flood v2 is built partly from the fluvial layer. So the fluvial layer is
expected to sit near hits, and the table compares event places only with each other, never with ordinary settled land.
Section 4b makes that comparison. The Aqueduct river-flood layer (100-year, reference only) reaches
{int(held.layer_aqueduct_rp100.sum())} held-out rows.

![events map](../figures/phase4/events_hit_miss_map.png)

## 4b. Fluvial and pluvial layers tested separately (post-hoc)

`src/s40_validation_layers.py`; `layers_summary.csv`, `layers_auc.csv`, `class_hit_rates.csv`, `power.csv`,
`event_classes.csv`, `layers_fluvial_verdict.csv`; tests in `tests/test_phase4b.py`.

**Everything in this section is post-hoc.** It was decided after the Phase 4 results were seen, and it does not change
the Phase 4 headline. Flood v2 is only read here, not changed. The pass rule below was written with the analysis code
and was not committed before the results existed, so treat it as post-hoc too.

**Method.** The two layers are taken from the frozen 30 m zones, without the Aqueduct overlay. The fluvial layer is
FABDEM height above drainage (HAND) at or below 2 / 5 / 10 m. The pluvial layer is the top 5 / 10 / 20 % of FCT land by
wetness index (TWI), plus any depression at least 0.5 m deep. A 100 m cell is in a layer's zone if at least half of its
30 m cells are, the same rule flood v2 uses. The held-out places, buffers (0 / 100 / 250 m), settled baseline and
bootstrap are the same as in Phase 4. **Power:** an exact one-sided binomial test (α = 0.025, power 0.8) gives the
smallest lift each setting could detect. When a layer flags most settled land, even a perfect hit rate gives only a
small lift (largest possible lift = 1 / settled share).

### Headline setting (central, {MAIN_BUFFER} m, held-out rows)
{md(t4b_head)}

With each place counted once ({int(FLU_u.n)} unique places), the fluvial lift is {lift_iv(FLU_u)}.

### All cut-offs and buffers
{md(t4b_grid)}

The lower 95 % bound is above 1 in {n_lo_above_1} of the {n_layer_rows} layer settings.

### Threshold-free check (no cut-off; maximum within the radius; held-out rows)
{md(t4b_auc)}

No AUC against the GHS-POP-weighted baseline, for any layer or score, has a lower bound above 0.5 (highest lower
bound {f2(auc_lo_max)}).

### By reported flood type (central, {MAIN_BUFFER} m)
Each row of the event log was hand-coded from the report text as **river / valley** ({ccount.get('river/valley', 0)} rows) or
**urban drainage / flash** ({ccount.get('urban drainage/flash', 0)} rows), with {ccount.get('not stated', 0)} rows **not stated**.
`event_classes.csv` gives the deciding text, where it comes from, and whether the report gives mixed signals. A test
checks that each deciding text appears word for word in the text it cites. Rainfall words alone decide only when the
report gives nothing else.

{md(t4b_cls)}

The fluvial layer catches river / valley rows at about the same rate as drainage rows
({int(cflu.loc['river/valley', 'hits'])} of {int(cheld['river/valley'])} against {int(cflu.loc['urban drainage/flash', 'hits'])} of
{int(cheld['urban drainage/flash'])}). Neither rate is above the share of settled land the layer flags. The pluvial layer
catches {int(pflu.loc['river/valley', 'hits'])} of {int(cheld['river/valley'])} river / valley rows (lift
{f2(pflu.loc['river/valley', 'lift'])}). Its Wilson interval ({iv(pflu.loc['river/valley', 'hit_lo'], pflu.loc['river/valley', 'hit_hi'], lambda x: pct(x, 0))})
includes the settled share ({pct(pflu.loc['river/valley', 'settled_share'], 0)}), and this split was not planned in
advance, so it is not a finding. With {int(cheld['river/valley'])} river / valley rows the test can only rule out very
large effects.

### Fluvial pass rule
{md(t4b_ver)}

**Verdict: the fluvial layer fails.** Measured against ordinary settled land, it gives no evidence that it marks where
floods are reported. That includes river and valley floods. No pass rule was set for the pluvial layer. It does no
better: its lower bound is not above 1 in any setting, and at the widest cut-off it flags so much settled land
(largest possible lift {f2(lrow('pluvial', 'high').max_possible_lift)}) that it could not show skill even if it had some.

## 5. Misses

{md(t_ms)}

Likely reasons are assigned from each row's own evidence: the reported cause, how it was geocoded and the distance to
the nearest zone cell (`misses.csv`). Three patterns:

- **Drainage and construction.** Most misses are in AMAC estates and districts (Lokogoma, Utako, Wuye, Gudu, Guzape,
  Damangaza). The reports blame blocked or undersized drains, culverts and building on waterways. These are local
  pluvial floods that a 30 m terrain model does not see.
- **Geocoding.** Districts are geocoded to their centre point. Lokogoma is geocoded to Basic Estate (the Phase 1b point;
  flood score 0.03), but the flooded estates lie along the stream. Villages are geocoded to their school or clinic, often
  on higher ground than the stream bank.
- **Near misses.** {int(ms.hit_at_500m.sum())} of {len(ms)} misses have a zone cell within 500 m (`hit_at_500m`); the nearest zone
  cell is {ms.dist_zone_m.min():.0f}–{ms.dist_zone_m.max():.0f} m away.

## 6. Kutunku check (Gwagwalada town)

`src/s34_kutunku.py`; `kutunku_check.csv`, `kutunku_scenes.csv`, `kutunku_events.csv`.

![Kutunku](../figures/phase4/kutunku_check.jpg)

- **Exposure figure under test (Phase 3):** {pct(kp.loc[ghs, 'flood_share_central'], 0)} (GHS-POP) /
  {pct(kp.loc[wp, 'flood_share_central'], 0)} (WorldPop) of the ward's people are in flood zones. Here
  {pct(kc['share of settled cells in flood zone (central)'], 0)} of its settled cells are in the zone (low
  {pct(kc['share of settled cells in flood zone (low)'], 0)}, high {pct(kc['share of settled cells in flood zone (high)'], 0)}).
- **Terrain.** The ward is bounded on the south and west by a river bend, and three tributary valleys run
  through the town. {pct(kc['  of which fluvial layer'], 0)} of the ward's zone comes from the fluvial (valley)
  layer. The median height above the nearest drainage (HAND) is {kc['median HAND in ward flood zone (m)']:.1f} m inside the
  zone and {kc['median HAND in ward outside zone (m)']:.1f} m outside it. Zone cells are a median
  {kc['median distance from zone cell to mapped stream (m)']:.0f} m from a mapped stream. The zone follows real low ground.
- **Imagery.** Sentinel-2: dry season {dry.date} ({dry.scene_cloud_pct:.1f} % cloud) and rainy season {wet.date}
  ({wet.scene_cloud_pct:.1f} % cloud, ward {wet.ward_masked_pct:.0f} % masked). Dense housing reaches the river bank
  and fills the tributary valleys. In the rainy scene, water (MNDWI > 0) covers {pct(k_wz)} of clear ward pixels in the
  zone against {pct(k_wo)} outside it. That water is the river channel itself; no standing floodwater is visible in
  the built-up valleys on that date (late October, after the main floods).
- **Reports.** {len(ke)} logged rows lie in or within 2 km of the ward: the July 2020 Gwagwalada floods (Angwan Dodo,
  Dagiri by the river bank, the Gwagwalada bridge, the town) and one person missing in a flooded culvert in
  Gwagwalada town on 9 Sep 2026. All testable ones are hits.

**Verdict: real in kind, probably overstated in size.** Kutunku really is a densely built river-bend and valley-floor
ward with recurring reported floods, so its high *ranking* looks right. The {pct(kp.loc[ghs, 'flood_share_central'], 0)}–{pct(kp.loc[wp, 'flood_share_central'], 0)} share depends on zone bands
(roughly 200–400 m wide along the tributaries, measured by eye against the 1 km scale bar) that are wider than the channels visible in the imagery. One clear
rainy-season scene cannot confirm flooding there, and a 30 m DEM has metre-level errors under dense roofs. Treat the
ward's share as an upper-range estimate. Use the low variant ({pct(kp.loc[ghs, 'flood_share_low'], 0)} GHS-POP /
{pct(kp.loc[wp, 'flood_share_low'], 0)} WorldPop) as the cautious figure.

## 7. What this means for the project

- The flood map marks **flood-prone terrain**: valley floors, river banks and depressions. The reported events it
  catches include river-side villages and towns (Gwagwalada, Zuba, Giri, Dagiri, Yaba, Abattoir). But it catches them no
  more often than it catches ordinary settled places, and this holds for the fluvial layer alone and for river / valley
  events alone (section 4b). So the map is a description of terrain. It has not been shown to predict floods.
- It does **not** predict **drainage-driven** flooding in planned districts and estates. That is most of what Abuja
  news reports, and it is caused by blocked or undersized drains and by building on waterways.
- Exposure numbers from Phases 2–3 should be read as *living on flood-prone terrain*, not as *where floods are
  reported*. They should not be described as validated: the event test gives no evidence of skill beyond the settled
  baseline (lift {f2(H.lift)}, interval {iv(H.lift_lo, H.lift_hi)}).
- The sample is small (n = {int(H.n)} held-out rows) and geocoded mostly to neighbourhood level, so the test has little
  power: the 95 % interval on the headline lift spans {f2(H.lift_lo)}–{f2(H.lift_hi)}. Exact-point event data (for example FEMA incident coordinates, if
  released) would allow a sharper test.

## Frozen flood layer (Phase 3b)

The flood v2 layer validated here is **frozen**: Phase 3b and later revisions read it but do not change it. Its files
(git-ignored, rebuilt by `src/s20_flood_v2.py`) have these SHA-256 hashes (`data/processed/flood_v2_sha256.csv`;
`tests/test_phase3b.py` checks that the local files still match):

{md(hz.assign(sha256=hz.sha256.map(lambda h: f"`{h}`"), bytes=hz.bytes.map(lambda b: f"{b:,}")))}

## Outputs

| file | content |
|---|---|
| `data/processed/flood_v2_sha256.csv` | SHA-256 of the frozen flood v2 files |
| `data/processed/flood_events.csv` | event log, one row per place per event |
| `data/processed/flood_events_rejected.csv` | items read and not kept, with reason |
| `data/processed/flood_sources_not_accessible.csv` | pages that refused access (not used) |
| `validation/event_hits.csv` | per row: hit flags (3 variants × 3 buffers), layer flags, distance, score, HAND |
| `validation/validation_summary.csv` | hit rate, settled share, lift, random baselines, 95 % intervals, all variants |
| `validation/robustness.csv`, `validation/score_auc.csv` | robustness counts; threshold-free AUC check |
| `validation/by_council.csv`, `by_precision.csv`, `by_layer.csv`, `misses.csv`, `ward_rows_not_tested.csv` | breakdowns |
| `validation/kutunku_*.csv` | Kutunku check |
| `validation/layers_summary.csv`, `layers_auc.csv`, `power.csv` | Phase 4b: fluvial / pluvial hit rate, lift, AUC, detectable lift |
| `validation/event_classes.csv`, `class_hit_rates.csv` | Phase 4b: hand-coded flood type per row; hit rates by type |
| `validation/layers_fluvial_verdict.csv` | Phase 4b: fluvial pass rule |
| `figures/phase4/*.png` | the four figures above |
"""
    (DOCS / "04_validation.md").write_text(T, encoding="utf-8")
    print("wrote docs/04_validation.md", len(T))


if __name__ == "__main__":
    main()

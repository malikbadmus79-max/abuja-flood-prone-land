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
- **What holds up.** The **fluvial** (valley / stream) layer separates hits from misses: it lies within the buffer of
  {hit_flu} of the {int(held[hcol].sum())} held-out hits and of {miss_flu} of the {len(m_held)} held-out misses. All {len(gw)} Gwagwalada rows are hits
  {'in every central and high variant' if gw_all else 'in the headline variant'}, and all {len(street)} street-precision rows are hits. The misses
  are city-district and estate floods whose reported causes are blocked drains, culverts and building on waterways:
  processes the terrain-based map does not represent.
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

The pluvial layer lies within {MAIN_BUFFER} m of every tested place, so it cannot discriminate. The fluvial layer does:
it is present at {hit_flu} of the {int(held[hcol].sum())} held-out hits and at {miss_flu} of the {len(m_held)} misses. The
Aqueduct river-flood layer (100-year, reference only) reaches {int(held.layer_aqueduct_rp100.sum())} held-out rows.

![events map](../figures/phase4/events_hit_miss_map.png)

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

- The flood map marks **terrain-driven, valley and river flooding**: the reported events it catches are river-side
  villages and towns (Gwagwalada, Zuba, Giri, Dagiri, Yaba, Abattoir) and city spots on valley floors.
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
| `figures/phase4/*.png` | the four figures above |
"""
    (DOCS / "04_validation.md").write_text(T, encoding="utf-8")
    print("wrote docs/04_validation.md", len(T))


if __name__ == "__main__":
    main()

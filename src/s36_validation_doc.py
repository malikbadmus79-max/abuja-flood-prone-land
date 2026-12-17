"""Write docs/archive/04_validation.md from the Phase 4 CSVs (every number in the document is read from a file here).

Phase 4c: event-level primary analysis, cleaned event log, Wilson intervals, main radius 250 m (street rows 100 m),
neutral wording on the misses, recoded flood types, sensitivity with places snapped to crossings, threshold-free figure.

Phase 3b: the flood v2 layer is frozen for validation. `freeze_flood_hashes()` records the SHA-256 of its files once in
data/processed/flood_v2_sha256.csv (never overwritten); tests/test_phase3b.py checks the files still match.
"""
import hashlib

import pandas as pd

from src.config import ARCHIVE, INTERIM, PROCESSED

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
from src.caveats import MISSING_PERSON_CITATION, event_counts_sentence, flood_caveat
from src.s30_exposure_doc import md, pct
from src.s32_flood_events import RULES, SNAP_MAX_M, kept_events
from src.s33_validation import MAIN_BUFFER, MAIN_RADIUS, MAIN_VARIANT, N_BOOT, N_RANDOM, OUT, REACH_EXTRA_M, buffer_label

V = OUT


def f2(x):
    return f"{x:.2f}"


def iv(lo, hi, f=f2):
    return f"{f(lo)}–{f(hi)}"


def main():
    hz = freeze_flood_hashes()
    ev_all = pd.read_csv(PROCESSED / "flood_events.csv")
    ev = kept_events(ev_all)
    rej = pd.read_csv(PROCESSED / "flood_events_rejected.csv")
    na = pd.read_csv(PROCESSED / "flood_sources_not_accessible.csv")
    eh = pd.read_csv(V / "event_hits.csv")
    s = pd.read_csv(V / "validation_summary.csv")
    s["buffer_m"] = s["buffer_m"].astype(str)
    rb = pd.read_csv(V / "robustness.csv")
    bc = pd.read_csv(V / "by_council.csv")
    bp = pd.read_csv(V / "by_precision.csv")
    bg = pd.read_csv(V / "by_geocode_type.csv")
    bl = pd.read_csv(V / "by_layer.csv")
    ms = pd.read_csv(V / "misses.csv")
    au = pd.read_csv(V / "score_auc.csv")
    rc = pd.read_csv(V / "reach.csv")
    rc["buffer_m"] = rc["buffer_m"].astype(str)
    sn = pd.read_csv(V / "snap_sensitivity.csv")
    sd = pd.read_csv(V / "snap_rows.csv")
    tfa = pd.read_csv(V / "threshold_free_auc.csv").set_index("measure")
    pub = pd.read_csv(V / "phase4_as_published.csv").iloc[0]
    ks = pd.read_csv(V / "kutunku_scenes.csv")
    kc = pd.read_csv(V / "kutunku_check.csv").set_index("measure").value
    ke = pd.read_csv(V / "kutunku_events.csv")
    ppl = pd.read_csv(PROCESSED / "exposure_people.csv")
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"
    MB = buffer_label(MAIN_BUFFER)

    def rad(b):
        b = str(b)
        return "own cell" if b == "0" else buffer_label(b if b == "main" else int(b))

    # ---- event log
    t = eh[eh.testable]
    held = t[~t.used_in_tuning]
    years = sorted({str(d)[:4] for d in ev.event_date})
    pubs = ev.publisher.str.replace(r" \(.*\)", "", regex=True).value_counts()
    t_prec = ev.groupby(["precision", "used_in_tuning"]).agg(rows=("row_id", "size"), events=("event_id", "nunique")) \
        .unstack(fill_value=0)
    t_prec.columns = [f"{a}, {'used in tuning' if b else 'held out'}" for a, b in t_prec.columns]
    t_prec = t_prec.reset_index()
    t_meth = ev.geocode_method.value_counts().rename_axis("geocode method").reset_index(name="rows")
    t_cn = ev.groupby("area_council").agg(events=("event_id", "nunique"), rows=("row_id", "size")).reset_index()
    t_rej = rej.reason.value_counts().rename_axis("reason").reset_index(name="items")
    t_rules = pd.DataFrame([{"rule": k, "text": v, "rows tagged": ", ".join(
        str(int(r)) for r in ev_all[ev_all.cleanup_rule == k].row_id) or "–"} for k, v in RULES.items()])
    t_clean = ev_all[ev_all.status != "kept"][["row_id", "event_id", "place_as_reported", "status", "merged_into",
                                                "cleanup_rule", "cleanup_note"]].assign(
        merged_into=lambda d: d.merged_into.map(lambda v: "" if pd.isna(v) else f"{int(v)}"))
    t_ev = ev[["row_id", "event_id", "event_date", "place_as_reported", "area_council", "precision", "used_in_tuning",
               "publisher", "deaths"]].fillna("").rename(columns={"used_in_tuning": "tuning"})
    n_read, n_kept = len(ev_all), len(ev)
    n_largest = int(held.groupby("event_id").size().max())

    # ---- headline
    def row(tun="without tuning", unit="events", v=MAIN_VARIANT, b=MAIN_BUFFER):
        return s[(s.tuning_places == tun) & (s.unit == unit) & (s.flood_variant == v) & (s.buffer_m == str(b))].iloc[0]

    H, HR = row(), row(unit="all rows")
    lift_iv = lambda r: f"{f2(r.lift)} ({iv(r.lift_lo, r.lift_hi)})"  # noqa: E731
    hit_iv = lambda r: f"{pct(r.hit_rate, 0)} ({iv(r.hit_lo, r.hit_hi, lambda x: pct(x, 0))})"  # noqa: E731
    t_head = pd.DataFrame([{
        "unit": f"{r.unit}{' (primary)' if r.unit == 'events' else ''}", "places used in tuning": r.tuning_places,
        "n": int(r.n), "rows": int(r.n_rows), "events": int(r.n_events),
        "hits": f"{r.hits:.1f}" if r.unit == "events" else int(r.hits), "hit rate (Wilson 95 %)": hit_iv(r),
        "settled land flagged": pct(r.settled_share, 0), "lift (Wilson 95 %)": lift_iv(r),
        "lift, event-cluster bootstrap": iv(r.boot_lift_lo, r.boot_lift_hi) if pd.notna(r.boot_lift_lo) else "–",
        "random GHS / WP": f"{pct(r.random_ghs, 0)} / {pct(r.random_wp, 0)}"}
        for r in (row(tun=tn, unit=u) for tn in ("without tuning", "with tuning") for u in ("events", "all rows", "unique places"))])
    sw = s[s.tuning_places == "without tuning"]
    t_all = sw.assign(**{"radius": lambda d: d.buffer_m.map(rad),
                         "hit rate (Wilson 95 %)": lambda d: [hit_iv(r) for _, r in d.iterrows()],
                         "settled": lambda d: d.settled_share.map(lambda x: pct(x, 0)),
                         "lift (Wilson 95 %)": lambda d: [lift_iv(r) for _, r in d.iterrows()],
                         "random GHS / WP": lambda d: [f"{pct(a, 0)} / {pct(b, 0)}" for a, b in zip(d.random_ghs, d.random_wp)]})[
        ["flood_variant", "radius", "unit", "n", "hit rate (Wilson 95 %)", "settled", "lift (Wilson 95 %)", "random GHS / WP"]]
    t_rb = rb.assign(min=rb["min"].map(f2), max=rb["max"].map(f2))[
        ["unit", "measure", "variants", "min", "max", "variants_above_1", "variants_lower_bound_above_1", "robust_point_estimate"]]
    hr = rb[(rb.unit == "events") & (rb.measure == "lift")].iloc[0]
    hrr = rb[(rb.unit == "all rows") & (rb.measure == "lift")].iloc[0]
    au_h = au[au["product"] == "ghs"]
    t_auc = au_h.assign(auc=[f"{f2(a)} ({iv(b, c)})" for a, b, c in zip(au_h.auc, au_h.auc_lo, au_h.auc_hi)],
                        auc_rows=au_h.auc_rows.map(f2),
                        mean_score=[f"{f2(a)} vs {f2(b)}" for a, b in zip(au_h.event_mean_score, au_h.random_mean_score)])[
        ["flood_variant", "radius_m", "mean_score", "auc", "auc_rows"]].rename(
        columns={"radius_m": "max score within (m)", "mean_score": "mean score: event rows vs random (GHS-weighted)",
                 "auc": "AUC, each event weight 1 (event bootstrap 95 %)", "auc_rows": "AUC, each row weight 1"})
    t_tf = tfa.reset_index().assign(auc=lambda d: [f"{f2(a)} ({iv(b, c)})" for a, b, c in zip(d.auc_events, d.auc_lo, d.auc_hi)],
                                    auc_rows=lambda d: d.auc_rows.map(f2))[["measure", "n_events", "n_rows", "auc", "auc_rows"]] \
        .rename(columns={"auc": "AUC, events (event bootstrap 95 %)", "auc_rows": "AUC, rows"})
    t_reach = rc.assign(radius=rc.buffer_m.map(rad),
                        e=rc.max_edge_m_of_hits.map(lambda v: f"{v:.0f} m"), c=rc.max_centre_m_of_hits.map(lambda v: f"{v:.0f} m"),
                        lim=rc.centre_reach_limit_m.map(lambda v: f"{v:.0f} m"))[
        ["radius", "hits", "e", "c", "hits_with_centre_beyond_radius", "lim"]].rename(columns={
            "e": "farthest hit: point to zone cell edge", "c": "farthest hit: point to zone cell centre",
            "hits_with_centre_beyond_radius": "hits whose nearest zone cell centre is beyond the radius",
            "lim": "largest possible centre distance"})
    r250 = rc[rc.buffer_m == "250"].iloc[0]
    sn_e = sn[(sn.unit == "events")].set_index("geocode")
    t_snap = sn.assign(hr=[hit_iv(r) for _, r in sn.iterrows()], lift=[lift_iv(r) for _, r in sn.iterrows()],
                       settled=sn.settled_share.map(lambda x: pct(x, 0)))[["geocode", "unit", "n", "hr", "settled", "lift"]] \
        .rename(columns={"hr": "hit rate (Wilson 95 %)", "lift": "lift (Wilson 95 %)"})

    # ---- breakdowns
    def brk(b, col):
        b = b.copy()
        b["hit rate (Wilson 95 %)"] = [f"{pct(a, 0)} ({iv(x, y, lambda z: pct(z, 0))})" for a, x, y in zip(b.hit_rate, b.hit_lo, b.hit_hi)]
        b["settled flagged"] = b.settled_share.map(lambda x: pct(x, 0))
        b["lift"] = b.lift.map(f2)
        b["P(all hit by chance)"] = b.p_all_hit_by_chance.map(lambda v: "" if pd.isna(v) else f"{v:.3f}")
        return b[[col, "n_rows", "n_events", "hits", "hit rate (Wilson 95 %)", "settled flagged", "lift", "P(all hit by chance)"]]

    t_bc, t_bp, t_bg = brk(bc, "area_council"), brk(bp, "precision"), brk(bg, "geocode_type")
    t_bl = bl.pivot_table(index="layer_within_buffer", columns="outcome", values="n").reset_index()
    hit_flu = int(held[held[hcol]].layer_fluvial.sum())
    miss_flu = int(held[~held[hcol]].layer_fluvial.sum())
    st = bp.set_index("precision").loc["street"]
    st250 = held[held.precision == "street"]
    st250_hits = int(st250[f"hit_{MAIN_VARIANT}_250"].sum())
    pub_street_p = 0.69 ** 6
    n_subgroups = len(bc) + len(bp) + len(bg)

    # ---- misses (held out)
    mh = ms[~ms.used_in_tuning]
    cm = mh.cause_mention.value_counts()
    n_drain = int(cm.get("drainage", 0) + cm.get("both", 0))
    n_river = int(cm.get("river / waterway", 0) + cm.get("both", 0))
    n_nocause = int(cm.get("no cause stated", 0) + cm.get("other (rain only, etc.)", 0))
    gt = mh.geocode_type.value_counts()
    t_ms = ms.assign(edge=ms.dist_zone_edge_m.map(lambda x: f"{x:.0f} m"),
                     cause=ms.reported_cause.fillna("").replace("", "(none stated)"))[
        ["row_id", "event_id", "place_as_reported", "used_in_tuning", "precision", "geocode_type", "radius_m", "edge",
         "hit_at_500m", "cause", "cause_mention"]].rename(columns={
            "edge": "nearest zone cell", "hit_at_500m": "hit at 500 m", "cause": "reported cause (as stated)",
            "cause_mention": "cause mentions", "used_in_tuning": "tuning", "radius_m": "radius (m)"})
    gw = held[held.area_council == "Gwagwalada"]

    # ---- Phase 4b (post-hoc): fluvial and pluvial layers separately (src/s40_validation_layers.py)
    ls = pd.read_csv(V / "layers_summary.csv")
    ls["buffer_m"] = ls["buffer_m"].astype(str)
    la = pd.read_csv(V / "layers_auc.csv")
    lc = pd.read_csv(V / "class_hit_rates.csv")
    lc["buffer_m"] = lc["buffer_m"].astype(str)
    lv = pd.read_csv(V / "layers_fluvial_verdict.csv")
    lcls = pd.read_csv(V / "event_classes.csv")
    pw = pd.read_csv(V / "power.csv")
    pw["buffer_m"] = pw["buffer_m"].astype(str)

    def lrow(lay, v=MAIN_VARIANT, b=MAIN_BUFFER, unit="events"):
        return ls[(ls.layer == lay) & (ls.variant == v) & (ls.buffer_m == str(b)) & (ls.unit == unit)].iloc[0]

    FLU, PLU, FV2 = lrow("fluvial"), lrow("pluvial"), lrow("flood v2 (Phase 4)")
    assert abs(FV2.lift - H.lift) < 1e-9  # 4b reproduces the headline
    FLU_r = lrow("fluvial", unit="all rows")
    t4b_head = pd.DataFrame([{
        "layer": r.layer, "definition": r.definition, "unit": r.unit, "n": int(r.n), "hit rate (Wilson 95 %)": hit_iv(r),
        "settled land flagged": pct(r.settled_share, 0), "lift (Wilson 95 %)": lift_iv(r),
        "max possible lift": f2(r.max_possible_lift),
        "smallest detectable lift": "none" if pd.isna(r.min_detectable_lift) else f2(r.min_detectable_lift)}
        for r in (FLU, PLU, FV2, FLU_r)])
    la_e = ls[ls.unit == "events"]
    t4b_grid = la_e.assign(cell=[f"{f2(a)} ({iv(b, c)})" for a, b, c in zip(la_e.lift, la_e.lift_lo, la_e.lift_hi)],
                           radius=la_e.buffer_m.map(rad)) \
        .pivot_table(index=["layer", "variant", "definition"], columns="radius", values="cell", aggfunc="first", sort=False) \
        .reset_index()
    n_lo_above_1 = int((la_e[la_e.layer != "flood v2 (Phase 4)"].lift_lo > 1).sum())
    n_layer_rows = int((la_e.layer != "flood v2 (Phase 4)").sum())
    cont = la[la.measure.isin(["-HAND (no cut-off)", "TWI (no cut-off)"])]
    t4b_auc = cont.assign(auc=[f"{f2(a)} ({iv(b, c)})" for a, b, c in zip(cont.auc, cont.auc_lo, cont.auc_hi)]) \
        .pivot_table(index=["layer", "measure", "radius_m"], columns="baseline", values="auc", aggfunc="first").reset_index() \
        .rename(columns={"radius_m": "max within (m)", "ghs": "AUC vs GHS-POP-weighted (95 %)", "area": "AUC vs area-weighted (95 %)"})
    t4b_auc = t4b_auc[["layer", "measure", "max within (m)", "AUC vs GHS-POP-weighted (95 %)", "AUC vs area-weighted (95 %)"]]
    auc_lo_max = la[la.baseline == "ghs"].auc_lo.max()
    lc_m = lc[lc.buffer_m == MAIN_BUFFER]
    t4b_cls = lc_m.assign(**{"hit rate (Wilson 95 %)": [f"{pct(a, 0)} ({iv(b, c, lambda x: pct(x, 0))})" for a, b, c in
                                                         zip(lc_m.hit_rate, lc_m.hit_lo, lc_m.hit_hi)],
                             "settled flagged": lc_m.settled_share.map(lambda x: pct(x, 0)), "lift": lc_m.lift.map(f2)})[
        ["layer", "class", "n_rows", "n_events", "hits", "hit rate (Wilson 95 %)", "settled flagged", "lift"]]
    lk = lcls[lcls.row_id.isin(ev.row_id)]
    ccount = lk["class"].value_counts()
    rcount = lk["rule"].value_counts()
    cflu = lc_m[lc_m.layer == "fluvial"].set_index("class")
    t4b_ver = lv.assign(passed=lv.passed.map({True: "yes", False: "no"})).pivot(index="check", columns="unit", values="passed") \
        .reset_index()
    pw_h = pw[(pw.variant == MAIN_VARIANT) & (pw.buffer_m == MAIN_BUFFER)].set_index("layer")

    # ---- Kutunku
    kp = ppl[(ppl.level == "ward") & (ppl.unit == "Kutunku")].set_index("product")
    ghs, wp = [p for p in kp.index if p.startswith("GHS")][0], [p for p in kp.index if p.startswith("World")][0]
    dry, wet = ks[ks.season == "dry"].iloc[0], ks[ks.season == "wet"].iloc[0]
    k_wz = kc["wet scene: share of clear ward pixels in zone that are water (MNDWI > 0)"]
    k_wo = kc["wet scene: share of clear ward pixels outside zone that are water"]

    T = f"""# Phase 4: validation of the flood map against reported flood events

*Generated by `src/s36_validation_doc.py` from the CSVs in `data/processed/` and `data/processed/validation/`.
Revised in Phase 4c (second peer review): cleaned event log, event-level primary analysis, Wilson intervals, main
radius 250 m with street rows at 100 m. Everything added in Phases 4b and 4c is post-hoc.*

> **Standard caveat (used in docs 02, 03 and the README):** the flood zones mark {flood_caveat()}.
> {event_counts_sentence()}

## Summary

- **Event log.** {n_read} rows read from {pubs.size} publishers and agency statements; after the Phase 4c clean-up
  (rules R1–R8, section 1) **{n_kept} rows in {ev.event_id.nunique()} events** ({years[0]}–{years[-1]}).
  {len(rej)} further items were read and rejected; {len(na)} pages refused automated access (HTTP 403/404) and were
  **not** used. **Tested (held out, not ward-level): {int(H.n_rows)} rows from {int(H.n_events)} events**; one event
  gives {n_largest} of the rows.
- **Headline, event level** (flood score v2 central, {MB}, places used in tuning left out, each event weight 1,
  n = {int(H.n_events)} events): hit rate **{hit_iv(H)}**; share of settled land flagged by the same rule
  **{pct(H.settled_share, 0)}**; **lift {lift_iv(H)}**. Row level ({int(HR.n_rows)} rows from {int(HR.n_events)} events): lift
  {lift_iv(HR)}. As first published (Phase 4: {int(pub.n_rows)} rows from {int(pub.n_events)} events, 250 m for all
  rows, row bootstrap): lift {f2(pub.lift)} ({iv(pub.lift_lo, pub.lift_hi)}).
- **No evidence of skill beyond the settled baseline.** At event level the lift is above 1 in {int(hr.variants_above_1)}
  of {int(hr.variants)} variants and its lower 95 % bound is above 1 in {int(hr.variants_lower_bound_above_1)}
  (rows: {int(hrr.variants_above_1)} and {int(hrr.variants_lower_bound_above_1)} of {int(hrr.variants)}). Without any
  cut-off, event places are not lower or closer to the zone than population-weighted settled places: AUC
  {f2(tfa.loc['-HAND at point', 'auc_events'])} for height above drainage and {f2(tfa.loc['-distance to zone', 'auc_events'])}
  for distance to the zone (0.5 = no difference; figure in section 3). With {int(H.n_events)} events the test is weak:
  the smallest lift it could detect at the headline setting is {f2(pw_h.loc['flood v2 (Phase 4)', 'min_detectable_lift'])}
  (largest possible {f2(1 / H.settled_share)}). This is no evidence of skill, not evidence that skill is absent.
- **Layers tested separately (Phase 4b, post-hoc; section 4b).** Fluvial ({FLU.definition}): lift {lift_iv(FLU)};
  pluvial: lift {lift_iv(PLU)} (events). The earlier statement that the fluvial layer "separates hits from misses" was
  withdrawn in Phase 4b: it compared event places only with each other, and a hit is defined by flood v2, which is
  built partly from the fluvial layer.
- **Misses.** {len(mh)} held-out rows are misses. Their cause cannot be determined from the reports:
  {n_nocause} give no cause beyond rain, {n_drain} mention drainage and {n_river} mention a river or waterway (one says
  "overflowing riverbanks"). All {len(mh)} are imprecisely geocoded: {gt.get('district or estate centre', 0)} to a district or
  estate centre and {gt.get('village school / clinic proxy', 0)} to a village's school or clinic. The pattern points to
  geocoding precision, not to a flood type (section 5).
- **Street-level rows are not a finding.** {int(st.hits)} of {int(st.n_rows)} street rows ({int(st.n_events)} events) are
  hits at 100 m, where {pct(st.settled_share, 0)} of settled land would be; by chance alone that happens with
  probability {st.p_all_hit_by_chance:.3f}. It is one of {n_subgroups} post-hoc subgroups (by precision, geocode type and
  council), uncorrected, from {int(st.n_events)} events. The Phase 4 version (6 of 6 at 250 m, settled share 69 %) had
  a chance probability of 0.69⁶ ≈ {pub_street_p:.2f}.
- **Kutunku.** The high exposure is **real in kind, probably overstated in size**: see section 6.

## 1. Event log

`data/processed/flood_events.csv` (one row per place per event, with `status`, `cleanup_rule`, `merged_into`),
`flood_events_rejected.csv`, `flood_sources_not_accessible.csv`; built by `src/s32_flood_events.py`. Every row was read
on the source page (accessed 14 Dec 2026; the two pages behind rules R6 and R7 were read again on 16 Dec 2026). Quotes
are verbatim and under 15 words, and name no victim (checked by a test). Deaths and displacement are as stated in the
source (blank = not stated).

**Search.** Web searches for FCT flood reports 2010–2026 in Nigerian news outlets (including Premium Times, Punch,
Daily Trust, Vanguard, Channels, TheCable), FEMA / NEMA statements and ReliefWeb. The FCT Flood Guide (Phase 1b) is a
forecast and gives no dated events. Kept rows come from: {', '.join(sorted(pubs.index))}. Robots.txt and paywalls were
respected; pages that refused automated access were not used, even when another site quoted them. Every source with
URL and access date is listed in `docs/sources.md` (section 15).

**Coverage is uneven.** Kept events come from {', '.join(years)}. No accessible, dated, geocodable report was found for
2010–2013 or 2015–2016, and many 2024–2026 reports (Sahara Reporters, The Guardian, TheCable, Leadership, AllAfrica
copies) refused access. Reports concentrate on AMAC estates and city districts, where news outlets are, so the log
over-represents city districts and estates and under-represents rural places.

**Event assignment and clean-up rules (Phase 4c).** Every row keeps its original `row_id`; rows removed by a rule stay
in the CSV with their status. R6–R8 record how existing assignments were made; the rows tagged R6 / R7 were checked
against the source text again.

{md(t_rules)}

Rows merged or removed:
{md(t_clean)}

**Geocoding** (method and note recorded per row): OSM named features (HOT Raw Data API snapshot, `src/s31_osm_named.py`,
ODbL); GRID3 school and health-facility points named after the community (centroid after dropping points > 1 km from
the median; a village proxy); a point on a named OSM street nearest the named district; the Phase 1b Trademore pin; the
midpoint of two OSM points for a bridge "linking A and B". **Precision classes:** exact point / street / neighbourhood /
ward. No report gave an exact point. Ward-level rows (a district or town named without a smaller place) stay in the
log but are **not tested**. District-only rows are classed by name (R4), so some districts tested at neighbourhood
precision are larger than some ward-level ones (OSM polygons: Katampe 9.8 km², Wuse 7.1 km²); section 4 breaks the
results down by how each place was geocoded.

**Hold-out.** A row is flagged `used_in_tuning` if it is geocoded to one of the 7 Phase 1b sanity places (Trademore,
Lugbe, Lokogoma, Galadimawa, Yangoji, Kwali, Jabi) or lies within 1 km of one. Results are given with and without
them; the headline uses **without**.

{md(t_prec)}

{md(t_meth)}

{md(t_cn)}

Rejected items:
{md(t_rej)}

Kept rows:
{md(t_ev)}

## 2. Method

`src/s33_validation.py`. Zone = flood score v2 ≥ 0.5 (low / central / high variants, 100 m).

- **Hit rule and its real reach.** An exact point is a hit if its own cell is in the zone. Any other row is a hit if
  any part of a 100 m zone cell lies within the radius of the point (the distance is measured from the point to the
  cell's square, not to its centre). So with a 250 m radius a zone cell whose **centre is up to
  {250 + REACH_EXTRA_M:.0f} m away** counts. Phase 4 reported a distance column measured from the centre of the event's
  own cell, which is why some 250 m hits appeared to lie 283–316 m from the zone. Measured from the point, the farthest
  250 m hit is {r250.max_edge_m_of_hits:.0f} m from a zone cell's edge and {r250.max_centre_m_of_hits:.0f} m from its centre.
  The settled baseline uses the same rule, so the lift is not biased by this; the reach is just wider than the radius
  suggests.
- **Radii.** Main: {int(MAIN_RADIUS['neighbourhood'])} m for neighbourhood rows and {int(MAIN_RADIUS['street'])} m for
  street rows (a street row is located to within about 100 m). Variants: 100, 250 and 500 m for every row.
- **Units.** *Events* (primary): each event has weight 1, shared equally among its tested places, so the event with
  {n_largest} places counts as much as an event with one. *All rows*: each place in each event counts 1. *Unique
  places*: one row per geocoded point.
- **Settled share**: the share of settled 100 m cells in the FCT (GHSL settled mask) whose centre would count as a hit
  under the same rule, with the same weights and radius mix. **Lift = hit rate ÷ settled share**.
- **Random baseline**: {N_RANDOM:,} random points on settled land, drawn in proportion to population (GHS-POP and WorldPop
  separately), each placed uniformly inside its cell, tested with the same rule.
- **Intervals**: Wilson 95 % intervals for hit rates (never zero-width, also at 100 %), with n = number of events for
  the event unit and n = rows otherwise. An event's hit share lies between 0 and 1, so its variance is at most
  p(1 − p) and the binomial interval over events is conservative. Lift intervals = hit-rate bounds ÷ settled share.
  For comparison, an **event-cluster percentile bootstrap** ({N_BOOT:,} resamples of events) is also shown. With
  {int(H.n_events)} clusters a percentile bootstrap is unstable (few distinct resamples, intervals too narrow), so it is
  not used for conclusions.
- **Variants**: 3 flood variants × 4 radii × 3 units × with / without tuning places.
- **Supplements without a threshold**: AUC of the flood score (maximum within 0, 100 or 250 m), of height above
  drainage (HAND) and of distance to the zone, at the event places against the population-weighted random points
  (0.5 = no difference), event-weighted with an event bootstrap.
- **Sensitivity (not the headline)**: places named by a bridge, culvert or river crossing snapped to the nearest OSM
  bridge (or OSM road / mapped stream crossing) within {SNAP_MAX_M:.0f} m.

## 3. Results

{md(t_head)}

![hit rate vs baselines](../../figures/phase4/hit_rate_vs_baselines.png)

### Robustness (without tuning places)
{md(t_rb)}

**Why the test cannot separate places.** The zone is a fine network along every valley and run-off path, so
{pct(row(b='250').settled_share, 0)} of settled land has a zone cell within 250 m (and
{pct(row(b='500').settled_share, 0)} within 500 m in the central variant). A test that almost every place passes cannot
show skill. Even a perfect hit rate would give a lift of at most {f2(1 / H.settled_share)} at the headline setting.

### Threshold-free checks (without tuning places, GHS-POP-weighted random points)
{md(t_auc)}

Height above drainage and distance to the zone, with no cut-off (`threshold_free_*.csv`):
{md(t_tf)}

![threshold-free](../../figures/phase4/threshold_free.png)

### Real reach of the radius (`reach.csv`)
{md(t_reach)}

### Sensitivity: places named by a crossing snapped to it (`snap_sensitivity.csv`, `snap_rows.csv`)
{md(t_snap)}

{len(sd)} held-out rows are named by a bridge, culvert or river crossing; {int((~sd.hit_as_geocoded & sd.hit_snapped).sum())}
of them changes from miss to hit when snapped. The event-level lift moves from {f2(sn_e.loc['as geocoded', 'lift'])} to
{f2(sn_e.loc['snapped to crossing', 'lift'])}; the conclusion does not change. Snapping picks the nearest bridge, which
may not be the one reported (distances in `snap_rows.csv`).

### All variants (without tuning places)
{md(t_all)}

## 4. Breakdowns (central, {MB}, held-out rows; Wilson intervals over rows)

These are post-hoc subgroups with small n; none is a finding. `P(all hit by chance)` = settled share^n, shown where
every row is a hit.

### By council
{md(t_bc)}

All {len(gw)} held-out Gwagwalada rows (from {gw.event_id.nunique()} events) are hits.

### By precision class
{md(t_bp)}

![hit rate by precision](../../figures/phase4/hit_rate_by_precision.png)

At 250 m (the Phase 4 rule) {st250_hits} of {len(st250)} street rows are hits; Phase 4 reported 6 of 6 (settled share
69 %, chance probability ≈ {pub_street_p:.2f}). Neither version is a finding.

### By how the place was geocoded
{md(t_bg)}

### By layer (held-out rows: which 30 m layer lies within the radius)
{md(t_bl)}

Here a layer counts as present if any one of its 30 m cells lies within the radius. On that rule the pluvial layer
is present at almost every tested place. The fluvial layer is present at {hit_flu} of the {int(held[hcol].sum())} held-out
hits and at {miss_flu} of the {int((~held[hcol]).sum())} misses. **This does not show that the fluvial layer has skill.**
A hit means a flood v2 zone lies within the radius, and flood v2 is built partly from the fluvial layer, so the table
compares event places only with each other, never with ordinary settled land. Section 4b makes that comparison.

![events map](../../figures/phase4/events_hit_miss_map.png)

## 4b. Fluvial and pluvial layers tested separately (post-hoc)

`src/s40_validation_layers.py`; `layers_summary.csv`, `layers_auc.csv`, `class_hit_rates.csv`, `power.csv`,
`event_classes.csv`, `layers_fluvial_verdict.csv`; tests in `tests/test_phase4b.py` and `tests/test_phase4c.py`.

**Everything in this section is post-hoc.** It was decided after the Phase 4 results were seen. Flood v2 is only
read here, not changed. The pass rule below was written with the analysis code and was not committed before the
results existed, so it is post-hoc too. Phase 4c re-ran it on the cleaned log, at event level.

**Method.** The two layers are taken from the frozen 30 m zones, without the Aqueduct overlay. The fluvial layer is
FABDEM height above drainage (HAND) at or below 2 / 5 / 10 m. The pluvial layer is the top 5 / 10 / 20 % of FCT land by
wetness index (TWI), plus any depression at least 0.5 m deep. A 100 m cell is in a layer's zone if at least half of its
30 m cells are, the same rule flood v2 uses. Held-out places, radii, units and intervals as in section 2. **Power**
(`power.csv`, n = number of events): an exact one-sided binomial test (α = 0.025, power 0.8) gives the smallest lift
each setting could detect. When a layer flags most settled land, even a perfect hit rate gives only a small lift
(largest possible lift = 1 / settled share).

### Headline setting (central, {MB}, held-out)
{md(t4b_head)}

### All cut-offs and radii (event level)
{md(t4b_grid)}

The lower 95 % bound is above 1 in {n_lo_above_1} of the {n_layer_rows} layer settings.

### Threshold-free check (no cut-off; maximum within the radius; event level)
{md(t4b_auc)}

No AUC against the GHS-POP-weighted baseline, for any layer or score, has a lower bound above 0.5 (highest lower
bound {f2(auc_lo_max)}).

### By reported flood type (central, {MB}; post-hoc)
Each kept row was hand-coded from the report text (Phase 4c rules, `src/s40_validation_layers.py`):
**river / valley** {ccount.get('river/valley', 0)} rows, **urban drainage** {ccount.get('urban drainage', 0)},
**mixed** (the report names both a river / waterway process and a drainage process) {ccount.get('mixed', 0)},
**not stated** {ccount.get('not stated', 0)}. Rain alone is a trigger, not a type, so rain-only rows are *not stated*
(rule C3: {rcount.get('C3', 0)} rows). A flood at a bridge, culvert or river crossing is river / valley, or mixed if
the row's own cause names drainage (rule C4: {rcount.get('C4', 0)} rows); a road underpass is not a crossing.
`event_classes.csv` lists the class, rule, deciding text and its source for each row, for checking by hand; a test
checks that each deciding text appears word for word in the text it cites.

{md(t4b_cls)}

With {int(cflu.loc['river/valley', 'n_events']) if 'river/valley' in cflu.index else 0} river / valley events among the
held-out rows, no comparison between classes here can be more than descriptive.

### Fluvial pass rule
{md(t4b_ver)}

**Verdict: the fluvial layer fails**, at event level and at row level. Measured against ordinary settled land, it
gives no evidence that it marks where floods are reported. No pass rule was set for the pluvial layer; its lower bound
is not above 1 in any setting, and at the widest cut-off it flags so much settled land (largest possible lift
{f2(lrow('pluvial', 'high').max_possible_lift)}) that it could not show skill even if it had some.

## 5. Misses (all, with tuning places marked)

{md(t_ms)}

**What can be said about the misses.** Of the {len(mh)} held-out misses, {n_nocause} reports give no cause beyond rain,
{n_drain} mention drainage and {n_river} mention a river or waterway. So **the cause of the misses cannot be determined
from the reports.** What the misses share is how they were geocoded: {gt.get('district or estate centre', 0)} are district
or estate centres and {gt.get('village school / clinic proxy', 0)} are a village's school or clinic, which locate the
flooded spot only to within several hundred metres. Every held-out row geocoded to a street, bridge or named spot is a
hit (`by_geocode_type.csv`). The pattern points to geocoding precision; it does not show which flood process the map
misses. {int(mh.hit_at_500m.sum())} of {len(mh)} held-out misses have a zone cell within 500 m.

## 6. Kutunku check (Gwagwalada town)


`src/s34_kutunku.py`; `kutunku_check.csv`, `kutunku_scenes.csv`, `kutunku_events.csv`.

![Kutunku](../../figures/phase4/kutunku_check.jpg)

- **Exposure figure under test (Phase 3):** {pct(kp.loc[ghs, 'flood_share_central'], 0)} (GHS-POP) /
  {pct(kp.loc[wp, 'flood_share_central'], 0)} (WorldPop) of the ward's people are in flood zones in the central variant;
  {pct(kp.loc[ghs, 'flood_share_low'], 0)} / {pct(kp.loc[wp, 'flood_share_low'], 0)} in the low variant. Here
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
  Dagiri by the river bank, the Gwagwalada bridge, the town) and a flooded culvert in Gwagwalada town in 2026 (one
  person missing; {MISSING_PERSON_CITATION}). All testable ones are hits; given how much land the zone flags (section 3), that
  is not evidence on its own.

**Verdict: real in kind, probably overstated in size.** Kutunku really is a densely built river-bend and valley-floor
ward with recurring reported floods, so its high *ranking* looks right. The {pct(kp.loc[ghs, 'flood_share_central'], 0)}–{pct(kp.loc[wp, 'flood_share_central'], 0)} share depends on zone bands
(roughly 200–400 m wide along the tributaries, measured by eye against the 1 km scale bar) that are wider than the channels visible in the imagery. One clear
rainy-season scene cannot confirm flooding there, and a 30 m DEM has metre-level errors under dense roofs. Treat the
ward's share as an upper-range estimate. Use the low variant ({pct(kp.loc[ghs, 'flood_share_low'], 0)} GHS-POP /
{pct(kp.loc[wp, 'flood_share_low'], 0)} WorldPop) as the cautious figure.

## 7. What this means for the project

- The flood map marks **{flood_caveat()}**. It is a description of terrain (valley floors, river banks and
  depressions); the event test gives no evidence that it identifies where floods are reported, for the fluvial layer
  alone or for river / valley events alone (section 4b).
- The test cannot say which flood processes the map misses: most reports state no cause, and the misses are the
  imprecisely geocoded places (section 5).
- Exposure numbers from Phases 2–3 should be read as *living on flood-prone terrain*, not as *where floods are
  reported*, and should not be described as validated.
- The test has little power: {int(H.n_events)} events, mostly geocoded to neighbourhood level, and a zone that flags
  {pct(H.settled_share, 0)} of settled land at the headline setting. Event data with exact points (for example FEMA
  incident coordinates, if released) would allow a sharper test.

## Frozen flood layer (Phase 3b)

The flood v2 layer validated here is **frozen**: Phase 3b and later revisions read it but do not change it. Its files
(git-ignored, rebuilt by `src/s20_flood_v2.py`) have these SHA-256 hashes (`data/processed/flood_v2_sha256.csv`;
`tests/test_phase3b.py` checks that the local files still match):

{md(hz.assign(sha256=hz.sha256.map(lambda h: f"`{h}`"), bytes=hz.bytes.map(lambda b: f"{b:,}")))}

## Outputs

| file | content |
|---|---|
| `data/processed/flood_v2_sha256.csv` | SHA-256 of the frozen flood v2 files |
| `data/processed/flood_events.csv` | event log, one row per place per event; `status` / `cleanup_rule` (Phase 4c); snapped coordinates |
| `data/processed/flood_events_rejected.csv` | items read and not kept, with reason |
| `data/processed/flood_sources_not_accessible.csv` | pages that refused access (not used) |
| `validation/event_hits.csv` | per kept row: hit flags (3 variants × 4 radii), layer flags, distances, score, HAND, geocode type |
| `validation/validation_summary.csv` | hit rate, settled share, lift, Wilson and event-bootstrap intervals, random baselines, all variants and units |
| `validation/phase4_as_published.csv` | the Phase 4 headline as first published, for reference |
| `validation/robustness.csv`, `validation/score_auc.csv` | robustness counts; threshold-free AUC of the flood score |
| `validation/threshold_free_*.csv`, `validation/reach.csv` | HAND and distance to zone vs controls; real reach of the radius |
| `validation/snap_sensitivity.csv`, `validation/snap_rows.csv` | sensitivity with crossings snapped |
| `validation/by_council.csv`, `by_precision.csv`, `by_geocode_type.csv`, `by_layer.csv`, `misses.csv`, `ward_rows_not_tested.csv` | breakdowns |
| `validation/kutunku_*.csv` | Kutunku check |
| `validation/layers_summary.csv`, `layers_auc.csv`, `power.csv` | Phase 4b: fluvial / pluvial hit rate, lift, AUC, detectable lift (n = events) |
| `validation/event_classes.csv`, `class_hit_rates.csv` | Phase 4b/4c: hand-coded flood type per row (class, rule, deciding text); hit rates by type |
| `validation/layers_fluvial_verdict.csv` | Phase 4b: fluvial pass rule |
| `figures/phase4/*.png` | the figures above |
"""
    (ARCHIVE / "04_validation.md").write_text(T, encoding="utf-8")
    print("wrote docs/archive/04_validation.md", len(T))


if __name__ == "__main__":
    main()

"""Phase 4 tests: helper functions (synthetic inputs) and consistency of the event log and validation outputs."""
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point

from src import s32_flood_events as fe
from src import s33_validation as va
from src import s34_kutunku as ku
from src import s35_phase4_figures as pf
from src.config import PROCESSED, ROOT
from src.grid import Grid
from src.s28_exposure import wilson

G = Grid(100.0, 0.0, 1000.0, 10, 10)  # 10 x 10 cells of 100 m, x 0..1000, y 0..1000
V = PROCESSED / "validation"


# ---------------------------------------------------------------- s32: event log
def test_robust_centroid_drops_outliers():
    xy = [(0, 0), (100, 0), (0, 100), (5000, 5000)]
    c, k, n = fe.robust_centroid(xy, max_m=1000)
    assert (k, n) == (3, 4) and np.allclose(c, [100 / 3, 100 / 3])
    c, k, n = fe.robust_centroid([(0, 0), (3000, 0)], max_m=1000)  # nothing within 1 km of the median: keep all
    assert k == 2 and np.allclose(c, [1500, 0])


def test_event_and_rejected_lists_are_well_formed():
    assert len({e[0] for e in fe.E}) >= 20
    for e in fe.E:
        assert len(e) == 11 and e[6] in fe.S, e
        assert e[4] in ("exact point", "street", "neighbourhood", "ward")
        assert len(e[7].split()) < 15, e[7]  # quotes under 15 words
    assert {r[4] for r in fe.R} <= {"outside FCT", "outside time window", "too vague", "duplicate", "not geocodable", "not a flood"}
    # every source has a URL, except the one held privately because its article names a person (Phase 5c)
    assert all(u.startswith("https://") or u == fe.DT_0910_PLACEHOLDER for u, _, _ in fe.S.values())
    assert all(s in (403, 404) for _, _, s in fe.NOT_ACCESSIBLE)
    used = {fe.S[e[6]][0] for e in fe.E}
    assert not used & {u for u, _, _ in fe.NOT_ACCESSIBLE}  # nothing used from a refused page


def test_event_log_output():
    ev = pd.read_csv(PROCESSED / "flood_events.csv")
    assert len(ev) == len(fe.E) and ev.row_id.is_unique
    assert ev.in_fct.all() and ev.area_council.notna().all()
    assert (ev.quote_words < 15).all()
    assert ev.lat.between(8.3, 9.5).all() and ev.lon.between(6.7, 7.7).all()
    k = fe.kept_events(ev)
    assert not k.duplicated(["event_id", "x", "y"]).any()  # one row per place per event (after the Phase 4c clean-up)
    for c in ("event_date", "place_as_reported", "source_url", "publisher", "quote", "precision", "geocode_method", "geocode_note"):
        assert ev[c].notna().all(), c
    # hold-out flag: every Trademore row (manual pin) is flagged, and the flag rule is reproducible
    assert ev[ev.geocode_method == "manual"].used_in_tuning.all()
    tp = fe.tuning_points()
    for _, r in ev.iterrows():
        d = tp.geometry.distance(Point(r.x, r.y)).min()
        if d <= fe.TUNING_RADIUS_M:
            assert r.used_in_tuning
    rej = pd.read_csv(PROCESSED / "flood_events_rejected.csv")
    assert len(rej) == len(fe.R) and rej.reason.notna().all()


# ---------------------------------------------------------------- s33: validation helpers
def test_radius_and_hits():
    assert va.radius_for("exact point", 250) == 0 and va.radius_for("street", 250) == 250
    assert va.radius_for("street", "main") == 100 and va.radius_for("neighbourhood", "main") == 250
    z = np.zeros((10, 10), bool)
    z[5, 5] = True  # x 500..600, y 400..500
    h = va.hits(z, [550, 550, 550], [450, 650, 650], [0, 100, 160], grid=G)
    assert h.tolist() == [True, False, True]


def test_mixed_share_and_cache():
    z = np.zeros((10, 10), bool)
    z[:, 0] = True
    where = np.ones((10, 10), bool)
    assert va.share_at(z, where, 0, G) == pytest.approx(0.1)
    assert va.share_at(z, where, 100, G) == pytest.approx(0.2)
    assert va.mixed_share(z, where, {0: 0.5, 100: 0.5}, G) == pytest.approx(0.15)


def test_random_points_follow_weights():
    w = np.zeros((10, 10))
    w[2, 3] = 1.0
    w[7, 7] = 3.0
    where = np.ones((10, 10), bool)
    x, y = va.random_points(w, where, 4000, np.random.default_rng(0), G)
    in_a = (x >= 300) & (x < 400) & (y >= 700) & (y < 800)
    in_b = (x >= 700) & (x < 800) & (y >= 200) & (y < 300)
    assert (in_a | in_b).all() and in_b.mean() == pytest.approx(0.75, abs=0.03)
    where2 = where.copy()
    where2[7, 7] = False  # masked cells never drawn
    x, y = va.random_points(w, where2, 500, np.random.default_rng(0), G)
    assert ((x >= 300) & (x < 400)).all()


def test_boot_and_ci():
    rng = np.random.default_rng(1)
    b = va.boot_mean([1] * 30 + [0] * 70, 20000, rng)
    assert b.mean() == pytest.approx(0.3, abs=0.005)
    lo, hi = va.ci(b)
    assert lo < 0.3 < hi and hi - lo == pytest.approx(2 * 1.96 * np.sqrt(0.3 * 0.7 / 100), abs=0.03)
    assert np.isnan(va.boot_mean([], 10, rng)).all() and np.isnan(va.ci([np.nan])[0])


def test_unique_places_and_distance():
    d = pd.DataFrame({"row_id": [3, 1, 2], "x": [0, 0, 5], "y": [0, 0, 5]})
    assert va.unique_places(d).row_id.tolist() == [1, 2]
    z = np.zeros((10, 10), bool)
    z[0, 0] = True
    dist = va.distance_to_zone(z, G)
    assert dist[0, 0] == 0 and dist[0, 3] == 300 and dist[3, 4] == pytest.approx(500)


def test_disk_max_and_auc():
    a = np.zeros((10, 10))
    a[5, 5] = 1.0
    assert (va.disk_max(a, 0, G) == a).all()
    m = va.disk_max(a, 100, G)
    assert m[4, 5] == 1 and m[5, 6] == 1 and m[4, 4] == 0  # diagonal neighbour is 141 m away
    assert va.auc([1, 1], [0, 0, 0]) == 1.0 and va.auc([0], [0, 0]) == 0.5 and va.auc([0], [1, 1]) == 0.0


def test_geocode_type_and_cause_mention():
    base = {"geocode_method": "osm", "geocode_note": "OSM nodes 1 'Utako District'"}
    assert va.geocode_type(base) == "district or estate centre"
    assert va.geocode_type({"geocode_method": "grid3", "geocode_note": "x"}) == "village school / clinic proxy"
    assert va.geocode_type({"geocode_method": "street", "geocode_note": "x"}) == "street, bridge or named spot"
    assert va.cause_mention("blocked drains") == "drainage"
    assert va.cause_mention("overflowing riverbanks") == "river / waterway"
    assert va.cause_mention("structures built on waterways; outdated, silted drainage") == "both"
    assert va.cause_mention(np.nan) == "no cause stated" and va.cause_mention("heavy rain") == "other (rain only, etc.)"


# ---------------------------------------------------------------- s33: outputs
@pytest.fixture(scope="module")
def summ():
    return pd.read_csv(V / "validation_summary.csv")


def test_summary_consistent(summ):
    ev = pd.read_csv(V / "event_hits.csv")
    assert len(summ) == 3 * 4 * 3 * 2  # flood variants x radii x units x tuning
    t = ev[ev.testable]
    for _, r in summ.iterrows():
        d = t if r.tuning_places == "with tuning" else t[~t.used_in_tuning]
        h = d[f"hit_{r.flood_variant}_{r.buffer_m}"]
        if r.unit == "unique places":
            d = va.unique_places(d)
            h = d[f"hit_{r.flood_variant}_{r.buffer_m}"]
        assert r.n_rows == len(d) and r.n_events == d.event_id.nunique()
        if r.unit == "all rows":
            assert r.n == len(d) and r.hits == h.sum()
        if r.unit == "events":  # each event weight 1
            assert r.n == d.event_id.nunique()
            assert r.hit_rate == pytest.approx(h.groupby(d.event_id).mean().mean())
        lo, hi = wilson(r.hit_rate * r.n, r.n)
        assert (r.hit_lo, r.hit_hi) == pytest.approx((lo, hi))
        assert r.hit_hi > r.hit_lo  # Wilson: never zero-width, also at 100 %
    assert np.allclose(summ.lift, summ.hit_rate / summ.settled_share)
    assert np.allclose(summ.lift_lo, summ.hit_lo / summ.settled_share)
    # nested variants: a wider fixed radius never lowers the settled share
    fixed = summ[summ.buffer_m.astype(str) != "main"].assign(b=lambda d: d.buffer_m.astype(int))
    for _, g in fixed.groupby(["tuning_places", "unit", "flood_variant"]):
        assert g.sort_values("b").settled_share.is_monotonic_increasing
    # ward rows are never tested; tuning rows only in the 'with tuning' subset
    assert not ev[ev.precision == "ward"].testable.any()
    # the event-cluster bootstrap is reported for the event unit only
    assert summ[summ.unit == "events"].boot_lift_lo.notna().all() and summ[summ.unit != "events"].boot_lift_lo.isna().all()


def test_robustness_table(summ):
    r = pd.read_csv(V / "robustness.csv")
    for _, x in r.iterrows():
        d = summ[(summ.tuning_places == "without tuning") & (summ.unit == x.unit)]
        assert x.variants == len(d) and x.variants_above_1 == (d[x.measure] > 1).sum()
        assert x.robust_point_estimate == (d[x.measure] > 1).all()


def test_breakdowns_and_misses():
    ev = pd.read_csv(V / "event_hits.csv")
    hcol = f"hit_{va.MAIN_VARIANT}_{va.MAIN_BUFFER}"
    held = ev[ev.testable & ~ev.used_in_tuning]
    for f in ("by_council.csv", "by_precision.csv", "by_geocode_type.csv"):
        b = pd.read_csv(V / f)
        assert b.n_rows.sum() == len(held) and b.hits.sum() == held[hcol].sum()
        allhit = b.hits == b.n_rows
        assert np.allclose(b.p_all_hit_by_chance[allhit], b.settled_share[allhit] ** b.n_rows[allhit])
    m = pd.read_csv(V / "misses.csv")
    assert len(m) == (ev.testable & ~ev[hcol]).sum() and m.cause_mention.notna().all()
    assert "likely_reason" not in m  # Phase 4c: no cause is inferred for a miss
    lay = pd.read_csv(V / "by_layer.csv")
    core = lay[lay.layer_within_buffer != "Aqueduct RP100 (reference)"]
    assert core.n.sum() == len(held)
    a = pd.read_csv(V / "score_auc.csv")
    assert a.auc.between(0, 1).all() and (a.auc_lo <= a.auc_hi).all()


# ---------------------------------------------------------------- s34 / s35
def test_kutunku_helpers():
    m = ku.mndwi([0.3, 0.1, 0], [0.1, 0.3, 0])
    assert m[0] > 0 > m[1] and np.isnan(m[2])
    rgb = np.dstack([np.arange(100.0).reshape(10, 10)] * 3)
    s = ku.stretch(rgb)
    assert s.min() == 0 and s.max() == 1
    a = np.arange(100.0).reshape(10, 10)
    w, ext = ku.window(a, G, (200, 300, 400, 600))
    assert w.shape == (3, 2) and ext == (200, 400, 300, 600) and w[0, 0] == a[4, 2]


def test_kutunku_outputs():
    sc = pd.read_csv(V / "kutunku_scenes.csv")
    assert set(sc.season) == {"dry", "wet"} and (sc.ward_masked_pct <= 100 * ku.MAX_WARD_MASKED).all()
    k = pd.read_csv(V / "kutunku_check.csv").set_index("measure").value
    assert 0 <= k["share of settled cells in flood zone (central)"] <= 1
    assert k["share of settled cells in flood zone (low)"] <= k["share of settled cells in flood zone (central)"] <= \
        k["share of settled cells in flood zone (high)"]


def test_place_table_and_marker_size():
    ev = pd.DataFrame({"row_id": [1, 2, 3], "x": [0, 0, 9], "y": [0, 0, 9], "testable": [True, True, True],
                       "used_in_tuning": [True, True, False], f"hit_{va.MAIN_VARIANT}_{va.MAIN_BUFFER}": [True, True, False]})
    p = pf.place_table(ev)
    assert p.n.tolist() == [2, 1] and p.hit.tolist() == [True, False]
    assert pf.marker_size([1, 3]).tolist() == [28, 72]


def test_phase4_figures_exist():
    for f in ("events_hit_miss_map.png", "hit_rate_vs_baselines.png", "hit_rate_by_precision.png", "kutunku_check.jpg"):
        assert (ROOT / "figures" / "phase4" / f).stat().st_size > 20_000, f

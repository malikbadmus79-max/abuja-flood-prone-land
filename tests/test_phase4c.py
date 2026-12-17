"""Phase 4c tests (second peer review): event log clean-up, event-level analysis and Wilson intervals, the real reach
of the radius, snapping sensitivity, the facility heat block tests, the threshold-free figure, and the wording carried
into the README and docs 02-04."""
import re

import numpy as np
import pandas as pd
import pytest

from src import caveats
from src import s32_flood_events as fe
from src import s33_validation as va
from src import s41_facility_heat_block as hb
from src.config import ARCHIVE, DOCS, PROCESSED, ROOT
from src.grid import Grid
from src.s28_exposure import bh_qvalues

G = Grid(100.0, 0.0, 1000.0, 10, 10)  # 10 x 10 cells of 100 m, x 0..1000, y 0..1000
V = PROCESSED / "validation"


@pytest.fixture(scope="module")
def ev():
    return pd.read_csv(PROCESSED / "flood_events.csv")


# ---------------------------------------------------------------- 3. event log clean-up
def test_cleanup_statuses_and_rules(ev):
    assert set(ev.status) == {"kept", "merged", "removed"}
    assert set(ev.cleanup_rule.dropna()) <= set(fe.RULES)
    for rid, (keep, rule, _) in fe.MERGED.items():
        r = ev[ev.row_id == rid].iloc[0]
        assert r.cleanup_rule == rule and r.status == ("merged" if keep else "removed")
        if keep:
            assert ev[ev.row_id == keep].status.iloc[0] == "kept"  # merged into a kept row
    assert not ev.event_id.isin(fe.EVENT_ID_FIX).any()  # R1: one FEMA 2022 event
    assert ev[ev.row_id == 44].precision.iloc[0] == "ward"  # R4: Wuse 1 shares the ward-level Wuse node
    k = fe.kept_events(ev)
    # no testable row shares its point with a ward-level row
    wards = set(zip(k[k.precision == "ward"].x, k[k.precision == "ward"].y))
    assert not any((x, y) in wards for x, y in zip(k[k.precision != "ward"].x, k[k.precision != "ward"].y))
    # R3: within an event no two kept points are less than 100 m apart (identical points are one place)
    for _, g in k.groupby("event_id"):
        xy = g[["x", "y"]].to_numpy()
        d = np.hypot(*(xy[:, None, :] - xy[None, :, :]).transpose(2, 0, 1))
        assert not ((d > 0) & (d < 100)).any()
        assert not g.duplicated(["x", "y"]).any()
    # R2: no undated (year-only) row shares a point with a dated event of the same year
    und = k[k.event_date.astype(str).str.len() == 4]
    dated = k[k.event_date.astype(str).str.len() == 10]
    for _, r in und.iterrows():
        same = dated[(dated.x == r.x) & (dated.y == r.y) & dated.event_date.astype(str).str.startswith(str(r.event_date))]
        assert same.empty, r.row_id
    # R5: no retrospective rows left
    assert "E2023-07-late" not in set(k.event_id)


def test_storm_assignment_rules(ev):
    """R6 / R7: the round-up rows (Daily Trust 10 Sep) are in the 15 Aug event, the Vanguard rows in the 18 Aug one."""
    k = fe.kept_events(ev)
    ru = k[k.source_url == fe.S["dt_2026_0910"][0]]
    assert set(ru[ru.event_date != "2026-09-09"].event_id) == {"E2026-08-15"}
    assert set(k[k.source_url == fe.S["vanguard_2026"][0]].event_id) == {"E2026-08-18"}
    assert (k[k.event_id == "E2026-08-18"].cleanup_rule == "R7").all()


def test_quotes_name_no_victim(ev):
    """Every capitalised word in a quote is a place (as reported in the log) or on this reviewed list; a new name fails
    the test until it is checked by hand. The Daily Trust 10 Sep article names the missing person; no quote does."""
    allowed = {"A", "AMAC", "Abuja", "Airport", "Among", "Apo", "August", "Azikiwe", "Carters", "Clobek", "Council",
               "Court", "Dawaki", "Dei", "Dei-", "Dogongada", "Estates", "Expressway", "FCT", "Galadimawa-", "Gold", "In",
               "It", "Light", "Metropolis", "Nnamdi", "On", "Recent", "Road", "Several", "The", "Tiv", "Wisdom"}
    word = r"\b[A-Z][A-Za-z'\-]*"
    places = set(re.findall(word, " ".join(ev.place_as_reported)))
    for _, r in ev.iterrows():
        extra = set(re.findall(word, r.quote)) - places - allowed
        assert not extra, (r.row_id, extra)
    assert not ev.deaths.fillna("").str.contains(r"[A-Z][a-z]+ [A-Z][a-z]+").any()


def test_snap_rows_and_distances(ev):
    k = fe.kept_events(ev)
    named = k[k.place_as_reported.str.contains(fe.SNAP_PATTERN) & ~k.place_as_reported.str.contains("Under Bridge")
              & k.precision.isin(va.TESTABLE)]
    assert set(named.row_id) <= set(fe.SNAP_ROWS)
    s = k[k.row_id.isin(fe.SNAP_ROWS)]
    assert (np.hypot(s.x_snap - s.x, s.y_snap - s.y) <= fe.SNAP_MAX_M).all()
    other = k[~k.row_id.isin(fe.SNAP_ROWS)]
    assert (other.x_snap == other.x).all() and (other.y_snap == other.y).all()
    sn = pd.read_csv(V / "snap_sensitivity.csv")
    assert set(sn.geocode) == {"as geocoded", "snapped to crossing"}


# ---------------------------------------------------------------- 1. events, not rows; Wilson
def test_event_weights_and_cluster_bootstrap():
    d = pd.DataFrame({"event_id": ["a", "a", "a", "b"], "row_id": [1, 2, 3, 4]})
    w = va.event_weights(d, "events")
    assert np.allclose(w, [1 / 3, 1 / 3, 1 / 3, 1]) and np.allclose(va.event_weights(d, "all rows"), 1)
    assert va.weighted_rate([1, 1, 1, 0], w) == pytest.approx(0.5)  # event a hit, event b missed
    assert va.n_units(d, "events") == 2 and va.n_units(d, "all rows") == 4
    assert va.radius_mix(d.assign(precision=["street", "street", "street", "neighbourhood"]), "main", w) == \
        {100.0: pytest.approx(0.5), 250.0: pytest.approx(0.5)}
    b = va.cluster_boot_ratio([1, 0, 1, 1], [0.5, 0.5, 0.5, 0.5], 4000, np.random.default_rng(0))
    assert b.mean() == pytest.approx(1.5, abs=0.05) and b.max() <= 2.0


def test_headline_is_event_level_with_wilson():
    s = pd.read_csv(V / "validation_summary.csv")
    h = caveats.headline()
    assert h.unit == "events" and h.n == h.n_events
    assert h.n_events < h.n_rows  # several places per event
    assert (s.hit_hi > s.hit_lo).all()  # no zero-width interval, also at 100 %
    assert (s.loc[s.hit_rate == 1, "hit_lo"] < 1).all()
    p = pd.read_csv(V / "power.csv")
    assert (p.n_events == h.n_events).all()


def test_phase4_as_published_kept():
    p = pd.read_csv(V / "phase4_as_published.csv").iloc[0]
    assert (p.n_rows, p.n_events, p.hits) == (30, 13, 19) and round(p.lift, 2) == 0.92


# ---------------------------------------------------------------- 5. real reach of the radius
def test_zone_distances_and_reach():
    z = np.zeros((10, 10), bool)
    z[5, 5] = True  # x 500..600, y 400..500
    edge, centre = va.zone_distances(z, [550, 550, 750, 200], [450, 650, 450, 950], G, max_m=300)
    assert edge[0] == 0 and edge[1] == pytest.approx(150) and edge[2] == pytest.approx(150)
    assert centre[1] == pytest.approx(200) and np.isnan(edge[3])
    # the hit rule (point to cell square) agrees with the edge distance; the centre can lie up to r + 50 sqrt(2) away
    x, y = np.array([550, 550, 780.0]), np.array([650, 760, 680.0])
    e, c = va.zone_distances(z, x, y, G)
    h = va.hits(z, x, y, [250] * 3, grid=G)
    assert (h == (e <= 250)).all() and (c[h] <= 250 + va.REACH_EXTRA_M).all()
    r = pd.read_csv(V / "reach.csv")
    assert (r.max_edge_m_of_hits <= r.buffer_m.astype(str).map(lambda b: 250 if b == "main" else int(b))).all()
    assert (r.max_centre_m_of_hits <= r.centre_reach_limit_m).all()
    ev = pd.read_csv(V / "event_hits.csv")
    t = ev[ev.testable]
    assert (t[t.hit_central_250].dist_zone_edge_m <= 250 + 1e-6).all()


# ---------------------------------------------------------------- 8. heat: block randomisation, density baseline
def test_block_helpers():
    b = hb.block_ids((45, 45), res=100.0, block_m=2000.0)
    assert b[0, 0] == b[19, 19] != b[20, 0] and b[0, 20] == 1 and b.max() == 8
    v = np.arange(100.0).reshape(10, 10)
    d = hb.decile_of(v, np.ones_like(v, bool))
    assert d.min() == 0 and d.max() == 9 and np.bincount(d.ravel()).tolist() == [10] * 10
    assert hb.two_sided_p(0.5, np.full(99, 0.5)) == 1.0
    assert hb.two_sided_p(1.0, np.r_[np.zeros(50), np.full(49, 0.1)]) == pytest.approx(1 / 100)


def test_block_null_keeps_clusters():
    rng = np.random.default_rng(0)
    cell_block = np.repeat(np.arange(4), 100)
    cell_hot = np.r_[np.ones(100), np.zeros(300)].astype(int)  # block 0 all hot, the rest cold
    cls = np.zeros(400, int)
    # 40 facilities in one block vs 40 facilities in 40 separate draws: same mean, much wider null when clustered
    nc, e = hb.block_null(np.zeros(40, int), np.zeros(40, int), cell_block, cls, cell_hot, 4000, rng)
    ni, _ = hb.block_null(np.arange(40), np.zeros(40, int), np.repeat(np.arange(40), 10), np.zeros(400, int),
                          np.r_[np.ones(100), np.zeros(300)].astype(int), 4000, rng)
    assert e == pytest.approx(0.25) and nc.mean() == pytest.approx(0.25, abs=0.03)
    assert nc.std() > 3 * ni.std()


def test_heat_block_output():
    h = pd.read_csv(PROCESSED / "exposure_facilities_heat_block.csv")
    q = bh_qvalues(np.r_[h.p_block_vs_settled, h.p_block_vs_density_matched])
    assert np.allclose(np.r_[h.q_block_vs_settled, h.q_block_vs_density_matched], q)
    assert (h.tests_in_family == 2 * len(h)).all()
    small = h.n_in_settled_cell < 30
    assert h[small].status_vs_settled.str.startswith("indicative").all()
    f = h[h.status_vs_settled == "finding"]
    assert (f.q_block_vs_settled < 0.05).all() and (f.direction_vs_settled != "mixed").all()
    assert (h.p_block_vs_settled > 0).all()  # permutation p-values are never 0


# ---------------------------------------------------------------- 9. figure
def test_threshold_free_outputs_and_figure():
    e = pd.read_csv(V / "threshold_free_events.csv")
    assert e.weight.sum() == pytest.approx(1.0) and e.groupby("event_id").weight.sum().round(9).nunique() == 1
    c = pd.read_csv(V / "threshold_free_controls.csv")
    assert c.hand_m.is_monotonic_increasing and c.dist_zone_m.is_monotonic_increasing
    a = pd.read_csv(V / "threshold_free_auc.csv")
    assert a.auc_events.between(0, 1).all() and (a.auc_lo <= a.auc_events).all() and (a.auc_events <= a.auc_hi).all()
    assert (ROOT / "figures" / "phase4" / "threshold_free.png").stat().st_size > 20_000


# ---------------------------------------------------------------- 2, 6, 7. wording carried into the docs
@pytest.fixture(scope="module")
def docs():
    return {n: (ARCHIVE / f).read_text(encoding="utf-8") for n, f in
            (("02", "02_growth.md"), ("03", "03_exposure.md"), ("04", "04_validation.md"))} | \
        {"README": (ROOT / "README.md").read_text(encoding="utf-8")}


def test_standard_caveat_everywhere(docs):
    cav = caveats.flood_caveat()
    h = caveats.headline()
    assert f"{int(h.n_events)} events" in cav and f"lift {h.lift:.2f}" in cav
    for name, text in docs.items():
        assert cav in text, name


def test_growth_result_reported(docs):
    g = caveats.growth_developable()
    assert g["all_exclude_1"] and g["eras"] == 4 and g["ratio_max"] < 1
    sent = caveats.growth_sentence()
    assert sent in docs["README"] and sent in docs["02"]
    assert "slope mask" in sent


def test_readme_status_and_framing(docs):
    r = docs["README"]
    for ph in ("Phase 3b", "Phase 4 ", "Phase 4b", "Phase 4c"):
        assert ph in r, ph
    assert "exposure index" not in r.lower()


def test_no_unsupported_drainage_claims(docs):
    for name, text in docs.items():
        t = " ".join(text.lower().split())
        assert "does not predict drainage-driven" not in t, name
        assert "the misses are city-district and estate floods whose reported causes" not in t, name
        assert "drainage-driven flooding" not in t, name
    d4 = " ".join(docs["04"].split())
    assert "cause of the misses cannot be determined" in d4
    assert "0.69⁶" in d4  # the Phase 4 street-level 6 / 6 is not a finding


def test_doc03_kutunku_low_and_heat_wording(docs):
    d3 = docs["03"]
    row = next(line for line in d3.splitlines() if line.startswith("| Kutunku | Gwagwalada |"))
    assert row.count("%") >= 4  # central and low variant, both products
    assert "sensitivity check, not a correction" in " ".join(d3.split())
    assert "q, block: vs settled" in d3 and "density-matched" in d3

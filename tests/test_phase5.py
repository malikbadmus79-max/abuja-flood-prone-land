"""Phase 5 tests: pre-registration, GFM processing, the satellite check, exposure split, planned city vs satellite
towns, ward indicator panel, the facility flood block test and the Phase 4c leftovers."""
import datetime as dt
import subprocess

import numpy as np
import pandas as pd
import pytest

from src import s42_gfm as gfm
from src import s43_split_towns as st
from src import s44_ward_panel as wp
from src import s45_satellite_check as sc
from src import s47_phase5_doc as doc
from src.config import ARCHIVE, DOCS, PROCESSED, ROOT
from src.s28_exposure import bh_qvalues

SAT = PROCESSED / "satellite"
needs_sat = pytest.mark.skipif(not (SAT / "satellite_verdict.csv").exists(), reason="satellite check not run")


# ---------------------------------------------------------------- 1. pre-registration
def test_plan_block_unchanged_and_hash_recorded():
    text = (ARCHIVE / "05_satellite_check.md").read_text(encoding="utf-8")
    assert doc.plan_hash(text) == doc.PLAN_SHA256
    for must in ("Pass rule", "block bootstrap", "GSW occurrence > 50 %", "Gwagwalada, Kwali, Abaji and",
                 "2020, 2022, 2024, 2025 and 2026", "built-up areas", "under trees", "flash floods"):
        assert must in text, must


def test_plan_committed_alone():
    # Fails (never skips) if the plan commit is missing: the pre-registration claim rests on it.
    r = subprocess.run(["git", "show", "--name-only", "--format=%s", doc.PLAN_COMMIT], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 0, f"plan commit {doc.PLAN_COMMIT} not found in git: {r.stderr.strip()}"
    out = r.stdout.strip().splitlines()
    assert out[0] == "Phase 5 plan: satellite flood check"
    assert [l for l in out[1:] if l.strip()] == ["docs/05_satellite_check.md"]
    committed = subprocess.run(["git", "show", f"{doc.PLAN_COMMIT}:docs/05_satellite_check.md"], cwd=ROOT,
                               capture_output=True, text=True, encoding="utf-8").stdout
    assert doc.plan_hash(committed) == doc.PLAN_SHA256


# ---------------------------------------------------------------- 2a. GFM helpers
def test_gfm_windows_and_dates():
    assert gfm.season_window(2024) == (dt.date(2024, 6, 1), dt.date(2024, 10, 31))
    ev = pd.DataFrame({"event_id": ["a", "a", "b", "c", "d"],
                       "event_date": ["2020-07-25", "2020-07-25", "2014-08-22", "2022", "2026-08-15"]})
    w = gfm.event_windows(ev)
    assert w == [("a", dt.date(2020, 7, 25), dt.date(2020, 7, 28)), ("d", dt.date(2026, 8, 15), dt.date(2026, 8, 18))]
    assert gfm.item_date("ENSEMBLE_FLOOD_20240927T173845_VV_AF020M_E039N060T3") == dt.date(2024, 9, 27)


def test_gfm_classify_and_combine():
    flood = np.array([[0, 1, 255], [1, 1, 0]])
    excl = np.array([[0, 0, 0], [1, 0, 255]])
    o, f = gfm.classify(flood, excl)
    assert o.tolist() == [[True, True, False], [False, True, True]]
    assert f.tolist() == [[False, True, False], [False, True, False]]
    o2, f2 = gfm.combine_day([(o, f), (np.array([[False, False, True], [True, False, False]]),
                                       np.array([[False, False, True], [True, False, False]]))])
    assert o2.all() and f2.tolist() == [[False, True, True], [True, True, False]]
    m = np.random.default_rng(1).random((7, 13)) > 0.5
    assert (gfm.unpack(gfm.pack(m), m.shape) == m).all()


@needs_sat
def test_gfm_inventory():
    it = pd.read_csv(SAT / "gfm_items.csv")
    assert it.item_id.str.endswith(gfm.TILE).all()
    s = it[it.window.str.startswith("season")]
    d = pd.to_datetime(s.date)
    assert d.dt.month.between(6, 10).all() and set(d.dt.year) == set(gfm.SEASONS)
    assert (it.usable == ((it.flood_href.fillna("") != "") & (it.exclusion_href.fillna("") != ""))).all()
    assert (~it.drop_duplicates("item_id").usable).sum() <= 10
    days = pd.read_csv(SAT / "gfm_days.csv")
    assert (days.items_read > 0).all()  # every acquisition day was read


# ---------------------------------------------------------------- 2b. satellite check
def test_enrichment_and_block_counts():
    flooded = np.zeros((6, 6), bool)
    observed = np.ones((6, 6), bool)
    layer = np.zeros((6, 6), bool)
    layer[:, :2] = True  # a third of the land
    flooded[:3, 0] = True  # all flooding inside the layer
    flooded[0, 5] = True  # one outside
    blocks = sc.block_ids((6, 6), 3)
    assert blocks.max() == 3 and blocks[0, 0] == 0 and blocks[0, 3] == 1 and blocks[3, 0] == 2
    c = sc.block_counts(flooded, observed, layer, blocks)
    assert c.shape == (4, 4) and c.sum(1).tolist() == [4, 3, 36, 12]
    assert sc.enrichment(c.sum(1)) == pytest.approx((3 / 4) / (12 / 36))
    assert np.isnan(sc.enrichment([0, 0, 10, 5]))


def test_block_bootstrap_paired_and_null():
    rng = np.random.default_rng(0)
    nD = np.full(200, 100.0)
    nDL = rng.binomial(100, 0.3, 200).astype(float)
    nO = np.full(200, 10.0)
    nOL = rng.binomial(10, 0.3, 200).astype(float)
    per = {"a": np.stack([nO, nOL, nD, nDL]), "b": np.stack([nO, nOL, nD, nDL])}
    boots, w = sc.boot_enrichment(per, n_boot=500)
    assert w.shape == (500, 200) and np.allclose(w.sum(1), 200)
    assert np.allclose(boots["a"], boots["b"])  # same resamples for every layer (paired)
    lo, hi = sc.interval(boots["a"])
    assert lo < 1 < hi


def test_verdict_rules():
    assert sc.verdict(2.0, 1.2, 3.0, 5000, 40).startswith("agrees")
    assert sc.verdict(0.5, 0.3, 0.8, 5000, 40) == "disagrees"
    assert sc.verdict(1.3, 0.9, 1.8, 5000, 40) == "inconclusive"
    assert sc.verdict(3.0, 2.0, 4.0, 1000, 40).startswith("not testable")
    assert sc.verdict(3.0, 2.0, 4.0, 5000, 9).startswith("not testable")
    assert sc.MIN_CELLS == 1111 and sc.MIN_BLOCKS == 10 and sc.BLOCKS["2km"] == 67


def test_dilate():
    m = np.zeros((9, 9), bool)
    m[4, 4] = True
    assert sc.dilate(m, 60).sum() == 1 + 4 + 8  # two 4-connected iterations: a diamond of radius 2
    assert sc.dilate(m, 0).sum() == 1


@needs_sat
def test_satellite_outputs_consistent():
    r = pd.read_csv(SAT / "satellite_results.csv")
    v = pd.read_csv(SAT / "satellite_verdict.csv")
    assert set(v.layer) == set(sc.LAYERS)
    for _, x in v.iterrows():
        assert x.verdict == sc.verdict(x.enrichment, x.boot_lo, x.boot_hi, x.flooded_cells, x.flooded_blocks)
    # pooled counts are the sum of the seasons
    key = ["area", "water_rule", "flooded_definition", "block", "layer", "variant"]
    for k, g in r.groupby(key):
        pooled = g[g.season == "pooled"].flooded_cells.iloc[0]
        assert pooled == g[g.season != "pooled"].flooded_cells.sum(), k
    p = r[r.season == "pooled"]
    ok = p.enrichment.notna()
    assert ((p.boot_lo[ok] <= p.enrichment[ok] + 1e-9) | p.boot_lo[ok].isna()).all()
    # the corridor is inside the primary area, the primary area inside the FCT
    a = p[(p.layer.str.startswith("flood v2")) & (p.variant == "central") & (p.water_rule.str.startswith("GSW")) &
          (p.flooded_definition == "flooded >= 1 day") & (p.block == "2km")].set_index("area")
    assert a.filter(like="river", axis=0).flooded_cells.iloc[0] <= a.filter(like="primary", axis=0).flooded_cells.iloc[0] \
        <= a.loc["FCT"].flooded_cells
    s = pd.read_csv(SAT / "satellite_seasons.csv")
    assert (s.fct_land_observed_km2 <= s.fct_land_km2).all() and (s.primary_flooded_km2 <= s.fct_flooded_km2).all()


# ---------------------------------------------------------------- 3. exposure split
def test_split_change_is_exact():
    g, s, t = st.split_change(100, 0.2, 150, 0.3)
    assert g + s == pytest.approx(t) and t == pytest.approx(150 * 0.3 - 100 * 0.2)
    assert st.split_change(100, 0.2, 200, 0.2)[1] == 0  # same share: all growth
    assert st.split_change(100, 0.2, 100, 0.3)[0] == 0  # same population: all shift


def test_split_class():
    assert st.split_class([0.05, -0.1, 0.19]) == "mostly growth"
    assert st.split_class([0.2, 0.5, 0.3]) == "meaningful shift towards flood-prone terrain"
    assert st.split_class([-0.25, -0.4, -0.2]) == "meaningful shift away from flood-prone terrain"
    assert st.split_class([-0.35, -0.13, -0.36]) == "mixed across variants"
    assert st.split_class([0.1, np.nan, 0.1]) == "mixed across variants"


def test_split_outputs():
    d = pd.read_csv(PROCESSED / "exposure_split.csv")
    assert ((d.growth_part + d.shift_part - d.change).abs() <= 2).all()
    assert ((d.on_flood_terrain_end - d.on_flood_terrain_start - d.change).abs() <= 2).all()
    s = pd.read_csv(PROCESSED / "exposure_split_summary.csv")
    for (u, prod, a, b), g in d.groupby(["unit", "product", "start", "end"]):
        c = g.set_index("flood_variant")
        cls = st.split_class((c.shift_part / c.change).reindex(["low", "central", "high"]).to_numpy())
        assert s[(s.unit == u) & (s["product"] == prod) & (s.period == f"{a}–{b}")]["class"].iloc[0] == cls
    assert set(s.period) == {"1985–2025", "2020–2025"}
    assert set(s[s.period == "1985–2025"]["product"]) == {"GHS-POP (low)"}


# ---------------------------------------------------------------- 4. towns
def test_towns_partition_the_fct():
    t = pd.read_csv(PROCESSED / "towns_comparison.csv")
    assert t.unit.iloc[0].startswith("Federal Capital City") and t.unit.iloc[1] == "Rest of AMAC"
    assert len(t) == 7 and "AMAC" not in set(t.unit)
    ppl = pd.read_csv(PROCESSED / "exposure_people.csv")
    fct = ppl[(ppl.level == "FCT")].set_index("product").population
    assert abs(t.pop_2025_ghs.sum() - fct[[k for k in fct.index if k.startswith("GHS")][0]]) <= 10
    assert abs(t.pop_2025_wp.sum() - fct[[k for k in fct.index if k.startswith("WorldPop")][0]]) <= 10
    am = ppl[(ppl.level == "council") & (ppl.unit == "AMAC") & ppl["product"].str.startswith("GHS")].population.iloc[0]
    assert abs(t.pop_2025_ghs.iloc[:2].sum() - am) <= 10
    assert st.FCC_WARDS == ("City Center 1", "Garki 1", "Wuse", "Gwarinpa")
    for _, r in t.iterrows():
        lo, hi = (float(x) for x in r.developable_boot2km.split("–"))
        assert r.developable_boot_excludes_1 == (lo > 1 or hi < 1)


# ---------------------------------------------------------------- 5. ward panel
def test_rank_flags_and_classify():
    v = np.array([10, 9, 8, 7, 6, 5, 4, 3, 2, 1], float)
    assert wp.top_flags(v).tolist() == [True, True] + [False] * 8
    assert wp.bottom_flags(v).tolist() == [False] * 6 + [True] * 4
    ties = np.array([5, 5, 5, 1, 1, 1, 1, 1, 1, 1], float)  # a three-way tie at the top does not fit in the top fifth
    assert not wp.top_flags(ties).any() and wp.bottom_flags(ties)[3:].all()
    assert not wp.top_flags([np.nan, 1, 2])[0]
    combos = np.column_stack([v, v, v, v, v[::-1]])  # 4 of 5 combinations agree
    cls, share = wp.classify(combos)
    assert cls[0] == "high" and share[0] == pytest.approx(0.8)
    assert cls[-1] == "low"
    assert wp.classify(np.full((3, 2), np.nan))[0].tolist() == ["not computable"] * 3


def test_ward_panel_consistent():
    p = pd.read_csv(PROCESSED / "ward_panel.csv")
    assert len(p) == 62 and p.ward_name.is_unique
    ppl = pd.read_csv(PROCESSED / "exposure_people.csv")
    w = ppl[(ppl.level == "ward") & ppl["product"].str.startswith("GHS")].set_index("unit")
    m = p.set_index("ward_name")
    assert (m.pop_2025_ghs - w.population.reindex(m.index)).abs().max() <= 1
    assert (m.flood_people - w.flood_central.reindex(m.index)).abs().max() <= 1
    f = pd.read_csv(PROCESSED / "exposure_facilities.csv")
    assert p.flood_schools.sum() == f[(f.unit == "FCT") & (f.group == "all schools")].in_flood_central.iloc[0]
    assert p.heat_n_health.sum() == f[(f.unit == "FCT") & (f.group == "all health facilities")].n.iloc[0]
    valid = {"high", "medium", "low", "uncertain", "not computable"}
    for c in wp.INDICATORS:
        assert set(p[f"{c}_class"]) <= valid
        assert ((p[f"{c}_class"] == "high") == (p[f"{c}_top_fifth_share"] >= wp.AGREE)).all(), c
    assert (p.summary_high_columns == (p[[f"{c}_class" for c in wp.INDICATORS]] == "high").sum(axis=1)).all()
    # no column has more 'high' wards than the top fifth allows
    for c in wp.INDICATORS:
        assert (p[f"{c}_class"] == "high").sum() <= int(0.2 * len(p)) + 1
    assert (p.flood_growth_computable == p.flood_growth_ratio_dev.notna()).all()
    assert (p.loc[~p.flood_growth_computable, "flood_growth_new_dev_km2"] < wp.MIN_NEW_KM2 + 1e-9).all()


def test_ward_panel_blocks_and_dictionary():
    p = pd.read_csv(PROCESSED / "ward_panel.csv")
    d = pd.read_csv(PROCESSED / "ward_panel_dictionary.csv")
    assert d.column.tolist() == p.columns.tolist()
    assert "geometry" not in p.columns
    blocks = [c.split("_")[0] for c in p.columns]
    order = ["ward", "pop", "heat", "flood", "summary"]
    assert blocks == sorted(blocks, key=order.index)  # licence groups kept apart, in order
    assert d[d.block == "flood"].licence.str.contains("CC BY-NC-SA 4.0").all()
    assert d[d.block == "ward"].licence.str.contains("CC BY-SA 4.0").all()
    assert not d[d.block == "heat"].licence.str.contains("FABDEM").any()
    for c in wp.INDICATORS:
        assert d.set_index("column").loc[c, "confidence_note"]
    assert d[d.block == "flood"].confidence_note.str.contains("screening layer").all()
    # 'flood' columns are the only ones using the flood layer: no heat column mentions flood scores
    assert not any(c.startswith("heat_") and "flood" in c for c in p.columns)


# ---------------------------------------------------------------- 0b. facility flood block test
def test_facility_flood_block():
    h = pd.read_csv(PROCESSED / "exposure_facilities_flood_block.csv")
    q = bh_qvalues(np.r_[h.p_block_vs_settled, h.p_block_vs_density_matched])
    assert np.allclose(np.r_[h.q_block_vs_settled, h.q_block_vs_density_matched], q)
    assert (h.tests_in_family == 2 * len(h)).all() and (h.p_block_vs_settled > 0).all()
    assert h[h.n < 30].status_vs_settled.str.startswith("indicative").all()
    f = h[h.status_vs_settled == "finding"]
    assert (f.q_block_vs_settled < 0.05).all() and (f.direction_vs_settled != "mixed").all()
    base = pd.read_csv(PROCESSED / "exposure_facilities_baseline.csv").set_index(["unit", "group"])
    for _, r in h.iterrows():
        assert r.flood_share_central == pytest.approx(base.loc[(r.unit, r.group), "flood_share_central"], abs=1e-3)
    d3 = (ARCHIVE / "03_exposure.md").read_text(encoding="utf-8")
    assert "Clustering (Phase 5)" in d3 and "exposure_facilities_flood_block.csv" in d3
    assert "still treat facilities as independent" not in d3


# ---------------------------------------------------------------- 0. leftovers, docs, figures
def test_leftovers():
    plan = (DOCS / "PROJECT_PLAN.md").read_text(encoding="utf-8")
    assert "exposure index" not in plan.lower() and "ward-level indicator panel (no composite index)" in plan
    bad = "saharareporters.com/2023/06/26"
    for f in [*ROOT.glob("src/*.py"), *ROOT.glob("docs/**/*.md"), *ROOT.glob("data/processed/*.csv"),
              *ROOT.glob("data/processed/**/*.csv"), ROOT / "README.md"]:
        assert bad not in f.read_text(encoding="utf-8", errors="ignore"), f
    na = pd.read_csv(PROCESSED / "flood_sources_not_accessible.csv", keep_default_na=False)
    assert ((na.url == "") & (na.publisher == "Sahara Reporters")).sum() == 1
    assert "| Sahara Reporters | not accessible | 403 |" in (DOCS / "sources.md").read_text(encoding="utf-8")


def test_phase5_docs_and_figures():
    from src.caveats import flood_caveat
    panel = (ARCHIVE / "05_panel.md").read_text(encoding="utf-8")
    assert flood_caveat() in panel
    assert "no composite index" in panel.lower() and "not weighted" in panel
    for fig in ("exposure_split_by_council.png", "planned_vs_satellite_towns.png", "ward_high_columns_map.png"):
        assert (ROOT / "figures" / "phase5" / fig).stat().st_size > 20_000, fig
        # Phase 5c: the "high" column-count map is internal only and is not embedded in the public doc
        assert (f"../figures/phase5/{fig}" in panel) == (fig != "ward_high_columns_map.png"), fig
    src = (ROOT / "src" / "s46_phase5_figures.py").read_text(encoding="utf-8")
    assert 'SCREEN = "flood-prone terrain (screening layer)"' in src
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for s in ("s42_gfm", "s43_split_towns", "s44_ward_panel", "s45_satellite_check", "s46_phase5_figures",
              "s47_phase5_doc", "Phase 5"):
        assert s in readme, s
    sources = (DOCS / "sources.md").read_text(encoding="utf-8")
    assert "Global Flood Monitoring" in sources and "Contains modified Copernicus Emergency Management Service" in sources


@needs_sat
def test_satellite_doc():
    t = (ARCHIVE / "05_satellite_check.md").read_text(encoding="utf-8")
    v = pd.read_csv(SAT / "satellite_verdict.csv")
    for _, x in v.iterrows():
        assert f"{x.layer}: {x.verdict}".lower() in t.lower() or x.verdict in t
    assert doc.PLAN_COMMIT[:7] in t and doc.PLAN_SHA256 in t
    assert "built-up areas" in t and "Contains modified Copernicus Emergency Management Service information" in t
    assert (ROOT / "figures" / "phase5" / "satellite_flood_over_v2.png").stat().st_size > 20_000
    # history rewrite recorded openly, CEMS "not a warning" line, GFM licence update (doc and README)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for text in (t, readme):
        assert doc.REWRITE_NOTE in text and doc.CEMS_NOT_WARNING in text and doc.GFM_NOTICE in text
        q = lambda h: h if h == "—" else f"`{h}`"  # noqa: E731
        for subject, orig, first, second, third, current in doc.REWRITE_HASHES:
            row = f"| {subject} | {q(orig)} | {q(first)} | {q(second)} | {q(third)} | `{current}` |"
            assert row in text, subject
    assert "read in a browser on 17 Dec 2026" in t
    assert doc.REWRITE_HASHES[doc.PLAN_ROW][0] == "Phase 5 plan: satellite flood check"
    assert doc.PLAN_COMMIT.startswith(doc.REWRITE_HASHES[doc.PLAN_ROW][-1])
    # the GFM notice on every output that uses GFM
    assert gfm.ATTRIBUTION == doc.GFM_NOTICE
    notice = (SAT / "NOTICE.md").read_text(encoding="utf-8")
    assert doc.GFM_NOTICE in notice
    for p in SAT.glob("*.csv"):
        assert f"`{p.name}`" in notice, p.name
    figs = (ROOT / "src" / "s46_phase5_figures.py").read_text(encoding="utf-8")
    assert "ATTRIBUTION as GFM_ATTRIBUTION" in figs and "{GFM_ATTRIBUTION}" in figs  # printed on the figure
    sources = (DOCS / "sources.md").read_text(encoding="utf-8")
    assert "GFM terms of service confirmed" in sources and "Not verified for GFM" not in sources

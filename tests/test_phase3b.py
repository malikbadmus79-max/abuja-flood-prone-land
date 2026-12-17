"""Phase 3b tests (peer-review revisions): statistics helpers, heat-elevation variants, growth denominators, road
sections, licences / wording in the docs, the frozen flood layer, and that the generated docs match the code."""
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString

from src.config import ARCHIVE, DOCS, INTERIM, PROCESSED, ROOT
from src import s28_exposure as ex
from src import s37_heat_elevation as he
from src import s38_growth_variants as gv

COUNCILS = ["AMAC", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Abaji"]


# ---------------------------------------------------------------- 4. statistics helpers
def test_bh_qvalues_known_example():
    p = np.array([0.01, 0.04, 0.03, 0.20])
    # sorted 0.01, 0.03, 0.04, 0.20 -> p*m/rank = 0.04, 0.06, 0.0533, 0.20 -> cumulative min from the top
    assert np.allclose(ex.bh_qvalues(p), [0.04, 0.05333, 0.05333, 0.20], atol=1e-4)
    assert np.allclose(ex.bh_qvalues([0.5]), [0.5])
    q = ex.bh_qvalues(np.random.default_rng(0).uniform(size=50))
    assert (q >= 0).all() and (q <= 1).all()


def test_fcr_z_widens_with_fewer_selected():
    assert np.isclose(ex.fcr_z(90, 90), 1.959964, atol=1e-4)  # all selected = ordinary 95 %
    assert ex.fcr_z(1, 90) > ex.fcr_z(10, 90) > ex.fcr_z(90, 90)


def test_material_and_status():
    assert ex.material([1.2, 1.15, 1.3]) and ex.material([0.5, 0.85])
    assert not ex.material([1.2, 1.05]) and not ex.material([0.8, 1.2])
    assert ex.status(True, 0.01, True, 29).startswith("indicative")
    assert ex.status(True, 0.01, True, 30) == "finding"
    assert ex.status(True, 0.06, True, 100) == "no finding"
    assert ex.status(False, 0.001, True, 100) == "no finding"
    assert ex.status(True, 0.001, False, 100) == "no finding"


def test_facility_baseline_statuses_follow_rules():
    b = pd.read_csv(PROCESSED / "exposure_facilities_baseline.csv")
    assert (b.tests_in_family == 2 * len(b)).all()
    # q-values are BH over all flood and heat tests together
    q = ex.bh_qvalues(np.concatenate([b.flood_p, b.heat_p]))
    assert np.allclose(q[:len(b)], b.flood_q, atol=1e-9) and np.allclose(q[len(b):], b.heat_q, atol=1e-9)
    for w in ("flood", "heat"):
        small = b.n < 30
        assert b.loc[small, f"{w}_status"].str.startswith("indicative").all()
        f = b[f"{w}_status"] == "finding"
        assert (b.loc[f, f"{w}_consistent"].astype(bool) & (b.loc[f, f"{w}_q"] < 0.05)
                & b.loc[f, f"{w}_ci_fcr_excludes_baseline"].astype(bool)).all()
        assert (b.loc[f, "n"] >= 30).all()
        # FCR interval is at least as wide as the 95 % one
        lo95 = b[f"{w}_ci95"].str.split("-").str[0].astype(float)
        lofcr = b[f"{w}_ci_fcr"].str.split("-").str[0].astype(float)
        assert (lofcr <= lo95 + 1e-9).all()


# ---------------------------------------------------------------- 1. facility heat denominator
def test_facility_heat_uses_settled_denominator():
    b = pd.read_csv(PROCESSED / "exposure_facilities_baseline.csv").set_index(["unit", "group"])
    c = pd.read_csv(PROCESSED / "exposure_facilities.csv").set_index(["unit", "group"])
    for k, r in b.iterrows():
        n_set = c.loc[k, "in_settled_cell"]
        assert r.n_in_settled_cell == n_set
        if n_set:
            assert np.isclose(r.heat_share_top20, c.loc[k, "in_heat_top20"] / n_set, atol=6e-5)
        assert np.isclose(r.heat_share_top20_of_all_facilities, c.loc[k, "in_heat_top20"] / c.loc[k, "n"], atol=6e-5)
    o = pd.read_csv(PROCESSED / "exposure_facilities_outside_settled.csv")
    assert (o.in_settled_cell + o.outside_settled_cell == o.n).all()
    assert np.allclose(o.share_outside_settled, o.outside_settled_cell / o.n, atol=6e-5)
    for g, d in o.groupby("group"):  # councils add up to the FCT
        assert d[d.unit != "FCT"].outside_settled_cell.sum() == d[d.unit == "FCT"].outside_settled_cell.iloc[0]


def test_jitter_and_coverage_tables():
    j = pd.read_csv(PROCESSED / "exposure_facilities_jitter.csv")
    assert set(j.jitter_m) == {50.0, 100.0}
    assert (j.jittered_p2_5 <= j.jittered_mean + 1e-9).all() and (j.jittered_mean <= j.jittered_p97_5 + 1e-9).all()
    assert j.share_flags_changed.between(0, 1).all()
    f = j[j.unit == "FCT"].set_index(["group", "jitter_m"]).share_flags_changed
    for g in ("all schools", "all health facilities"):
        assert f.loc[(g, 100.0)] >= f.loc[(g, 50.0)]  # a larger move changes more flags
    c = pd.read_csv(PROCESSED / "exposure_facilities_coverage.csv")
    ppl = pd.read_csv(PROCESSED / "exposure_people.csv")
    pg = ppl[(ppl.level == "FCT") & ppl["product"].str.startswith("GHS")].population.iloc[0]
    fc = c[(c.unit == "FCT") & (c.group == "all schools")].iloc[0]
    assert np.isclose(fc.per_10k_people_ghs, fc.n / pg * 1e4, atol=0.006)


# ---------------------------------------------------------------- 5. roads
def test_merge_sections_by_name_and_gap():
    g = gpd.GeoDataFrame({
        "name": ["A road", "A road", "A road", "", "", "B road"],
        "ref": ["", "", "", "A2", "", ""],
        "road_class": ["trunk", "trunk", "trunk", "trunk", "trunk", "primary"],
        "geometry": [LineString([(0, 0), (100, 0)]), LineString([(200, 0), (300, 0)]),  # 100 m gap: same section
                     LineString([(1000, 0), (1100, 0)]),  # 700 m away: new section
                     LineString([(0, 50), (100, 50)]),  # ref only
                     LineString([(0, 60), (100, 60)]),  # no name, no ref: alone
                     LineString([(110, 0), (190, 0)])]}, crs=32632)  # other class
    s = ex.merge_sections(g, gap=150)
    assert s[0] == s[1] and s[0] != s[2]
    assert len({s[3], s[4], s[5], s[0]}) == 4
    assert len(set(s)) == 5
    s2 = ex.merge_sections(g, gap=50)  # with a smaller tolerance the first two split
    assert s2[0] != s2[1]


def test_road_docs_use_centreline_headline():
    doc = (ARCHIVE / "03_exposure.md").read_text(encoding="utf-8")
    assert "possible access cut-off" not in doc
    assert "Major road sections crossing flood-prone terrain (candidates for field checks)" in doc
    assert "exposure_major_roads_flood.geojson" not in doc
    sec = pd.read_csv(PROCESSED / "exposure_major_road_sections.csv")
    s = pd.read_csv(PROCESSED / "exposure_major_roads_flood_summary.csv")
    assert f"{int(s.stretches.sum()):,} stretches →\n{len(sec):,} sections" in doc or \
           f"{int(s.stretches.sum()):,} stretches → {len(sec):,} sections" in doc
    tot = s.groupby("council").centreline_km.sum().round(1)
    for u, v in tot.items():
        assert f"| {u} | {v} |" in doc  # centreline km is the first numeric column of the council table


# ---------------------------------------------------------------- 2. heat vs elevation
def test_heat_elevation_helpers():
    x = np.arange(10.0)
    res, b = he.ols_residuals(3 + 2 * x, x)
    assert np.isclose(b, 2) and np.allclose(res, 0, atol=1e-9)
    r = he.pct_rank(np.array([1.0, 5.0, 10.0]), np.arange(1.0, 11.0))
    assert np.allclose(r, [0.1, 0.5, 1.0])
    score = np.arange(100.0).reshape(10, 10)
    mask = np.ones((10, 10), bool)
    assert he.top_share(score, mask, 20).sum() == 20
    units = {"a": np.zeros((10, 10), bool), "b": np.zeros((10, 10), bool)}
    units["a"][:5], units["b"][5:] = True, True
    t = he.within_unit_top(score, mask, units, 20)
    assert t[:5].sum() == 10 and t[5:].sum() == 10  # 20 % within each unit, although "b" is hotter
    assert he.rank_order({"x": 1, "y": 3, "z": 2}) == ["y", "z", "x"]


def test_heat_elevation_outputs():
    c = pd.read_csv(PROCESSED / "heat_elev_correlations.csv")
    assert c.spearman_rho.between(-1, 1).all()
    assert {"FCT", *COUNCILS} <= set(c.unit)
    fct = c[(c.unit == "FCT") & (c.against == "FABDEM elevation")].set_index("heat_measure").spearman_rho
    assert fct["day relative heat"] < 0  # day heat is higher on low ground
    p = pd.read_csv(PROCESSED / "heat_elev_people.csv")
    assert set(p.variant) == set(he.VARIANTS)
    for (v, prod), g in p.groupby(["variant", "product"]):
        f = g[g.unit == "FCT"].iloc[0]
        cs = g[g.unit != "FCT"][["population", "heat_top20", "both_central"]].sum()
        assert np.allclose(cs.to_numpy(float), f[["population", "heat_top20", "both_central"]].to_numpy(float), rtol=0.002)
    w = p[(p.variant == "within-council") & (p.unit != "FCT")]
    assert np.allclose(w.settled_hotspot_share_top20, 0.2, atol=0.002)  # within-council: 20 % in every council
    ld = pd.read_csv(PROCESSED / "heat_elev_leaders.csv")
    for _, r in ld.iterrows():
        order = r.order_by_share.split(" > ")
        assert order.index("Gwagwalada") + 1 == r.gwagwalada_rank and order.index("Kwali") + 1 == r.kwali_rank
        assert r.gwagwalada_and_kwali_lead == ({"Gwagwalada", "Kwali"} == set(order[:2]))
        col = "heat_share_top20" if r.measure.startswith("heat") else "both_share_central"
        g = p[(p.variant == r.variant) & (p["product"] == r["product"]) & (p.unit != "FCT")].set_index("unit")[col]
        assert order == list(g.sort_values(ascending=False).index)
    d = pd.read_csv(PROCESSED / "heat_elev_flood_dependence.csv")
    assert np.allclose(d.expected_if_independent, d.settled_in_flood_zone * d.settled_in_hotspot, atol=6e-4)
    assert np.allclose(d.observed_over_expected, d.observed_both / d.expected_if_independent, rtol=0.03)


def test_hotspots_described_as_relative():
    doc = (ARCHIVE / "03_exposure.md").read_text(encoding="utf-8")
    assert "relatively hottest settled land" in doc
    assert "not independent" in doc
    assert "mostly a between-council\neffect" not in doc and "is mostly a between-council effect" not in doc
    # each council listed once per group in the heat direction lines
    for line in [ln for ln in doc.splitlines() if ln.startswith("- all schools: ") or ln.startswith("- all health facilities: ")]:
        names = [n for n in COUNCILS if n in line]
        assert all(line.count(n) == 1 for n in names) and len(names) == 6


# ---------------------------------------------------------------- 3. growth denominators
def test_growth_variant_helpers():
    z = np.add.outer(np.zeros(5), np.arange(5) * 10.0)  # rises 10 m per 100 m cell in x
    assert np.allclose(gv.slope_percent(z, 100.0), 10.0)
    fs = np.array([1.0, 1.0, 0.0, 0.0])
    new = np.array([True, False, False, False])
    den = np.ones(4, bool)
    assert np.isclose(gv.ratio(fs, new, den), 2.0)
    assert np.isnan(gv.ratio(fs, np.zeros(4, bool), den))
    assert gv.side([1.2, 1.1]) == "above" and gv.side([0.9, np.nan]) == "below" and gv.side([0.9, 1.1]) == "mixed"
    assert gv.side([np.nan]) == "mixed"
    assert gv.is_material([1.2, 1.3]) and not gv.is_material([1.2, 1.05]) and not gv.is_material([])
    assert gv.verdict(True, True, True, True) == "finding"
    assert gv.verdict(True, False, True, True) == "conditional"
    assert gv.verdict(False, True, True, True) == "no consistent direction"


def test_block_bootstrap_brackets_ratio():
    rng = np.random.default_rng(1)
    fs = rng.uniform(size=(40, 40))
    unit = np.ones_like(fs, bool)
    den = unit.copy()
    new = fs > 0.5  # new building on the wetter half: ratio about 1.5
    r = gv.ratio(fs, new, den)
    lo, hi = gv.block_bootstrap(fs, new, den, unit, 5, n_boot=300, seed=3)
    assert lo < r < hi and lo > 1
    assert gv.block_bootstrap(fs, new, den, unit, 5, n_boot=300, seed=3) == (lo, hi)  # seeded


def test_growth_variant_outputs():
    r = pd.read_csv(PROCESSED / "growth_variants_ratios.csv")
    p2 = pd.read_csv(PROCESSED / "growth_into_risk_ratio.csv")
    base = r[(r.denominator == "all land (Phase 2)") & (r.aqueduct == "with Aqueduct")]
    m = base.merge(p2, on=["unit", "era", "built_threshold", "flood_variant"])
    assert len(m) == len(p2)
    assert np.allclose(m.ratio, m.growth_into_risk_ratio, atol=0.002)  # Phase 2 reproduced exactly
    dev = r[r.denominator != "all land (Phase 2)"]
    assert (dev.denominator_km2 <= r.denominator_km2.max()).all()
    for (u, e, t, f, a), g in r.groupby(["unit", "era", "built_threshold", "flood_variant", "aqueduct"]):
        g = g.set_index("denominator").denominator_km2
        assert g["developable, slope < 15 %"] <= g["developable, slope < 20 %"] <= g["all land (Phase 2)"] + 0.1
        assert g["developable, slope < 15 %, within 1 km of built-up"] <= g["developable, slope < 15 %, within 2 km of built-up"] \
            <= g["developable, slope < 15 %"]
    s = pd.read_csv(PROCESSED / "growth_variants_summary.csv")
    rob = pd.read_csv(PROCESSED / "growth_into_risk_robustness.csv").set_index(["unit", "era"])
    for _, x in s.iterrows():
        assert rob.loc[(x.unit, x.era), "direction"].startswith(x.consistent_direction)
        assert bool(x.material) == bool(rob.loc[(x.unit, x.era), "material"])
        assert x.status == gv.verdict(x.consistent_direction != "mixed", bool(x.material), bool(x.holds_under_alternatives),
                                      bool(x.boot_excludes_1))
        if x.holds_under_alternatives:
            assert x.variants_not_agreeing == 0
    b = pd.read_csv(PROCESSED / "growth_variants_bootstrap.csv")
    assert (b.boot_lo <= b.ratio_central + 1e-9).all() and (b.ratio_central <= b.boot_hi + 1e-9).all()
    diff = b.excludes_1 != ((b.boot_lo > 1) | (b.boot_hi < 1))
    # bounds are stored to 4 decimals: a disagreement is allowed only where a bound rounds to exactly 1
    assert (np.minimum((b.boot_lo - 1).abs(), (b.boot_hi - 1).abs())[diff] <= 1e-4).all()


def test_growth_robustness_flags_renamed():
    rob = pd.read_csv(PROCESSED / "growth_into_risk_robustness.csv")
    assert "robust" not in rob.columns and {"consistent_direction", "material"} <= set(rob.columns)
    m = rob.material.astype(bool)
    assert ((rob.loc[m, "ratio_min"] > 1.1) | (rob.loc[m, "ratio_max"] < 0.9)).all()
    assert (rob.loc[m, "consistent_direction"].astype(bool)).all()


# ---------------------------------------------------------------- 7. wording and green cover
def test_doc02_wording():
    doc = (ARCHIVE / "02_growth.md").read_text(encoding="utf-8")
    for bad in ("16-fold", "11-fold", "0.34–2.38 million", "**323 km²**", "robustly"):
        assert bad not in doc, bad
    assert "about 10-fold" in doc and "p. 18" in doc and "17.9 %" in doc and "22.7 %" in doc
    assert "GHS-BUILT-S" in doc and "not independent evidence" in doc
    assert "Estimated people living on flood-prone terrain" in doc


def test_doc03_wording_and_kutunku_low_variant():
    doc = (ARCHIVE / "03_exposure.md").read_text(encoding="utf-8")
    assert "Estimated people living on flood-prone terrain" in doc
    assert "(robust)" not in doc and "robustly" not in doc
    ppl = pd.read_csv(PROCESSED / "exposure_people.csv")
    k = ppl[(ppl.unit == "Kutunku") & ppl["product"].str.startswith("GHS")].iloc[0]
    assert f"On the cautious (low) flood variant, {100 * k.flood_share_low:.0f} %" in doc


def test_ndvi_direction_table_and_restricted_rank():
    d = pd.read_csv(PROCESSED / "green_cover_2014_2024_direction.csv")
    assert set(d.cells) == {"all land", "became built-up", "not built-up"}
    assert ((d.direction == "fell") == (d.median_ndvi_change < -0.025)).all()
    assert (d.share_fell + d.share_rose <= 1 + 1e-9).all()
    r = pd.read_csv(PROCESSED / "green_cover_new_built_ndvi_rank.csv")
    assert set(r.cells) == {"all land", "near-zero built at start (< 100 m2)"}
    for (per, u), g in r.groupby(["period", "unit"]):
        g = g.set_index("cells").new_built_km2
        if len(g) == 2:
            assert g["near-zero built at start (< 100 m2)"] <= g["all land"] + 1e-6


def test_ndvi_direction_helper():
    from src.s26_green_cover import ndvi_direction
    a = np.full((4, 4), 0.5)
    b = a.copy()
    b[:2] -= 0.2
    ok = np.ones((4, 4), bool)
    new = np.zeros((4, 4), bool)
    new[0] = True
    rows = {r["cells"]: r for r in ndvi_direction(a, b, ok, new, [("X", ok)], delta=0.05)}
    assert rows["became built-up"]["direction"] == "fell" and rows["became built-up"]["share_fell"] == 1.0
    assert rows["all land"]["share_fell"] == 0.5


# ---------------------------------------------------------------- 8. figures
def test_label_point_abaji_south_of_kwali():
    from src.config import FCT_COUNCILS
    from src.grid import G100
    from src.s17_phase1_summary import label_point
    c = gpd.read_file(FCT_COUNCILS).to_crs(G100.crs).set_index("shapeName")
    ab, kw = label_point(c.loc["Abaji"].geometry), label_point(c.loc["Kwali"].geometry)
    assert ab.y < kw.y
    for n, g in c.geometry.items():
        assert g.contains(label_point(g))


# ---------------------------------------------------------------- 6. licences
def test_licence_statements():
    src = (DOCS / "sources.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for t in (src, readme):
        assert "CC BY-NC-SA 4.0" in t and "flood-derived outputs" in t.lower()
    assert "exposure_major_roads_flood.geojson` is shared under ODbL" not in readme
    assert "OpenStreetMap protected areas" in src
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "data/interim/**/*.geojson" in gi


# ---------------------------------------------------------------- frozen flood layer
def test_flood_v2_files_match_recorded_hashes():
    from src.s36_validation_doc import FROZEN, HASHES, sha256
    h = pd.read_csv(HASHES)
    assert len(h) == len(FROZEN)
    doc = (ARCHIVE / "04_validation.md").read_text(encoding="utf-8")
    for _, r in h.iterrows():
        assert r.sha256 in doc
        f = ROOT / r.file
        if not f.exists():
            pytest.skip("flood v2 rasters not present locally (git-ignored)")
        assert sha256(f) == r.sha256, f"{r.file} changed: the flood v2 layer is frozen"


# ---------------------------------------------------------------- generated docs match the code
def test_doc03_matches_generator(tmp_path, monkeypatch):
    from src import s30_exposure_doc as d
    monkeypatch.setattr(d, "ARCHIVE", tmp_path)
    d.main()
    assert (tmp_path / "03_exposure.md").read_text(encoding="utf-8") == (ARCHIVE / "03_exposure.md").read_text(encoding="utf-8")


def test_doc02_phase3b_block_matches_generator():
    from src import s39_growth_doc as d
    block = d.build(pd.read_csv(PROCESSED / "growth_variants_ratios.csv"), pd.read_csv(PROCESSED / "growth_variants_summary.csv"),
                    pd.read_csv(PROCESSED / "growth_variants_bootstrap.csv"), pd.read_csv(PROCESSED / "growth_variants_masks.csv"))
    text = (ARCHIVE / "02_growth.md").read_text(encoding="utf-8")
    i, j = text.index(d.START), text.index(d.END) + len(d.END)
    assert text[i:j] == block
    assert "finding" in block and "conditional" in block


def test_no_large_or_interim_files_tracked():
    import subprocess
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert not [f for f in out if (f.startswith("data/interim/") or f.startswith("data/raw/")) and not f.endswith(".gitkeep")]
    assert not [f for f in out if f.endswith(".tif")]

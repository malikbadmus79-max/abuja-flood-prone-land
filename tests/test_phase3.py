"""Phase 3 tests: helper functions (synthetic inputs) and consistency of the exposure outputs."""
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import shapely
from shapely.geometry import LineString, Point

from src.config import PROCESSED
from src.grid import Grid
from src import s28_exposure as ex

G = Grid(100.0, 0.0, 1000.0, 10, 10)  # 10 x 10 cells of 100 m, x 0..1000, y 0..1000
VARS = ("low", "central", "high")


# ---------------------------------------------------------------- helpers
def test_cell_index_and_sample():
    a = np.arange(100, dtype=float).reshape(10, 10)
    r, c, ok = ex.cell_index([50, 950, -5, 1005], [950, 50, 500, 500], G)
    assert list(ok) == [True, True, False, False]
    assert (r[0], c[0]) == (0, 0) and (r[1], c[1]) == (9, 9)
    v = ex.sample(a, [50, 950, -5], [950, 50, 500], G, fill=-1)
    assert v.tolist() == [0.0, 99.0, -1.0]


def test_near_mask_distance_to_cell_square():
    m = np.zeros((10, 10), bool)
    m[5, 5] = True  # cell x 500..600, y 400..500
    x = np.array([550, 550, 550, 700.0, 671.0])
    y = np.array([450, 590, 610, 450, 571.0])
    hit = ex.near_mask(m, x, y, G, 100.0)
    # inside; 90 m above; 110 m above; 100 m right (edge); diagonal sqrt(71^2+71^2)=100.4 m
    assert hit.tolist() == [True, True, False, True, False]
    assert not ex.near_mask(m, x, y, G, 0.0)[1]


def test_names():
    assert ex.norm_name("  St. Mary's  Catholic-Hospital ") == "st mary s catholic hospital"
    assert ex.norm_name(None) == "" and ex.norm_name(np.nan) == ""
    assert ex.variant_name("LGEA Primary School Buga") == ex.variant_name("Local Government Education Authority Primary School Buga")
    assert ex.same_name("Ashara Primary School", "LEA Primary School Ashara", "variant")
    assert not ex.same_name("Ashara Primary School", "LEA Primary School Ashara", "exact")
    # another school level on the same site is not a duplicate
    assert not ex.same_name("Fyne International School", "Fyne International Junior Secondary School", "variant")
    # only generic words in the shorter name: not a duplicate
    assert not ex.same_name("Universal Basic Education Primary School", "UBE Primary School Yapye", "variant")
    assert not ex.same_name("", "", "exact") and not ex.same_name("", "x y z", "variant")


def test_duplicate_groups_and_clean_points():
    names = ["Alpha Clinic", "alpha  clinic", "Alpha Clinic", "Beta Clinic", ""]
    x = [0, 30, 500, 10, 5]
    y = [0, 0, 0, 0, 0]
    g = ex.duplicate_groups(names, x, y, 50.0)
    assert g[0] == g[1] and g[2] != g[0] and g[3] != g[0] and g[4] != g[0]
    poly = shapely.box(-100, -100, 600, 100)
    pts = gpd.GeoDataFrame({"name": names + ["Far Clinic"], "q": [1, 0, 0, 0, 0, 0]},
                           geometry=[Point(a, b) for a, b in zip(x + [5000], y + [0])], crs="EPSG:32632")
    keep, removed, rep = ex.clean_points(pts, "name", poly, priority=[("q", True)])
    assert len(keep) + len(removed) == len(pts)
    assert {r["reason"]: r["removed"] for r in rep}["outside the FCT boundary"] == 1
    assert sum(r["removed"] for r in rep) == len(removed) == 2
    kept_alpha = keep[keep.name.str.lower().str.contains("alpha") & (keep.geometry.x < 100)]
    assert len(kept_alpha) == 1 and kept_alpha.q.iloc[0] == 0  # priority keeps the lower q


def test_wilson_and_direction():
    lo, hi = ex.wilson(10, 100)
    assert lo < 0.1 < hi and 0 <= lo and hi <= 1
    assert np.isnan(ex.wilson(0, 0)[0])
    assert ex.direction([1.2, 1.1], 1) == "above"
    assert ex.direction([0.2, 0.3], [0.5, 0.4]) == "below"
    assert ex.direction([0.9, 1.1], 1) == "mixed"


def test_split_lines_and_runs():
    lines = np.array([LineString([(0, 0), (25, 0)]), LineString([(0, 0), (0, 5)])])
    parent, s, e, x, y = ex.split_lines(lines, 10.0)
    assert parent.tolist() == [0, 0, 0, 1]
    assert np.allclose(e - s, [25 / 3] * 3 + [5])
    assert np.isclose((e - s)[parent == 0].sum(), 25)
    assert np.allclose(x[:3], [25 / 6, 25 / 2, 25 * 5 / 6])
    assert ex.runs([0, 1, 1, 0, 1]) == [(1, 3), (4, 5)]
    assert ex.runs([0, 0]) == []


def test_piece_vectors_and_pair_weights():
    # two parallel carriageways 30 m apart, opposite directions (a dual carriageway), plus a two-way road 30 m further
    east = LineString([(0, 0), (100, 0)])
    west = LineString([(100, 30), (0, 30)])
    other = LineString([(0, 60), (100, 60)])
    geoms = [east, west, other]
    parent, start, end, x, y = ex.split_lines(geoms, step=10)
    dx, dy = ex.piece_vectors(geoms, parent, start, end)
    assert np.allclose(dx[parent == 0], 1) and np.allclose(dx[parent == 1], -1) and np.allclose(dy, 0)
    way = parent.copy()
    group = np.zeros(len(x), int)
    oneway = np.isin(parent, [0, 1])
    w = ex.pair_weights(x, y, dx, dy, way, group, oneway)
    assert np.allclose(w[parent == 0], 0.5) and np.allclose(w[parent == 1], 0.5)
    assert np.allclose(w[parent == 2], 1)  # not one-way: never halved
    assert np.isclose((w * (end - start)).sum() / 1000, 0.2)  # centreline km = one carriageway + the other road
    # same direction (two parallel one-way roads going the same way): not a dual carriageway
    geoms2 = [east, LineString([(0, 30), (100, 30)])]
    p2, s2, e2, x2, y2 = ex.split_lines(geoms2, step=10)
    dx2, dy2 = ex.piece_vectors(geoms2, p2, s2, e2)
    assert np.allclose(ex.pair_weights(x2, y2, dx2, dy2, p2, np.zeros(len(x2), int), np.ones(len(x2), bool)), 1)
    # too far apart, or different class group: not paired
    assert np.allclose(ex.pair_weights(x, y * 3, dx, dy, way, group, oneway), 1)
    assert np.allclose(ex.pair_weights(x, y, dx, dy, way, parent, oneway), 1)


def test_fill_nearest():
    r = np.zeros((3, 3), int)
    r[0, 0], r[2, 2] = 1, 2
    where = np.ones((3, 3), bool)
    where[1, 1] = False
    out, n = ex.fill_nearest(r, where)
    assert n == 6 and out[0, 1] == 1 and out[2, 1] == 2 and out[1, 1] == 0


# ---------------------------------------------------------------- outputs
@pytest.fixture(scope="module")
def ppl():
    return pd.read_csv(PROCESSED / "exposure_people.csv")


def test_people_totals_match_source(ppl):
    src = pd.read_csv(PROCESSED / "growth_population_totals_check.csv")
    src = src[src.year == 2025]
    for prod, key in (("GHS-POP 2025 (projected)", "GHS"), ("WorldPop R2025A 2025", "World")):
        tot = ppl[(ppl.level == "FCT") & (ppl["product"] == prod)].population.iloc[0]
        s = src[src["product"].str.startswith(key)].fct_total_source.iloc[0]
        assert abs(tot - s) / s < 0.001
    chk = pd.read_csv(PROCESSED / "exposure_people_totals_check.csv")
    assert (abs(chk.sum_of_councils - chk.fct_total) <= 0.001 * chk.fct_total).all()
    assert (abs(chk.sum_of_wards - chk.fct_total) <= 0.001 * chk.fct_total).all()
    assert (chk.fct_cells_without_ward == 0).all()


def test_people_nested_and_bounded(ppl):
    assert (ppl.flood_low <= ppl.flood_central + 1).all() and (ppl.flood_central <= ppl.flood_high + 1).all()
    assert (ppl.heat_top10 <= ppl.heat_top20 + 1).all() and (ppl.heat_top20 <= ppl.heat_top30 + 1).all()
    for v in VARS:
        assert (ppl[f"both_{v}"] <= np.minimum(ppl[f"flood_{v}"], ppl.heat_top20) + 1).all()
    assert (ppl.flood_high <= ppl.population + 1).all()
    # wards and councils add up to the FCT, per product
    for prod, g in ppl.groupby("product"):
        f = g[g.level == "FCT"].iloc[0]
        for lv in ("council", "ward"):
            s = g[g.level == lv][["flood_central", "heat_top20", "both_central"]].sum()
            assert np.allclose(s.to_numpy(), f[["flood_central", "heat_top20", "both_central"]].to_numpy(float), rtol=0.002, atol=5)


def test_people_robustness_consistent(ppl):
    rob = pd.read_csv(PROCESSED / "exposure_people_robustness.csv")
    assert (rob.flood_consistent == (rob.flood_vs_fct != "mixed")).all()
    for w in ("flood", "heat", "both"):  # material implies consistent and the whole ratio range outside 0.9-1.1
        m = rob[f"{w}_material"].astype(bool)
        assert (rob.loc[m, f"{w}_consistent"].astype(bool)).all()
        assert ((rob.loc[m, f"{w}_ratio_min"] > 1.1) | (rob.loc[m, f"{w}_ratio_max"] < 0.9)).all()
    fct = ppl[ppl.level == "FCT"].set_index("product")
    for _, r in rob[rob.level == "council"].iterrows():
        g = ppl[(ppl.unit == r.unit) & (ppl.level == "council")].set_index("product")
        diff = np.concatenate([(g.loc[p, [f"flood_share_{v}" for v in VARS]] - fct.loc[p, [f"flood_share_{v}" for v in VARS]]).to_numpy(float)
                               for p in g.index])
        if r.flood_vs_fct == "above":
            assert (diff > 0).all()
        elif r.flood_vs_fct == "below":
            assert (diff < 0).all()


def test_facility_cleaning_report():
    rep = pd.read_csv(PROCESSED / "exposure_facilities_cleaning.csv")
    cnt = pd.read_csv(PROCESSED / "exposure_facilities.csv")
    for kind, grp in (("school", "all schools"), ("health", "all health facilities")):
        r = rep[rep.facility == kind]
        kept = int(r[r.reason == "kept"].kept.iloc[0])
        assert r.input_points.iloc[0] == r[r.reason != "kept"].removed.sum() + kept
        assert cnt[(cnt.unit == "FCT") & (cnt.group == grp)].n.iloc[0] == kept
    rem = pd.read_csv(PROCESSED / "exposure_facilities_removed.csv")
    assert len(rem) == rep[rep.reason != "kept"].removed.sum()


def test_facility_counts_nested():
    c = pd.read_csv(PROCESSED / "exposure_facilities.csv")
    assert (c.in_flood_low <= c.in_flood_central).all() and (c.in_flood_central <= c.in_flood_high).all()
    for v in VARS:
        assert (c[f"in_flood_{v}"] <= c[f"in_flood_buf100_{v}"]).all()
        assert (c[f"in_both_{v}"] <= np.minimum(c[f"in_flood_{v}"], c.in_heat_top20)).all()
    assert (c.in_heat_top20 <= c.in_settled_cell).all()
    # councils add up to the FCT (every kept point lies in one council)
    for g, d in c.groupby("group"):
        assert d[d.unit != "FCT"].n.sum() == d[d.unit == "FCT"].n.iloc[0]
    # health levels add up to all health facilities
    f = c[c.unit == "FCT"].set_index("group")
    lv = [g for g in f.index if g.startswith("health: ")]
    assert f.loc[lv, "n"].sum() == f.loc["all health facilities", "n"]


def test_named_list_matches_counts():
    lst = pd.read_csv(PROCESSED / "exposure_facilities_in_flood_central.csv")
    c = pd.read_csv(PROCESSED / "exposure_facilities.csv").set_index(["unit", "group"])
    assert (lst.kind == "school").sum() == c.loc[("FCT", "all schools"), "in_flood_central"]
    assert (lst.kind == "health").sum() == c.loc[("FCT", "all health facilities"), "in_flood_central"]
    assert (lst.score_central >= 0.5).all() and (lst.score_high >= lst.score_central - 1e-6).all()


def test_baseline_ratio():
    b = pd.read_csv(PROCESSED / "exposure_facilities_baseline.csv")
    for v in VARS:
        ok = b[f"settled_flood_share_{v}"] > 0
        r = b.loc[ok, f"flood_share_{v}"] / b.loc[ok, f"settled_flood_share_{v}"]
        assert np.allclose(r, b.loc[ok, f"ratio_vs_settled_{v}"], atol=0.002)
    rob = b.flood_consistent.astype(bool)
    assert (b.loc[rob, "direction_vs_settled"] != "mixed").all()
    assert (b.loc[rob, "direction_vs_settled"] == b.loc[rob, "direction_vs_people"]).all()
    base = pd.read_csv(PROCESSED / "exposure_baselines.csv").set_index("unit")
    assert np.isclose(base.loc["FCT", "settled_heat_top20"], 0.2, atol=0.002)  # hotspots = top 20 % of settled cells


def test_roads():
    r = pd.read_csv(PROCESSED / "exposure_roads_km.csv")
    for v in VARS:
        assert (r[f"km_in_flood_{v}"] <= r.km_total + 1e-6).all()
    assert (r.km_in_flood_low <= r.km_in_flood_central).all() and (r.km_in_flood_central <= r.km_in_flood_high).all()
    for u, g in r.groupby("unit"):
        g = g.set_index("road_class")
        parts = g.loc[["trunk", "primary", "secondary", "other"]]
        assert np.isclose(parts.km_total.sum(), g.loc["all roads", "km_total"], atol=0.05)
        assert np.isclose(parts.km_in_flood_central.sum(), g.loc["all roads", "km_in_flood_central"], atol=0.05)
    for v in VARS:  # centreline (dual carriageways once) never exceeds carriageway, and is at least half of it
        assert (r[f"centreline_km_in_flood_{v}"] <= r[f"km_in_flood_{v}"] + 1e-6).all()
        assert (r[f"centreline_km_in_flood_{v}"] >= 0.5 * r[f"km_in_flood_{v}"] - 1e-6).all()
    assert (r.centreline_km_total <= r.km_total + 1e-6).all()
    f = r[r.unit == "FCT"].set_index("road_class")
    cs = r[(r.unit != "FCT") & (r.road_class == "all roads")].km_total.sum()
    assert np.isclose(cs, f.loc["all roads", "km_total"], rtol=0.001)


def test_major_road_outputs_consistent():
    """Phase 3b: no flood-scored GeoJSON in data/processed; summary, sections and road-km tables agree."""
    assert not (PROCESSED / "exposure_major_roads_flood.geojson").exists()
    assert not list(PROCESSED.glob("*.geojson"))
    s = pd.read_csv(PROCESSED / "exposure_major_roads_flood_summary.csv")
    assert {"stretches", "centreline_km", "carriageway_km", "stretches_also_in_low"} <= set(s.columns) and "km" not in s
    assert set(s.road_class) <= set(ex.CUTOFF_CLASSES)
    sec = pd.read_csv(PROCESSED / "exposure_major_road_sections.csv", keep_default_na=False)
    assert sec.section_id.is_unique and set(sec.road_class) <= set(ex.CUTOFF_CLASSES)
    assert sec.stretches.sum() == s.stretches.sum()
    assert np.isclose(sec.centreline_km.sum(), s.centreline_km.sum(), atol=0.5)
    assert np.isclose(sec.carriageway_km.sum(), s.carriageway_km.sum(), atol=0.5)
    assert (sec.centreline_km <= sec.carriageway_km + 0.002).all()
    assert (sec.centreline_km >= 0.5 * sec.carriageway_km - 0.002).all()
    km = pd.read_csv(PROCESSED / "exposure_roads_km.csv")
    km = km[(km.unit == "FCT") & km.road_class.isin(ex.CUTOFF_CLASSES)]
    assert np.isclose(s.carriageway_km.sum(), km.km_in_flood_central.sum(), rtol=0.01)
    assert np.isclose(s.centreline_km.sum(), km.centreline_km_in_flood_central.sum(), rtol=0.01)


def test_place_outside_labels_clear():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from src import s29_phase3_figures as fg
    fig, ax = plt.subplots(figsize=(6, 6))
    x0, y0, x1, y1 = fg.bounds()
    ax.set_xlim(x0, x1), ax.set_ylim(y0, y1)
    fct = gpd.read_file(fg.FCT_BOUNDARY).to_crs(fg.G100.crs).union_all()
    boxes = fg.place_outside(ax, fct, [])
    plt.close(fig)
    assert len(boxes) == 6
    assert not any(b.intersects(fct) for b in boxes)
    assert not any(a.intersects(b) for i, a in enumerate(boxes) for b in boxes[i + 1:])


def test_phase3_figures_exist():
    from src.config import ROOT
    for f in ("people_flood_heat_by_council.png", "facilities_in_flood_zones_map.png", "roads_in_flood_zones_by_class.png",
              "wards_people_in_flood_zones.png"):
        assert (ROOT / "figures" / "phase3" / f).stat().st_size > 20_000

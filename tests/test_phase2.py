"""Phase 2 checks: built-up grows, ratios are computed correctly, variants are consistent, population totals match."""
import numpy as np
import pandas as pd
import pytest
import rasterio
from PIL import Image

from src.config import INTERIM, PROCESSED, ROOT
from src.grid import G100, fct_mask

P = PROCESSED
pytestmark = pytest.mark.skipif(not (P / "growth_into_risk_ratio.csv").exists(), reason="Phase 2 not built")


def test_built_area_increases():
    c = pd.read_csv(P / "growth_cumulative_built_in_flood.csv")
    c = c[(c.unit == "FCT") & (c.flood_variant == "central")]
    for t, g in c.groupby("built_threshold"):
        b = g.sort_values("epoch").built_km2.values
        assert (np.diff(b) >= 0).all(), (t, b)


def test_new_built_matches_area_difference_plus_loss():
    a = pd.read_csv(P / "growth_built_area_by_era.csv")
    d = a.built_end_km2 - a.built_start_km2
    assert np.allclose(d, a.new_built_km2 - a.lost_built_km2, atol=0.02)


def test_ratio_is_share_over_share():
    r = pd.read_csv(P / "growth_into_risk_ratio.csv").dropna(subset=["growth_into_risk_ratio"])
    assert np.allclose(r.growth_into_risk_ratio, r.share_new_in_flood / r.share_land_in_flood, rtol=2e-3, atol=2e-3)


def test_ratio_recomputed_from_rasters():
    r = pd.read_csv(P / "growth_into_risk_ratio.csv")
    row = r[(r.unit == "FCT") & (r.start == 2005) & (r.built_threshold == "10%") & (r.flood_variant == "central")].iloc[0]
    with rasterio.open(INTERIM / "growth" / "built_m2_2005_g100.tif") as s:
        b0 = s.read(1)
    with rasterio.open(INTERIM / "growth" / "built_m2_2015_g100.tif") as s:
        b1 = s.read(1)
    with rasterio.open(INTERIM / "flood" / "flood_score_v2_central_g100.tif") as s:
        f = s.read(1)
    m = fct_mask(G100)
    new = (b1 >= 1000) & (b0 < 1000) & m
    assert abs(f[new].mean() / f[m].mean() - row.growth_into_risk_ratio) < 2e-3


def test_built_threshold_variants_nested():
    a = pd.read_csv(P / "growth_built_area_by_era.csv")
    w = a.pivot_table(index=["unit", "era"], columns="built_threshold", values="built_end_km2")
    assert (w["5%"] >= w["10%"]).all() and (w["10%"] >= w["20%"]).all()


def test_flood_variants_nested():
    r = pd.read_csv(P / "growth_into_risk_ratio.csv")
    for col in ("share_land_in_flood", "share_new_in_flood"):
        w = r.pivot_table(index=["unit", "era", "built_threshold"], columns="flood_variant", values=col)
        assert (w["low"] <= w["central"] + 1e-9).all() and (w["central"] <= w["high"] + 1e-9).all()


def test_robustness_flag_consistent():
    rob = pd.read_csv(P / "growth_into_risk_robustness.csv")
    assert (rob.combos == 9).all()
    assert (rob.consistent_direction == rob.combos_above_1.isin([0, 9])).all()


def test_population_totals_match_source():
    c = pd.read_csv(P / "growth_population_totals_check.csv")
    assert (abs(c.fct_total_g100 - c.fct_total_source) / c.fct_total_source < 0.001).all()
    assert (abs(c.rescale_factor - 1) < 0.01).all(), "sum resampling lost > 1 % before rescaling"


def test_population_councils_sum_to_fct():
    p = pd.read_csv(P / "growth_population_in_flood.csv")
    for (prod, y), g in p.groupby(["product", "year"]):
        fct = g[g.unit == "FCT"].population.iloc[0]
        assert abs(g[g.unit != "FCT"].population.sum() - fct) / fct < 0.01, (prod, y)


def test_population_in_flood_bounded_and_nested():
    p = pd.read_csv(P / "growth_population_in_flood.csv")
    assert (p.pop_in_flood_low <= p.pop_in_flood_central).all() and (p.pop_in_flood_central <= p.pop_in_flood_high).all()
    assert (p.pop_in_flood_high <= p.population).all()


def test_ndvi_composites_on_grid():
    for e in (1986, 2001, 2014, 2024):
        with rasterio.open(INTERIM / "ndvi" / f"ndvi_c{e}.tif") as s:
            assert s.crs.to_string() == "EPSG:32632" and s.transform.almost_equals(G100.transform)
            a = s.read(1)
        v = a[fct_mask(G100)]
        assert np.isfinite(v).mean() > 0.99
        assert np.nanmin(v) >= -1 and np.nanmax(v) <= 1


def test_timelapse_frames_same_size():
    frames = sorted((ROOT / "figures" / "phase2" / "timelapse").glob("built_*.png"))
    assert len(frames) == 9
    sizes = {Image.open(f).size for f in frames}
    assert len(sizes) == 1, sizes

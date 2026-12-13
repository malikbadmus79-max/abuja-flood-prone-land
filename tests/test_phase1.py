"""Phase 1 checks: common grid, score ranges, nested flood zones, hotspot shares, no NaN inside the FCT."""
from pathlib import Path

import numpy as np
import pytest
import rasterio

from src.config import INTERIM
from src.grid import G30, G100, fct_mask

FL, HT = INTERIM / "flood", INTERIM / "heat"
pytestmark = pytest.mark.skipif(not (FL / "flood_score_central_g100.tif").exists() or not (HT / "heat_score.tif").exists(),
                                reason="Phase 1 rasters not built")

G100_LAYERS = (sorted(FL.glob("flood_score_*_g100.tif")) + sorted(FL.glob("flood_share_*_g100.tif"))
               + sorted(FL.glob("aqueduct_rp100_*_g100.tif"))
               + [HT / f for f in ("relheat_mean.tif", "heat_score.tif", "heat_hotspot_top10.tif", "heat_hotspot_top20.tif",
                                    "heat_hotspot_top30.tif", "relheat_trend_slope.tif", "relheat_trend_p.tif")])
G30_LAYERS = sorted(FL.glob("flood_zone_*_g30.tif")) + sorted(FL.glob("hand_*km2.tif"))


def _read(p):
    with rasterio.open(p) as s:
        return s.read(1), s


@pytest.mark.parametrize("path", G100_LAYERS, ids=lambda p: Path(p).name)
def test_g100_layers_share_grid(path):
    with rasterio.open(path) as s:
        assert s.crs.to_string() == "EPSG:32632"
        assert (s.width, s.height) == (G100.width, G100.height)
        assert s.transform.almost_equals(G100.transform)


@pytest.mark.parametrize("path", G30_LAYERS, ids=lambda p: Path(p).name)
def test_g30_layers_share_grid(path):
    with rasterio.open(path) as s:
        assert s.crs.to_string() == "EPSG:32632"
        assert (s.width, s.height) == (G30.width, G30.height)
        assert s.transform.almost_equals(G30.transform)


def test_grids_share_outer_edges():
    assert G30.bounds == G100.bounds


@pytest.mark.parametrize("path", sorted(FL.glob("flood_score_*_g100.tif")) + [HT / "heat_score.tif"], ids=lambda p: Path(p).name)
def test_scores_in_unit_interval_and_no_nan_in_fct(path):
    a, _ = _read(path)
    v = a[fct_mask(G100)]
    assert np.isfinite(v).all(), f"{np.isnan(v).sum()} NaN cells inside the FCT"
    assert v.min() >= 0 and v.max() <= 1


def test_flood_zones_nested():
    z = {k: _read(FL / f"flood_zone_{k}_g30.tif")[0] == 1 for k in ("low", "central", "high")}
    assert not (z["low"] & ~z["central"]).any()
    assert not (z["central"] & ~z["high"]).any()


def test_flood_scores_nested():
    s = {k: _read(FL / f"flood_score_{k}_g100.tif")[0] for k in ("low", "central", "high")}
    m = fct_mask(G100)
    assert (s["low"][m] <= s["central"][m] + 1e-6).all()
    assert (s["central"][m] <= s["high"][m] + 1e-6).all()


@pytest.mark.parametrize("pct", [10, 20, 30])
def test_hotspot_shares(pct):
    h, _ = _read(HT / f"heat_hotspot_top{pct}.tif")
    share = (h[fct_mask(G100)] == 1).mean()
    assert abs(share - pct / 100) < 0.005


def test_hotspots_nested():
    h = {p: _read(HT / f"heat_hotspot_top{p}.tif")[0] == 1 for p in (10, 20, 30)}
    assert not (h[10] & ~h[20]).any() and not (h[20] & ~h[30]).any()


def test_relative_heat_no_nan_in_fct():
    a, _ = _read(HT / "relheat_mean.tif")
    assert np.isfinite(a[fct_mask(G100)]).all()


def test_hand_non_negative():
    a, _ = _read(FL / "hand_1km2.tif")
    assert np.nanmin(a) >= 0

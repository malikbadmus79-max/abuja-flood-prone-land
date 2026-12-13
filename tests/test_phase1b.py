"""Phase 1b checks: flood v2 (FABDEM HAND + pluvial) grids, ranges, nesting; secondary flood-guide table."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import rasterio

from src.config import INTERIM, PROCESSED
from src.grid import G30, G100, fct_mask

FL = INTERIM / "flood"
VARIANTS = ("low", "central", "high")
needs_v2 = pytest.mark.skipif(not (FL / "flood_score_v2_central_g100.tif").exists(), reason="flood v2 not built")


def _read(p):
    with rasterio.open(p) as s:
        return s.read(1)


V2_G30 = [FL / f"zone_{k}_{v}_g30.tif" for k in ("fluvial_fabdem", "pluvial", "flood_v2") for v in VARIANTS] + \
         [FL / f for f in ("hand_fabdem_1km2.tif", "twi_fabdem_g30.tif", "sink_depth_fabdem_g30.tif")]
V2_G100 = [FL / f"flood_score_v2_{v}{s}_g100.tif" for v in VARIANTS for s in ("", "_2050rcp45", "_2050rcp85")]


@needs_v2
@pytest.mark.parametrize("path", V2_G30, ids=lambda p: Path(p).name)
def test_v2_g30_grid(path):
    with rasterio.open(path) as s:
        assert s.crs.to_string() == "EPSG:32632"
        assert (s.width, s.height) == (G30.width, G30.height)
        assert s.transform.almost_equals(G30.transform)


@needs_v2
@pytest.mark.parametrize("path", V2_G100, ids=lambda p: Path(p).name)
def test_v2_scores_grid_range_nan(path):
    with rasterio.open(path) as s:
        assert s.crs.to_string() == "EPSG:32632"
        assert (s.width, s.height) == (G100.width, G100.height)
        assert s.transform.almost_equals(G100.transform)
        a = s.read(1)
    inside = a[fct_mask(G100)]
    assert not np.isnan(inside).any()
    assert inside.min() >= 0 and inside.max() <= 1


@needs_v2
@pytest.mark.parametrize("kind", ["fluvial_fabdem", "pluvial", "flood_v2"])
def test_v2_zones_nested(kind):
    z = {v: _read(FL / f"zone_{kind}_{v}_g30.tif") == 1 for v in VARIANTS}
    assert not (z["low"] & ~z["central"]).any()
    assert not (z["central"] & ~z["high"]).any()


@needs_v2
@pytest.mark.parametrize("v", VARIANTS)
def test_v2_is_union(v):
    f = _read(FL / f"zone_fluvial_fabdem_{v}_g30.tif") == 1
    p = _read(FL / f"zone_pluvial_{v}_g30.tif") == 1
    c = _read(FL / f"zone_flood_v2_{v}_g30.tif") == 1
    assert np.array_equal(c, f | p)


@needs_v2
def test_v2_scores_nested():
    s = {v: _read(FL / f"flood_score_v2_{v}_g100.tif") for v in VARIANTS}
    m = fct_mask(G100)
    assert (s["low"][m] <= s["central"][m] + 1e-6).all()
    assert (s["central"][m] <= s["high"][m] + 1e-6).all()


@needs_v2
def test_pluvial_twi_share_close_to_target():
    fct = fct_mask(G30)
    for v, target in (("low", 0.05), ("central", 0.10), ("high", 0.20)):
        share = (_read(FL / f"zone_pluvial_{v}_g30.tif") == 1)[fct].mean()
        # TWI quantile on non-water land + sinks: at least the target, at most ~1 point above
        assert target - 0.005 <= share <= target + 0.01, (v, share)


@needs_v2
def test_fabdem_hand_nonnegative():
    h = _read(FL / "hand_fabdem_1km2.tif")
    assert np.nanmin(h) >= 0


def test_flood_guide_table():
    p = PROCESSED / "fct_flood_guide_2026.csv"
    if not p.exists():
        pytest.skip("flood guide not extracted")
    df = pd.read_csv(p)
    assert (df.source_label == "secondary, based on NIHSA AFO 2026").all()
    assert df.page.between(1, 17).all()
    roads = df[df.category == "roads"].value.tolist()
    assert "43" in [str(r) for r in roads]
    assert set(df[df.category == "flood_prone_area"].item) >= {"Kubwa", "Gwagwalada", "Nyanya", "Garki"}


# ----------------------------------------------------------------------------------------------- heat v2
HV = INTERIM / "heat" / "v2"
needs_heat = pytest.mark.skipif(not (HV / "heat_score_v2.tif").exists(), reason="heat v2 not built")
HEAT_G100 = [HV / f for f in ("settled_g100.tif", "urban_day_relheat_mean.tif", "heat_score_v2.tif", "heat_score_v2_flag.tif")] + \
            [HV / f"urban_heat_hotspot_top{p}.tif" for p in (10, 20, 30)] + [HV / f"heat_hotspot_v2_top{p}.tif" for p in (10, 20, 30)]


@needs_heat
@pytest.mark.parametrize("path", HEAT_G100, ids=lambda p: Path(p).name)
def test_heat_v2_grid(path):
    with rasterio.open(path) as s:
        assert s.crs.to_string() == "EPSG:32632"
        assert (s.width, s.height) == (G100.width, G100.height)
        assert s.transform.almost_equals(G100.transform)


@needs_heat
def test_night_on_g100_if_present():
    p = HV / "night_relheat_mean_g100.tif"
    if not p.exists():
        pytest.skip("night heat pending")
    with rasterio.open(p) as s:
        assert s.transform.almost_equals(G100.transform)
        a = s.read(1)
    assert not np.isnan(a[fct_mask(G100)]).any()


@needs_heat
def test_heat_score_v2_range_and_nan():
    a = _read(HV / "heat_score_v2.tif")[fct_mask(G100)]
    assert not np.isnan(a).any()
    assert a.min() >= 0 and a.max() <= 1


@needs_heat
def test_heat_flags_consistent():
    flag = _read(HV / "heat_score_v2_flag.tif")
    settled = _read(HV / "settled_g100.tif") == 1
    assert set(np.unique(flag[settled])) <= {1, 3}
    assert set(np.unique(flag[~settled])) == {2}


@needs_heat
@pytest.mark.parametrize("prefix", ["urban_heat_hotspot", "heat_hotspot_v2"])
def test_urban_hotspot_shares_and_nesting(prefix):
    fct = fct_mask(G100)
    settled = (_read(HV / "settled_g100.tif") == 1) & fct
    h = {p: _read(HV / f"{prefix}_top{p}.tif") == 1 for p in (10, 20, 30)}
    for p in (10, 20, 30):
        assert not (h[p] & ~(_read(HV / "settled_g100.tif") == 1)).any(), "hotspot outside settled cells"
        share = (h[p] & settled).sum() / settled.sum()
        assert abs(share - p / 100) <= 0.01, (prefix, p, share)
    assert not (h[10] & ~h[20]).any() and not (h[20] & ~h[30]).any()

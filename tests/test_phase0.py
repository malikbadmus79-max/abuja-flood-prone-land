"""Phase 0 checks: boundaries, clipping helper and inventory consistency."""
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin

from src.clip import clip_raster
from src.config import CRS_METRIC, FCT_BOUNDARY, FCT_BUFFER, FCT_COUNCILS, FCT_WARDS, PROCESSED

COUNCILS = {"Abaji", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Municipal Area Council"}


def test_six_area_councils():
    c = gpd.read_file(FCT_COUNCILS)
    assert set(c["shapeName"]) == COUNCILS


def test_councils_tile_the_fct():
    f = gpd.read_file(FCT_BOUNDARY).to_crs(CRS_METRIC)
    c = gpd.read_file(FCT_COUNCILS).to_crs(CRS_METRIC)
    # councils cover the FCT to within 1 % of its area
    assert abs(c.area.sum() - f.area.sum()) / f.area.sum() < 0.01


def test_fct_area_plausible():
    # published FCT area estimates range ~7,315-8,000 km2
    a = gpd.read_file(FCT_BOUNDARY).to_crs(CRS_METRIC).area.iloc[0] / 1e6
    assert 7000 < a < 8100


def test_buffer_contains_fct_and_is_about_5km():
    f = gpd.read_file(FCT_BOUNDARY).to_crs(CRS_METRIC).geometry.iloc[0]
    b = gpd.read_file(FCT_BUFFER).to_crs(CRS_METRIC).geometry.iloc[0]
    assert b.contains(f.buffer(-1))
    # nearest point of the buffer outline is ~5 km from the FCT (buffer polygon is segment-approximated)
    assert 4950 < b.exterior.distance(f) <= 5001


def test_wards_are_fct_only():
    w = gpd.read_file(FCT_WARDS)
    assert len(w) == 62
    assert set(w["statecode"]) == {"FC"}


def test_clip_raster_masks_outside_buffer(tmp_path):
    # synthetic 0.01-degree raster covering 6-8.5 E, 7.5-10 N filled with ones
    src = tmp_path / "ones.tif"
    prof = dict(driver="GTiff", height=250, width=250, count=1, dtype="float32", crs="EPSG:4326",
                transform=from_origin(6.0, 10.0, 0.01, 0.01), nodata=-9999.0)
    with rasterio.open(src, "w", **prof) as d:
        d.write(np.ones((1, 250, 250), dtype="float32"))
    out = clip_raster(src, tmp_path / "clipped.tif")
    with rasterio.open(out) as s:
        a = s.read(1, masked=True)
        bounds = s.bounds
    b = gpd.read_file(FCT_BUFFER).total_bounds
    assert bounds.left <= b[0] and bounds.right >= b[2] and bounds.bottom <= b[1] and bounds.top >= b[3]
    assert bounds.right - bounds.left < 1.5  # cropped, not the full 2.5 degrees
    assert 0 < a.count() < a.size        # some cells masked (outside buffer), some kept
    assert float(a.max()) == 1.0


@pytest.mark.skipif(not (PROCESSED / "inventory_rasters.csv").exists(), reason="inventory not built")
def test_every_raster_covers_the_fct():
    r = pd.read_csv(PROCESSED / "inventory_rasters.csv")
    assert (r["fct_bbox_covered"] > 0.999).all(), r.loc[r.fct_bbox_covered <= 0.999, "file"].tolist()


@pytest.mark.skipif(not (PROCESSED / "inventory_rasters.csv").exists(), reason="inventory not built")
def test_ghsl_built_up_never_decreases():
    r = pd.read_csv(PROCESSED / "inventory_rasters.csv")
    b = r[r.file.str.contains("ghs_built_s")].sort_values("epoch")
    assert b["sum_in_fct"].is_monotonic_increasing

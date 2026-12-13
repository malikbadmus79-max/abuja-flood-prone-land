"""Common analysis grids (Phase 1 onward).

- G100: EPSG:32632 (UTM 32N), 100 m cells, covering the FCT + 5 km buffer.
- G30:  EPSG:32632, 30 m cells, same extent (used for HAND / flood zones).
The origin is snapped to a multiple of 300 m and the extent is a whole number of 300 m blocks, so both grids
share exactly the same outer edges (100 m and 30 m cells do not nest one-to-one; 30 m -> 100 m aggregation uses
area-weighted averaging, see `aggregate_share`).
"""
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask, rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject

from src.config import CRS_METRIC, FCT_BOUNDARY, FCT_BUFFER, FCT_COUNCILS

BLOCK = 300.0


@dataclass(frozen=True)
class Grid:
    res: float
    xmin: float
    ymax: float
    width: int
    height: int
    crs: str = CRS_METRIC

    @property
    def transform(self):
        return from_origin(self.xmin, self.ymax, self.res, self.res)

    @property
    def shape(self):
        return (self.height, self.width)

    @property
    def bounds(self):
        return (self.xmin, self.ymax - self.height * self.res, self.xmin + self.width * self.res, self.ymax)

    def profile(self, dtype="float32", nodata=np.nan):
        return dict(driver="GTiff", width=self.width, height=self.height, count=1, dtype=dtype, crs=self.crs,
                    transform=self.transform, nodata=nodata, compress="deflate", tiled=True,
                    blockxsize=256, blockysize=256)


def _extent():
    b = gpd.read_file(FCT_BUFFER).to_crs(CRS_METRIC).total_bounds
    xmin = np.floor(b[0] / BLOCK) * BLOCK
    ymin = np.floor(b[1] / BLOCK) * BLOCK
    xmax = np.ceil(b[2] / BLOCK) * BLOCK
    ymax = np.ceil(b[3] / BLOCK) * BLOCK
    return xmin, ymin, xmax, ymax


def make_grid(res: float) -> Grid:
    xmin, ymin, xmax, ymax = _extent()
    return Grid(res, xmin, ymax, int(round((xmax - xmin) / res)), int(round((ymax - ymin) / res)))


G100 = make_grid(100.0)
G30 = make_grid(30.0)


def write(path, arr, grid: Grid, nodata=np.nan, tags=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    dtype = str(arr.dtype)
    with rasterio.open(path, "w", **grid.profile(dtype=dtype, nodata=nodata)) as d:
        d.write(arr, 1)
        if tags:
            d.update_tags(**{k: str(v) for k, v in tags.items()})
    return path


def read(path):
    with rasterio.open(path) as s:
        return s.read(1, masked=False)


def to_grid(src_path, grid: Grid, resampling=Resampling.bilinear, dst_dtype="float32", band=1):
    """Reproject any raster onto `grid`; source nodata becomes NaN (float) in the output."""
    with rasterio.open(src_path) as s:
        dst = np.full(grid.shape, np.nan, dtype=dst_dtype)
        reproject(rasterio.band(s, band), dst, dst_transform=grid.transform, dst_crs=grid.crs,
                  resampling=resampling, src_nodata=s.nodata, dst_nodata=np.nan)
    return dst


def aggregate_share(fine: np.ndarray, fine_grid: Grid, coarse_grid: Grid) -> np.ndarray:
    """Area-weighted mean of a 0/1 (or fractional) fine raster on the coarse grid (GDAL 'average' weights partial cells)."""
    dst = np.full(coarse_grid.shape, np.nan, dtype="float32")
    reproject(fine.astype("float32"), dst, src_transform=fine_grid.transform, src_crs=fine_grid.crs,
              dst_transform=coarse_grid.transform, dst_crs=coarse_grid.crs, resampling=Resampling.average,
              src_nodata=np.nan, dst_nodata=np.nan)
    return dst


def fct_mask(grid: Grid) -> np.ndarray:
    """True for cells whose centre lies inside the FCT boundary."""
    f = gpd.read_file(FCT_BOUNDARY).to_crs(grid.crs)
    return geometry_mask(f.geometry, out_shape=grid.shape, transform=grid.transform, invert=True)


def council_raster(grid: Grid):
    """Integer raster of area councils (1..6, 0 outside) and the id->name mapping."""
    c = gpd.read_file(FCT_COUNCILS).to_crs(grid.crs).sort_values("shapeName").reset_index(drop=True)
    ids = {i + 1: n for i, n in enumerate(c["shapeName"])}
    r = rasterize([(g, i + 1) for i, g in enumerate(c.geometry)], out_shape=grid.shape, transform=grid.transform,
                  fill=0, dtype="uint8")
    return r, ids

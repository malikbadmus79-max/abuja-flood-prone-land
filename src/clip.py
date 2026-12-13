"""Clip rasters/vectors to the FCT + 5 km buffer, keeping native CRS and resolution."""
from pathlib import Path

import geopandas as gpd
import rasterio
from rasterio.mask import mask

from src.config import FCT_BUFFER


def study_area(crs=None) -> gpd.GeoDataFrame:
    g = gpd.read_file(FCT_BUFFER)
    return g.to_crs(crs) if crs is not None else g


def clip_raster(src_path, dst_path: Path, extra_tags: dict | None = None) -> Path:
    """Crop to the buffer's bounding window and set outside-buffer cells to nodata."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(src_path) as src:
        area = study_area(src.crs)
        nodata = src.nodata
        if nodata is None:
            nodata = -9999 if src.dtypes[0].startswith(("float", "int")) else 0
        data, transform = mask(src, area.geometry, crop=True, nodata=nodata, all_touched=True)
        prof = src.profile.copy()
        prof.update(driver="GTiff", height=data.shape[1], width=data.shape[2], transform=transform,
                    nodata=nodata, compress="deflate", tiled=True, blockxsize=256, blockysize=256)
        tags = src.tags()
    with rasterio.open(dst_path, "w", **prof) as dst:
        dst.write(data)
        dst.update_tags(**tags, **(extra_tags or {}), clipped_to="FCT (geoBoundaries ADM1) + 5 km buffer",
                        source_file=Path(str(src_path)).name)
    return dst_path


def clip_vector(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    area = study_area(gdf.crs)
    return gdf[gdf.intersects(area.geometry.iloc[0])].copy()

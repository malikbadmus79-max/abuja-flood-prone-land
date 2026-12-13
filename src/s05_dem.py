"""Step 2e: Copernicus DEM GLO-30 (Planetary Computer STAC `cop-dem-glo-30`), FCT + 5 km.

Tiles are 1x1 degree COGs at 1 arc-second (EPSG:4326); only the buffer window is read and
mosaicked with odc-stac at native resolution. Output: data/interim/dem/cop_dem_glo30_fct.tif
"""
import geopandas as gpd
import planetary_computer as pc
import pystac_client
import rasterio
from odc.stac import load

from src.clip import clip_raster
from src.config import FCT_BUFFER, INTERIM
from src.fetch import log_download

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"


def main():
    buf = gpd.read_file(FCT_BUFFER)
    bbox = tuple(buf.total_bounds)
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
    items = list(cat.search(collections=["cop-dem-glo-30"], bbox=bbox).items())
    print("tiles:", [i.id for i in items])
    ds = load(items, bands=["data"], bbox=bbox, crs="EPSG:4326", resolution=1 / 3600, chunks={})
    da = ds["data"].isel(time=0) if "time" in ds.dims and ds.sizes["time"] == 1 else ds["data"].max("time")
    da = da.compute()
    tmp = INTERIM / "dem" / "_cop_dem_bbox.tif"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    da.rio.write_crs("EPSG:4326").rio.write_nodata(-32767.0).rio.to_raster(tmp, compress="deflate")
    out = INTERIM / "dem" / "cop_dem_glo30_fct.tif"
    clip_raster(tmp, out, {"source": "Copernicus DEM GLO-30 via Planetary Computer",
                           "tiles": ",".join(i.id for i in items), "units": "m (EGM2008)"})
    tmp.unlink()
    log_download("Copernicus DEM GLO-30 (Planetary Computer, window read)", out,
                 f"{STAC}/collections/cop-dem-glo-30 items: {','.join(i.id for i in items)}")
    with rasterio.open(out) as s:
        print(out.name, s.shape, s.res)


if __name__ == "__main__":
    import rioxarray  # noqa: F401  (registers .rio accessor)
    main()

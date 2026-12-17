"""Phase 1A (1-3): terrain flood proxy, HAND (height above nearest drainage), at 30 m.

Steps
1. Copernicus DEM GLO-30 -> G30 grid (EPSG:32632, 30 m), bilinear.
2. pysheds: fill pits -> fill depressions -> resolve flats -> D8 flow direction -> flow accumulation.
3. Stream networks for 3 accumulation thresholds (1, 5, 25 km2 upstream area). Each is compared with OSM waterways
   (river/stream/canal/drain): recall = share of OSM waterway length within 90 m of a derived stream;
   precision = share of derived stream length within 90 m of an OSM waterway (lower bound: OSM streams incomplete).
4. HAND = elevation above the nearest stream cell along the D8 flow path (pysheds compute_hand, raw DEM heights,
   negatives clipped to 0), computed for each threshold.
5. Permanent water from JRC Global Surface Water occurrence (Planetary Computer `jrc-gsw`, item 0E_10Nv1_3_2020 = GSW v1.3, 1984-2020):
   occurrence >= 75 % -> permanent water (excluded from flood-prone land).
6. Flood-prone zones (chosen threshold): HAND <= 2 m (low), <= 5 m (central), <= 10 m (high), minus permanent water.
Outputs (data/interim/flood/, git-ignored): dem_g30.tif, acc_g30.tif, streams_{thr}.tif, hand_{thr}.tif,
gsw_occurrence_g30.tif, flood_zone_{low,central,high}_g30.tif;
data/processed/stream_threshold_test.csv (committed).
"""
import ast
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
from rasterio.enums import Resampling
from rasterio.features import rasterize
from scipy import ndimage

from src.config import INTERIM, PROCESSED
from src.grid import G30, fct_mask, read, to_grid, write

OUT = INTERIM / "flood"
THRESHOLDS_KM2 = [1, 5, 25]
# Chosen after reviewing data/processed/stream_threshold_test.csv: the sparsest network that recovers >= 95 % of OSM
# river length AND >= 75 % of OSM stream length (1 km2: 96.6 % / 79.5 %; 5 km2: 95.4 % / 52.5 %). See docs/archive/01_hazards.md.
CHOSEN_KM2 = 1
GSW_PERMANENT = 75      # % occurrence
HAND_CUTS = {"low": 2.0, "central": 5.0, "high": 10.0}
DEM_NODATA = -9999.0
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"


def cells_for(km2):
    return int(round(km2 * 1e6 / (G30.res ** 2)))


def dem_to_grid():
    dem = to_grid(INTERIM / "dem" / "cop_dem_glo30_fct.tif", G30, Resampling.bilinear)
    dem[~np.isfinite(dem)] = DEM_NODATA  # pysheds needs a finite nodata value
    write(OUT / "dem_g30.tif", dem, G30, nodata=DEM_NODATA, tags={"source": "Copernicus DEM GLO-30, bilinear to G30"})
    return OUT / "dem_g30.tif"


def route_full(dem_path):
    """pysheds conditioning and D8 routing; returns every intermediate (pit-filled and depression-filled DEMs too)."""
    # pysheds 0.5 still calls np.in1d, removed in numpy >= 2.4; np.isin is the documented drop-in replacement.
    if not hasattr(np, "in1d"):
        np.in1d = np.isin
    from pysheds.grid import Grid
    grid = Grid.from_raster(str(dem_path))
    dem = grid.read_raster(str(dem_path))
    pit = grid.fill_pits(dem)
    pit_copy = np.array(pit, dtype="float32", copy=True)  # fill_depressions modifies its input in place
    flooded = grid.fill_depressions(pit)
    inflated = grid.resolve_flats(flooded)
    fdir = grid.flowdir(inflated)
    acc = grid.accumulation(fdir)
    return {"grid": grid, "dem": dem, "pit": pit_copy, "flooded": flooded, "inflated": inflated, "fdir": fdir, "acc": acc}


def condition_and_route(dem_path):
    r = route_full(dem_path)
    return r["grid"], r["dem"], r["inflated"], r["fdir"], r["acc"]


def osm_waterway_rasters():
    w = gpd.read_file(INTERIM / "water" / "osm_waterways_fct.gpkg").to_crs(G30.crs)
    w["ww"] = w["tags"].map(lambda t: ast.literal_eval(t).get("waterway"))
    out = {}
    for k, kinds in {"river": ["river"], "stream": ["stream", "canal", "drain", "ditch"]}.items():
        g = w[w.ww.isin(kinds)]
        out[k] = rasterize(((geom, 1) for geom in g.geometry), out_shape=G30.shape, transform=G30.transform,
                           fill=0, dtype="uint8", all_touched=True).astype(bool)
    return out


def threshold_test(acc, fct, thresholds=THRESHOLDS_KM2, out_csv=PROCESSED / "stream_threshold_test.csv"):
    osm = osm_waterway_rasters()
    near_osm = ndimage.binary_dilation(osm["river"] | osm["stream"], iterations=3)  # ~90 m
    rows = []
    for km2 in thresholds:
        s = (acc >= cells_for(km2)) & fct
        near_s = ndimage.binary_dilation(s, iterations=3)
        rows.append({
            "threshold_km2": km2, "threshold_cells": cells_for(km2),
            "stream_km_in_fct": round(s.sum() * G30.res / 1000, 0),
            "drainage_density_km_per_km2": round(s.sum() * G30.res / 1000 / (fct.sum() * G30.res ** 2 / 1e6), 3),
            "recall_osm_river": round((near_s & osm["river"] & fct).sum() / max((osm["river"] & fct).sum(), 1), 3),
            "recall_osm_stream": round((near_s & osm["stream"] & fct).sum() / max((osm["stream"] & fct).sum(), 1), 3),
            "precision_vs_osm_all": round((s & near_osm).sum() / max(s.sum(), 1), 3),
        })
    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    print(df.to_string(index=False))
    return df


def gsw_occurrence():
    from odc.geo.geobox import GeoBox
    from odc.stac import load
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
    gb = GeoBox(G30.shape, G30.transform, G30.crs)
    lon_lat = gpd.GeoSeries.from_xy([G30.bounds[0], G30.bounds[2]], [G30.bounds[1], G30.bounds[3]],
                                    crs=G30.crs).to_crs(4326)
    bbox = (lon_lat.x.min(), lon_lat.y.min(), lon_lat.x.max(), lon_lat.y.max())
    items = list(cat.search(collections=["jrc-gsw"], bbox=bbox).items())
    print("jrc-gsw items:", [i.id for i in items])
    ds = load(items, bands=["occurrence"], geobox=gb, resampling="nearest", chunks={})
    occ = ds["occurrence"].max("time").values.astype("float32")
    occ[occ > 100] = 0  # 255 = no data / no water observation
    write(OUT / "gsw_occurrence_g30.tif", occ, G30, tags={"source": "JRC GSW occurrence via Planetary Computer",
                                                          "items": ",".join(i.id for i in items)})
    return occ


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fct = fct_mask(G30)
    dem_path = dem_to_grid()
    grid, dem, inflated, fdir, acc = condition_and_route(dem_path)
    acc_a = np.asarray(acc, dtype="float32")
    write(OUT / "acc_g30.tif", acc_a, G30, tags={"units": "upstream cells (30 m)"})
    threshold_test(acc_a, fct)
    dem_a = np.asarray(dem, dtype="float32")
    dem_a[dem_a == DEM_NODATA] = np.nan
    for km2 in THRESHOLDS_KM2:
        streams = acc >= cells_for(km2)
        hand = np.asarray(grid.compute_hand(fdir, dem, streams), dtype="float32")
        hand[~np.isfinite(dem_a)] = np.nan
        hand = np.where(np.isfinite(hand), np.clip(hand, 0, None), np.nan).astype("float32")
        write(OUT / f"streams_{km2}km2.tif", np.asarray(streams, dtype="uint8"), G30, nodata=255)
        write(OUT / f"hand_{km2}km2.tif", hand, G30, tags={"stream_threshold_km2": km2, "units": "m"})
        print(f"HAND {km2} km2: FCT share HAND<=5 m = {np.nanmean(hand[fct] <= 5):.3f}", flush=True)

    occ = gsw_occurrence()
    water = occ >= GSW_PERMANENT
    hand = read(OUT / f"hand_{CHOSEN_KM2}km2.tif")
    for name, cut in HAND_CUTS.items():
        z = ((hand <= cut) & ~water).astype("uint8")
        z[~np.isfinite(hand)] = 255
        write(OUT / f"flood_zone_{name}_g30.tif", z, G30, nodata=255,
              tags={"rule": f"HAND <= {cut} m (streams >= {CHOSEN_KM2} km2) and JRC GSW occurrence < {GSW_PERMANENT} %"})
        print(name, "share of FCT:", round(float((z[fct] == 1).mean()), 4))
    print("permanent water share of FCT:", round(float(water[fct].mean()), 4))


if __name__ == "__main__":
    if "zones" in sys.argv[1:]:  # rebuild zones only (after changing CHOSEN_KM2)
        fct = fct_mask(G30)
        occ = read(OUT / "gsw_occurrence_g30.tif")
        water = occ >= GSW_PERMANENT
        hand = read(OUT / f"hand_{CHOSEN_KM2}km2.tif")
        for name, cut in HAND_CUTS.items():
            z = ((hand <= cut) & ~water).astype("uint8")
            z[~np.isfinite(hand)] = 255
            write(OUT / f"flood_zone_{name}_g30.tif", z, G30, nodata=255,
                  tags={"rule": f"HAND <= {cut} m (streams >= {CHOSEN_KM2} km2) and GSW occurrence < {GSW_PERMANENT} %"})
            print(name, round(float((z[fct] == 1).mean()), 4))
    else:
        main()

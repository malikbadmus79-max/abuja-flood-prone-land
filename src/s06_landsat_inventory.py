"""Step 2f: inventory (no bulk download) of Landsat Collection 2 Level-2 dry-season scenes over the FCT.

Planetary Computer STAC, collection `landsat-c2-l2` (Landsat 4/5/7/8/9). For each target year
(~1986, 1996, 2006, 2016, 2026) we search the dry seasons (Nov-Mar) within +/-2 years and record
scene counts, cloud cover, WRS-2 path/row and share of the FCT covered.

Harmattan haze is not captured by eo:cloud_cover, so for the best candidates we also read a
coarse overview of the surface-reflectance blue band over the FCT and report its median: high
dry-season blue SR (> ~0.08) indicates haze/dust. This reads only a small overview, not the scene.
Also counts scenes for EVERY dry season 1984/85-2026/27 (metadata only) so archive gaps are explicit.
Outputs: data/processed/landsat_inventory_scenes.csv, data/processed/landsat_inventory_summary.csv,
         data/processed/landsat_dry_season_counts.csv
"""
import datetime as dt

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
from rasterio.warp import transform_geom
from rasterio.features import geometry_mask
from shapely.geometry import shape, mapping

from src.config import CRS_METRIC, FCT_BOUNDARY, PROCESSED

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
TARGETS = [1986, 1996, 2006, 2016, 2026]
# search half-window (years) per target; wider for 1996 (known archive gap) and 2006 (L7 SLC-off era)
WINDOW = {1986: 2, 1996: 5, 2006: 4, 2016: 2, 2026: 2}
SLC_OFF_DATE = "2003-05-31"  # Landsat 7 scan-line corrector failure
TODAY = dt.date(2026, 12, 13)


def seasons_for(year: int):
    """Dry seasons Nov(y-1)-Mar(y) for y in year-w..year+w, not beyond today."""
    out = []
    w = WINDOW[year]
    for y in range(year - w, year + w + 1):
        start, end = dt.date(y - 1, 11, 1), min(dt.date(y, 3, 31), TODAY)
        if start < TODAY:
            out.append((f"{y-1}/{str(y)[2:]}", start, end))
    return out


def blue_median(item, fct_geom_wgs84) -> float:
    """Median SR blue reflectance over the FCT from a ~1/16 overview (scale/offset applied)."""
    asset = item.assets["blue"]
    try:
        with rasterio.open(asset.href) as src:
            ov = 16
            h, w = max(1, src.height // ov), max(1, src.width // ov)
            a = src.read(1, out_shape=(h, w)).astype("float32")
            t = src.transform * src.transform.scale(src.width / w, src.height / h)
            g = transform_geom("EPSG:4326", src.crs, mapping(fct_geom_wgs84))
            m = geometry_mask([g], out_shape=(h, w), transform=t, invert=True) & (a > 0)
        if m.sum() < 50:
            return np.nan
        sr = a[m] * 0.0000275 - 0.2   # Collection 2 L2 SR scale/offset
        return float(np.median(sr))
    except Exception as e:  # network or asset problems should not kill the inventory
        print("  blue read failed", item.id, e)
        return np.nan


def main():
    fct = gpd.read_file(FCT_BOUNDARY)
    fct_geom = fct.geometry.iloc[0]
    fct_area = fct.to_crs(CRS_METRIC).area.iloc[0]
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
    rows = []
    for target in TARGETS:
        for label, start, end in seasons_for(target):
            search = cat.search(collections=["landsat-c2-l2"], intersects=mapping(fct_geom),
                                datetime=f"{start.isoformat()}/{end.isoformat()}")
            items = list(search.items())
            print(target, label, len(items), "scenes", flush=True)
            for it in items:
                p = it.properties
                cov = gpd.GeoSeries([shape(it.geometry).intersection(fct_geom)], crs="EPSG:4326").to_crs(CRS_METRIC).area.iloc[0] / fct_area
                rows.append({
                    "target_year": target, "season": label, "id": it.id,
                    "date": p["datetime"][:10], "platform": p.get("platform"),
                    "path": p.get("landsat:wrs_path"), "row": p.get("landsat:wrs_row"),
                    "cloud_cover": p.get("eo:cloud_cover"), "cloud_cover_land": p.get("landsat:cloud_cover_land"),
                    "fct_coverage": round(cov, 3), "collection_category": p.get("landsat:collection_category"),
                    "_item": it,
                })
    df = pd.DataFrame(rows)
    df["month"] = pd.to_datetime(df["date"]).dt.month
    df["harmattan_peak_month"] = df["month"].isin([12, 1, 2])
    df["l7_slc_off"] = (df.platform == "landsat-7") & (df.date > SLC_OFF_DATE)
    df["rank_group"] = df["l7_slc_off"].astype(int)  # 0 = preferred (no SLC-off gaps)

    # haze check on best candidates: per target, per path/row with >=20% FCT coverage, 3 lowest-cloud
    df["blue_sr_median_fct"] = np.nan
    # per target: 3 clearest preferred-sensor scenes per path/row (SLC-off L7 only if nothing else)
    pool = df[(df.fct_coverage >= 0.2) & (df.cloud_cover <= 30)].copy()
    best_grp = pool.groupby("target_year")["rank_group"].transform("min")
    cand = (pool[pool.rank_group == best_grp].sort_values("cloud_cover")
            .groupby(["target_year", "path", "row"]).head(3))
    for idx, r in cand.iterrows():
        df.loc[idx, "blue_sr_median_fct"] = blue_median(r["_item"], fct_geom)
        print("  blue", r["id"], df.loc[idx, "blue_sr_median_fct"], flush=True)

    df = df.drop(columns="_item").sort_values(["target_year", "date", "path", "row"])
    PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED / "landsat_inventory_scenes.csv", index=False)

    summ = []
    for t, g in df.groupby("target_year"):
        good = g[(g.cloud_cover <= 10) & (g.fct_coverage >= 0.2)]
        summ.append({
            "target_year": t, "scenes_all": len(g), "scenes_cloud_le10": len(good),
            "dates_cloud_le10": good["date"].nunique(),
            "platforms": ",".join(sorted(g.platform.dropna().unique())),
            "path_rows": ",".join(sorted({f"{int(a):03d}/{int(b):03d}" for a, b in zip(g.path, g.row)})),
            "seasons_searched": g.season.nunique() if len(g) else 0,
            "seasons_with_any_scene": g.season.nunique(),
            "scenes_cloud_le10_no_slc_off": int((~good.l7_slc_off).sum()),
            "best_ids": ";".join(good.sort_values(["rank_group", "blue_sr_median_fct", "cloud_cover"]).id.head(4)),
        })
    pd.DataFrame(summ).to_csv(PROCESSED / "landsat_inventory_summary.csv", index=False)
    print(pd.DataFrame(summ).to_string())


def all_seasons():
    """Scene counts for every dry season (Nov-Mar), 1984/85 to 2026/27, scenes covering >= 50 % of the FCT."""
    fct = gpd.read_file(FCT_BOUNDARY)
    fct_geom = fct.geometry.iloc[0]
    fct_area = fct.to_crs(CRS_METRIC).area.iloc[0]
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
    rows = []
    for y in range(1985, 2028):
        start, end = dt.date(y - 1, 11, 1), min(dt.date(y, 3, 31), TODAY)
        items = list(cat.search(collections=["landsat-c2-l2"], intersects=mapping(fct_geom),
                                datetime=f"{start}/{end}").items())
        for it in items:
            p = it.properties
            cov = gpd.GeoSeries([shape(it.geometry).intersection(fct_geom)], crs="EPSG:4326").to_crs(CRS_METRIC).area.iloc[0] / fct_area
            plat = p.get("platform")
            slc_off = plat == "landsat-7" and p["datetime"][:10] > SLC_OFF_DATE
            rows.append({"season": f"{y-1}/{str(y)[2:]}", "id": it.id, "date": p["datetime"][:10], "platform": plat,
                         "cloud_cover": p.get("eo:cloud_cover"), "fct_coverage": round(cov, 3), "l7_slc_off": slc_off})
        print("season", y - 1, len(items), flush=True)
    d = pd.DataFrame(rows)
    d = d[d.fct_coverage >= 0.5]
    d["sensor"] = np.where(d.platform.isin(["landsat-8", "landsat-9"]), "OLI / OLI-2",
                           np.where(d.l7_slc_off, "ETM+ SLC-off (striped)", "TM / ETM+ (no gaps)"))
    seasons = [f"{y-1}/{str(y)[2:]}" for y in range(1985, 2028)]
    allc = d.groupby("season").size().reindex(seasons, fill_value=0).rename("scenes_any_cloud")
    clear = d[d.cloud_cover <= 10].groupby(["season", "sensor"]).size().unstack(fill_value=0).reindex(seasons, fill_value=0)
    out = pd.concat([allc, clear.add_prefix("clear_")], axis=1).fillna(0).astype(int)
    out.index.name = "season"
    out.to_csv(PROCESSED / "landsat_dry_season_counts.csv")
    print(out.to_string())


if __name__ == "__main__":
    import sys
    if "all" in sys.argv[1:]:
        all_seasons()
    else:
        main()

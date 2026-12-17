"""Phase 4 step 5: spot-check Kutunku ward (Gwagwalada town), which Phase 3 found to have the highest flood exposure.

Evidence put side by side (nothing here is tuned):
1. Sentinel-2 L2A (Planetary Computer STAC `sentinel-2-l2a`, 10 m): the clearest recent dry-season scene and the clearest
   scene of the 2026 rainy season (Jul-Oct; falls back to 2025 if none is clear). True colour + MNDWI water
   (MNDWI = (B03 - B11) / (B03 + B11) > 0, SCL cloud / shadow masked).
2. What the flood zone covers in the ward: settled cells, flood score, HAND, distance to the mapped streams,
   JRC Global Surface Water occurrence (1984-2020).
3. Reported events in or next to the ward (from flood_events.csv).
Only the ward window (+1.5 km) is read; the scene subset is kept in data/interim/kutunku/ (git-ignored).
Outputs: data/processed/validation/kutunku_check.csv, kutunku_scenes.csv, figures/phase4/kutunku_check.jpg.
"""
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from odc.stac import load
from rasterio.features import geometry_mask

from src.s32_flood_events import kept_events
from src.config import CRS_METRIC, FCT_WARDS, INTERIM, PROCESSED, ROOT
from src.fetch import log_download
from src.grid import G30, G100, read
from src.s28_exposure import FL, layers, sample

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
WARD = "Kutunku"
PAD_M = 1500
OUT = PROCESSED / "validation"
FIG = ROOT / "figures" / "phase4"
CACHE = INTERIM / "kutunku"
TILE = "32PKQ"  # the ward lies wholly in this tile
MAX_WARD_MASKED = 0.2
BANDS = ["B02", "B03", "B04", "B11", "SCL"]
BAD_SCL = (0, 1, 3, 8, 9, 10)  # no data, saturated, cloud shadow, cloud medium / high, cirrus


# ---------------------------------------------------------------- helpers (tested)
def mndwi(green, swir):
    g, s = np.asarray(green, float), np.asarray(swir, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where((g + s) > 0, (g - s) / (g + s), np.nan)


def stretch(rgb, lo=2, hi=98):
    """Per-band percentile stretch to 0-1 (NaN-safe)."""
    out = np.empty_like(rgb, dtype=float)
    for i in range(rgb.shape[-1]):
        b = rgb[..., i].astype(float)
        a, z = np.nanpercentile(b, lo), np.nanpercentile(b, hi)
        out[..., i] = np.clip((b - a) / (z - a if z > a else 1), 0, 1)
    return np.nan_to_num(out)


# ---------------------------------------------------------------- data
def ward_geom():
    w = gpd.read_file(FCT_WARDS).to_crs(CRS_METRIC)
    return w[w["ward"] == WARD].geometry.iloc[0]


def candidates(cat, bbox_ll, dates, max_cloud):
    """Scenes of the MGRS tile that holds the ward, clearest first."""
    items = list(cat.search(collections=["sentinel-2-l2a"], bbox=bbox_ll, datetime=dates,
                            query={"eo:cloud_cover": {"lt": max_cloud}}).items())
    items = [i for i in items if f"_T{TILE}_" in i.id]  # recent items lack the s2:mgrs_tile property
    return sorted(items, key=lambda i: (round(i.properties.get("eo:cloud_cover", 100), 0), -i.datetime.timestamp()))


def load_scene(item, bbox_m, tag):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"s2_{tag}_{item.id}.tif"
    if not path.exists():
        ds = load([item], bands=BANDS, crs=CRS_METRIC, resolution=10, x=(bbox_m[0], bbox_m[2]), y=(bbox_m[1], bbox_m[3]),
                  chunks={}).isel(time=0).compute()
        arr = np.stack([ds[b].values.astype("float32") for b in BANDS])
        tr = ds.odc.geobox.transform
        with rasterio.open(path, "w", driver="GTiff", width=arr.shape[2], height=arr.shape[1], count=len(BANDS),
                           dtype="float32", crs=CRS_METRIC, transform=tr, compress="deflate") as d:
            d.write(arr)
            d.update_tags(source=f"Planetary Computer sentinel-2-l2a {item.id}", bands=",".join(BANDS))
        log_download(f"Sentinel-2 L2A {item.id} (Kutunku window, Planetary Computer)", path,
                     f"{STAC}/collections/sentinel-2-l2a/items/{item.id}")
    with rasterio.open(path) as s:
        return s.read(), s.transform, s.shape


def zone30(variant="central"):
    return read(FL / f"zone_flood_v2_{variant}_g30.tif") == 1


def window(arr, grid, bbox):
    c0 = int((bbox[0] - grid.xmin) // grid.res)
    c1 = int(np.ceil((bbox[2] - grid.xmin) / grid.res))
    r0 = int((grid.ymax - bbox[3]) // grid.res)
    r1 = int(np.ceil((grid.ymax - bbox[1]) / grid.res))
    ext = (grid.xmin + c0 * grid.res, grid.xmin + c1 * grid.res, grid.ymax - r1 * grid.res, grid.ymax - r0 * grid.res)
    return arr[r0:r1, c0:c1], ext


# ---------------------------------------------------------------- analysis
def ward_stats(w):
    L = layers()
    inward = ~geometry_mask([w], out_shape=G100.shape, transform=G100.transform)
    settled = L["settled"] & inward
    zone = L["fs"]["central"] >= 0.5
    rows = [("ward area (km2)", w.area / 1e6), ("settled 100 m cells", int(settled.sum())),
            ("share of settled cells in flood zone (central)", zone[settled].mean()),
            ("share of settled cells in flood zone (low)", (L["fs"]["low"] >= 0.5)[settled].mean()),
            ("share of settled cells in flood zone (high)", (L["fs"]["high"] >= 0.5)[settled].mean())]
    w30 = ~geometry_mask([w], out_shape=G30.shape, transform=G30.transform)
    z30 = zone30()
    flu = read(FL / "zone_fluvial_fabdem_central_g30.tif") == 1
    plu = read(FL / "zone_pluvial_central_g30.tif") == 1
    hand = read(FL / "hand_fabdem_1km2.tif")
    gsw = np.nan_to_num(read(FL / "gsw_occurrence_g30.tif"), nan=0)
    streams = np.nan_to_num(read(FL / "streams_1km2.tif"), nan=0) > 0
    from scipy.ndimage import distance_transform_edt
    dstream = distance_transform_edt(~streams) * G30.res
    rows += [("share of ward 30 m cells in flood zone v2 (central)", z30[w30].mean()),
             ("  of which fluvial layer", (z30 & flu)[w30].sum() / max(z30[w30].sum(), 1)),
             ("  of which pluvial layer", (z30 & plu)[w30].sum() / max(z30[w30].sum(), 1)),
             ("median HAND in ward flood zone (m)", float(np.nanmedian(hand[w30 & z30]))),
             ("median HAND in ward outside zone (m)", float(np.nanmedian(hand[w30 & ~z30]))),
             ("median distance from zone cell to mapped stream (m)", float(np.median(dstream[w30 & z30]))),
             ("ward 30 m cells ever water in JRC GSW 1984-2020 (occurrence > 0)", int((gsw[w30] > 0).sum())),
             ("ward 30 m cells water > 25 % of the time (GSW)", int((gsw[w30] > 25).sum()))]
    return pd.DataFrame(rows, columns=["measure", "value"])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    w = ward_geom()
    x0, y0, x1, y1 = w.bounds
    bbox_m = (x0 - PAD_M, y0 - PAD_M, x1 + PAD_M, y1 + PAD_M)
    bbox_ll = tuple(gpd.GeoSeries([w.envelope.buffer(PAD_M)], crs=CRS_METRIC).to_crs(4326).total_bounds)
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
    seasons = {"dry": [("2025-11-01/2026-12-13", 10)],
               "wet": [("2026-07-01/2026-10-31", 60), ("2025-07-01/2025-10-31", 60)]}
    srows, imgs = [], {}
    for tag, tries in seasons.items():
        done = False
        for dates, mc in tries:
            for it in candidates(cat, bbox_ll, dates, mc)[:8]:
                arr, tr, shape = load_scene(it, bbox_m, tag)
                b = dict(zip(BANDS, arr))
                bad = np.isin(b["SCL"], BAD_SCL)
                wmask = ~geometry_mask([w], out_shape=shape, transform=tr)
                if bad[wmask].mean() > MAX_WARD_MASKED:
                    continue
                water = (mndwi(b["B03"], b["B11"]) > 0) & ~bad
                imgs[tag] = (stretch(np.dstack([b["B04"], b["B03"], b["B02"]])), water, bad, tr, shape)
                srows.append({"season": tag, "item": it.id, "date": it.datetime.date().isoformat(),
                              "scene_cloud_pct": it.properties.get("eo:cloud_cover"), "ward_masked_pct": 100 * bad[wmask].mean(),
                              "ward_water_px_10m": int(water[wmask].sum()), "ward_water_km2": water[wmask].sum() * 100 / 1e6})
                done = True
                break
            if done:
                break
    sc = pd.DataFrame(srows)
    sc.to_csv(OUT / "kutunku_scenes.csv", index=False)
    st = ward_stats(w)
    # water in zone vs outside (wet scene), on the 30 m zone resampled by nearest cell
    _, water, bad, tr, shape = imgs["wet"]
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]]
    xs, ys = tr.c + (cc + 0.5) * tr.a, tr.f + (rr + 0.5) * tr.e
    zs = sample(zone30().astype(float), xs.ravel(), ys.ravel(), G30).reshape(shape) == 1
    wmask = ~geometry_mask([w], out_shape=shape, transform=tr) & ~bad
    st = pd.concat([st, pd.DataFrame([
        ("wet scene: share of clear ward pixels in zone that are water (MNDWI > 0)", water[wmask & zs].mean()),
        ("wet scene: share of clear ward pixels outside zone that are water", water[wmask & ~zs].mean())],
        columns=["measure", "value"])])
    ev = kept_events()
    near = gpd.GeoSeries(gpd.points_from_xy(ev.x, ev.y), crs=CRS_METRIC).distance(w) <= 2000
    evk = ev[near.values]
    evk[["row_id", "event_date", "place_as_reported", "precision", "deaths", "publisher", "source_url"]].to_csv(
        OUT / "kutunku_events.csv", index=False)
    st.to_csv(OUT / "kutunku_check.csv", index=False)
    fig_kutunku(w, imgs, sc, evk, bbox_m)
    print(sc.to_string())
    print(st.to_string())
    print(evk[["row_id", "event_date", "place_as_reported"]].to_string())


def redraw():
    """Redraw kutunku_check.jpg from the cached scenes in kutunku_scenes.csv (no new scene search, no download)."""
    w = ward_geom()
    x0, y0, x1, y1 = w.bounds
    bbox_m = (x0 - PAD_M, y0 - PAD_M, x1 + PAD_M, y1 + PAD_M)
    sc = pd.read_csv(OUT / "kutunku_scenes.csv")
    imgs = {}
    for _, r in sc.iterrows():
        with rasterio.open(CACHE / f"s2_{r.season}_{r['item']}.tif") as s:
            arr, tr, shape = s.read(), s.transform, s.shape
        b = dict(zip(BANDS, arr))
        bad = np.isin(b["SCL"], BAD_SCL)
        water = (mndwi(b["B03"], b["B11"]) > 0) & ~bad
        imgs[r.season] = (stretch(np.dstack([b["B04"], b["B03"], b["B02"]])), water, bad, tr, shape)
    ev = kept_events()
    near = gpd.GeoSeries(gpd.points_from_xy(ev.x, ev.y), crs=CRS_METRIC).distance(w) <= 2000
    fig_kutunku(w, imgs, sc, ev[near.values], bbox_m)


def fig_kutunku(w, imgs, sc, evk, bbox_m):
    flu, ext = window((read(FL / "zone_fluvial_fabdem_central_g30.tif") == 1).astype(float), G30, bbox_m)
    z, _ = window(zone30().astype(float), G30, bbox_m)
    plu_only = (z == 1) & (flu == 0)
    e30 = (ext[0], ext[1], ext[2], ext[3])
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.9))
    for ax, tag in zip(axes, ("dry", "wet")):
        rgb, water, bad, tr, shape = imgs[tag]
        e = (tr.c, tr.c + shape[1] * tr.a, tr.f + shape[0] * tr.e, tr.f)
        ax.imshow(rgb, extent=e)
        if tag == "dry":
            ax.imshow(np.ma.masked_where(flu == 0, flu), extent=e30, cmap=matplotlib.colors.ListedColormap(["#ff2d55"]),
                      alpha=0.55, interpolation="nearest")
            ax.imshow(np.ma.masked_where(~plu_only, plu_only), extent=e30, cmap=matplotlib.colors.ListedColormap(["#ffcc00"]),
                      alpha=0.45, interpolation="nearest")
        else:
            ax.imshow(np.ma.masked_where(~water, water), extent=e, cmap=matplotlib.colors.ListedColormap(["#00e5ff"]), alpha=0.9)
        # Phase 5b licence fix: no GRID3 ward outline (CC BY-SA geometry) over the FABDEM-derived zone; one ward point.
        wp = w.representative_point()
        ax.scatter([wp.x], [wp.y], s=160, marker="P", facecolor="white", edgecolor="black", lw=1.0, zorder=6)
        # Phase 5c: event markers drawn at coordinates rounded to 3 decimals of a degree (about 100 m) in this public
        # figure; the analysis uses the geocoded points.
        pub = gpd.GeoSeries(gpd.points_from_xy(evk.lon.round(3), evk.lat.round(3)), crs="EPSG:4326").to_crs(CRS_METRIC)
        ax.scatter(pub.x, pub.y, s=70, marker="o", facecolor="#30d158", edgecolor="black", lw=1.2, zorder=5)
        ax.set_xlim(bbox_m[0], bbox_m[2]); ax.set_ylim(bbox_m[1], bbox_m[3])
        ax.set_xticks([]); ax.set_yticks([]); ax.set_xlabel(""); ax.set_ylabel("")
        r = sc[sc.season == tag].iloc[0]
        what = "flood zone (central) over the dry-season scene" if tag == "dry" else "water in the rainy-season scene"
        ax.set_title(f"Sentinel-2, {r.date}: {what}", fontsize=11, loc="left")
        ax.plot([bbox_m[0] + 400, bbox_m[0] + 1400], [bbox_m[1] + 400] * 2, color="white", lw=3)
        ax.text(bbox_m[0] + 900, bbox_m[1] + 520, "1 km", color="white", ha="center", fontsize=9)
    handles = [Patch(color="#ff2d55", alpha=0.7, label="Flood zone: fluvial layer (river / stream banks)"),
               Patch(color="#ffcc00", alpha=0.6, label="Flood zone: pluvial layer only (local run-off paths)"),
               Patch(color="#00e5ff", label="Open water / wet surface, rainy scene (MNDWI > 0)"),
               Line2D([], [], marker="P", ls="", markerfacecolor="white", markeredgecolor="black", ms=11,
                      label="Kutunku ward (a point inside it; outline not drawn)"),
               Line2D([], [], marker="o", ls="", markerfacecolor="#30d158", markeredgecolor="black", ms=9,
                      label="Reported flood event (within 2 km of the ward; position rounded to ~100 m)")]
    leg = fig.legend(handles=handles, loc="lower center", ncol=3, frameon=True, fontsize=9, bbox_to_anchor=(0.5, 0.0))
    leg.get_frame().set_facecolor("#f0f0f0")
    fig.suptitle("Kutunku ward, Gwagwalada: flood zone over recent satellite imagery", x=0.01, ha="left", fontsize=13)
    fig.text(0.01, 0.095, "Contains modified Copernicus Sentinel data 2026 (Sentinel-2 L2A via Microsoft Planetary Computer); cloud and shadow "
             "pixels (SCL) never shown as water. Zone: flood score v2 central, 30 m layers. Events: data/processed/flood_events.csv.",
             fontsize=8, color="#444")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.13, wspace=0.03)
    fig.savefig(FIG / "kutunku_check.jpg", dpi=130, pil_kwargs={"quality": 85})  # JPEG: imagery
    plt.close(fig)


if __name__ == "__main__":
    main()

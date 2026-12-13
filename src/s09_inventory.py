"""Step 4: data inventory and quick-look figures.

Reads every clipped layer in data/interim/ and the boundaries in data/processed/boundaries/, and writes:
  data/processed/inventory_rasters.csv   CRS, resolution, shape, nodata, FCT coverage, value range, FCT totals
  data/processed/inventory_vectors.csv   CRS, feature count, geometry types, FCT coverage
  figures/quicklook/*.png                one figure per layer (multi-panel for multi-epoch layers)
Quick-look figures are for checking data only; they are not analysis outputs.
"""
import re
import warnings
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, LogNorm  # noqa: E402
from rasterio.features import geometry_mask  # noqa: E402
from shapely.geometry import box  # noqa: E402

warnings.filterwarnings("ignore", message="All-NaN slice encountered")

from src.config import (CRS_METRIC, FCT_BOUNDARY, FCT_BUFFER, FCT_COUNCILS, FCT_WARDS, FIG_QL,  # noqa: E402
                        INTERIM, PROCESSED)

# Reference sequential ramp (single hue, light -> dark) and ink colours (see dataviz palette).
SEQ = LinearSegmentedColormap.from_list("seq_blue", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
SEQ.set_bad(alpha=0)
SEQ.set_under("#f4f4f4")
INK, INK2, GRID = "#191919", "#666666", "#c2c2c2"
SERIES = {"TM / ETM+ (no gaps)": "#257de0", "ETM+ SLC-off (striped)": "#f47230", "OLI / OLI-2": "#00b894"}

plt.rcParams.update({"font.size": 8, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.titlesize": 9, "axes.titlecolor": INK, "figure.dpi": 110})


def fct(crs=None):
    g = gpd.read_file(FCT_BOUNDARY)
    return g.to_crs(crs) if crs else g


# ----------------------------------------------------------------------------- raster inventory
def raster_record(path: Path) -> dict:
    with rasterio.open(path) as s:
        a = s.read(1, masked=True).astype("float64")
        f = fct(s.crs)
        inside = geometry_mask(f.geometry, out_shape=s.shape, transform=s.transform, invert=True)
        valid = ~np.ma.getmaskarray(a) & np.isfinite(a.filled(np.nan))
        fb = f.total_bounds
        rb = s.bounds
        bounds_cover = box(*rb).intersection(box(*fb)).area / box(*fb).area
        vals_in = a.filled(np.nan)[inside & valid]
        rec = {
            "layer": path.parent.name, "file": path.relative_to(INTERIM.parent.parent).as_posix(),
            "crs": s.crs.to_string(), "res_x": abs(s.res[0]), "res_y": abs(s.res[1]),
            "width": s.width, "height": s.height, "dtype": s.dtypes[0], "nodata": s.nodata,
            "fct_bbox_covered": round(bounds_cover, 4),
            "fct_cells": int(inside.sum()), "fct_valid_share": round(float(valid[inside].mean()), 4),
            "min_in_fct": float(np.nanmin(vals_in)) if vals_in.size else np.nan,
            "max_in_fct": float(np.nanmax(vals_in)) if vals_in.size else np.nan,
            "mean_in_fct": float(np.nanmean(vals_in)) if vals_in.size else np.nan,
            "sum_in_fct": float(np.nansum(vals_in)) if vals_in.size else np.nan,
            "nonzero_share_in_fct": float((vals_in > 0).mean()) if vals_in.size else np.nan,
            "file_mb": round(path.stat().st_size / 1e6, 2),
        }
        tags = s.tags()
    rec["epoch"] = tags.get("epoch") or (re.search(r"(19|20)\d\d", path.name) or [""])[0]
    return rec


def raster_inventory() -> pd.DataFrame:
    files = sorted(p for p in INTERIM.rglob("*.tif") if not p.name.startswith("_"))
    df = pd.DataFrame([raster_record(p) for p in files])
    df.to_csv(PROCESSED / "inventory_rasters.csv", index=False)
    return df


# ----------------------------------------------------------------------------- vector inventory
def vector_inventory() -> pd.DataFrame:
    files = [FCT_BOUNDARY, FCT_BUFFER, FCT_COUNCILS, FCT_WARDS] + sorted(INTERIM.rglob("*.gpkg"))
    f_m = fct(CRS_METRIC).geometry.iloc[0]
    recs = []
    for p in files:
        g = gpd.read_file(p)
        gm = g.to_crs(CRS_METRIC)
        in_fct = gm.intersects(f_m)
        rec = {"file": p.relative_to(PROCESSED.parent.parent).as_posix(), "crs": g.crs.to_string(),
               "features": len(g), "features_in_fct": int(in_fct.sum()),
               "geom_types": ",".join(sorted(g.geom_type.dropna().unique())),
               "empty_or_null_geoms": int((g.geometry.isna() | g.geometry.is_empty).sum()),
               "invalid_geoms": int((~g.geometry.is_valid).sum()),
               "fields": ",".join(c for c in g.columns if c != "geometry")[:300],
               "file_mb": round(p.stat().st_size / 1e6, 2)}
        if rec["geom_types"].endswith("Polygon") or "Polygon" in rec["geom_types"]:
            rec["area_km2_total"] = round(gm.area.sum() / 1e6, 1)
        if "LineString" in rec["geom_types"]:
            rec["length_km_in_fct"] = round(gm[in_fct].clip(f_m).length.sum() / 1e3, 1)
        recs.append(rec)
    df = pd.DataFrame(recs)
    df.to_csv(PROCESSED / "inventory_vectors.csv", index=False)
    return df


# ----------------------------------------------------------------------------- figures
def _show(ax, path, title, norm=None, vmin=None, vmax=None, zero_transparent=False):
    with rasterio.open(path) as s:
        a = s.read(1, masked=True).astype("float32")
        if zero_transparent:
            a = np.ma.masked_less_equal(a, 0)
        ext = (s.bounds.left, s.bounds.right, s.bounds.bottom, s.bounds.top)
        im = ax.imshow(a, extent=ext, cmap=SEQ, norm=norm, vmin=None if norm else vmin,
                       vmax=None if norm else vmax, interpolation="nearest")
        fct(s.crs).boundary.plot(ax=ax, color=INK, linewidth=0.7)
        gpd.read_file(FCT_COUNCILS).to_crs(s.crs).boundary.plot(ax=ax, color=INK2, linewidth=0.3)
    ax.set_title(title)
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_xlabel(""), ax.set_ylabel("")
    return im


def _panel(files_titles, out, suptitle, cbar_label, ncols=4, **kw):
    n = len(files_titles)
    nrows = int(np.ceil(n / ncols))
    w = 2.6 if n > 2 else 5.0  # larger panels when there are only one or two
    fig, axes = plt.subplots(nrows, ncols, figsize=(w * ncols, (w + 0.2) * nrows + 0.6), squeeze=False)
    im = None
    for ax, (p, t) in zip(axes.flat, files_titles):
        im = _show(ax, p, t, **kw)
    for ax in axes.flat[n:]:
        ax.axis("off")
    fig.suptitle(suptitle, color=INK, fontsize=10, x=0.01, ha="left")
    cb = fig.colorbar(im, ax=axes, shrink=0.6, pad=0.01)
    cb.set_label(cbar_label, color=INK2)
    cb.outline.set_edgecolor(GRID)
    fig.text(0.01, 0.005, "Quick-look for data checking only. Black line: FCT boundary (geoBoundaries/GRID3); grey: area councils.",
             color=INK2, fontsize=7)
    fig.savefig(FIG_QL / out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure", out)


def fig_boundaries():
    fig, ax = plt.subplots(figsize=(6, 6))
    gpd.read_file(FCT_BUFFER).boundary.plot(ax=ax, color=INK2, linewidth=0.8, linestyle="--")
    w = gpd.read_file(FCT_WARDS)
    w.boundary.plot(ax=ax, color=GRID, linewidth=0.4)
    c = gpd.read_file(FCT_COUNCILS)
    c.boundary.plot(ax=ax, color=INK2, linewidth=0.9)
    fct().boundary.plot(ax=ax, color=INK, linewidth=1.4)
    for _, r in c.iterrows():
        p = r.geometry.representative_point()
        ax.annotate(r["shapeName"].replace("Municipal Area Council", "AMAC"), (p.x, p.y), ha="center", color=INK, fontsize=8)
    ax.set_title(f"FCT boundary, 6 area councils, {len(w)} wards (GRID3 v4.0); dashed = 5 km buffer", loc="left")
    ax.tick_params(labelsize=7)
    fig.savefig(FIG_QL / "boundaries.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure boundaries.png")


def fig_vectors():
    specs = [("services/health_facilities_grid3_v4_fct.gpkg", "Health facilities (GRID3 v4.0)", "health_facilities.png"),
             ("services/schools_grid3_fct.gpkg", "Schools (GRID3 NGA Education Facilities)", "schools.png"),
             ("services/settlement_extents_grid3_v4_1_fct.gpkg", "Settlement extents (GRID3 v4.1)", "settlement_extents.png"),
             ("roads/osm_roads_fct.gpkg", "OSM roads (highway=*), HOT Raw Data API", "osm_roads.png")]
    for rel, title, out in specs:
        p = INTERIM / rel
        if not p.exists():
            print("missing", rel)
            continue
        g = gpd.read_file(p)
        fig, ax = plt.subplots(figsize=(6, 6))
        if g.geom_type.iloc[0].endswith("Point"):
            g.plot(ax=ax, color="#257de0", markersize=6, edgecolor="white", linewidth=0.3)
        elif "LineString" in g.geom_type.iloc[0]:
            g.plot(ax=ax, color="#257de0", linewidth=0.25)
        else:
            g.plot(ax=ax, color="#257de0", edgecolor="none")
        gpd.read_file(FCT_BUFFER).boundary.plot(ax=ax, color=INK2, linewidth=0.6, linestyle="--")
        gpd.read_file(FCT_COUNCILS).boundary.plot(ax=ax, color=INK2, linewidth=0.4)
        fct().boundary.plot(ax=ax, color=INK, linewidth=1.2)
        ax.set_title(f"{title}: n = {len(g):,}", loc="left")
        ax.tick_params(labelsize=7)
        fig.savefig(FIG_QL / out, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        print("figure", out)


def fig_landsat():
    tab = pd.read_csv(PROCESSED / "landsat_dry_season_counts.csv", index_col="season")
    cols = {name: f"clear_{name}" for name in SERIES}
    fig, ax = plt.subplots(figsize=(11, 3.4))
    x = np.arange(len(tab))
    bottom = np.zeros(len(tab))
    for name, col in SERIES.items():
        v = tab[cols[name]].values if cols[name] in tab else np.zeros(len(tab))
        ax.bar(x, v, bottom=bottom, color=col, width=0.7, label=name, edgecolor="white", linewidth=1)
        bottom += v
    for xi in x[bottom == 0]:
        ax.text(xi, 0.2, "0", ha="center", va="bottom", color=INK2, fontsize=6)
    ax.set_xticks(x, tab.index, rotation=90, fontsize=7)
    ax.set_ylabel("clear scenes (cloud ≤ 10 %)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.grid(True, color="#e7e7e7", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", fontsize=7)
    ax.set_title("Landsat C2 L2 clear dry-season (Nov–Mar) scenes covering ≥ 50 % of the FCT, every season 1984/85–2026/27",
                 loc="left")
    fig.text(0.01, -0.06, "Source: Planetary Computer STAC landsat-c2-l2 (metadata only); "
             "data/processed/landsat_dry_season_counts.csv. 2026/27 is partial (to 13 Dec 2026).", color=INK2, fontsize=7)
    fig.savefig(FIG_QL / "landsat_scene_availability.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure landsat_scene_availability.png")


def figures():
    FIG_QL.mkdir(parents=True, exist_ok=True)
    fig_boundaries()
    g = INTERIM / "ghsl"
    built = sorted(g.glob("ghs_built_s_E*_fct.tif"))
    if built:
        _panel([(p, re.search(r"E(\d{4})", p.name)[1]) for p in built], "ghsl_built_s_epochs.png",
               "GHS-BUILT-S R2023A: built-up surface per 100 m cell, 1975–2030 (2025, 2030 are projections)",
               "built-up surface (m² per cell)", vmin=1, vmax=10000)
    pop = sorted(g.glob("ghs_pop_E*_fct.tif"))
    if pop:
        _panel([(p, re.search(r"E(\d{4})", p.name)[1]) for p in pop], "ghsl_pop_epochs.png",
               "GHS-POP R2023A: residents per 100 m cell, 1975–2030 (log scale; 2025, 2030 are projections)",
               "people per cell", norm=LogNorm(1, 1000), zero_transparent=True)
    wp = sorted((INTERIM / "worldpop").glob("*.tif"))
    if wp:
        _panel([(p, re.search(r"pop_(\d{4})", p.name)[1]) for p in wp], "worldpop_2020_2025.png",
               "WorldPop Global2 R2025A constrained: people per 100 m cell (log scale)", "people per cell",
               ncols=2, norm=LogNorm(1, 1000), zero_transparent=True)
    dem = INTERIM / "dem" / "cop_dem_glo30_fct.tif"
    if dem.exists():
        _panel([(dem, "Copernicus DEM GLO-30")], "dem_copernicus_glo30.png",
               "Copernicus DEM GLO-30 (1 arc-second ≈ 30 m), FCT + 5 km", "elevation (m, EGM2008)", ncols=1)
    aq = INTERIM / "aqueduct"
    if any(aq.glob("*.tif")):
        _fig_aqueduct(aq)
    fig_vectors()
    if (PROCESSED / "landsat_dry_season_counts.csv").exists():
        fig_landsat()


def _fig_aqueduct(aq: Path):
    """Rows: baseline, 2050 RCP4.5, 2050 RCP8.5 (median of 5 GCMs, quick-look only); columns: RP10/25/100."""
    rps = ["00010", "00025", "00100"]
    rows = [("historical", "Baseline (WATCH, 1980)"), ("rcp4p5", "2050 RCP4.5, median of 5 GCMs"),
            ("rcp8p5", "2050 RCP8.5, median of 5 GCMs")]
    fig, axes = plt.subplots(3, 3, figsize=(8.4, 9))
    im = None
    for i, (scen, label) in enumerate(rows):
        for j, rp in enumerate(rps):
            fs = sorted(aq.glob(f"inunriver_{scen}_*rp{rp}_fct.tif"))
            ax = axes[i, j]
            if not fs:
                ax.axis("off")
                continue
            arrs = []
            for p in fs:
                with rasterio.open(p) as s:
                    arrs.append(s.read(1, masked=True).filled(np.nan))
                    ext = (s.bounds.left, s.bounds.right, s.bounds.bottom, s.bounds.top)
                    crs = s.crs
            a = np.nanmedian(np.stack(arrs), axis=0) if len(arrs) > 1 else arrs[0]
            a = np.ma.masked_invalid(np.where(a > 0, a, np.nan))
            im = ax.imshow(a, extent=ext, cmap=SEQ, vmin=0, vmax=3, interpolation="nearest")
            fct(crs).boundary.plot(ax=ax, color=INK, linewidth=0.7)
            gpd.read_file(FCT_COUNCILS).to_crs(crs).boundary.plot(ax=ax, color=INK2, linewidth=0.3)
            ax.set_xticks([]), ax.set_yticks([])
            ax.set_xlabel(""), ax.set_ylabel("")
            ax.set_title(f"{label}\nRP{int(rp)}", fontsize=8)
    cb = fig.colorbar(im, ax=axes, shrink=0.5, pad=0.01, extend="max")
    cb.set_label("riverine inundation depth (m); blank = 0", color=INK2)
    fig.suptitle("WRI Aqueduct Floods v2, riverine, ~1 km (30″)", x=0.01, ha="left", color=INK, fontsize=10)
    fig.text(0.01, 0.005, "Quick-look only: GCM medians computed for display, not an analysis output.", color=INK2, fontsize=7)
    fig.savefig(FIG_QL / "aqueduct_riverine.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure aqueduct_riverine.png")


if __name__ == "__main__":
    import sys
    steps = sys.argv[1:] or ["raster", "vector", "figures"]
    if "raster" in steps:
        r = raster_inventory()
        print(r[["layer", "file", "crs", "res_x", "fct_bbox_covered", "fct_valid_share", "sum_in_fct"]].to_string())
    if "vector" in steps:
        v = vector_inventory()
        print(v[["file", "crs", "features", "features_in_fct", "geom_types", "invalid_geoms"]].to_string())
    if "figures" in steps:
        figures()

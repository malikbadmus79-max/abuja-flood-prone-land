"""Phase 1G: hazard statistics by area council and Phase 1 figures.

Statistics (data/processed/phase1_hazard_shares.csv): for the FCT and each area council,
  - share of land in HAND flood-prone zones (low/central/high), computed on the 30 m grid;
  - share in the Aqueduct RP100 overlay (baseline, 2050 RCP4.5, 2050 RCP8.5 medians), 100 m grid;
  - share in heat hotspots (top 10/20/30 %), 100 m grid;
  - share in combined flood+heat hotspots (central variant): flood score >= 0.5 AND top-20 % heat.
Areas are cell counts x cell area (cells assigned to a council by cell centre).
Figures (figures/phase1/): each with area-council boundaries, a north arrow and a scale bar.
"""
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from src.config import FCT_BOUNDARY, FCT_BUFFER, FCT_COUNCILS, INTERIM, PROCESSED, ROOT  # noqa: E402
from src.grid import G30, G100, council_raster, fct_mask, read  # noqa: E402
from src.s11_flood_hand import CHOSEN_KM2, GSW_PERMANENT  # noqa: E402

FL, HT = INTERIM / "flood", INTERIM / "heat"
FIG = ROOT / "figures" / "phase1"
INK, INK2, GRID_C, LAND = "#191919", "#666666", "#c2c2c2", "#f4f4f4"
DIVERGING = LinearSegmentedColormap.from_list("div", ["#0e3d7e", "#338ced", "#efefef", "#ec4647", "#8f1d1f"])
CAT = {"flood only": "#257de0", "heat only": "#f2a600", "flood + heat": "#ec4647"}  # validated (dataviz)
FLOOD_ORD = ["#b6d5f8", "#519ced", "#0f4a96"]  # high, central, low (nested: darker = stricter)
plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.titlecolor": INK, "axes.edgecolor": GRID_C,
                     "figure.dpi": 120})


# ----------------------------------------------------------------------------------------------- statistics
def shares():
    rows = []
    c30, ids = council_raster(G30)
    c100, _ = council_raster(G100)
    f30, f100 = fct_mask(G30), fct_mask(G100)
    zones = {v: read(FL / f"flood_zone_{v}_g30.tif") == 1 for v in ("low", "central", "high")}
    aq = {t: np.nan_to_num(read(FL / f"aqueduct_rp100_{t}_g100.tif")) == 1 for t in ("baseline", "2050rcp45", "2050rcp85")}
    hot = {p: read(HT / f"heat_hotspot_top{p}.tif") == 1 for p in (10, 20, 30)}
    both = (read(FL / "flood_score_central_g100.tif") >= 0.5) & hot[20]
    units = [("FCT", f30, f100)] + [(ids[i], c30 == i, c100 == i) for i in sorted(ids)]
    for name, m30, m100 in units:
        r = {"unit": name.replace("Municipal Area Council", "AMAC"), "area_km2": round(m30.sum() * G30.res ** 2 / 1e6, 1)}
        for v, z in zones.items():
            r[f"flood_hand_{v}_share"] = round(float(z[m30].mean()), 4)
        for t, a in aq.items():
            r[f"aqueduct_rp100_{t}_share"] = round(float(a[m100].mean()), 4)
        for p, h in hot.items():
            r[f"heat_hotspot_top{p}_share"] = round(float(h[m100].mean()), 4)
        r["flood_central_and_heat_top20_share"] = round(float(both[m100].mean()), 4)
        rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "phase1_hazard_shares.csv", index=False)
    return df


# ----------------------------------------------------------------------------------------------- map helpers
def extent(grid):
    b = grid.bounds
    return (b[0], b[2], b[1], b[3])


def label_point(geom, tol=100.0):
    """Label anchor: the point deepest inside the (largest part of the) polygon (pole of inaccessibility). Unlike a
    representative point it sits in the council's main block, so a thin arm (Abaji's northern strip) does not pull the
    label away from where the council mostly is."""
    from shapely.ops import polylabel
    g = max(geom.geoms, key=lambda q: q.area) if geom.geom_type == "MultiPolygon" else geom
    return polylabel(g, tol)


def decorate(ax, grid, title):
    gpd.read_file(FCT_COUNCILS).to_crs(grid.crs).boundary.plot(ax=ax, color=INK2, linewidth=0.5)
    gpd.read_file(FCT_BOUNDARY).to_crs(grid.crs).boundary.plot(ax=ax, color=INK, linewidth=1.0)
    c = gpd.read_file(FCT_COUNCILS).to_crs(grid.crs)
    for _, r in c.iterrows():
        p = label_point(r.geometry)
        ax.annotate(r["shapeName"].replace("Municipal Area Council", "AMAC"), (p.x, p.y), ha="center", fontsize=6.5,
                    color=INK, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.7))
    b = grid.bounds
    ax.set_xlim(b[0], b[2]), ax.set_ylim(b[1], b[3])
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_title(title, loc="left")
    # scale bar: 20 km, bottom-left
    x0, y0 = b[0] + 6000, b[1] + 6000
    ax.plot([x0, x0 + 20000], [y0, y0], color=INK, linewidth=2.5, solid_capstyle="butt")
    ax.plot([x0, x0 + 10000], [y0, y0], color="white", linewidth=1.2, solid_capstyle="butt")
    ax.text(x0 + 10000, y0 + 1800, "20 km", ha="center", fontsize=7, color=INK)
    # north arrow (grid north = true north within ~1 degree for UTM 32N here)
    ax.annotate("N", xy=(b[2] - 6000, b[3] - 5000), xytext=(b[2] - 6000, b[3] - 14000), ha="center", fontsize=9,
                color=INK, arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.2))


def buffer_mask(grid):
    """True inside the FCT + 5 km study buffer (cell centres)."""
    from rasterio.features import geometry_mask
    b = gpd.read_file(FCT_BUFFER).to_crs(grid.crs)
    return geometry_mask(b.geometry, out_shape=grid.shape, transform=grid.transform, invert=True)


def heat_display_mask():
    """Cells inside the buffer with at least one valid Landsat season. Hides the nearest-neighbour fill outside the
    scene footprint, which is not used in any statistic (statistics are FCT-only)."""
    seasons = sorted(HT.glob("relheat_season_*.tif"))
    valid = np.zeros(G100.shape, bool)
    for f in seasons:
        valid |= np.isfinite(read(f))
    return valid & buffer_mask(G100)


def maxpool(a, k):
    """Block maximum (k x k) so thin 30 m lines stay visible on a page-sized map."""
    h, w = (a.shape[0] // k) * k, (a.shape[1] // k) * k
    return a[:h, :w].reshape(h // k, k, w // k, k).max(axis=(1, 3))


def source_note(fig, text):
    fig.text(0.01, 0.005, text + "  EPSG:32632.", color=INK2, fontsize=6.5)


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure", name)


# ----------------------------------------------------------------------------------------------- figures
def fig_flood_zones():
    cls = np.zeros(G30.shape, "float32")
    for i, v in enumerate(("high", "central", "low"), start=1):
        cls[read(FL / f"flood_zone_{v}_g30.tif") == 1] = i
    occ = read(FL / "gsw_occurrence_g30.tif")
    cls[occ >= GSW_PERMANENT] = 4
    cls[cls == 0] = np.nan
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    ax.set_facecolor(LAND)
    cmap = ListedColormap(FLOOD_ORD + ["#5a5a5a"])
    ax.imshow(cls, extent=extent(G30), cmap=cmap, norm=BoundaryNorm([0.5, 1.5, 2.5, 3.5, 4.5], 4), interpolation="nearest")
    decorate(ax, G30, "Flood-prone zones from HAND (30 m), three nested variants")
    ax.legend(handles=[Patch(color=FLOOD_ORD[2], label="Low variant: HAND ≤ 2 m"),
                       Patch(color=FLOOD_ORD[1], label="Central: 2–5 m (zone = HAND ≤ 5 m)"),
                       Patch(color=FLOOD_ORD[0], label="High: 5–10 m (zone = HAND ≤ 10 m)"),
                       Patch(color="#5a5a5a", label="Permanent water (JRC GSW ≥ 75 %), excluded")],
              loc="lower right", fontsize=7, frameon=True, framealpha=0.9)
    source_note(fig, f"HAND from Copernicus DEM GLO-30 (pysheds), streams ≥ {CHOSEN_KM2} km² upstream; water: JRC GSW v1.3 (1984–2020).")
    save(fig, "flood_zones_hand_variants.png")


def fig_aqueduct():
    central = read(FL / "flood_zone_central_g30.tif") == 1
    fig, axes = plt.subplots(1, 3, figsize=(15, 5.6))
    for ax, (t, label) in zip(axes, [("baseline", "baseline (1980)"), ("2050rcp45", "2050 RCP4.5 median"),
                                     ("2050rcp85", "2050 RCP8.5 median")]):
        ax.set_facecolor(LAND)
        ax.imshow(np.where(central, 1, np.nan), extent=extent(G30), cmap=ListedColormap(["#cce3fd"]), interpolation="nearest")
        a = read(FL / f"aqueduct_rp100_{t}_g100.tif")
        ax.imshow(np.where(a == 1, 1, np.nan), extent=extent(G100), cmap=ListedColormap(["#0f4a96"]), interpolation="nearest")
        decorate(ax, G100, f"Aqueduct RP100, {label}")
    axes[0].legend(handles=[Patch(color="#0f4a96", label="Aqueduct RP100 depth > 0 (≈1 km cells)"),
                            Patch(color="#cce3fd", label="HAND central zone, for reference")],
                   loc="lower right", fontsize=7, framealpha=0.9)
    source_note(fig, "WRI Aqueduct Floods v2 (CC BY 4.0); river-flood overlay only; 2050 = median of 5 GCMs. HAND zone underneath for context.")
    save(fig, "flood_aqueduct_overlay.png")


def fig_heat_mean():
    m = read(HT / "relheat_mean.tif")
    m[~heat_display_mask()] = np.nan
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    lim = float(np.nanpercentile(np.abs(m[fct_mask(G100)]), 98))
    im = ax.imshow(m, extent=extent(G100), cmap=DIVERGING, norm=TwoSlopeNorm(0, -lim, lim), interpolation="nearest")
    decorate(ax, G100, "Mean relative SURFACE heat, dry seasons 2013/14–2025/26")
    cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.01, extend="both")
    cb.set_label("°C above (+) / below (−) the FCT median land surface temperature", color=INK2)
    source_note(fig, "Landsat 8/9 C2 L2 ST_B10 (USGS), 2 scenes per season; surface temperature, not air temperature.")
    save(fig, "heat_mean_relative.png")


def fig_heat_trend():
    s = read(HT / "relheat_trend_slope.tif")
    sig = read(HT / "relheat_trend_sig.tif")
    shown = heat_display_mask()
    s[~shown] = np.nan
    sig = np.where(shown, sig, 0)
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.4))
    lim = float(np.nanpercentile(np.abs(s[fct_mask(G100)]), 98))
    im = axes[0].imshow(s, extent=extent(G100), cmap=DIVERGING, norm=TwoSlopeNorm(0, -lim, lim), interpolation="nearest")
    decorate(axes[0], G100, "Trend in relative surface heat, 2014–2026 (Theil–Sen): regional pattern")
    cb = fig.colorbar(im, ax=axes[0], shrink=0.6, pad=0.01, extend="both")
    cb.set_label("°C per year (relative to the FCT median)", color=INK2)
    axes[1].set_facecolor(LAND)
    axes[1].imshow(np.where(sig == 0, np.nan, sig), extent=extent(G100),
                   cmap=ListedColormap(["#338ced", "#ec4647"]), norm=BoundaryNorm([-1.5, 0, 1.5], 2), interpolation="nearest")
    decorate(axes[1], G100, "p < 0.05 per cell; none significant after FDR")
    axes[1].legend(handles=[Patch(color="#ec4647", label="relative warming"), Patch(color="#338ced", label="relative cooling")],
                   loc="lower right", fontsize=7, framealpha=0.9)
    fig.suptitle("Regional pattern, not significant after FDR (Benjamini–Hochberg, q = 0.05)", x=0.01, ha="left",
                 fontsize=10, color=INK)
    source_note(fig, "Relative trend: change of a cell's surface heat versus the FCT median, not absolute warming. "
                     "Per-cell p-values uncorrected; no cell passes FDR. See 01_hazards.md §3.3.")
    save(fig, "heat_trend.png")


def fig_combined():
    flood = read(FL / "flood_score_central_g100.tif") >= 0.5
    heat = (read(HT / "heat_hotspot_top20.tif") == 1) & heat_display_mask()
    cls = np.full(G100.shape, np.nan, "float32")
    cls[flood & ~heat], cls[heat & ~flood], cls[flood & heat] = 1, 2, 3
    cls[~buffer_mask(G100)] = np.nan
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    ax.set_facecolor(LAND)
    ax.imshow(cls, extent=extent(G100), cmap=ListedColormap(list(CAT.values())), norm=BoundaryNorm([0.5, 1.5, 2.5, 3.5], 3),
              interpolation="nearest")
    decorate(ax, G100, "Flood-prone (central) and surface-heat hotspot (top 20 %) cells")
    ax.legend(handles=[Patch(color=c, label=k) for k, c in CAT.items()], loc="lower right", fontsize=7, framealpha=0.9,
              title="100 m cells", title_fontsize=7)
    source_note(fig, "Flood: HAND ≤ 5 m share ≥ 0.5 of the cell, or Aqueduct RP100 baseline wet. Heat: top 20 % mean relative LST.")
    save(fig, "flood_heat_hotspots_central.png")


def fig_streams():
    import ast
    w = gpd.read_file(INTERIM / "water" / "osm_waterways_fct.gpkg").to_crs(G30.crs)
    w["ww"] = w["tags"].map(lambda t: ast.literal_eval(t).get("waterway"))
    bm = buffer_mask(G30)
    fig, axes = plt.subplots(1, 3, figsize=(15, 5.6))
    for ax, km2 in zip(axes, (1, 5, 25)):
        s = (read(FL / f"streams_{km2}km2.tif") == 1) & bm
        s = maxpool(s, 5)  # 150 m blocks
        ax.set_facecolor("white")
        b = G30.bounds
        ax.imshow(np.where(s, 1, np.nan), extent=(b[0], b[0] + s.shape[1] * 150, b[3] - s.shape[0] * 150, b[3]),
                  cmap=ListedColormap(["#257de0"]), interpolation="nearest")
        w[w.ww.isin(["river", "stream", "canal", "drain", "ditch"])].plot(ax=ax, color="#ec4647", linewidth=0.35)
        decorate(ax, G30, f"Streams ≥ {km2} km² upstream")
    axes[0].legend(handles=[Patch(color="#257de0", label="derived from DEM (shown at 150 m)"),
                            Patch(color="#ec4647", label="OSM waterways")], loc="lower right", fontsize=7, framealpha=0.9)
    source_note(fig, "Stream threshold test; recall/precision in data/processed/stream_threshold_test.csv.")
    save(fig, "flood_stream_threshold_test.png")


if __name__ == "__main__":
    df = shares()
    pd.set_option("display.width", 250)
    print(df.to_string(index=False))
    fig_streams()
    fig_flood_zones()
    fig_aqueduct()
    fig_heat_mean()
    fig_heat_trend()
    fig_combined()

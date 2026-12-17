"""Phase 5 figures (figures/phase5/). Clean: legends only, no labels on lines or points. Captions name flood v2 as
"flood-prone terrain (screening layer)". Colours: the validated categorical pair #257de0 / #f2a600 (Phase 3), the
single-hue blue ramp for counts, neutral greys for context.
1. satellite_flood_over_v2.png: GFM flooded pixels on the best-observed day over flood-prone terrain.
2. exposure_split_by_council.png: growth part and shift part of the change in people on flood-prone terrain.
3. planned_vs_satellite_towns.png: growth ratio, people on flood-prone terrain, people in heat hotspots.
4. ward_high_columns_map.png: number of panel columns on which each ward is "high".
"""
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from src.config import FCT_BOUNDARY, FCT_COUNCILS, INTERIM, PROCESSED, ROOT  # noqa: E402
from src.grid import G30, read  # noqa: E402
from src.s28_exposure import ward_raster  # noqa: E402
from src.s29_phase3_figures import BLUE, GRID_C, INK, INK2, ORANGE, SEQ  # noqa: E402

FIG = ROOT / "figures" / "phase5"
SAT = PROCESSED / "satellite"
SCREEN = "flood-prone terrain (screening layer)"
ZONE_C, NOTOBS_C = "#cfe2f9", "#e6e6e6"
plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.titlecolor": INK, "axes.edgecolor": GRID_C,
                     "figure.dpi": 120})


def note(fig, text, y=0.0):
    fig.text(0.01, y, text, color=INK2, fontsize=6.5, wrap=True, va="top")


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure", name)


def frame(ax, x0, y0, x1, y1, bar_km):
    ax.set_xlim(x0, x1), ax.set_ylim(y0, y1)
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_xlabel(""), ax.set_ylabel("")
    for s in ax.spines.values():
        s.set_visible(False)
    w = x1 - x0
    sx, sy = x0 + 0.04 * w, y0 + 0.04 * (y1 - y0)
    ax.plot([sx, sx + bar_km * 1000], [sy, sy], color=INK, linewidth=2.5, solid_capstyle="butt")
    ax.plot([sx, sx + bar_km * 500], [sy, sy], color="white", linewidth=1.2, solid_capstyle="butt")
    ax.text(sx + bar_km * 500, sy + 0.015 * (y1 - y0), f"{bar_km} km", ha="center", fontsize=7, color=INK)
    ax.annotate("N", xy=(x1 - 0.04 * w, y1 - 0.03 * w), xytext=(x1 - 0.04 * w, y1 - 0.11 * w), ha="center",
                fontsize=9, color=INK, arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.2))


# ---------------------------------------------------------------- 1. satellite flood extent
def best_window(fl, size_cells=900):
    """Window (row0, col0) of `size_cells` with the most flooded cells (coarse 30-cell search)."""
    k = 30
    h, w = fl.shape
    c = fl[: h // k * k, : w // k * k].reshape(h // k, k, w // k, k).sum((1, 3))
    n = size_cells // k
    from scipy.ndimage import uniform_filter
    s = uniform_filter(c.astype(float), size=n, mode="constant")
    i, j = np.unravel_index(np.argmax(s), s.shape)
    r0 = int(np.clip((i - n // 2) * k, 0, h - size_cells))
    c0 = int(np.clip((j - n // 2) * k, 0, w - size_cells))
    return r0, c0


def fig_satellite():
    from src.s42_gfm import ATTRIBUTION as GFM_ATTRIBUTION, load_day
    from src.s45_satellite_check import water_rules
    bd = pd.read_csv(SAT / "satellite_best_day.csv").iloc[0]
    obs, fl = load_day(bd.date)
    perm = water_rules()["GSW > 50 % removed"]
    zone = np.nan_to_num(read(INTERIM / "flood" / "zone_flood_v2_central_g30.tif"), nan=0) > 0
    fl = fl & obs & ~perm
    r0, c0 = best_window(fl)
    n = 900
    sl = (slice(r0, r0 + n), slice(c0, c0 + n))
    x0, y1 = G30.xmin + c0 * G30.res, G30.ymax - r0 * G30.res
    x1, y0 = x0 + n * G30.res, y1 - n * G30.res
    img = np.ones((n, n, 3))
    rgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    img[~obs[sl]] = rgb(NOTOBS_C)
    img[zone[sl]] = rgb(ZONE_C)
    img[perm[sl]] = rgb("#8fb8e8")
    fig, ax = plt.subplots(figsize=(6.4, 6.6))
    ax.imshow(img, extent=(x0, x1, y0, y1), interpolation="nearest")
    yy, xx = np.nonzero(fl[sl])
    ax.scatter(x0 + (xx + 0.5) * G30.res, y1 - (yy + 0.5) * G30.res, s=1.2, color=ORANGE, marker="s", linewidths=0)
    gpd.read_file(FCT_COUNCILS).to_crs(G30.crs).boundary.plot(ax=ax, color=INK2, linewidth=0.6)
    gpd.read_file(FCT_BOUNDARY).to_crs(G30.crs).boundary.plot(ax=ax, color=INK, linewidth=1.0)
    frame(ax, x0, y0, x1, y1, 5)
    ax.set_title(f"Radar-observed flooding on {bd.date} over {SCREEN}", loc="left")
    leg = [Patch(facecolor=ZONE_C, label=SCREEN + ", central"), Patch(facecolor=ORANGE, label="flooded (GFM, Sentinel-1)"),
           Patch(facecolor="#8fb8e8", label="permanent water (JRC GSW > 50 %)"),
           Patch(facecolor=NOTOBS_C, label="not observable (GFM exclusion mask or outside swath)"),
           Line2D([], [], color=INK2, lw=0.6, label="area council boundary")]
    ax.legend(handles=leg, loc="upper left", bbox_to_anchor=(0, -0.01), frameon=False, fontsize=7, ncol=2)
    v = pd.read_csv(SAT / "satellite_verdict.csv")
    m = v[v.layer.str.startswith("flood v2")].iloc[0]
    note(fig, f"Best-observed day in Gwagwalada, Kwali, Abaji and Kuje: {bd.primary_flooded_km2:.2f} km² flooded. "
              f"Pooled over five rainy seasons (2020, 2022, 2024-26) the enrichment of flooding in {SCREEN} is "
              f"{m.enrichment:.2f} (2 km block bootstrap {m.boot_lo:.2f}-{m.boot_hi:.2f}); pre-registered verdict: {m.verdict.split()[0]}; "
              f"post-hoc terrain control: not separable from terrain. Radar "
              f"misses floods in built-up areas, under trees and short flash floods. {GFM_ATTRIBUTION}; "
              f"flood layer from FABDEM (CC BY-NC-SA 4.0).", y=-0.06)
    save(fig, "satellite_flood_over_v2.png")


# ---------------------------------------------------------------- 2. exposure split
def fig_split():
    s = pd.read_csv(PROCESSED / "exposure_split.csv")
    s = s[(s["product"].str.startswith("GHS")) & (s.start == 1985)]
    units = ["FCT", "AMAC", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Abaji"]
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    y = np.arange(len(units))[::-1]
    h = 0.36
    for k, (part, col, off) in enumerate((("growth_part", BLUE, h / 2), ("shift_part", ORANGE, -h / 2))):
        c = s[s.flood_variant == "central"].set_index("unit").reindex(units)[part] / 1000
        lo = s[s.flood_variant == "low"].set_index("unit").reindex(units)[part] / 1000
        hi = s[s.flood_variant == "high"].set_index("unit").reindex(units)[part] / 1000
        ax.barh(y + off, c, height=h, color=col, edgecolor="white", linewidth=1)
        a, b = np.minimum(lo, hi), np.maximum(lo, hi)
        ax.hlines(y + off, a, b, color=INK, linewidth=1)
    ax.axvline(0, color=INK, linewidth=0.8)
    ax.set_yticks(y, units)
    ax.set_xlabel("people (thousands), change c.1986–2025")
    ax.grid(axis="x", color=GRID_C, linewidth=0.5)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.set_title(f"Why more people live on {SCREEN}: growth vs where people settled", loc="left")
    ax.legend(handles=[Patch(facecolor=BLUE, label="growth part (more people, same share)"),
                       Patch(facecolor=ORANGE, label="shift part (change in where people live)"),
                       Line2D([], [], color=INK, lw=1, label="range over low / high variants")],
              loc="lower right", frameon=False, fontsize=7)
    note(fig, f"GHS-POP R2023A, c.1986 (GHSL epoch 1985) to 2025 (2025 is a projection); central variant of {SCREEN}. The two parts add up "
              f"exactly to the change (symmetric split). WorldPop has 2020 and 2025 only: see docs/archive/05_panel.md.", y=-0.04)
    save(fig, "exposure_split_by_council.png")


# ---------------------------------------------------------------- 3. planned vs satellite towns
def rng(s):
    a, b = str(s).replace(",", "").split("–")
    return float(a), float(b)


def fig_towns():
    t = pd.read_csv(PROCESSED / "towns_comparison.csv")
    names = t.unit.tolist()
    y = np.arange(len(names))[::-1]
    fig, axes = plt.subplots(1, 3, figsize=(9.2, 3.6), sharey=True)
    ax = axes[0]
    lo_hi = np.array([rng(s) for s in t.developable_boot2km])
    ax.hlines(y, lo_hi[:, 0], lo_hi[:, 1], color=BLUE, linewidth=1.6)
    ax.scatter(t.growth_ratio_developable, y, color=BLUE, s=28, zorder=3, edgecolor="white", linewidth=1)
    ax.axvline(1, color=INK2, linewidth=0.8, linestyle="--")
    ax.set_title("Growth ratio, developable land\nc.1986–2025", loc="left")
    ax.set_xlabel("ratio (1 = in proportion)")
    ax = axes[1]
    for tag, col, off in (("ghs", BLUE, 0.12), ("wp", ORANGE, -0.12)):
        r = np.array([rng(s) for s in t[f"share_on_flood_terrain_{tag}_range"]])
        ax.hlines(y + off, 100 * r[:, 0], 100 * r[:, 1], color=col, linewidth=1.2)
        ax.scatter(100 * t[f"share_on_flood_terrain_{tag}"], y + off, color=col, s=24, zorder=3, edgecolor="white", linewidth=1)
    ax.set_title(f"People on {SCREEN.split(' (')[0]}\n2025, share (%)", loc="left")
    ax.set_xlabel("% of people")
    ax = axes[2]
    for col, face, off in (("people_in_hotspot_share_ghs", BLUE, 0.12), ("people_in_hotspot_elevadj_share_ghs", "white", -0.12)):
        ax.scatter(100 * t[col], y + off, s=26, zorder=3, facecolor=face, edgecolor=BLUE, linewidth=1.3)
    ax.set_title("People in heat hotspots\n2025, share (%)", loc="left")
    ax.set_xlabel("% of people (GHS-POP)")
    for a in axes:
        a.grid(axis="x", color=GRID_C, linewidth=0.5)
        a.set_axisbelow(True)
        for sp in ("top", "right"):
            a.spines[sp].set_visible(False)
    axes[0].set_yticks(y, names)
    leg_kw = dict(loc="upper left", bbox_to_anchor=(0, -0.2), frameon=False, fontsize=7)
    axes[0].legend(handles=[Line2D([], [], color=BLUE, marker="o", lw=1.6, label="central (10 %, central variant)"),
                            Line2D([], [], color=BLUE, lw=1.6, label="2 km block bootstrap, 95 %")], **leg_kw)
    axes[1].legend(handles=[Line2D([], [], color=BLUE, marker="o", lw=1.2, label="GHS-POP: central, low–high"),
                            Line2D([], [], color=ORANGE, marker="o", lw=1.2, label="WorldPop: central, low–high")], **leg_kw)
    axes[2].legend(handles=[Line2D([], [], color=BLUE, marker="o", lw=0, label="original hotspots"),
                            Line2D([], [], color=BLUE, marker="o", markerfacecolor="white", lw=0,
                                   label="elevation-adjusted (sensitivity check)")], **leg_kw)
    note(fig, f"Federal Capital City = FCC-A of Phase 2 (wards City Center 1, Garki 1, Wuse, Gwarinpa). {SCREEN.capitalize()}: "
              f"flood v2 (FABDEM, CC BY-NC-SA 4.0). Heat hotspots = top 20 % of the FCT's settled cells by relative "
              f"heat. GHSL 2025 built-up and population are projections.", y=-0.2)
    save(fig, "planned_vs_satellite_towns.png")


# ---------------------------------------------------------------- 4. ward map
def fig_wards():
    p = pd.read_csv(PROCESSED / "ward_panel.csv")
    _, w = ward_raster(fill=False)
    w = w.merge(p[["ward_id", "summary_high_columns"]], on="ward_id")
    fct = gpd.read_file(FCT_BOUNDARY).to_crs(w.crs)
    w = gpd.clip(w, fct)
    # Phase 5b licence fix: one point per ward, no GRID3 ward polygons (share-alike geometry not combined with
    # FABDEM-derived columns). INTERNAL ONLY: a count of "high" columns acts like a composite index.
    w = w.assign(geometry=w.representative_point())
    kmax = int(max(6, p.summary_high_columns.max()))
    classes = list(range(0, kmax + 1))
    cols = (["#f4f4f4"] + SEQ[1:] + ["#08254d"])[: kmax + 1]  # 0 neutral; 1.. single-hue blue, light -> dark
    assert len(cols) == kmax + 1, "more classes than ramp steps"
    cmap = ListedColormap(cols[: kmax + 1])
    fig, ax = plt.subplots(figsize=(6.4, 6.8))
    w.plot(ax=ax, column="summary_high_columns", cmap=cmap, vmin=-0.5, vmax=kmax + 0.5, edgecolor=INK, linewidth=0.5,
           markersize=55, zorder=5)
    gpd.read_file(FCT_COUNCILS).to_crs(w.crs).boundary.plot(ax=ax, color=INK2, linewidth=0.8)
    fct.boundary.plot(ax=ax, color=INK, linewidth=1.0)
    x0, y0, x1, y1 = fct.total_bounds
    pad = 4000
    frame(ax, x0 - pad, y0 - pad, x1 + pad, y1 + pad, 20)
    counts = p.summary_high_columns.value_counts()
    leg = [Line2D([], [], marker="o", ls="", markerfacecolor=cols[k], markeredgecolor=INK, markersize=7,
                  label=f"{k} ({int(counts.get(k, 0))} wards)") for k in classes]
    leg.append(Line2D([], [], color=INK2, lw=0.8, label="area council boundary"))
    ax.legend(handles=leg, title="columns classed 'high' (of 10)", loc="upper left", bbox_to_anchor=(1.0, 1.0),
              frameon=False, fontsize=7, title_fontsize=7)
    ax.set_title("INTERNAL ONLY. Ward panel: on how many columns is a ward 'high'?\n"
                 f"(columns on people on {SCREEN} and relative heat)", loc="left")
    note(fig, f"INTERNAL ONLY, not for public outputs: counting 'high' columns acts as a composite index. 'High' = in the "
              f"top fifth of the 62 wards in at least 80 % of the variant combinations of that column. Columns: 4 heat (no "
              f"flood input) and 6 using {SCREEN}. One point per ward (a label position inside each GRID3 v4.0 ward, not a location; no ward polygons drawn); "
              f"council outlines: geoBoundaries (CC BY 4.0); flood columns: FABDEM-derived (CC BY-NC-SA 4.0).",
         y=0.02)
    save(fig, "ward_high_columns_map.png")


def main(only=None):
    for f in (fig_split, fig_towns, fig_wards, fig_satellite):
        if only is None or f.__name__ in only:
            f()


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)

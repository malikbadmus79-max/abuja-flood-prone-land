"""Phase 3 figures (figures/phase3/).

Colours: the validated categorical triple #257de0 / #f2a600 / #ec4647 (dataviz validator, --pairs all), single-hue
blue ramp for counts, neutral greys for context. Map labels are placed by `place_outside`: council names sit outside
the FCT outline next to their council, in positions checked not to touch any boundary line, point, legend, scale bar or
north arrow (all plotted points are inside the FCT).
"""
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shapely  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from src.config import FCT_BOUNDARY, FCT_COUNCILS, FCT_WARDS, INTERIM, PROCESSED, ROOT  # noqa: E402
from src.grid import G100, read  # noqa: E402
from src.s17_phase1_summary import label_point  # noqa: E402
from src.s28_exposure import short  # noqa: E402

FIG = ROOT / "figures" / "phase3"
BLUE, ORANGE, RED = "#257de0", "#f2a600", "#ec4647"
INK, INK2, GRID_C, DOT = "#191919", "#666666", "#c2c2c2", "#9a9a9a"
FLOOD_BG = "#cfe2f9"
SEQ = ["#e8f1fc", "#b6d5f8", "#7fb3f1", "#3f8be6", "#1d64c0", "#0f3f80"]  # single-hue blue, light -> dark
COUNCILS = ["AMAC", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Abaji"]
PROD = {"GHS-POP 2025 (projected)": BLUE, "WorldPop R2025A 2025": ORANGE}
INSET = (316000.0, 984000.0, 350000.0, 1026000.0)  # AMAC / Bwari city area (EPSG:32632)
PAD = 9000.0  # m added around the FCT + 5 km grid so labels fit outside the outline
plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.titlecolor": INK, "axes.edgecolor": GRID_C, "figure.dpi": 120})


def note(fig, text, y=0.005):
    fig.text(0.01, y, text, color=INK2, fontsize=6.5, wrap=True)


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure", name)


def bounds():
    b = G100.bounds
    return b[0] - PAD, b[1] - PAD, b[2] + PAD, b[3] + PAD


# ---------------------------------------------------------------- map furniture and label placement
def text_box(ax, x, y, s, fontsize):
    """Data-space box (shapely) of a centred text at (x, y)."""
    t = ax.text(x, y, s, fontsize=fontsize, ha="center", va="center")
    fig = ax.figure
    fig.canvas.draw()
    bb = t.get_window_extent(renderer=fig.canvas.get_renderer()).transformed(ax.transData.inverted())
    t.remove()
    return bb.width, bb.height


def place_outside(ax, keep_out, avoid, fontsize=7.5, gap=800.0, step=600.0):
    """Label each council outside `keep_out` (FCT outline, buffered by `gap` m) at the free spot closest to it.
    `avoid` = list of shapely geometries (legend, scale bar, arrow ...). Returns the label boxes."""
    c = gpd.read_file(FCT_COUNCILS).to_crs(G100.crs)
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    frame = shapely.box(x0, y0, x1, y1).buffer(-300)
    block = shapely.union_all([keep_out.buffer(gap)] + list(avoid))
    xs, ys = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
    xs, ys = xs.ravel(), ys.ravel()
    placed = []
    order = c.assign(name=c.shapeName.map(short)).assign(a=lambda d: d.area).sort_values("a")  # small ones first
    for _, r in order.iterrows():
        w, h = text_box(ax, 0, 0, r["name"], fontsize)
        boxes = shapely.box(xs - w / 2 - 250, ys - h / 2 - 150, xs + w / 2 + 250, ys + h / 2 + 150)
        ok = shapely.within(boxes, frame) & ~shapely.intersects(boxes, block)
        for p in placed:
            ok &= ~shapely.intersects(boxes, p)
        if not ok.any():
            continue
        d = shapely.distance(boxes, label_point(r.geometry))  # nearest to the council's main block
        d[~ok] = np.inf
        i = int(np.argmin(d))
        ax.text(xs[i], ys[i], r["name"], fontsize=fontsize, ha="center", va="center", color=INK)
        placed.append(boxes[i])
        block = shapely.union(block, boxes[i])
    return placed


def furniture(ax, title, legend_box=None, drawn=None, avoid_extra=()):
    """Boundaries, extent, scale bar (20 km, bottom-left), north arrow (top-right), council labels outside the FCT."""
    fct = gpd.read_file(FCT_BOUNDARY).to_crs(G100.crs)
    gpd.read_file(FCT_COUNCILS).to_crs(G100.crs).boundary.plot(ax=ax, color=INK2, linewidth=0.6)
    fct.boundary.plot(ax=ax, color=INK, linewidth=1.0)
    x0, y0, x1, y1 = bounds()
    ax.set_xlim(x0, x1), ax.set_ylim(y0, y1)
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_xlabel(""), ax.set_ylabel("")
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, loc="left")
    sx, sy = x0 + 3000, y0 + 3000
    ax.plot([sx, sx + 20000], [sy, sy], color=INK, linewidth=2.5, solid_capstyle="butt")
    ax.plot([sx, sx + 10000], [sy, sy], color="white", linewidth=1.2, solid_capstyle="butt")
    ax.text(sx + 10000, sy + 1500, "20 km", ha="center", fontsize=7, color=INK)
    ax.annotate("N", xy=(x1 - 4000, y1 - 3000), xytext=(x1 - 4000, y1 - 12000), ha="center", fontsize=9,
                color=INK, arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.2))
    avoid = [shapely.box(sx - 500, sy - 1500, sx + 21000, sy + 4500), shapely.box(x1 - 7000, y1 - 15000, x1, y1)]
    if legend_box is not None:
        avoid.append(legend_box)
    avoid += list(avoid_extra)
    keep_out = fct.union_all() if drawn is None else shapely.union(fct.union_all(), drawn)
    if legend_box is not None and legend_box.intersects(keep_out):
        print("WARNING: legend overlaps the map in", title)
    place_outside(ax, keep_out, avoid)


def legend_box(ax, leg):
    ax.figure.canvas.draw()
    bb = leg.get_window_extent(renderer=ax.figure.canvas.get_renderer()).transformed(ax.transData.inverted())
    return shapely.box(bb.x0 - 500, bb.y0 - 500, bb.x1 + 500, bb.y1 + 500)


# ---------------------------------------------------------------- (a) people
def fig_people():
    p = pd.read_csv(PROCESSED / "exposure_people.csv")
    p = p[p.level == "council"].copy()
    p["unit"] = pd.Categorical(p.unit, COUNCILS[::-1], ordered=True)
    panels = [("In flood zones (flood score v2)", "flood_central", "flood_low", "flood_high", "low–high flood variant"),
              ("In heat hotspots (top 20 % of settled cells)", "heat_top20", "heat_top10", "heat_top30", "top 10 %–top 30 %"),
              ("In both", "both_central", "both_low", "both_high", "low–high flood variant")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), sharey=True)
    y = np.arange(len(COUNCILS))
    hgt = 0.36
    for ax, (title, c, lo, hi, rng) in zip(axes, panels):
        xmax = p[hi].max() / 1e3
        for k, (prod, col) in enumerate(PROD.items()):
            g = p[p["product"] == prod].sort_values("unit")
            yy = y + (0.2 if k == 0 else -0.2)
            ax.barh(yy, g[c] / 1e3, height=hgt, color=col, edgecolor="white", linewidth=1)
            ax.errorbar(g[c] / 1e3, yy, xerr=[(g[c] - g[lo]) / 1e3, (g[hi] - g[c]) / 1e3], fmt="none", ecolor=INK,
                        elinewidth=0.8, capsize=2)
            for v, h, yv in zip(g[c], g[hi], yy):
                ax.text(h / 1e3 + xmax * 0.02, yv, f"{v / 1e3:,.0f}k", va="center", fontsize=6.5, color=INK)
        ax.set_xlim(0, xmax * 1.2)
        ax.set_title(title, loc="left")
        ax.set_xlabel(f"people (thousands); whisker = {rng}")
        ax.grid(axis="x", color="#eeeeee")
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_yticks(y, COUNCILS[::-1])
    axes[0].legend(handles=[Patch(color=c, label=k) for k, c in PROD.items()], loc="lower right", fontsize=7, frameon=False)
    note(fig, "Central values: flood v2 central, heat hotspot top 20 %. People in flood = Σ population × flood score; in both = "
              "Σ population × flood score × hotspot. 2025 population; GHS-POP 2025 is a projection, WorldPop R2025A is an alpha release.",
         y=-0.04)
    save(fig, "people_flood_heat_by_council.png")


# ---------------------------------------------------------------- (b) facilities map
def fig_facilities():
    from src.s28_exposure import load_facilities, tag_facilities, layers
    L = layers()
    fac, _, _ = load_facilities()
    fac = tag_facilities(fac, L)
    fig, (ax, ins) = plt.subplots(1, 2, figsize=(14, 9.4), gridspec_kw={"width_ratios": [1, 0.62], "wspace": 0.04})
    zone = (L["fs"]["central"] >= 0.5) & L["fct"]
    b = G100.bounds
    ax.imshow(np.where(zone, 1.0, np.nan), extent=(b[0], b[2], b[1], b[3]), cmap=ListedColormap([FLOOD_BG]),
              interpolation="nearest", zorder=0)
    rest = fac[~fac.flood_central]
    ax.scatter(rest.geometry.x, rest.geometry.y, s=3, color=DOT, lw=0, zorder=2)
    sch = fac[fac.flood_central & (fac.kind == "school")]
    hl = fac[fac.flood_central & (fac.kind == "health")]
    ax.scatter(sch.geometry.x, sch.geometry.y, s=22, marker="o", color=ORANGE, edgecolor="white", linewidth=0.6, zorder=3)
    ax.scatter(hl.geometry.x, hl.geometry.y, s=26, marker="s", color=RED, edgecolor="white", linewidth=0.6, zorder=4)
    x0, y0, x1, y1 = bounds()
    ax.set_xlim(x0, x1), ax.set_ylim(y0, y1)
    leg = ax.legend(handles=[
        Line2D([], [], marker="o", lw=0, color=ORANGE, markeredgecolor="white", ms=6, label=f"school in a flood zone ({len(sch)})"),
        Line2D([], [], marker="s", lw=0, color=RED, markeredgecolor="white", ms=6, label=f"health facility in a flood zone ({len(hl)})"),
        Line2D([], [], marker="o", lw=0, color=DOT, ms=3, label=f"other schools and health facilities ({len(rest)})"),
        Patch(color=FLOOD_BG, label="flood zone: cell flood score v2 ≥ 0.5 (central)")],
        loc="lower right", fontsize=7, frameon=True, framealpha=1, edgecolor=GRID_C)
    # inset: AMAC / Bwari city area, where most facilities are
    ix0, iy0, ix1, iy1 = INSET
    ax.add_patch(plt.Rectangle((ix0, iy0), ix1 - ix0, iy1 - iy0, fill=False, ec=INK, lw=0.9, ls="--", zorder=5))
    ins.imshow(np.where(zone, 1.0, np.nan), extent=(b[0], b[2], b[1], b[3]), cmap=ListedColormap([FLOOD_BG]),
               interpolation="nearest", zorder=0)
    gpd.read_file(FCT_COUNCILS).to_crs(G100.crs).boundary.plot(ax=ins, color=INK2, linewidth=0.6)
    ins.scatter(rest.geometry.x, rest.geometry.y, s=4, color=DOT, lw=0, zorder=2)
    ins.scatter(sch.geometry.x, sch.geometry.y, s=26, marker="o", color=ORANGE, edgecolor="white", linewidth=0.6, zorder=3)
    ins.scatter(hl.geometry.x, hl.geometry.y, s=30, marker="s", color=RED, edgecolor="white", linewidth=0.6, zorder=4)
    ins.set_xlim(ix0, ix1), ins.set_ylim(iy0, iy1)
    ins.set_aspect("equal")
    ins.set_xticks([]), ins.set_yticks([])
    ins.set_xlabel(""), ins.set_ylabel("")
    for sp in ins.spines.values():
        sp.set_color(INK)
    ins.set_title("Enlarged: AMAC / Bwari city area (dashed box on the left)", loc="left", fontsize=9)
    ins.plot([ix0 + 1500, ix0 + 6500], [iy0 + 1500] * 2, color=INK, lw=2, solid_capstyle="butt")
    ins.text(ix0 + 4000, iy0 + 2300, "5 km", ha="center", fontsize=7, color=INK)
    furniture(ax, "Schools and health facilities in flood zones (central variant, point in a cell with score ≥ 0.5)",
              legend_box(ax, leg))
    note(fig, "GRID3 NGA schools and health facilities v4.0, cleaned (points outside the FCT and name-variant duplicates within 50 m removed). "
              "Named list: data/processed/exposure_facilities_in_flood_central.csv. EPSG:32632.", y=0.02)
    save(fig, "facilities_in_flood_zones_map.png")


# ---------------------------------------------------------------- (c) roads
def fig_roads():
    r = pd.read_csv(PROCESSED / "exposure_roads_km.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1, 1]})
    y = np.arange(len(COUNCILS))[::-1]
    ax = axes[0]
    left = np.zeros(len(COUNCILS))
    cols = {"trunk": BLUE, "primary": ORANGE, "secondary": RED}
    for cls, col in cols.items():
        v = np.array([r[(r.unit == u) & (r.road_class == cls)].centreline_km_in_flood_central.sum() for u in COUNCILS])
        ax.barh(y, v, left=left, height=0.6, color=col, edgecolor="white", linewidth=1.5, label=cls if cls != "trunk" else "trunk (incl. motorway)")
        left += v
    lo = np.array([r[(r.unit == u) & r.road_class.isin(cols)].centreline_km_in_flood_low.sum() for u in COUNCILS])
    hi = np.array([r[(r.unit == u) & r.road_class.isin(cols)].centreline_km_in_flood_high.sum() for u in COUNCILS])
    ax.errorbar(left, y, xerr=[left - lo, hi - left], fmt="none", ecolor=INK, elinewidth=0.8, capsize=2)
    for v, h, yy in zip(left, hi, y):
        ax.text(h + 6, yy, f"{v:,.0f} km", va="center", fontsize=6.5, color=INK)
    ax.set_xlim(0, hi.max() * 1.2)
    ax.set_title("Trunk, primary and secondary roads in flood zones", loc="left")
    ax.legend(loc="lower right", fontsize=7, frameon=False)
    ax = axes[1]
    v = np.array([r[(r.unit == u) & (r.road_class == "other")].centreline_km_in_flood_central.sum() for u in COUNCILS])
    lo = np.array([r[(r.unit == u) & (r.road_class == "other")].centreline_km_in_flood_low.sum() for u in COUNCILS])
    hi = np.array([r[(r.unit == u) & (r.road_class == "other")].centreline_km_in_flood_high.sum() for u in COUNCILS])
    ax.barh(y, v, height=0.6, color=GRID_C, edgecolor="white", linewidth=1.5)
    ax.errorbar(v, y, xerr=[v - lo, hi - v], fmt="none", ecolor=INK, elinewidth=0.8, capsize=2)
    for a, h, yy in zip(v, hi, y):
        ax.text(h + 40, yy, f"{a:,.0f} km", va="center", fontsize=6.5, color=INK)
    ax.set_xlim(0, hi.max() * 1.18)
    ax.set_title("Other roads (tertiary, residential, service, track ...)", loc="left")
    for ax in axes:
        ax.set_yticks(y, COUNCILS)
        ax.set_xlabel("centreline km in flood-zone cells (central); whisker = low–high flood variant")
        ax.grid(axis="x", color="#eeeeee")
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    note(fig, "OSM roads (HOT export, © OpenStreetMap contributors, ODbL), cut into ≤ 10 m pieces; a piece is in a flood zone if its 100 m "
              "cell has flood score v2 ≥ 0.5. Centreline km: dual carriageways counted once. Kuje has no trunk road in OSM. Footways, paths and roads under construction are excluded.", y=-0.05)
    save(fig, "roads_in_flood_zones_by_class.png")


# ---------------------------------------------------------------- (d) wards
CIRCLE_KEYS = (10_000, 40_000, 80_000)


def circle_size(people):
    """Marker area (points^2) proportional to the count: 80k people = 400."""
    return np.nan_to_num(np.asarray(people, float), nan=0.0) / 80_000 * 400


def fig_wards():
    p = pd.read_csv(PROCESSED / "exposure_people.csv")
    p = p[p.level == "ward"]
    w = gpd.read_file(FCT_WARDS).to_crs(G100.crs)
    w["council"] = w["lga"].map(short)
    scales = {"count": ("flood_central", [0, 5e3, 10e3, 20e3, 40e3, 80e3, 1e7],
                        ["< 5k", "5–10k", "10–20k", "20–40k", "40–80k", "≥ 80k"], "people on flood-prone terrain"),
              "share": ("flood_share_central", [0, 0.1, 0.2, 0.3, 0.4, 0.5, 1.01],
                        ["< 10 %", "10–20 %", "20–30 %", "30–40 %", "40–50 %", "≥ 50 %"], "share of ward population")}
    # Phase 5b licence fix: one point per ward (inside the ward), no GRID3 ward polygons, so GRID3's share-alike
    # geometry is not combined with FABDEM-derived values in one map. Council outlines: geoBoundaries (CC BY 4.0).
    pts = [label_point(gm) for gm in w.geometry]
    w = pd.DataFrame({"ward": w["ward"], "council": w["council"], "px": [q.x for q in pts], "py": [q.y for q in pts]})
    fct_shape = gpd.read_file(FCT_BOUNDARY).to_crs(G100.crs).union_all()
    fig, axes = plt.subplots(2, 2, figsize=(14, 15))
    for row, (kind, (col, breaks, labels, ltitle)) in enumerate(scales.items()):
        cmap, norm = ListedColormap(SEQ), BoundaryNorm(breaks, len(SEQ))
        for ax, prod in zip(axes[row], PROD):
            sel = p[p["product"] == prod][["unit", "council", "flood_central", "flood_share_central"]]
            g = w.merge(sel, left_on=["ward", "council"], right_on=["unit", "council"], how="left")
            size = circle_size(g.flood_central) if kind == "share" else 60
            ax.scatter(g.px, g.py, c=g[col], cmap=cmap, norm=norm, s=size, edgecolor=INK, linewidth=0.6, zorder=5)
            x0, y0, x1, y1 = bounds()
            ax.set_xlim(x0, x1), ax.set_ylim(y0, y1)
            handles = [Patch(color=c, label=lab) for c, lab in zip(SEQ, labels)]
            if kind == "share":  # circle size: people in flood zones (count); colour: share
                ckey = ax.legend(handles=[Line2D([], [], marker="o", ls="", markerfacecolor="none", markeredgecolor=INK,
                                                 markersize=np.sqrt(circle_size(v)), label=f"{v / 1000:.0f}k")
                                          for v in CIRCLE_KEYS], title="circles: people on flood-prone terrain (central)",
                                 title_fontsize=7, loc="upper left", fontsize=7, ncol=3, frameon=False,
                                 columnspacing=2.2, handletextpad=1.1, borderaxespad=0.2)
                ax.add_artist(ckey)
            leg = ax.legend(handles=handles, title=ltitle, title_fontsize=7, loc="lower right", fontsize=7, frameon=True,
                            framealpha=1, edgecolor=GRID_C)
            what = ("people on flood-prone terrain (screening layer), per ward" if kind == "count"
                    else "share of each ward's people on flood-prone terrain (screening layer)")
            furniture(ax, f"{prod}: {what}, central", legend_box(ax, leg), drawn=fct_shape,
                      avoid_extra=[legend_box(ax, ckey)] if kind == "share" else [])
    note(fig, "People on flood-prone terrain = Σ population × flood score v2 (central) over the ward's 100 m cells; share = that ÷ ward population. "
              "One point per ward (a label position inside each GRID3 operational ward v4.0, not a location); no ward polygons are drawn, so GRID3's "
              "share-alike (CC BY-SA 4.0) geometry is not combined with FABDEM-derived (CC BY-NC-SA 4.0) values. Council "
              "outlines: geoBoundaries (CC BY 4.0). FCT cells outside every ward polygon (edge slivers) take the nearest ward. "
              "EPSG:32632.", y=0.06)
    save(fig, "wards_people_in_flood_zones.png")


def main():
    fig_people()
    fig_roads()
    fig_wards()
    fig_facilities()


if __name__ == "__main__":
    main()

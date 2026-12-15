"""Phase 4 figures (figures/phase4/); the Kutunku figure is drawn by s34_kutunku.

(a) events_hit_miss_map.png: tested event places over the flood zone (central), hit / miss, FCT and central Abuja.
(b) hit_rate_vs_baselines.png: event hit rate vs share of settled land flagged vs population-weighted random points,
    every flood variant x buffer, without and with the tuning places, 95 % intervals.
(c) hit_rate_by_precision.png: hit rate by precision class (central, 250 m) against the settled share.
Same palette and map furniture as Phase 3. No labels on lines or points: identity is in the legends.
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

from src.config import FCT_BOUNDARY, FCT_COUNCILS, PROCESSED, ROOT  # noqa: E402
from src.grid import G100, read  # noqa: E402
from src.s28_exposure import FL  # noqa: E402
from src.s29_phase3_figures import BLUE, DOT, FLOOD_BG, GRID_C, INK, INK2, ORANGE, RED, furniture  # noqa: E402
from src.s33_validation import MAIN_BUFFER, MAIN_VARIANT, OUT  # noqa: E402

FIG = ROOT / "figures" / "phase4"
CITY = (318000, 984000, 346000, 1012000)  # central Abuja zoom (EPSG:32632)


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure", name)


def note(fig, text, y=0.0):
    fig.text(0.01, y, text, color=INK2, fontsize=6.5, wrap=True)


def place_table(ev):
    """One marker per geocoded point: number of rows, hit flag (same for all rows at a point), tuning flag."""
    hcol = f"hit_{MAIN_VARIANT}_{MAIN_BUFFER}"
    t = ev[ev.testable]
    return t.groupby(["x", "y"]).agg(n=("row_id", "size"), hit=(hcol, "first"), tuning=("used_in_tuning", "first")).reset_index()


def marker_size(n):
    return 28 + 22 * (np.asarray(n) - 1)


def draw_events(ax, pts, wards):
    for hit, col, mk in ((True, BLUE, "o"), (False, RED, "X")):
        for tun in (False, True):
            d = pts[(pts.hit == hit) & (pts.tuning == tun)]
            ax.scatter(d.x, d.y, s=marker_size(d.n), marker=mk, facecolor="white" if tun else col, edgecolor=col,
                       linewidth=1.4, zorder=5)
    ax.scatter(wards.x, wards.y, s=26, marker="s", facecolor="none", edgecolor=INK2, linewidth=0.9, zorder=4)


def fig_map():
    ev = pd.read_csv(OUT / "event_hits.csv")
    pts = place_table(ev)
    wards = ev[ev.precision == "ward"].drop_duplicates(["x", "y"])
    zone = np.nan_to_num(read(FL / f"flood_score_v2_{MAIN_VARIANT}_g100.tif"), nan=0) >= 0.5
    b = G100.bounds
    ext = (b[0], b[2], b[1], b[3])
    fig, axes = plt.subplots(1, 2, figsize=(14, 7.6), gridspec_kw={"width_ratios": [1.05, 1]})
    for ax in axes:
        ax.imshow(np.ma.masked_where(~zone, zone), extent=ext, cmap=ListedColormap([FLOOD_BG]), interpolation="nearest")
    handles = [Patch(color=FLOOD_BG, label="Flood zone (score v2 central)"),
               Line2D([], [], marker="o", ls="", markerfacecolor=BLUE, markeredgecolor=BLUE, ms=7, label=f"Hit (zone within {MAIN_BUFFER} m)"),
               Line2D([], [], marker="X", ls="", markerfacecolor=RED, markeredgecolor=RED, ms=8, label="Miss"),
               Line2D([], [], marker="o", ls="", markerfacecolor="white", markeredgecolor=INK, ms=7,
                      label="Hollow: place used in tuning (Phase 1b)"),
               Line2D([], [], marker="s", ls="", markerfacecolor="none", markeredgecolor=INK2, ms=6, label="Ward-level report (not tested)"),
               Line2D([], [], marker="o", ls="", markerfacecolor=DOT, markeredgecolor=DOT, ms=11, label="Larger: several reports at one point")]
    ax = axes[0]
    draw_events(ax, pts, wards)
    ax.add_patch(plt.Rectangle((CITY[0], CITY[1]), CITY[2] - CITY[0], CITY[3] - CITY[1], fill=False, ec=INK, lw=1.0, ls="--"))
    furniture(ax, "Reported flood events, FCT (dashed box: central Abuja, right)")
    ax = axes[1]
    gpd.read_file(FCT_COUNCILS).to_crs(G100.crs).boundary.plot(ax=ax, color=INK2, linewidth=0.6)
    gpd.read_file(FCT_BOUNDARY).to_crs(G100.crs).boundary.plot(ax=ax, color=INK, linewidth=1.0)
    draw_events(ax, pts, wards)
    ax.set_xlim(CITY[0], CITY[2]), ax.set_ylim(CITY[1], CITY[3])
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_xlabel(""), ax.set_ylabel("")
    for sp in ax.spines.values():
        sp.set_color(INK)
    sx, sy = CITY[0] + 1000, CITY[1] + 1000
    ax.plot([sx, sx + 5000], [sy, sy], color=INK, lw=2.5, solid_capstyle="butt")
    ax.text(sx + 2500, sy + 400, "5 km", ha="center", fontsize=7, color=INK)
    ax.set_title("Central Abuja", loc="left")
    fig.suptitle(f"Do reported flood events fall in the mapped flood zone? (central variant, {MAIN_BUFFER} m buffer)",
                 x=0.01, ha="left", fontsize=11, color=INK)
    note(fig, "Events: data/processed/flood_events.csv (news, FEMA / NEMA reports, 2014-2026; one row per place per event). "
              "Hit: a flood-zone cell within 250 m of the geocoded point. Results: data/processed/validation/event_hits.csv.", y=0.02)
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, 0.035))
    fig.subplots_adjust(wspace=0.04, top=0.93, bottom=0.13)
    save(fig, "events_hit_miss_map.png")


def fig_baselines():
    s = pd.read_csv(OUT / "validation_summary.csv")
    s = s[s.unit == "all rows"]
    rows = [(v, b) for v in ("low", "central", "high") for b in (100, 250, 500)]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.6), sharey=True)
    for ax, tun in zip(axes, ("without tuning", "with tuning")):
        d = s[s.tuning_places == tun].set_index(["flood_variant", "buffer_m"])
        for i, key in enumerate(rows):
            y = len(rows) - 1 - i
            r = d.loc[key]
            ax.plot([r.hit_lo, r.hit_hi], [y + 0.18] * 2, color=INK, lw=1.6, solid_capstyle="round")
            ax.scatter(r.hit_rate, y + 0.18, s=46, color=INK, zorder=4)
            ax.plot([r.random_ghs_lo, r.random_ghs_hi], [y - 0.05] * 2, color=BLUE, lw=1.6)
            ax.scatter(r.random_ghs, y - 0.05, s=36, marker="D", color=BLUE, zorder=4)
            ax.plot([r.random_wp_lo, r.random_wp_hi], [y - 0.22] * 2, color=ORANGE, lw=1.6)
            ax.scatter(r.random_wp, y - 0.22, s=36, marker="D", color=ORANGE, zorder=4)
            ax.plot([r.settled_share] * 2, [y - 0.4, y + 0.4], color=RED, lw=2.2, solid_capstyle="butt")
            if key == (MAIN_VARIANT, MAIN_BUFFER):
                ax.axhspan(y - 0.48, y + 0.48, color="#f0f0f0", zorder=0)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([f"{v}, {b} m" for v, b in rows][::-1])
        ax.set_xlim(0, 1.02)
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.grid(axis="x", color=GRID_C, lw=0.5)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        n = int(d["n"].iloc[0])
        ax.set_title(f"{'Without' if tun == 'without tuning' else 'With'} the places used in tuning (n = {n} rows)"
                     + ("  [headline]" if tun == "without tuning" else ""), loc="left")
        ax.set_xlabel("share counted as in or near the flood zone")
    axes[0].set_ylabel("flood variant, buffer")
    handles = [Line2D([], [], color=INK, marker="o", lw=1.6, label="Reported events: hit rate, 95 % bootstrap interval"),
               Line2D([], [], color=RED, lw=2.2, label="Share of settled land flagged (same rule)"),
               Line2D([], [], color=BLUE, marker="D", lw=1.6, label="10,000 random settled points, GHS-POP weighted"),
               Line2D([], [], color=ORANGE, marker="D", lw=1.6, label="10,000 random settled points, WorldPop weighted"),
               Patch(color="#f0f0f0", label="Headline variant")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.suptitle("Hit rate of reported flood events vs what the same rule gives for any settled place",
                 x=0.01, ha="left", fontsize=11, color=INK)
    note(fig, "lift = hit rate / settled share. Source: data/processed/validation/validation_summary.csv.", y=-0.1)
    fig.subplots_adjust(wspace=0.05, top=0.88, bottom=0.14)
    save(fig, "hit_rate_vs_baselines.png")


def fig_precision():
    p = pd.read_csv(OUT / "by_precision.csv")
    ev = pd.read_csv(OUT / "event_hits.csv")
    classes = ["exact point", "street", "neighbourhood"]
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    for j, (tun, col) in enumerate((("without tuning", BLUE), ("with tuning", ORANGE))):
        d = p[p.tuning_places == tun].set_index("precision")
        for i, c in enumerate(classes):
            y = len(classes) - 1 - i + (0.14 if j == 0 else -0.14)
            if c not in d.index:
                continue
            r = d.loc[c]
            ax.plot([r.hit_lo, r.hit_hi], [y, y], color=col, lw=1.8, solid_capstyle="round")
            ax.scatter(r.hit_rate, y, s=44, color=col, zorder=4)
            ax.plot([r.settled_share] * 2, [y - 0.1, y + 0.1], color=RED, lw=2.2)
    counts = ev[ev.testable].groupby("precision").size()
    held = ev[ev.testable & ~ev.used_in_tuning].groupby("precision").size()
    ax.set_yticks(range(len(classes)))
    ax.set_yticklabels([f"{c}\n(n = {held.get(c, 0)} / {counts.get(c, 0)})" for c in classes][::-1])
    ax.set_xlim(0, 1.02)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="x", color=GRID_C, lw=0.5)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.set_xlabel(f"hit rate (flood zone within {MAIN_BUFFER} m, central variant)")
    handles = [Line2D([], [], color=BLUE, marker="o", lw=1.8, label="Without tuning places (Wilson 95 %)"),
               Line2D([], [], color=ORANGE, marker="o", lw=1.8, label="With tuning places"),
               Line2D([], [], color=RED, lw=2.2, label="Share of settled land flagged")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=3, frameon=False, fontsize=7.5)
    ax.set_title("Hit rate by geocoding precision (n = without / with tuning places; no exact-point reports were found)",
                 loc="left", fontsize=8.5)
    note(fig, "Source: data/processed/validation/by_precision.csv.", y=-0.2)
    save(fig, "hit_rate_by_precision.png")


def main():
    fig_baselines()
    fig_precision()
    fig_map()


if __name__ == "__main__":
    main()

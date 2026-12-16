"""Phase 4 figures (figures/phase4/); the Kutunku figure is drawn by s34_kutunku.

(a) events_hit_miss_map.png: tested event places over the flood zone (central), hit / miss, FCT and central Abuja.
(b) hit_rate_vs_baselines.png: event hit rate vs share of settled land flagged vs population-weighted random points,
    every flood variant x buffer, without and with the tuning places, 95 % intervals.
(c) hit_rate_by_precision.png: hit rate by precision class (central, main radius) against the settled share.
(d) threshold_free.png (Phase 4c): HAND at the point and distance to the flood zone, event places (each event weight 1)
    against 10,000 GHS-POP-weighted settled points; no cut-off.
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
from src.s33_validation import MAIN_BUFFER, MAIN_VARIANT, OUT, buffer_label  # noqa: E402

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
    fig.suptitle(f"Do reported flood events fall in the mapped flood zone? (central variant, {buffer_label(MAIN_BUFFER)})",
                 x=0.01, ha="left", fontsize=11, color=INK)
    note(fig, "Events: data/processed/flood_events.csv (news, FEMA / NEMA reports, 2014-2026; one row per place per event). "
              "Hit: any part of a flood-zone cell within 250 m (street rows 100 m) of the geocoded point. Results: data/processed/validation/event_hits.csv.", y=0.02)
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, 0.035))
    fig.subplots_adjust(wspace=0.04, top=0.93, bottom=0.13)
    save(fig, "events_hit_miss_map.png")


def fig_baselines():
    s = pd.read_csv(OUT / "validation_summary.csv")
    s["buffer_m"] = s["buffer_m"].astype(str)
    s = s[s.tuning_places == "without tuning"]
    rows = [(v, b) for v in ("low", "central", "high") for b in ("100", "250", "500", "main")]
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.4), sharey=True)
    for ax, unit in zip(axes, ("events", "all rows")):
        d = s[s.unit == unit].set_index(["flood_variant", "buffer_m"])
        for i, key in enumerate(rows):
            y = len(rows) - 1 - i
            r = d.loc[key]
            ax.plot([r.hit_lo, r.hit_hi], [y + 0.15] * 2, color=INK, lw=1.6, solid_capstyle="round")
            ax.scatter(r.hit_rate, y + 0.15, s=46, color=INK, zorder=4)
            ax.scatter(r.random_ghs, y - 0.1, s=36, marker="D", color=BLUE, zorder=4)
            ax.scatter(r.random_wp, y - 0.25, s=36, marker="D", color=ORANGE, zorder=4)
            ax.plot([r.settled_share] * 2, [y - 0.4, y + 0.4], color=RED, lw=2.2, solid_capstyle="butt")
            if key == (MAIN_VARIANT, MAIN_BUFFER):
                ax.axhspan(y - 0.48, y + 0.48, color="#f0f0f0", zorder=0)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([f"{v}, {buffer_label(b if b == 'main' else int(b))}" for v, b in rows][::-1], fontsize=7.5)
        ax.set_xlim(0, 1.02)
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.grid(axis="x", color=GRID_C, lw=0.5)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        r0 = d.iloc[0]
        ax.set_title(f"Each event weight 1 (n = {int(r0.n_events)} events)  [headline]" if unit == "events"
                     else f"Each row weight 1 (n = {int(r0.n_rows)} rows from {int(r0.n_events)} events)", loc="left")
        ax.set_xlabel("share counted as in or near the flood zone")
    axes[0].set_ylabel("flood variant, radius")
    handles = [Line2D([], [], color=INK, marker="o", lw=1.6, label="Reported events: hit rate, Wilson 95 % interval"),
               Line2D([], [], color=RED, lw=2.2, label="Share of settled land flagged (same rule, same weights)"),
               Line2D([], [], color=BLUE, marker="D", lw=0, label="10,000 random settled points, GHS-POP weighted"),
               Line2D([], [], color=ORANGE, marker="D", lw=0, label="10,000 random settled points, WorldPop weighted"),
               Patch(color="#f0f0f0", label="Headline variant")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.suptitle("Hit rate of reported flood events vs what the same rule gives for any settled place (places used in tuning left out)",
                 x=0.01, ha="left", fontsize=11, color=INK)
    note(fig, "lift = hit rate / settled share. Source: data/processed/validation/validation_summary.csv.", y=-0.1)
    fig.subplots_adjust(wspace=0.05, top=0.9, bottom=0.12)
    save(fig, "hit_rate_vs_baselines.png")


def fig_precision():
    p = pd.read_csv(OUT / "by_precision.csv").set_index("precision")
    classes = [c for c in ("exact point", "street", "neighbourhood") if c in p.index]
    fig, ax = plt.subplots(figsize=(7.5, 3.0))
    for i, c in enumerate(classes):
        y = len(classes) - 1 - i
        r = p.loc[c]
        ax.plot([r.hit_lo, r.hit_hi], [y, y], color=BLUE, lw=1.8, solid_capstyle="round")
        ax.scatter(r.hit_rate, y, s=44, color=BLUE, zorder=4)
        ax.plot([r.settled_share] * 2, [y - 0.15, y + 0.15], color=RED, lw=2.2)
    ax.set_yticks(range(len(classes)))
    radius = {"street": "100 m", "neighbourhood": "250 m", "exact point": "own cell"}
    ax.set_yticklabels([f"{c}, {radius[c]}\n({int(p.loc[c, 'n_rows'])} rows, {int(p.loc[c, 'n_events'])} events)"
                        for c in classes][::-1])
    ax.set_xlim(0, 1.02)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="x", color=GRID_C, lw=0.5)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.set_xlabel("hit rate (central variant, main radius; places used in tuning left out)")
    handles = [Line2D([], [], color=BLUE, marker="o", lw=1.8, label="Hit rate (Wilson 95 % over rows)"),
               Line2D([], [], color=RED, lw=2.2, label="Share of settled land flagged (same radius)")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=2, frameon=False, fontsize=7.5)
    ax.set_title("Hit rate by geocoding precision (no exact-point reports were found)", loc="left", fontsize=8.5)
    note(fig, "Source: data/processed/validation/by_precision.csv.", y=-0.24)
    save(fig, "hit_rate_by_precision.png")


def weighted_ecdf(values, weights):
    """Step points (x, cumulative weight share) of a weighted empirical distribution."""
    o = np.argsort(values)
    v, w = np.asarray(values, float)[o], np.asarray(weights, float)[o]
    return v, np.cumsum(w) / w.sum()


def fig_threshold_free():
    e = pd.read_csv(OUT / "threshold_free_events.csv")
    c = pd.read_csv(OUT / "threshold_free_controls.csv")
    a = pd.read_csv(OUT / "threshold_free_auc.csv").set_index("measure")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    panels = (("hand_m", "hand_m_at_point", "-HAND at point", "height above nearest drainage (HAND) at the point, m", 40),
              ("dist_zone_m", "dist_zone_edge_m", "-distance to zone", "distance to the nearest flood-zone cell (central), m", 1500))
    for ax, (ccol, ecol, key, xlabel, xmax) in zip(axes, panels):
        ax.plot(c[ccol], c.quantile_pct / 100, color=BLUE, lw=2, label="Settled places, GHS-POP weighted (10,000 points)")
        ok = e[ecol].notna()
        x, y = weighted_ecdf(e.loc[ok, ecol], e.loc[ok, "weight"])
        ax.step(np.r_[0, x], np.r_[0, y], where="post", color=ORANGE, lw=2,
                label=f"Reported event places, each event weight 1 ({int(a.loc[key, 'n_events'])} events)")
        ax.set_xlim(0, xmax)
        ax.set_ylim(0, 1.0)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.grid(color=GRID_C, lw=0.5)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.set_xlabel(xlabel)
        r = a.loc[key]
        ax.set_title(f"AUC {r.auc_events:.2f} (event bootstrap {r.auc_lo:.2f}-{r.auc_hi:.2f}); 0.5 = no difference",
                     loc="left", fontsize=8.5, color=INK)
    axes[0].set_ylabel("share of places at or below the value")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    fig.suptitle("Without any cut-off: are reported flood places lower or closer to the flood zone than ordinary settled places?",
                 x=0.01, ha="left", fontsize=10.5, color=INK)
    note(fig, "A curve further left / higher = lower ground or closer to the zone. Places used in tuning left out. "
              "Distance: from the point to the nearest part of a zone cell, for both. "
              "Post-hoc (Phase 4c). Source: data/processed/validation/threshold_free_*.csv.", y=-0.1)
    fig.subplots_adjust(wspace=0.18, top=0.86, bottom=0.2)
    save(fig, "threshold_free.png")


def main():
    fig_threshold_free()
    fig_baselines()
    fig_precision()
    fig_map()


if __name__ == "__main__":
    main()

"""Phase 2 figures (figures/phase2/) and timelapse frames (figures/phase2/timelapse/).

Maps share the Phase 1 furniture (council boundaries, north arrow, 20 km scale bar). Colours: the validated categorical
triple #257de0 / #f2a600 / #ec4647 (dataviz validator, --pairs all) and neutral greys for context.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from src.config import INTERIM, PROCESSED, ROOT  # noqa: E402
from src.grid import G100, read  # noqa: E402
from src.s17_phase1_summary import LAND, buffer_mask, decorate, extent  # noqa: E402
from src.s25_growth import ERAS, LABEL, built_m2, era_label  # noqa: E402

FIG = ROOT / "figures" / "phase2"
BLUE, ORANGE, RED = "#257de0", "#f2a600", "#ec4647"
INK, INK2, GRID_C = "#191919", "#666666", "#c2c2c2"
FLOOD_BG = "#dbe9fb"
plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.titlecolor": INK, "axes.edgecolor": GRID_C, "figure.dpi": 120})


def note(fig, text):
    fig.text(0.01, 0.005, text + "  EPSG:32632.", color=INK2, fontsize=6.5)


def save(fig, name, tight=True):
    (FIG / name).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / name, bbox_inches="tight" if tight else None, facecolor="white")
    plt.close(fig)
    print("figure", name)


def flood_central():
    return read(INTERIM / "flood" / "flood_score_v2_central_g100.tif") >= 0.5


def fig_built_by_decade():
    bm = buffer_mask(G100)
    fig, axes = plt.subplots(2, 3, figsize=(13, 9.2))
    for ax, y in zip(axes.flat, (1985, 1995, 2005, 2015, 2025)):
        b = (built_m2(y) >= 1000) & bm
        ax.set_facecolor(LAND)
        ax.imshow(np.where(b, 1, np.nan), extent=extent(G100), cmap=ListedColormap([INK]), interpolation="nearest")
        decorate(ax, G100, f"{LABEL[y]} (GHSL {y}{', projected' if y == 2025 else ''}): {b[bm].sum() * 0.01:,.0f} km² in view")
    ax = axes.flat[5]
    ax.axis("off")
    ax.legend(handles=[Patch(color=INK, label="built-up 100 m cell\n(GHS-BUILT-S ≥ 10 % of the cell)")],
              loc="center left", fontsize=9, frameon=False)
    note(fig, "GHS-BUILT-S R2023A (CC BY 4.0), epochs 1985–2025; area counts are for the whole map window (FCT + 5 km); see 02_growth.md for FCT totals.")
    save(fig, "built_up_by_decade.png")


def fig_new_growth_flood():
    bm = buffer_mask(G100)
    fl = flood_central()
    fig, axes = plt.subplots(2, 2, figsize=(11, 11))
    for ax, (a, b) in zip(axes.flat, ERAS):
        old = (built_m2(a) >= 1000) & bm
        new = (built_m2(b) >= 1000) & ~old & bm
        cls = np.full(G100.shape, np.nan, "float32")
        cls[old] = 0
        cls[new & ~fl] = 1
        cls[new & fl] = 2
        ax.set_facecolor(LAND)
        ax.imshow(cls, extent=extent(G100), cmap=ListedColormap([GRID_C, ORANGE, BLUE]),
                  norm=BoundaryNorm([-0.5, 0.5, 1.5, 2.5], 3), interpolation="nearest")
        decorate(ax, G100, f"New built-up, {era_label(a, b)}")
    axes.flat[0].legend(handles=[Patch(color=BLUE, label="new, flood-prone (score v2 ≥ 0.5)"),
                                 Patch(color=ORANGE, label="new, other land"),
                                 Patch(color=GRID_C, label="already built at start")],
                        loc="lower right", fontsize=7, framealpha=0.9)
    note(fig, "Built-up = GHS-BUILT-S ≥ 10 %; flood v2 central (FABDEM HAND ≤ 5 m or pluvial; Aqueduct). Ratios use the fractional score, not the 0.5 cut.")
    save(fig, "growth_new_by_era_flood.png")


def fig_ratio():
    """Growth ratio on flood-prone terrain by era. Panel 1 is the main result (FCT, developable land, Phase 3b, with
    the 2 km block-bootstrap interval); the other panels are all land, per unit, with the 9-variant range."""
    r = pd.read_csv(PROCESSED / "growth_into_risk_ratio.csv")
    rob = pd.read_csv(PROCESSED / "growth_into_risk_robustness.csv")
    dev = pd.read_csv(PROCESSED / "growth_variants_summary.csv")
    unit_order = ["FCT", "AMAC", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Abaji"]
    eras = [era_label(a, b) for a, b in ERAS]
    x = np.arange(len(eras))
    ticks = [e.replace("–", "–\n") for e in eras]  # "c.1986–1995" on two lines
    fig, axes = plt.subplots(3, 3, figsize=(11.5, 10.2), sharey=True)
    fig.subplots_adjust(hspace=0.6, wspace=0.18)
    ymax = float(np.nanmax(r.growth_into_risk_ratio)) * 1.08

    def style(ax, title):
        ax.axhline(1, color=INK2, lw=0.8, ls="--")
        ax.set_xticks(x, ticks, fontsize=7)
        ax.set_title(title, loc="left")
        ax.set_ylim(0, ymax)
        ax.grid(axis="y", color="#eeeeee")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)

    # panel 1: main result, FCT developable land (slope < 15 %, not water, not protected, not yet built)
    ax = axes.flat[0]
    d = dev[dev.unit == "FCT"].set_index("era").loc[eras]
    rng = np.array([[float(v) for v in str(t).split("–")] for t in d.dev15_range])
    bt = np.array([[float(v) for v in str(t).split("–")] for t in d.boot2km_dev15])
    ax.vlines(x, rng[:, 0], rng[:, 1], color=ORANGE, lw=2, alpha=0.45)
    ax.errorbar(x, d.dev15_central, yerr=[d.dev15_central - bt[:, 0], bt[:, 1] - d.dev15_central], fmt="none",
                ecolor=INK, elinewidth=1, capsize=3, zorder=4)
    ax.scatter(x, d.dev15_central, s=46, marker="D", color=ORANGE, edgecolor=INK, lw=0.6, zorder=5)
    style(ax, "FCT, developable land (main result)")
    ax.set_ylabel("growth ratio on flood-prone terrain\n(share of new built-up on flood-prone terrain\n÷ share of the reference land)")

    for ax, u in zip(axes.flat[1:8], unit_order):
        g = rob[rob.unit == u].set_index("era").loc[eras]
        ax.vlines(x, g.ratio_min, g.ratio_max, color=BLUE, lw=2, alpha=0.45)
        filled = g.consistent_direction.values
        ax.scatter(x[filled], g.ratio_central.values[filled], s=46, color=BLUE, zorder=3)
        ax.scatter(x[~filled], g.ratio_central.values[~filled], s=46, facecolor="white", edgecolor=BLUE, lw=1.6, zorder=3)
        style(ax, f"{u}, all land")
    for ax in axes[1:, 0]:
        ax.set_ylabel("growth ratio on flood-prone terrain\n(all land)")
    ax = axes.flat[8]
    ax.axis("off")
    ax.text(0, 1.0, "Developable land (panel 1, main result):", fontsize=7.5, color=INK, va="top", weight="bold", transform=ax.transAxes)
    ax.text(0, 0.90, "◆ central (10 % built, flood v2 central)\n│ 2 km block-bootstrap 95 % interval (black)\n"
                     "│ range across built-up 5/10/20 % × flood v2\n   low/central/high (orange band)", fontsize=7.5, color=INK, va="top", transform=ax.transAxes)
    ax.text(0, 0.55, "All land (other panels):", fontsize=7.5, color=INK, va="top", weight="bold", transform=ax.transAxes)
    ax.text(0, 0.45, "● central, consistent direction across 9 variants\n○ central, direction not consistent\n"
                     "│ range across the 9 variants", fontsize=7.5, color=INK, va="top", transform=ax.transAxes)
    ax.text(0, 0.17, "- - ratio = 1: new building on flood-prone terrain\n    in proportion to the reference land",
            fontsize=7.5, color=INK, va="top", transform=ax.transAxes)
    note(fig, "GHS-BUILT-S R2023A (2025 projected) and flood score v2; data in data/processed/growth_into_risk_ratio.csv "
              "(all land) and growth_variants_summary.csv (developable land). Flood layer: FABDEM-derived, CC BY-NC-SA 4.0; "
              "screening layer.")
    save(fig, "growth_ratio_flood_prone.png")


def fig_population():
    p = pd.read_csv(PROCESSED / "growth_population_in_flood.csv")
    unit_order = ["FCT", "AMAC", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Abaji"]
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.4))
    for ax, u in zip(axes.flat, unit_order):
        g = p[(p.unit == u) & p["product"].str.startswith("GHS")].sort_values("year")
        w = p[(p.unit == u) & p["product"].str.startswith("World")].sort_values("year")
        ax.fill_between(g.year, g.pop_in_flood_low / 1e3, g.pop_in_flood_high / 1e3, color=BLUE, alpha=0.15, lw=0)
        ax.plot(g.year, g.pop_in_flood_central / 1e3, color=BLUE, lw=2)
        ax.errorbar(w.year, w.pop_in_flood_central / 1e3,
                    yerr=[(w.pop_in_flood_central - w.pop_in_flood_low) / 1e3, (w.pop_in_flood_high - w.pop_in_flood_central) / 1e3],
                    fmt="o", color=ORANGE, ms=6, capsize=2, lw=1.2)
        ax.set_title(u, loc="left")
        ax.grid(axis="y", color="#eeeeee")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.set_xticks([1985, 1995, 2005, 2015, 2025], ["c.1986", "1995", "2005", "2015", "2025"], fontsize=7)
        last = g.iloc[-1]
        # end label to the right of the last point, clear of the line, the band and the WorldPop whisker
        ax.annotate(f"{last.pop_in_flood_central / 1e3:,.0f}k", (last.year, last.pop_in_flood_central / 1e3),
                    xytext=(9, 0), textcoords="offset points", ha="left", va="center", fontsize=7, color=INK)
        ax.set_xlim(1982, 2036)
    axes.flat[0].set_ylabel("people in flood v2 zones (thousands)")
    ax = axes.flat[7]
    ax.axis("off")
    ax.legend(handles=[plt.Line2D([], [], color=BLUE, lw=2, label="GHS-POP (low estimate), flood v2 central"),
                       Patch(color=BLUE, alpha=0.15, label="GHS-POP, flood v2 low–high"),
                       plt.Line2D([], [], color=ORANGE, marker="o", lw=0, label="WorldPop R2025A (high estimate),\ncentral with low–high")],
              loc="upper left", fontsize=7.5, frameon=False)
    note(fig, "People in flood zones = Σ population × flood score v2 (share of the 100 m cell flood-prone). GHS-POP 2025 projected; WorldPop R2025A alpha.")
    save(fig, "population_in_flood_zones.png")


def fig_ndvi():
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.6))
    for ax, (a, b, s) in zip(axes, ((1986, 2001, "TM→ETM+"), (2014, 2024, "OLI→OLI"))):
        ch = read(INTERIM / "growth" / f"veg_change_c{a}_c{b}.tif").astype("float32")
        ch[(ch == 0) | (ch == 255) | ~buffer_mask(G100)] = np.nan
        ax.set_facecolor(LAND)
        ax.imshow(ch, extent=extent(G100), cmap=ListedColormap([RED, BLUE, GRID_C]), norm=BoundaryNorm([0.5, 1.5, 2.5, 3.5], 3),
                  interpolation="nearest")
        decorate(ax, G100, f"Dry-season vegetation (NDVI ≥ 0.30), c.{a} → c.{b} ({s})")
    axes[0].legend(handles=[Patch(color=RED, label="vegetation lost"), Patch(color=BLUE, label="vegetation gained"),
                            Patch(color=GRID_C, label="vegetated at both dates")], loc="lower right", fontsize=7, framealpha=0.9)
    note(fig, "Landsat C2 L2, single December scenes (1986-12-26, 2001-12-27, 2014-12-07, 2024-12-02). APPROXIMATE: rainfall timing dominates "
              "single-date NDVI; c.2001→c.2014 crosses sensors and is not mapped.")
    save(fig, "ndvi_change.png")


def timelapse():
    bm = buffer_mask(G100)
    fl = flood_central() & bm
    for y in range(1985, 2030, 5):
        b = (built_m2(y) >= 1000) & bm
        cls = np.full(G100.shape, np.nan, "float32")
        cls[fl] = 0
        cls[b & ~fl] = 1
        cls[b & fl] = 2
        fig = plt.figure(figsize=(8, 8), dpi=120)
        ax = fig.add_axes([0.03, 0.06, 0.94, 0.86])
        ax.set_facecolor(LAND)
        ax.imshow(cls, extent=extent(G100), cmap=ListedColormap([FLOOD_BG, INK, BLUE]), norm=BoundaryNorm([-0.5, 0.5, 1.5, 2.5], 3),
                  interpolation="nearest")
        lab = {1985: "c.1986"}.get(y, str(y)) + (" (projected)" if y == 2025 else "")
        decorate(ax, G100, "")
        ax.text(0.02, 0.97, lab, transform=ax.transAxes, fontsize=22, color=INK, va="top", fontweight="bold")
        ax.legend(handles=[Patch(color=INK, label="built-up (≥ 10 %)"), Patch(color=BLUE, label="built-up on flood-prone land"),
                           Patch(color=FLOOD_BG, label="flood-prone land (v2 central)")], loc="lower right", fontsize=8, framealpha=0.9)
        fig.text(0.03, 0.02, "GHS-BUILT-S R2023A; flood score v2 ≥ 0.5. EPSG:32632.", fontsize=7, color=INK2)
        save(fig, f"timelapse/built_{y}.png", tight=False)


if __name__ == "__main__":
    fig_built_by_decade()
    fig_new_growth_flood()
    fig_ratio()
    fig_population()
    fig_ndvi()
    timelapse()

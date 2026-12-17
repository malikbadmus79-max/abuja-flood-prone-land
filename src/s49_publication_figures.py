"""Phase 6a: publication figures (figures/publication/), 16:9 and 4:5, PNG at 2x plus SVG.

No new analysis: every number is read from data/processed/ (or, for the two maps, from the frozen rasters in
data/interim/). Wording follows the README headline and limitations.

Style: cream #F6F2EA background, ink #14212B, flood-prone terrain in a sequential blue (#1F4E79 -> #C9DCEB), heat in
ochre (not used in these seven charts), grey #6B7280 for context, no red; Source Sans 3 (assets/fonts, SIL OFL 1.1).
Every chart is titled with its finding and ends with a source line and a licence line.

After drawing, every figure is checked: no two text labels overlap, no text runs off the canvas, the smallest text is
readable on a 375 px wide phone screen (4:5) and no banned word appears. The results go to
figures/publication/checks.json, which tests/test_phase6a.py reads.
"""
import json
import textwrap
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import geopandas as gpd  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.text import Text  # noqa: E402
from rasterio.features import geometry_mask  # noqa: E402

from src.config import FCT_BOUNDARY, FCT_COUNCILS, INTERIM, PROCESSED, ROOT  # noqa: E402
from src.grid import G30, G100, read  # noqa: E402

OUT = ROOT / "figures" / "publication"
FONTS = ROOT / "assets" / "fonts"
CREAM, INK, GREY = "#F6F2EA", "#14212B", "#6B7280"
BLUES = ["#1F4E79", "#3F6E98", "#6C93B8", "#9BB8D3", "#C9DCEB"]  # dark -> light
OCHRES = ["#B8860B", "#CDA349", "#DFC07E", "#F3E1B0"]  # heat (dark -> light); not used in these charts
LAND = "#E6E0D4"  # map land fill: a neutral one step darker than the cream page
BANNED = ("risk", "confirm", "validated")
FORMATS = {"16x9": dict(size=(9.6, 5.4), dpi=2 * 1200 / 9.6),  # 1200 x 675 logical, 2400 x 1350 PNG
           "4x5": dict(size=(5.4, 6.75), dpi=2 * 1080 / 5.4)}   # 1080 x 1350 logical, 2160 x 2700 PNG
# Readability check width (CSS px): 4:5 is the phone format (375 px); 16:9 is for slides and pages (640 px).
REPO = "github.com/malikbadmus79-max/abuja-flood-prone-land"
# footer (source and licence) size: at least 7.5 pt when the figure is printed at A4 width (210 mm)
A4_WIDTH_IN = 210 / 25.4
FOOTER_PT = {"16x9": 10.5, "4x5": 9.0}  # 16:9 -> 9.0 pt at A4 width; 4:5 -> 13.8 pt
MIN_FOOTER_PT_A4 = 7.5
CHECK_PX = {"4x5": 375, "16x9": 640}
MIN_PX = {"4x5": 10.5, "16x9": 10.0}  # smallest body text at that width; footers may be smaller
MIN_FOOTER_PX = {"4x5": 8.0, "16x9": 8.0}

LIC = {
    "fabdem": "Flood-prone terrain: FABDEM-derived screening layer, CC BY-NC-SA 4.0 (non-commercial, share-alike).",
    "ghsl": "GHSL GHS-BUILT-S / GHS-POP R2023A © European Union, CC BY 4.0",
    "wp": "WorldPop R2025A, CC BY 4.0",
    "gb": "council outlines: geoBoundaries, CC BY 4.0",
    "grid3": "planned-city extent from GRID3 wards (CC BY-SA 4.0; no ward polygons drawn)",
    "osm": "protected areas © OpenStreetMap contributors, ODbL 1.0",
    "jrc": "permanent water: EC JRC/Google Global Surface Water",
    "cems": "Contains modified Copernicus Emergency Management Service information 2026",
}


# ---------------------------------------------------------------- style
def setup_style():
    for f in sorted(FONTS.glob("SourceSans3-*.ttf")):
        font_manager.fontManager.addfont(str(f))
    plt.rcParams.update({
        "font.family": "Source Sans 3", "font.size": 12, "text.color": INK, "axes.labelcolor": INK,
        "axes.edgecolor": GREY, "xtick.color": INK, "ytick.color": INK, "axes.facecolor": CREAM,
        "figure.facecolor": CREAM, "savefig.facecolor": CREAM, "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.8, "xtick.labelsize": 12, "ytick.labelsize": 12, "svg.fonttype": "path",
        "axes.titlesize": 13, "axes.titleweight": "semibold", "axes.titlelocation": "left",
    })


def pct(v, d=0):
    return f"{100 * v:.{d}f}%"


class Page:
    """A figure with a title (the finding), an optional subtitle, a plot area and a two-line footer."""

    def __init__(self, fmt, title, subtitle, source, licence, plot_top=None):
        self.fmt = fmt
        w, h = FORMATS[fmt]["size"]
        self.fig = plt.figure(figsize=(w, h))
        wrap_t = 70 if fmt == "16x9" else 40
        wrap_s = 118 if fmt == "16x9" else 62
        fpt = FOOTER_PT[fmt]
        wrap_f = round((165 if fmt == "16x9" else 88) * 9 / fpt)  # characters per line scale with the font size
        t = textwrap.fill(title, wrap_t)
        s = textwrap.fill(subtitle, wrap_s) if subtitle else ""
        y = 1 - 0.30 / h
        r = self.fig.canvas.get_renderer()
        tt = self.fig.text(0.30 / w, y, t, fontsize=17, fontweight="bold", va="top", gid="title", linespacing=1.15)
        y = tt.get_window_extent(r).y0 / self.fig.bbox.height
        if s:
            y -= 0.10 / h
            st = self.fig.text(0.30 / w, y, s, fontsize=12, color=GREY, va="top", gid="subtitle", linespacing=1.2)
            y = st.get_window_extent(r).y0 / self.fig.bbox.height
        source = source.rstrip() + f" Data and code: {REPO}."
        foot = (textwrap.fill("Source: " + source, wrap_f, break_on_hyphens=False) + "\n" +
                textwrap.fill("Licence: " + licence, wrap_f, break_on_hyphens=False))
        self.fig.text(0.30 / w, 0.16 / h, foot, fontsize=fpt, color=GREY, va="bottom", gid="footer", linespacing=1.3)
        nfoot = foot.count("\n") + 1
        self.top = y - 0.22 / h if plot_top is None else plot_top
        self.bottom = (0.16 + nfoot * fpt * 1.3 / 72 + 0.50) / h
        self.left, self.right = 0.30 / w, 1 - 0.30 / w

    def axes(self, rect):
        """rect in plot-area fractions (x0, y0, x1, y1) -> figure axes."""
        x0, y0, x1, y1 = rect
        L, B, R, T = self.left, self.bottom, self.right, self.top
        return self.fig.add_axes([L + x0 * (R - L), B + y0 * (T - B), (x1 - x0) * (R - L), (y1 - y0) * (T - B)])


def texts(fig):
    out = []
    for t in fig.findobj(Text):
        if t.get_visible() and t.get_text().strip() and t.get_alpha() != 0:
            out.append(t)
    return out


def check(fig, fmt):
    """Overlaps between text labels, text outside the canvas, smallest text at phone width, banned words."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W, H = fig.bbox.width, fig.bbox.height
    ts = texts(fig)
    boxes = [(t, t.get_window_extent(r)) for t in ts]
    overlaps, outside = [], []
    for i in range(len(boxes)):
        a, ba = boxes[i]
        if ba.x0 < -1 or ba.y0 < -1 or ba.x1 > W + 1 or ba.y1 > H + 1:
            outside.append(a.get_text()[:40])
        for j in range(i + 1, len(boxes)):
            b, bb = boxes[j]
            if ba.x0 + 1 < bb.x1 and bb.x0 + 1 < ba.x1 and ba.y0 + 1 < bb.y1 and bb.y0 + 1 < ba.y1:
                overlaps.append((a.get_text()[:40], b.get_text()[:40]))
    scale = CHECK_PX[fmt] / FORMATS[fmt]["size"][0] / 72  # px per pt at the check width
    body = [t.get_fontsize() for t in ts if t.get_gid() != "footer"]
    foot = [t.get_fontsize() for t in ts if t.get_gid() == "footer"]
    words = " ".join(t.get_text() for t in ts)
    return {"overlaps": overlaps, "outside": outside, "check_width_px": CHECK_PX[fmt], "min_body_px": round(min(body) * scale, 1),
            "min_footer_px": round(min(foot) * scale, 1) if foot else None,
            "footer_pt_at_a4": round(min(foot) * A4_WIDTH_IN / FORMATS[fmt]["size"][0], 2) if foot else None,
            "banned": [w for w in BANNED if w in words.lower()], "text": words}


REPORT = {}


def save(page, name):
    fig, fmt = page.fig, page.fmt
    res = check(fig, fmt)
    stem = f"{name}_{fmt}"
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{stem}.png", dpi=FORMATS[fmt]["dpi"])
    fig.savefig(OUT / f"{stem}.svg")
    plt.close(fig)
    res["png_px"] = [round(FORMATS[fmt]["size"][0] * FORMATS[fmt]["dpi"]), round(FORMATS[fmt]["size"][1] * FORMATS[fmt]["dpi"])]
    REPORT[stem] = res
    flag = "" if not (res["overlaps"] or res["outside"] or res["banned"]) else "  <-- CHECK"
    print(f"{stem}: overlaps {len(res['overlaps'])}, outside {len(res['outside'])}, body {res['min_body_px']} px"
          f"{flag}")


def style_axes(ax, grid_y=True):
    ax.set_facecolor(CREAM)
    if grid_y:
        ax.grid(axis="y", color="#DDD6C8", lw=0.8)
        ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=6)
    for s in ("left",):
        ax.spines[s].set_visible(False)


def era_ticks(years):
    return ["c.1986" if y == 1985 else str(y) for y in years]


# ---------------------------------------------------------------- data helpers
def fct_mask(grid):
    fct = gpd.read_file(FCT_BOUNDARY).to_crs(grid.crs)
    return ~geometry_mask(fct.geometry, out_shape=grid.shape, transform=grid.transform)


def map_axes(ax, bounds):
    x0, y0, x1, y1 = bounds
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("")
    ax.set_ylabel("")
    for s in ax.spines.values():
        s.set_visible(False)


def scalebar(ax, km, bounds, color=INK):
    x0, y0, x1, y1 = bounds
    xs, ys = x0 + 0.04 * (x1 - x0), y0 + 0.05 * (y1 - y0)
    ax.plot([xs, xs + km * 1000], [ys, ys], color=color, lw=2.5, solid_capstyle="butt")
    ax.text(xs + km * 500, ys + 0.015 * (y1 - y0), f"{km} km", ha="center", va="bottom", fontsize=11, color=color)


# ---------------------------------------------------------------- a) built-up c.1986 vs 2025
def fig_built(fmt):
    m = fct_mask(G100)
    b85, b25 = (read(INTERIM / "growth" / f"built_m2_{y}_g100.tif") >= 1000 for y in (1985, 2025))
    km = lambda a: (a & m).sum() * 0.01  # noqa: E731  (100 m cells = 0.01 km²)
    k85, k25 = km(b85), km(b25)
    c = pd.read_csv(PROCESSED / "growth_cumulative_built_in_flood.csv")
    c = c[(c.unit == "FCT") & (c.flood_variant == "central") & (c.built_threshold == "10%")].set_index("epoch")
    assert abs(c.built_km2[1985] - k85) < 1 and abs(c.built_km2[2025] - k25) < 1  # same numbers as Phase 2
    p = Page(fmt, f"Built-up land grew from about {k85:.0f} km² (c.1986) to about {k25:.0f} km² (2025)",
             "Built-up cells (at least 10% built surface, 100 m grid), same scale in both panels",
             "GHSL GHS-BUILT-S R2023A (2025 is a projection); geoBoundaries ADM1/ADM2.",
             f"{LIC['ghsl']}; {LIC['gb']}.")
    fct = gpd.read_file(FCT_BOUNDARY).to_crs(G100.crs)
    cou = gpd.read_file(FCT_COUNCILS).to_crs(G100.crs)
    x0, y0, x1, y1 = fct.total_bounds
    pad = 2500
    bounds = (x0 - pad, y0 - 9000, x1 + pad, y1 + pad)  # room below the outline for the scale bar
    rects = [(0, 0, 0.495, 0.92), (0.505, 0, 1, 0.92)] if fmt == "16x9" else [(0, 0.52, 1, 0.95), (0, 0.0, 1, 0.43)]
    gx0, gy0, gx1, gy1 = G100.bounds
    for (rect, arr, label) in zip(rects, (b85, b25), ("c.1986", "2025")):
        ax = p.axes(rect)
        img = np.zeros(arr.shape, "uint8")
        img[m] = 1
        img[arr & m] = 2
        ax.imshow(np.ma.masked_where(img == 0, img), extent=(gx0, gx1, gy0, gy1), interpolation="nearest",
                  cmap=ListedColormap([LAND, INK]), vmin=1, vmax=2)
        cou.boundary.plot(ax=ax, color=GREY, lw=0.7)
        fct.boundary.plot(ax=ax, color=INK, lw=0.9)
        map_axes(ax, bounds)
        ax.set_title(f"{label}: {(arr & m).sum() * 0.01:.0f} km² built up", fontsize=14, loc="center", pad=4)
        if label == "2025":
            ax.plot([x0, x0 + 20000], [y0 - 6000] * 2, color=INK, lw=2.5, solid_capstyle="butt")
            ax.text(x0 + 21500, y0 - 6000, "20 km", va="center", fontsize=11)
    save(p, "a_built_up_c1986_2025")


# ---------------------------------------------------------------- b) flat share
def fig_share(fmt):
    c = pd.read_csv(PROCESSED / "growth_cumulative_built_in_flood.csv")
    f = c[(c.unit == "FCT") & (c.built_threshold == "10%") & (c.epoch.between(1985, 2025))]
    cen = f[f.flood_variant == "central"].set_index("epoch")
    land = float(cen.share_land_in_flood.iloc[0])
    p = Page(fmt, "Since c.1986 about 23% of the FCT's built-up land has sat on flood-prone terrain",
             f"Share of built-up land on flood-prone terrain (central variant) against the share of all FCT land "
             f"({pct(land)})",
             "GHSL GHS-BUILT-S R2023A (built-up = at least 10% built surface); flood v2 (Phase 1b).",
             f"{LIC['fabdem']} {LIC['ghsl']}.")
    ax = p.axes((0.09 if fmt == "16x9" else 0.13, 0.10, 0.80 if fmt == "16x9" else 0.78, 1))
    style_axes(ax)
    yrs = cen.index.values
    ax.axhline(land, color=GREY, lw=1.5, ls=(0, (4, 3)))
    ax.plot(yrs, cen.share_built_in_flood, color=BLUES[0], lw=2.5, marker="o", ms=6, mec=CREAM, mew=1.5)
    ax.set_ylim(0, 0.40)
    ax.set_yticks([0, 0.1, 0.2, 0.3, 0.4], ["0%", "10%", "20%", "30%", "40%"])
    ticks = [1985, 1995, 2005, 2015, 2025]
    ax.set_xticks(ticks, era_ticks(ticks))
    ax.set_xlim(1983, 2027)
    lx = 2028
    ax.text(lx, cen.share_built_in_flood[2025] - 0.012, f"Built-up land\n{pct(cen.share_built_in_flood[2025])}",
            color=BLUES[0], fontsize=12, fontweight="semibold", va="top", clip_on=False)
    ax.text(lx, land + 0.012, f"All land\n{pct(land)}", color=GREY, fontsize=12, va="bottom", clip_on=False)
    save(p, "b_share_built_on_flood_prone")


# ---------------------------------------------------------------- c) people on flood-prone terrain
def fig_people(fmt):
    g = pd.read_csv(PROCESSED / "growth_population_in_flood.csv")
    g = g[g.unit == "FCT"]
    gh = g[g["product"].str.startswith("GHS")].set_index("year")
    wp = g[g["product"].str.startswith("World")].set_index("year")
    lo, hi = gh.pop_in_flood_central[1985], gh.pop_in_flood_central[2025]
    p = Page(fmt, f"People living on flood-prone terrain rose from about {round(lo, -3):,.0f} to "
                  f"{hi / 1e6:.2f}–{wp.pop_in_flood_central[2025] / 1e6:.2f} million (2025, modelled)",
             "FCT; line = GHS-POP (central), band = low to high flood variant; points = WorldPop 2020 and 2025",
             "GHS-POP R2023A (modelled; 2025 projected), WorldPop R2025A (modelled); flood v2 (Phase 1b).",
             f"{LIC['fabdem']} {LIC['ghsl']}; {LIC['wp']}.")
    ax = p.axes((0.10 if fmt == "16x9" else 0.14, 0.10, 0.78 if fmt == "16x9" else 0.74, 1))
    style_axes(ax)
    yrs = gh.index.values
    ax.fill_between(yrs, gh.pop_in_flood_low / 1e6, gh.pop_in_flood_high / 1e6, color=BLUES[4], lw=0)
    ax.plot(yrs, gh.pop_in_flood_central / 1e6, color=BLUES[0], lw=2.5)
    for y in wp.index:
        ax.vlines(y + 0.6, wp.pop_in_flood_low[y] / 1e6, wp.pop_in_flood_high[y] / 1e6, color=GREY, lw=1.5)
        ax.plot(y + 0.6, wp.pop_in_flood_central[y] / 1e6, "D", color=GREY, ms=7, mec=CREAM, mew=1.2)
    ax.set_ylim(0, 2.6)
    ax.set_yticks([0, 0.5, 1, 1.5, 2, 2.5], ["0", "0.5", "1.0", "1.5", "2.0", "2.5 million"])
    ticks = [1985, 1995, 2005, 2015, 2025]
    ax.set_xticks(ticks, era_ticks(ticks))
    ax.set_xlim(1983, 2027.5)
    lx = 2029
    ax.text(lx, wp.pop_in_flood_central[2025] / 1e6 + 0.02, f"WorldPop\n{wp.pop_in_flood_central[2025] / 1e6:.2f} M",
            color=GREY, fontsize=12, fontweight="semibold", va="bottom", clip_on=False)
    ax.text(lx, hi / 1e6 - 0.02, f"GHS-POP\n{hi / 1e6:.2f} M", color=BLUES[0], fontsize=12, fontweight="semibold",
            va="top", clip_on=False)
    ax.text(1986, lo / 1e6 + 0.18, f"c.1986: about\n{round(lo, -3):,.0f}", fontsize=12, color=INK, va="bottom")
    ax.text(2013, gh.pop_in_flood_high[2015] / 1e6 + 0.12, "low–high flood variant", fontsize=11, color=BLUES[1],
            ha="right", va="bottom")
    save(p, "c_people_on_flood_prone_terrain")


# ---------------------------------------------------------------- d) exposure split
def fig_split(fmt):
    s = pd.read_csv(PROCESSED / "exposure_split.csv")
    s = s[(s["product"].str.startswith("GHS")) & (s.start == 1985) & (s.flood_variant == "central")].set_index("unit")
    summ = pd.read_csv(PROCESSED / "exposure_split_summary.csv")
    summ = summ[summ.period == "1985–2025"].set_index("unit")
    units = ["FCT", "AMAC", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Abaji"]
    fct = summ.loc["FCT"]
    mixed = [u for u in units[1:] if summ.loc[u, "class"] != "mostly growth"]
    p = Page(fmt, "The rise came mostly from population growth; the settlement shift is "
                  f"{fct.shift_pct_central:.1f}% of the change in the FCT".replace("-", "−"),
             "Change in people on flood-prone terrain, c.1986–2025 (GHS-POP, central). Growth = more people at the "
             "same share; shift = the share changed; k = thousand people." + (f" {' and '.join(mixed)}: mixed across variants." if mixed else ""),
             "GHS-POP R2023A (modelled); flood v2 (Phase 1b); split as in docs/archive/05_panel.md, section 1.",
             f"{LIC['fabdem']} {LIC['ghsl']}.")
    lab_w = 0.20 if fmt == "16x9" else 0.27
    rects = ((lab_w, 0.0, 0.70, 0.93), (0.76, 0.0, 1.0, 0.93))
    y = np.arange(len(units))[::-1].astype(float)
    y[0] += 0.4
    for k, (rect, col, color, name) in enumerate(zip(rects, ("growth_part", "shift_part"), (BLUES[0], BLUES[2]),
                                                      ("Growth part", "Shift part"))):
        ax = p.axes(rect)
        style_axes(ax, grid_y=False)
        v = s.loc[units, col].values / 1000
        ax.barh(y, v, height=0.62, color=color)
        ax.axvline(0, color=INK, lw=0.8)
        lo, hi = min(0, v.min()), max(0, v.max())
        span = hi - lo
        ax.set_xlim(lo - 0.05 * span - (0.55 * span if k == 1 and lo < 0 else 0), hi + 0.30 * span + (0.4 * span if k == 1 else 0))
        for yy, vv in zip(y, v):
            txt = f"{vv:+,.0f}k".replace("-", "−")
            ax.text(vv + (0.03 * span if vv >= 0 else -0.03 * span), yy, txt, va="center",
                    ha="left" if vv >= 0 else "right", fontsize=11)
        ax.set_yticks(y, ["FCT (all)"] + units[1:] if k == 0 else [""] * len(y))
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.set_title(name, fontsize=13, color=color if k == 0 else BLUES[1], loc="left")
        ax.set_ylim(-0.6, y[0] + 0.6)
    save(p, "d_exposure_split_by_council")


# ---------------------------------------------------------------- e) shares and counts by council
def fig_councils(fmt):
    t = pd.read_csv(PROCESSED / "towns_comparison.csv")
    t["label"] = t.unit.replace({"Federal Capital City (FCC-A)": "Planned city (FCC-A)"})
    order = t.sort_values("share_on_flood_terrain_ghs").label.tolist()
    t = t.set_index("label").loc[order]
    p = Page(fmt, "Shares are highest in Kwali (about 38%) and Gwagwalada (32–35%); by count, the planned city has "
                  "the most",
             "People on flood-prone terrain in 2025 (central variant), two population products; planned city = "
             "approximate extent (FCC-A), shown apart from the rest of AMAC",
             "GHS-POP R2023A (2025 projected), WorldPop R2025A; flood v2 (Phase 1b); FCC-A = GRID3 wards City Center 1, "
             "Garki 1, Wuse, Gwarinpa.",
             f"{LIC['fabdem']} {LIC['ghsl']}; {LIC['wp']}; {LIC['grid3']}.")
    if fmt == "16x9":
        r1, r2 = (0.20, 0.04, 0.56, 0.84), (0.62, 0.04, 0.98, 0.84)
    else:
        r1, r2 = (0.37, 0.09, 0.66, 0.77), (0.71, 0.09, 1.0, 0.77)
    y = np.arange(len(t))
    for rect, col_g, col_w, scale, xt, fmt_v in (
            (r1, "share_on_flood_terrain_ghs", "share_on_flood_terrain_wp", 100, "Share of residents", "%"),
            (r2, "on_flood_terrain_ghs", "on_flood_terrain_wp", 1e-3, "People (thousands)", "k")):
        ax = p.axes(rect)
        style_axes(ax, grid_y=False)
        ax.grid(axis="x", color="#DDD6C8", lw=0.8)
        a, b = t[col_g] * scale, t[col_w] * scale
        # the two products sit a little above / below the row so close values never hide each other
        ax.plot(np.vstack([a, b]), np.vstack([y + 0.14, y - 0.14]), color=GREY, lw=1.5, alpha=0.6)
        ax.plot(a, y + 0.14, "o", color=BLUES[0], ms=9, mec=CREAM, mew=1.2)
        ax.plot(b, y - 0.14, "D", color=GREY, ms=7.5, mec=CREAM, mew=1.2)
        ax.set_yticks(y, list(t.index) if rect is r1 else [""] * len(y))
        ax.set_title(xt, fontsize=13)
        hi = float(max(a.max(), b.max()))
        ax.set_xlim(0, hi * 1.55)
        ax.set_xticks([0, 20, 40] if scale == 100 else [0, 200, 400])
        for i in range(len(t)):
            lo_v, hi_v = sorted((round(a.iloc[i]), round(b.iloc[i])))
            lab = f"{lo_v}{fmt_v}" if lo_v == hi_v else f"{lo_v}–{hi_v}{fmt_v}"
            ax.text(hi_v + hi * 0.05, y[i], lab, va="center", fontsize=11, color=INK)
        ax.set_ylim(-0.7, len(t) - 0.3)
        ax.tick_params(axis="x", labelsize=11)
    # one shared key, top right of the figure (direct marker labels)
    p.fig.text(p.right, p.bottom + 0.985 * (p.top - p.bottom), "●  GHS-POP     ◆  WorldPop", ha="right", va="top",
               fontsize=12, color=INK)
    save(p, "e_councils_share_and_count")


# ---------------------------------------------------------------- f) Kwali vs FCT growth ratio
def fig_kwali(fmt):
    d = pd.read_csv(PROCESSED / "growth_variants_summary.csv")
    eras = ["c.1986–1995", "c.1995–2005", "c.2005–2015", "c.2015–2025"]
    p = Page(fmt, "Kwali is where new building most clearly leaned toward flood-prone terrain (c.1986–2015; holds "
                  "on most, not all, definitions)",
             "Growth ratio on developable land (central) with 2 km block-bootstrap 95% interval; 1 = new building "
             "on flood-prone terrain in proportion to the land",
             "GHSL GHS-BUILT-S R2023A; flood v2 (Phase 1b); developable = slope < 15% (FABDEM), not water (JRC GSW), "
             "not protected (OSM), not yet built.",
             f"{LIC['fabdem']} {LIC['ghsl']}; {LIC['osm']}; {LIC['jrc']}.")
    ax = p.axes((0.09 if fmt == "16x9" else 0.13, 0.06 if fmt == "16x9" else 0.22, 1.0, 0.95))
    style_axes(ax)
    x = np.arange(len(eras))
    for unit, col, mk, off in (("Kwali", BLUES[0], "o", -0.12), ("FCT", GREY, "D", 0.12)):
        r = d[d.unit == unit].set_index("era").loc[eras]
        bt = np.array([[float(v) for v in str(s).split("–")] for s in r.boot2km_dev15])
        ax.vlines(x + off, bt[:, 0], bt[:, 1], color=col, lw=2)
        ax.plot(x + off, r.dev15_central, mk, color=col, ms=9 if mk == "o" else 8, mec=CREAM, mew=1.2)
        ax.text(x[1] + off, bt[1, 1] + 0.04 if unit == "Kwali" else bt[1, 0] - 0.04, unit, color=col, fontsize=13,
                fontweight="semibold", va="bottom" if unit == "Kwali" else "top", ha="center")
    ax.axhline(1, color=INK, lw=1, ls=(0, (4, 3)))
    ax.text(0.15, 1.02, "in proportion to the land", fontsize=11, color=INK, va="bottom")
    ax.set_xticks(x, [e.replace("–", "–\n") if fmt == "4x5" else e for e in eras])
    ax.set_xlim(-0.5, len(eras) - 0.5)
    ax.set_ylim(0.5, 2.0)
    save(p, "f_kwali_vs_fct_growth_ratio")


# ---------------------------------------------------------------- g) radar check (report only)
def fig_radar(fmt):
    from src.s42_gfm import ATTRIBUTION
    from src.s45_satellite_check import SEASONS, areas, season_masks, water_rules
    from src.s46_phase5_figures import best_window
    land = areas()["primary (Gwagwalada, Kwali, Abaji, Kuje)"]
    perm = water_rules()["GSW > 50 % removed"]
    obs_any = np.zeros(G30.shape, bool)
    fl_any = np.zeros(G30.shape, bool)
    for yr in SEASONS:
        o, f = season_masks(yr)
        obs_any |= o >= 1
        fl_any |= (f >= 1) & (o >= 1)
    fl = fl_any & land & ~perm
    zone = np.nan_to_num(read(INTERIM / "flood" / "zone_flood_v2_central_g30.tif"), nan=0) > 0
    v = pd.read_csv(PROCESSED / "satellite" / "satellite_verdict.csv")
    m = v[v.layer.str.startswith("flood v2")].iloc[0]
    n = 900
    r0, c0 = best_window(fl, n)
    sl = (slice(r0, r0 + n), slice(c0, c0 + n))
    x0, y1 = G30.xmin + c0 * G30.res, G30.ymax - r0 * G30.res
    x1, y0 = x0 + n * G30.res, y1 - n * G30.res
    p = Page(fmt, "Satellite radar saw flooding mostly where the map marks flood-prone terrain",
             f"Rural river valleys only; consistent with the map, not an independent test. "
             f"{pct(m.share_flooded_in_layer)} of radar-flooded cells (five rainy seasons, 2020–2026) lie on "
             f"flood-prone terrain",
             "Copernicus EMS Global Flood Monitoring (Sentinel-1); flood v2 (Phase 1b); JRC GSW; "
             "docs/archive/05_satellite_check.md.",
             f"{ATTRIBUTION}. {LIC['fabdem']} {LIC['jrc']}; {LIC['gb']}.")
    if fmt == "16x9":
        rect, key = (0.0, 0.0, 0.56, 1.0), (0.60, 0.25, 1.0, 1.0)
    else:
        rect, key = (0.0, 0.27, 1.0, 1.0), (0.0, 0.0, 1.0, 0.24)
    ax = p.axes(rect)
    img = np.zeros((n, n), "uint8")
    img[obs_any[sl]] = 1
    img[~obs_any[sl]] = 2
    img[zone[sl] & obs_any[sl]] = 3
    img[perm[sl]] = 4
    img[fl[sl]] = 5
    cmap = ListedColormap([CREAM, "#FFFFFF", "#D9D4CA", BLUES[3], BLUES[2], INK])
    ax.imshow(img, extent=(x0, x1, y0, y1), cmap=cmap, vmin=0, vmax=5, interpolation="nearest")
    cou = gpd.read_file(FCT_COUNCILS).to_crs(G30.crs)
    cou.boundary.plot(ax=ax, color=GREY, lw=0.8)
    map_axes(ax, (x0, y0, x1, y1))
    scalebar(ax, 5, (x0, y0, x1, y1))
    kx = p.axes(key)
    kx.axis("off")
    items = [(INK, "flooded (radar, at least one day)"), (BLUES[3], "flood-prone terrain (screening layer)"),
             ("#FFFFFF", "other observed land"), ("#D9D4CA", "not observable by radar"),
             (BLUES[2], "permanent water")]
    for i, (c, lab) in enumerate(items):
        if fmt == "16x9":
            xx, yy = 0.0, 0.95 - i * 0.17
        else:
            xx, yy = (0.0, 0.85 - i * 0.33) if i < 3 else (0.55, 0.85 - (i - 3) * 0.33)
        kx.add_patch(Rectangle((xx, yy - 0.06), 0.045 if fmt == "4x5" else 0.06, 0.12, transform=kx.transAxes,
                               facecolor=c, edgecolor=GREY, lw=0.6))
        kx.text(xx + (0.06 if fmt == "4x5" else 0.09), yy, lab, transform=kx.transAxes, va="center",
                fontsize=11 if fmt == "4x5" else 12)
    save(p, "g_radar_check")


FIGS = {"a": fig_built, "b": fig_share, "c": fig_people, "d": fig_split, "e": fig_councils, "f": fig_kwali,
        "g": fig_radar}


def main(only=None):
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    setup_style()
    rep = OUT / "checks.json"
    if rep.exists():
        REPORT.update(json.loads(rep.read_text(encoding="utf-8")))
    for k, fn in FIGS.items():
        if only and k not in only:
            continue
        for fmt in FORMATS:
            fn(fmt)
    rep.write_text(json.dumps(dict(sorted(REPORT.items())), indent=1, ensure_ascii=False), encoding="utf-8")
    bad = {k: v for k, v in REPORT.items() if v["overlaps"] or v["outside"] or v["banned"]}
    if bad:
        print("CHECK FAILED:", json.dumps({k: (v["overlaps"], v["outside"], v["banned"]) for k, v in bad.items()},
                                          ensure_ascii=False))


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)

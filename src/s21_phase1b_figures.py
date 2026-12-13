"""Phase 1b figures (figures/phase1b/): DSM vs bare-earth HAND, fluvial vs pluvial zones, nested flood v2 zones,
flood score v2. Same map furniture as Phase 1 (council boundaries, north arrow, 20 km scale bar)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from src.config import INTERIM, ROOT  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402
from src.grid import G30, G100, read  # noqa: E402
from src.s11_flood_hand import CHOSEN_KM2, GSW_PERMANENT  # noqa: E402
from src.s17_phase1_summary import DIVERGING, FL, FLOOD_ORD, LAND, buffer_mask, decorate, extent, fct_mask  # noqa: E402
from src.s22_modis_night import G1K  # noqa: E402

HV = INTERIM / "heat" / "v2"

FIG = ROOT / "figures" / "phase1b"
CAT3 = ["#257de0", "#f2a600", "#ec4647"]  # validated categorical triple (dataviz validator, --pairs all)
SEQ = LinearSegmentedColormap.from_list("seq", ["#cce3fd", "#0e3d7e"])


def note(fig, text):
    fig.text(0.01, 0.005, text + "  EPSG:32632.", color="#666666", fontsize=6.5)


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure", name)


def three_class(a, b, labels, title, name, src):
    """a only / b only / both, on G30 inside the buffer."""
    bm = buffer_mask(G30)
    cls = np.full(G30.shape, np.nan, "float32")
    cls[a & ~b], cls[b & ~a], cls[a & b] = 1, 2, 3
    cls[~bm] = np.nan
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    ax.set_facecolor(LAND)
    ax.imshow(cls, extent=extent(G30), cmap=ListedColormap(CAT3), norm=BoundaryNorm([0.5, 1.5, 2.5, 3.5], 3),
              interpolation="nearest")
    decorate(ax, G30, title)
    ax.legend(handles=[Patch(color=c, label=l) for c, l in zip(CAT3, labels)], loc="lower right", fontsize=7, framealpha=0.9)
    note(fig, src)
    save(fig, name)


def main():
    water = read(FL / "gsw_occurrence_g30.tif") >= GSW_PERMANENT
    dsm = (read(FL / f"hand_{CHOSEN_KM2}km2.tif") <= 5) & ~water
    fab = read(FL / "zone_fluvial_fabdem_central_g30.tif") == 1
    three_class(dsm, fab, ["Copernicus DSM only", "FABDEM only", "both"],
                "Fluvial zone (HAND ≤ 5 m): surface model vs bare-earth DEM", "flood_hand_dsm_vs_fabdem.png",
                f"HAND, streams ≥ {CHOSEN_KM2} km²; Copernicus DEM GLO-30 (DSM) vs FABDEM V1-2 (CC BY-NC-SA 4.0).")

    plu = read(FL / "zone_pluvial_central_g30.tif") == 1
    three_class(fab, plu, ["fluvial only (HAND ≤ 5 m)", "pluvial only (TWI top 10 % or sink ≥ 0.5 m)", "both"],
                "Fluvial and pluvial flood-prone land, central variant", "flood_fluvial_pluvial_central.png",
                "FABDEM V1-2; TWI and depression depth at 30 m; permanent water (JRC GSW ≥ 75 %) excluded.")

    cls = np.zeros(G30.shape, "float32")
    for i, v in enumerate(("high", "central", "low"), start=1):
        cls[read(FL / f"zone_flood_v2_{v}_g30.tif") == 1] = i
    cls[water] = 4
    cls[(cls == 0) | ~buffer_mask(G30)] = np.nan
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    ax.set_facecolor(LAND)
    ax.imshow(cls, extent=extent(G30), cmap=ListedColormap(FLOOD_ORD + ["#5a5a5a"]),
              norm=BoundaryNorm([0.5, 1.5, 2.5, 3.5, 4.5], 4), interpolation="nearest")
    decorate(ax, G30, "Flood-prone zones v2 (fluvial OR pluvial), three nested variants")
    ax.legend(handles=[Patch(color=FLOOD_ORD[2], label="Low: HAND ≤ 2 m or TWI top 5 % or sink ≥ 0.5 m"),
                       Patch(color=FLOOD_ORD[1], label="Central adds: HAND ≤ 5 m or TWI top 10 %"),
                       Patch(color=FLOOD_ORD[0], label="High adds: HAND ≤ 10 m or TWI top 20 %"),
                       Patch(color="#5a5a5a", label="Permanent water, excluded")],
              loc="lower right", fontsize=6.5, framealpha=0.9)
    note(fig, "FABDEM V1-2 (CC BY-NC-SA 4.0); JRC GSW v1.3.")
    save(fig, "flood_v2_zones_variants.png")

    s = read(FL / "flood_score_v2_central_g100.tif")
    s[~buffer_mask(G100)] = np.nan
    s[s == 0] = np.nan
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    ax.set_facecolor(LAND)
    im = ax.imshow(s, extent=extent(G100), cmap=SEQ, vmin=0, vmax=1, interpolation="nearest")
    decorate(ax, G100, "Flood score v2, central variant (100 m)")
    cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.01)
    cb.set_label("share of the 100 m cell flood-prone (1 = Aqueduct RP100 wet); 0 not shown", color="#666666")
    note(fig, "Fluvial (FABDEM HAND ≤ 5 m) OR pluvial (TWI top 10 % or sink ≥ 0.5 m); Aqueduct Floods v2 overlay.")
    save(fig, "flood_score_v2_central.png")


HEAT_SEQ = LinearSegmentedColormap.from_list("heatseq", ["#fde3d3", "#8f1d1f"])  # single-hue sequential


def heat_figs():
    # night LST (absolute mean, 1 km)
    f = HV / "night_lst_mean_1km.tif"
    if f.exists():
        n = read(f)
        n[~buffer_mask(G1K)] = np.nan
        fig, ax = plt.subplots(figsize=(7.2, 7.4))
        ax.set_facecolor(LAND)
        lo, hi = np.nanpercentile(n[fct_mask(G1K)], [2, 98])
        im = ax.imshow(n, extent=extent(G1K), cmap=HEAT_SEQ, vmin=lo, vmax=hi, interpolation="nearest")
        decorate(ax, G100, "Night land surface temperature, dry seasons 2013/14–2025/26 (MODIS, 1 km)")
        cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.01, extend="both")
        cb.set_label("mean of season medians, °C (surface, not air temperature)", color="#666666")
        note(fig, "MOD11A2/MYD11A2 C6.1 night LST (Terra ~22:30, Aqua ~01:30), QC-filtered, Nov–Mar medians.")
        save(fig, "heat_night_lst.png")
    # urban day heat (settled cells only)
    d = read(HV / "urban_day_relheat_mean.tif")
    settled = read(HV / "settled_g100.tif") == 1
    show = np.where(settled & buffer_mask(G100), d, np.nan)
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    ax.set_facecolor(LAND)
    lim = float(np.nanpercentile(np.abs(show[fct_mask(G100)]), 98))
    im = ax.imshow(show, extent=extent(G100), cmap=DIVERGING, norm=TwoSlopeNorm(0, -lim, lim), interpolation="nearest")
    decorate(ax, G100, "Urban day surface heat: settled cells only (Landsat)")
    cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.01, extend="both")
    cb.set_label("°C above (+) / below (−) the median of settled FCT cells", color="#666666")
    note(fig, "Landsat 8/9 ST_B10, dry seasons 2014–2026; settled = GHS-BUILT-S 2020 ≥ 10 % of the 100 m cell; grey = not settled.")
    save(fig, "heat_urban_day.png")
    # final flood v2 + heat hotspots (people-centred)
    flood = read(FL / "flood_score_v2_central_g100.tif") >= 0.5
    heat = read(HV / "heat_hotspot_v2_top20.tif") == 1
    cls = np.full(G100.shape, np.nan, "float32")
    cls[settled] = 0
    cls[flood & ~heat] = 1
    cls[heat & ~flood] = 2
    cls[flood & heat] = 3
    cls[~buffer_mask(G100)] = np.nan
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    ax.set_facecolor(LAND)
    ax.imshow(cls, extent=extent(G100), cmap=ListedColormap(["#c2c2c2"] + CAT3),
              norm=BoundaryNorm([-0.5, 0.5, 1.5, 2.5, 3.5], 4), interpolation="nearest")
    decorate(ax, G100, "Flood-prone (v2, central) and heat hotspot (v2, top 20 % of settled) cells")
    ax.legend(handles=[Patch(color=CAT3[0], label="flood-prone (score ≥ 0.5)"),
                       Patch(color=CAT3[1], label="heat hotspot (settled cells)"),
                       Patch(color=CAT3[2], label="both"),
                       Patch(color="#c2c2c2", label="other settled cells")],
              loc="lower right", fontsize=7, framealpha=0.9, title="100 m cells", title_fontsize=7)
    flag = read(HV / "heat_score_v2_flag.tif")
    kind = "night + day" if (flag[settled] == 1).all() else "DAY ONLY (night pending)"
    note(fig, f"Flood: score v2 ≥ 0.5 (FABDEM HAND or pluvial; Aqueduct). Heat: score v2 = mean rank of {kind} heat, settled cells.")
    save(fig, "flood_v2_heat_hotspots.png")


if __name__ == "__main__":
    import sys
    if "heat" not in sys.argv[1:]:
        main()
    heat_figs()

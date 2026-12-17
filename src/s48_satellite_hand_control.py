"""Phase 5b, POST-HOC (not pre-registered): does the satellite check survive a terrain (HAND) control?

Why: GFM's Exclusion Mask contains a HAND-based sub-layer (HAND-EM: HAND >= 10 m, HydroSHEDS/SRTM, marked "not
flood-prone"), and the DLR and LIST flood algorithms use HAND to remove false alarms (GFM Product Definition Document
v4.0, 14 Oct 2025, sections 2.2.4, 3.1, 3.2 and 4.4). Flood v2's fluvial zone is itself a HAND threshold (FABDEM HAND
<= 5 m, central). So part of the agreement in docs/archive/05_satellite_check.md could come from both products using terrain
height above drainage, not from flood v2 adding information.

Control: compare like with like in HAND. Same set-up as the pre-registered main run (primary area, JRC GSW > 50 %
removed, flooded on >= 1 day, central variant, five seasons pooled, 2 km block bootstrap, 2,000 resamples, seed 42),
with FABDEM HAND (hand_fabdem_1km2.tif, the HAND flood v2 is built from) in 1 m bins (0-20 m, then > 20 m):
- HAND-stratified enrichment (main post-hoc number): observed flooded cells in the layer / the number expected if,
  within each HAND bin, flooding fell on layer and non-layer land in proportion to their area.
  = sum_h nOL_h / sum_h nO_h * (nDL_h / nD_h) over the informative bins (below). 1 = the layer adds nothing
  beyond HAND.
- HAND-band enrichment: the ordinary enrichment restricted to the HAND bins where the layer covers 5-95 % of the
  observable land (both layer and non-layer land present).
The fluvial zone is a pure HAND threshold, so every HAND bin is all-fluvial or all-not: no HAND-matched control
exists for it and it is reported as not testable.
Verdict rule as in the plan (agrees: estimate > 1 and 2 km lower bound > 1; disagrees: upper bound < 1; else
inconclusive), applied post hoc.
Outputs: data/processed/satellite/satellite_hand_control.csv, satellite_hand_bins.csv.
Contains modified Copernicus Emergency Management Service information 2026.
"""
import numpy as np
import pandas as pd

from src.grid import G30, read
from src.s42_gfm import SEASONS, write_notice
from src.s45_satellite_check import (BLOCKS, FL, LAYERS, N_BOOT, OUT, SEED, areas, block_ids, interval,
                                     season_masks, verdict, water_rules)

HAND_FILE = "hand_fabdem_1km2.tif"
EDGES = np.r_[np.arange(0, 21, 1.0), np.inf]
BAND = (0.05, 0.95)
AREA = "primary (Gwagwalada, Kwali, Abaji, Kuje)"
VARIANT = "central"
GFM_HAND_EM_M = 10.0


# ---------------------------------------------------------------- helpers (tested)
def stratified_enrichment(c):
    """c: (n_bins, 4) counts (nO, nOL, nD, nDL) per HAND bin. Observed / expected flooded cells in the layer."""
    c = np.asarray(c, float)
    nO, nOL, nD, nDL = c.T
    ok = nD > 0
    exp = (nO[ok] * nDL[ok] / nD[ok]).sum()
    return float(nOL[ok].sum() / exp) if exp > 0 else np.nan


def informative_bins(c, band=BAND):
    """Bins where the layer covers band[0]..band[1] of the observable land."""
    c = np.asarray(c, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        share = c[:, 3] / c[:, 2]
    return np.isfinite(share) & (share >= band[0]) & (share <= band[1])


def plain_enrichment(c):
    nO, nOL, nD, nDL = np.asarray(c, float).sum(0)
    return float((nOL / nO) / (nDL / nD)) if nO and nD and nDL else np.nan


def boot(per_block, fn, weights):
    """per_block: (n_bins, 4, n_blocks). fn on the weighted (n_bins, 4) counts of each resample."""
    s = np.einsum("wk,hck->whc", weights, per_block)
    return np.array([fn(x) for x in s])


# ---------------------------------------------------------------- analysis
def counts():
    A, W = areas(), water_rules()
    am = A[AREA]
    land = am & ~W["GSW > 50 % removed"]
    hand = read(FL / HAND_FILE)
    hbin = np.digitize(np.nan_to_num(hand, nan=-1.0), EDGES) - 1  # -1 = no HAND
    nbins = len(EDGES) - 1
    blocks = block_ids(G30.shape, BLOCKS["2km"])
    ab = np.unique(blocks[am])
    pos = np.full(int(blocks.max()) + 1, -1)
    pos[ab] = np.arange(len(ab))
    lay = {name: np.nan_to_num(read(FL / f.format(VARIANT)), nan=0) > 0 for name, f in LAYERS.items()}
    out = {name: np.zeros((nbins, 4, len(ab))) for name in LAYERS}
    no_hand = 0
    for y in SEASONS:
        o, f = season_masks(y)
        obs = (o >= 1) & land
        fl = (f >= 1) & obs
        valid = obs & (hbin >= 0)
        no_hand += int((obs & (hbin < 0)).sum())
        idx = hbin[valid] * len(ab) + pos[blocks[valid]]
        flv = fl[valid]
        n = nbins * len(ab)
        for name, L in lay.items():
            Lv = L[valid]
            for j, m in enumerate((flv, flv & Lv, np.ones_like(flv), Lv)):
                out[name][:, j, :] += np.bincount(idx[m], minlength=n).reshape(nbins, len(ab))
    return out, no_hand


def run():
    per, no_hand = counts()
    nb = next(iter(per.values())).shape[2]
    rng = np.random.default_rng(SEED)
    weights = rng.multinomial(nb, np.full(nb, 1 / nb), size=N_BOOT).astype(float)
    rows, bins = [], []
    for name, pb in per.items():
        c = pb.sum(2)
        inf = informative_bins(c)
        lo_edges = EDGES[:-1][inf]
        band = f"{lo_edges.min():.0f}–{EDGES[1:][inf].max():.0f} m" if inf.any() else "none"
        e_raw = plain_enrichment(c)
        flooded_cells_inf = int(c[inf, 0].sum())
        blocks_inf = int((pb[inf, 0, :].sum(0) > 0).sum())
        if inf.any():
            # informative bins only: an all-layer or no-layer bin adds observed = expected and only dilutes towards 1
            e_st = stratified_enrichment(c[inf])
            st_lo, st_hi = interval(boot(pb[inf], stratified_enrichment, weights))
            e_band = plain_enrichment(c[inf])
            b_lo, b_hi = interval(boot(pb[inf], plain_enrichment, weights))
            v = verdict(e_st, st_lo, st_hi, flooded_cells_inf, blocks_inf)
        else:
            e_st = st_lo = st_hi = e_band = b_lo = b_hi = np.nan
            v = "not testable (the layer is a HAND threshold: no HAND-matched comparison exists)"
        rows.append({"layer": name, "variant": VARIANT, "area": AREA, "enrichment_main_run": e_raw,
                     "hand_stratified_enrichment": e_st, "stratified_boot_lo": st_lo, "stratified_boot_hi": st_hi,
                     "informative_hand_band": band, "flooded_cells_in_band": flooded_cells_inf,
                     "flooded_blocks_in_band": blocks_inf,
                     "observed_land_share_in_band": float(c[inf, 2].sum() / c[:, 2].sum()),
                     "flooded_share_in_band": float(c[inf, 0].sum() / c[:, 0].sum()),
                     "band_enrichment": e_band, "band_boot_lo": b_lo, "band_boot_hi": b_hi,
                     "post_hoc_verdict": v, "observed_cell_seasons_without_hand": no_hand,
                     "observed_land_share_hand_ge_10m": float(c[EDGES[:-1] >= GFM_HAND_EM_M, 2].sum() / c[:, 2].sum())})
        for h in range(len(c)):
            nO, nOL, nD, nDL = c[h]
            bins.append({"layer": name, "hand_from_m": EDGES[h], "hand_to_m": EDGES[h + 1],
                         "observed_cells": int(nD), "observed_in_layer": int(nDL), "flooded_cells": int(nO),
                         "flooded_in_layer": int(nOL),
                         "layer_share_of_observed": nDL / nD if nD else np.nan,
                         "flooded_rate_in_layer": nOL / nDL if nDL else np.nan,
                         "flooded_rate_outside": (nO - nOL) / (nD - nDL) if nD - nDL else np.nan,
                         "informative": bool(inf[h])})
    return pd.DataFrame(rows), pd.DataFrame(bins)


def main():
    res, bins = run()
    res.to_csv(OUT / "satellite_hand_control.csv", index=False)
    bins.to_csv(OUT / "satellite_hand_bins.csv", index=False)
    write_notice()
    pd.set_option("display.width", 250)
    print(res.T.to_string())
    print(bins[bins.layer.str.startswith("flood v2")].to_string())


if __name__ == "__main__":
    main()

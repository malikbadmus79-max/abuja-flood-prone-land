"""Phase 4c / 5: facility heat and flood tests that allow for spatial clustering (second peer review).

Phase 5 adds the same block test to the Phase 3 facility FLOOD tests (flood cell = flood score v2 >= 0.5; direction
consistent over low / central / high; every facility of the group is tested, as in Phase 3, against the flood share of
the unit's settled cells; one BH family for flood, separate from heat). Output: exposure_facilities_flood_block.csv.
Each hazard uses its own generator seeded 42, so the heat results are those of Phase 4c.

The Phase 3b heat test (src/s28_exposure.py, facility_baseline) treats every facility as an independent draw from the
settled cells (exact binomial test). Facilities cluster, and heat hotspots are spatially clustered too, so that test
overstates the evidence. Here, for the same units (FCT and councils) and groups:

1. Spatial block randomisation (2 km blocks on the 100 m grid, the block size used for the growth bootstrap in Phase 3b).
   Under the null, each block's facilities move together to another block of the same unit, drawn with probability
   proportional to its settled cells, and land on random settled cells there. So the null keeps how many facilities sit
   together; p-values are two-sided (distance from the null mean), 5,000 draws, seed 42.
2. A baseline matched on built density: the hot share expected for the facilities if each sat on a random settled cell
   of the same built-density decile (GHS-BUILT-S 2020 share of the cell; deciles of the FCT's settled cells), in the
   same unit. Tested with the same block randomisation; a moved facility lands on a settled cell of its own decile in
   the target block (or, if the block has none, takes the unit-wide hot share of its decile).
Only facilities in settled cells are tested (as in Phase 3b: only settled cells can be hotspots).
q-values: Benjamini-Hochberg over every test in this table (both baselines, all units and groups).
Status: 'finding' = direction consistent over top 10 / 20 / 30 % and q < 0.05; n < 30 = indicative only.
Output: data/processed/exposure_facilities_heat_block.csv.
"""
import numpy as np
import pandas as pd

from src.config import INTERIM, PROCESSED
from src.grid import G100, read
from src.s28_exposure import (HEAT_P, SCORE_MIN, VARIANTS, bh_qvalues, cell_index, direction, layers, load_facilities,
                               tag_facilities)

BLOCK_M = 2000.0
N_PERM = 5000
SEED = 42
N_DECILES = 10
GROUPS = ["all schools", "all health facilities", "school: primary", "school: secondary", "health: primary",
          "health: secondary", "health: tertiary"]
KIND = {"all schools": "school", "all health facilities": "health"}
OUT = PROCESSED / "exposure_facilities_heat_block.csv"
OUT_FLOOD = PROCESSED / "exposure_facilities_flood_block.csv"


# ---------------------------------------------------------------- helpers (tested)
def block_ids(shape, res=G100.res, block_m=BLOCK_M):
    """Block id of every cell: (row // k) * n_block_cols + col // k, k = block_m / res."""
    k = int(round(block_m / res))
    rr, cc = np.indices(shape)
    ncols = -(-shape[1] // k)
    return (rr // k) * ncols + cc // k


def decile_of(values, where, n=N_DECILES):
    """Decile class (0..n-1) of every cell, with edges from the values on `where` cells."""
    edges = np.quantile(values[where], np.linspace(0, 1, n + 1)[1:-1])
    return np.searchsorted(edges, values, side="right")


def block_null(fac_block, fac_class, cell_block, cell_class, cell_hot, n_perm, rng, n_classes=1):
    """Null distribution of the hot share of the facilities under block randomisation.

    fac_block / fac_class: block id and class of each facility (class 0 for all = unmatched baseline);
    cell_block / cell_class / cell_hot: the same for every settled cell of the unit.
    Returns (null shares, expected share of the facilities under the unit-wide class shares)."""
    blocks, cb = np.unique(cell_block, return_inverse=True)
    S = np.zeros((len(blocks), n_classes))
    H = np.zeros((len(blocks), n_classes))
    np.add.at(S, (cb, cell_class), 1)
    np.add.at(H, (cb, cell_class), cell_hot)
    unit_h = H.sum(0) / np.maximum(S.sum(0), 1)
    h = np.where(S > 0, H / np.maximum(S, 1), unit_h)  # block x class hot share (unit-wide if the block has none)
    src, fb = np.unique(fac_block, return_inverse=True)
    n = np.zeros((len(src), n_classes), int)
    np.add.at(n, (fb, fac_class), 1)
    p = S.sum(1) / S.sum()
    tgt = rng.choice(len(blocks), size=(n_perm, len(src)), p=p)
    hot = rng.binomial(n[None, :, :], h[tgt])  # perm x source block x class
    expected = float((n.sum(0) * unit_h).sum() / n.sum())
    return hot.sum(axis=(1, 2)) / n.sum(), expected


def two_sided_p(obs, null):
    m = null.mean()
    return float((1 + np.sum(np.abs(null - m) >= abs(obs - m) - 1e-12)) / (1 + len(null)))


def status(consistent, q, n, n_min=30, alpha=0.05):
    if n < n_min:
        return f"indicative only (n < {n_min})"
    return "finding" if (consistent and q < alpha) else "no finding"


# ---------------------------------------------------------------- analysis
HAZARDS = {
    # name: (variant keys, main key, facility flag column, settled cells only?, output, Phase 3b q / status columns)
    "heat": (HEAT_P, 20, "heat_top{}", True, OUT, ("heat_q", "heat_status")),
    "flood": (VARIANTS, "central", "flood_{}", False, OUT_FLOOD, ("flood_q", "flood_status")),
}


def hazard_cells(L, hazard, key):
    """Boolean raster of the hazard cells for one variant (heat hotspot / flood score >= 0.5)."""
    return L["hot"][key] if hazard == "heat" else (L["fs"][key] >= SCORE_MIN)


def block_tests(L, fac, hazard, blk, dec, settled):
    """Block-randomisation tests for one hazard, every unit and group (one BH family per hazard)."""
    keys, main_key, flag, settled_only, out, (qcol, scol) = HAZARDS[hazard]
    rng = np.random.default_rng(SEED)
    units = [("FCT", settled)] + [(u, settled & (L["cr"] == i)) for i, u in sorted(L["ids"].items())]
    nlab = "n_in_settled_cell" if settled_only else "n"
    rows = []
    for unit, um in units:
        cells = np.nonzero(um)
        for g in GROUPS:
            m = (fac.kind == KIND[g]) if g in KIND else (fac.group == g)
            sel = m & ((fac.council == unit) if unit != "FCT" else True)
            if settled_only:
                sel = sel & fac.settled_cell
            f = fac[sel]
            if not len(f):
                continue
            r = {"unit": unit, "group": g, nlab: len(f)}
            obs, exp_s, exp_d = [], [], []
            for k in keys:
                hot = hazard_cells(L, hazard, k)[cells].astype(int)
                obs.append(float(f[flag.format(k)].mean()))
                exp_s.append(float(hot.mean()))
                _, e = block_null(f.block.to_numpy(), f.decile.to_numpy(), blk[cells], dec[cells], hot, 1, rng, N_DECILES)
                exp_d.append(e)
            i = list(keys).index(main_key)
            hot_m = hazard_cells(L, hazard, main_key)[cells].astype(int)
            ns, _ = block_null(f.block.to_numpy(), np.zeros(len(f), int), blk[cells], np.zeros(len(hot_m), int), hot_m,
                               N_PERM, rng)
            nd, _ = block_null(f.block.to_numpy(), f.decile.to_numpy(), blk[cells], dec[cells], hot_m, N_PERM, rng, N_DECILES)
            tag = "top20" if hazard == "heat" else "central"
            r |= {f"{hazard}_share_{tag}": obs[i], f"settled_{hazard}_share_{tag}": exp_s[i],
                  f"density_matched_share_{tag}": exp_d[i],
                  "ratio_vs_settled": obs[i] / exp_s[i] if exp_s[i] else np.nan,
                  "ratio_vs_density_matched": obs[i] / exp_d[i] if exp_d[i] else np.nan,
                  "direction_vs_settled": direction(obs, exp_s), "direction_vs_density_matched": direction(obs, exp_d),
                  "null_settled_p2_5": float(np.percentile(ns, 2.5)), "null_settled_p97_5": float(np.percentile(ns, 97.5)),
                  "null_density_p2_5": float(np.percentile(nd, 2.5)), "null_density_p97_5": float(np.percentile(nd, 97.5)),
                  "p_block_vs_settled": two_sided_p(obs[i], ns), "p_block_vs_density_matched": two_sided_p(obs[i], nd),
                  "blocks_with_facilities": int(f.block.nunique())}
            rows.append(r)
    df = pd.DataFrame(rows)
    q = bh_qvalues(np.r_[df.p_block_vs_settled, df.p_block_vs_density_matched])
    df["q_block_vs_settled"], df["q_block_vs_density_matched"] = q[:len(df)], q[len(df):]
    df["tests_in_family"] = len(q)
    for b in ("settled", "density_matched"):
        df[f"status_vs_{b}"] = [status(d != "mixed", qq, n) for d, qq, n in
                                zip(df[f"direction_vs_{b}"], df[f"q_block_vs_{b}"], df[nlab])]
    # the Phase 3b binomial q-values, for comparison
    old = pd.read_csv(PROCESSED / "exposure_facilities_baseline.csv")[["unit", "group", qcol, scol]]
    df = df.merge(old.rename(columns={qcol: "q_binomial_phase3b", scol: "status_binomial_phase3b"}),
                  on=["unit", "group"], how="left")
    df.to_csv(out, index=False)
    return df


def main():
    L = layers()
    fac, _, _ = load_facilities()
    fac = tag_facilities(fac, L)
    built = np.clip(np.nan_to_num(read(INTERIM / "growth" / "built_m2_2020_g100.tif")) / 1e4, 0, 1)
    settled = L["settled"] & L["fct"]
    dec = decile_of(built, settled)
    blk = block_ids(settled.shape)
    row, col, _ = cell_index(fac.geometry.x.to_numpy(), fac.geometry.y.to_numpy(), G100)
    fac["block"], fac["decile"] = blk[row, col], dec[row, col]
    pd.set_option("display.width", 250)
    for hz in HAZARDS:
        df = block_tests(L, fac, hz, blk, dec, settled)
        print(hz)
        print(df[["unit", "group", df.columns[2], "ratio_vs_settled", "ratio_vs_density_matched", "q_binomial_phase3b",
                  "q_block_vs_settled", "q_block_vs_density_matched", "status_vs_settled", "status_vs_density_matched",
                  "status_binomial_phase3b"]].round(3).to_string())


if __name__ == "__main__":
    main()

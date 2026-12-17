"""Phase 1A (4-5): Aqueduct river-flood overlay and flood scores (0-1) on the 100 m grid.

River-flood overlay (WRI Aqueduct Floods v2, riverine, RP100):
  baseline  : historical (WATCH 1980) depth > 0
  2050 RCP4.5 / RCP8.5 : per-cell MEDIAN depth across the 5 GCMs, > 0
  Aqueduct 30" cells are mapped to G100 by nearest neighbour (each ~1 km cell becomes ~85 x 100 m cells).
Flood score per variant v in {low, central, high}:
  share of 30 m cells inside the 100 m cell that are flood-prone (HAND zone v; area-weighted 'average'),
  set to 1 where the Aqueduct overlay is wet.  Saved for each overlay (baseline = headline; 2050 variants for
  sensitivity).
  100 m cells inside the FCT with no HAND value at all are filled from the nearest valid cell (count printed and
  reported in docs/archive/01_hazards.md).
Outputs: data/interim/flood/aqueduct_rp100_{baseline,2050rcp45,2050rcp85}_g100.tif,
         flood_share_{v}_g100.tif, flood_score_{v}[_2050rcp45|_2050rcp85]_g100.tif
"""
import numpy as np
from scipy import ndimage
from rasterio.enums import Resampling

from src.config import INTERIM
from src.grid import G30, G100, aggregate_share, fct_mask, read, to_grid, write

FL = INTERIM / "flood"
AQ = INTERIM / "aqueduct"
GCMS = ["0000GFDL-ESM2M", "0000HadGEM2-ES", "00IPSL-CM5A-LR", "MIROC-ESM-CHEM", "00000NorESM1-M"]


def aqueduct_overlays():
    out = {}
    base = to_grid(AQ / "inunriver_historical_000000000WATCH_1980_rp00100_fct.tif", G100, Resampling.nearest)
    out["baseline"] = np.where(np.isfinite(base), (base > 0).astype("float32"), np.nan)
    for scen, tag in (("rcp4p5", "2050rcp45"), ("rcp8p5", "2050rcp85")):
        files = sorted(AQ.glob(f"inunriver_{scen}_*_2050_rp00100_fct.tif"))
        assert len(files) == 5, files
        stack = np.stack([to_grid(f, G100, Resampling.nearest) for f in files])
        with np.errstate(all="ignore"):
            med = np.nanmedian(stack, axis=0)
        out[tag] = np.where(np.isfinite(med), (med > 0).astype("float32"), np.nan)
    for tag, a in out.items():
        write(FL / f"aqueduct_rp100_{tag}_g100.tif", a, G100,
              tags={"definition": f"Aqueduct riverine RP100 {tag} depth > 0 (2050: median of 5 GCMs)"})
    return out


def main():
    fct = fct_mask(G100)
    aq = aqueduct_overlays()
    for v in ("low", "central", "high"):
        z = read(FL / f"flood_zone_{v}_g30.tif").astype("float32")
        z[z == 255] = np.nan
        share = aggregate_share(z, G30, G100)
        # A few 100 m cells have no HAND at all (flow paths that never reach a stream cell, ~0.02 % of FCT 30 m cells);
        # inside the FCT these are filled from the nearest valid cell and counted.
        gaps = np.isnan(share) & fct
        if gaps.any():
            idx = ndimage.distance_transform_edt(np.isnan(share), return_distances=False, return_indices=True)
            share = np.where(gaps, share[tuple(idx)], share).astype("float32")
        print(v, "100 m cells filled inside FCT:", int(gaps.sum()))
        write(FL / f"flood_share_{v}_g100.tif", share, G100, tags={"definition": f"share of 30 m cells in HAND zone '{v}'"})
        for tag, a in aq.items():
            score = np.where(np.nan_to_num(a) == 1, 1.0, share).astype("float32")
            suffix = "" if tag == "baseline" else f"_{tag}"
            write(FL / f"flood_score_{v}{suffix}_g100.tif", score, G100,
                  tags={"definition": f"max(HAND '{v}' share, Aqueduct RP100 {tag} wet)", "range": "0-1"})
        print(v, "mean score in FCT:", round(float(np.nanmean(read(FL / f'flood_score_{v}_g100.tif')[fct])), 4),
              "NaN in FCT:", int(np.isnan(read(FL / f"flood_score_{v}_g100.tif")[fct]).sum()))
    for tag, a in aq.items():
        print("Aqueduct", tag, "wet share of FCT:", round(float(np.nanmean(a[fct])), 4))


if __name__ == "__main__":
    main()

"""Phase 5 steps 3-4: split of the change in people on flood-prone terrain, and planned city vs satellite towns.

Flood-prone terrain = the flood v2 screening layer (frozen; read only). People on it = sum(pop x flood score), as Phase 2.

3. EXPOSURE SPLIT. People on flood-prone terrain F = P x s (P = population, s = share of it on flood-prone terrain).
   The change F1 - F0 is split exactly into two parts (symmetric / Shapley split, no residual):
     growth part = (P1 - P0) x (s0 + s1) / 2   (more people, at the average share)
     shift part  = (s1 - s0) x (P0 + P1) / 2   (a change in WHERE people live, at the average population)
   Periods: GHS-POP 1985 -> 2025 (main; GHS-POP is the only product with 1985) and, for both products, 2020 -> 2025
   (WorldPop R2025A has 2020 and 2025 only). Flood variants low / central / high.
   Classes (decided before the numbers were looked at), from the shift part as a % of the change, in every variant:
     "mostly growth"                                 |shift| < 20 % of the change in every flood variant
     "meaningful shift towards flood-prone terrain"  shift >= +20 % in every variant
     "meaningful shift away from flood-prone terrain" shift <= -20 % in every variant
     "mixed across variants"                         anything else (including a change near zero)
4. PLANNED CITY vs SATELLITE TOWNS. Units: (i) the Federal Capital City = FCC-A of Phase 2 (GRID3 wards City Center 1,
   Garki 1, Wuse, Gwarinpa); (ii) the rest of AMAC; (iii) each other council. Per unit:
   - growth ratio (share of new built-up land on flood-prone terrain / share of the reference land), c.1986 -> 2025 as
     one period and per era: all land (Phase 2) and developable land (slope < 15 %, Phase 3b), 10 % / central, range over
     3 built-up thresholds x 3 flood variants, and a 2 km block bootstrap (2,000 draws, seed 42) of the developable ratio;
   - people on flood-prone terrain 2025 (count and share; GHS-POP and WorldPop; low-high range);
   - relative heat: share of settled land and of people in the heat hotspots (top 20 % of settled FCT cells), original
     and elevation-adjusted (Phase 3b sensitivity check); hotspots are relative to the FCT's settled land.
Outputs: data/processed/exposure_split.csv, exposure_split_summary.csv, towns_comparison.csv, towns_growth_eras.csv.
"""
import numpy as np
import pandas as pd

from src.config import INTERIM, PROCESSED
from src.grid import G100, read
from src.s25_growth import ERAS, THR, VARIANTS, built_m2, era_label
from src.s28_exposure import layers
from src.s38_growth_variants import block_bootstrap, denominators, ratio, static_masks

FCC_WARDS = ("City Center 1", "Garki 1", "Wuse", "Gwarinpa")
SHIFT_BAND = 0.20
POP_CSV = PROCESSED / "growth_population_in_flood.csv"
PERIODS = [("GHS-POP (low)", 1985, 2025), ("GHS-POP (low)", 2020, 2025), ("WorldPop R2025A (high)", 2020, 2025)]
FULL = (1985, 2025)
HV2B = INTERIM / "heat" / "v2b"


# ---------------------------------------------------------------- helpers (tested)
def split_change(p0, s0, p1, s1):
    """Exact two-part split of the change in p x s: (growth part, shift part, total change)."""
    growth = (p1 - p0) * (s0 + s1) / 2
    shift = (s1 - s0) * (p0 + p1) / 2
    return growth, shift, p1 * s1 - p0 * s0


def split_class(shift_shares, band=SHIFT_BAND):
    """Class from the shift part as a share of the change, one value per flood variant."""
    v = np.asarray(shift_shares, float)
    if not len(v) or not np.all(np.isfinite(v)):
        return "mixed across variants"
    if np.all(np.abs(v) < band):
        return "mostly growth"
    if np.all(v >= band):
        return "meaningful shift towards flood-prone terrain"
    if np.all(v <= -band):
        return "meaningful shift away from flood-prone terrain"
    return "mixed across variants"


def safe_share(part, total):
    return part / total if total else np.nan


# ---------------------------------------------------------------- 3. exposure split
def exposure_split(pop=None):
    pop = pd.read_csv(POP_CSV) if pop is None else pop
    rows = []
    for prod, a, b in PERIODS:
        for unit, g in pop[pop["product"] == prod].groupby("unit", sort=False):
            g = g.set_index("year")
            if a not in g.index or b not in g.index:
                continue
            for v in VARIANTS:
                p0, p1 = float(g.loc[a, "population"]), float(g.loc[b, "population"])
                s0, s1 = float(g.loc[a, f"pop_in_flood_{v}"]) / p0, float(g.loc[b, f"pop_in_flood_{v}"]) / p1
                gr, sh, tot = split_change(p0, s0, p1, s1)
                rows.append({"unit": unit, "product": prod, "start": a, "end": b, "flood_variant": v,
                             "pop_start": round(p0), "pop_end": round(p1), "share_start": round(s0, 4),
                             "share_end": round(s1, 4), "on_flood_terrain_start": round(p0 * s0),
                             "on_flood_terrain_end": round(p1 * s1), "change": round(tot), "growth_part": round(gr),
                             "shift_part": round(sh), "shift_pct_of_change": round(100 * safe_share(sh, tot), 1)})
    df = pd.DataFrame(rows)
    summ = []
    for (u, prod, a, b), g in df.groupby(["unit", "product", "start", "end"], sort=False):
        c = g.set_index("flood_variant")
        sh = (c.shift_part / c.change.replace(0, np.nan)).reindex(VARIANTS)
        summ.append({"unit": u, "product": prod, "period": f"{a}–{b}", "change_central": int(c.loc["central", "change"]),
                     "growth_part_central": int(c.loc["central", "growth_part"]),
                     "shift_part_central": int(c.loc["central", "shift_part"]),
                     "shift_pct_central": float(c.loc["central", "shift_pct_of_change"]),
                     "shift_pct_min": round(100 * float(sh.min()), 1), "shift_pct_max": round(100 * float(sh.max()), 1),
                     "share_start_central": float(c.loc["central", "share_start"]),
                     "share_end_central": float(c.loc["central", "share_end"]),
                     "class": split_class(sh.to_numpy())})
    s = pd.DataFrame(summ)
    df.to_csv(PROCESSED / "exposure_split.csv", index=False)
    s.to_csv(PROCESSED / "exposure_split_summary.csv", index=False)
    return df, s


# ---------------------------------------------------------------- 4. planned city vs satellite towns
def town_units(L):
    fct = L["fct"]
    w = L["wards"]
    fcc_ids = w[w.ward.isin(FCC_WARDS)].ward_id.to_numpy()
    assert len(fcc_ids) == len(FCC_WARDS)
    fcc = np.isin(L["wr"], fcc_ids) & fct
    amac_id = next(i for i, n in L["ids"].items() if n == "AMAC")
    out = [("Federal Capital City (FCC-A)", "planned core", fcc),
           ("Rest of AMAC", "AMAC outside the planned core", (L["cr"] == amac_id) & fct & ~fcc)]
    out += [(n, "council", (L["cr"] == i) & fct) for i, n in sorted(L["ids"].items(), key=lambda t: t[1]) if n != "AMAC"]
    return out


def unit_areas_km2():
    """Polygon areas (km², clipped to the FCT) of the town units: one value per unit, as in Phase 2 (FCC-A 334.2 km²).
    Phase 5b: replaces the 100 m cell count, which differed slightly by rasterisation (FCC-A 335.4 km²)."""
    import geopandas as gpd
    from src.config import CRS_METRIC, FCT_BOUNDARY, FCT_COUNCILS, FCT_WARDS
    fct = gpd.read_file(FCT_BOUNDARY).to_crs(CRS_METRIC).union_all()
    w = gpd.read_file(FCT_WARDS).to_crs(CRS_METRIC)
    fcc = w[w.ward.isin(FCC_WARDS)].union_all().intersection(fct)
    c = gpd.read_file(FCT_COUNCILS).to_crs(CRS_METRIC)
    c["unit"] = c["shapeName"].replace({"Municipal Area Council": "AMAC"})
    area = {r.unit: r.geometry.intersection(fct).area / 1e6 for r in c.itertuples()}
    out = {"Federal Capital City (FCC-A)": fcc.area / 1e6, "Rest of AMAC": area.pop("AMAC") - fcc.area / 1e6}
    return {k: round(v, 1) for k, v in (out | area).items()}


def update_areas():
    """Rewrite only the area column of towns_comparison.csv (no re-run of the growth tests)."""
    t = pd.read_csv(PROCESSED / "towns_comparison.csv")
    t["area_km2"] = t.unit.map(unit_areas_km2())
    assert t.area_km2.notna().all()
    t.to_csv(PROCESSED / "towns_comparison.csv", index=False)
    return t


def growth_for_unit(m, built, masks, fs, block_cells):
    """Growth ratios for one unit: whole period and eras (10 % / central), ranges over 9 combinations."""
    slope, water, prot = masks
    res = {}
    periods = [FULL] + list(ERAS)
    for a, b in periods:
        tag = "c.1986–2025" if (a, b) == FULL else era_label(a, b)
        vals = {"all land": [], "developable": []}
        central = {}
        for tname, t in THR.items():
            new_all = (built[b] >= t) & (built[a] < t) & m
            den_dev = denominators(built[a], t, slope, water, prot)["developable, slope < 15 %"] & m
            new_dev = new_all & den_dev
            for v in VARIANTS:
                r_all, r_dev = ratio(fs[v], new_all, m), ratio(fs[v], new_dev, den_dev)
                vals["all land"].append(r_all)
                vals["developable"].append(r_dev)
                if tname == "10%" and v == "central":
                    central = {"all land": r_all, "developable": r_dev, "new_km2": new_all.sum() * 0.01,
                               "new_dev_km2": new_dev.sum() * 0.01}
                    if (a, b) == FULL:
                        lo, hi = block_bootstrap(fs[v], new_dev, den_dev, m, block_cells)
                        central |= {"boot_lo": lo, "boot_hi": hi}
        res[tag] = (central, {k: (np.nanmin(x), np.nanmax(x)) for k, x in vals.items()})
    return res


def towns(L=None):
    L = layers() if L is None else L
    slope, water, prot, _ = static_masks()
    built = {y: built_m2(y) for y in sorted({e for era in ERAS for e in era})}
    fs = L["fs"]
    hot_o = L["hot"][20]
    hot_e = read(HV2B / "hotspot_elevadj_top20.tif") == 1
    rows, eras = [], []
    areas = unit_areas_km2()
    for name, kind, m in town_units(L):
        g = growth_for_unit(m, built, (slope, water, prot), fs, int(2000 / G100.res))
        c, rng = g["c.1986–2025"]
        r = {"unit": name, "kind": kind, "area_km2": areas[name],
             "new_built_km2_1986_2025": round(c["new_km2"], 1),
             "growth_ratio_all_land": round(c["all land"], 3),
             "growth_ratio_all_land_range": f"{rng['all land'][0]:.2f}–{rng['all land'][1]:.2f}",
             "growth_ratio_developable": round(c["developable"], 3),
             "growth_ratio_developable_range": f"{rng['developable'][0]:.2f}–{rng['developable'][1]:.2f}",
             "developable_boot2km": f"{c['boot_lo']:.2f}–{c['boot_hi']:.2f}",
             "developable_boot_excludes_1": bool(c["boot_lo"] > 1 or c["boot_hi"] < 1)}
        s = L["settled"] & m
        for prod, pop in L["pops"].items():
            tag = "ghs" if prod.startswith("GHS") else "wp"
            tot = float(pop[m].sum())
            on = {v: float((pop * fs[v])[m].sum()) for v in VARIANTS}
            r |= {f"pop_2025_{tag}": round(tot), f"on_flood_terrain_{tag}": round(on["central"]),
                  f"on_flood_terrain_{tag}_range": f"{on['low']:,.0f}–{on['high']:,.0f}",
                  f"share_on_flood_terrain_{tag}": round(on["central"] / tot, 4),
                  f"share_on_flood_terrain_{tag}_range": f"{on['low'] / tot:.3f}–{on['high'] / tot:.3f}",
                  f"people_in_hotspot_share_{tag}": round(float(pop[hot_o & m].sum()) / tot, 4),
                  f"people_in_hotspot_elevadj_share_{tag}": round(float(pop[hot_e & m].sum()) / tot, 4)}
        r |= {"settled_km2": round(s.sum() * 0.01, 1),
              "settled_in_hotspot_share": round(float((hot_o & s).sum() / max(s.sum(), 1)), 4),
              "settled_in_hotspot_elevadj_share": round(float((hot_e & s).sum() / max(s.sum(), 1)), 4)}
        rows.append(r)
        for era, (ce, re_) in g.items():
            eras.append({"unit": name, "period": era, "new_built_km2": round(ce["new_km2"], 2),
                         "ratio_all_land": round(ce["all land"], 3), "ratio_developable": round(ce["developable"], 3),
                         "range_all_land": f"{re_['all land'][0]:.2f}–{re_['all land'][1]:.2f}",
                         "range_developable": f"{re_['developable'][0]:.2f}–{re_['developable'][1]:.2f}"})
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "towns_comparison.csv", index=False)
    e = pd.DataFrame(eras)
    e.to_csv(PROCESSED / "towns_growth_eras.csv", index=False)
    return df, e


def main():
    pd.set_option("display.width", 250)
    _, s = exposure_split()
    print(s.to_string())
    t, e = towns()
    print(t.T.to_string())
    print(e.to_string())


if __name__ == "__main__":
    main()

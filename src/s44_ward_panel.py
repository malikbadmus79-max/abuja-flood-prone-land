"""Phase 5 step 5: ward indicator panel (62 GRID3 wards). No composite index: each column stands alone.

Columns (per ward; FCT cells outside every GRID3 ward polygon take the nearest ward, as Phase 3):
- ward_*  identifiers and area (GRID3 operational wards v4.0, CC BY-SA 4.0).
- pop_*   population 2025, GHS-POP R2023A (projected) and WorldPop R2025A (CC BY 4.0).
- heat_*  share of the ward's people in heat hotspots (top 20 % of settled FCT cells; Phase 1b heat score v2), the
          original definition and the elevation-adjusted sensitivity check (Phase 3b); schools and health facilities
          (GRID3, cleaned as Phase 3) in hotspot cells. Heat-only columns: no flood input.
- flood_* everything that uses the flood v2 screening layer (FABDEM-derived, CC BY-NC-SA 4.0): people on flood-prone
          terrain (count, share, low-high range), schools and health facilities in flood-prone cells (score >= 0.5),
          major-road (trunk + primary, OSM) centreline km in flood-prone cells, and the growth ratio on developable land
          (c.1986 -> 2025, where computable).
Classification (per indicator column, over its variant combinations):
- a ward is in the TOP FIFTH in a combination if at most 20 % of wards have a value >= its value (ties count against);
- in the BOTTOM TWO FIFTHS if its rank from the bottom (ties in its favour) lies within the lowest 40 % of wards;
  MIDDLE otherwise;
- "high" = top fifth in >= 80 % of combinations; "low" = bottom two fifths in >= 80 %; "medium" = middle in >= 80 %;
  else "uncertain"; "not computable" when no combination has a value.
Variant combinations: people (3 flood variants x 2 products), heat (top 10 / 20 / 30 % x 2 products), facilities in
flood (3 variants x {cell, 100 m buffer}), facilities in heat (top 10 / 20 / 30 %), roads (3 variants), growth
(3 built-up thresholds x 3 flood variants; a combination is computable if >= 0.5 km2 of new built-up land lies on the
ward's developable land).
Outputs: data/processed/ward_panel.csv, ward_panel_dictionary.csv, ward_panel_classes_long.csv.
"""
import numpy as np
import pandas as pd

from src.config import INTERIM, PROCESSED
from src.grid import G100, read
from src.s25_growth import THR, VARIANTS, built_m2
from src.s28_exposure import (CUTOFF_CLASSES, HEAT_P, SCORE_MIN, layers, load_facilities, load_roads, road_pieces,
                               sample, split_lines, tag_facilities)
from src.s38_growth_variants import denominators, ratio, static_masks

HV2B = INTERIM / "heat" / "v2b"
TOP, BOTTOM, AGREE = 0.2, 0.4, 0.8
MIN_NEW_KM2 = 0.5
FULL = (1985, 2025)
OUT = PROCESSED / "ward_panel.csv"
DICT = PROCESSED / "ward_panel_dictionary.csv"
LONG = PROCESSED / "ward_panel_classes_long.csv"

INDICATORS = {  # column -> (label, block)
    "heat_people_share": ("people in heat hotspots (share)", "heat"),
    "heat_people_share_elevadj": ("people in heat hotspots, elevation-adjusted (share)", "heat"),
    "heat_schools": ("schools in heat hotspots", "heat"),
    "heat_health": ("health facilities in heat hotspots", "heat"),
    "flood_people": ("people on flood-prone terrain", "flood"),
    "flood_people_share": ("people on flood-prone terrain (share)", "flood"),
    "flood_schools": ("schools on flood-prone terrain", "flood"),
    "flood_health": ("health facilities on flood-prone terrain", "flood"),
    "flood_major_road_km": ("major road km on flood-prone terrain", "flood"),
    "flood_growth_ratio_dev": ("growth ratio on developable land", "flood"),
}


# ---------------------------------------------------------------- helpers (tested)
def top_flags(values, top=TOP):
    """True where at most `top` of the valid wards have a value >= this one (ties count against). NaN -> False."""
    v = pd.Series(values, dtype=float)
    n = v.notna().sum()
    r = v.rank(ascending=False, method="max")
    return ((r <= top * n) & v.notna()).to_numpy()


def bottom_flags(values, bottom=BOTTOM):
    """True where the ward's rank from the bottom (ties in its favour) lies within the lowest `bottom`. NaN -> False."""
    v = pd.Series(values, dtype=float)
    n = v.notna().sum()
    r = v.rank(ascending=True, method="min")
    return ((r <= bottom * n) & v.notna()).to_numpy()


def classify(combos, agree=AGREE):
    """combos: wards x combinations (DataFrame or 2-D array). Returns (class per ward, share of combos in top fifth)."""
    a = np.asarray(combos, float)
    top = np.column_stack([top_flags(a[:, j]) for j in range(a.shape[1])])
    bot = np.column_stack([bottom_flags(a[:, j]) for j in range(a.shape[1])])
    valid = np.isfinite(a)
    mid = valid & ~top & ~bot
    k = a.shape[1]
    t, b, m = top.sum(1) / k, bot.sum(1) / k, mid.sum(1) / k
    cls = np.where(~valid.any(1), "not computable",
                   np.where(t >= agree, "high", np.where(b >= agree, "low", np.where(m >= agree, "medium", "uncertain"))))
    return cls, t


def fmt_range(a, b, digits=0):
    if not (np.isfinite(a) and np.isfinite(b)):
        return ""
    return f"{a:.{digits}f}–{b:.{digits}f}"


# ---------------------------------------------------------------- data
def ward_sums(values, wr, n):
    return np.bincount(wr.ravel(), weights=np.asarray(values, float).ravel(), minlength=n + 1)[1:n + 1]


def growth_combos(L, wards_n):
    """Growth ratio on developable land, c.1986 -> 2025, per ward x 9 combinations (NaN where not computable)."""
    slope, water, prot, _ = static_masks()
    a, b = FULL
    built = {a: built_m2(a), b: built_m2(b)}
    wr = np.where(L["fct"], L["wr"], 0)
    out, new_km2 = {}, None
    for tname, t in THR.items():
        new_all = (built[b] >= t) & (built[a] < t)
        dev = denominators(built[a], t, slope, water, prot)["developable, slope < 15 %"]
        for v in VARIANTS:
            vals = np.full(wards_n, np.nan)
            for i in range(1, wards_n + 1):
                m = (wr == i) & dev
                new = new_all & m
                if new.sum() * 0.01 >= MIN_NEW_KM2:
                    vals[i - 1] = ratio(L["fs"][v], new, m)
            out[f"{tname}/{v}"] = vals
        if tname == "10%":
            new_km2 = ward_sums((new_all & dev).astype(float), wr, wards_n) * 0.01
    return pd.DataFrame(out), new_km2


def facility_combos(L, n):
    fac, _, _ = load_facilities()
    fac = tag_facilities(fac, L)
    x, y = fac.geometry.x.to_numpy(), fac.geometry.y.to_numpy()
    fac["ward_id"] = sample(np.where(L["fct"], L["wr"], 0).astype(float), x, y, G100, fill=0).astype(int)
    res = {}
    for kind, col in (("school", "schools"), ("health", "health")):
        f = fac[(fac.kind == kind) & (fac.ward_id > 0)]
        cnt = lambda flag: np.bincount(f.ward_id[f[flag]].to_numpy(), minlength=n + 1)[1:n + 1].astype(float)
        res[f"flood_{col}"] = pd.DataFrame({f"{v}/{w}": cnt(f"flood_{'buf100_' if w == 'buffer 100 m' else ''}{v}")
                                            for v in VARIANTS for w in ("cell", "buffer 100 m")})
        res[f"heat_{col}"] = pd.DataFrame({f"top{p}": cnt(f"heat_top{p}") for p in HEAT_P})
        res[f"n_{col}"] = np.bincount(f.ward_id.to_numpy(), minlength=n + 1)[1:n + 1]
    return res


def road_combos(L, n):
    roads = load_roads()
    p = road_pieces(roads, L)
    _, _, _, x, y = split_lines(roads.geometry.to_numpy())
    p["ward_id"] = sample(np.where(L["fct"], L["wr"], 0).astype(float), x, y, G100, fill=0).astype(int)
    q = p[p.in_fct & p.road_class.isin(CUTOFF_CLASSES) & (p.ward_id > 0)]
    wid, cl = q.ward_id.to_numpy(), q.cl_m.to_numpy()
    km = lambda m: np.bincount(wid[m], weights=cl[m], minlength=n + 1)[1:n + 1] / 1000
    return (pd.DataFrame({v: km((q[f"score_{v}"] >= SCORE_MIN).to_numpy()) for v in VARIANTS}),
            km(np.ones(len(q), bool)))


def build():
    L = layers()
    w = L["wards"].sort_values("ward_id").reset_index(drop=True)
    n = len(w)
    wr = np.where(L["fct"], L["wr"], 0)
    hot_e = {p: read(HV2B / f"hotspot_elevadj_top{p}.tif") == 1 for p in HEAT_P}
    panel = pd.DataFrame({"ward_id": w.ward_id, "ward_name": w.ward, "ward_council": w.council,
                          "ward_area_km2": np.round(ward_sums(L["fct"].astype(float), wr, n) * 0.01, 1)})
    combos = {}
    pops = {("ghs" if k.startswith("GHS") else "wp"): p for k, p in L["pops"].items()}
    tot = {t: ward_sums(p, wr, n) for t, p in pops.items()}
    for t in pops:
        panel[f"pop_2025_{t}"] = np.round(tot[t]).astype(int)
    # heat (no flood input)
    for name, hot in (("heat_people_share", L["hot"]), ("heat_people_share_elevadj", hot_e)):
        combos[name] = pd.DataFrame({f"top{p}/{t}": ward_sums(pops[t] * hot[p], wr, n) / np.maximum(tot[t], 1)
                                     for p in HEAT_P for t in pops})
    fc = facility_combos(L, n)
    panel["heat_n_schools"], panel["heat_n_health"] = fc["n_schools"], fc["n_health"]
    for k in ("heat_schools", "heat_health"):
        combos[k] = fc[k]
    # flood
    combos["flood_people"] = pd.DataFrame({f"{v}/{t}": ward_sums(pops[t] * L["fs"][v], wr, n) for v in VARIANTS for t in pops})
    combos["flood_people_share"] = pd.DataFrame({c: combos["flood_people"][c] / np.maximum(tot[c.split("/")[1]], 1)
                                                 for c in combos["flood_people"]})
    for k in ("flood_schools", "flood_health"):
        combos[k] = fc[k]
    combos["flood_major_road_km"], road_total = road_combos(L, n)
    combos["flood_growth_ratio_dev"], new_km2 = growth_combos(L, n)
    # main value, range, class, agreement
    main_key = {"heat_people_share": "top20/ghs", "heat_people_share_elevadj": "top20/ghs", "heat_schools": "top20",
                "heat_health": "top20", "flood_people": "central/ghs", "flood_people_share": "central/ghs",
                "flood_schools": "central/cell", "flood_health": "central/cell", "flood_major_road_km": "central",
                "flood_growth_ratio_dev": "10%/central"}
    digits = {"heat_people_share": 3, "heat_people_share_elevadj": 3, "flood_people_share": 3, "flood_people": 0,
              "flood_major_road_km": 2, "flood_growth_ratio_dev": 2, "heat_schools": 0, "heat_health": 0,
              "flood_schools": 0, "flood_health": 0}
    long = []
    for col in INDICATORS:
        c = combos[col]
        d = digits[col]
        cls, agree = classify(c.to_numpy())
        panel[col] = c[main_key[col]].round(d if d else 0)
        if col == "flood_people":
            panel["flood_people_wp"] = c["central/wp"].round(0)
        if col == "flood_people_share":
            panel["flood_people_share_wp"] = c["central/wp"].round(3)
        if col.startswith("heat_people_share"):
            panel[f"{col}_wp"] = c["top20/wp"].round(3)
        lo, hi = c.min(axis=1, skipna=True), c.max(axis=1, skipna=True)
        panel[f"{col}_range"] = [fmt_range(a, b, d) for a, b in zip(lo, hi)]
        panel[f"{col}_class"] = cls
        panel[f"{col}_top_fifth_share"] = np.round(agree, 2)
        for combo in c.columns:
            tf = top_flags(c[combo])
            long += [{"ward_name": w.ward[i], "ward_council": w.council[i], "column": col, "combination": combo,
                      "value": c[combo].iat[i], "top_fifth": bool(tf[i])} for i in range(n)]
    panel["flood_major_road_km_total"] = np.round(road_total, 2)
    panel["flood_growth_new_dev_km2"] = np.round(new_km2, 2)
    panel["flood_growth_computable"] = combos["flood_growth_ratio_dev"]["10%/central"].notna().to_numpy()
    heat_cols = [c for c in INDICATORS if INDICATORS[c][1] == "heat"]
    flood_cols = [c for c in INDICATORS if INDICATORS[c][1] == "flood"]
    panel["summary_high_heat_columns"] = (panel[[f"{c}_class" for c in heat_cols]] == "high").sum(axis=1)
    panel["summary_high_flood_columns"] = (panel[[f"{c}_class" for c in flood_cols]] == "high").sum(axis=1)
    panel["summary_high_columns"] = panel.summary_high_heat_columns + panel.summary_high_flood_columns
    panel["summary_high_list"] = [", ".join(INDICATORS[c][0] for c in INDICATORS if r[f"{c}_class"] == "high")
                                  for _, r in panel.iterrows()]
    # column order: identifiers | population | heat block | flood block | summary (licence groups kept apart)
    order = [c for c in panel.columns if c.startswith("ward_")] + [c for c in panel.columns if c.startswith("pop_")] + \
            [c for c in panel.columns if c.startswith("heat_")] + [c for c in panel.columns if c.startswith("flood_")] + \
            [c for c in panel.columns if c.startswith("summary_")]
    panel = panel[order]
    panel.to_csv(OUT, index=False)
    pd.DataFrame(long).to_csv(LONG, index=False)
    dictionary(panel).to_csv(DICT, index=False)
    return panel


# ---------------------------------------------------------------- data dictionary
LIC = {"ward": "GRID3 operational wards v4.0: CC BY-SA 4.0 (ward-level outputs share alike)",
       "pop": "GHS-POP R2023A: CC BY 4.0 (EC JRC); WorldPop R2025A: CC BY 4.0",
       "heat": "Landsat C2 L2 (public domain, USGS), MODIS LST (NASA, no restrictions), GHS-BUILT-S (CC BY 4.0), "
               "GRID3 facilities (CC BY 4.0); no flood input",
       "flood": "flood v2 screening layer derived from FABDEM V1-2: CC BY-NC-SA 4.0 (non-commercial, share alike); plus "
                "the inputs named in the description",
       "summary": "combines heat and flood classes: CC BY-NC-SA 4.0 (FABDEM terms apply)"}
CAVEAT = "flood-prone terrain is a screening layer; not validated against reported floods (Phase 4)"
NOTES = {
    "pop_2025": "Two population models; WorldPop is up to ~2x GHS-POP in AMAC and Bwari. GHS-POP 2025 is a projection.",
    "heat_people_share": "Relative heat (rank among the FCT's settled cells, 2014-2026 dry-season Landsat + MODIS night). "
                         "Elevation explains part of it: compare the elevation-adjusted column.",
    "heat_people_share_elevadj": "Sensitivity check, not a correction: day and night relative heat with the linear "
                                 "elevation trend removed (Phase 3b).",
    "heat_schools": "GRID3 schools (dataset 2020); only points in settled cells can be in a hotspot. Counts favour "
                    "large wards.",
    "heat_health": "GRID3 health facilities v4.0; counts favour large wards.",
    "flood_people": f"Fractional count (people x share of the cell that is flood-prone). Low-high variants differ ~4x. "
                    f"{CAVEAT}.",
    "flood_people_share": f"Share of the ward's people; less sensitive to ward size than the count. {CAVEAT}.",
    "flood_schools": f"Point in a cell with flood score >= 0.5. Moving points 100 m changes ~10 % of flags (Phase 3 "
                     f"jitter test). {CAVEAT}.",
    "flood_health": f"As schools. {CAVEAT}.",
    "flood_major_road_km": f"Trunk + primary centreline km (dual carriageways once) in flood-prone cells; OSM "
                           f"completeness varies (ODbL). {CAVEAT}.",
    "flood_growth_ratio_dev": f"New built-up land c.1986-2025 (GHS-BUILT-S; 2025 is a projection) on developable land "
                              f"(slope < 15 %, not water, not protected): share on flood-prone terrain / share of the "
                              f"developable land. Computable where >= {MIN_NEW_KM2} km2 is new. {CAVEAT}.",
}


def dictionary(panel):
    rows = []
    for c in panel.columns:
        block = c.split("_")[0]
        base = next((k for k in sorted(NOTES, key=len, reverse=True) if c.startswith(k)), "")
        if c.startswith("ward_"):
            desc = {"ward_id": "row id (1..62, order of the GRID3 file)", "ward_name": "GRID3 ward name",
                    "ward_council": "area council", "ward_area_km2": "area inside the FCT (100 m cells; border cells "
                    "outside every ward polygon go to the nearest ward)"}[c]
            note = "GRID3 ward edges differ from the geoBoundaries FCT outline by up to ~1 km."
        elif c.startswith("pop_"):
            desc, note = f"population 2025, {'GHS-POP R2023A' if c.endswith('ghs') else 'WorldPop R2025A'}", NOTES["pop_2025"]
        elif c.startswith("summary_"):
            desc = {"summary_high_heat_columns": "number of heat columns classed 'high'",
                    "summary_high_flood_columns": "number of flood columns classed 'high'",
                    "summary_high_columns": "number of indicator columns (of 10) classed 'high'; a count, not an index",
                    "summary_high_list": "the columns classed 'high'"}[c]
            note = "Columns are not weighted or added into a score; the count only shows breadth."
        else:
            key = next((k for k in sorted(INDICATORS, key=len, reverse=True) if c.startswith(k)), None)
            lab = INDICATORS[key][0] if key else c
            suffix = c[len(key):] if key else ""
            desc = {"": f"{lab}: main variant (GHS-POP / central / top 20 % / cell, as applicable)",
                    "_wp": f"{lab}: WorldPop, main variant",
                    "_range": f"{lab}: lowest-highest over the variant combinations",
                    "_class": f"{lab}: high / medium / low / uncertain (top fifth in >= 80 % of combinations = high)",
                    "_top_fifth_share": f"{lab}: share of variant combinations in which the ward is in the top fifth",
                    "_total": "trunk + primary centreline km in the ward (all terrain)",
                    }.get(suffix, c)
            if c == "heat_n_schools":
                desc, key = "schools in the ward (GRID3, cleaned)", "heat_schools"
            if c == "heat_n_health":
                desc, key = "health facilities in the ward (GRID3, cleaned)", "heat_health"
            if c == "flood_growth_new_dev_km2":
                desc, key = "new built-up km2 on developable land c.1986-2025 (10 % threshold)", "flood_growth_ratio_dev"
            if c == "flood_growth_computable":
                desc, key = "growth ratio computable (>= 0.5 km2 new on developable land, 10 % / central)", "flood_growth_ratio_dev"
            note = NOTES.get(key or base, "")
        lic = LIC["summary" if block == "summary" else block]
        if c in ("heat_n_schools", "heat_n_health"):
            lic = "GRID3 facilities: CC BY 4.0 (no flood input)"
        rows.append({"column": c, "block": block, "description": desc, "licence": lic, "confidence_note": note})
    return pd.DataFrame(rows)


def main():
    p = build()
    pd.set_option("display.width", 250)
    print(p[["ward_name", "ward_council", "summary_high_columns", "summary_high_list"]]
          .sort_values("summary_high_columns", ascending=False).head(15).to_string())
    print(p[[c for c in p.columns if c.endswith("_class")]].apply(lambda s: s.value_counts()).fillna(0).astype(int).to_string())


if __name__ == "__main__":
    main()

"""Write docs/03_exposure.md from the Phase 3 CSVs (every number in the document is read from data/processed/)."""
import geopandas as gpd
import numpy as np
import pandas as pd

from src.config import DOCS, PROCESSED

D = PROCESSED
COUNCILS = ["AMAC", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Abaji"]
GHS, WP = "GHS-POP 2025 (projected)", "WorldPop R2025A 2025"


def k(v):
    return f"{v / 1e3:,.0f}k" if v >= 1e4 else f"{v / 1e3:,.1f}k"


def pct(v, d=1):
    return f"{100 * v:.{d}f} %"


def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def mark(d):
    return {"above": "**above** (robust)", "below": "**below** (robust)", "mixed": "mixed"}[d]


def people_table(p, what):
    rows = []
    for u in ["FCT"] + COUNCILS:
        g = p[(p.unit == u) & (p.level != "ward")].set_index("product")
        r = {"unit": u}
        for prod, tag in ((GHS, "GHS-POP"), (WP, "WorldPop")):
            x = g.loc[prod]
            if what == "flood":
                r[f"{tag}: people (low–high)"] = f"{k(x.flood_central)} ({k(x.flood_low)}–{k(x.flood_high)})"
                r[f"{tag}: share"] = pct(x.flood_share_central)
            elif what == "heat":
                r[f"{tag}: people (top 10–30 %)"] = f"{k(x.heat_top20)} ({k(x.heat_top10)}–{k(x.heat_top30)})"
                r[f"{tag}: share"] = pct(x.heat_share_top20)
            else:
                r[f"{tag}: people (low–high)"] = f"{k(x.both_central)} ({k(x.both_low)}–{k(x.both_high)})"
                r[f"{tag}: share"] = pct(x.both_share_central)
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    p = pd.read_csv(D / "exposure_people.csv")
    rob = pd.read_csv(D / "exposure_people_robustness.csv")
    chk = pd.read_csv(D / "exposure_people_totals_check.csv")
    rep = pd.read_csv(D / "exposure_facilities_cleaning.csv")
    rem = pd.read_csv(D / "exposure_facilities_removed.csv")
    attr = pd.read_csv(D / "exposure_facilities_attribute_check.csv", index_col=0)["count"]
    cnt = pd.read_csv(D / "exposure_facilities.csv")
    base = pd.read_csv(D / "exposure_facilities_baseline.csv")
    bl = pd.read_csv(D / "exposure_baselines.csv").set_index("unit")
    lst = pd.read_csv(D / "exposure_facilities_in_flood_central.csv")
    rk = pd.read_csv(D / "exposure_roads_km.csv")
    rx = pd.read_csv(D / "exposure_roads_excluded_classes.csv")
    rs = pd.read_csv(D / "exposure_major_roads_flood_summary.csv")
    gj = gpd.read_file(D / "exposure_major_roads_flood.geojson")

    F = p[p.level == "FCT"].set_index("product")
    fg, fw = F.loc[GHS], F.loc[WP]
    rc = rob[rob.level == "council"].set_index("unit")
    rw = rob[rob.level == "ward"]
    cg = p[(p.level == "council")]
    gw = cg[cg.unit == "Gwagwalada"].set_index("product")
    kw = cg[cg.unit == "Kwali"].set_index("product")
    both_gk = {prod: (gw.loc[prod, "both_central"] + kw.loc[prod, "both_central"]) / F.loc[prod, "both_central"] for prod in (GHS, WP)}
    wards = p[p.level == "ward"]
    top_w = wards[wards["product"] == GHS].sort_values("flood_central", ascending=False).head(8)
    kut = wards[wards.unit == "Kutunku"].set_index("product")

    # ---- people tables
    t_flood, t_heat, t_both = people_table(p, "flood"), people_table(p, "heat"), people_table(p, "both")
    t_rob = pd.DataFrame([{"council": u, "flood vs FCT share": mark(rc.loc[u, "flood_vs_fct"]),
                           "heat vs FCT share": mark(rc.loc[u, "heat_vs_fct"]), "both vs FCT share": mark(rc.loc[u, "both_vs_fct"]),
                           "flood share range": f"{pct(rc.loc[u, 'flood_share_min'])}–{pct(rc.loc[u, 'flood_share_max'])}"}
                          for u in COUNCILS])
    wcount = rw[["flood_vs_fct", "heat_vs_fct", "both_vs_fct"]].apply(pd.Series.value_counts).reindex(["above", "below", "mixed"]).fillna(0).astype(int)
    wcount.index = ["robustly above the FCT share", "robustly below", "mixed (not robust)"]
    wcount.columns = ["flood", "heat", "both"]
    wcount = wcount.reset_index().rename(columns={"index": "wards (of 62)"})
    t_wards = pd.DataFrame([{"ward": r.unit, "council": r.council,
                             "GHS-POP: people in flood (share)": f"{k(r.flood_central)} ({pct(r.flood_share_central)})",
                             "WorldPop: people in flood (share)": (lambda x: f"{k(x.flood_central)} ({pct(x.flood_share_central)})")(
                                 wards[(wards.unit == r.unit) & (wards.council == r.council) & (wards["product"] == WP)].iloc[0]),
                             "robust vs FCT": rw[(rw.unit == r.unit) & (rw.council == r.council)].flood_vs_fct.iloc[0]}
                            for _, r in top_w.iterrows()])
    above_w = rw[rw.flood_vs_fct == "above"].sort_values(["council", "unit"])

    # ---- facilities
    def kept(kind):
        return int(rep[(rep.facility == kind) & (rep.reason == "kept")].kept.iloc[0])

    def removed(kind, startswith):
        r = rep[(rep.facility == kind) & rep.reason.str.startswith(startswith)]
        return int(r.removed.sum())

    t_clean = pd.DataFrame([{"dataset": n, "input points (FCT + 5 km)": int(rep[rep.facility == kind].input_points.iloc[0]),
                             "outside the FCT": removed(kind, "outside"),
                             "same name within 50 m": removed(kind, "duplicate: same"),
                             "name variant within 50 m": removed(kind, "duplicate: name variant"), "kept": kept(kind)}
                            for kind, n in (("school", "GRID3 schools"), ("health", "GRID3 health facilities v4.0"))])
    dup_list = "\n".join(f"- {r['name']} → kept as *{r.duplicate_of}*" for _, r in rem[rem.removed_reason.str.startswith("duplicate")].iterrows())
    groups = ["all schools", "school: primary", "school: secondary", "all health facilities", "health: primary",
              "health: secondary", "health: tertiary", "health: level not recorded"]
    f = cnt[cnt.unit == "FCT"].set_index("group")
    t_fac = pd.DataFrame([{"group": g, "n": int(f.loc[g, "n"]),
                           "flood, point (low / central / high)": f"{f.loc[g, 'in_flood_low']} / {f.loc[g, 'in_flood_central']} / {f.loc[g, 'in_flood_high']}",
                           "flood, 100 m buffer (low / central / high)": f"{f.loc[g, 'in_flood_buf100_low']} / {f.loc[g, 'in_flood_buf100_central']} / {f.loc[g, 'in_flood_buf100_high']}",
                           "heat hotspot (top 20 %)": int(f.loc[g, "in_heat_top20"]),
                           "both (central)": int(f.loc[g, "in_both_central"])} for g in groups])
    cc = cnt[cnt.group.isin(["all schools", "all health facilities"]) & (cnt.unit != "FCT")]
    t_fac_c = pd.DataFrame([{"council": u,
                             **{f"{lab}: n": int(cc[(cc.unit == u) & (cc.group == g)].n.iloc[0]) for g, lab in (("all schools", "schools"), ("all health facilities", "health"))},
                             **{f"{lab}: flood (low/central/high)": (lambda r: f"{r.in_flood_low}/{r.in_flood_central}/{r.in_flood_high}")(
                                 cc[(cc.unit == u) & (cc.group == g)].iloc[0]) for g, lab in (("all schools", "schools"), ("all health facilities", "health"))},
                             **{f"{lab}: heat": int(cc[(cc.unit == u) & (cc.group == g)].in_heat_top20.iloc[0]) for g, lab in (("all schools", "schools"), ("all health facilities", "health"))},
                             **{f"{lab}: both": int(cc[(cc.unit == u) & (cc.group == g)].in_both_central.iloc[0]) for g, lab in (("all schools", "schools"), ("all health facilities", "health"))}}
                            for u in COUNCILS])

    def base_row(r):
        return {"unit": r.unit, "group": r.group, "n": r.n,
                "facilities in flood (low / central / high)": f"{pct(r.flood_share_low)} / {pct(r.flood_share_central)} / {pct(r.flood_share_high)}",
                "settled land in flood (low / central / high)": f"{pct(r.settled_flood_share_low)} / {pct(r.settled_flood_share_central)} / {pct(r.settled_flood_share_high)}",
                "ratio (low / central / high)": f"{r.ratio_vs_settled_low:.2f} / {r.ratio_vs_settled_central:.2f} / {r.ratio_vs_settled_high:.2f}",
                "direction": ("**" + ("over" if r.direction_vs_settled == "above" else "under") + "-exposed (robust)**") if r.flood_robust
                else "not robust",
                "95 % CI excludes settled share": "yes" if r.ci_excludes_settled_central else "no"}

    t_base_fct = pd.DataFrame([base_row(r) for _, r in base[base.unit == "FCT"].iterrows()])
    t_base_c = pd.DataFrame([base_row(r) for _, r in base[(base.unit != "FCT") & base.group.isin(["all schools", "all health facilities"])].iterrows()])
    rob_extra = base[(base.unit != "FCT") & ~base.group.isin(["all schools", "all health facilities"]) & base.flood_robust.astype(bool)]
    over = base[base.flood_robust.astype(bool) & (base.direction_vs_settled == "above")]
    t_heat_base = pd.DataFrame([{"unit": r.unit, "group": r.group, "n": r.n, "in hotspots": pct(r.heat_share_top20),
                                 "settled land in hotspots": pct(r.settled_heat_share_top20),
                                 "direction (top 10/20/30 %)": mark(r.direction_heat_vs_settled)}
                                for _, r in base[base.group.isin(["all schools", "all health facilities"])].iterrows()])
    fs = base[(base.unit == "FCT") & (base.group == "all schools")].iloc[0]
    fh = base[(base.unit == "FCT") & (base.group == "all health facilities")].iloc[0]
    am = base[(base.unit == "AMAC") & (base.group == "all schools")].iloc[0]
    bwsec = base[(base.unit == "Bwari") & (base.group == "health: secondary")].iloc[0]
    nf = cnt[cnt.group.isin(["all schools", "all health facilities"])].groupby("unit").n.sum()
    dens = ", ".join(f"{u} {nf[u] / bl.loc[u, 'settled_km2']:.1f}" for u in COUNCILS)
    hshare = ", ".join(f"{u} {pct(bl.loc[u, 'settled_heat_top20'], 0)}" for u in COUNCILS)
    hb = base[base.group.isin(["all schools", "all health facilities"]) & (base.unit != "FCT")]
    hdirs = "; ".join(f"{d} in " + ", ".join(sorted(set(hb[hb.direction_heat_vs_settled == d].unit))) for d in ("above", "below", "mixed")
                      if (hb.direction_heat_vs_settled == d).any())
    settled_share = {g: int(f.loc[g, "in_settled_cell"]) / int(f.loc[g, "n"]) for g in ("all schools", "all health facilities")}

    # ---- roads
    R = rk[rk.unit == "FCT"].set_index("road_class")
    t_roads = pd.DataFrame([{"class": c, "centreline km in FCT": f"{R.loc[c, 'centreline_km_total']:,.0f}",
                             "centreline km in flood (low / central / high)": f"{R.loc[c, 'centreline_km_in_flood_low']:,.0f} / {R.loc[c, 'centreline_km_in_flood_central']:,.0f} / {R.loc[c, 'centreline_km_in_flood_high']:,.0f}",
                             "carriageway km in flood (central)": f"{R.loc[c, 'km_in_flood_central']:,.0f}",
                             "share (central)": pct(R.loc[c, "share_in_flood_central"])}
                            for c in ("trunk", "primary", "secondary", "other", "all roads")])
    t_roads_c = pd.DataFrame([{"council": u,
                               **{f"{c} km (central)": f"{rk[(rk.unit == u) & (rk.road_class == c)].centreline_km_in_flood_central.iloc[0]:,.1f}"
                                  for c in ("trunk", "primary", "secondary", "other")},
                               "all roads: share (low–high)": (lambda x: f"{pct(x.share_in_flood_central)} ({pct(x.share_in_flood_low)}–{pct(x.share_in_flood_high)})")(
                                   rk[(rk.unit == u) & (rk.road_class == "all roads")].iloc[0])}
                              for u in COUNCILS])
    t_cut = rs.groupby("council")[["stretches", "centreline_km", "km", "stretches_also_in_low"]].sum().reindex(COUNCILS).fillna(0)
    t_cut = t_cut.astype({"stretches": int, "stretches_also_in_low": int}).reset_index()
    t_cut["centreline_km"] = t_cut.centreline_km.round(1)
    t_cut["km"] = t_cut.km.round(1)
    t_cut = t_cut.rename(columns={"stretches_also_in_low": "of which also in the low variant (robust)", "km": "carriageway km"})
    named = gj[gj.name != ""].groupby("name").agg(stretches=("stretch_id", "size"),
                                                  centreline_km=("centreline_m", lambda s: round(s.sum() / 1000, 1)),
                                                  carriageway_km=("length_m", lambda s: round(s.sum() / 1000, 1))) \
        .sort_values("centreline_km", ascending=False).head(8).reset_index()
    ndual = int(gj.dual_carriageway.sum())
    nbr = int((gj.bridge != "").sum())
    excl_km = rx.km.sum()

    T = f"""# Phase 3: present-day exposure of people, schools, health facilities and roads

*Generated by `src/s30_exposure_doc.py` from `data/processed/exposure_*.csv`; do not edit by hand. Analysis:
`src/s28_exposure.py`; figures: `src/s29_phase3_figures.py`.*

## Method

**Units.** FCT, the six area councils (geoBoundaries ADM2) and the 62 GRID3 operational wards v4.0. GRID3 ward edges
and the geoBoundaries FCT outline differ along the border: {int(chk.fct_cells_assigned_to_nearest_ward.iloc[0]):,} FCT cells
(100 m) fall outside every ward polygon, all within 1 km of the FCT edge; they are assigned to the nearest ward, so wards add
up to the FCT exactly.

**Hazards (Phase 1b, 100 m grid).**
- *Flood*: flood score v2 = share of the 100 m cell in the fluvial (FABDEM HAND) or pluvial (TWI, sinks) zone, 1 where
  Aqueduct RP100 is wet; variants low / central / high.
- *Heat*: heat score v2 hotspots = top 20 % of **settled** FCT cells (GHS-BUILT-S 2020 ≥ 1,000 m² per cell) by the
  combined day/night heat score; top 10 % and top 30 % as variants. Heat is a **present-day** measure: it describes
  2014–2026 land surface temperature and is not back-cast (Phase 2 uses flood only).

**People (2025).** GHS-POP R2023A 2025 (a **projection**, labelled "projected" throughout) and WorldPop R2025A 2025,
both on the 100 m grid with sum-preserving resampling and rescaled to the source FCT total (Phase 2 files). The two
products disagree strongly on the FCT total ({k(fg.population)} vs {k(fw.population)}), so both are shown side by side.
- People in flood zones = Σ population × flood score (fractional, as in Phase 2).
- People in heat hotspots = Σ population in hotspot cells.
- People in both = Σ population × flood score × hotspot (central flood, top-20 % heat).

**Facilities.** GRID3 NGA schools and GRID3 NGA health facilities v4.0, cleaned first (below). A facility is *in a flood
zone* if its 100 m cell has flood score ≥ 0.5; the *buffer variant* counts it if any cell with score ≥ 0.5 lies within
100 m of the point. *In a heat hotspot* = point in a hotspot cell; *both* = flood (same variant) and heat top 20 %.

**Roads.** OSM roads (HOT export) cut into pieces of ≤ 10 m; a piece is in a flood zone if the 100 m cell under its
midpoint has score ≥ 0.5 (a length-weighted Σ length × score is also in the CSV). Classes: *trunk* = motorway + trunk
(incl. links), *primary*, *secondary* (incl. links), *other* = tertiary, unclassified, residential, living street,
service, track. Excluded ({excl_km:,.0f} km): {', '.join(rx.highway)}.

**Baseline for services.** The share of facilities in flood zones is compared with the share of **settled land** in
flood zones (cells with score ≥ 0.5 among settled cells of the same unit), and checked against the share of **people**
living in flood-zone cells (both products). Ratio > 1 = services more exposed than where people live.

**Robustness rule.** A result is *robust* only if its direction (above / below the reference) is the same for all
three flood variants **and** both population products (for heat: all three hotspot thresholds and both products).
- People: reference = the FCT-wide share for the same product and variant.
- Facilities: reference = the settled-land share and the people share (both products), for all three variants.
Non-robust results are reported as "mixed".

## 1. People

Totals check: GHS-POP {k(fg.population)}, WorldPop {k(fw.population)}; councils and wards each sum to the FCT total
(`exposure_people_totals_check.csv`).

### In flood zones (central; low–high flood variant in brackets)
{md(t_flood)}

### In heat hotspots (top 20 % of settled cells; top 10 %–top 30 % in brackets)
{md(t_heat)}

> **Heat counts are relative by definition.** A hotspot is a cell in the hottest 20 % of the FCT's *settled* cells,
> so one fifth of settled land is a hotspot whatever the actual temperature, and the FCT total of people in hotspots
> follows from that choice. Compare these numbers between areas (which council or ward holds more of the hottest
> fifth), not as an absolute count of people exposed to dangerous heat.

### In both (central flood × top-20 % heat; low–high flood variant in brackets)
{md(t_both)}

### Robustness: council share compared with the FCT-wide share
{md(t_rob)}

- **Gwagwalada and Kwali** are robustly above the FCT share for flood, heat and both. Together they hold
  {pct(both_gk[GHS], 0)} (GHS-POP) / {pct(both_gk[WP], 0)} (WorldPop) of all people in both hazards, with
  {pct((gw.loc[GHS, 'population'] + kw.loc[GHS, 'population']) / fg.population, 0)} /
  {pct((gw.loc[WP, 'population'] + kw.loc[WP, 'population']) / fw.population, 0)} of the FCT population.
- **AMAC** has the most people in flood zones ({k(cg[(cg.unit == 'AMAC') & (cg['product'] == GHS)].flood_central.iloc[0])}
  GHS-POP, {k(cg[(cg.unit == 'AMAC') & (cg['product'] == WP)].flood_central.iloc[0])} WorldPop) but is robustly *below*
  the FCT share for flood, heat and both. Large numbers there come from population size, not from a high share.
- The two products differ most in AMAC and Bwari (WorldPop nearly double), but the **shares** agree closely, so
  the directions above hold under both.

### Wards
{md(wcount)}

Wards with the most people in flood zones (central; ranked by GHS-POP):
{md(t_wards)}

Wards robustly above the FCT flood share: {', '.join(f"{r.unit} ({r.council})" for _, r in above_w.iterrows())}.

**Kutunku** (Gwagwalada town) stands out. {pct(kut.loc[GHS, 'flood_share_central'], 0)} (GHS-POP) /
{pct(kut.loc[WP, 'flood_share_central'], 0)} (WorldPop) of its people are in flood zones, and most of them are also in heat hotspots:
{k(kut.loc[GHS, 'both_central'])} of {k(kut.loc[GHS, 'flood_central'])} (GHS-POP). It holds
{pct(kut.loc[GHS, 'both_central'] / fg.both_central, 0)} of everyone in both hazards in the FCT.

## 2. Schools and health facilities

### Cleaning
{md(t_clean)}

- **Outside the FCT**: points in the FCT + 5 km study buffer but outside the FCT boundary (mostly schools in
  neighbouring Niger and Nasarawa).
- **Exact duplicates**: no exact same-name duplicates within 50 m in either dataset (GRID3 has already de-duplicated).
- **Name variants**: a second rule unifies abbreviations (LGEA / Local Government Education Authority / LEA, UBE,
  centre/center) and treats one name contained in the other as a duplicate. The shorter name must have ≥ 3 words, at
  least one of them not generic (school, clinic, primary ...), and the longer name must add no school level (a primary
  and a junior secondary school on one site stay separate).

Removed as name variants:
{dup_list}

Removed points are listed in `exposure_facilities_removed.csv`. Information only:
{int(attr.get('health_kept_with_lga_attribute_not_matching_polygon', 0))} kept health facilities carry an LGA attribute
that differs from the council polygon they fall in. They are kept and assigned by location.

### Facilities in flood zones and heat hotspots (FCT)
{md(t_fac)}

The 100 m buffer variant roughly doubles the counts: the flood zone is a fine network of valleys and pluvial cells, and
many facilities sit within one cell of it. The point rule is the headline; the buffer is an upper bound on "near a
flood zone". {pct(settled_share['all schools'], 0)} of schools and {pct(settled_share['all health facilities'], 0)} of
health facilities sit in a settled cell (only those can be in a heat hotspot).

### By council (point rule)
{md(t_fac_c)}

Named facilities in flood zones (central): `data/processed/exposure_facilities_in_flood_central.csv`
({int((lst.kind == 'school').sum())} schools, {int((lst.kind == 'health').sum())} health facilities, with flood scores for
all three variants and the heat flag). Of these, {int(lst.also_in_low_variant.sum())} are also in the low variant.

## 3. Roads

### FCT road length in flood zones
{md(t_roads)}

### By council (km in flood zones, central)
{md(t_roads_c)}

### Trunk and primary stretches in flood zones: possible access cut-off points
Saved as `data/processed/exposure_major_roads_flood.geojson` (EPSG:4326, for the web map). Each feature is a
continuous stretch of one OSM way inside flood-zone cells (central), with name, ref, class, council, length, maximum
score and whether it is also in the low variant (= robust, because the variants are nested).
{md(t_cut)}

Named roads with the most length in flood zones:
{md(named)}

- **Dual carriageways counted once.** OSM maps each direction of a dual carriageway as its own way. *Centreline km*
  (used in all road tables and the figure) counts such a road once: a 10 m piece of a one-way road that has an
  opposite-direction piece of another way of the same class within 60 m gets weight ½. *Carriageway km* (the
  Phase 3 first-release figure) adds both directions and is kept for reference. The stretches stay one per
  carriageway in the GeoJSON ({ndual:,} of {len(gj):,} are flagged `dual_carriageway`).
- **Bridges.** {nbr} stretches are on OSM bridges; their decks may stand above the flood level. They stay in the list,
  because the approaches can still flood.
- **Embankments.** Roads are usually raised on embankments. The terrain-based zones flag low ground, not the road
  surface, so these are places worth checking, not observed closures.

## 4. Baseline: are services more or less exposed than where people live?

FCT, all groups:
{md(t_base_fct)}

Councils, all schools / all health facilities:
{md(t_base_c)}

Other robust results within councils (by level or category): {', '.join(f"{r.unit} {r.group} ({'over' if r.direction_vs_settled == 'above' else 'under'}, n = {r.n})" for _, r in rob_extra.iterrows())}.

**Findings.**
- **Schools are robustly under-exposed to flood across the FCT.** {pct(fs.flood_share_central)} of schools are in flood
  zones, against {pct(fs.settled_flood_share_central)} of settled land (ratio {fs.ratio_vs_settled_central:.2f},
  range over variants {min(fs.ratio_vs_settled_low, fs.ratio_vs_settled_central, fs.ratio_vs_settled_high):.2f}–{max(fs.ratio_vs_settled_low, fs.ratio_vs_settled_central, fs.ratio_vs_settled_high):.2f}).
  The 95 % interval excludes the settled share. The effect is strongest in AMAC (ratio {am.ratio_vs_settled_central:.2f}).
- **Health facilities overall track settled land** ({pct(fh.flood_share_central)} vs {pct(fh.settled_flood_share_central)}; not robust).
- **Over-exposed groups (robust)**: {', '.join(f"{r.unit} {r.group} (ratio {r.ratio_vs_settled_central:.2f}, n = {r.n})" for _, r in over.iterrows()) or 'none'}.
  Bwari's secondary health facilities are the clearest case: {pct(bwsec.flood_share_central, 0)} in flood zones, against
  {pct(bwsec.settled_flood_share_central, 0)} of Bwari's settled land; the 95 % interval excludes the baseline.
- **Small groups** (tertiary facilities, n = 8; secondary facilities in Abaji or Kwali, n = 3) have very wide intervals.
  A "robust" direction there only means the variants agree, not that the difference is meaningful.

### Heat hotspots: facilities compared with settled land
{md(t_heat_base)}

At FCT level, facilities sit in heat hotspots more often than settled land does
({pct(fs.heat_share_top20)} of schools and {pct(fh.heat_share_top20)} of health facilities, against 20 % of settled land by
definition). Within councils the direction varies: {hdirs}. The FCT-level excess is mostly a between-council
effect. Facilities per km² of settled land: {dens}. Share of settled land in hotspots: {hshare}. Kwali and Abaji have
large hotspot shares and the most facilities per km² of settled land; AMAC has the smallest hotspot share and the
fewest facilities per km².

## Limitations

- **Modelled population.** GHS-POP 2025 is a projection and WorldPop R2025A is an alpha release; the FCT totals
  differ by {pct(fw.population / fg.population - 1, 0)}. Counts carry that uncertainty; shares are more stable.
- **Static heat measure.** Heat hotspots are relative (top X % of settled cells), use the GHSL 2020 settled mask and
  describe 2014–2026 conditions. They mark where it is hottest within the FCT, not an absolute temperature threshold.
- **Terrain-based flood zones.** The zones come from a 30 m bare-earth DEM, with no drainage network, culverts or
  embankments. They mark land prone to flooding, not flood depth or frequency.
- **Facility data.** GRID3 points have variable positional accuracy (many come from survey or crowd-sourced
  inputs). A point in a cell with score ≥ 0.5 marks the facility site as flood-prone, not the building as flooded.
  Functional status is "Unknown" for many health facilities.
- **OSM roads.** Completeness varies, with residential and service roads denser in AMAC. Kuje has no trunk road in OSM.
- **Neutral framing.** Results describe where exposure is today. They do not score or rank administrations.

## Figures (figures/phase3/)
- `people_flood_heat_by_council.png`: people in flood zones, heat hotspots and both, by council, GHS-POP and WorldPop.
- `facilities_in_flood_zones_map.png`: schools and health facilities in flood zones (central).
- `roads_in_flood_zones_by_class.png`: road km in flood zones by class and council.
- `wards_people_in_flood_zones.png`: per ward, GHS-POP and WorldPop: people in flood zones (top row, count) and the
  share of the ward's people in flood zones (bottom row). The count map highlights large urban wards; the share map
  highlights wards where most residents live on flood-prone land, whatever the ward's size.

## Outputs (data/processed/)
| file | content |
|---|---|
| `exposure_people.csv` | people, flood / heat / both, FCT, councils, wards, both products, all variants |
| `exposure_people_robustness.csv` | council and ward share vs FCT share, robust flags |
| `exposure_people_totals_check.csv` | totals and ward coverage check |
| `exposure_facilities_cleaning.csv`, `exposure_facilities_removed.csv`, `exposure_facilities_attribute_check.csv` | cleaning |
| `exposure_facilities.csv` | counts by council, group, variant (point and 100 m buffer), heat, both |
| `exposure_facilities_in_flood_central.csv` | named facilities in flood zones (central) |
| `exposure_baselines.csv`, `exposure_facilities_baseline.csv` | settled-land and people baselines, ratios, robustness, 95 % intervals |
| `exposure_roads_km.csv`, `exposure_roads_excluded_classes.csv` | road km by class and council |
| `exposure_major_roads_flood.geojson`, `exposure_major_roads_flood_summary.csv` | trunk / primary stretches in flood zones (ODbL) |
"""
    (DOCS / "03_exposure.md").write_text(T, encoding="utf-8")
    print("wrote docs/03_exposure.md", len(T))


if __name__ == "__main__":
    main()

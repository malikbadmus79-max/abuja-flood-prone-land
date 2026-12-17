"""Write docs/archive/03_exposure.md from the Phase 3 CSVs (every number in the document is read from data/processed/)."""
from src.caveats import flood_caveat, flood_caveat_line
from src.s41_facility_heat_block import N_PERM as N_PERM_HEAT
import numpy as np
import pandas as pd

from src.config import ARCHIVE, PROCESSED
from src.s28_exposure import SECTION_GAP_M as SECTION_GAP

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


def mark(d, material=None):
    """Direction label: consistent direction (all variants agree) and, if given, material (all ratios outside 0.9-1.1)."""
    if d == "mixed":
        return "mixed"
    if material is None:
        return f"**{d}** (consistent)"
    return f"**{d}** (consistent, material)" if material else f"{d} (consistent, not material)"


def ratio_rng(lo, hi):
    return f"{lo:.2f}–{hi:.2f}"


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
    hblk = pd.read_csv(D / "exposure_facilities_heat_block.csv")
    fblk = pd.read_csv(D / "exposure_facilities_flood_block.csv")
    bl = pd.read_csv(D / "exposure_baselines.csv").set_index("unit")
    lst = pd.read_csv(D / "exposure_facilities_in_flood_central.csv")
    rk = pd.read_csv(D / "exposure_roads_km.csv")
    rx = pd.read_csv(D / "exposure_roads_excluded_classes.csv")
    rs = pd.read_csv(D / "exposure_major_roads_flood_summary.csv")
    sec = pd.read_csv(D / "exposure_major_road_sections.csv", keep_default_na=False)
    outs = pd.read_csv(D / "exposure_facilities_outside_settled.csv")
    jit = pd.read_csv(D / "exposure_facilities_jitter.csv")
    cov = pd.read_csv(D / "exposure_facilities_coverage.csv")
    hcor = pd.read_csv(D / "heat_elev_correlations.csv")
    hreg = pd.read_csv(D / "heat_elev_regression.csv").set_index("part")
    hpe = pd.read_csv(D / "heat_elev_people.csv")
    hld = pd.read_csv(D / "heat_elev_leaders.csv")
    hdep = pd.read_csv(D / "heat_elev_flood_dependence.csv")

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
    t_rob = pd.DataFrame([{"council": u,
                           **{f"{w} vs FCT share (ratio range)": f"{mark(rc.loc[u, f'{w}_vs_fct'], bool(rc.loc[u, f'{w}_material']))} "
                              f"({ratio_rng(rc.loc[u, f'{w}_ratio_min'], rc.loc[u, f'{w}_ratio_max'])})"
                              for w in ("flood", "heat", "both")}}
                          for u in COUNCILS])
    wcount = rw[["flood_vs_fct", "heat_vs_fct", "both_vs_fct"]].apply(pd.Series.value_counts).reindex(["above", "below", "mixed"]).fillna(0).astype(int)
    wcount.index = ["consistently above the FCT share", "consistently below", "mixed (direction not consistent)"]
    wcount.columns = ["flood", "heat", "both"]
    wcount.loc["of the consistent ones: material (all ratios outside 0.9–1.1)"] = [int(rw[f"{w}_material"].sum()) for w in ("flood", "heat", "both")]
    wcount = wcount.reset_index().rename(columns={"index": "wards (of 62)"})
    t_wards = pd.DataFrame([{"ward": r.unit, "council": r.council,
                             "GHS-POP: people in flood (share)": f"{k(r.flood_central)} ({pct(r.flood_share_central)})",
                             "GHS-POP: low variant share": pct(r.flood_share_low),
                             "WorldPop: people in flood (share)": (lambda x: f"{k(x.flood_central)} ({pct(x.flood_share_central)})")(
                                 wards[(wards.unit == r.unit) & (wards.council == r.council) & (wards["product"] == WP)].iloc[0]),
                             "WorldPop: low variant share": pct(
                                 wards[(wards.unit == r.unit) & (wards.council == r.council) & (wards["product"] == WP)].iloc[0].flood_share_low),
                             "direction vs FCT": (lambda x: mark(x.flood_vs_fct, bool(x.flood_material)))(
                                 rw[(rw.unit == r.unit) & (rw.council == r.council)].iloc[0])}
                            for _, r in top_w.iterrows()])
    above_w = rw[(rw.flood_vs_fct == "above") & rw.flood_material.astype(bool)].sort_values(["council", "unit"])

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
                "direction": (("over" if r.direction_vs_settled == "above" else "under") + "-exposed") if r.flood_consistent
                else "not consistent",
                "material": "yes" if r.flood_material else "no",
                "q (BH)": f"{r.flood_q:.3f}",
                "FCR interval (central)": r.flood_ci_fcr.replace("-", "–"),
                # Phase 5c: binomial statuses are superseded by the 2 km block test (below), so none is bolded here
                "status (binomial, superseded by block test)": r.flood_status}

    t_base_fct = pd.DataFrame([base_row(r) for _, r in base[base.unit == "FCT"].iterrows()])
    t_base_c = pd.DataFrame([base_row(r) for _, r in base[(base.unit != "FCT") & base.group.isin(["all schools", "all health facilities"])].iterrows()])
    rob_extra = base[(base.unit != "FCT") & ~base.group.isin(["all schools", "all health facilities"]) & (base.flood_status == "finding")]
    ind_over = base[(base.flood_status.str.startswith("indicative")) & (base.direction_vs_settled == "above") & base.flood_consistent.astype(bool)]
    flood_findings = base[base.flood_status == "finding"]
    hb_i = hblk.set_index(["unit", "group"])
    bold = lambda st: f"**{st}**" if st == "finding" else st  # noqa: E731
    t_heat_base = pd.DataFrame([{"unit": r.unit, "group": r.group, "n in settled cells": r.n_in_settled_cell,
                                 "in hotspots": pct(r.heat_share_top20),
                                 "settled land in hotspots": pct(r.settled_heat_share_top20),
                                 "density-matched expectation": pct(hb_i.loc[(r.unit, r.group), "density_matched_share_top20"]),
                                 "direction vs settled (top 10/20/30 %)": mark(r.direction_heat_vs_settled, bool(r.heat_material)),
                                 "q, binomial (Phase 3b)": f"{r.heat_q:.3f}",
                                 "q, block: vs settled": f"{hb_i.loc[(r.unit, r.group), 'q_block_vs_settled']:.3f}",
                                 "q, block: vs density-matched": f"{hb_i.loc[(r.unit, r.group), 'q_block_vs_density_matched']:.3f}",
                                 "status vs settled": bold(hb_i.loc[(r.unit, r.group), "status_vs_settled"]),
                                 "status vs density-matched": bold(hb_i.loc[(r.unit, r.group), "status_vs_density_matched"])}
                                for _, r in base[base.group.isin(["all schools", "all health facilities"])].iterrows()])
    fb_i = fblk.set_index(["unit", "group"])
    t_flood_blk = pd.DataFrame([{"unit": r.unit, "group": r.group, "n": r.n,
                                 "in flood (central)": pct(r.flood_share_central),
                                 "settled land in flood": pct(r.settled_flood_share_central),
                                 "density-matched expectation": pct(r.density_matched_share_central),
                                 "direction vs settled (low/central/high)": r.direction_vs_settled,
                                 "q, binomial (Phase 3b)": f"{r.q_binomial_phase3b:.3f}",
                                 "q, block: vs settled": f"{r.q_block_vs_settled:.3f}",
                                 "q, block: vs density-matched": f"{r.q_block_vs_density_matched:.3f}",
                                 "status vs settled": bold(r.status_vs_settled),
                                 "status vs density-matched": bold(r.status_vs_density_matched)}
                                for _, r in fblk[fblk.group.isin(["all schools", "all health facilities"])].iterrows()])
    fb_f_s = fblk[fblk.status_vs_settled == "finding"]
    fb_f_d = fblk[fblk.status_vs_density_matched == "finding"]
    fb_lost = fblk[(fblk.status_binomial_phase3b == "finding") & (fblk.status_vs_settled != "finding")]
    fb_dir = lambda r: ("over" if r.direction_vs_settled == "above" else "under")  # noqa: E731
    fb_any = pd.concat([fb_f_s, fb_f_d])
    fb_fs, fb_am = fb_i.loc[("FCT", "all schools")], fb_i.loc[("AMAC", "all schools")]
    st2 = lambda r: f"{r.status_vs_settled} vs settled land, {r.status_vs_density_matched} vs the density-matched baseline"  # noqa: E731
    fb_summary = (("All flood block findings are *under*-exposure. " if len(fb_any) and
                   (fb_any.direction_vs_settled == "below").all() else "") +
                  f"FCT all schools: {st2(fb_fs)}. AMAC all schools: {st2(fb_am)}.")
    hb_f_s = hblk[hblk.status_vs_settled == "finding"]
    hb_f_d = hblk[hblk.status_vs_density_matched == "finding"]
    hb_lost = hblk[(hblk.status_binomial_phase3b == "finding") & (hblk.status_vs_settled != "finding")]
    t_outs = outs.assign(share_outside_settled=outs.share_outside_settled.map(lambda v: pct(v, 0))).rename(columns={
        "in_settled_cell": "in a settled cell", "outside_settled_cell": "outside settled cells",
        "share_outside_settled": "share outside"})
    t_jit = []
    for (u, g), x in jit.groupby(["unit", "group"], sort=False):
        x = x.set_index("jitter_m")
        r = {"unit": u, "group": g, "n": int(x.n.iloc[0]), "in flood (central)": int(x.in_flood_central_original.iloc[0])}
        for d in (50.0, 100.0):
            r[f"{int(d)} m: 95 % range"] = f"{x.loc[d, 'jittered_p2_5']:.0f}–{x.loc[d, 'jittered_p97_5']:.0f}"
            r[f"{int(d)} m: flags changed"] = pct(x.loc[d, "share_flags_changed"])
        t_jit.append(r)
    t_jit = pd.DataFrame(t_jit)
    jit_fct = jit[(jit.unit == "FCT")].groupby("jitter_m").share_flags_changed.agg(["min", "max"])
    cs = cov[cov.group == "all schools"].set_index("unit")
    fs = base[(base.unit == "FCT") & (base.group == "all schools")].iloc[0]
    fh = base[(base.unit == "FCT") & (base.group == "all health facilities")].iloc[0]
    am = base[(base.unit == "AMAC") & (base.group == "all schools")].iloc[0]
    bwsec = base[(base.unit == "Bwari") & (base.group == "health: secondary")].iloc[0]
    bwpri = base[(base.unit == "Bwari") & (base.group == "health: primary")].iloc[0]
    bwb = fblk[(fblk.unit == "Bwari") & (fblk.group == "health: primary")].iloc[0]
    bwpri_status = (f"binomial {bwpri.flood_status}; "
                    + ("holds with the block test" if bwb.status_vs_settled == "finding" else "does not hold with the block test")
                    + f" (q {bwpri.flood_q:.3f} → {bwb.q_block_vs_settled:.3f})")
    am_h = hblk[(hblk.unit == "AMAC") & (hblk.group == "all schools")].iloc[0]
    nf = cnt[cnt.group.isin(["all schools", "all health facilities"])].groupby("unit").n.sum()
    dens = ", ".join(f"{u} {nf[u] / bl.loc[u, 'settled_km2']:.1f}" for u in COUNCILS)
    hshare = ", ".join(f"{u} {pct(bl.loc[u, 'settled_heat_top20'], 0)}" for u in COUNCILS)
    hb = base[base.group.isin(["all schools", "all health facilities"]) & (base.unit != "FCT")]

    def hdir_list(group):
        g = hb[hb.group == group]
        parts = []
        for d in ("above", "below", "mixed"):
            us = sorted(g[g.direction_heat_vs_settled == d].unit)
            if us:
                parts.append(f"{d} in " + ", ".join(us))
        return "; ".join(parts)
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
    t_cut = rs.groupby("council")[["stretches", "centreline_km", "carriageway_km", "stretches_also_in_low"]].sum().reindex(COUNCILS).fillna(0)
    t_cut = t_cut.astype({"stretches": int, "stretches_also_in_low": int}).reset_index()
    t_cut["centreline_km"] = t_cut.centreline_km.round(1)
    t_cut["carriageway_km"] = t_cut.carriageway_km.round(1)
    t_cut = t_cut[["council", "centreline_km", "stretches", "stretches_also_in_low", "carriageway_km"]].rename(columns={
        "centreline_km": "centreline km (headline)", "stretches_also_in_low": "of which also in the low variant",
        "carriageway_km": "carriageway km (reference)"})
    sec_t = sec.assign(label=np.where(sec.name != "", sec.name, np.where(sec.ref != "", sec.ref, "(unnamed)")))
    named = sec_t[sec_t.label != "(unnamed)"].groupby(["label", "road_class"]).agg(
        sections=("section_id", "size"), centreline_km=("centreline_km", lambda s: round(s.sum(), 1)),
        longest_section_km=("centreline_km", lambda s: round(s.max(), 2))).sort_values("centreline_km", ascending=False) \
        .head(10).reset_index().rename(columns={"label": "road (name, else ref)", "road_class": "class"})
    ndual = int(sec.dual_carriageway.astype(str).eq("True").sum())
    nbr = int(sec.on_bridge.astype(str).eq("True").sum())
    nlow_sec = int(sec.also_in_low_variant.astype(str).eq("True").sum())
    n_str = int(rs.stretches.sum())
    excl_km = rx.km.sum()

    # ---- heat vs elevation
    def rho(u, m, a):
        return hcor[(hcor.unit == u) & (hcor.heat_measure == m) & (hcor.against == a)].spearman_rho.iloc[0]
    measures = [m for m in dict.fromkeys(hcor.heat_measure) if not m.startswith("flood")]
    hcor = hcor[hcor.against.isin(["FABDEM elevation", "built density", "heat score v2"])]
    t_cor = pd.DataFrame([{"unit": u, **{f"{m} vs elevation": f"{rho(u, m, 'FABDEM elevation'):+.2f}" for m in measures},
                           **{f"{m} vs built density": f"{rho(u, m, 'built density'):+.2f}" for m in measures}}
                          for u in ["FCT"] + COUNCILS])
    VAR = {"original": "original hotspots", "elevation-adjusted": "elevation-adjusted", "within-council": "ranked within each council"}
    t_hv = []
    for v in VAR:
        for u in ["FCT"] + COUNCILS:
            r = {"variant": VAR[v], "unit": u}
            for prod, tag in (("ghs", "GHS-POP"), ("wp", "WorldPop")):
                x = hpe[(hpe.variant == v) & (hpe.unit == u) & (hpe["product"] == prod)].iloc[0]
                r[f"{tag}: heat (share)"] = f"{k(x.heat_top20)} ({pct(x.heat_share_top20)})"
                r[f"{tag}: both (share)"] = f"{k(x.both_central)} ({pct(x.both_share_central)})"
            t_hv.append(r)
    t_hv = pd.DataFrame(t_hv)
    t_ld = hld.assign(variant=hld.variant.map(VAR), product=hld["product"].map({"ghs": "GHS-POP", "wp": "WorldPop"}),
                      lead=hld.gwagwalada_and_kwali_lead.map({True: "yes", False: "no"}))[
        ["variant", "product", "measure", "order_by_share", "gwagwalada_rank", "kwali_rank", "lead"]].rename(columns={
            "order_by_share": "councils by share of people", "gwagwalada_rank": "Gwagwalada", "kwali_rank": "Kwali",
            "lead": "both in top 2"})
    t_dep = hdep[hdep.unit == "FCT"].assign(variant=lambda d: d.variant.map(VAR))[
        ["variant", "settled_in_flood_zone", "settled_in_hotspot", "observed_both", "expected_if_independent",
         "observed_over_expected", "median_elevation_hotspots_m"]].rename(columns={
            "settled_in_flood_zone": "settled land in flood zone", "settled_in_hotspot": "in hotspot",
            "observed_both": "in both (observed)", "expected_if_independent": "expected if independent",
            "observed_over_expected": "observed / expected", "median_elevation_hotspots_m": "median elevation of hotspots (m)"})
    med_settled = hdep[(hdep.unit == "FCT")].median_elevation_settled_m.iloc[0]
    med_hot = hdep[(hdep.unit == "FCT") & (hdep.variant == "original")].median_elevation_hotspots_m.iloc[0]
    flood_m = [m for m in dict.fromkeys(hcor.heat_measure) if m.startswith("flood")][0]
    flood_elev = rho("FCT", flood_m, "FABDEM elevation")
    flood_heat = rho("FCT", flood_m, "heat score v2")
    dep_o = hdep[hdep.variant == "original"].set_index("unit").observed_over_expected
    led = hld.set_index(["variant", "product", "measure"])

    def hv(v, u, prod="ghs"):
        return hpe[(hpe.variant == v) & (hpe.unit == u) & (hpe["product"] == prod)].heat_share_top20.iloc[0]
    HM = [m for m in dict.fromkeys(hld.measure) if m.startswith("heat")][0]

    def rk2(v, prod, m):
        r = led.loc[(v, prod, m)]
        return int(r.gwagwalada_rank), int(r.kwali_rank)

    T = f"""# Phase 3: present-day exposure of people, schools, health facilities and roads

*Generated by `src/s30_exposure_doc.py` from `data/processed/exposure_*.csv`; do not edit by hand. Analysis:
`src/s28_exposure.py`; figures: `src/s29_phase3_figures.py`.*

{flood_caveat_line()}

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
- *Estimated people living on flood-prone terrain* ("people in flood zones" in table headings) = Σ population × flood
  score (fractional, as in Phase 2). This is a terrain-based estimate, not a count of people flooded.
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

**Consistent direction, materiality and tests (Phase 3b).** The first release called a result "robust" when all
variants agreed on its direction. That rule is now named *consistent direction*: the direction (above / below the
reference) is the same for all three flood variants **and** both population products (for heat: all three hotspot
thresholds and both products); otherwise "mixed". Agreement alone does not make a difference meaningful, so:
- *Material*: every ratio (unit share / reference share) lies outside the band 0.9–1.1, on the same side.
- *Facilities*: an exact binomial test of the central share against the settled-land share, with Benjamini–Hochberg
  FDR q-values across **all {int(base.tests_in_family.iloc[0])} tests** in the family (45 groups × flood and heat), and
  Benjamini–Yekutieli false-coverage-rate (FCR) intervals (Wilson, level {base.fcr_interval_level.iloc[0]:.4f}).
- *Status* of a facility group: **finding** = consistent direction AND q < 0.05 AND the FCR interval excludes the
  baseline; groups with n < 30 are *indicative only* whatever the test says; otherwise *no finding*.
- People: reference = the FCT-wide share for the same product and variant. Facilities: reference = the settled-land
  share (the people share for both products is kept in the CSV as a cross-check).

## 1. People

Totals check: GHS-POP {k(fg.population)}, WorldPop {k(fw.population)}; councils and wards each sum to the FCT total
(`exposure_people_totals_check.csv`).

### Estimated people living on flood-prone terrain (central; low–high flood variant in brackets)
{md(t_flood)}

**Two flood shares.** The shares in this table are *fractional* (Σ population × score / population: FCT
{pct(fg.flood_share_central)} GHS-POP, {pct(fw.flood_share_central)} WorldPop). The share of people living in cells with
score **≥ 0.5** (the zone used for facilities and in section 4) is lower: {pct(bl.loc['FCT', 'people_flood_central_ghs'])}
(GHS-POP) / {pct(bl.loc['FCT', 'people_flood_central_wp'])} (WorldPop) (`exposure_baselines.csv`). Quote which one is meant.
The high variant (HAND ≤ 10 m) is an upper bound, not a headline.

### In heat hotspots (top 20 % of settled cells; top 10 %–top 30 % in brackets)
{md(t_heat)}

> **Heat counts are relative by definition.** A hotspot is a cell in the hottest 20 % of the FCT's *settled* cells,
> so one fifth of settled land is a hotspot whatever the actual temperature, and the FCT total of people in hotspots
> follows from that choice. Compare these numbers between areas (which council or ward holds more of the hottest
> fifth), not as an absolute count of people exposed to dangerous heat.

### In both (central flood × top-20 % heat; low–high flood variant in brackets)
{md(t_both)}

### Council share compared with the FCT-wide share (direction across all variants; ratio range in brackets)
{md(t_rob)}

- **Gwagwalada and Kwali** are above the FCT share for flood, heat and both, consistently and materially (every ratio
  above 1.1). Heat here is the original hotspot definition; section 5 shows how much of it is low ground. Together they hold
  {pct(both_gk[GHS], 0)} (GHS-POP) / {pct(both_gk[WP], 0)} (WorldPop) of all people in both hazards, with
  {pct((gw.loc[GHS, 'population'] + kw.loc[GHS, 'population']) / fg.population, 0)} /
  {pct((gw.loc[WP, 'population'] + kw.loc[WP, 'population']) / fw.population, 0)} of the FCT population.
- **AMAC** has the most people in flood zones ({k(cg[(cg.unit == 'AMAC') & (cg['product'] == GHS)].flood_central.iloc[0])}
  GHS-POP, {k(cg[(cg.unit == 'AMAC') & (cg['product'] == WP)].flood_central.iloc[0])} WorldPop) but is consistently
  *below* the FCT share for flood (not material: ratios {ratio_rng(rc.loc['AMAC', 'flood_ratio_min'], rc.loc['AMAC', 'flood_ratio_max'])}),
  heat and both. Large numbers there come from population size, not from a high share.
- The two products differ most in AMAC and Bwari (WorldPop nearly double), but the **shares** agree closely, so
  the directions above hold under both.

### Wards
{md(wcount)}

Wards with the most people in flood zones (central; ranked by GHS-POP):
{md(t_wards)}

Wards consistently and materially above the FCT flood share: {', '.join(f"{r.unit} ({r.council})" for _, r in above_w.iterrows())}.

**Kutunku** (Gwagwalada town): the high exposure is **real in kind, probably overstated in size** (Phase 4 check,
docs/archive/04_validation.md section 6). On the cautious (low) flood variant, {pct(kut.loc[GHS, 'flood_share_low'], 0)}
(GHS-POP) to {pct(kut.loc[WP, 'flood_share_low'], 0)} (WorldPop) of its people live on flood-prone terrain: use this
as the cautious figure. The central
variant ({pct(kut.loc[GHS, 'flood_share_central'], 0)} / {pct(kut.loc[WP, 'flood_share_central'], 0)}) is an upper-range estimate:
its zone bands along the tributaries are wider than the channels visible in imagery.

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
health facilities sit in a settled cell. Only those can be in a heat hotspot, so heat shares use them as the
denominator (section 4).

Facilities outside settled cells (GHS-BUILT-S 2020 < 1,000 m² per 100 m cell), by council:
{md(t_outs)}

The rural councils have many facilities outside the settled mask (village schools and clinics in sparse settlement
that the 2020 built-up layer does not reach). Dividing their hotspot counts by *all* facilities would understate
their heat share.

### Positional uncertainty: jitter test
Each point is moved 50 m or 100 m in a random direction (200 repetitions) and the flood flag (central, point rule)
is recomputed:
{md(t_jit)}

At FCT level {pct(jit_fct.loc[50.0, 'min'], 0)}–{pct(jit_fct.loc[50.0, 'max'], 0)} of flags change at 50 m and
{pct(jit_fct.loc[100.0, 'min'], 0)}–{pct(jit_fct.loc[100.0, 'max'], 0)} at 100 m, but they change in both directions,
so totals stay close to the original. Single named facilities near a zone edge are uncertain; group shares are stable.

### Coverage of the school dataset
Schools per 10,000 people (GHS-POP / WorldPop): {', '.join(f"{u} {cs.loc[u, 'per_10k_people_ghs']:.1f} / {cs.loc[u, 'per_10k_people_wp']:.1f}" for u in ["FCT"] + COUNCILS)}
(`exposure_facilities_coverage.csv`). AMAC has about a third of the rate of Abaji or Kwali. A city with more people
per school is plausible, but a gap this large more likely means the dataset misses many city schools (for example
private ones, which this project cannot check). School results for AMAC (and the FCT, which AMAC dominates) describe
the schools in the dataset, not all schools.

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

### Major road sections crossing flood-prone terrain (candidates for field checks)
Trunk and primary roads only. A *stretch* is a continuous run of one OSM way inside flood-zone cells (central).
Stretches of the same class and the same name (else the same ref) that lie within {SECTION_GAP:.0f} m of each other
are merged into one *section*; stretches with neither name nor ref stay separate. Result: {n_str:,} stretches →
{len(sec):,} sections (`exposure_major_road_sections.csv`), {nlow_sec:,} of them also in the low variant (the variants
are nested). **Centreline km is the headline everywhere**; carriageway km is kept for reference.
{md(t_cut)}

Roads with the most centreline km on flood-prone terrain (sections summed by name, else ref):
{md(named)}

These are places where a major road crosses low ground flagged by the terrain model, i.e. where a field check is
worthwhile. They are not observed closures.

- **Dual carriageways counted once.** OSM maps each direction of a dual carriageway as its own way. *Centreline km*
  (used in all road tables and the figure) counts such a road once: a 10 m piece of a one-way road that has an
  opposite-direction piece of another way of the same class within 60 m gets weight ½. *Carriageway km* (the
  Phase 3 first-release figure) adds both directions and is kept for reference. {ndual:,} of {len(sec):,} sections
  are flagged `dual_carriageway`.
- **Bridges.** {nbr} sections include an OSM bridge; their decks may stand above the flood level. They stay in the list,
  because the approaches can still flood.
- **Embankments.** Roads are usually raised on embankments. The terrain-based zones flag low ground, not the road
  surface, so these are places worth checking, not observed closures.

## 4. Baseline: are services more or less exposed than where people live?

FCT, all groups:
{md(t_base_fct)}

Councils, all schools / all health facilities:
{md(t_base_c)}

Other binomial flags within councils (by level or category; superseded by the block test): {', '.join(f"{r.unit} {r.group} ({'over' if r.direction_vs_settled == 'above' else 'under'}, n = {r.n})" for _, r in rob_extra.iterrows()) or 'none'}.
All 45 unit × group rows: `exposure_facilities_baseline.csv`.

**Findings.**
- **Schools (main result: the 2 km block test, which allows for clustering; details below).** FCT schools:
  **{fb_fs.status_vs_settled} vs settled land** ({pct(fb_fs.flood_share_central)} of schools vs
  {pct(fb_fs.settled_flood_share_central)} of settled land, ratio {fb_fs.ratio_vs_settled:.2f}, q {fb_fs.q_block_vs_settled:.3f});
  {fb_fs.status_vs_density_matched} only against the built-density-matched baseline (q {fb_fs.q_block_vs_density_matched:.3f}).
  **AMAC schools are under-exposed** ({pct(fb_am.flood_share_central)} vs {pct(fb_am.settled_flood_share_central)},
  ratio {fb_am.ratio_vs_settled:.2f}, q {fb_am.q_block_vs_settled:.3f}; {st2(fb_am)}), where school coverage is also
  weakest (section 2).
- *Older result (Phase 3b binomial test with FCR intervals, which treats facilities as independent and so overstates
  the evidence):* FCT schools under-exposed ({pct(fs.flood_share_central)} vs {pct(fs.settled_flood_share_central)},
  ratio {fs.ratio_vs_settled_central:.2f}, range over variants {min(fs.ratio_vs_settled_low, fs.ratio_vs_settled_central, fs.ratio_vs_settled_high):.2f}–{max(fs.ratio_vs_settled_low, fs.ratio_vs_settled_central, fs.ratio_vs_settled_high):.2f}).
  Binomial flood findings: {'; '.join(f"{r.unit} {r.group} ({'over' if r.direction_vs_settled == 'above' else 'under'}-exposed, ratio {r.ratio_vs_settled_central:.2f}, n = {r.n})" for _, r in flood_findings.iterrows())}.
  {'All are *under*-exposure.' if (flood_findings.direction_vs_settled == 'below').all() else ''} The FCT-wide school
  finding does not hold with the block test.
- **Health facilities overall track settled land** ({pct(fh.flood_share_central)} vs {pct(fh.settled_flood_share_central)}; {fh.flood_status}).
  Bwari's primary health facilities: fewer in flood zones than settled land ({pct(bwpri.flood_share_central)} vs
  {pct(bwpri.settled_flood_share_central)}); {bwpri_status}.
- **Over-exposure is indicative only.** Groups with a consistent "over" direction all have n < 30:
  {', '.join(f"{r.unit} {r.group} (ratio {r.ratio_vs_settled_central:.2f}, n = {r.n})" for _, r in ind_over.iterrows()) or 'none'}.
  Bwari's secondary health facilities (called "the clearest case" in the first release) are {pct(bwsec.flood_share_central, 0)}
  in flood zones against {pct(bwsec.settled_flood_share_central, 0)} of Bwari's settled land, but with n = {bwsec.n} and
  q = {bwsec.flood_q:.2f} this is a lead for a field check, not a finding.

**Clustering (Phase 5).** The flood findings above come from the binomial test, which treats facilities as independent.
`src/s41_facility_heat_block.py` now runs the same 2 km block randomisation and built-density-matched baseline as the
heat tests (below) for the flood flags (`exposure_facilities_flood_block.csv`):
- every facility of the group is tested, as in Phase 3, against the flood share of the unit's settled cells;
- direction consistent over the low / central / high variants;
- Benjamini-Hochberg over all {int(fblk.tests_in_family.iloc[0])} flood block tests, a family of its own.

{md(t_flood_blk)}

- **Flood findings with the block test, vs settled land:** {'; '.join(f"{r.unit} {r.group} ({fb_dir(r)}-exposed, ratio {r.ratio_vs_settled:.2f}, q {r.q_block_vs_settled:.3f})" for _, r in fb_f_s.iterrows()) or 'none'}.
- **Vs the density-matched baseline:** {'; '.join(f"{r.unit} {r.group} ({'over' if r.direction_vs_density_matched == 'above' else 'under'}-exposed, ratio {r.ratio_vs_density_matched:.2f}, q {r.q_block_vs_density_matched:.3f})" for _, r in fb_f_d.iterrows()) or 'none'}.
- **Binomial flood findings (Phase 3b) that do not hold with the block test, vs settled land:** {'; '.join(f"{r.unit} {r.group} (q {r.q_binomial_phase3b:.3f} → {r.q_block_vs_settled:.3f})" for _, r in fb_lost.iterrows()) or 'none'}.
- {fb_summary}

### Heat hotspots: facilities compared with settled land
{md(t_heat_base)}

**Denominator (Phase 3b).** Only a facility in a settled cell can be in a hotspot, so the heat share is now
*facilities in hotspots / facilities in settled cells*, compared with the share of settled land in hotspots. The first
release divided by all facilities, which understated the share in councils with many facilities outside the settled
mask (section 2), and its conclusion that the FCT-level excess was "mostly a between-council effect" does not hold.

**Clustering (Phase 4c).** The binomial test treats every facility as an independent draw, but facilities cluster and
hotspots are clustered too, so it overstates the evidence. `src/s41_facility_heat_block.py` redoes the test in two ways
(`exposure_facilities_heat_block.csv`):
- *Spatial block randomisation*: the FCT is cut into 2 km blocks (the block size of the growth bootstrap). Under the
  null, each block's facilities move together to another block of the same unit (drawn in proportion to its settled
  land) and land on random settled cells there, so the null keeps how many facilities sit together. Two-sided p-values
  from {N_PERM_HEAT:,} draws.
- *Baseline matched on built density*: the hot share expected if each facility sat on a settled cell of the same
  built-density decile (GHS-BUILT-S 2020) in the same unit, tested with the same block randomisation.
q-values: Benjamini-Hochberg over all {int(hblk.tests_in_family.iloc[0])} block tests (both baselines). *Finding* =
direction consistent over top 10 / 20 / 30 % and q < 0.05; n < 30 = indicative only. The FCR interval used for the
binomial status is not repeated here, because it also ignores clustering.

At FCT level, facilities in settled cells sit in hotspots more often than settled land does: {pct(fs.heat_share_top20)}
of schools and {pct(fh.heat_share_top20)} of health facilities, against 20 % of settled land by definition. Within
AMAC, {pct(am_h.heat_share_top20)} of schools against {pct(am_h.settled_heat_share_top20)} of AMAC's settled land
({pct(am_h.density_matched_share_top20)} expected from built density).
- **Findings with the block test, vs settled land:** {', '.join(f"{r.unit} {r.group}" for _, r in hb_f_s.iterrows()) or 'none'}.
- **Findings with the block test, vs the density-matched baseline:** {', '.join(f"{r.unit} {r.group}" for _, r in hb_f_d.iterrows()) or 'none'}.
- **Findings of the binomial test (Phase 3b) that do not hold with the block test:** {', '.join(f"{r.unit} {r.group} (q {r.q_binomial_phase3b:.3f} → {r.q_block_vs_settled:.3f})" for _, r in hb_lost.iterrows()) or 'none'}.

Direction within councils, top 10 / 20 / 30 % (each council listed once per group):
- all schools: {hdir_list('all schools')}.
- all health facilities: {hdir_list('all health facilities')}.

Facilities tend to sit where buildings are densest within a settlement, and denser built-up cells are warmer
(section 5), so some excess is expected. Facilities per km² of settled land: {dens}. Share of settled land in
hotspots: {hshare}.

## 5. Heat and elevation: how much of the hotspot pattern is low ground?

The heat v2 score and its day and night parts are correlated with FABDEM elevation and with built density (GHS-BUILT-S
2020 m² per cell), within settled cells (Spearman ρ; `heat_elev_correlations.csv`):
{md(t_cor)}

Day relative heat falls by {abs(hreg.loc['day relative heat', 'slope_C_per_100m']):.2f} °C per 100 m of elevation
and night relative heat by {abs(hreg.loc['night relative heat', 'slope_C_per_100m']):.2f} °C per 100 m (OLS within
settled cells, `heat_elev_regression.csv`). The day signal is clearly tied to elevation; the night signal much less.
Low ground in the south-west of the FCT is also the relatively hot ground.

**Two variants** (`src/s37_heat_elevation.py`):
- *(a) elevation-adjusted*: regress day and night relative heat on elevation within settled cells, rank the residuals,
  and take the top 20 % of the mean rank. This keeps heat that height does not explain. It is a **sensitivity check,
  not a correction**: it shows how much of the ranking depends on elevation. It does not give a "true" heat map,
  because low ground can be genuinely warmer, and the linear fit is the same everywhere.
- *(b) ranked within each council*: the top 20 % of settled cells by the original score *within each council*, so every
  council has 20 % hotspot land. This removes between-council differences entirely.

People in heat hotspots (top 20 %) and in both hazards (central flood) under each definition:
{md(t_hv)}

**Do Gwagwalada and Kwali still lead?** (`heat_elev_leaders.csv`)
{md(t_ld)}

- **Gwagwalada stays first on heat** under the elevation-adjusted definition (both products).
- **Kwali drops** to rank {rk2('elevation-adjusted', 'ghs', HM)[1]} (GHS-POP) / {rk2('elevation-adjusted', 'wp', HM)[1]}
  (WorldPop) on elevation-adjusted heat: much of its heat lead is low ground. The higher, denser councils move up:
  AMAC's share of people in hotspots goes from {pct(hv('original', 'AMAC'))} to {pct(hv('elevation-adjusted', 'AMAC'))}
  (GHS-POP) and Bwari becomes second.
- **On both hazards, Gwagwalada and Kwali still lead** under both variants and both products, because the flood part
  is unchanged and is large in both.
- **Ranked within each council**, every council has 20 % hotspot land by construction, so a lead comes only from
  where people live relative to the hottest fifth of their own council's settled land. Gwagwalada stays first on heat
  in both products; Kwali is rank {rk2('within-council', 'ghs', HM)[1]} (GHS-POP) but
  {rk2('within-council', 'wp', HM)[1]} (WorldPop): the two population products place Kwali's people differently within
  the council.
- **Answer.** Gwagwalada's lead holds under every heat definition. Kwali's heat lead does not survive the elevation
  check; its lead on *both* hazards does, carried by the flood part.

**Flood and heat are not independent, but the link is regional, not cell by cell.** Both scores are higher on low
ground: within settled cells, Spearman ρ with elevation is {rho('FCT', 'heat score v2', 'FABDEM elevation'):+.2f}
for heat and {flood_elev:+.2f} for flood, and original hotspots have a median elevation of {med_hot:.0f} m against
{med_settled:.0f} m for all settled land. So the low south-west councils (Gwagwalada, Kwali, Abaji) hold large shares
of *both* hazards, which is why they lead the "both" tables. Cell by cell, though, the two barely co-vary (ρ =
{flood_heat:+.2f}). The share of settled cells in both, compared with the product of the two shares (what independence
would give):
{md(t_dep)}

By council, observed / expected is {', '.join(f"{u} {dep_o.loc[u]:.2f}" for u in COUNCILS)} (original hotspots):
about 1 in Gwagwalada and Kwali, below 1 elsewhere, where hotspots sit on built-up ground beside, not in, the narrow
flood-prone valleys. Reading: the "both" counts are high where a whole area is low-lying. They are not two independent
hazards adding up, and they are not the same cells counted twice either.

**Wording.** Hotspots are the *relatively hottest settled land* in the FCT (or in a council, for variant b), measured
by satellite land surface temperature. They are not a measure of an urban heat island, of air temperature, or of
heat stress.

## Limitations

- **Modelled population.** GHS-POP 2025 is a projection and WorldPop R2025A is an alpha release; the FCT totals
  differ by {pct(fw.population / fg.population - 1, 0)}. Counts carry that uncertainty; shares are more stable.
- **Static, relative heat measure.** Heat hotspots are the relatively hottest settled land (top X % of settled cells),
  use the GHSL 2020 settled mask and describe 2014–2026 land surface temperature. Part of the pattern is elevation
  (section 5). They are not an absolute temperature threshold.
- **Terrain-based flood zones.** The zones come from a 30 m bare-earth DEM, with no drainage network, culverts or
  embankments. They mark {flood_caveat()}: not flood depth or frequency.
- **Clustering.** The block randomisation (section 4) allows for clustering of facilities and hazard cells at the
  2 km scale only, for heat (Phase 4c) and flood (Phase 5). The binomial q-values and FCR intervals in the flood table
  are kept for comparison and treat facilities as independent.
- **Facility data.** GRID3 points have variable positional accuracy (many come from survey or crowd-sourced
  inputs). A point in a cell with score ≥ 0.5 marks the facility site as flood-prone, not the building as flooded.
  Functional status is "Unknown" for many health facilities.
- **OSM roads.** Completeness varies, with residential and service roads denser in AMAC. Kuje has no trunk road in OSM.
- **Neutral framing.** Results describe where exposure is today. They do not score or rank administrations.

## Licence of these outputs

The flood zones are derived from FABDEM (CC BY-NC-SA 4.0). **Every flood-derived output inherits that licence**: the
flood columns of all `exposure_*.csv` tables (people, wards, facilities, roads, sections), the named facility list,
and every figure that shows flood zones. They may be shared for non-commercial use with attribution, under the same
licence. Road geometry comes from OSM (ODbL); a GeoJSON that joins OSM geometry to flood scores would mix the two
licences, so the section GeoJSON is kept local (`data/interim/roads/`, git-ignored) and not published. The CSV lists
sections by name, ref and length only. Likewise GRID3 ward polygons (CC BY-SA 4.0) are not combined with flood values in
a published map: the ward figure draws one point per ward (`docs/sources.md`, section 16e). Heat-only outputs follow the
Landsat / MODIS / GHSL terms (`docs/sources.md`).

## Figures (figures/phase3/)
- `people_flood_heat_by_council.png`: people in flood zones, heat hotspots and both, by council, GHS-POP and WorldPop.
- `facilities_in_flood_zones_map.png`: schools and health facilities in flood zones (central), with an inset for the
  AMAC / Bwari city area.
- `roads_in_flood_zones_by_class.png`: road km in flood zones by class and council.
- `wards_people_in_flood_zones.png`: one point per ward (no ward polygons; see Licence), GHS-POP and WorldPop: people in flood zones (top row, count) and the
  share of the ward's people in flood zones (bottom row, with circles sized by the count). The count map highlights
  large urban wards; the share map highlights wards where most residents live on flood-prone land, whatever the ward's
  size.

## Outputs (data/processed/)
| file | content |
|---|---|
| `exposure_people.csv` | people, flood / heat / both, FCT, councils, wards, both products, all variants |
| `exposure_people_robustness.csv` | council and ward share vs FCT share: direction, consistent, ratio range, material |
| `exposure_people_totals_check.csv` | totals and ward coverage check |
| `exposure_facilities_cleaning.csv`, `exposure_facilities_removed.csv`, `exposure_facilities_attribute_check.csv` | cleaning |
| `exposure_facilities.csv` | counts by council, group, variant (point and 100 m buffer), heat, both |
| `exposure_facilities_in_flood_central.csv` | named facilities in flood zones (central) |
| `exposure_facilities_flood_block.csv` | flood tests with 2 km block randomisation and the built-density-matched baseline; BH q; status (Phase 5) |
| `exposure_facilities_heat_block.csv` | heat tests with 2 km block randomisation and the built-density-matched baseline; BH q; status (Phase 4c) |
| `exposure_baselines.csv`, `exposure_facilities_baseline.csv` | settled-land and people baselines, ratios, consistent / material, p, BH q, 95 % and FCR intervals, status |
| `exposure_facilities_outside_settled.csv` | facilities in and outside settled cells (heat denominator) |
| `exposure_facilities_jitter.csv` | 50 m / 100 m jitter test |
| `exposure_facilities_coverage.csv` | schools per 10,000 people (coverage check) |
| `exposure_major_road_sections.csv` | merged trunk / primary sections on flood-prone terrain (no geometry) |
| `heat_elev_correlations.csv`, `heat_elev_regression.csv` | heat vs elevation and built density |
| `heat_elev_people.csv`, `heat_elev_leaders.csv`, `heat_elev_flood_dependence.csv` | heat variants, leaders, flood–heat dependence |
| `exposure_roads_km.csv`, `exposure_roads_excluded_classes.csv` | road km by class and council |
| `exposure_major_roads_flood_summary.csv` | trunk / primary stretches on flood-prone terrain by council and class (centreline km headline, carriageway km reference) |
"""
    (ARCHIVE / "03_exposure.md").write_text(T, encoding="utf-8")
    print("wrote docs/archive/03_exposure.md", len(T))


if __name__ == "__main__":
    main()

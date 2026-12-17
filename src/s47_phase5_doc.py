"""Phase 5 documents, generated from CSVs.

- docs/archive/05_satellite_check.md: the pre-registered plan block (between <!-- plan:start --> and <!-- plan:end -->) is
  kept byte for byte as committed in PLAN_COMMIT (its SHA-256 is checked); only the results section after it is
  (re)written.
- docs/archive/05_panel.md: exposure split, planned city vs satellite towns, ward indicator panel.
"""
import hashlib

import numpy as np
import pandas as pd

from src.caveats import event_counts_sentence, flood_caveat_line
from src.config import ARCHIVE, PROCESSED

SAT = PROCESSED / "satellite"
PLAN_COMMIT = "ff71c8ae77648b7f353eb6d1dd880524b818c885"  # was b0a7e2a, 3ccf221, 1d47b25, 8274c32 (history rewrites, 17 Dec 2026)
PLAN_SHA256 = "e8269c22f6962e2abd6755ff88f9a2c94d58d10856f2c353052ff8b2d47b1487"
START, END = "<!-- plan:start -->", "<!-- plan:end -->"
SCREEN = "flood-prone terrain (screening layer)"
GFM_NOTICE = "Contains modified Copernicus Emergency Management Service information 2026"
REWRITE_NOTE = ("Git history was rewritten four times on 17 Dec 2026, before the first push. First rewrite: a source URL "
                "that named a flood victim was removed. Second rewrite (Phase 5c): one missing person's personal details, "
                "a street and a nearby landmark were replaced by \"one person missing\" and \"(withheld)\" in every "
                "commit. Third rewrite: the URL of the article that names the missing person, and its headline, were "
                "removed from every commit (the URL is held privately). Fourth rewrite (pre-push): the file "
                "data/processed/exposure_major_roads_flood.geojson, deleted in Phase 3b because it joined OSM road "
                "geometry (ODbL) to FABDEM-derived flood scores (CC BY-NC-SA 4.0), was removed from every commit. "
                "Commit hashes from Phase 3 onward changed (plan commit b0a7e2a, then 3ccf221, then 1d47b25, then "
                "8274c32, is now ff71c8a); the plan commit still contains only the plan file, and the plan block is "
                "byte-identical.")
REWRITE_HASHES = (  # (commit subject, original, after the 1st, 2nd and 3rd rewrites, current), oldest first
    ("Phase 3: exposure of people, schools, clinics and roads", "bf1505c", "bf1505c", "bf1505c", "bf1505c", "d806425"),
    ("Phase 4: validation against reported flood events", "4b85da9", "30b4f2d", "7cd4b5c", "3150972", "a9648c4"),
    ("Phase 3b: peer-review revisions", "b64cc0c", "6a10338", "9b9857c", "7b0c1b0", "e4085ed"),
    ("Phase 4b: post-hoc layer validation", "ad6dec6", "6757805", "bb60442", "afdc299", "b6ddd01"),
    ("Phase 4c: second peer-review fixes", "4bc654e", "9acb7cd", "da16c92", "4b09217", "ee8d47a"),
    ("Phase 5 plan: satellite flood check", "b0a7e2a", "3ccf221", "1d47b25", "8274c32", "ff71c8a"),
    ("Phase 5: satellite check, exposure split, ward panel", "f5fee55", "33adcf2", "98be3fc", "2787375", "1a7187d"),
    ("Record history rewrite, confirm GFM licence, add CEMS caveat", "—", "b558084", "4cdac57", "8c0094f", "4fd1e2e"),
    ("Phase 5b: pre-publication fixes", "—", "83f2551", "388c99e", "f82d551", "71a5007"),
    ("Phase 5c: final pre-publication fixes", "—", "—", "2a48b9d", "340a319", "9b2b3d6"),
    ("Hold the missing-person article URL privately; neutral citation", "—", "—", "—", "dd62931", "83402e8"),
    ("Phase 6a: publication figures, web map, README, methods annex", "—", "—", "—", "809b373", "802f10d"),
    ("Prepare first push to github.com/malikbadmus79-max/abuja-flood-prone-land", "—", "—", "—", "7635343", "5345678"),
    ("Brief: Kwali heading uses the approved wording", "—", "—", "—", "6197c45", "09e89dc"),
)
PLAN_ROW = 5  # index of the plan commit in REWRITE_HASHES
NOT_SEPARABLE = "(consistent with; not separable from terrain)"
RADAR_SENTENCE = ("Satellite radar (rural river valleys only) saw flooding mostly where the map marks flood-prone terrain, "
                  "but both rely on height above drainage, so this is consistent with the map, not an independent test.")
CEMS_NOT_WARNING = ("CEMS data are for information only and are not an early warning; flood-prone terrain in this "
                    "project is a screening layer, not a forecast or warning.")


def rewrite_table():
    q = lambda h: h if h == "—" else f"`{h}`"  # noqa: E731
    rows = "\n".join(f"| {s} | {q(o)} | {q(a)} | {q(b)} | {q(c)} | {q(n)} |" for s, o, a, b, c, n in REWRITE_HASHES)
    return ("| Commit | Original hash | After first rewrite | After second rewrite | After third rewrite | Current hash |\n"
            "|---|---|---|---|---|---|\n" + rows)


def verdict_label(layer, verdict):
    """Pre-registered verdict; for flood v2 and the fluvial zone an 'agrees' is not separable from terrain (Phase 5b)."""
    if verdict.startswith("agrees") and not layer.startswith("pluvial"):
        return f"{verdict} {NOT_SEPARABLE}"
    return verdict


def pct(v, d=1):
    return f"{100 * v:.{d}f} %"


def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.astype(object).iterrows():  # object rows keep integer columns as integers
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def plan_block(text):
    t = text.replace("\r\n", "\n")
    return t[t.index(START): t.index(END) + len(END)]


def plan_hash(text):
    return hashlib.sha256(plan_block(text).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- 05_panel.md
def split_section():
    s = pd.read_csv(PROCESSED / "exposure_split_summary.csv")
    d = pd.read_csv(PROCESSED / "exposure_split.csv")
    main = s[s.period == "1985–2025"]
    t1 = pd.DataFrame([{"unit": r.unit,
                        "share on flood-prone terrain c.1986 → 2025": f"{pct(r.share_start_central)} → {pct(r.share_end_central)}",
                        "change (people)": f"{r.change_central:+,}", "growth part": f"{r.growth_part_central:+,}",
                        "shift part": f"{r.shift_part_central:+,}",
                        "shift, % of change (low–high)": f"{r.shift_pct_central:+.1f} % ({r.shift_pct_min:+.1f} to {r.shift_pct_max:+.1f})",
                        "class": r["class"]} for _, r in main.iterrows()])
    late = s[s.period == "2020–2025"]
    t2 = pd.DataFrame([{"unit": r.unit, "product": r["product"].split(" (")[0], "change (people)": f"{r.change_central:+,}",
                        "growth part": f"{r.growth_part_central:+,}", "shift part": f"{r.shift_part_central:+,}",
                        "shift, % of change (low–high)": f"{r.shift_pct_central:+.1f} % ({r.shift_pct_min:+.1f} to {r.shift_pct_max:+.1f})",
                        "class": r["class"]} for _, r in late.iterrows()])
    councils = main[main.unit != "FCT"]
    by = lambda c: ", ".join(councils[councils["class"] == c].unit) or "none"  # noqa: E731
    fct = main[main.unit == "FCT"].iloc[0]
    mixed = councils[councils["class"] == "mixed across variants"]
    wp = d[(d["product"].str.startswith("WorldPop")) & (d.flood_variant == "central")]
    wp_shift = (wp.share_end - wp.share_start).abs().max()
    fell = mixed[mixed.share_end_central < mixed.share_start_central].unit.tolist()
    fell_txt = (f" In {', '.join(fell)} the share on flood-prone terrain fell (central), so settlement moved partly"
                f" *away* from it." if fell else "")
    mixed_txt = "; ".join(f"{r.unit}: shift part {r.shift_pct_min:+.0f} % to {r.shift_pct_max:+.0f} % of the change "
                          f"(central {r.shift_pct_central:+.0f} %)" for _, r in mixed.iterrows())
    return f"""## 1. Exposure split: more people, or people settling differently?

People on flood-prone terrain F = population P × share s on flood-prone terrain. The change from c.1986 to 2025 is
split exactly into two parts. There is no residual.
- **Growth part:** (P₁ − P₀) × average share. This is the change if the share had stayed the same.
- **Shift part:** (s₁ − s₀) × average population. This is the change from people settling more, or less, on
  flood-prone terrain.

GHS-POP is the only product with the c.1986 epoch (GHSL 1985; low estimate). WorldPop R2025A has 2020 and 2025 only, so it enters the
2020–2025 split. Flood variants are low / central / high.

The classes were fixed before the numbers were seen. They use the shift part as a share of the change in every
flood variant:
- *mostly growth*: below ±20 %;
- *meaningful shift towards / away from* flood-prone terrain: at least +20 % / at most −20 %;
- *mixed across variants*: anything else.

**c.1986–2025 (GHS-POP):**
{md(t1)}

**In plain words.**
- In the FCT as a whole, {fct.change_central:+,} people (central) were added on flood-prone terrain, and the rise is
  **{fct["class"]}**. The shift part is {fct.shift_pct_central:+.1f} % of the change (range {fct.shift_pct_min:+.1f}
  to {fct.shift_pct_max:+.1f} %).
- Councils whose rise is **mostly growth**: {by("mostly growth")}.
- **Meaningful shift towards** flood-prone terrain: {by("meaningful shift towards flood-prone terrain")}.
- **Meaningful shift away:** {by("meaningful shift away from flood-prone terrain")}.
- **Mixed across variants:** {mixed_txt or "none"}.{fell_txt} How much depends on the flood variant, so the size of
  the shift part is not robust.

**2020–2025, both products:**
{md(t2)}

WorldPop's 2020 and 2025 maps give almost the same share on flood-prone terrain in every unit: the largest change is
{wp_shift * 100:.2f} points. Its 2020–2025 split is therefore nearly all growth by construction. It is a check on the
GHS-POP numbers, not independent evidence on where people settled.
"""


def towns_section():
    t = pd.read_csv(PROCESSED / "towns_comparison.csv")
    pr = lambda s: "–".join(f"{100 * float(x):.1f} %" for x in str(s).split("–"))  # noqa: E731
    e = pd.read_csv(PROCESSED / "towns_growth_eras.csv")
    tab = pd.DataFrame([{"unit": r.unit, "area km²": r.area_km2, "new built-up km² (c.1986–2025)": r.new_built_km2_1986_2025,
                         "growth ratio, all land (range)": f"{r.growth_ratio_all_land:.2f} ({r.growth_ratio_all_land_range})",
                         "growth ratio, developable (range)": f"{r.growth_ratio_developable:.2f} ({r.growth_ratio_developable_range})",
                         "developable, 2 km bootstrap": r.developable_boot2km} for _, r in t.iterrows()])
    pop = pd.DataFrame([{"unit": r.unit,
                         "people on flood-prone terrain, GHS-POP (low–high)": f"{r.on_flood_terrain_ghs:,} ({r.on_flood_terrain_ghs_range})",
                         "share, GHS-POP (low–high)": f"{pct(r.share_on_flood_terrain_ghs)} ({pr(r.share_on_flood_terrain_ghs_range)})",
                         "people, WorldPop (low–high)": f"{r.on_flood_terrain_wp:,} ({r.on_flood_terrain_wp_range})",
                         "share, WorldPop (low–high)": f"{pct(r.share_on_flood_terrain_wp)} ({pr(r.share_on_flood_terrain_wp_range)})"}
                        for _, r in t.iterrows()])
    heat = pd.DataFrame([{"unit": r.unit, "settled km²": r.settled_km2,
                          "settled land in hotspots": pct(r.settled_in_hotspot_share),
                          "elevation-adjusted": pct(r.settled_in_hotspot_elevadj_share),
                          "people in hotspots, GHS-POP / WorldPop": f"{pct(r.people_in_hotspot_share_ghs)} / {pct(r.people_in_hotspot_share_wp)}",
                          "elevation-adjusted, GHS-POP / WorldPop": f"{pct(r.people_in_hotspot_elevadj_share_ghs)} / {pct(r.people_in_hotspot_elevadj_share_wp)}"}
                         for _, r in t.iterrows()])
    eras = e[e.period != "c.1986–2025"].pivot(index="unit", columns="period", values="ratio_developable").reindex(t.unit)
    eras = eras.map(lambda v: f"{v:.2f}").reset_index()
    fcc, rest = t.iloc[0], t.iloc[1]
    most_ghs = t.sort_values("on_flood_terrain_ghs").unit.iloc[-1]
    most_wp = t.sort_values("on_flood_terrain_wp").unit.iloc[-1]
    most_txt = (f"the {most_ghs} has the most people on flood-prone terrain with both population products"
                if most_ghs == most_wp else
                f"the most people on flood-prone terrain are in {most_ghs} (GHS-POP) and {most_wp} (WorldPop)")
    top_share = t.sort_values("share_on_flood_terrain_ghs", ascending=False).unit.tolist()
    sp = pd.read_csv(PROCESSED / "exposure_split_summary.csv")
    fct_share = float(sp[(sp.unit == "FCT") & (sp.period == "1985–2025")].share_end_central.iloc[0])
    above = t[t.developable_boot_excludes_1 & (t.growth_ratio_developable > 1)].unit.tolist()
    below = t[t.developable_boot_excludes_1 & (t.growth_ratio_developable < 1)].unit.tolist()
    neither = t[~t.developable_boot_excludes_1].unit.tolist()
    hot = t.sort_values("settled_in_hotspot_share", ascending=False)
    hot_e = t.sort_values("settled_in_hotspot_elevadj_share", ascending=False)
    return f"""## 2. Planned city vs satellite towns

Units:
- the **Federal Capital City (FCC-A), an approximate planned city** = FCC-A of Phase 2, the GRID3 wards City Center 1,
  Garki 1, Wuse and Gwarinpa ({fcc.area_km2:.1f} km², polygon area clipped to the FCT). It approximates the planned
  core and is a cross-check extent, not an official boundary. "Planned city" below means this approximate extent;
- the **rest of AMAC**;
- each **other council**.

Growth ratio = the share of new built-up land on {SCREEN} ÷ the share of the reference land. "Developable" excludes
slopes ≥ 15 %, water, protected areas and land already built at the start. Values are the 10 % threshold and central
variant; the ranges cover 3 thresholds × 3 flood variants. The 2 km block bootstrap is of the developable ratio
(2,000 draws).

{md(tab)}

Developable-land ratio by era (central):
{md(eras)}

- **On developable land, the planned city's new building avoided flood-prone terrain slightly:** ratio
  {fcc.growth_ratio_developable:.2f} (2 km bootstrap {fcc.developable_boot2km}). The rest of AMAC was similar:
  {rest.growth_ratio_developable:.2f} ({rest.developable_boot2km}).
- **Bootstrap interval above 1** (growth leaned *towards* flood-prone terrain): {", ".join(above) or "none"}.
- **Interval below 1:** {", ".join(below) or "none"}.
- **Interval includes 1:** {", ".join(neither) or "none"}.
- The ranges over the 9 combinations are wide, and new building outside the FCC and AMAC is small in area (see table).
- Developable ratios are lower than all-land ratios because of the slope mask. Steep land is rarely flood-prone, so
  leaving it out raises the flood share of the reference land, which pulls the ratio down (Phase 3b).

**People on flood-prone terrain, 2025**
{md(pop)}

- **Counts:** {most_txt}. The units with the most people hold the most people on flood-prone terrain.
- **Shares** (fractional share: Σ population × flood score ÷ population, GHS-POP 2025, central): the planned city's
  share is {pct(fcc.share_on_flood_terrain_ghs)}, against {pct(fct_share)} for the FCT.
- **Highest shares:** {top_share[0]} and {top_share[1]}.

**Relative heat** (hotspots = top 20 % of the FCT's settled cells; relative to the FCT, not an absolute temperature)
{md(heat)}

- With the original definition, the settled land of {hot.unit.iloc[0]} and {hot.unit.iloc[1]} is most often in
  hotspots, and the planned city least ({pct(fcc.settled_in_hotspot_share)}).
- The elevation-adjusted version is a sensitivity check, not a correction. With it the order changes:
  {hot_e.unit.iloc[0]} and {hot_e.unit.iloc[1]} lead, and the planned city rises to
  {pct(fcc.settled_in_hotspot_elevadj_share)}.
- Low-lying southern councils look hot partly because land surface temperature rises as elevation falls (Phase 3b).
  The heat ranking is therefore not robust to the definition.
"""


def panel_section():
    p = pd.read_csv(PROCESSED / "ward_panel.csv")
    dic = pd.read_csv(PROCESSED / "ward_panel_dictionary.csv")
    from src.s44_ward_panel import AGREE, BOTTOM, INDICATORS, TOP
    cls = pd.DataFrame({INDICATORS[c][0]: p[f"{c}_class"].value_counts() for c in INDICATORS}).T
    cls = cls.reindex(columns=["high", "medium", "low", "uncertain", "not computable"]).fillna(0).astype(int).reset_index()
    cls = cls.rename(columns={"index": "column"})
    rows = []
    for c in INDICATORS:  # per column, in dictionary order; wards alphabetically (not ranked)
        hi = p[p[f"{c}_class"] == "high"].sort_values("ward_name")
        rows.append({"column": f"`{c}`", "indicator": INDICATORS[c][0], "wards 'high'": len(hi),
                     "wards 'high' (share of variant combinations in the top fifth)": "; ".join(
                         f"{r.ward_name} ({int(round(100 * r[f'{c}_top_fifth_share']))} %)" for _, r in hi.iterrows()) or "—"})
    t_top = pd.DataFrame(rows)
    heat_hi = p[p.heat_people_share_class == "high"].ward_name.tolist()
    heat_both = p[(p.heat_people_share_class == "high") & (p.heat_people_share_elevadj_class == "high")].ward_name.tolist()
    unc = {INDICATORS[c][0]: int((p[f"{c}_class"] == "uncertain").sum()) for c in INDICATORS}
    most_unc = max(unc.items(), key=lambda kv: kv[1])
    blocks = dic.groupby("block").column.apply(lambda s: ", ".join(f"`{c}`" for c in s))
    from src.s44_ward_panel import LIC as lic
    conf = dic[dic.column.isin(list(INDICATORS))][["column", "confidence_note"]]
    conf = conf.assign(column=conf.column.map(lambda c: f"`{c}`"))
    t_conf = conf.rename(columns={"confidence_note": "confidence note"})
    computable = int(p.flood_growth_computable.sum())
    return f"""## 3. Ward indicator panel (no composite index)

`data/processed/ward_panel.csv` has one row per GRID3 ward ({len(p)} wards) and `ward_panel_dictionary.csv` describes
every column. **The columns are not weighted, added or ranked into a score.** Each indicator stands alone with:
- its main value and its range over variants;
- a class;
- the share of variant combinations in which the ward is in the top fifth.

`summary_high_columns` (how many columns a ward is "high" on) is kept in the CSV for checking only. It is not reported
or ranked here, because counting "high" columns acts as a composite index.

**Classes.**
- **High:** in the top fifth of wards (at most {int(TOP * 100)} % of wards have a value ≥ the ward's) in at least
  {int(AGREE * 100)} % of the column's variant combinations.
- **Low:** in the bottom two fifths ({int(BOTTOM * 100)} %) in at least {int(AGREE * 100)} %.
- **Medium:** in between in at least {int(AGREE * 100)} %.
- **Uncertain:** otherwise.

Variant combinations:
- people: 3 flood variants × 2 population products;
- heat: top 10 / 20 / 30 % × 2 products;
- facilities on flood-prone terrain: 3 variants × {{cell, 100 m buffer}};
- facilities in hotspots: top 10 / 20 / 30 %;
- roads: 3 variants;
- growth: 3 built-up thresholds × 3 flood variants. It is computable where at least 0.5 km² of new built-up land lies
  on the ward's developable land, which is {computable} of {len(p)} wards in the main combination.

{md(cls)}

**"High" wards, column by column.** Each column is read on its own; wards are listed alphabetically, not ranked, and
no count across columns is given. The percentages give the share of variant combinations in the top fifth: 100 %
means every combination puts the ward there.
{md(t_top)}

- **Counts vs shares.** Count columns (people, facilities, road km) favour wards with many people and facilities;
  share and ratio columns do not.
- **Heat:** {len(heat_both)} of the {len(heat_hi)} wards that are "high" on the original heat share are also "high"
  on the elevation-adjusted share ({", ".join(heat_both) or "none"}). For the rest, elevation is a candidate
  explanation.
- **Least settled column:** "{most_unc[0]}", with {most_unc[1]} wards uncertain.

**Confidence notes (per column):**
{md(t_conf)}

**Licences: columns are kept in separate blocks.**
- `ward_*` (GRID3 wards): {lic.get("ward", "")}.
- `pop_*`: {lic.get("pop", "")}.
- `heat_*` (no flood input): {lic.get("heat", "")}.
- `flood_*`: {lic.get("flood", "")}.
- `summary_*`: {lic.get("summary", "")}.

Because the ward geometry is share-alike (GRID3) and the flood columns are non-commercial share-alike (FABDEM), the
table is published as a summary table without geometry. GRID3 ward polygons and FABDEM-derived values are not combined
in one published map: ward maps show one point per ward (Phase 5b). The map of "high" column counts
(`figures/phase5/ward_high_columns_map.png`) is **internal only** and is not shown here: counting "high" columns acts
as a composite index (Phase 5c).

Column blocks:
- ward: {blocks.get("ward", "")}
- pop: {blocks.get("pop", "")}
- heat: {blocks.get("heat", "")}
- flood: {blocks.get("flood", "")}
- summary: {blocks.get("summary", "")}
"""


def flood_block_line():
    f = pd.read_csv(PROCESSED / "exposure_facilities_flood_block.csv")
    fs = f[f.status_vs_settled == "finding"]
    lost = f[(f.status_binomial_phase3b == "finding") & (f.status_vs_settled != "finding")]
    return (f"Findings with the block test, vs settled land: {', '.join(f'{r.unit} {r.group}' for _, r in fs.iterrows()) or 'none'}. "
            f"Binomial findings that no longer hold: {', '.join(f'{r.unit} {r.group}' for _, r in lost.iterrows()) or 'none'}.")


def panel_doc():
    body = f"""# Phase 5: exposure split, planned city vs satellite towns, ward indicator panel

{flood_caveat_line()}

Phase 5 adds an independent satellite check: see [05_satellite_check.md](05_satellite_check.md).

*Phase 5 is post-hoc analysis of layers frozen in earlier phases (flood v2 since Phase 1b). Everything here describes
where people, services and growth sit relative to {SCREEN} and relative heat. It does not score or rank
administrations.*

## 0. Leftovers from Phase 4c
- **Project plan:** `docs/PROJECT_PLAN.md` now says "ward-level indicator panel (no composite index)" instead of
  "exposure index".
- **Facility flood tests:** these now have the spatial block test that the heat tests already had. See
  docs/archive/03_exposure.md, section 4, "Clustering (Phase 5)". {flood_block_line()}
- **Victim-naming URL:** a Sahara Reporters URL whose address named a victim was removed from the code, the CSV and
  `docs/sources.md`. The publisher and "not accessible" are kept. History was rewritten on 17 Dec 2026 (see README).
  A second rewrite the same day (Phase 5c) withheld one event's personal details in every commit.
- **Kutunku check:** `src/s34_kutunku.py` was re-run, because Planetary Computer was reachable on 2026-12-16. Its
  outputs (`validation/kutunku_*.csv`, `figures/phase4/kutunku_check.jpg`) came out byte-identical. (Phase 5b later
  withheld one event's personal details and replaced the ward outline in the figure by a ward point; see the README.)

{split_section()}
![Exposure split by council](../../figures/phase5/exposure_split_by_council.png)

{towns_section()}
![Planned vs satellite towns](../../figures/phase5/planned_vs_satellite_towns.png)

{panel_section()}

## 4. Limitations
- **Screening layer.** Flood-prone terrain is a terrain-based screening layer. It is not validated against reported
  floods (Phase 4); the satellite check is in 05_satellite_check.md.
- **Modelled inputs.** Population and built-up land are modelled. GHSL 2025 is a projection, and the two population
  products differ by up to ~2× in AMAC and Bwari.
- **Ward edges.** GRID3 ward edges do not match the FCT outline exactly. Border cells go to the nearest ward.
- **Variant agreement is not statistical significance.** "High" means the ranking is stable across variants. It does
  not mean a difference has been tested.
- **No composite.** The columns are deliberately not combined.

## Outputs
| File | Content |
|---|---|
| `data/processed/exposure_split.csv`, `exposure_split_summary.csv` | growth / shift parts by unit, product, period and variant; classes |
| `data/processed/towns_comparison.csv`, `towns_growth_eras.csv` | planned city vs satellite towns |
| `data/processed/ward_panel.csv`, `ward_panel_dictionary.csv`, `ward_panel_classes_long.csv` | ward indicator panel, dictionary, every variant combination |
| `data/processed/exposure_facilities_flood_block.csv` | facility flood tests with the 2 km block test (Phase 5 leftover) |
| `figures/phase5/*.png` | figures |
Built by `src/s43_split_towns.py`, `src/s44_ward_panel.py`, `src/s46_phase5_figures.py`, `src/s47_phase5_doc.py`.
"""
    (ARCHIVE / "05_panel.md").write_text(body, encoding="utf-8")
    print("wrote docs/archive/05_panel.md", len(body))


# ---------------------------------------------------------------- 05_satellite_check.md
def hand_control():
    """Post-hoc HAND control (src/s48_satellite_hand_control.py): rows by layer, and the flooded share below 5 m."""
    h = pd.read_csv(SAT / "satellite_hand_control.csv").set_index("layer")
    v2, flu, plu = (h.loc[k] for k in ("flood v2 (fluvial or pluvial)", "fluvial alone", "pluvial alone"))
    return v2, flu, plu


def hand_readme_line():
    v2, _, plu = hand_control()
    return (f"*Post-hoc terrain control (Phase 5b, not pre-registered):* GFM itself uses height above drainage (HAND) "
            f"to decide where flooding can be detected, and flood v2's fluvial zone is a HAND threshold, so the agreement "
            f"of flood v2 and its fluvial zone cannot be separated from terrain: {pct(1 - v2.flooded_share_in_band, 0)} of "
            f"radar-flooded cells lie where flood v2 covers all land (HAND < 5 m). The few radar-flooded cells above HAND "
            f"5 m ({int(v2.flooded_cells_in_band)}, too few to test) fall in flood v2 *less* often than expected "
            f"(HAND-stratified enrichment {v2.hand_stratified_enrichment:.2f}, {v2.stratified_boot_lo:.2f}–"
            f"{v2.stratified_boot_hi:.2f}; descriptive). Compared within HAND bands, the pluvial zone still agrees "
            f"(HAND-stratified enrichment {plu.hand_stratified_enrichment:.2f}, {plu.stratified_boot_lo:.2f}–"
            f"{plu.stratified_boot_hi:.2f}). This is a different test from the pre-registered enrichments above, so "
            f"its value is not comparable with them.")


def hand_section():
    v2, flu, plu = hand_control()
    pre = pd.read_csv(SAT / "satellite_verdict.csv").set_index("layer").enrichment  # one value per layer, as reported above
    rows = []
    for name, r in (("flood v2 (fluvial or pluvial)", v2), ("fluvial alone", flu), ("pluvial alone", plu)):
        st = (f"{r.hand_stratified_enrichment:.2f} ({r.stratified_boot_lo:.2f}–{r.stratified_boot_hi:.2f})"
              if np.isfinite(r.hand_stratified_enrichment) else "—")
        bd = (f"{r.band_enrichment:.2f} ({r.band_boot_lo:.2f}–{r.band_boot_hi:.2f})"
              if np.isfinite(r.band_enrichment) else "—")
        rows.append({"layer": name, "pre-registered enrichment (test above)": f"{pre[name]:.2f}",
                     "HAND bins compared (layer covers 5–95 %)": r.informative_hand_band,
                     "flooded cells in those bins": f"{int(r.flooded_cells_in_band):,} ({pct(r.flooded_share_in_band, 0)})",
                     "HAND-stratified enrichment, post-hoc (2 km interval)": st, "enrichment within those bins": bd,
                     "post-hoc verdict": r.post_hoc_verdict})
    return f"""### Post-hoc: terrain (HAND) control (Phase 5b; not pre-registered)
**Why.** GFM's Product Definition Document (v4.0, 14 Oct 2025, sections 2.2.4 and 4.4) states that the GFM Exclusion
Mask includes a HAND-based sub-layer (HAND-EM): land with HAND ≥ 10 m (HydroSHEDS, from SRTM) is marked "not
flood-prone" and excluded. The DLR and LIST flood algorithms also use HAND to remove false alarms (DLR takes HAND-EM as
an input; LIST removes seeds inside the HAND mask and filters flood objects by their HAND distribution). Flood v2's
fluvial zone is itself a HAND threshold (FABDEM HAND ≤ 5 m, central). So part of the agreement above may come from
both products using height above drainage, not from flood v2 adding information.

**Control.** Same set-up as the main run (primary area, GSW > 50 % removed, flooded on ≥ 1 day, central, five seasons
pooled, 2 km block bootstrap, 2,000 resamples, seed 42), comparing layer and non-layer land *within* 1 m bins of FABDEM
HAND (the HAND flood v2 is built from). HAND-stratified enrichment = observed flooded cells in the layer ÷ the number
expected if, within each HAND bin, flooding fell on layer and non-layer land in proportion to their area; only bins
where the layer covers 5–95 % of the observable land are informative. 1 = the layer adds nothing beyond HAND. Verdict
rule as in the plan, applied post hoc. Script: `src/s48_satellite_hand_control.py`.

{md(pd.DataFrame(rows))}

**Result.**
- **Flood v2 and its fluvial zone: the agreement cannot be separated from terrain.** {pct(1 - v2.flooded_share_in_band, 0)}
  of radar-flooded cells lie at FABDEM HAND < 5 m, where flood v2 covers all land, so there is no like-for-like
  comparison there. The fluvial zone is a pure HAND threshold, so no HAND-matched comparison exists at all. Above 5 m,
  where flood v2 is only the pluvial extension, {int(v2.flooded_cells_in_band)} flooded cells fall: too few to test
  (the plan's minimum is 1,111). Descriptively, those few cells fall in flood v2 *less* often than expected
  (HAND-stratified enrichment {v2.hand_stratified_enrichment:.2f}, {v2.stratified_boot_lo:.2f}–{v2.stratified_boot_hi:.2f}).
  Read the pre-registered "agrees" {NOT_SEPARABLE} for these two layers as *consistent with* the radar, not as an
  independent test.
- **Pluvial zone: agrees after the HAND control** (HAND-stratified enrichment {plu.hand_stratified_enrichment:.2f},
  {plu.stratified_boot_lo:.2f}–{plu.stratified_boot_hi:.2f}, against its pre-registered {pre["pluvial alone"]:.2f}). Within
  the same height above drainage, radar-flooded cells fall more often in the pluvial zone (flat, wet, low-lying cells)
  than on other land. **This is a different test** from the pre-registered enrichments: the
  {plu.hand_stratified_enrichment:.2f} here is not comparable with the fluvial zone's pre-registered
  {pre["fluvial alone"]:.2f}, even though the two numbers may look alike.
- The control's own reproduction of the main run leaves out {int(v2.observed_cell_seasons_without_hand):,} observed
  cell-seasons without a HAND value, so its unstratified enrichments can differ from the test above in the second
  decimal; the table shows the pre-registered values.
- Limits: GFM's HAND-EM uses HydroSHEDS HAND, not FABDEM HAND ({pct(v2.observed_land_share_hand_ge_10m, 0)} of the
  observed land has FABDEM HAND ≥ 10 m), so the control matches on the project's HAND, not on GFM's.
"""


def satellite_results():
    v = pd.read_csv(SAT / "satellite_verdict.csv")
    r = pd.read_csv(SAT / "satellite_results.csv")
    st = pd.read_csv(SAT / "satellite_seasons.csv")
    df = pd.read_csv(SAT / "satellite_fluvial_minus_pluvial.csv")
    ev = pd.read_csv(SAT / "satellite_events.csv")
    bd = pd.read_csv(SAT / "satellite_best_day.csv").iloc[0]
    items = pd.read_csv(SAT / "gfm_items.csv")
    t_seasons = st.rename(columns={"season": "season", "gfm_items": "GFM items", "items_without_exclusion_mask": "items skipped (no exclusion mask)",
                                   "acquisition_days": "acquisition days", "days_observing_fct": "days observing the FCT",
                                   "fct_land_observed_km2": "FCT land observed at least once (km²)", "fct_land_km2": "FCT land (km²)",
                                   "fct_flooded_km2": "FCT flooded (km²)", "primary_land_observed_km2": "primary area observed (km²)",
                                   "primary_flooded_km2": "primary area flooded (km²)",
                                   "primary_flooded_2days_km2": "primary flooded ≥ 2 days (km²)"}).drop(columns=["days_read"])
    t_v = pd.DataFrame([{"layer": x.layer, "flooded cells (km²)": f"{x.flooded_cells:,} ({x.flooded_km2:.2f})",
                         "blocks with flooding": x.flooded_blocks,
                         "flooded cells in layer": pct(x.share_flooded_in_layer),
                         "observed land in layer": pct(x.share_land_in_layer),
                         "enrichment": f"{x.enrichment:.2f}", "highest possible": f"{x.max_possible_enrichment:.2f}",
                         "2 km bootstrap 95 %": f"{x.boot_lo:.2f}–{x.boot_hi:.2f}",
                         "5 km bootstrap": f"{x.boot5_lo:.2f}–{x.boot5_hi:.2f}",
                         "verdict": f"**{x.verdict}**" + (f" {NOT_SEPARABLE}" if verdict_label(x.layer, x.verdict) != x.verdict else "")}
                        for _, x in v.iterrows()])
    t_rob = pd.DataFrame([{"layer": x.layer, "low / high variant": f"{x.enrichment_low:.2f} / {x.enrichment_high:.2f}",
                           "flooded ≥ 2 days": f"{x.enrichment_2days:.2f}", "FCT": f"{x.enrichment_fct:.2f}",
                           "river corridor": f"{x.enrichment_corridor:.2f}",
                           "channel removed": f"{x.enrichment_channel_removed:.2f}",
                           "direction holds in every check": "yes" if all(bool(x[c]) for c in v.columns if c.startswith("holds_")) else
                           "no: " + ", ".join(c.replace("holds_", "").replace("_", " ") for c in v.columns
                                              if c.startswith("holds_") and not bool(x[c]))}
                          for _, x in v.iterrows()])
    per = r[(r.area.str.startswith("primary")) & (r.water_rule == "GSW > 50 % removed") & (r.flooded_definition == "flooded >= 1 day")
            & (r.block == "2km") & (r.variant == "central") & (r.season != "pooled")]
    t_per = per.pivot(index="season", columns="layer", values="enrichment").round(2)
    t_per.insert(0, "flooded km²", per.groupby("season").flooded_km2.first())
    t_per = t_per.reset_index()
    d = df[(df.area.str.startswith("primary")) & (df.water_rule == "GSW > 50 % removed")]
    t_d = pd.DataFrame([{"variant": x.variant, "fluvial": f"{x.fluvial:.2f}", "pluvial": f"{x.pluvial:.2f}",
                         "difference": f"{x.difference:+.2f}", "2 km bootstrap 95 %": f"{x.boot_lo:+.2f} to {x.boot_hi:+.2f}"}
                        for _, x in d.iterrows()])
    t_ev = ev.assign(**{"observed share in flood v2": ev.observed_share_in_flood_v2.map(lambda s: pct(s, 0))})[
        ["event_id", "councils", "acquisition_dates", "observed_within_2km_km2", "flooded_within_2km_cells",
         "flooded_in_flood_v2_cells", "observed share in flood v2"]].rename(columns={
            "acquisition_dates": "GFM days (day 0 to +3)", "observed_within_2km_km2": "observed land within 2 km (km²)",
            "flooded_within_2km_cells": "flooded cells within 2 km", "flooded_in_flood_v2_cells": "of which in flood v2"})
    main = v[v.layer.str.startswith("flood v2")].iloc[0]
    from src.s45_satellite_check import areas, layers as zlayers, water_rules
    a_ = areas()["primary (Gwagwalada, Kwali, Abaji, Kuje)"] & ~water_rules()["GSW > 50 % removed"]
    all_share = float((zlayers()[("flood v2 (fluvial or pluvial)", "central")] & a_).sum() / a_.sum())
    flu = v[v.layer == "fluvial alone"].iloc[0]
    plu = v[v.layer == "pluvial alone"].iloc[0]
    dc = d[d.variant == "central"].iloc[0]
    n_skip = int((~items.usable).sum())
    tot_fl = st.primary_flooded_km2.sum()
    ev_fl = int(ev.flooded_within_2km_cells.sum())
    ev_any = ev[ev.flooded_within_2km_cells > 0]
    n_none = int(ev.acquisition_dates.str.startswith("none").sum())

    def says(x):
        if x.verdict.startswith("not testable"):
            return "too little flooding was detected to test it"
        e = f"enrichment {x.enrichment:.2f}, 2 km interval {x.boot_lo:.2f}–{x.boot_hi:.2f}"
        return {"agrees with observed flooding": f"observed flooding falls inside it more often than its share of the land ({e})",
                "disagrees": f"observed flooding falls inside it *less* often than its share of the land ({e})",
                "inconclusive": f"the interval includes 1 ({e})"}[x.verdict]
    dtxt = ("the fluvial zone's enrichment is higher than the pluvial zone's"
            if dc.boot_lo > 0 else ("the pluvial zone's enrichment is higher than the fluvial zone's"
                                    if dc.boot_hi < 0 else "the two enrichments cannot be told apart"))
    return f"""## Results (generated from `data/processed/satellite/`; follows the plan above)

**Plan:** committed alone as `{PLAN_COMMIT[:7]}` ("Phase 5 plan: satellite flood check", full hash `{PLAN_COMMIT}`),
before any flood pixel was downloaded. SHA-256 of the plan block above (line endings normalised):
`{PLAN_SHA256}`. `tests/test_phase5.py` checks it is unchanged.

**History rewrite.** {REWRITE_NOTE}

{rewrite_table()}

**Licence (update to the plan).** The plan above says the GFM terms-of-service page could not be read by a script. It
was read in a browser on 17 Dec 2026 (https://global-flood.emergency.copernicus.eu/terms-of-service/): it allows
reproduction, distribution, communication to the public, and adaptation or combination with other data; intellectual
property in modified outputs belongs to their creator. Every output here that uses GFM carries the required notice
"{GFM_NOTICE}". See `docs/sources.md`, section 16d-1.

**Not a warning.** {CEMS_NOT_WARNING}

**Deviations from the plan.**
1. {n_skip} of {len(items.drop_duplicates('item_id'))} GFM items have no exclusion mask in the catalogue, so "observed"
   cannot be defined for them and they were skipped. Nothing else changed.
2. The Sentinel-1 fallback was not needed: every season was read from GFM.

### Headline
In the primary area (Gwagwalada, Kwali, Abaji, Kuje), pooled over five rainy seasons, radar saw
**{main.flooded_km2:.2f} km²** of flooding (cell-seasons) in {main.flooded_blocks} of the 2 km blocks.
- **Flood v2 (fluvial or pluvial): {verdict_label(main.layer, main.verdict)}.** {says(main)[0].upper() + says(main)[1:]}.
- **Fluvial zone alone: {verdict_label(flu.layer, flu.verdict)}.** {says(flu)[0].upper() + says(flu)[1:]}.
- **Pluvial zone alone: {plu.verdict}.** {says(plu)[0].upper() + says(plu)[1:]}. (After the post-hoc terrain control
  it still agrees; see below.)
- **Fluvial vs pluvial:** {dtxt} (difference {dc.difference:+.2f}, interval {dc.boot_lo:+.2f} to {dc.boot_hi:+.2f}).

**How to read the enrichment.**
- Radar observes mainly low, flat, open land. GFM's exclusion mask removes hills (radar shadow and layover), dense
  vegetation and built-up areas.
- So in the primary area, {pct(main.share_land_in_layer, 0)} of the *observable* land lies in flood v2, against
  {pct(all_share, 0)} of all land in the four councils.
- The enrichment therefore has a ceiling: 1 ÷ the observable share, {main.max_possible_enrichment:.2f} for flood v2.
- Flood v2 reaches {main.enrichment:.2f} of that {main.max_possible_enrichment:.2f}:
  **{pct(main.share_flooded_in_layer, 0)} of the radar-flooded cells lie inside flood-prone terrain.** The fluvial
  zone holds {pct(flu.share_flooded_in_layer, 0)} of them, and the pluvial zone {pct(plu.share_flooded_in_layer, 0)}.
  The two zones overlap.
- The pluvial zone covers less of the observable land, so its enrichment can be higher while it holds fewer of the
  flooded cells. Enrichment is a ratio of shares, not a ranking of how much flooding each layer catches.

**What this does and does not show.**
- This is a test **in the rural river valleys**, where radar can see open water. It is independent of the news-based
  check of Phase 4, but **not independent of terrain**: GFM itself uses height above drainage (HAND) to decide where
  flooding can be detected, and flood v2's fluvial zone is a HAND threshold. See "Post-hoc: terrain (HAND) control"
  below.
- It says nothing about flooding in Abuja city:
  - GFM's exclusion mask removes most built-up land;
  - across the {len(ev)} events checked against radar (the logged events with a full date from 2015 onward), radar
    saw {ev_fl} flooded cells within 2 km. {n_none} events had no acquisition in their window, and around the rest
    little land was observable (events table). Most logged events are urban, and many are short. Radar cannot tell
    whether they flooded.
- Event counts across the project: {event_counts_sentence()}
- Radar misses floods in built-up areas, under trees and tall crops, and short flash floods. Over the FCT the
  exclusion mask hides most of the land on a typical pass.

### Seasons
{md(t_seasons)}

The primary area had {tot_fl:.2f} km² flooded in total over the five seasons (sum of season extents). The
best-observed single day was **{bd.date}**: {bd.primary_flooded_km2:.2f} km² flooded in the primary area, with
{bd.primary_observed_km2:,.0f} km² observed.

### Test (primary area, pooled, central variant, flooded on ≥ 1 day, GSW > 50 % removed)
{md(t_v)}

**Robustness** (enrichment; the verdict uses the main run only):
{md(t_rob)}

"Channel removed" also drops every cell where JRC GSW ever saw water, plus 60 m around it. It tests whether the result
is just rivers inside their own channels.

**By season** (enrichment; per-season intervals are not computed, so the pooled test is the main result):
{md(t_per)}

**Fluvial − pluvial difference** (paired block resamples, primary area):
{md(t_d)}

### Logged events (descriptive; no pass rule)
{md(t_ev)}

{len(ev_any)} of {len(ev)} logged events have any radar-flooded cell within 2 km in the event window. This was
expected under the plan: the logged events are mostly urban, where radar cannot see water. It is not evidence that
those places did not flood.

![Radar-observed flooding over flood-prone terrain](../../figures/phase5/satellite_flood_over_v2.png)

{hand_section()}

### Outputs
| File | Content |
|---|---|
| `data/processed/satellite/gfm_items.csv` | every GFM item used (window, date, asset URLs; `usable` = has an exclusion mask) |
| `data/processed/satellite/gfm_days.csv` | per acquisition day: items read, observed and flooded km² (FCT + 5 km) |
| `data/processed/satellite/satellite_results.csv` | every area × water rule × definition × block × layer × variant × season |
| `data/processed/satellite/satellite_verdict.csv` | verdict per layer and robustness checks |
| `data/processed/satellite/satellite_fluvial_minus_pluvial.csv` | paired difference with interval |
| `data/processed/satellite/satellite_seasons.csv`, `satellite_events.csv`, `satellite_best_day.csv` | seasons, events, best day |
| `data/processed/satellite/satellite_hand_control.csv`, `satellite_hand_bins.csv` | post-hoc HAND control (Phase 5b) and its 1 m HAND bins |
| `data/processed/satellite/NOTICE.md` | the GFM notice for every CSV in that folder |
| `figures/phase5/satellite_flood_over_v2.png` | best-observed day over flood-prone terrain (notice printed on the figure) |
Built by `src/s42_gfm.py` (download; per-day masks in `data/interim/gfm/`, git-ignored) and
`src/s45_satellite_check.py`. {GFM_NOTICE}.
"""


def satellite_doc():
    p = ARCHIVE / "05_satellite_check.md"
    text = p.read_text(encoding="utf-8")
    assert plan_hash(text) == PLAN_SHA256, "the pre-registered plan block has changed"
    head = text.replace("\r\n", "\n")
    head = head[: head.index(END) + len(END)]
    body = head + "\n\n" + satellite_results()
    p.write_text(body, encoding="utf-8")
    print("wrote docs/archive/05_satellite_check.md", len(body))


def readme_block():
    """Short Phase 5 results block for the README, between <!-- phase5:start --> and <!-- phase5:end -->."""
    from src.config import ROOT
    lines = ["**Phase 5 results** (details in [docs/archive/05_satellite_check.md](docs/archive/05_satellite_check.md) and "
             "[docs/archive/05_panel.md](docs/archive/05_panel.md)):"]
    if (SAT / "satellite_verdict.csv").exists():
        v = pd.read_csv(SAT / "satellite_verdict.csv")
        m0 = v[v.layer.str.startswith("flood v2")].iloc[0]
        parts = [f"{x.layer}: {verdict_label(x.layer, x.verdict)} (enrichment {x.enrichment:.2f}, {x.boot_lo:.2f}–{x.boot_hi:.2f})"
                 for _, x in v.iterrows()]
        lines.append(f"- {RADAR_SENTENCE}")
        lines.append(f"- *Satellite check (pre-registered; radar, rural river valleys only):* {'; '.join(parts)}. "
                     f"{pct(m0.share_flooded_in_layer, 0)} of radar-flooded cells lie in flood v2 (highest possible "
                     f"enrichment {m0.max_possible_enrichment:.2f}). Radar cannot see floods in built-up areas, under "
                     f"trees or short flash floods.")
        if (SAT / "satellite_hand_control.csv").exists():
            lines.append(f"- {hand_readme_line()}")
    s = pd.read_csv(PROCESSED / "exposure_split_summary.csv")
    m = s[s.period == "1985–2025"]
    fct = m[m.unit == "FCT"].iloc[0]
    sign = lambda v: f"{v:.1f}".replace("-", "−")  # noqa: E731
    by_class = {}
    for _, r in m[m.unit != "FCT"].iterrows():
        if r["class"] != "mostly growth":
            by_class.setdefault(r["class"], []).append(r.unit)
    others = "; ".join(f"{' and '.join(u)}: {c}" for c, u in by_class.items())
    what = "mostly population growth" if fct["class"] == "mostly growth" else fct["class"]
    lines.append(f"- *Exposure split, c.1986–2025 (GHS-POP):* FCT: {what} (shift {sign(fct.shift_pct_central)}% of the "
                 f"change)" + (f"; {others}" if others else "") + ".")
    t = pd.read_csv(PROCESSED / "towns_comparison.csv")
    f = t.iloc[0]
    up = t[t.developable_boot_excludes_1 & (t.growth_ratio_developable > 1)].unit.tolist()
    lines.append(f"- *Approximate planned city (FCC-A) vs satellite towns:* on developable land its growth ratio is "
                 f"{f.growth_ratio_developable:.2f} ({f.developable_boot2km}); interval above 1: {', '.join(up) or 'none'}.")
    lines.append("- *Ward indicator panel (no composite index):* each column is read on its own; docs/archive/05_panel.md, "
                 "section 3, lists the wards that are 'high' column by column. Wards are not ranked by a count of "
                 "columns.")
    rd = ROOT / "README.md"
    text = rd.read_text(encoding="utf-8")
    a, b = "<!-- phase5:start -->", "<!-- phase5:end -->"
    text = text[: text.index(a) + len(a)] + "\n" + "\n".join(lines) + "\n" + text[text.index(b):]
    rd.write_text(text, encoding="utf-8")
    print("README block updated")


def main(only=None):
    if only in (None, "panel"):
        panel_doc()
    if only in (None, "satellite"):
        satellite_doc()
    if only in (None, "panel", "readme"):
        readme_block()


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else None)

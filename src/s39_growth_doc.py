"""Phase 3b: write the generated growth-variants section into docs/archive/02_growth.md (between the phase3b markers).

Every number is read from data/processed/growth_variants_*.csv (written by src/s38_growth_variants.py). The rest of
docs/archive/02_growth.md is hand-written; only the block between the markers is replaced.
"""
import pandas as pd

from src.caveats import flood_caveat_line, growth_developable, growth_sentence
from src.config import ARCHIVE, PROCESSED

DOC = ARCHIVE / "02_growth.md"
START, END = "<!-- phase3b:start -->", "<!-- phase3b:end -->"
TOP_START, TOP_END = "<!-- phase4c:start -->", "<!-- phase4c:end -->"
UNITS = ["FCT", "AMAC", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Abaji"]
DENS = [("all land (Phase 2)", "with Aqueduct", "all land"),
        ("developable, slope < 15 %", "with Aqueduct", "dev. < 15 %"),
        ("developable, slope < 20 %", "with Aqueduct", "dev. < 20 %"),
        ("developable, slope < 15 %, within 2 km of built-up", "with Aqueduct", "dev. < 15 %, ≤ 2 km"),
        ("developable, slope < 15 %, within 1 km of built-up", "with Aqueduct", "dev. < 15 %, ≤ 1 km"),
        ("all land (Phase 2)", "without Aqueduct", "all land, no Aqueduct"),
        ("developable, slope < 15 %", "without Aqueduct", "dev. < 15 %, no Aqueduct")]


def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def yn(v):
    return "yes" if bool(v) else "no"


def build(ratios, summ, boot, masks):
    c = ratios[(ratios.built_threshold == "10%") & (ratios.flood_variant == "central")]
    rows = []
    for era in dict.fromkeys(summ.era):
        for u in UNITS:
            r = {"unit": u, "era": era}
            for den, aq, lab in DENS:
                x = c[(c.unit == u) & (c.era == era) & (c.denominator == den) & (c.aqueduct == aq)]
                r[lab] = f"{x.ratio.iloc[0]:.2f}" if len(x) else "–"
            rows.append(r)
    t_central = pd.DataFrame(rows)

    s = summ.set_index(["unit", "era"])
    t_sum = pd.DataFrame([{"unit": u, "era": era,
                           "direction (Phase 2, 9 combos)": s.loc[(u, era), "consistent_direction"],
                           "material": yn(s.loc[(u, era), "material"]),
                           "holds under all alternatives": yn(s.loc[(u, era), "holds_under_alternatives"]),
                           "variant sets not agreeing (of 14)": int(s.loc[(u, era), "variants_not_agreeing"]),
                           "bootstrap 2 km, all land": s.loc[(u, era), "boot2km_all_land"],
                           "bootstrap 2 km, dev. < 15 %": s.loc[(u, era), "boot2km_dev15"],
                           "status": f"**{s.loc[(u, era), 'status']}**" if s.loc[(u, era), "status"] == "finding"
                           else s.loc[(u, era), "status"]}
                          for era in dict.fromkeys(summ.era) for u in UNITS])
    n_status = summ[summ.unit != "FCT"].status.value_counts()
    cond = summ[(summ.unit != "FCT") & (summ.status == "conditional")]
    finds = summ[summ.status == "finding"]
    # Kwali: lowest ratio under any alternative in the eras where Phase 2 is consistent and material
    kw_eras = summ[(summ.unit == "Kwali") & summ.material.astype(bool)].era.tolist()
    kwr = ratios[(ratios.unit == "Kwali") & ratios.era.isin(kw_eras)]
    kw_min = kwr.sort_values("ratio").iloc[0]
    kw_below = kwr[kwr.ratio < 1]
    kw_n = {(fv, aq): int(((kw_below.flood_variant == fv) & (kw_below.aqueduct == aq)).sum())
            for fv in ("low", "central", "high") for aq in ("with Aqueduct", "without Aqueduct")}
    g = growth_developable()
    t_fct_dev = g["per_era"].assign(**{"FCT ratio, developable < 15 % (central)": lambda d: d.ratio_central.map(lambda v: f"{v:.2f}"),
                                       "2 km block bootstrap 95 %": lambda d: [f"{a:.2f}–{b:.2f}" for a, b in zip(d.boot_lo, d.boot_hi)],
                                       "excludes 1": lambda d: ["yes" if b < 1 or a > 1 else "no" for a, b in zip(d.boot_lo, d.boot_hi)]})[
        ["era", "FCT ratio, developable < 15 % (central)", "2 km block bootstrap 95 %", "excludes 1"]]
    b5 = boot[(boot.block_km == 5)]
    n_b5_flip = int(sum(
        bool(b5[(b5.unit == r.unit) & (b5.era == r.era) & (b5.denominator == "all land (Phase 2)")].excludes_1.iloc[0])
        != bool(boot[(boot.block_km == 2) & (boot.unit == r.unit) & (boot.era == r.era) & (boot.denominator == "all land (Phase 2)")].excludes_1.iloc[0])
        for _, r in summ.iterrows()))
    t_masks = masks.assign(fct_km2=masks.fct_km2.map(lambda v: f"{v:,.1f}"),
                           features=masks.features.map(lambda v: "" if pd.isna(v) else f"{int(v)}"))
    dens_km2 = ratios[(ratios.unit == "FCT") & (ratios.built_threshold == "10%") & (ratios.flood_variant == "central")
                      & (ratios.aqueduct == "with Aqueduct")].groupby("denominator", sort=False).denominator_km2.mean()
    t_den = pd.DataFrame([{"denominator": d, "FCT km², mean over eras (10 %)": f"{v:,.0f}"} for d, v in dens_km2.items()])

    return f"""{START}
## 3b. Phase 3b: alternative denominators, materiality and spatial bootstrap

*Generated by `src/s39_growth_doc.py` from `data/processed/growth_variants_*.csv` (analysis: `src/s38_growth_variants.py`);
do not edit by hand. The flood v2 layer is unchanged (frozen, see `docs/archive/04_validation.md`).*

**Why.** The Phase 2 ratio compares new building with *all land*, which includes land nobody could build on (reservoirs,
steep hills, land already built). The peer review asked whether council results survive a fairer denominator.

**Denominator variants** (each with the 3 built-up thresholds × 3 flood variants of Phase 2):
- *(a) developable land at the era start*: not built at the start (same threshold), not water (JRC GSW occurrence > 50 %
  in at least half the cell), mean FABDEM slope < 15 % (variant < 20 %), outside OSM protected areas. New building is
  counted only inside the same mask.
- *(b)* (a) limited to land within 2 km, and within 1 km, of built-up land at the era start (where growth can plausibly go).
- *(c)* all land and (a) **without the Aqueduct RP100 overlay** (the flood share of 30 m fluvial-or-pluvial cells only).

Masks:
{md(t_masks)}

OSM maps almost no protected areas inside the FCT, so that mask has a negligible effect; the slope and "already built"
exclusions do most of the work. Denominator size:
{md(t_den)}

**Statistics.**
- *Material*: all 9 Phase 2 ratios outside 0.9–1.1 on the same side.
- *Holds under all alternatives*: every one of the 14 variant sets (7 denominators × with / without Aqueduct, Phase 2's
  own set included) keeps all 9 combinations on the Phase 2 side of 1.
- *Spatial block bootstrap*: 2 km and 5 km square blocks resampled with replacement (2,000 resamples, seed 42) for the
  central ratio, on all land and on developable < 15 %; 95 % percentile interval. Blocks keep spatial autocorrelation
  inside each resample, so the interval is wider than a cell-level one would be.
- *Status*: **finding** = consistent direction AND material AND holds under all alternatives AND the 2 km bootstrap
  interval excludes 1 for both denominators; *conditional* = consistent direction on all land, but some check fails;
  else *no consistent direction*.

### Central ratio under each denominator (10 % built-up, flood central)
{md(t_central)}

### Status by council and era
{md(t_sum)}

**What changes.**
- **No council–era result is a finding.** Of the 24 council–era results, {int(n_status.get('conditional', 0))} are
  *conditional* and {int(n_status.get('no consistent direction', 0))} have no consistent direction. {'Findings: ' + ', '.join(f'{r.unit} {r.era}' for _, r in finds.iterrows()) + '.' if len(finds) else ''}
- **Conditional results:** {', '.join(f"{r.unit} {r.era}" for _, r in cond.iterrows())}. These are reported as
  conditional throughout: they depend on the denominator and the flood definition.
- **Kwali** (Phase 2's strongest case: consistent and material in {len(kw_eras)} eras) stays above 1 on all land and on
  developable land in the central variant, and its 2 km bootstrap interval excludes 1. It fails "holds under all
  alternatives": {len(kw_below)} of {len(kwr)} combinations in these eras fall below 1. Of these,
  {kw_n[('low', 'without Aqueduct')]} use the low flood variant without the Aqueduct overlay, {kw_n[('low', 'with Aqueduct')]}
  the low variant with it, {kw_n[('central', 'without Aqueduct')] + kw_n[('central', 'with Aqueduct')]} the central variant and
  {kw_n[('high', 'without Aqueduct')] + kw_n[('high', 'with Aqueduct')]} the high variant (lowest: {kw_min.ratio:.2f},
  {kw_min.era}, {kw_min.denominator}, {kw_min.aqueduct}, {kw_min.flood_variant} flood, {kw_min.built_threshold} built-up).
  Kwali's excess holds on the high flood definition and on almost every central combination; on the narrowest one (low variant: HAND ≤ 2 m and the
  wettest TWI cells), especially without the Aqueduct riverine overlay, it does not.
- **FCT-wide, developable land:** {growth_sentence()}

{md(t_fct_dev)}

- **Block size:** with 5 km instead of 2 km blocks, the "interval excludes 1" verdict on all land changes for
  {n_b5_flip} of {len(summ)} unit–era results (`growth_variants_bootstrap.csv`).

Outputs: `growth_variants_ratios.csv` (every unit × era × threshold × flood variant × Aqueduct × denominator),
`growth_variants_summary.csv`, `growth_variants_bootstrap.csv`, `growth_variants_masks.csv`.
{END}"""


def top_block():
    return f"""{TOP_START}
{flood_caveat_line()}

**Main growth result (Phase 4c wording).** {growth_sentence()} See Section 3b.
{TOP_END}"""


def main():
    ratios = pd.read_csv(PROCESSED / "growth_variants_ratios.csv")
    summ = pd.read_csv(PROCESSED / "growth_variants_summary.csv")
    boot = pd.read_csv(PROCESSED / "growth_variants_bootstrap.csv")
    masks = pd.read_csv(PROCESSED / "growth_variants_masks.csv")
    block = build(ratios, summ, boot, masks)
    text = DOC.read_text(encoding="utf-8")
    i, j = text.index(START), text.index(END) + len(END)
    text = text[:i] + block + text[j:]
    i, j = text.index(TOP_START), text.index(TOP_END) + len(TOP_END)
    DOC.write_text(text[:i] + top_block() + text[j:], encoding="utf-8")
    print("wrote", DOC.name, len(block))


if __name__ == "__main__":
    main()

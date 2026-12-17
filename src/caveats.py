"""Standard wording shared by docs 02, 03, 04 and the README (Phase 4c). Every number is read from a CSV, so the text
cannot drift from the results; tests/test_phase4c.py checks that each document carries it."""
import pandas as pd

from src.config import PROCESSED


def headline():
    """The Phase 4 headline after the Phase 4c revision: flood v2 central, main radius, event unit, held out."""
    s = pd.read_csv(PROCESSED / "validation" / "validation_summary.csv")
    return s[(s.flood_variant == "central") & (s.buffer_m.astype(str) == "main") & (s.unit == "events")
             & (s.tuning_places == "without tuning")].iloc[0]


def flood_caveat():
    h = headline()
    return (f"flood-prone terrain; not validated against reported floods (lift {h.lift:.2f}, "
            f"{h.lift_lo:.2f}–{h.lift_hi:.2f}; {int(h.n_events)} events)")


def event_counts():
    """(events kept in the cleaned log, held-out events tested, events checked against radar), from the CSVs."""
    ev = pd.read_csv(PROCESSED / "flood_events.csv", keep_default_na=False)
    kept = ev[ev.status == "kept"].event_id.nunique()
    sat = PROCESSED / "satellite" / "satellite_events.csv"
    radar = len(pd.read_csv(sat)) if sat.exists() else 0
    return kept, int(headline().n_events), radar


def event_counts_sentence():
    """One wording for the event counts everywhere (Phase 5b)."""
    kept, tested, radar = event_counts()
    return f"{kept} events kept; {tested} held-out events tested; {radar} checked against radar."


def flood_caveat_line():
    return (f"> **Flood layer caveat.** The flood zones mark {flood_caveat()}. {event_counts_sentence()} "
            f"See docs/archive/04_validation.md.")


def growth_developable():
    """FCT growth ratio on flood-prone terrain, developable land (slope < 15 %): central ratio range over eras, 2 km block bootstrap."""
    b = pd.read_csv(PROCESSED / "growth_variants_bootstrap.csv")
    d = b[(b.unit == "FCT") & (b.denominator == "developable, slope < 15 %") & (b.block_km == 2)]
    r = pd.read_csv(PROCESSED / "growth_variants_ratios.csv")
    c = r[(r.unit == "FCT") & (r.built_threshold == "10%") & (r.flood_variant == "central") & (r.aqueduct == "with Aqueduct")]
    sh = c.groupby("denominator").share_denominator_in_flood.mean()
    rat = c.groupby("denominator").ratio.agg(["min", "max"])
    return {"eras": len(d), "ratio_min": d.ratio_central.min(), "ratio_max": d.ratio_central.max(),
            "boot_lo_min": d.boot_lo.min(), "boot_hi_max": d.boot_hi.max(), "all_exclude_1": bool((d.boot_hi < 1).all()),
            "flood_share_all_land": sh["all land (Phase 2)"], "flood_share_dev15": sh["developable, slope < 15 %"],
            "dev20_min": rat.loc["developable, slope < 20 %", "min"], "dev20_max": rat.loc["developable, slope < 20 %", "max"],
            "all_min": rat.loc["all land (Phase 2)", "min"], "all_max": rat.loc["all land (Phase 2)", "max"],
            "per_era": d[["era", "ratio_central", "boot_lo", "boot_hi"]].reset_index(drop=True)}


def growth_sentence():
    g = growth_developable()
    return (f"On developable land (slope < 15 %, not water, not protected, not yet built) the FCT growth ratio on flood-prone terrain "
            f"is {g['ratio_min']:.2f}–{g['ratio_max']:.2f} in every era, and the 2 km block-bootstrap interval excludes 1 in "
            f"every era (lowest lower bound {g['boot_lo_min']:.2f}, highest upper bound {g['boot_hi_max']:.2f}): on buildable "
            f"land, growth slightly avoided flood-prone terrain. This partly reflects the slope mask: removing steep land, "
            f"which is rarely flood-prone, raises the denominator's flood share (from {100 * g['flood_share_all_land']:.0f} % "
            f"to {100 * g['flood_share_dev15']:.0f} %); with a 20 % slope mask the ratio is {g['dev20_min']:.2f}–"
            f"{g['dev20_max']:.2f}, and on all land {g['all_min']:.2f}–{g['all_max']:.2f}.")


# Phase 5c: the one missing-person report is cited in public docs by publisher, date and a description (no URL, no
# headline; the article names the person). The URL is held privately (data/private/, git-ignored; docs/sources.md, 16f).
MISSING_PERSON_CITATION = "Daily Trust, 10 September 2026, report on flooding in Abuja and Abia"

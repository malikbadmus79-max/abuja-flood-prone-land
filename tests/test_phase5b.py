"""Phase 5b tests: pre-publication fixes (headline, terrain control of the satellite check, consistency, schools,
ward-map licences, personal details of victims, internal-only figure, limitations)."""
import re

import numpy as np
import pandas as pd
import pytest

from src import caveats
from src import s48_satellite_hand_control as hc
from src.config import ARCHIVE, DOCS, PROCESSED, ROOT

SAT = PROCESSED / "satellite"
HEADLINE = ("Did Abuja Grow Onto Flood-Prone Land? Mostly no. Since c.1986 about 23% of the FCT's built-up land has "
            "sat on flood-prone terrain, and on buildable land new growth slightly avoided it. But the population grew, "
            "so people living on such terrain rose from about 73,000 to 0.77–1.19 million (2025, modelled). Shares are "
            "highest in Kwali (about 38%) and Gwagwalada (32–35%); by count, the planned city has the most. The terrain "
            "map did no better than settled land at locating reported floods.")  # Phase 5c headline


def text(p):
    return p.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def readme():
    return text(ROOT / "README.md")


@pytest.fixture(scope="module")
def docs():
    return {p.name: text(p) for p in DOCS.rglob("*.md")}


# ---------------------------------------------------------------- 1. headline
def test_headline(readme):
    assert HEADLINE in readme
    head = readme[readme.index("## Headline"): readme.index("<!-- phase5:start -->")]
    low = head.lower()
    for bad in ("confirm", "risk", "ten times more", "only place"):
        assert bad not in low, bad
    assert "By count, the planned city has the most people on flood-prone terrain" in head
    assert "*fractional* share" in head and "22.7 %" in head
    t = pd.read_csv(PROCESSED / "towns_comparison.csv")
    assert t.on_flood_terrain_ghs.idxmax() == 0 and t.on_flood_terrain_wp.idxmax() == 0  # FCC-A is row 0


def test_headline_numbers_match_outputs():
    g = pd.read_csv(PROCESSED / "growth_population_in_flood.csv")
    fct = g[g.unit == "FCT"].set_index(["product", "year"]).pop_in_flood_central
    ratio = fct[("GHS-POP (low)", 2025)] / fct[("GHS-POP (low)", 1985)]
    assert 9.5 <= ratio <= 11.5  # the multiple (technical docs only)
    assert round(fct[("GHS-POP (low)", 1985)], -3) == 73_000  # "from about 73,000"
    assert round(fct[("GHS-POP (low)", 2025)] / 1e6, 2) == 0.77
    assert round(fct[("WorldPop R2025A (high)", 2025)] / 1e6, 2) == 1.19
    c = pd.read_csv(PROCESSED / "growth_cumulative_built_in_flood.csv")
    s = c[(c.unit == "FCT") & (c.flood_variant == "central") & (c.built_threshold == "10%") & (c.epoch >= 1985)]
    assert s.share_built_in_flood.between(0.22, 0.245).all()  # "about 23 %"


# ---------------------------------------------------------------- 2. terrain (HAND) control, post-hoc
def test_stratified_enrichment_helpers():
    # flooding proportional to layer area within each bin -> 1
    c = np.array([[10, 5, 100, 50], [20, 2, 200, 20]])
    assert hc.stratified_enrichment(c) == pytest.approx(1.0)
    # twice the expected flooding in the layer
    c2 = np.array([[10, 10, 100, 50]])
    assert hc.stratified_enrichment(c2) == pytest.approx(2.0)
    inf = hc.informative_bins(np.array([[1, 1, 100, 100], [1, 0, 100, 50], [1, 0, 100, 0]]))
    assert inf.tolist() == [False, True, False]


def test_hand_control_reported(docs, readme):
    h = pd.read_csv(SAT / "satellite_hand_control.csv").set_index("layer")
    assert h.loc["fluvial alone"].post_hoc_verdict.startswith("not testable")
    plu = h.loc["pluvial alone"]
    assert plu.post_hoc_verdict == "agrees with observed flooding" and plu.stratified_boot_lo > 1
    d5 = docs["05_satellite_check.md"]
    assert "### Post-hoc: terrain (HAND) control (Phase 5b; not pre-registered)" in d5
    assert "HAND ≥ 10 m" in d5 and "not independent of terrain" in d5
    assert "Post-hoc terrain control (Phase 5b, not pre-registered)" in readme
    assert "HAND-stratified enrichment" in readme


# ---------------------------------------------------------------- 3. consistency
def test_history_line_and_event_counts(docs, readme):
    assert "History was rewritten on 17 Dec 2026 (see README)" in docs["05_panel.md"]
    assert "rewriting history was not done" not in docs["05_panel.md"]
    sent = caveats.event_counts_sentence()
    assert sent == "21 events kept; 12 held-out events tested; 17 checked against radar."
    for name in ("02_growth.md", "03_exposure.md", "04_validation.md", "05_panel.md", "05_satellite_check.md"):
        assert sent in docs[name], name
    assert sent in readme
    assert "all 17 logged events" not in docs["05_satellite_check.md"]


def test_one_start_label(docs, readme):
    for name, t in [("README", readme), *docs.items()]:
        assert "c.1985" not in t, name
    for t in (readme, docs["05_panel.md"]):
        assert "1985–2025" not in t and "from 1985 to 2025" not in t


def test_fcc_area_one_value(docs):
    t = pd.read_csv(PROCESSED / "towns_comparison.csv").set_index("unit")
    assert t.loc["Federal Capital City (FCC-A)", "area_km2"] == 334.2
    for name in ("02_growth.md", "05_panel.md"):
        assert "334.2 km²" in docs[name] or "| 334.2 |" in docs[name], name
        assert "335.4" not in docs[name], name


def test_kutunku_and_schools(docs):
    d3 = " ".join(docs["03_exposure.md"].split())
    assert "real in kind, probably overstated in size" in d3 and "real in kind, probably overstated in size" in " ".join(
        docs["04_validation.md"].split())
    assert "of everyone in both hazards" not in d3
    assert "On the cautious (low) flood variant, 19 % (GHS-POP) to 32 % (WorldPop)" in d3 and "use this as the cautious figure" in d3
    i_block = d3.index("**Schools (main result: the 2 km block test")
    i_old = d3.index("*Older result (Phase 3b binomial test")
    assert i_block < i_old
    assert "FCT schools: **no finding vs settled land**" in d3 and "**AMAC schools are under-exposed**" in d3


def test_growth_figure_wording():
    src = text(ROOT / "src" / "s27_phase2_figures.py")
    assert "growth ratio on flood-prone terrain" in src and "growth-into-risk ratio\\n" not in src
    legend = [ln for ln in src.split("def fig_ratio")[1].split("\ndef ")[0].splitlines() if "ax.text(" in ln]
    assert any("consistent direction across 9 variants" in ln for ln in legend)
    assert not any("robust" in ln.lower() for ln in legend)


# ---------------------------------------------------------------- 5. licences: no GRID3 polygons with flood values
def test_ward_maps_use_points(readme):
    s29 = text(ROOT / "src" / "s29_phase3_figures.py").split("def fig_wards")[1]
    s46 = text(ROOT / "src" / "s46_phase5_figures.py").split("def fig_wards")[1].split("\ndef ")[0]
    s34 = text(ROOT / "src" / "s34_kutunku.py").split("def fig_kutunku")[1]
    assert "label_point" in s29 and "g.plot(ax=ax, column=col" not in s29
    assert "representative_point" in s46
    assert "GeoSeries([w]).boundary" not in s34 and "representative_point" in s34
    sources = text(DOCS / "sources.md")
    assert "## 16e. Ward geometry and flood values in one map" in sources
    assert "`wards_people_in_flood_zones.png`) are shared under CC BY-SA 4.0" not in sources
    assert "Ward maps (Phase 5b decision)" in readme


# ---------------------------------------------------------------- 6. no personal details of victims
AGE = re.compile(r"(?i)\b(boy|girl|man|woman|child|son|daughter|teen(ager)?|pupil|student|toddler|infant|baby)\b"
                 r"\s*[,(]?\s*(aged\s*)?\d{1,2}\b|\b\d{1,2}[- ](year|yr)s?[- ]old\b|\baged\s+\d{1,2}\b"
                 r"|\(\s*(boy|girl)\b")
TITLE = re.compile(r"\b(Mr|Mrs|Ms|Miss|Master|Alhaji|Mallam|Dr|Pastor|Chief)\.?\s+[A-Z][a-z]+")
TEXT_SUFFIXES = {".csv", ".md", ".json", ".geojson", ".txt", ".tsv"}


def public_files():
    files = [ROOT / "README.md", *DOCS.rglob("*.md"), *ROOT.glob("src/*.py")]
    # Phase 5c: every text file under data/processed/ (csv, md, geojson, ...), not only CSVs
    files += [p for p in PROCESSED.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES]
    return files


def test_no_victim_ages_or_names():
    for f in public_files():
        t = f.read_text(encoding="utf-8", errors="ignore")
        m = AGE.search(t)
        assert not m, (f.name, m.group(0) if m else "")
        m = TITLE.search(t)
        assert not m, (f.name, m.group(0) if m else "")


def test_event_log_casualty_fields_carry_no_personal_detail():
    for f in (PROCESSED / "flood_events.csv", PROCESSED / "validation" / "kutunku_events.csv"):
        ev = pd.read_csv(f, keep_default_na=False, dtype=str)
        bad = ev[~ev.deaths.str.fullmatch(r"|\d+\+?|\d+ missing|one person missing")]
        assert bad.empty, (f.name, bad.deaths.tolist())
        for col in ("place_as_reported", "deaths"):
            assert not ev[col].str.contains(r"(?i)\b(?:boy|girl|child|son|daughter)\b").any(), (f.name, col)
    ev = pd.read_csv(PROCESSED / "flood_events.csv", keep_default_na=False, dtype=str)
    r = ev[ev.row_id == "61"].iloc[0]
    assert r.place_as_reported == "Gwagwalada town (street withheld)" and r.deaths == "one person missing"
    assert "filling station" not in r.geocode_note and "filling station" not in text(ROOT / "src" / "s32_flood_events.py")


# ---------------------------------------------------------------- 7-8. internal-only figure, limitations
def test_internal_only_and_limitations(readme):
    assert "**Internal only:** `figures/phase5/ward_high_columns_map.png` is not for public outputs" in readme
    lim = readme[readme.index("## Limitations"): readme.index("## History rewrite")]
    for must in ("No skill against reported city floods", "reported places sit *higher*", "probably under-represented",
                 "Static terrain", "2011–2015", "Projected population", "Relative heat",
                 "Kwali's heat lead does not survive the elevation check"):
        assert must in lim, must

"""Phase 5c tests: final pre-publication fixes (title, headline, radar wording, Kwali, ward panel without a composite,
facility statuses, growth figure, citation of the missing-person report, second history rewrite, polish)."""
import hashlib
import re
import subprocess

import pandas as pd
import pytest

from src import caveats
from src import s47_phase5_doc as doc
from src.config import ARCHIVE, DOCS, PROCESSED, ROOT

TITLE = "Did Abuja Grow Onto Flood-Prone Land?"
SUBTITLE = "Urban growth, flood and heat exposure in the FCT, c.1986–2025"


def text(p):
    return p.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def readme():
    return text(ROOT / "README.md")


@pytest.fixture(scope="module")
def docs():
    return {p.name: text(p) for p in DOCS.rglob("*.md")}


def public_text(readme, docs):
    return [("README.md", readme), *docs.items()]


# ---------------------------------------------------------------- 1. rename
def test_title_and_rename(readme, docs):
    assert readme.startswith(f"# {TITLE}\n### {SUBTITLE}\n")
    plan = docs["PROJECT_PLAN.md"]
    assert f"# Project Plan — {TITLE}" in plan and SUBTITLE in plan
    assert "services on flood-prone terrain, council indicator tables (no score)" in plan
    assert "services at risk" not in plan and "scorecard" not in plan
    assert "HAND-type proxy from Copernicus DEM" not in plan and "Coarse global flood maps (~1 km)" not in plan
    assert "FABDEM" in plan
    for name, t in public_text(readme, docs):
        for bad in ("Grow Into Risk", "grow into risk", "growth-into-risk", "Growth-into-risk", "1986–2026", "1986→2026"):
            assert bad not in t, (name, bad)
    assert (ROOT / "figures" / "phase2" / "growth_ratio_flood_prone.png").stat().st_size > 20_000
    assert not (ROOT / "figures" / "phase2" / "growth_into_risk_ratio.png").exists()
    assert "growth_ratio_flood_prone.png" in docs["02_growth.md"]


# ---------------------------------------------------------------- 2. headline wording
def test_no_multiple_in_public_summary(readme):
    low = readme.lower()
    for bad in ("ten times", "10-fold", "tenfold", "×10"):
        assert bad not in low, bad
    assert "from about 73,000 to 0.77–1.19 million" in readme


def test_multiple_kept_in_technical_doc_with_caveat(docs):
    d2 = " ".join(docs["02_growth.md"].split())
    assert "about 10-fold" in d2 and "GHS-POP's modelled 1985 estimate" in d2


# ---------------------------------------------------------------- 3. radar wording
def test_radar_wording(readme, docs):
    assert doc.RADAR_SENTENCE in readme
    assert doc.RADAR_SENTENCE == ("Satellite radar (rural river valleys only) saw flooding mostly where the map marks "
                                  "flood-prone terrain, but both rely on height above drainage, so this is consistent "
                                  "with the map, not an independent test.")
    results = docs["05_satellite_check.md"].split("<!-- plan:end -->")[1]
    block = readme[readme.index("<!-- phase5:start -->"): readme.index("<!-- phase5:end -->")]
    for t in (results, block):
        for line in t.splitlines():
            for layer in ("flood v2", "fluvial"):
                for m in re.finditer(rf"(?i){layer}[^|;]*?agrees with observed flooding(\*\*)?", line):
                    after = line[m.end(): m.end() + len(doc.NOT_SEPARABLE) + 1]
                    assert doc.NOT_SEPARABLE in after, line[:120]
    assert "0.43" in block and "0.43" in results
    assert "This is a different test" in block and "**This is a different test**" in results
    assert "| fluvial alone | 1.82 |" not in results  # one pre-registered value (1.83) everywhere
    s46 = text(ROOT / "src" / "s46_phase5_figures.py")
    assert "pre-registered verdict: {m.verdict.split()[0]}; " in s46
    assert "post-hoc terrain control: not separable from terrain" in s46


# ---------------------------------------------------------------- 4. Kwali
def test_kwali_sentence(readme, docs):
    assert ("Kwali is where new building most clearly leaned toward flood-prone terrain (c.1986–2015; holds on most, "
            "not all, definitions).") in readme
    for name, t in public_text(readme, docs):
        assert "one council where" not in t, name
    s = pd.read_csv(PROCESSED / "growth_variants_summary.csv")
    k = s[(s.unit == "Kwali") & (s.era != "c.2015–2025")]
    assert (k.ratio_central > 1).all() and (k.status == "conditional").all()


# ---------------------------------------------------------------- 5. no composite ranking of wards
def test_ward_panel_without_ranking(readme, docs):
    panel = docs["05_panel.md"]
    assert "'high' on 5 or more" not in readme and "columns 'high' (of 10)" not in panel
    assert "../figures/phase5/ward_high_columns_map.png" not in panel
    assert '**"High" wards, column by column.**' in panel
    sources = docs["sources.md"]
    sec = sources[sources.index("## 16e."): sources.index("## 16f.")]
    public = sec[: sec.index("Internal only, not public")]
    assert "ward_high_columns_map.png" not in public and "ward_high_columns_map.png" in sec


# ---------------------------------------------------------------- 6. facility statuses
def test_facility_statuses_superseded(docs):
    d3 = docs["03_exposure.md"]
    sec4 = d3[d3.index("## 4. Baseline"): d3.index("**Findings.**", d3.index("## 4. Baseline"))]
    assert "status (binomial, superseded by block test)" in sec4
    assert "| **finding** |" not in sec4
    assert "binomial finding; does not hold with the block test" in " ".join(d3.split())


# ---------------------------------------------------------------- 7. growth figure
def test_growth_figure_source():
    src = text(ROOT / "src" / "s27_phase2_figures.py").split("def fig_ratio")[1].split("\ndef ")[0]
    assert "FCT, developable land (main result)" in src and "growth_variants_summary.csv" in src
    joined = re.sub(r'"\s*\n\s*f?"', "", src)  # join implicitly concatenated string literals
    assert "Flood layer: FABDEM-derived, CC BY-NC-SA 4.0; screening layer." in joined
    assert 'e.replace("c.", "")' not in src  # ticks keep "c.1986–1995"
    assert 'save(fig, "growth_ratio_flood_prone.png")' in src


# ---------------------------------------------------------------- 8. missing-person report: citation, URL, coordinates
# SHA-256 of the private URL (data/private/event_urls.csv, git-ignored): the test never holds the URL itself.
PRIVATE_URL_SHA256 = "f71f2592446adffae973ec403cd5d736e7e9513f8299e24a11aea214f90218fb"
DT_URL = re.compile(r"https?://(?:www\.)?dailytrust\.com/[^\s|,\"')\]]*")
PLACEHOLDER = "Daily Trust, 10 Sep 2026 (URL held privately; the article names a person)"


def has_private_url(t):
    return any(hashlib.sha256(u.encode()).hexdigest() == PRIVATE_URL_SHA256 for u in DT_URL.findall(t))


def test_missing_person_citation(readme, docs):
    cit = caveats.MISSING_PERSON_CITATION
    assert cit == "Daily Trust, 10 September 2026, report on flooding in Abuja and Abia"
    assert cit in docs["04_validation.md"] and cit in docs["sources.md"]
    for name, t in public_text(readme, docs):
        assert "flood " + "sweeps" not in t.lower() and "school " + "boy" not in t.lower(), name  # no headline
    assert "## 16f. One missing-person report: citation without URL" in docs["sources.md"]
    ev = pd.read_csv(PROCESSED / "flood_events.csv", dtype=str, keep_default_na=False)
    assert (ev[ev.row_id == "61"].source_url == PLACEHOLDER).all()
    s34 = text(ROOT / "src" / "s34_kutunku.py")
    assert "evk.lon.round(3), evk.lat.round(3)" in s34
    assert "label positions only" in docs["sources.md"]


def test_private_url_in_no_tracked_file():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    if not files or files == [""]:
        pytest.skip("git not available")
    for f in files:
        p = ROOT / f
        if f and p.is_file() and p.suffix.lower() in {".py", ".md", ".csv", ".json", ".geojson", ".txt", ".yml", ""}:
            assert not has_private_url(p.read_text(encoding="utf-8", errors="ignore")), f
    assert "data/private/" in text(ROOT / ".gitignore")
    from src import s32_flood_events as fe
    assert fe.S["dt_2026_0910"][0] == PLACEHOLDER


# ---------------------------------------------------------------- 9. history rewrites
def test_history_scrubbed():
    log = subprocess.run(["git", "log", "-p", "--all"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                         errors="ignore")
    if log.returncode != 0:
        pytest.skip("git not available")
    low = log.stdout.lower()
    # the strings are split so this test file does not itself carry them
    for bad in ("boy, " + "13", "mob" + "il", "kutunku-" + "market", "market " + "road", "1193" + "0073632",
                "gwagwalada " + "boy", "a boy " + "swept"):
        assert bad not in low, bad
    assert "mau" + "tech" not in low
    assert not has_private_url(log.stdout) and "flood " + "sweeps" not in low and "school " + "boy" not in low
    hashes = {h[:7] for h in subprocess.run(["git", "rev-list", "--all"], cwd=ROOT, capture_output=True,
                                            text=True).stdout.split()}
    for *_, current in doc.REWRITE_HASHES:
        assert current in hashes, current


# ---------------------------------------------------------------- 10. polish
def test_polish(readme, docs):
    assert ("FCT: mostly population growth (shift −1.9% of the change); Abaji and Gwagwalada: mixed across "
            "variants.") in readme
    d5 = docs["05_satellite_check.md"]
    assert "| 2020 | 97 | 0 | 39 | 23 |" in d5 and "| 2020.0 |" not in d5
    assert "radar. Across the" not in d5
    s29 = text(ROOT / "src" / "s29_phase3_figures.py")
    assert "people on flood-prone terrain (screening layer)" in s29
    assert "approximate planned city" in docs["05_panel.md"] and "approximate planned city" in readme

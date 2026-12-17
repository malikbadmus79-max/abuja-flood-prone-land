"""Phase 6a tests: publication figures, web map data, README top page, methods annex and docs archive.
Checks sizes, required notices, wording (no "risk", "confirm" or "validated" in new public material) and that no
personal data or private URL reaches the new files."""
import colorsys
import hashlib
import json
import re

import pytest
from PIL import Image

from src.config import ARCHIVE, DOCS, ROOT

PUB = ROOT / "figures" / "publication"
WEB = ROOT / "web"
FIGS = ["a_built_up_c1986_2025", "b_share_built_on_flood_prone", "c_people_on_flood_prone_terrain",
        "d_exposure_split_by_council", "e_councils_share_and_count", "f_kwali_vs_fct_growth_ratio", "g_radar_check"]
SIZES = {"16x9": (2400, 1350), "4x5": (2160, 2700)}
BANNER = "Screening layer, not a flood forecast or warning. Not validated against reported city floods."

# banned words in new public material; the approved negations ("not validated against reported (city) floods") are
# the only allowed use of "validated"
BANNED = re.compile(r"(?i)\b(risks?|risky|confirm\w*|validated)\b")
ALLOWED = re.compile(r"(?i)not validated against reported (city )?floods")

# personal data (as in tests/test_phase5b.py and tests/test_phase5c.py)
AGE = re.compile(r"(?i)\b(boy|girl|man|woman|child|son|daughter|teen(ager)?|pupil|student|toddler|infant|baby)\b"
                 r"\s*[,(]?\s*(aged\s*)?\d{1,2}\b|\b\d{1,2}[- ](year|yr)s?[- ]old\b|\baged\s+\d{1,2}\b"
                 r"|\(\s*(boy|girl)\b")
TITLE = re.compile(r"\b(Mr|Mrs|Ms|Miss|Master|Alhaji|Mallam|Dr|Pastor|Chief)\.?\s+[A-Z][a-z]+")
PRIVATE_URL_SHA256 = "f71f2592446adffae973ec403cd5d736e7e9513f8299e24a11aea214f90218fb"
DT_URL = re.compile(r"https?://(?:www\.)?dailytrust\.com/[^\s|,\"')\]]*")


def text(p):
    return p.read_text(encoding="utf-8")


def banned_in(t):
    return BANNED.findall(ALLOWED.sub("", t))


def readme_top():
    r = text(ROOT / "README.md")
    return r[: r.index("\n---\n\n# Phase details")]


def checks():
    return json.loads(text(PUB / "checks.json"))


def new_public_texts():
    files = [DOCS / "methods_annex.md", ARCHIVE / "README.md", *[p for p in WEB.rglob("*") if p.suffix in
                                                                  {".html", ".js", ".css", ".json", ".geojson"}]]
    out = [(p.relative_to(ROOT).as_posix(), text(p)) for p in files]
    out.append(("README.md (top page)", readme_top()))
    out += [(f"figure {k}", v["text"]) for k, v in checks().items()]
    return out


# ---------------------------------------------------------------- 1. publication figures
@pytest.mark.parametrize("name", FIGS)
@pytest.mark.parametrize("fmt", SIZES)
def test_figure_files(name, fmt):
    png, svg = PUB / f"{name}_{fmt}.png", PUB / f"{name}_{fmt}.svg"
    assert png.stat().st_size > 50_000 and svg.stat().st_size > 20_000
    with Image.open(png) as im:
        assert im.size == SIZES[fmt]  # 2x of 1200x675 / 1080x1350
    assert svg.read_text(encoding="utf-8", errors="ignore").lstrip().startswith("<?xml")


def test_figure_checks_pass():
    c = checks()
    assert set(c) == {f"{n}_{f}" for n in FIGS for f in SIZES}
    for k, v in c.items():
        fmt = k.rsplit("_", 1)[1]
        assert v["overlaps"] == [] and v["outside"] == [], k
        assert v["min_body_px"] >= (10.5 if fmt == "4x5" else 10.0), k  # readable at phone width
        assert v["min_footer_px"] >= 8.0, k
        assert v["banned"] == [] and not banned_in(v["text"]), k
        assert tuple(v["png_px"]) == SIZES[fmt], k


def test_figure_source_and_licence_lines():
    for k, v in checks().items():
        t = " ".join(v["text"].split())
        assert "Source:" in t and "Licence:" in t, k
        if not k.startswith("a_"):  # every figure except the built-up map shows flood-prone terrain
            assert "CC BY-NC-SA 4.0" in t, k
        if k.startswith(("a_", "b_", "c_", "d_", "e_", "f_")):
            assert "GHSL" in t, k
        if k.startswith(("a_", "g_")):
            assert "geoBoundaries" in t, k
        if k.startswith(("c_", "e_")):
            assert "WorldPop" in t, k
        if k.startswith("f_"):
            assert "OpenStreetMap" in t and "ODbL" in t, k
        if k.startswith("e_"):
            assert "GRID3" in t and "no ward polygons drawn" in t, k


def test_radar_figure_caption_and_cems_notice():
    for f in SIZES:
        t = " ".join(checks()[f"g_radar_check_{f}"]["text"].split())
        assert "Rural river valleys only; consistent with the map, not an independent test." in t
        assert "Contains modified Copernicus Emergency Management Service information 2026" in t


def test_figure_titles_state_findings():
    want = {"b_": "about 23%", "c_": "0.77–1.19 million", "e_": "Kwali (about 38%)",
            "f_": "holds on most, not all, definitions", "a_": "97 km²"}
    for k, v in checks().items():
        for pre, s in want.items():
            if k.startswith(pre):
                assert s in " ".join(v["text"].split()), k


def _svg_colours(t):
    return set(re.findall(r"#[0-9A-Fa-f]{6}\b", t))


def test_no_red_in_figures_or_web():
    def reddish(h):
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        hue, light, sat = colorsys.rgb_to_hls(r, g, b)
        return sat > 0.35 and 0.1 < light < 0.9 and (hue < 20 / 360 or hue > 340 / 360)
    for p in [*PUB.glob("*.svg"), WEB / "style.css", WEB / "app.js", WEB / "index.html"]:
        bad = [c for c in _svg_colours(p.read_text(encoding="utf-8", errors="ignore")) if reddish(c)]
        assert not bad, (p.name, bad)


def test_fonts_bundled_with_licence():
    for wt in ("Regular", "Semibold", "Bold"):
        assert (ROOT / "assets" / "fonts" / f"SourceSans3-{wt}.ttf").stat().st_size > 100_000
    assert "SIL OPEN FONT LICENSE" in text(ROOT / "assets" / "fonts" / "LICENSE.md").upper()
    assert "SIL OPEN FONT LICENSE" in text(WEB / "fonts" / "LICENSE.md").upper()


# ---------------------------------------------------------------- 2. web map
def test_web_size_under_5_mb():
    total = sum(p.stat().st_size for p in WEB.rglob("*") if p.is_file())
    assert total < 5_000_000, total
    for p in WEB.rglob("*"):
        if p.is_file():
            assert p.stat().st_size < 1_000_000, p.name


def test_web_page_notices():
    html = text(WEB / "index.html")
    assert BANNER in html
    assert "How to read this" in html and "Limitations" in html
    assert html.count('href="Abuja_Flood_Prone_Land_Brief.pdf"') == 2  # copied next to index.html by the workflow
    repo = "https://github.com/malikbadmus79-max/abuja-flood-prone-land"
    assert f'href="{repo}/blob/master/docs/methods_annex.md"' in html and f'href="{repo}"' in html
    for notice in ("CC BY-NC-SA 4.0", "GHSL R2023A © European Union, CC BY 4.0", "WorldPop R2025A population, CC BY 4.0",
                   "GRID3 NGA wards, CC BY-SA 4.0", "geoBoundaries ADM2, CC BY 4.0", "OpenStreetMap contributors, ODbL",
                   "SIL Open Font License 1.1"):
        assert notice in html, notice
    js = text(WEB / "app.js")
    assert "CC BY-NC-SA 4.0" in js  # also in the map's attribution line


def test_web_no_api_keys_and_pinned_cdn():
    for p in (WEB / "index.html", WEB / "app.js"):
        t = text(p).lower()
        for bad in ("apikey", "api_key", "access_token", "accesstoken", "key=", "mapbox", "carto"):
            assert bad not in t, (p.name, bad)
    html = text(WEB / "index.html")
    assert html.count('integrity="sha256-') == 2 and "leaflet@1.9.4" in html


def test_web_overlays():
    ov = json.loads(text(WEB / "data" / "overlays.json"))
    (s, w), (n, e) = ov["bounds"]
    assert 8.2 < s < n < 9.6 and 6.6 < w < e < 7.9  # around the FCT
    sizes = set()
    for f in ov["files"]:
        with Image.open(WEB / "data" / f) as im:
            sizes.add(im.size)
            assert im.mode == "P"
    assert len(sizes) == 1 and set(ov["files"]) == {"flood_prone.png", "heat_hotspots.png", "built_1986.png",
                                                    "built_2025.png"}


def test_web_councils_are_geoboundaries_outlines():
    gj = json.loads(text(WEB / "data" / "councils.geojson"))
    assert len(gj["features"]) == 6 and "geoBoundaries" in gj["attribution"]
    names = {f["properties"]["name"] for f in gj["features"]}
    assert names == {"AMAC", "Abaji", "Bwari", "Gwagwalada", "Kuje", "Kwali"}
    for f in gj["features"]:
        assert set(f["properties"]) == {"name"}  # outlines only; no flood values on polygons


def test_web_wards_are_points_with_both_products():
    d = json.loads(text(WEB / "data" / "wards.json"))
    assert "no ward polygons" in d["note"] and "CC BY-NC-SA 4.0" in d["note"] and "CC BY-SA 4.0" in d["note"]
    assert len(d["wards"]) == 62
    for w in d["wards"]:
        assert set(w) == {"ward", "council", "lat", "lon", "ghs", "wp"}  # a point, no geometry
        for k in ("ghs", "wp"):
            n, s = w[k]["n"], w[k]["share"]
            assert len(n) == len(s) == 3 and n[0] <= n[1] <= n[2] and s[0] <= s[1] <= s[2] <= 1
            assert n[2] <= w[k]["pop"] + 1


def test_web_facilities_are_council_counts_only():
    d = json.loads(text(WEB / "data" / "facilities.json"))
    assert "no names, no points" in d["note"]
    assert [u["unit"] for u in d["units"]][0] == "FCT" and len(d["units"]) == 7
    for u in d["units"]:
        assert set(u) == {"unit", "schools", "health"}
        for k in ("schools", "health"):
            lo, mid, hi = u[k]["flood_prone"]
            assert lo <= mid <= hi <= u[k]["total"]
    fct = d["units"][0]
    assert fct["schools"]["total"] == sum(u["schools"]["total"] for u in d["units"][1:])


def test_pages_workflow():
    wf = text(ROOT / ".github" / "workflows" / "pages.yml")
    for s in ("actions/upload-pages-artifact", "actions/deploy-pages", "cp -r web/. _site/",
              "cp brief/Abuja_Flood_Prone_Land_Brief.pdf _site/", "path: _site", "pages: write", "id-token: write"):
        assert s in wf, s
    assert re.search(r"branches: \[[^\]]*\bmaster\b", wf)  # this repository's branch
    assert (ROOT / "brief" / "Abuja_Flood_Prone_Land_Brief.pdf").stat().st_size > 100_000


# ---------------------------------------------------------------- 3. README top page
def test_readme_top_page():
    top = readme_top()
    order = ["## Headline", "## Key findings", "## Figures", "## Explore", "## How to reproduce", "## Limitations",
             "## History-rewrite note", "## Licences"]
    assert [top.index(h) for h in order] == sorted(top.index(h) for h in order)
    findings = top[top.index("## Key findings"): top.index("## Figures")]
    assert len(re.findall(r"(?m)^[1-9]\. ", findings)) == 5
    figs = re.findall(r"!\[[^\]]*\]\((figures/publication/[^)]+\.png)\)", top)
    assert len(figs) == 3 and all((ROOT / f).exists() for f in figs)
    for s in ("web/index.html", "docs/methods_annex.md", "brief/Abuja_Flood_Prone_Land_Brief.pdf", "docs/archive/",
              "github.com/malikbadmus79-max/abuja-flood-prone-land"):
        assert s in top, s


def test_links_resolve():
    for p in (ROOT / "README.md", DOCS / "methods_annex.md", ARCHIVE / "README.md"):
        for link in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text(p)):
            if link.startswith(("http://", "https://", "mailto:")):
                continue
            assert (p.parent / link).exists(), (p.name, link)


# ---------------------------------------------------------------- 4. methods annex and archive
def test_methods_annex_sections():
    t = text(DOCS / "methods_annex.md")
    for h in ("## 1. Data", "## 2. Hazard layers", "## 3. Growth", "## 4. Present-day exposure",
              "## 5. Testing the map against reported floods", "## 6. Satellite check", "## 7. Exposure split",
              "## 8. Decision log", "## 9. Limitations"):
        assert h in t, h
    assert "| Choice | Alternatives considered | Why |" in t
    sec5 = " ".join(t[t.index("## 5."): t.index("## 6.")].split())
    assert "**21 events**" in sec5 and "**12 held-out events**" in sec5 and "**17**" in sec5
    sec6 = " ".join(t[t.index("## 6."): t.index("## 7.")].split())
    assert "cannot be separated from terrain" in sec6 and "1.83, 1.52–2.16" in sec6
    assert "consistent with the map, not an independent test" in sec6


def test_phase_docs_archived():
    names = ["00_data_inventory", "01_hazards", "01b_revisions", "02_growth", "03_exposure", "04_validation",
             "05_panel", "05_satellite_check"]
    note = text(ARCHIVE / "README.md")
    for n in names:
        assert (ARCHIVE / f"{n}.md").exists() and not (DOCS / f"{n}.md").exists(), n
        assert f"({n}.md)" in note, n
    assert "methods annex" in note.lower()
    # images in archived docs point two levels up
    for p in ARCHIVE.glob("*.md"):
        for img in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text(p)):
            assert img.startswith("../../figures/") and (p.parent / img).exists(), (p.name, img)


# ---------------------------------------------------------------- 5. wording and personal data in new material
def test_no_banned_words_in_new_public_material():
    for name, t in new_public_texts():
        assert not banned_in(t), (name, banned_in(t))


def test_no_personal_data_in_new_material():
    for name, t in new_public_texts():
        assert not AGE.search(t), (name, AGE.search(t).group(0))
        assert not TITLE.search(t), (name, TITLE.search(t).group(0))
        assert not any(hashlib.sha256(u.encode()).hexdigest() == PRIVATE_URL_SHA256 for u in DT_URL.findall(t)), name
        low = t.lower()
        assert "flood " + "sweeps" not in low and "school " + "boy" not in low and "mob" + "il" not in low, name
    # no named schools or clinics: the web data hold council counts only, and ward names come from GRID3 wards
    fac = text(WEB / "data" / "facilities.json").lower()
    for word in ("school ", "primary school", "hospital", "clinic", "lea ", "phc "):
        assert word not in fac.replace("all schools", "").replace("schools", ""), word


# ---------------------------------------------------------------- pre-push (first push to GitHub)
def test_footer_readable_at_a4_width():
    for k, v in checks().items():
        assert v["footer_pt_at_a4"] >= 7.5, k  # source and licence lines, figure printed 210 mm wide
        assert "github.com/malikbadmus79-max/abuja-flood-prone-land" in " ".join(v["text"].split()), k


def test_gitignore_covers_data_and_secrets():
    import subprocess
    paths = ["data/raw/x.tif", "data/interim/x.csv", "data/interim/sub/x.tif", "data/private/x.csv", ".venv/x",
             ".cdsapirc", ".env", "credentials.json", "key.pem", "figures/x.tif", "x.nc", "x.zip", "x.gpkg"]
    r = subprocess.run(["git", "check-ignore", *paths], cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 128:
        pytest.skip("git not available")
    assert set(r.stdout.split()) == set(paths)
    tracked_but_ignored = subprocess.run(["git", "ls-files", "-ci", "--exclude-standard"], cwd=ROOT,
                                         capture_output=True, text=True).stdout.split()
    assert tracked_but_ignored == []


def test_roads_geojson_gone_from_history():
    import subprocess
    r = subprocess.run(["git", "log", "--all", "--format=%h", "--", "data/processed/exposure_major_roads_flood.geojson"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("git not available")
    assert r.stdout.strip() == ""  # fourth history rewrite: OSM geometry joined to flood scores is not published

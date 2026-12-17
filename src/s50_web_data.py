"""Phase 6a: data files for the web map (web/data/). No new analysis: every value is read from an existing output.

Writes
- flood_prone.png    flood-prone terrain, screening layer (flood score v2 central >= 0.5, 100 m), FCT only
- heat_hotspots.png  relative heat hotspots (top 20 % of settled cells by heat score v2)
- built_1986.png, built_2025.png   GHSL built-up cells (>= 10 % built surface), FCT only
- overlays.json      image bounds (lat/lon) of the PNGs, which are warped to Web Mercator
- councils.geojson   geoBoundaries ADM2 outlines (CC BY 4.0), simplified; no GRID3 polygons
- wards.json         one label position per ward (no polygons) with people on flood-prone terrain, both products
- facilities.json    council-level school / health facility counts (no names, no points)
- fonts/             Source Sans 3 (SIL OFL 1.1), subset to Latin, WOFF
All flood-derived files carry FABDEM's CC BY-NC-SA 4.0 (see web/index.html and README, Licences).
"""
import json
import re
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from PIL import Image
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds

from src.config import FCT_COUNCILS, FCT_WARDS, INTERIM, PROCESSED, ROOT
from src.grid import G100, fct_mask, read
from src.s17_phase1_summary import label_point
from src.s28_exposure import short

WEB = ROOT / "web"
OUT = WEB / "data"

# colours as in the publication figures (no red)
FLOOD_RGBA = (0x3F, 0x6E, 0x98, 150)
HEAT_RGBA = (0xB8, 0x86, 0x0B, 200)
BUILT_RGBA = (0x14, 0x21, 0x2B, 230)

PRODUCTS = {"GHS-POP 2025 (projected)": "ghs", "WorldPop R2025A 2025": "wp"}


def to_mercator(mask: np.ndarray):
    """Warp a boolean 100 m mask (EPSG:32632) to EPSG:3857 (nearest); return the array and its lat/lon bounds."""
    src_tr, (h, w) = G100.transform, mask.shape
    left, bottom, right, top = G100.bounds
    dst_tr, dw, dh = calculate_default_transform(G100.crs, "EPSG:3857", w, h, left, bottom, right, top)
    dst = np.zeros((dh, dw), dtype="uint8")
    reproject(mask.astype("uint8"), dst, src_transform=src_tr, src_crs=G100.crs, dst_transform=dst_tr,
              dst_crs="EPSG:3857", resampling=Resampling.nearest)
    b = rasterio.transform.array_bounds(dh, dw, dst_tr)  # (south, west, north, east)
    s, wv, n, e = b[1], b[0], b[3], b[2]
    lon0, lat0, lon1, lat1 = transform_bounds("EPSG:3857", "EPSG:4326", wv, s, e, n)
    return dst.astype(bool), [[round(lat0, 6), round(lon0, 6)], [round(lat1, 6), round(lon1, 6)]]


def save_png(mask: np.ndarray, rgba, name: str):
    """One-colour paletted PNG with transparency (small file)."""
    img = Image.fromarray(mask.astype("uint8"), mode="L").convert("P")
    img.putpalette([0, 0, 0, *rgba[:3]] + [0] * (256 - 2) * 3)
    img.save(OUT / name, optimize=True, transparency=bytes([0, rgba[3]]))


def overlays():
    fct = fct_mask(G100)
    layers = {
        "flood_prone.png": (read(INTERIM / "flood" / "flood_score_v2_central_g100.tif") >= 0.5, FLOOD_RGBA),
        "heat_hotspots.png": (read(INTERIM / "heat" / "v2" / "heat_hotspot_v2_top20.tif") == 1, HEAT_RGBA),
        "built_1986.png": (read(INTERIM / "growth" / "built_m2_1985_g100.tif") >= 1000, BUILT_RGBA),
        "built_2025.png": (read(INTERIM / "growth" / "built_m2_2025_g100.tif") >= 1000, BUILT_RGBA),
    }
    bounds = {}
    for name, (m, rgba) in layers.items():
        merc, bnd = to_mercator(m & fct)
        save_png(merc, rgba, name)
        bounds[name] = bnd
    assert len({json.dumps(b) for b in bounds.values()}) == 1  # one grid, one set of bounds
    (OUT / "overlays.json").write_text(json.dumps({"bounds": next(iter(bounds.values())),
                                                   "files": list(bounds)}, indent=1), encoding="utf-8")


def councils():
    c = gpd.read_file(FCT_COUNCILS).to_crs(G100.crs)
    c["geometry"] = c.geometry.simplify(120)
    c = c.to_crs("EPSG:4326")
    feats = [{"type": "Feature", "properties": {"name": short(r.shapeName)},
              "geometry": json.loads(gpd.GeoSeries([r.geometry]).to_json())["features"][0]["geometry"]}
             for r in c.itertuples()]
    gj = {"type": "FeatureCollection", "features": feats,
          "attribution": "Council outlines: geoBoundaries ADM2 (CC BY 4.0), simplified"}
    txt = json.dumps(gj, separators=(",", ":"))
    txt = re.sub(r"(-?\d+\.\d{5})\d+", r"\1", txt)  # ~1 m precision is plenty for a simplified outline
    (OUT / "councils.geojson").write_text(txt, encoding="utf-8")


def wards():
    p = pd.read_csv(PROCESSED / "exposure_people.csv")
    p = p[p.level == "ward"]
    w = gpd.read_file(FCT_WARDS).to_crs(G100.crs)
    w["council"] = w["lga"].map(short)
    pts = gpd.GeoSeries([label_point(g) for g in w.geometry], crs=G100.crs).to_crs("EPSG:4326")
    rows = []
    for (ward, council), pt in zip(zip(w["ward"], w["council"]), pts):
        r = {"ward": ward, "council": council, "lat": round(pt.y, 4), "lon": round(pt.x, 4)}
        for prod, key in PRODUCTS.items():
            s = p[(p.unit == ward) & (p.council == council) & (p["product"] == prod)]
            assert len(s) == 1, (ward, council, prod)
            s = s.iloc[0]
            r[key] = {"pop": int(s.population),
                      "n": [int(s.flood_low), int(s.flood_central), int(s.flood_high)],
                      "share": [float(s.flood_share_low), float(s.flood_share_central), float(s.flood_share_high)]}
        rows.append(r)
    out = {"note": "One label position per ward (inside the ward); no ward polygons. Ward names and positions: "
                   "GRID3 wards (CC BY-SA 4.0). People on flood-prone terrain: FABDEM-derived screening layer "
                   "(CC BY-NC-SA 4.0), GHS-POP R2023A (2025 projected) and WorldPop R2025A (CC BY 4.0). "
                   "n and share are [low, central, high] flood variant.",
           "wards": rows}
    (OUT / "wards.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def facilities():
    f = pd.read_csv(PROCESSED / "exposure_facilities.csv")
    out = []
    for unit in ["FCT", *sorted(u for u in f.unit.unique() if u != "FCT")]:
        r = {"unit": unit}
        for grp, key in (("all schools", "schools"), ("all health facilities", "health")):
            s = f[(f.unit == unit) & (f.group == grp)].iloc[0]
            r[key] = {"total": int(s.n), "flood_prone": [int(s.in_flood_low), int(s.in_flood_central),
                                                         int(s.in_flood_high)]}
        out.append(r)
    note = ("Counts per council only (no names, no points). A facility counts as on flood-prone terrain when its point "
            "falls in a 100 m cell with flood score v2 >= 0.5; [low, central, high] flood variant. Facility points: "
            "GRID3 health and education facilities (CC BY 4.0); flood layer FABDEM-derived (CC BY-NC-SA 4.0).")
    (OUT / "facilities.json").write_text(json.dumps({"note": note, "units": out}, indent=1), encoding="utf-8")


def fonts():
    """Subset Source Sans 3 to Latin + common punctuation (WOFF, zlib) so the page stays small."""
    from fontTools import subset
    d = WEB / "fonts"
    d.mkdir(exist_ok=True)
    for wt in ("Regular", "Semibold"):
        opts = subset.Options()
        opts.flavor = "woff"
        opts.layout_features = ["kern", "liga", "tnum"]
        f = subset.load_font(str(ROOT / "assets" / "fonts" / f"SourceSans3-{wt}.ttf"), opts)
        s = subset.Subsetter(opts)
        s.populate(unicodes=list(range(0x20, 0x7F)) + list(range(0xA0, 0x180)) +
                   [0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x2212, 0x00B2, 0x2265, 0x2264,
                    0x00D7, 0x2192])
        s.subset(f)
        subset.save_font(f, str(d / f"SourceSans3-{wt}.woff"), opts)
    (d / "LICENSE.md").write_text((ROOT / "assets" / "fonts" / "LICENSE.md").read_text(encoding="utf-8"),
                                  encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    overlays(), councils(), wards(), facilities(), fonts()
    total = sum(p.stat().st_size for p in WEB.rglob("*") if p.is_file())
    for p in sorted(WEB.rglob("*")):
        if p.is_file():
            print(f"{p.relative_to(WEB)}: {p.stat().st_size / 1024:.0f} KB")
    print(f"web/ total: {total / 1e6:.2f} MB")


if __name__ == "__main__":
    main()

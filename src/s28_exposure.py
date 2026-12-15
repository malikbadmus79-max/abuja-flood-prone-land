"""Phase 3: present-day exposure of people, schools, health facilities and roads (FCT, area councils, GRID3 wards).

Hazard layers (Phase 1b, G100):
- Flood: flood score v2 low / central / high (0-1 = share of the 100 m cell that is flood-prone).
- Heat: heat score v2 hotspots = top 20 % of SETTLED FCT cells (GHS-BUILT-S 2020 >= 1,000 m2); top 10 / 30 % as variants.
  Heat is present-day only. Settled = data/interim/heat/v2/settled_g100.tif.

1. People (2025): GHS-POP R2023A 2025 (projected) and WorldPop R2025A 2025, both on G100 (sum-preserving, rescaled to the
   source FCT total; Phase 2 files). People in flood = sum(pop x flood score) (fractional, as Phase 2). People in heat =
   sum(pop in hotspot cells). People in both = sum(pop x flood score x hotspot).
2. Facilities (GRID3 schools, GRID3 health facilities v4.0): cleaned (outside the FCT dropped; same normalised name within
   50 m = duplicate, one kept). In a flood zone = the point's 100 m cell has flood score >= 0.5; buffer variant = any
   cell with score >= 0.5 within 100 m of the point. In a heat hotspot = point in a hotspot cell. Both = both.
3. Roads (OSM, HOT export): lines cut into pieces of <= 10 m; each piece takes the cell of its midpoint. Road km in flood
   zones = pieces in cells with score >= 0.5. Centreline km (the headline) counts a dual carriageway once (a one-way
   piece with an opposite-direction piece of another way of the same class within 60 m weighs 0.5); carriageway km
   counts each OSM way (reference only). Trunk/primary stretches in flood zones (central) are merged into SECTIONS: same
   class and same name (or ref, if unnamed), within SECTION_GAP_M of each other. Sections = "major road sections
   crossing flood-prone terrain (candidates for field checks)". The public output is km only
   (exposure_major_road_sections.csv); the section geometry is written to data/interim/roads/ (local only: it combines
   ODbL OSM geometry with the CC BY-NC-SA FABDEM-derived flood layer).
4. Baseline for services: share of facilities in flood zones vs share of SETTLED land in flood zones (and, as a check,
   the share of people living in flood-zone cells, both products). Ratio > 1 = services over-exposed.
   Heat: only facilities in settled cells can be in a hotspot, so the heat share is in_heat / facilities in settled
   cells (not / all facilities), against the settled-land hotspot share.
5. Consistent direction = the direction (above / below the reference) is the same for every flood variant and both
   population products (and, for heat, every hotspot threshold). Material = the ratio is outside 0.9-1.1 in every
   variant. Facility groups: exact binomial test against the settled-land share (central / top 20 %), Benjamini-Hochberg
   FDR across ALL groups and both hazards tested; FCR-adjusted (Benjamini-Yekutieli) Wilson intervals. Status:
   "finding" = consistent direction AND FDR q < 0.05 AND the FCR interval excludes the baseline AND n >= 30;
   n < 30 = "indicative only".
6. Positional check: every facility point moved 50 m and 100 m in a random direction (200 draws); counts in flood zones
   and the share of facilities whose flag changes.
Outputs: data/processed/exposure_*.csv; data/interim/roads/major_road_sections_flood.geojson (local only).
"""
import ast
import re
import unicodedata

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import shapely.ops
from rasterio.features import rasterize
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from src.config import CRS_METRIC, FCT_BOUNDARY, FCT_COUNCILS, FCT_WARDS, INTERIM, PROCESSED
from src.grid import G100, Grid, council_raster, fct_mask, read

FL = INTERIM / "flood"
HV2 = INTERIM / "heat" / "v2"
VARIANTS = ("low", "central", "high")
HEAT_P = (10, 20, 30)
HEAT_MAIN = 20
PRODUCTS = {"GHS-POP 2025 (projected)": INTERIM / "growth" / "pop_ghs_2025_g100.tif",
            "WorldPop R2025A 2025": INTERIM / "growth" / "pop_wp_2025_g100.tif"}
SCORE_MIN = 0.5
BUFFER_M = 100.0
DUP_M = 50.0
STEP_M = 10.0
DUAL_M = 60.0  # max distance between the two carriageways of a dual carriageway
ROAD_CLASS = {"motorway": "trunk", "motorway_link": "trunk", "trunk": "trunk", "trunk_link": "trunk",
              "primary": "primary", "primary_link": "primary", "secondary": "secondary", "secondary_link": "secondary",
              "tertiary": "other", "tertiary_link": "other", "unclassified": "other", "residential": "other",
              "living_street": "other", "service": "other", "track": "other"}
ROAD_EXCLUDED = "footway, path, steps, pedestrian (not vehicle roads); construction, proposed, planned (not built); corridor, raceway"
CUTOFF_CLASSES = ("trunk", "primary")
FACILITIES = {"school": (INTERIM / "services" / "schools_grid3_fct.gpkg", "name"),
              "health": (INTERIM / "services" / "health_facilities_grid3_v4_fct.gpkg", "facility_name")}


def short(n):
    return n.replace("Municipal Area Council", "AMAC")


# ---------------------------------------------------------------- generic helpers (tested)
def cell_index(x, y, grid: Grid):
    """Row/col of the cell containing each point, and a validity flag (inside the grid)."""
    col = np.floor((np.asarray(x) - grid.xmin) / grid.res).astype(int)
    row = np.floor((grid.ymax - np.asarray(y)) / grid.res).astype(int)
    ok = (row >= 0) & (row < grid.height) & (col >= 0) & (col < grid.width)
    return row, col, ok


def sample(arr, x, y, grid: Grid, fill=np.nan):
    """Value of `arr` at the cell containing each point (fill outside the grid)."""
    row, col, ok = cell_index(x, y, grid)
    out = np.full(len(row), fill, dtype="float64")
    out[ok] = arr[row[ok], col[ok]]
    return out


def near_mask(mask, x, y, grid: Grid, radius):
    """True where any True cell of `mask` lies within `radius` (m) of the point (distance to the cell's square)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    row, col, _ = cell_index(x, y, grid)
    k = int(np.ceil(radius / grid.res)) + 1
    hit = np.zeros(len(x), bool)
    for di in range(-k, k + 1):
        for dj in range(-k, k + 1):
            r, c = row + di, col + dj
            ok = (r >= 0) & (r < grid.height) & (c >= 0) & (c < grid.width)
            x0 = grid.xmin + c * grid.res
            y1 = grid.ymax - r * grid.res
            dx = np.maximum(np.maximum(x0 - x, x - (x0 + grid.res)), 0)
            dy = np.maximum(np.maximum((y1 - grid.res) - y, y - y1), 0)
            close = np.hypot(dx, dy) <= radius
            m = np.zeros(len(x), bool)
            m[ok] = mask[r[ok], c[ok]]
            hit |= close & m
    return hit


def norm_name(s):
    """Lower case, accents and punctuation removed, whitespace collapsed ('' for missing)."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


ABBREV = [(r"\blocal government education authority\b", "lea"), (r"\blocal education authority\b", "lea"),
          (r"\blgea\b", "lea"), (r"\buniversal basic education\b", "ube"), (r"\bu b e\b", "ube"),
          (r"\bcentre\b", "center"), (r"\bphc\b", "primary health center"), (r"\bgss\b", "government secondary school"),
          (r"\bjss\b", "junior secondary school"), (r"\bfct\b", ""), (r"\babuja\b", "")]
GENERIC = set("""school schools primary secondary junior senior nursery pre infant health center clinic hospital lea ube
government model international academy college and the of comprehensive day science general maternity home medical
care centre institute pilot central basic education federal staff 1 2 3""".split())
LEVELS = {"nursery", "primary", "junior", "senior", "secondary", "college", "infant", "pre"}


def variant_name(s):
    """norm_name with common abbreviations unified (LGEA/Local Government Education Authority -> lea, UBE, centre)."""
    s = norm_name(s)
    for pat, rep in ABBREV:
        s = re.sub(pat, rep, s)
    return re.sub(r"\s+", " ", s).strip()


def same_name(a, b, rule="exact"):
    """exact: identical normalised names. variant: identical after unifying abbreviations, or the word set of one
    name contained in the other's, the shorter having >= 3 words of which >= 1 is not generic (school, clinic, lea ...),
    and the longer adding no school level (nursery, primary, junior, secondary ...)."""
    if rule == "exact":
        na, nb = norm_name(a), norm_name(b)
        return na != "" and na == nb
    na, nb = variant_name(a), variant_name(b)
    if na == "" or nb == "":
        return False
    if na == nb:
        return True
    ta, tb = set(na.split()), set(nb.split())
    small, big = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    if (big - small) & LEVELS:  # e.g. "X School" vs "X Junior Secondary School": another level on the same site
        return False
    return len(small) >= 3 and bool(small - GENERIC) and small <= big


def duplicate_groups(names, x, y, dist, rule="exact"):
    """Group id per point: points within `dist` m whose names match under `rule` (chained) share a group."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    pairs = cKDTree(np.c_[x, y]).query_pairs(dist, output_type="ndarray")
    if len(pairs):
        pairs = pairs[np.array([same_name(names[i], names[j], rule) for i, j in pairs], bool)]
    n = len(x)
    from scipy.sparse import coo_matrix
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])) if len(pairs) else ([], ([], [])), shape=(n, n))
    return connected_components(g, directed=False)[1]


def _dedupe(g, name_col, dist, rule, priority):
    g = g.copy()
    g["_grp"] = duplicate_groups(g[name_col].tolist(), g.geometry.x, g.geometry.y, dist, rule)
    keys, asc = ["_grp"], [True]
    for col, a in (priority or []):
        keys.append(col)
        asc.append(a)
    g = g.sort_values(keys + ["_order"], ascending=asc + [True])
    first = ~g.duplicated("_grp")
    kept_name = g[first].set_index("_grp")[name_col]
    dup = g[~first].copy()
    dup["duplicate_of"] = dup["_grp"].map(kept_name)
    return g[first].sort_values("_order").drop(columns="_grp"), dup.drop(columns="_grp")


def clean_points(gdf, name_col, fct_poly, dist=DUP_M, priority=None):
    """Drop points outside `fct_poly` (metric CRS); then duplicates within `dist` m, first with exactly the same
    normalised name, then with name variants (see same_name). One point per group is kept (first by `priority`, a list
    of (column, ascending) sort keys, then input order). Returns (clean, removed, report rows)."""
    g = gdf.to_crs(CRS_METRIC).reset_index(drop=True)
    g["_order"] = np.arange(len(g))
    inside = g.within(fct_poly)
    out = g[~inside].assign(removed_reason="outside the FCT boundary", duplicate_of="")
    g = g[inside]
    g, d1 = _dedupe(g, name_col, dist, "exact", priority)
    g, d2 = _dedupe(g, name_col, dist, "variant", priority)
    r1, r2 = f"duplicate: same name within {dist:.0f} m", f"duplicate: name variant within {dist:.0f} m"
    removed = pd.concat([out, d1.assign(removed_reason=r1), d2.assign(removed_reason=r2)], ignore_index=True)
    keep = g.drop(columns="_order").reset_index(drop=True)
    report = [{"reason": "outside the FCT boundary", "removed": int(len(out))},
              {"reason": r1, "removed": int(len(d1))}, {"reason": r2, "removed": int(len(d2))}]
    return keep, removed.drop(columns="_order"), report


def wilson(k, n, z=1.96):
    """95 % Wilson interval for a proportion k/n."""
    if n == 0:
        return np.nan, np.nan
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def bh_qvalues(p):
    """Benjamini-Hochberg adjusted p-values (q-values), same order as p."""
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    o = np.argsort(p)
    q = p[o] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[o] = np.clip(q, 0, 1)
    return out


def fcr_z(n_selected, n_tests, alpha=0.05):
    """z for Benjamini-Yekutieli FCR-adjusted intervals: level 1 - alpha * R / m (R selected of m tests)."""
    from scipy.stats import norm
    a = alpha * max(n_selected, 1) / max(n_tests, 1)
    return float(norm.ppf(1 - a / 2))


def material(ratios, lo=0.9, hi=1.1):
    """True if every ratio lies outside the band [lo, hi] on the same side."""
    r = np.asarray(ratios, float)
    return bool(np.all(r > hi) or np.all(r < lo))


def status(consistent, q, ci_excludes, n, n_min=30, alpha=0.05):
    """'finding' / 'indicative only (n < 30)' / 'no finding'."""
    if n < n_min:
        return f"indicative only (n < {n_min})"
    return "finding" if (consistent and q < alpha and ci_excludes) else "no finding"


def direction(values, ref):
    """'above' if every value > its reference, 'below' if every value < it, else 'mixed'. ref: scalar or same length."""
    v = np.asarray(values, float)
    r = np.broadcast_to(np.asarray(ref, float), v.shape)
    if np.all(v > r):
        return "above"
    if np.all(v < r):
        return "below"
    return "mixed"


def split_lines(geoms, step=STEP_M):
    """Cut lines into equal pieces of <= `step` m. Returns parent index, piece start/end distance, midpoint x/y."""
    geoms = np.asarray(geoms)
    L = shapely.length(geoms)
    n = np.maximum(np.ceil(L / step), 1).astype(int)
    parent = np.repeat(np.arange(len(geoms)), n)
    k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
    piece = (L / n)[parent]
    start = k * piece
    mid = shapely.line_interpolate_point(geoms[parent], start + piece / 2)
    return parent, start, start + piece, shapely.get_x(mid), shapely.get_y(mid)


def piece_vectors(geoms, parent, start, end):
    """Unit direction vector (dx, dy) of each piece, from its start point to its end point."""
    g = np.asarray(geoms)[parent]
    a, b = shapely.line_interpolate_point(g, start), shapely.line_interpolate_point(g, end)
    dx, dy = shapely.get_x(b) - shapely.get_x(a), shapely.get_y(b) - shapely.get_y(a)
    n = np.hypot(dx, dy)
    n[n == 0] = 1
    return dx / n, dy / n


def pair_weights(x, y, dx, dy, way, group, eligible, max_dist=DUAL_M, cos_max=-0.7):
    """Weight 0.5 for pieces of a one-way carriageway with an opposite-direction partner piece (another way, same
    group) within `max_dist` m: the two carriageways of a dual carriageway then count once. Others weigh 1."""
    w = np.ones(len(x))
    idx = np.flatnonzero(eligible)
    if len(idx) < 2:
        return w
    pairs = cKDTree(np.c_[x[idx], y[idx]]).query_pairs(max_dist, output_type="ndarray")
    if not len(pairs):
        return w
    i, j = idx[pairs[:, 0]], idx[pairs[:, 1]]
    ok = (way[i] != way[j]) & (group[i] == group[j]) & (dx[i] * dx[j] + dy[i] * dy[j] <= cos_max)
    w[np.unique(np.r_[i[ok], j[ok]])] = 0.5
    return w


def runs(flag):
    """(start, end) index pairs of consecutive True runs (end exclusive)."""
    f = np.r_[False, np.asarray(flag, bool), False]
    d = np.diff(f.astype(int))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


# ---------------------------------------------------------------- layers
def fill_nearest(r, where):
    """Cells in `where` with r == 0 take the value of the nearest cell with r > 0."""
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(r == 0, return_distances=False, return_indices=True)
    out = r.copy()
    gap = where & (r == 0)
    out[gap] = r[idx[0][gap], idx[1][gap]]
    return out, int(gap.sum())


def ward_raster(grid=G100, fill=True):
    """GRID3 wards on the grid (cell centres). GRID3 ward edges and the geoBoundaries FCT outline differ by up to
    ~1 km along the border: FCT cells outside every ward take the nearest ward (count returned)."""
    w = gpd.read_file(FCT_WARDS).to_crs(grid.crs).reset_index(drop=True)
    w["ward_id"] = np.arange(1, len(w) + 1)
    w["council"] = w["lga"].map(lambda s: short(s))
    r = rasterize([(g, i) for g, i in zip(w.geometry, w.ward_id)], out_shape=grid.shape, transform=grid.transform,
                  fill=0, dtype="int32")
    n = 0
    if fill:
        r, n = fill_nearest(r, fct_mask(grid))
    w.attrs["filled_cells"] = n
    return r, w


def layers():
    fct = fct_mask(G100)
    cr, ids = council_raster(G100)
    wr, wards = ward_raster()
    fs = {v: np.nan_to_num(read(FL / f"flood_score_v2_{v}_g100.tif"), nan=0.0) for v in VARIANTS}
    hot = {p: read(HV2 / f"heat_hotspot_v2_top{p}.tif") == 1 for p in HEAT_P}
    settled = read(HV2 / "settled_g100.tif") == 1
    pops = {k: np.nan_to_num(read(p), nan=0.0).astype("float64") for k, p in PRODUCTS.items()}
    return dict(fct=fct, cr=cr, ids={i: short(n) for i, n in ids.items()}, wr=wr, wards=wards, fs=fs, hot=hot,
                settled=settled, pops=pops)


def unit_masks(L, wards_too=True):
    fct = L["fct"]
    out = [("FCT", "FCT", "FCT", fct)]
    out += [("council", n, n, (L["cr"] == i) & fct) for i, n in L["ids"].items()]
    if wards_too:
        for _, w in L["wards"].iterrows():
            out.append(("ward", w["ward"], w["council"], (L["wr"] == w["ward_id"]) & fct))
    return out


# ---------------------------------------------------------------- 1. people
def people(L):
    rows = []
    for level, unit, council, m in unit_masks(L):
        for prod, pop in L["pops"].items():
            pm = pop[m]
            tot = float(pm.sum())
            r = {"level": level, "unit": unit, "council": council, "product": prod, "population": round(tot)}
            for v in VARIANTS:
                f = float((pm * L["fs"][v][m]).sum())
                r[f"flood_{v}"] = round(f)
                r[f"flood_share_{v}"] = round(f / tot, 4) if tot else np.nan
            for p in HEAT_P:
                h = float(pm[L["hot"][p][m]].sum())
                r[f"heat_top{p}"] = round(h)
                r[f"heat_share_top{p}"] = round(h / tot, 4) if tot else np.nan
            for v in VARIANTS:
                b = float((pm * L["fs"][v][m] * L["hot"][HEAT_MAIN][m]).sum())
                r[f"both_{v}"] = round(b)
                r[f"both_share_{v}"] = round(b / tot, 4) if tot else np.nan
            rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "exposure_people.csv", index=False)
    # wards cover the FCT? (cells inside the FCT with no ward)
    gap = L["fct"] & (L["wr"] == 0)
    chk = [{"product": k, "fct_total": round(float(p[L["fct"]].sum())),
            "sum_of_councils": round(float(sum(p[m].sum() for lv, _, _, m in unit_masks(L, False) if lv == "council"))),
            "sum_of_wards": round(float(p[L["fct"] & (L["wr"] > 0)].sum())),
            "fct_cells_without_ward": int(gap.sum()),
            "fct_cells_assigned_to_nearest_ward": L["wards"].attrs.get("filled_cells", 0)} for k, p in L["pops"].items()]
    pd.DataFrame(chk).to_csv(PROCESSED / "exposure_people_totals_check.csv", index=False)
    return df


def people_robustness(df):
    """Per council and ward: is the unit's share above or below the FCT share, consistently across all variants and
    both population products (consistent direction)? Material = consistent and every ratio unit share / FCT share
    outside 0.9-1.1."""
    fct = df[df.level == "FCT"].set_index("product")
    rows = []
    for (level, unit, council), g in df[df.level != "FCT"].groupby(["level", "unit", "council"], sort=False):
        g = g.set_index("product")
        if (g.population <= 0).any():
            continue
        r = {"level": level, "unit": unit, "council": council}
        for what, cols in (("flood", [f"flood_share_{v}" for v in VARIANTS]),
                           ("heat", [f"heat_share_top{p}" for p in HEAT_P]),
                           ("both", [f"both_share_{v}" for v in VARIANTS])):
            vals = np.concatenate([g.loc[p, cols].to_numpy(float) for p in g.index])
            refs = np.concatenate([fct.loc[p, cols].to_numpy(float) for p in g.index])
            d = direction(vals, refs)
            r[f"{what}_vs_fct"] = d
            r[f"{what}_consistent"] = d != "mixed"
            ratios = vals / np.where(refs > 0, refs, np.nan)
            r[f"{what}_ratio_min"] = round(float(np.nanmin(ratios)), 3)
            r[f"{what}_ratio_max"] = round(float(np.nanmax(ratios)), 3)
            r[f"{what}_material"] = bool(d != "mixed" and material(ratios))
            r[f"{what}_share_min"] = round(float(vals.min()), 4)
            r[f"{what}_share_max"] = round(float(vals.max()), 4)
        rows.append(r)
    out = pd.DataFrame(rows)
    out.to_csv(PROCESSED / "exposure_people_robustness.csv", index=False)
    return out


# ---------------------------------------------------------------- 2. facilities
def load_facilities():
    fct_poly = gpd.read_file(FCT_BOUNDARY).to_crs(CRS_METRIC).union_all()
    councils = gpd.read_file(FCT_COUNCILS).to_crs(CRS_METRIC)[["shapeName", "geometry"]]
    wards = gpd.read_file(FCT_WARDS).to_crs(CRS_METRIC)[["ward", "geometry"]]
    out, report, removed_all = {}, [], []
    for kind, (path, name_col) in FACILITIES.items():
        raw = gpd.read_file(path)
        if kind == "health":
            raw["_func"] = raw["functional"].map({"Functional": 0}).fillna(1)
            prio = [("flag_count", True), ("_func", True)]
        else:
            prio = None
        keep, removed, rep = clean_points(raw, name_col, fct_poly, priority=prio)
        keep = keep.drop(columns=[c for c in ("_func",) if c in keep])
        report += [{"facility": kind, "input_points": len(raw), **r} for r in rep]
        report.append({"facility": kind, "input_points": len(raw), "reason": "kept", "removed": 0, "kept": len(keep)})
        removed_all.append(removed.assign(facility=kind)[["facility", name_col, "removed_reason", "duplicate_of", "geometry"]]
                           .rename(columns={name_col: "name"}))
        keep = keep.rename(columns={name_col: "fname"})
        keep = gpd.sjoin(keep, councils, how="left", predicate="within").drop(columns="index_right")
        keep = gpd.sjoin(keep, wards, how="left", predicate="within").drop(columns="index_right")
        keep["council"] = keep["shapeName"].fillna("").map(short)
        if kind == "health":
            lv = keep["facility_level"].replace("", np.nan).fillna("Unknown level")
            keep["group"] = "health: " + lv.str.lower().str.replace("unknown level", "level not recorded")
        else:
            cat = keep["category"].where(keep["category"].isin(["Primary", "Secondary"]), "other")
            keep["group"] = "school: " + cat.str.lower()
        keep["kind"] = kind
        out[kind] = keep
    rep = pd.DataFrame(report)
    rep.to_csv(PROCESSED / "exposure_facilities_cleaning.csv", index=False)
    rem = pd.concat(removed_all, ignore_index=True)
    rem = gpd.GeoDataFrame(rem, crs=CRS_METRIC).to_crs(4326)
    rem["lon"], rem["lat"] = rem.geometry.x.round(6), rem.geometry.y.round(6)
    rem.drop(columns="geometry").to_csv(PROCESSED / "exposure_facilities_removed.csv", index=False)
    # attribute check (information only): kept points whose own state/LGA attribute disagrees with the polygon
    s = out["school"]
    attr = {"schools_kept_with_state_attribute_not_FCT": int((s["statename"] != "Fct").sum()),
            "health_kept_with_lga_attribute_not_matching_polygon": int(
                (out["health"]["lga_standard"].map(short) != out["health"]["council"]).sum())}
    return pd.concat([out["school"], out["health"]], ignore_index=True), rep, attr


def tag_facilities(fac, L):
    x, y = fac.geometry.x.to_numpy(), fac.geometry.y.to_numpy()
    for v in VARIANTS:
        sc = sample(L["fs"][v], x, y, G100, fill=0.0)
        fac[f"score_{v}"] = np.round(sc, 3)
        fac[f"flood_{v}"] = sc >= SCORE_MIN
        fac[f"flood_buf100_{v}"] = near_mask(L["fs"][v] >= SCORE_MIN, x, y, G100, BUFFER_M)
    for p in HEAT_P:
        fac[f"heat_top{p}"] = sample(L["hot"][p].astype(float), x, y, G100, fill=0.0) == 1
    fac["settled_cell"] = sample(L["settled"].astype(float), x, y, G100, fill=0.0) == 1
    for v in VARIANTS:
        fac[f"both_{v}"] = fac[f"flood_{v}"] & fac[f"heat_top{HEAT_MAIN}"]
    return fac


def facility_counts(fac):
    rows = []
    groups = [("all schools", fac.kind == "school"), ("all health facilities", fac.kind == "health")] + \
             [(g, fac.group == g) for g in sorted(fac.group.unique())]
    for unit in ["FCT"] + sorted(u for u in fac.council.unique() if u):
        um = np.ones(len(fac), bool) if unit == "FCT" else (fac.council == unit).to_numpy()
        for gname, gm in groups:
            f = fac[um & np.asarray(gm)]
            r = {"unit": unit, "group": gname, "n": len(f), "in_settled_cell": int(f["settled_cell"].sum())}
            for v in VARIANTS:
                r[f"in_flood_{v}"] = int(f[f"flood_{v}"].sum())
                r[f"in_flood_buf100_{v}"] = int(f[f"flood_buf100_{v}"].sum())
            for p in HEAT_P:
                r[f"in_heat_top{p}"] = int(f[f"heat_top{p}"].sum())
            for v in VARIANTS:
                r[f"in_both_{v}"] = int(f[f"both_{v}"].sum())
            rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "exposure_facilities.csv", index=False)
    out = df[df.group.isin(["all schools", "all health facilities"])][["unit", "group", "n", "in_settled_cell"]].copy()
    out["outside_settled_cell"] = out.n - out.in_settled_cell
    out["share_outside_settled"] = (out.outside_settled_cell / out.n.where(out.n > 0)).round(4)
    out.to_csv(PROCESSED / "exposure_facilities_outside_settled.csv", index=False)
    return df


def school_coverage(cnt, ppl):
    """Schools per 10,000 people by council (both population products): a check on GRID3 school coverage gaps."""
    rows = []
    for _, r in cnt[cnt.group.isin(["all schools", "school: primary", "school: secondary"])].iterrows():
        g = ppl[(ppl.unit == r.unit) & (ppl.level != "ward")].set_index("product")
        out = {"unit": r.unit, "group": r.group, "n": int(r.n)}
        for prod in g.index:
            tag = "ghs" if prod.startswith("GHS") else "wp"
            out[f"per_10k_people_{tag}"] = round(r.n / g.loc[prod, "population"] * 1e4, 2)
        rows.append(out)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "exposure_facilities_coverage.csv", index=False)
    return df


def jitter_test(fac, L, dists=(50.0, 100.0), reps=200, seed=42):
    """Move every point `d` m in a random direction; counts in flood zones (central) and share of flags that change."""
    rng = np.random.default_rng(seed)
    x, y = fac.geometry.x.to_numpy(), fac.geometry.y.to_numpy()
    zone = L["fs"]["central"] >= SCORE_MIN
    base = sample(zone.astype(float), x, y, G100, fill=0.0) == 1
    groups = [("FCT", "all schools", fac.kind == "school"), ("FCT", "all health facilities", fac.kind == "health")]
    for u in sorted(c for c in fac.council.unique() if c):
        groups += [(u, "all schools", (fac.council == u) & (fac.kind == "school")),
                   (u, "all health facilities", (fac.council == u) & (fac.kind == "health"))]
    rows = []
    for d in dists:
        counts = {i: [] for i in range(len(groups))}
        flips = {i: [] for i in range(len(groups))}
        for _ in range(reps):
            a = rng.uniform(0, 2 * np.pi, len(x))
            j = sample(zone.astype(float), x + d * np.cos(a), y + d * np.sin(a), G100, fill=0.0) == 1
            for i, (_, _, m) in enumerate(groups):
                m = np.asarray(m)
                counts[i].append(int(j[m].sum()))
                flips[i].append(float((j[m] != base[m]).mean()) if m.any() else np.nan)
        for i, (u, g, m) in enumerate(groups):
            m = np.asarray(m)
            c = np.array(counts[i])
            rows.append({"unit": u, "group": g, "jitter_m": d, "n": int(m.sum()), "in_flood_central_original": int(base[m].sum()),
                         "jittered_mean": round(float(c.mean()), 1), "jittered_p2_5": float(np.percentile(c, 2.5)),
                         "jittered_p97_5": float(np.percentile(c, 97.5)), "share_flags_changed": round(float(np.nanmean(flips[i])), 4)})
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "exposure_facilities_jitter.csv", index=False)
    return df


def facility_list(fac):
    f = fac[fac.flood_central].copy().to_crs(4326)
    f["lon"], f["lat"] = f.geometry.x.round(6), f.geometry.y.round(6)
    f["type"] = np.where(f.kind == "health", f["facility_type"].fillna(""), f["subtype"].fillna(""))
    f["level_or_category"] = np.where(f.kind == "health", f["facility_level"].fillna(""), f["category"].fillna(""))
    f["ownership"] = np.where(f.kind == "health", f["facility_ownership"].fillna(""), f["management"].fillna(""))
    cols = ["kind", "fname", "type", "level_or_category", "ownership", "council", "ward", "lat", "lon",
            "score_low", "score_central", "score_high", "flood_low", "flood_high", f"heat_top{HEAT_MAIN}"]
    out = f[cols].rename(columns={"fname": "name", "flood_low": "also_in_low_variant", "flood_high": "also_in_high_variant",
                                  f"heat_top{HEAT_MAIN}": "in_heat_hotspot_top20"})
    out = out.sort_values(["kind", "council", "name"])
    out.to_csv(PROCESSED / "exposure_facilities_in_flood_central.csv", index=False)
    return out


def baselines(L, units):
    """Share of settled land and of people in flood-zone cells (score >= 0.5) and in heat hotspots, per unit."""
    rows = []
    for unit, m in units:
        s = L["settled"] & m
        r = {"unit": unit, "settled_km2": round(s.sum() * 0.01, 2)}
        for v in VARIANTS:
            z = L["fs"][v] >= SCORE_MIN
            r[f"settled_flood_{v}"] = float((z & s).sum() / max(s.sum(), 1))
            for k, pop in L["pops"].items():
                tag = "ghs" if k.startswith("GHS") else "wp"
                r[f"people_flood_{v}_{tag}"] = float(pop[z & m].sum() / max(pop[m].sum(), 1))
        for p in HEAT_P:
            r[f"settled_heat_top{p}"] = float((L["hot"][p] & s).sum() / max(s.sum(), 1))
        rows.append(r)
    return pd.DataFrame(rows).set_index("unit")


def facility_baseline(cnt, base, alpha=0.05):
    from scipy.stats import binomtest
    rows = []
    main = ["all schools", "all health facilities", "school: primary", "school: secondary", "health: primary",
            "health: secondary", "health: tertiary"]
    for _, r in cnt[cnt.group.isin(main)].iterrows():
        if r.n == 0 or r.unit not in base.index:
            continue
        b = base.loc[r.unit]
        ns = int(r.in_settled_cell)
        out = {"unit": r.unit, "group": r.group, "n": int(r.n), "n_in_settled_cell": ns}
        vals, refs = [], []
        for v in VARIANTS:
            sh = r[f"in_flood_{v}"] / r.n
            out[f"flood_share_{v}"] = round(sh, 4)
            out[f"settled_flood_share_{v}"] = round(b[f"settled_flood_{v}"], 4)
            out[f"ratio_vs_settled_{v}"] = round(sh / b[f"settled_flood_{v}"], 3) if b[f"settled_flood_{v}"] > 0 else np.nan
            for tag in ("ghs", "wp"):
                out[f"people_flood_share_{v}_{tag}"] = round(b[f"people_flood_{v}_{tag}"], 4)
                vals.append(sh)
                refs.append(b[f"people_flood_{v}_{tag}"])
        out["direction_vs_settled"] = direction([out[f"flood_share_{v}"] for v in VARIANTS],
                                                [b[f"settled_flood_{v}"] for v in VARIANTS])
        out["direction_vs_people"] = direction(vals, refs)
        out["flood_consistent"] = (out["direction_vs_settled"] != "mixed") & (out["direction_vs_settled"] == out["direction_vs_people"])
        out["flood_material"] = material([out[f"ratio_vs_settled_{v}"] for v in VARIANTS])
        out["flood_p"] = binomtest(int(r["in_flood_central"]), int(r.n), float(b["settled_flood_central"])).pvalue
        # heat: only facilities in settled cells can be in a hotspot -> denominator = facilities in settled cells
        hv = [r[f"in_heat_top{p}"] / ns if ns else np.nan for p in HEAT_P]
        hb = [b[f"settled_heat_top{p}"] for p in HEAT_P]
        out["heat_share_top20"] = round(hv[1], 4) if ns else np.nan
        out["heat_share_top20_of_all_facilities"] = round(r["in_heat_top20"] / r.n, 4)
        out["settled_heat_share_top20"] = round(hb[1], 4)
        out["ratio_heat_top20_vs_settled"] = round(hv[1] / hb[1], 3) if (ns and hb[1] > 0) else np.nan
        out["direction_heat_vs_settled"] = direction(hv, hb) if ns else "mixed"
        out["heat_consistent"] = out["direction_heat_vs_settled"] != "mixed"
        out["heat_material"] = material([h / x for h, x in zip(hv, hb)]) if ns else False
        out["heat_p"] = binomtest(int(r["in_heat_top20"]), ns, float(hb[1])).pvalue if ns else np.nan
        rows.append(out)
    df = pd.DataFrame(rows)
    # Benjamini-Hochberg across ALL tests (every group, unit and both hazards)
    p_all = np.r_[df.flood_p.to_numpy(), df.heat_p.fillna(1).to_numpy()]
    q_all = bh_qvalues(p_all)
    df["flood_q"], df["heat_q"] = q_all[:len(df)], q_all[len(df):]
    m = len(p_all)
    R = int((q_all < alpha).sum())
    z = fcr_z(R, m, alpha)
    for hz, k_col, n_col, ref_col in (("flood", "in_flood_central", "n", "settled_flood_share_central"),
                                       ("heat", "in_heat_top20", "n_in_settled_cell", "settled_heat_share_top20")):
        lo95, hi95, lo, hi = [], [], [], []
        for _, r in df.iterrows():
            k = cnt[(cnt.unit == r.unit) & (cnt.group == r.group)][k_col].iloc[0]
            a1, b1 = wilson(k, r[n_col])
            a2, b2 = wilson(k, r[n_col], z)
            lo95.append(a1), hi95.append(b1), lo.append(a2), hi.append(b2)
        df[f"{hz}_ci95"] = [f"{a:.3f}-{b:.3f}" for a, b in zip(lo95, hi95)]
        df[f"{hz}_ci_fcr"] = [f"{a:.3f}-{b:.3f}" for a, b in zip(lo, hi)]
        ref = df[ref_col].to_numpy()
        df[f"{hz}_ci_fcr_excludes_baseline"] = (np.array(lo) > ref) | (np.array(hi) < ref)
        nn = df[n_col].to_numpy()
        df[f"{hz}_status"] = [status(c, q, e, n) for c, q, e, n in
                              zip(df[f"{hz}_consistent"], df[f"{hz}_q"], df[f"{hz}_ci_fcr_excludes_baseline"], nn)]
    df.attrs["fcr_level"] = 1 - alpha * max(R, 1) / m
    df["tests_in_family"] = m
    df["fcr_interval_level"] = round(1 - alpha * max(R, 1) / m, 5)
    df.to_csv(PROCESSED / "exposure_facilities_baseline.csv", index=False)
    return df


# ---------------------------------------------------------------- 3. roads
def load_roads():
    r = gpd.read_file(INTERIM / "roads" / "osm_roads_fct.gpkg")
    t = r["tags"].map(ast.literal_eval)
    r["highway"] = t.map(lambda d: d.get("highway"))
    r["name"] = t.map(lambda d: d.get("name") or "")
    r["ref"] = t.map(lambda d: d.get("ref") or "")
    r["bridge"] = t.map(lambda d: d.get("bridge") or "")
    ow = t.map(lambda d: d.get("oneway") or "")
    implied = r["highway"].isin(["motorway", "motorway_link"]) | t.map(lambda d: d.get("junction") == "roundabout")
    r["oneway"] = np.where(ow.isin(["yes", "true", "1"]) | (implied & (ow != "no")), 1, np.where(ow == "-1", -1, 0))
    r["road_class"] = r["highway"].map(ROAD_CLASS)
    return r.to_crs(CRS_METRIC)


def road_pieces(roads, L):
    parent, s, e, x, y = split_lines(roads.geometry.to_numpy())
    row, col, ok = cell_index(x, y, G100)
    p = pd.DataFrame({"parent": parent, "start": s, "end": e, "len_m": e - s})
    p["in_fct"] = False
    p.loc[ok, "in_fct"] = L["fct"][row[ok], col[ok]]
    p["council"] = ""
    cid = np.zeros(len(p), int)
    cid[ok] = L["cr"][row[ok], col[ok]]
    p["council"] = pd.Series(cid).map(L["ids"]).fillna("").to_numpy()
    for v in VARIANTS:
        sc = np.zeros(len(p))
        sc[ok] = L["fs"][v][row[ok], col[ok]]
        p[f"score_{v}"] = sc
    p["road_class"] = roads["road_class"].to_numpy()[parent]
    ow = roads["oneway"].to_numpy()[parent]
    dx, dy = piece_vectors(roads.geometry.to_numpy(), parent, s, e)
    dx, dy = np.where(ow == -1, -dx, dx), np.where(ow == -1, -dy, dy)
    grp = p["road_class"].fillna("").to_numpy()
    p["cl_weight"] = pair_weights(x, y, dx, dy, parent, grp, (ow != 0) & (grp != ""))
    p["cl_m"] = p.len_m * p.cl_weight
    return p


def road_km(p):
    q = p[p.in_fct & p.road_class.notna()]
    rows = []
    for unit, g in [("FCT", q)] + [(c, q[q.council == c]) for c in sorted(q.council.unique()) if c]:
        for cls, h in [("all roads", g)] + [(c, g[g.road_class == c]) for c in ("trunk", "primary", "secondary", "other")]:
            r = {"unit": unit, "road_class": cls, "km_total": round(h.len_m.sum() / 1000, 2),
                 "centreline_km_total": round(h.cl_m.sum() / 1000, 2)}
            for v in VARIANTS:
                r[f"centreline_km_in_flood_{v}"] = round(h.cl_m[h[f"score_{v}"] >= SCORE_MIN].sum() / 1000, 2)
                km = h.len_m[h[f"score_{v}"] >= SCORE_MIN].sum() / 1000
                r[f"km_in_flood_{v}"] = round(km, 2)
                r[f"share_in_flood_{v}"] = round(km / max(h.len_m.sum() / 1000, 1e-9), 4)
                r[f"km_weighted_{v}"] = round(float((h.len_m * h[f"score_{v}"]).sum() / 1000), 2)
            rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(PROCESSED / "exposure_roads_km.csv", index=False)
    return df


SECTION_GAP_M = 150.0
SECTIONS_GEOJSON = INTERIM / "roads" / "major_road_sections_flood.geojson"


def merge_sections(gdf, gap=SECTION_GAP_M):
    """Section id per stretch: stretches of the same class and same name (or ref when unnamed) whose geometries lie
    within `gap` m of each other are one section; stretches with neither name nor ref stay separate."""
    key = np.where(gdf["name"].fillna("") != "", "n:" + gdf["name"].fillna(""),
                   np.where(gdf["ref"].fillna("") != "", "r:" + gdf["ref"].fillna(""), ""))
    sec = np.full(len(gdf), -1)
    nxt = 0
    geoms = gdf.geometry.to_numpy()
    cls = gdf["road_class"].to_numpy()
    for k in pd.unique(key):
        for c in pd.unique(cls):
            idx = np.flatnonzero((key == k) & (cls == c))
            if not len(idx):
                continue
            if k == "":
                sec[idx] = np.arange(nxt, nxt + len(idx))
                nxt += len(idx)
                continue
            g = geoms[idx]
            tree = shapely.STRtree(g)
            pairs = tree.query(g, predicate="dwithin", distance=gap)
            from scipy.sparse import coo_matrix
            adj = coo_matrix((np.ones(pairs.shape[1]), (pairs[0], pairs[1])), shape=(len(idx), len(idx)))
            n, lab = connected_components(adj, directed=False)
            sec[idx] = nxt + lab
            nxt += n
    return sec


def road_sections(gdf):
    gdf = gdf.copy()
    gdf["section_id"] = merge_sections(gdf)
    gdf["section_id"] = pd.factorize(gdf["section_id"])[0] + 1
    rows = []
    for sid, g in gdf.groupby("section_id", sort=True):
        rows.append({"section_id": sid, "name": g["name"].iloc[0], "ref": g["ref"].iloc[0], "road_class": g.road_class.iloc[0],
                     "councils": "; ".join(sorted(set(g.council))), "stretches": len(g),
                     "centreline_km": round(g.centreline_m.sum() / 1000, 3), "carriageway_km": round(g.length_m.sum() / 1000, 3),
                     "dual_carriageway": bool(g.dual_carriageway.mean() >= 0.5), "on_bridge": bool((g.bridge != "").any()),
                     "also_in_low_variant": bool(g.in_low_variant.any()),
                     "geometry": shapely.union_all(g.geometry.to_numpy())})
    sec = gpd.GeoDataFrame(rows, crs=gdf.crs)
    sec.drop(columns="geometry").to_csv(PROCESSED / "exposure_major_road_sections.csv", index=False)
    SECTIONS_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    sec.assign(source="(c) OpenStreetMap contributors, ODbL 1.0; selection by flood score v2 (FABDEM, CC BY-NC-SA 4.0). LOCAL ONLY") \
        .to_crs(4326).to_file(SECTIONS_GEOJSON, driver="GeoJSON", COORDINATE_PRECISION=6)
    return sec


def cutoff_stretches(roads, p):
    """Trunk/primary stretches (runs of consecutive pieces of one OSM way) in flood-zone cells, central variant."""
    q = p[p.road_class.isin(CUTOFF_CLASSES) & p.in_fct]
    feats = []
    for parent, g in q.groupby("parent", sort=True):
        g = g.sort_values("start")
        flag = (g.score_central >= SCORE_MIN).to_numpy()
        for a, b in runs(flag):
            seg = g.iloc[a:b]
            geom = shapely.ops.substring(roads.geometry.iloc[parent], seg.start.iloc[0], seg.end.iloc[-1])
            rd = roads.iloc[parent]
            feats.append({"osm_id": int(rd.osm_id), "highway": rd.highway, "road_class": rd.road_class, "name": rd["name"],
                          "ref": rd["ref"], "bridge": rd["bridge"], "council": seg.council.mode().iloc[0],
                          "length_m": round(float(seg.len_m.sum()), 1),
                          "centreline_m": round(float(seg.cl_m.sum()), 1),
                          "dual_carriageway": bool((seg.cl_weight < 1).mean() >= 0.5),
                          "max_score_central": round(float(seg.score_central.max()), 3),
                          "in_low_variant": bool((seg.score_low >= SCORE_MIN).any()),
                          "geometry": geom})
    gdf = gpd.GeoDataFrame(feats, crs=CRS_METRIC)
    gdf.insert(0, "stretch_id", np.arange(1, len(gdf) + 1))
    summ = gdf.groupby(["council", "road_class"]).agg(stretches=("stretch_id", "size"),
                                                      centreline_km=("centreline_m", lambda s: round(s.sum() / 1000, 2)),
                                                      carriageway_km=("length_m", lambda s: round(s.sum() / 1000, 2)),
                                                      stretches_also_in_low=("in_low_variant", "sum")).reset_index()
    summ.to_csv(PROCESSED / "exposure_major_roads_flood_summary.csv", index=False)
    return gdf


def road_exclusions(roads):
    ex = roads[roads.road_class.isna()].copy()
    ex["len_km"] = ex.length / 1000
    t = ex.groupby("highway").agg(ways=("osm_id", "size"), km=("len_km", "sum")).round(2).reset_index()
    t.to_csv(PROCESSED / "exposure_roads_excluded_classes.csv", index=False)
    return t


# ---------------------------------------------------------------- run
def main():
    L = layers()
    ppl = people(L)
    rob = people_robustness(ppl)
    print("people rows", len(ppl), "consistent council flood:", int(rob[rob.level == "council"].flood_consistent.sum()))
    fac, rep, attr = load_facilities()
    pd.Series(attr).to_csv(PROCESSED / "exposure_facilities_attribute_check.csv", header=["count"])
    fac = tag_facilities(fac, L)
    cnt = facility_counts(fac)
    facility_list(fac)
    units = [(u, m) for _, u, _, m in unit_masks(L, wards_too=False)]
    base = baselines(L, units)
    base.round(4).to_csv(PROCESSED / "exposure_baselines.csv")
    facility_baseline(cnt, base)
    print(rep.to_string())
    roads = load_roads()
    road_exclusions(roads)
    p = road_pieces(roads, L)
    road_km(p)
    st = cutoff_stretches(roads, p)
    sec = road_sections(st)
    print("stretches", len(st), "sections", len(sec))
    school_coverage(cnt, ppl)
    print(jitter_test(fac, L).to_string())


if __name__ == "__main__":
    main()

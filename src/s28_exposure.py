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
   zones = pieces in cells with score >= 0.5. Trunk/primary stretches in flood zones (central) are saved as GeoJSON.
   Carriageway km counts each OSM way; centreline km counts a dual carriageway once (a one-way piece with an
   opposite-direction piece of another way of the same class within 60 m weighs 0.5).
4. Baseline for services: share of facilities in flood zones vs share of SETTLED land in flood zones (and, as a check,
   the share of people living in flood-zone cells, both products). Ratio > 1 = services over-exposed.
5. Robust = the direction (above / below the reference) is the same for every flood variant and both population
   products (and, for heat, every hotspot threshold).
Outputs: data/processed/exposure_*.csv, data/processed/exposure_major_roads_flood.geojson.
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
    both population products?"""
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
            r[f"{what}_robust"] = d != "mixed"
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


def facility_baseline(cnt, base):
    rows = []
    main = ["all schools", "all health facilities", "school: primary", "school: secondary", "health: primary",
            "health: secondary", "health: tertiary"]
    for _, r in cnt[cnt.group.isin(main)].iterrows():
        if r.n == 0 or r.unit not in base.index:
            continue
        b = base.loc[r.unit]
        out = {"unit": r.unit, "group": r.group, "n": r.n}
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
        lo, hi = wilson(r["in_flood_central"], r.n)
        out["flood_share_central_ci95"] = f"{lo:.3f}-{hi:.3f}"
        out["direction_vs_settled"] = direction([out[f"flood_share_{v}"] for v in VARIANTS],
                                                [b[f"settled_flood_{v}"] for v in VARIANTS])
        out["direction_vs_people"] = direction(vals, refs)
        out["flood_robust"] = (out["direction_vs_settled"] != "mixed") & (out["direction_vs_settled"] == out["direction_vs_people"])
        out["ci_excludes_settled_central"] = bool(b["settled_flood_central"] < lo or b["settled_flood_central"] > hi)
        hv = [r[f"in_heat_top{p}"] / r.n for p in HEAT_P]
        hb = [b[f"settled_heat_top{p}"] for p in HEAT_P]
        out["heat_share_top20"] = round(hv[1], 4)
        out["settled_heat_share_top20"] = round(hb[1], 4)
        out["ratio_heat_top20_vs_settled"] = round(hv[1] / hb[1], 3) if hb[1] > 0 else np.nan
        out["direction_heat_vs_settled"] = direction(hv, hb)
        out["heat_robust"] = out["direction_heat_vs_settled"] != "mixed"
        rows.append(out)
    df = pd.DataFrame(rows)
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
                          "source": "(c) OpenStreetMap contributors, ODbL 1.0; flood score v2 (this project)",
                          "geometry": geom})
    gdf = gpd.GeoDataFrame(feats, crs=CRS_METRIC)
    gdf.insert(0, "stretch_id", np.arange(1, len(gdf) + 1))
    gdf.to_crs(4326).to_file(PROCESSED / "exposure_major_roads_flood.geojson", driver="GeoJSON", COORDINATE_PRECISION=6)
    summ = gdf.groupby(["council", "road_class"]).agg(stretches=("stretch_id", "size"), km=("length_m", lambda s: round(s.sum() / 1000, 2)),
                                                      centreline_km=("centreline_m", lambda s: round(s.sum() / 1000, 2)),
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
    print("people rows", len(ppl), "robust council flood:", int(rob[rob.level == "council"].flood_robust.sum()))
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
    print("cut-off stretches", len(st))


if __name__ == "__main__":
    main()

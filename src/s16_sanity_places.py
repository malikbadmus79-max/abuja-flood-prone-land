"""Phase 1A (6): sanity check (NOT validation) of the central flood zone against places known for flooding.

Geocoding: Nominatim's robots.txt disallows /search for automated clients, so places are located from OSM data
instead: named `place=*` points and named `landuse=residential` / `place=*` polygons inside FCT + 5 km, extracted with
the HOT OSM Raw Data API. Matching order: exact OSM name -> OSM name + suffix (e.g. "X Estate") -> GRID3 ward name
(ward centroid, coarse) -> rapidfuzz fuzzy match (score >= 90, flagged). Polygon matches use the
representative point. Coordinates are approximate (neighbourhood/estate level), so we also report the share of the
central zone within 250 m and 500 m and the distance to the nearest central-zone cell.
Outputs: data/processed/sanity_check_places.csv
"""
import ast
import json
import time
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
from rapidfuzz import fuzz, process
from scipy import ndimage

from src.clip import study_area
from src.config import FCT_WARDS, INTERIM, PROCESSED, RAW, USER_AGENT
from src.fetch import download
from src.grid import G30, read
from src.s11_flood_hand import CHOSEN_KM2

API = "https://api-prod.raw-data.hotosm.org/v1"
# query name -> (OSM name to look for, why it is on the list)
PLACES = [
    ("Trademore Estate (Lugbe)", "Trademore", "listed by the user; press reports of floods in June 2023 and June 2024 (Sahara Reporters, ICIR, Leadership)"),
    ("Lugbe", "Lugbe", "district containing Trademore (press reports)"),
    ("Lokogoma", "Lokogoma", "listed by the user as a known flood place"),
    ("Galadimawa", "Galadimawa", "listed by the user as a known flood place"),
    ("Yangoji (Kwali)", "Yangoji", "listed by the user (Kwali/Yangoji)"),
    ("Kwali town", "Kwali", "listed by the user (Kwali/Yangoji)"),
    ("Jabi (underbridge)", "Jabi", "listed by the user (Jabi underbridge)"),
]

LOCATION_NOTES = {
    "Trademore": "Manual point (Phase 1b). The OSM 'Trademore Estate' polygon (way 1382348626, 8.97572 N 7.48891 E, near "
                 "Lokogoma) contradicts press reports that place the estate on Airport Road, Lugbe; replaced by a GPS pin from a "
                 "property listing inside the estate. Approximate, non-official.",
    "Lugbe": "No OSM node for Lugbe district itself; fuzzy match to a named estate inside Lugbe (approximate).",
    "Lokogoma": "No OSM node for Lokogoma itself; fuzzy match to an estate in Lokogoma (approximate).",
    "Yangoji": "Ward centroid only (ward ~100+ km2); sits on high ground (large HAND), not at the flooded settlement.",
    "Jabi": "District node; the underbridge itself is not a named OSM place.",
}

# Manual coordinates where OSM is wrong or missing: query -> (lat, lon, matched name, source)
MANUAL = {
    "Trademore": (8.9546788, 7.3719147, "Trademore Estate, Lugbe (property listing GPS pin)",
                  "naijahouses.com listing 'Newly built 3 bedroom bungalow for sale at Trademore, Lugbe, Abuja' "
                  "(https://www.naijahouses.com/property-details/trademore-estate-lugbe-abuja-abuja-fct), accessed 13 Dec 2026; "
                  "location consistent with press reports (Airport Road, Lugbe): Sahara Reporters 24 Jun 2024, ICIR, Leadership"),
}


def fetch_osm_places():
    area = study_area(4326)
    geom = area.geometry.iloc[0].simplify(0.001)
    body = {"fileName": "osm_places_fct", "outputType": "geojson", "geometryType": ["point", "polygon"],
            "geometry": json.loads(gpd.GeoSeries([geom]).to_json())["features"][0]["geometry"],
            "filters": {"tags": {"point": {"join_or": {"place": []}},
                                 "polygon": {"join_or": {"place": [], "landuse": ["residential"]}}}},
            "bindZip": True}
    h = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    task = requests.post(f"{API}/snapshot/", json=body, headers=h, timeout=120).json()
    url = f"{API}/tasks/status/{task.get('task_id') or task.get('taskId')}/"
    for _ in range(90):
        s = requests.get(url, headers=h, timeout=60).json()
        if s.get("status") in ("SUCCESS", "FAILURE"):
            break
        time.sleep(10)
    res = s["result"]
    z = download(res.get("download_url"), RAW / "places" / "osm_places_fct.zip",
                 "OSM places via HOT Raw Data API (place=* points/polygons, landuse=residential polygons)", overwrite=True)
    with zipfile.ZipFile(z) as zf:
        names = [n for n in zf.namelist() if n.endswith(".geojson") and "clipping" not in n]
    gdf = pd.concat([gpd.read_file(f"/vsizip/{z.as_posix()}/{n}") for n in names], ignore_index=True)
    gdf = gpd.GeoDataFrame(gdf, crs="EPSG:4326")
    gdf["name"] = gdf["tags"].map(lambda t: (ast.literal_eval(t) if isinstance(t, str) else t or {}).get("name"))
    gdf = gdf[gdf["name"].notna()].copy()
    out = INTERIM / "places" / "osm_named_places_fct.gpkg"
    out.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_file(out, driver="GPKG")
    return gdf


def locate_places():
    """One approximate point per sanity place (EPSG:32632), with method and source."""
    p = INTERIM / "places" / "osm_named_places_fct.gpkg"
    gdf = gpd.read_file(p) if p.exists() else fetch_osm_places()
    gm = gdf.to_crs(G30.crs)
    wards = gpd.read_file(FCT_WARDS).to_crs(G30.crs)
    rows = []
    for label, q, why in PLACES:
        low = gm["name"].str.strip().str.lower()
        exact = gm[low == q.lower()]
        prefix = gm[low.str.startswith(q.lower() + " ")]
        ward = wards[wards["ward"].str.strip().str.lower() == q.lower()]
        src = "OpenStreetMap via HOT Raw Data API, 13 Dec 2026"
        if q in MANUAL:
            lat, lon, name, src = MANUAL[q]
            geom = gpd.GeoSeries.from_xy([lon], [lat], crs=4326).to_crs(G30.crs).iloc[0]
            method, osm_type, osm_id = "manual (sourced pin)", None, None
        elif len(exact):
            # prefer polygons (estate/district outlines), then place points
            r = exact.sort_values("osm_type", key=lambda t: t != "ways_poly").iloc[0]
            method, geom, name, osm_type, osm_id = "OSM exact name", r.geometry, r["name"], r.get("osm_type"), r.get("osm_id")
        elif len(prefix):
            r = prefix.sort_values("osm_type", key=lambda t: t != "ways_poly").iloc[0]
            method, geom, name, osm_type, osm_id = "OSM name + suffix", r.geometry, r["name"], r.get("osm_type"), r.get("osm_id")
        elif len(ward):
            r = ward.iloc[0]
            method, geom, name, osm_type, osm_id = "GRID3 ward centroid (coarse)", r.geometry, r["ward"], "grid3_ward", None
            src = "GRID3 NGA Operational Wards v4.0 (ward centroid)"
        else:
            m = process.extractOne(q, gdf["name"].tolist(), scorer=fuzz.WRatio, score_cutoff=90)
            if m is None:
                continue
            r = gm.iloc[m[2]]
            method, geom, name, osm_type, osm_id = f"OSM fuzzy ({m[1]:.0f})", r.geometry, r["name"], r.get("osm_type"), r.get("osm_id")
        pt = geom.representative_point()
        ll = gpd.GeoSeries([pt], crs=G30.crs).to_crs(4326).iloc[0]
        rows.append({"place": label, "query": q, "method": method, "matched_name": name, "osm_type": osm_type,
                     "osm_id": osm_id, "lat": round(ll.y, 5), "lon": round(ll.x, 5), "x": pt.x, "y": pt.y,
                     "why_listed": why, "location_note": LOCATION_NOTES.get(q, ""), "coord_source": src})
    return pd.DataFrame(rows)


def evaluate(pts, zone, hand=None, prefix="central"):
    """Zone membership at each point, zone share within 250/500 m, distance to the zone, HAND at the point."""
    inz = zone == 1
    dist = ndimage.distance_transform_edt(~inz) * G30.res
    yy, xx = np.mgrid[-17:18, -17:18]
    k250 = (xx ** 2 + yy ** 2) * G30.res ** 2 <= 250 ** 2
    k500 = (xx ** 2 + yy ** 2) * G30.res ** 2 <= 500 ** 2
    out = []
    for _, p in pts.iterrows():
        c, r = ~G30.transform * (p.x, p.y)
        r, c = int(r), int(c)
        w = inz[r - 17:r + 18, c - 17:c + 18]
        d = {f"in_{prefix}_zone_at_point": bool(inz[r, c]),
             f"{prefix}_share_250m": round(float(w[k250].mean()), 3),
             f"{prefix}_share_500m": round(float(w[k500].mean()), 3),
             f"dist_to_{prefix}_zone_m": round(float(dist[r, c]), 0)}
        if hand is not None:
            d[f"hand_m_at_point{'' if prefix == 'central' else '_' + prefix}"] = round(float(hand[r, c]), 2)
        out.append(d)
    return pd.DataFrame(out, index=pts.index)


def main():
    pts = locate_places()
    zone = read(INTERIM / "flood" / "flood_zone_central_g30.tif")
    hand = read(INTERIM / "flood" / f"hand_{CHOSEN_KM2}km2.tif")
    ev = evaluate(pts, zone, hand)
    df = pd.concat([pts.drop(columns=["x", "y"]), ev], axis=1)
    cols = ["place", "query", "method", "matched_name", "osm_type", "osm_id", "lat", "lon"] + list(ev.columns) + \
           ["why_listed", "location_note", "coord_source"]
    df = df[cols]
    df.to_csv(PROCESSED / "sanity_check_places.csv", index=False)
    print(df.drop(columns=["why_listed", "coord_source", "location_note"]).to_string(index=False))


if __name__ == "__main__":
    main()

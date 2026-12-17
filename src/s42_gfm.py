"""Phase 5 step 2a: observed flood extents from Copernicus EMS Global Flood Monitoring (GFM), Sentinel-1, for the FCT.

Follows the pre-registered plan in docs/archive/05_satellite_check.md (committed alone before this script first ran).
- Catalogue: public STAC https://stac.eodc.eu/api/v1, collection GFM (no login). Equi7 tile E039N060T3 (AF020M, 20 m)
  covers the FCT + 5 km.
- Items: every acquisition 1 June - 31 October of 2020, 2022, 2024, 2025, 2026, plus day 0 to +3 of every kept logged
  event with a full date from 2015 onward.
- Per item, only the FCT + 5 km window of `ensemble_flood_extent` and `exclusion_mask` is read (HTTP range reads of the
  cloud-optimised GeoTIFFs) and resampled to G30 by nearest neighbour.
  observed = flood value in {0, 1} and exclusion mask != 1; flooded = observed and flood value == 1.
- Items without an exclusion mask (4 of ~560) are skipped: "observed" cannot be defined for them (a deviation, listed
  in the results).
- Items of one day are combined (observed / flooded in any item). Per day the two masks are cached as packed bits in
  data/interim/gfm/ (git-ignored); per season, counts of observed and flooded days are written as G30 rasters.
Reads that fail (the local DNS resolver sometimes drops data.eodc.eu) are retried; a day whose items cannot be read
is recorded with items_read = 0 and left out.
Attribution: Contains modified Copernicus Emergency Management Service information 2026.
Outputs: data/processed/satellite/gfm_items.csv, gfm_days.csv; data/interim/gfm/*.npz and *_days.tif.
"""
import datetime as dt
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT

from src.config import INTERIM, PROCESSED, USER_AGENT
from src.grid import G30, write

STAC = "https://stac.eodc.eu/api/v1"
COLLECTION = "GFM"
TILE = "E039N060T3"
HOST = "data.eodc.eu"
SEASONS = (2020, 2022, 2024, 2025, 2026)
SEASON_MD = ((6, 1), (10, 31))
EVENT_DAYS = 3
EVENT_FROM = 2015
OUT = PROCESSED / "satellite"
CACHE = INTERIM / "gfm"
ASSETS = ("ensemble_flood_extent", "exclusion_mask")
ATTRIBUTION = "Contains modified Copernicus Emergency Management Service information 2026"
WORKERS = 4


# ---------------------------------------------------------------- helpers (tested)
def season_window(year):
    (m0, d0), (m1, d1) = SEASON_MD
    return dt.date(year, m0, d0), dt.date(year, m1, d1)


def event_windows(events, days=EVENT_DAYS, start_year=EVENT_FROM):
    """(event_id, first day, last day) for kept events with a full ISO date from `start_year` on."""
    out = []
    for eid, d in events[["event_id", "event_date"]].drop_duplicates().itertuples(index=False):
        d = str(d)
        if len(d) == 10 and int(d[:4]) >= start_year:
            day = dt.date.fromisoformat(d)
            out.append((eid, day, day + dt.timedelta(days=days)))
    return out


def classify(flood, excl):
    """GFM values -> (observed, flooded). flood: 0 dry, 1 flood, 255 no data; excl: 1 = detection not possible."""
    flood, excl = np.asarray(flood), np.asarray(excl)
    observed = ((flood == 0) | (flood == 1)) & (excl != 1)
    return observed, observed & (flood == 1)


def combine_day(masks):
    """Union of (observed, flooded) pairs from the items of one day."""
    obs = np.zeros_like(masks[0][0], bool)
    fl = np.zeros_like(masks[0][1], bool)
    for o, f in masks:
        obs |= o
        fl |= f
    return obs, fl & obs


def item_date(item_id):
    """Acquisition date from a GFM item id (…_YYYYMMDDTHHMMSS_…)."""
    tok = next(t for t in item_id.split("_") if len(t) == 15 and t[8] == "T")
    return dt.date(int(tok[:4]), int(tok[4:6]), int(tok[6:8]))


def pack(mask):
    return np.packbits(mask.ravel())


def unpack(bits, shape):
    return np.unpackbits(bits, count=shape[0] * shape[1]).reshape(shape).astype(bool)


# ---------------------------------------------------------------- access
def gdal_env():
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
               GDAL_HTTP_USERAGENT=USER_AGENT, GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="5",
               GDAL_HTTP_TIMEOUT="120", VSI_CACHE="TRUE")
    return env


def search(start, end):
    """All GFM items of the FCT tile between two dates (inclusive)."""
    import geopandas as gpd
    from src.config import FCT_BUFFER
    bbox = [float(v) for v in gpd.read_file(FCT_BUFFER).to_crs(4326).total_bounds]
    body = {"collections": [COLLECTION], "bbox": bbox, "limit": 500,
            "datetime": f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z"}
    h = {"User-Agent": USER_AGENT}
    feats, url, method, payload = [], f"{STAC}/search", "POST", body
    while url:
        for attempt in range(5):
            try:
                r = (requests.post(url, json=payload, headers=h, timeout=180) if method == "POST"
                     else requests.get(url, headers=h, timeout=180))
                r.raise_for_status()
                break
            except requests.RequestException as e:
                print("search retry", attempt, type(e).__name__, flush=True)
                time.sleep(10 * (attempt + 1))
        else:
            raise RuntimeError("GFM search failed")
        j = r.json()
        feats += j["features"]
        nxt = [l for l in j.get("links", []) if l.get("rel") == "next"]
        if nxt:
            url, method, payload = nxt[0]["href"], nxt[0].get("method", "GET"), nxt[0].get("body", body)
        else:
            url = None
    return [f for f in feats if f["id"].endswith(TILE)]


def inventory():
    from src.s32_flood_events import kept_events
    wins = [(f"season {y}", *season_window(y)) for y in SEASONS]
    wins += [(f"event {e}", a, b) for e, a, b in event_windows(kept_events())]
    rows = []
    for tag, a, b in wins:
        for f in search(a, b):
            rows.append({"window": tag, "item_id": f["id"], "date": item_date(f["id"]).isoformat(),
                         "datetime": f["properties"]["datetime"],
                         "flood_href": f["assets"].get("ensemble_flood_extent", {}).get("href", ""),
                         "exclusion_href": f["assets"].get("exclusion_mask", {}).get("href", "")})
    df = pd.DataFrame(rows).sort_values(["date", "item_id", "window"]).reset_index(drop=True)
    df["usable"] = (df.flood_href != "") & (df.exclusion_href != "")  # no exclusion mask -> 'observed' undefined: skipped
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "gfm_items.csv", index=False)
    return df


def read_window(href):
    with rasterio.open("/vsicurl/" + href) as s:
        with WarpedVRT(s, crs=G30.crs, transform=G30.transform, width=G30.width, height=G30.height,
                       resampling=Resampling.nearest, src_nodata=s.nodata, nodata=255) as v:
            return v.read(1)


def item_masks(row):
    for attempt in range(4):
        try:
            return classify(read_window(row.flood_href), read_window(row.exclusion_href))
        except Exception as e:  # network errors surface as RasterioIOError / CPLE_* exceptions
            print("read retry", attempt, row.item_id, type(e).__name__, str(e)[:120], flush=True)
            time.sleep(15 * (attempt + 1))
    return None


def day_file(date):
    return CACHE / f"gfm_{date}.npz"


def build_days(items):
    """Cache combined observed / flooded masks per acquisition day; returns the per-day summary."""
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = []
    with rasterio.Env(**gdal_env()):
        for date, g in items[items.usable].drop_duplicates("item_id").groupby("date", sort=True):
            f = day_file(date)
            if not f.exists():
                with ThreadPoolExecutor(WORKERS) as ex:
                    masks = list(ex.map(item_masks, [r for r in g.itertuples()]))
                ok = [m for m in masks if m is not None]
                if not ok:
                    rows.append({"date": date, "items": len(g), "items_read": 0})
                    continue
                obs, fl = combine_day(ok)
                np.savez_compressed(f, observed=pack(obs), flooded=pack(fl), items=len(g), items_read=len(ok))
                print(date, len(g), "items", f"obs {obs.sum() * 9e-4:.0f} km2 flooded {fl.sum() * 9e-4:.2f} km2", flush=True)
            z = np.load(f)
            obs, fl = unpack(z["observed"], G30.shape), unpack(z["flooded"], G30.shape)
            rows.append({"date": date, "items": int(z["items"]), "items_read": int(z["items_read"]),
                         "observed_km2": round(obs.sum() * 9e-4, 1), "flooded_km2": round(fl.sum() * 9e-4, 3)})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "gfm_days.csv", index=False)
    return df


def load_day(date):
    z = np.load(day_file(date))
    return unpack(z["observed"], G30.shape), unpack(z["flooded"], G30.shape)


def window_counts(dates):
    """Counts of observed days and flooded days per G30 cell over a set of acquisition days."""
    obs_n = np.zeros(G30.shape, "uint8")
    fl_n = np.zeros(G30.shape, "uint8")
    for d in dates:
        if day_file(d).exists():
            o, f = load_day(d)
            obs_n += o
            fl_n += f
    return obs_n, fl_n


def season_rasters(items):
    for y in SEASONS:
        dates = sorted(items[items.window == f"season {y}"].date.unique())
        o, f = window_counts(dates)
        tags = {"source": f"Copernicus EMS GFM ensemble flood extent, {len(dates)} acquisition days, 1 Jun-31 Oct {y}",
                "attribution": ATTRIBUTION}
        write(CACHE / f"gfm_{y}_observed_days.tif", o, G30, nodata=None, tags=tags)
        write(CACHE / f"gfm_{y}_flooded_days.tif", f, G30, nodata=None, tags=tags)


def main():
    items = inventory()
    print(items.groupby("window").agg(items=("item_id", "size"), days=("date", "nunique")).to_string())
    days = build_days(items)
    print(days.describe().to_string())
    season_rasters(items)
    log_gfm(items)
    write_notice()


def write_notice():
    """The GFM notice for every CSV in data/processed/satellite/ (CSV files cannot carry it themselves)."""
    OUT.mkdir(parents=True, exist_ok=True)
    files = "\n".join(f"- `{p.name}`" for p in sorted(OUT.glob("*.csv")))
    (OUT / "NOTICE.md").write_text(
        f"# Notice\n\n**{ATTRIBUTION}.**\n\nApplies to every file in this folder, all derived from Copernicus EMS "
        f"Global Flood Monitoring (GFM):\n{files}\n\nGFM terms of service: "
        f"https://global-flood.emergency.copernicus.eu/terms-of-service/ (read 17 Dec 2026). Files that combine GFM "
        f"with the flood screening layer also carry FABDEM's CC BY-NC-SA 4.0. CEMS data are for information only and "
        f"are not an early warning; see `docs/sources.md`, section 16d-1.\n", encoding="utf-8")


def log_gfm(items):
    """Window reads: logged with the item list (the per-day masks are local and git-ignored)."""
    from src.fetch import log_download
    n = int(items[items.usable].item_id.nunique())
    log_download("Copernicus EMS GFM ensemble flood extent + exclusion mask (window reads, FCT + 5 km)",
                 OUT / "gfm_items.csv", f"{STAC}/collections/{COLLECTION} ({n} items, tile {TILE})")


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    main()

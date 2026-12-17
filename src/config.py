"""Shared paths and study-area constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
FIG_QL = ROOT / "figures" / "quicklook"
DOCS = ROOT / "docs"
ARCHIVE = DOCS / "archive"  # phase docs (Phase 6a: moved here; docs/methods_annex.md is the readable summary)
DOWNLOAD_LOG = DOCS / "download_log.csv"

# Study area: FCT boundary buffered by 5 km (buffer computed in a metric CRS).
BUFFER_M = 5000
# UTM zone 32N covers Abuja (~7.0-7.6 E); used for all metric work.
CRS_METRIC = "EPSG:32632"
CRS_WGS84 = "EPSG:4326"

FCT_BOUNDARY = PROCESSED / "boundaries" / "fct_adm1.geojson"
FCT_COUNCILS = PROCESSED / "boundaries" / "fct_area_councils.geojson"
FCT_WARDS = PROCESSED / "boundaries" / "fct_wards.geojson"
FCT_BUFFER = PROCESSED / "boundaries" / "fct_buffer5km.geojson"

USER_AGENT = "abuja-flood-prone-land-research/0.1 (non-commercial research script)"

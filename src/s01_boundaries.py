"""Step 2a: FCT, area-council and ward boundaries.

Sources: geoBoundaries gbOpen NGA ADM1/ADM2 (sourced from GRID3, CC BY 4.0);
GRID3 NGA Operational Wards v4.0 (CC BY-SA 4.0) for wards, queried for the FCT only
(statecode='FC') from GRID3's public ArcGIS feature service (same release as the HDX GeoPackage).
"""

import geopandas as gpd
import requests

from src.config import (BUFFER_M, CRS_METRIC, CRS_WGS84, FCT_BOUNDARY, FCT_BUFFER,
                        FCT_COUNCILS, FCT_WARDS, RAW)
from src.fetch import download

GB_API = "https://www.geoboundaries.org/api/current/gbOpen/NGA/{lvl}/"
WARDS_FS = ("https://services3.arcgis.com/BU6Aadhn6tbBEdyk/arcgis/rest/services/"
            "GRID3_NGA_operational_wards_v4_0/FeatureServer/0/query"
            "?where=statecode%3D%27FC%27&outFields=*&outSR=4326&f=geojson")
COUNCILS = ["Abaji", "Bwari", "Gwagwalada", "Kuje", "Kwali", "Municipal Area Council"]


def get_geoboundaries(lvl: str):
    meta = requests.get(GB_API.format(lvl=lvl), timeout=60).json()
    out = RAW / "boundaries" / f"geoBoundaries-NGA-{lvl}.geojson"
    download(meta["gjDownloadURL"], out, f"geoBoundaries NGA {lvl} ({meta['boundaryID']})")
    return gpd.read_file(out), meta


def main():
    adm1, m1 = get_geoboundaries("ADM1")
    print(m1["boundaryID"], m1["boundarySource"], m1["boundaryYear"])
    fct = adm1[adm1["shapeName"].str.contains("Federal Capital|FCT|Abuja", case=False, regex=True)]
    assert len(fct) == 1, adm1["shapeName"].tolist()
    fct = fct.to_crs(CRS_WGS84)
    FCT_BOUNDARY.parent.mkdir(parents=True, exist_ok=True)
    fct.to_file(FCT_BOUNDARY, driver="GeoJSON")

    buf = fct.to_crs(CRS_METRIC).buffer(BUFFER_M).to_crs(CRS_WGS84)
    gpd.GeoDataFrame({"name": ["FCT + 5 km"]}, geometry=buf.values, crs=CRS_WGS84).to_file(FCT_BUFFER, driver="GeoJSON")

    adm2, m2 = get_geoboundaries("ADM2")
    fct_m = fct.to_crs(CRS_METRIC).geometry.iloc[0]
    adm2_m = adm2.to_crs(CRS_METRIC)
    # area councils = ADM2 units whose interior point falls in the FCT
    inside = adm2_m.representative_point().within(fct_m)
    councils = adm2[inside.values].copy()
    print("Area councils found:", sorted(councils["shapeName"]))
    assert len(councils) == 6, councils["shapeName"].tolist()
    councils.to_crs(CRS_WGS84).to_file(FCT_COUNCILS, driver="GeoJSON")

    # Wards: GRID3 operational wards v4.0, FCT only, from the ArcGIS feature service.
    wf = download(WARDS_FS, RAW / "boundaries" / "grid3_nga_operational_wards_v4_0_FC.geojson",
                  "GRID3 NGA Operational Wards v4.0 (FCT, feature service query)", timeout=300)
    wards = gpd.read_file(wf).to_crs(CRS_WGS84)
    print("wards:", len(wards), "by LGA:", wards.groupby("lga").size().to_dict())
    wards.to_file(FCT_WARDS, driver="GeoJSON")


if __name__ == "__main__":
    main()

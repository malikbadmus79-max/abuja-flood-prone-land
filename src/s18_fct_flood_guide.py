"""Phase 1b Step 0: FCT entries from the public 2026 Flood Guide for the FCT (secondary summary of NIHSA AFO 2026).

Source PDF (downloaded by this script; robots.txt of ejsdprogram.hedang.org allows /wp-content/uploads/):
  https://ejsdprogram.hedang.org/wp-content/uploads/2026/07/2026-FLOOD-GUIDE-FOR-THE-FEDERAL-CAPITAL-TERRITORY.pdf
The official NIHSA AFO 2026 dataset needs a NIHSA subscription and was not used.

Each row below was coded by hand from the PDF text. The script checks that every `quote` occurs on the stated page
(whitespace-normalised) before writing data/processed/fct_flood_guide_2026.csv, so each entry stays traceable.
"""
import re
import sys

import pandas as pd
from pypdf import PdfReader

from src.config import PROCESSED, RAW
from src.fetch import download

URL = "https://ejsdprogram.hedang.org/wp-content/uploads/2026/07/2026-FLOOD-GUIDE-FOR-THE-FEDERAL-CAPITAL-TERRITORY.pdf"
PDF = RAW / "nihsa" / "FCT_flood_guide_2026.pdf"
LABEL = "secondary, based on NIHSA AFO 2026"

# (category, item, value, page, quote, note)
ROWS = [
    # --- risk periods
    ("risk_period", "AMJ (April-June)", "Low to Medium", 4, "April, May, June (Early rains)",
     "Severity column of the 'Three Flood Periods' table. The p.5 HA-II table gives 'High' for AMJ: the guide is internally inconsistent."),
    ("risk_period", "JAS (July-September)", "Medium to High", 4, "July, August, September (Peak rainy season)",
     "'This is the most dangerous time.'"),
    ("risk_period", "ON (October-November)", "Medium to High", 4, "October, November (Late flooding)",
     "Recession flooding from upstream."),
    ("risk_period_afo", "AMJ (April-June)", "High; 1,147 communities across HA-II (FCT, Kaduna, Kogi, Kwara, Niger combined)", 5,
     "1,147 communities", "Count is for Hydrological Area II, not the FCT alone."),
    ("risk_period_afo", "JAS (July-September)", "High; 1,832 communities across HA-II (8 states combined)", 5,
     "1,832 communities", "Count is for Hydrological Area II, not the FCT alone."),
    ("risk_period_afo", "ON (October-November)", "High; 1,405 communities across HA-II (8 states combined)", 5,
     "1,405 communities", "Count is for Hydrological Area II, not the FCT alone."),
    ("risk_period_afo", "Worst period", "JAS", 5, "The JAS period (July, August, September) is the most dangerous for the FCT", ""),
    ("hydrological_area", "FCT hydrological area", "Hydrological Area II (Niger Central)", 4,
     "The AFO places the FCT in Hydrological Area II (Niger Central)", ""),
    # --- roads
    ("roads", "Road sections at risk of flooding, FCT", "43", 5,
     "lists the FCT with 43 road sections at risk of flooding in 2026", "Cites AFO Table 4.26; 12th highest in Nigeria."),
    ("roads", "Rank of FCT by road sections at risk", "12th highest in Nigeria", 13, "This is the 12th highest in Nigeria", ""),
    # --- rivers named
    ("river", "Usuma River", "main flood danger", 6, "THE USUMA RIVER: YOUR MAIN FLOOD DANGER", ""),
    ("river", "Wupa River", "named waterway; channelised or built over in places", 6, "THE WUPA RIVER AND OTHER WATERWAYS", ""),
    # --- flood-prone areas (NOT directly from the AFO)
    ("flood_prone_area", "Kubwa", "low-lying areas near the river", 7, "Kubwa – low-lying areas near the river",
     "Guide: 'based on historical records, not directly from the AFO'. Bwari Area Council."),
    ("flood_prone_area", "Gwagwalada", "areas near the river", 7, "Gwagwalada – areas near the river",
     "Not directly from the AFO. Gwagwalada Area Council."),
    ("flood_prone_area", "Karu", "low-lying areas", 7, "Karu – low-lying areas",
     "Not directly from the AFO. Karu town and LGA are mostly in Nasarawa State (outside the FCT); Karu district of AMAC is small."),
    ("flood_prone_area", "Nyanya", "low-lying areas", 7, "Nyanya – low-lying areas", "Not directly from the AFO. AMAC."),
    ("flood_prone_area", "Maitama", "some low-lying sections", 7, "Maitama – some low-lying sections", "Not directly from the AFO. AMAC (city)."),
    ("flood_prone_area", "Wuse", "areas with poor drainage", 7, "Wuse – areas with poor drainage", "Not directly from the AFO. AMAC (city)."),
    ("flood_prone_area", "Garki", "areas near the Wupa River", 7, "Garki – areas near the Wupa River", "Not directly from the AFO. AMAC (city)."),
    # --- seasonal rainfall outlook
    ("rainfall_outlook", "Wet season Apr-Sep 2026, North-Central incl. FCT", "Slightly Dry to Normal", 8, "Slightly Dry to Normal", ""),
    ("rainfall_outlook", "Dry season Oct 2026-Mar 2027, North-Central incl. FCT", "Moderately Dry to Slightly Dry", 8,
     "Moderately Dry to Slightly Dry", ""),
]


def norm(t):
    return re.sub(r"\s+", " ", t.replace("–", "–")).strip()


def main():
    download(URL, PDF, "FCT 2026 flood guide (secondary summary of NIHSA AFO 2026), EJSD programme")
    pages = [norm(p.extract_text() or "") for p in PdfReader(PDF).pages]
    out, missing = [], []
    for cat, item, value, page, quote, note in ROWS:
        if norm(quote) not in pages[page - 1]:
            missing.append((item, page, quote))
        out.append({"category": cat, "item": item, "value": value, "page": page, "quote": quote, "note": note,
                    "source_label": LABEL, "source_url": URL})
    if missing:
        sys.exit(f"quotes not found on stated page: {missing}")
    df = pd.DataFrame(out)
    df.to_csv(PROCESSED / "fct_flood_guide_2026.csv", index=False, encoding="utf-8")
    print(f"{len(df)} rows -> fct_flood_guide_2026.csv; all quotes verified against {len(pages)} pages")


if __name__ == "__main__":
    main()

"""Phase 1D: NIHSA 2026 Annual Flood Outlook (AFO), FCT entries.

nihsa.gov.ng's robots.txt disallows ClaudeBot (and other AI agents), so the AFO PDF is NOT fetched by this script.
Download it manually from NIHSA and save it as:  data/raw/nihsa/NIHSA_AFO_2026.pdf
This script then:
  1. extracts text page by page (pypdf);
  2. finds lines mentioning the FCT or any of its 6 area councils (and common spellings);
  3. writes every hit with its page number to data/processed/nihsa_afo_2026_fct_raw_lines.csv for review;
  4. writes data/processed/nihsa_afo_2026_fct.csv with columns
     area_council, community_or_road, entry_type, risk_level, risk_period, page, raw_line
     (first-pass parse; entry_type/risk_period are filled only where the line states them; check by hand).
"""
import re
import sys

import pandas as pd

from src.config import PROCESSED, RAW

PDF = RAW / "nihsa" / "NIHSA_AFO_2026.pdf"
COUNCILS = {
    "Abaji": r"abaji", "Bwari": r"bwari", "Gwagwalada": r"gwagwalada", "Kuje": r"kuje", "Kwali": r"kwali",
    "AMAC": r"\bamac\b|abuja municipal|municipal area council",
}
FCT_PAT = re.compile(r"\bfct\b|federal capital territory|\babuja\b", re.I)
MONTHS = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
PERIOD_PAT = re.compile(rf"{MONTHS}\s*(?:[-–to]+\s*{MONTHS})?", re.I)
RISK_PAT = re.compile(r"\b(highly probable|high|moderate|low)\s*(flood)?\s*risk\b", re.I)
ROAD_PAT = re.compile(r"\broad\b|\bhighway\b|\bbridge\b|expressway", re.I)


def main():
    if not PDF.exists():
        sys.exit(f"Missing {PDF}. Download the 2026 AFO from NIHSA manually (robots.txt blocks automated access).")
    from pypdf import PdfReader
    r = PdfReader(str(PDF))
    hits, rows = [], []
    for i, page in enumerate(r.pages, 1):
        text = page.extract_text() or ""
        page_is_fct = bool(FCT_PAT.search(text))
        for line in (ln.strip() for ln in text.splitlines()):
            if not line:
                continue
            councils = [c for c, pat in COUNCILS.items() if re.search(pat, line, re.I)]
            if councils or FCT_PAT.search(line):
                hits.append({"page": i, "page_mentions_fct": page_is_fct, "councils": ",".join(councils), "line": line})
                for c in councils or [""]:
                    rest = re.sub(COUNCILS.get(c, r"$^"), "", line, flags=re.I).strip(" ,;:-")
                    rows.append({"area_council": c, "community_or_road": rest,
                                 "entry_type": "road" if ROAD_PAT.search(line) else "community",
                                 "risk_level": (RISK_PAT.search(line).group(1).lower() if RISK_PAT.search(line) else ""),
                                 "risk_period": (PERIOD_PAT.search(line).group(0) if PERIOD_PAT.search(line) else ""),
                                 "page": i, "raw_line": line})
    pd.DataFrame(hits).to_csv(PROCESSED / "nihsa_afo_2026_fct_raw_lines.csv", index=False)
    pd.DataFrame(rows).to_csv(PROCESSED / "nihsa_afo_2026_fct.csv", index=False)
    print(f"{len(r.pages)} pages; {len(hits)} FCT-related lines; {len(rows)} first-pass entries (review by hand)")


if __name__ == "__main__":
    main()

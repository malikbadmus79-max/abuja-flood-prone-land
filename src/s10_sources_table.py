"""Render docs/download_log.csv as a Markdown table between markers in docs/sources.md."""
import pandas as pd

from src.config import DOCS, DOWNLOAD_LOG

START, END = "<!-- FILES:START -->", "<!-- FILES:END -->"


def main():
    d = pd.read_csv(DOWNLOAD_LOG)
    g = d.groupby(d["dataset"].str.replace(r" E\d{4}$", " (all epochs)", regex=True))
    rows = ["| Dataset | Files | Total size (MB) | Downloaded (UTC) | Server Last-Modified |", "|---|---|---|---|---|"]
    for name, x in g:
        lm = x["http_last_modified"].dropna().astype(str)
        rows.append(f"| {name} | {len(x)} | {x['bytes'].sum()/1e6:.1f} | {x['downloaded_utc'].min()[:10]} | "
                    f"{lm.iloc[0][5:16] if len(lm) else '—'} |")
    rows.append(f"| **Total** | {len(d)} | {d['bytes'].sum()/1e6:.1f} | | |")
    table = "\n".join(rows)
    p = DOCS / "sources.md"
    s = p.read_text(encoding="utf-8")
    i, j = s.index(START) + len(START), s.index(END)
    p.write_text(s[:i] + "\n" + table + "\n" + s[j:], encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()

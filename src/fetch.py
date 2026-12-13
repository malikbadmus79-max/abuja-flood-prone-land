"""Download helper that records every file in docs/download_log.csv."""
import csv
import datetime as dt
import time
from pathlib import Path

import requests

from src.config import DOWNLOAD_LOG, ROOT, USER_AGENT

FIELDS = ["dataset", "file", "url", "bytes", "downloaded_utc", "http_last_modified"]


def log_download(dataset: str, path: Path, url: str, last_modified: str = "") -> None:
    rows = []
    if DOWNLOAD_LOG.exists():
        with open(DOWNLOAD_LOG, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    rel = path.resolve().relative_to(ROOT).as_posix()
    rows = [r for r in rows if r["file"] != rel]
    rows.append({
        "dataset": dataset,
        "file": rel,
        "url": url,
        "bytes": path.stat().st_size,
        "downloaded_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "http_last_modified": last_modified,
    })
    rows.sort(key=lambda r: (r["dataset"], r["file"]))
    with open(DOWNLOAD_LOG, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def download(url: str, dest: Path, dataset: str, overwrite: bool = False, timeout: int = 120) -> Path:
    """Stream url to dest (skips if present) and log it."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not overwrite:
        print(f"exists: {dest.name}")
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    last_mod = ""
    for attempt in range(8):  # resume with HTTP Range after timeouts (slow links)
        have = tmp.stat().st_size if tmp.exists() else 0
        headers = {"User-Agent": USER_AGENT}
        if have:
            headers["Range"] = f"bytes={have}-"
        try:
            with requests.get(url, stream=True, timeout=timeout, headers=headers) as r:
                if r.status_code == 416:  # already complete
                    break
                r.raise_for_status()
                last_mod = r.headers.get("Last-Modified", last_mod)
                mode = "ab" if (have and r.status_code == 206) else "wb"
                with open(tmp, mode) as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
            break
        except (requests.ConnectionError, requests.Timeout) as e:
            print(f"retry {attempt+1} for {dest.name}: {e.__class__.__name__}", flush=True)
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code < 500:
                raise
            print(f"retry {attempt+1} for {dest.name}: HTTP {e.response.status_code}", flush=True)
            time.sleep(30 * (attempt + 1))
    else:
        raise RuntimeError(f"download failed after retries: {url}")
    tmp.replace(dest)
    log_download(dataset, dest, url, last_mod)
    print(f"downloaded: {dest.name} ({dest.stat().st_size/1e6:.1f} MB)")
    return dest

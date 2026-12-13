"""Phase 1b A1: FABDEM V1-2 (bare-earth Copernicus DEM: buildings and forests removed), FCT + 5 km.

FABDEM is distributed by the University of Bristol data repository as 10x10-degree zips (the FCT tiles
N08E006, N08E007, N09E006, N09E007 sit in N00E000-N10E010_FABDEM_V1-2.zip, 1.15 GB). The server supports HTTP range
requests, so only the zip's central directory and the four needed members are fetched (about 6 requests), with
30 s between requests to honour the Crawl-delay in data.bris.ac.uk's robots.txt.

Licence: CC BY-NC-SA 4.0 (non-commercial, share-alike). Citation: Hawker, L., Uhe, P., Paulo, L., Sosa, J., Savage,
J., Sampson, C., Neal, J. (2022). A 30 m global map of elevation with forests and buildings removed. Environmental
Research Letters 17: 024016. https://doi.org/10.1088/1748-9326/ac4d4f. Data: https://doi.org/10.5523/bris.s5hqmjcdj8yo2ibzi9b4ew3sn

Output: data/interim/dem/fabdem_v1-2_fct.tif (EPSG:4326, 1 arc-second, metres EGM2008)
"""
import io
import struct
import time
import zipfile
import zlib

import rasterio
import requests
from rasterio.merge import merge

from src.clip import clip_raster
from src.config import INTERIM, RAW, USER_AGENT
from src.fetch import log_download

ZIP_URL = "https://data.bris.ac.uk/datasets/s5hqmjcdj8yo2ibzi9b4ew3sn/N00E000-N10E010_FABDEM_V1-2.zip"
TILES = ["N08E006", "N08E007", "N09E006", "N09E007"]
DELAY_S = 30  # robots.txt Crawl-delay
RAWDIR = RAW / "fabdem"
OUT = INTERIM / "dem" / "fabdem_v1-2_fct.tif"
_last = [0.0]


def get_range(start, end):
    """One polite HTTP range request (inclusive end)."""
    wait = DELAY_S - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    buf = bytearray()
    for attempt in range(10):
        try:
            # resume from the bytes already received if a transfer broke off
            h = {"User-Agent": USER_AGENT, "Range": f"bytes={start + len(buf)}-{end}"}
            with requests.get(ZIP_URL, headers=h, timeout=900, stream=True) as r:
                if r.status_code != 206:
                    raise RuntimeError(f"HTTP {r.status_code}")
                for chunk in r.iter_content(1 << 20):
                    buf.extend(chunk)
                _last[0] = time.time()
                if len(buf) == end - start + 1:
                    return bytes(buf), r.headers.get("Content-Range", ""), r.headers.get("Last-Modified", "")
                raise RuntimeError(f"short read {len(buf)}")
        except Exception as e:  # noqa: BLE001
            _last[0] = time.time()
            print("retry", attempt, "have", len(buf), "bytes:", e)
            time.sleep(DELAY_S * (attempt + 1))
    raise RuntimeError("range request failed")


class TailFile(io.RawIOBase):
    """Seekable view of a remote file where only the fetched tail is available (enough for zipfile's directory)."""

    def __init__(self, tail: bytes, total: int):
        self.tail, self.total, self.base, self.pos = tail, total, total - len(tail), 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.total + off)
        return self.pos

    def tell(self):
        return self.pos

    def readinto(self, b):
        if self.pos < self.base:
            raise OSError("outside fetched tail")
        chunk = self.tail[self.pos - self.base:self.pos - self.base + len(b)]
        b[:len(chunk)] = chunk
        self.pos += len(chunk)
        return len(chunk)


def main():
    RAWDIR.mkdir(parents=True, exist_ok=True)
    need = [t for t in TILES if not (RAWDIR / f"{t}_FABDEM_V1-2.tif").exists()]
    last_mod = ""
    if need:
        head = requests.head(ZIP_URL, headers={"User-Agent": USER_AGENT}, timeout=120)
        _last[0] = time.time()
        total = int(head.headers["Content-Length"])
        last_mod = head.headers.get("Last-Modified", "")
        tail, _, _ = get_range(total - 2_000_000, total - 1)
        zf = zipfile.ZipFile(TailFile(tail, total))
        names = {i.filename: i for i in zf.infolist()}
        print(len(names), "members in zip")
        for t in need:
            info = next(i for n, i in names.items() if n.endswith(f"{t}_FABDEM_V1-2.tif"))
            # local header (30 bytes) + name + extra, then compressed data; fetch with 64 KB slack for the extra field
            blob, _, _ = get_range(info.header_offset, min(total - 1, info.header_offset + 30 + 65_536 + info.compress_size))
            sig, *_ = struct.unpack("<I", blob[:4])
            assert sig == 0x04034B50, "bad local header"
            nlen, xlen = struct.unpack("<HH", blob[26:30])
            data = blob[30 + nlen + xlen:30 + nlen + xlen + info.compress_size]
            if info.compress_type == zipfile.ZIP_DEFLATED:
                data = zlib.decompress(data, -15)
            assert len(data) == info.file_size and zlib.crc32(data) == info.CRC, "size/CRC mismatch"
            (RAWDIR / f"{t}_FABDEM_V1-2.tif").write_bytes(data)
            print("tile", t, f"{len(data) / 1e6:.1f} MB, CRC ok")
    srcs = [rasterio.open(RAWDIR / f"{t}_FABDEM_V1-2.tif") for t in TILES]
    arr, tr = merge(srcs)
    prof = srcs[0].profile.copy()
    prof.update(height=arr.shape[1], width=arr.shape[2], transform=tr, compress="deflate", tiled=True)
    for s in srcs:
        s.close()
    tmp = INTERIM / "dem" / "_fabdem_mosaic.tif"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(tmp, "w", **prof) as d:
        d.write(arr)
    clip_raster(tmp, OUT, {"source": "FABDEM V1-2 (University of Bristol)", "tiles": ",".join(TILES),
                           "units": "m (EGM2008)", "licence": "CC BY-NC-SA 4.0"})
    tmp.unlink()
    log_download("FABDEM V1-2 (4 tiles from N00E000-N10E010 zip, range requests)", OUT, ZIP_URL, last_mod)
    with rasterio.open(OUT) as s:
        print(OUT.name, s.shape, s.res, s.nodata)


if __name__ == "__main__":
    main()

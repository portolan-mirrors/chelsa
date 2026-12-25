"""Convert the upstream GeoTIFFs that are not cloud-optimized into COGs.

Almost every CHELSA file is already a COG and is linked in place. A file
whose header has no ``LAYOUT=COG`` (in 2026-12: only ``swb``, a striped
GeoTIFF with no overviews) cannot be read efficiently over HTTP, so this
mirror hosts a lossless COG copy of it on Source Cooperative and links the
original as the item's ``source`` asset.

The conversion keeps every pixel, the data type, nodata, scale, offset and
tags (DEFLATE with the horizontal predictor, 512 px tiles, nearest-neighbour
overviews), then reads both files block by block and fails unless every
pixel is equal. The copy is recorded in ``state["converted"][key]`` with the
source ETag and the recipe version, so a file is converted again only when
WSL replaces it or the conversion changes. Exact band statistics are
embedded, as the Portolan data checks require.

    python tools/convert_cogs.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from upstream import HTTPS, write_json  # noqa: E402

os.environ.pop("AWS_PROFILE", None)
STATE_FILE = ROOT / "work" / "state" / "upstream.json"
CATALOG = ROOT / "catalog"
# Bump when the conversion changes, so every copy is made again.
RECIPE = 2
COLL_OF = {"climatologies": "monthly-climatologies", "bioclim": "bioclim"}


def target_for(key: str) -> str:
    """The published path of a converted file, relative to catalog/."""
    parts = key.split("/")
    coll = "cmip6" if len(parts) == 8 else COLL_OF[parts[2]]
    return f"{coll}/cog/{parts[-1]}"


def local_ok(rec: dict) -> bool:
    """True when no local copy exists (a clean checkout: the published one is
    the record's) or the local copy matches the record."""
    path = CATALOG / rec["path"]
    if not path.exists():
        return True
    if path.stat().st_size != rec["size"]:
        return False
    digest = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest() == rec["md5"]


def needs_conversion(meta: dict) -> bool:
    return (meta.get("header") or {}).get("layout") != "COG"


def identical(a: Path, b: Path) -> bool:
    with rasterio.open(a) as x, rasterio.open(b) as y:
        if (x.shape, x.dtypes, x.nodata, x.transform, x.crs, x.scales, x.offsets) != \
                (y.shape, y.dtypes, y.nodata, y.transform, y.crs, y.scales, y.offsets):
            return False
        step = 512
        for row in range(0, x.height, step):
            win = ((row, min(row + step, x.height)), (0, x.width))
            if not np.array_equal(x.read(1, window=win), y.read(1, window=win)):
                return False
    return True


def embed_statistics(path: Path) -> None:
    """Write exact band statistics into the GeoTIFF's metadata, so the COG
    copy carries them (gdal_translate copies band metadata)."""
    n = total = total_sq = 0
    lo, hi = np.inf, -np.inf
    with rasterio.open(path, "r+") as ds:
        cells = ds.width * ds.height
        for row in range(0, ds.height, 512):
            win = ((row, min(row + 512, ds.height)), (0, ds.width))
            a = ds.read(1, window=win, masked=True).compressed().astype("float64")
            if a.size:
                n += a.size
                total += a.sum()
                total_sq += (a * a).sum()
                lo, hi = min(lo, a.min()), max(hi, a.max())
        mean = total / n
        ds.update_tags(1, STATISTICS_MINIMUM=float(lo), STATISTICS_MAXIMUM=float(hi),
                       STATISTICS_MEAN=float(mean),
                       STATISTICS_STDDEV=float(max(total_sq / n - mean * mean, 0) ** 0.5),
                       STATISTICS_VALID_PERCENT=round(100 * n / cells, 4))


def convert(key: str, meta: dict) -> dict:
    out = CATALOG / target_for(key)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "work") as tmp:
        src = Path(tmp) / "source.tif"
        digest = hashlib.md5()
        with urllib.request.urlopen(f"{HTTPS}/{key}", timeout=300) as resp, \
                src.open("wb") as fh:
            while chunk := resp.read(1 << 20):
                digest.update(chunk)
                fh.write(chunk)
        if src.stat().st_size != meta["size"] or digest.hexdigest() != meta["md5"]:
            raise SystemExit(f"{key}: the download does not match the state's size and MD5")
        embed_statistics(src)
        subprocess.run(["gdal_translate", "-q", "-of", "COG", "-co", "COMPRESS=DEFLATE",
                        "-co", "PREDICTOR=2", "-co", "BLOCKSIZE=512",
                        "-co", "OVERVIEW_RESAMPLING=NEAREST", "-co", "NUM_THREADS=8",
                        str(src), str(out)], check=True)
        if not identical(src, out):
            out.unlink()
            raise SystemExit(f"{key}: the COG copy differs from the source")
    from rio_cogeo.cogeo import cog_validate
    valid, errors, _ = cog_validate(str(out), quiet=True)
    if not valid:
        raise SystemExit(f"{key}: the copy is not a valid COG: {errors}")
    data_md5 = hashlib.md5()
    with out.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            data_md5.update(chunk)
    return {"etag": meta["etag"], "source_md5": meta["md5"], "path": target_for(key),
            "size": out.stat().st_size, "md5": data_md5.hexdigest(), "recipe": RECIPE}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--state", type=Path, default=STATE_FILE)
    args = ap.parse_args()
    state = json.loads(args.state.read_text())
    conv = state.setdefault("converted", {})
    for key in [k for k in conv if k not in state["files"]]:
        print(f"{key}: no longer upstream; its copy stays published, unlisted")
        del conv[key]
    for key, meta in sorted(state["files"].items()):
        if not needs_conversion(meta):
            continue
        if not meta.get("md5"):
            # Not hashed yet (over the sync's budget): the source cannot be
            # verified, and the build leaves the file out until it is.
            print(f"{key}: no MD5 yet; converted after a later run hashes it")
            continue
        rec = conv.get(key)
        if rec and rec["etag"] == meta["etag"] and rec.get("source_md5") == meta["md5"] \
                and rec.get("recipe") == RECIPE and local_ok(rec):
            continue
        print(f"converting {key} ({meta['size'] / 1e6:.0f} MB)", flush=True)
        conv[key] = convert(key, meta)
        # The items and index still describe the old copy until a rebuild.
        state["pending"] = sorted(set(state.get("pending", [])) | {"catalog"})
        write_json(args.state, state)
        print(f"  -> {conv[key]['path']}, {conv[key]['size'] / 1e6:.0f} MB, pixels identical")
    write_json(args.state, state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

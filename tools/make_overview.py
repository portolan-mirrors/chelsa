"""Build the overview COGs defined in tools/overviews.py.

Each source GeoTIFF is read at 1/8 of its resolution (1/15 degree, about
7 km), which GDAL serves from CHELSA's own internal overviews, so a build
reads a few MB per source rather than the full file. Values are converted
to physical units with the scale and offset in the source's header, combined
(value, change or percent change), classed into the definition's bins and
coloured, and written as an 8-bit RGBA COG (alpha 0 where there is no data)
with each band's statistics embedded.

The overview grid is a clean 1/15 degree grid from -180 to 180 and from -90
to the collection's northern edge (``overviews.NORTH``), so its extent is the
collection's. CHELSA's grid sits half an arc-second off whole degrees, 1/480
of an overview pixel: nearest-neighbour placement ignores that offset, which
no map shows.

CHELSA's grids also hold values over the oceans, although CHELSA is a land
surface product. The overviews keep land cells only: cells outside the
Natural Earth 1:50m land polygons (public domain, rasterized at the
overview's grid with gdal_rasterize) are nodata. The linked data is unmasked.

The result is recorded in ``state["overviews"]["<collection>/<name>"]``:
size, MD5, shape, bbox, resolution and the ETag of each source, so
tools/sync.py rebuilds an overview only when a source changed.

    python tools/make_overview.py                     # every overview
    python tools/make_overview.py --only cmip6/bio01-change
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
import rasterio.shutil
from rasterio.enums import ColorInterp, Resampling
from rasterio.transform import Affine

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import overviews  # noqa: E402
from upstream import HTTPS, write_json  # noqa: E402

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.pop("AWS_PROFILE", None)
STATE_FILE = ROOT / "work" / "state" / "upstream.json"
CATALOG = ROOT / "catalog"
FACTOR = 8
LAND_URL = "https://naciscdn.org/naturalearth/50m/physical/ne_50m_land.zip"
LAND_MD5 = "b4510758906d2794c6ccba99fb48f211"
LAND_ZIP = ROOT / "work" / "cache" / "ne_50m_land.zip"


def land_mask(transform: Affine, h: int, w: int) -> np.ndarray:
    """True on land: Natural Earth 1:50m land rasterized on the overview grid."""
    import subprocess
    import urllib.request
    if not LAND_ZIP.exists() or hashlib.md5(LAND_ZIP.read_bytes()).hexdigest() != LAND_MD5:
        LAND_ZIP.parent.mkdir(parents=True, exist_ok=True)
        data = urllib.request.urlopen(LAND_URL, timeout=120).read()
        if hashlib.md5(data).hexdigest() != LAND_MD5:
            raise SystemExit(f"{LAND_URL} changed (MD5 differs); review it and pin the new MD5")
        LAND_ZIP.write_bytes(data)
    west, north = transform.c, transform.f
    east, south = west + transform.a * w, north + transform.e * h
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "land.tif"
        subprocess.run(["gdal_rasterize", "-q", "-burn", "1", "-init", "0", "-ot", "Byte",
                        "-te", str(west), str(south), str(east), str(north),
                        "-ts", str(w), str(h), "-at",
                        f"/vsizip/{LAND_ZIP}/ne_50m_land.shp", str(out)], check=True)
        with rasterio.open(out) as ds:
            return ds.read(1).astype(bool)


def live_etag(key: str) -> str:
    import urllib.request
    req = urllib.request.Request(f"{HTTPS}/{key}", method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.headers["ETag"].strip('"')


def read_physical(key: str, north: float) -> tuple[np.ma.MaskedArray, Affine]:
    """The source at 1/8 resolution on the clean grid from -90 to ``north``."""
    with rasterio.open(f"/vsicurl/{HTTPS}/{key}") as ds:
        h, w = ds.height // FACTOR, ds.width // FACTOR
        raw = ds.read(1, out_shape=(h, w), masked=True, resampling=Resampling.nearest)
        scale, offset = ds.scales[0], ds.offsets[0]
        res = ds.transform.a * FACTOR
        top = ds.transform.f
    if abs(res - 1 / 15) > 1e-6 or abs(top - 84) > 0.001 or w != 5400:
        raise SystemExit(f"{key}: not on CHELSA's 30 arc second grid; review make_overview.py")
    pad = round((north - 84) * 15)
    rows = round((north + 90) * 15)
    out = np.ma.masked_all((rows, w), dtype="float64")
    out[pad:pad + h] = raw.astype("float64") * scale + offset
    return out, Affine(1 / 15, 0, -180, 0, -1 / 15, north)


def classify(values: np.ma.MaskedArray, edges: list[float]) -> np.ndarray:
    cls = (np.digitize(values.filled(np.nan), edges) + 1).astype("uint8")
    cls[np.ma.getmaskarray(values) | ~np.isfinite(values.filled(np.nan))] = 0
    return cls


def values_for(d: dict, sources: list[np.ma.MaskedArray]) -> np.ma.MaskedArray:
    """The physical values an overview shows, from its sources in order.

    ``change`` is the first source minus the second (future minus baseline),
    ``pct_change`` the same relative to the second, masked where the baseline
    is 0. ``K_to_C`` converts every source, so a change stays the same in
    kelvin and degrees Celsius.
    """
    if d.get("convert") == "K_to_C":
        sources = [src - 273.15 for src in sources]
    first = sources[0]
    if d["op"] == "value":
        return first
    if d["op"] == "change":
        return first - sources[1]
    if d["op"] == "pct_change":
        base = np.ma.masked_where(sources[1].filled(0) == 0, sources[1])
        return (first - base) / base * 100
    raise SystemExit(f"unknown op {d['op']}")


def colours(d: dict, cls: np.ndarray) -> np.ndarray:
    """RGBA bands (4, H, W) for classed cells: 0 is transparent."""
    lut = np.zeros((256, 4), np.uint8)
    for c in overviews.classes(d):
        if c["value"]:
            hx = c["color_hint"]
            lut[c["value"]] = (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), 255)
    return lut[cls].transpose(2, 0, 1)


def build(d: dict, out: Path) -> dict:
    arrays = [read_physical(k, overviews.NORTH[d["collection"]]) for k in d["sources"]]
    first, transform = arrays[0]
    for other, t in arrays[1:]:
        if other.shape != first.shape or not t.almost_equals(transform):
            raise SystemExit(f"{d['name']}: the sources are not on one grid")
    values = values_for(d, [a for a, _ in arrays])
    cls = classify(values, d["edges"])
    cls[~land_mask(transform, *cls.shape)] = 0
    valid = cls > 0
    if valid.mean() < 0.1:
        raise SystemExit(f"{d['name']}: only {valid.mean():.1%} of the overview has data")
    rgba = colours(d, cls)
    h, w = cls.shape
    with tempfile.TemporaryDirectory() as tmp:
        mem = Path(tmp) / "plain.tif"
        with rasterio.open(mem, "w", driver="GTiff", height=h, width=w, count=4,
                           dtype="uint8", crs="EPSG:4326", transform=transform,
                           photometric="RGB", alpha="YES", tiled=True, blockxsize=512,
                           blockysize=512) as dst:
            dst.write(rgba)
            dst.colorinterp = [ColorInterp.red, ColorInterp.green, ColorInterp.blue,
                               ColorInterp.alpha]
            for i, band in enumerate(rgba, 1):
                dst.update_tags(i, STATISTICS_MINIMUM=int(band.min()),
                                STATISTICS_MAXIMUM=int(band.max()),
                                STATISTICS_MEAN=float(band.mean()),
                                STATISTICS_STDDEV=float(band.std()),
                                STATISTICS_VALID_PERCENT=100)
        out.parent.mkdir(parents=True, exist_ok=True)
        rasterio.shutil.copy(str(mem), str(out), driver="COG", compress="DEFLATE",
                             overview_resampling="nearest", blocksize=512)
    with rasterio.open(out) as ds:
        if ds.count != 4 or ds.colorinterp[3] != ColorInterp.alpha \
                or "STATISTICS_MEAN" not in ds.tags(1):
            raise SystemExit(f"{d['name']}: the bands or statistics did not survive the copy")
        b = ds.bounds
    data = out.read_bytes()
    counts = {int(k): int(v) for k, v in zip(*np.unique(cls, return_counts=True))}
    return {"size": len(data), "md5": hashlib.md5(data).hexdigest(),
            "shape": [h, w], "bbox": [b.left, b.bottom, b.right, b.top],
            "resolution": abs(transform.a), "class_counts": counts}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", help="<collection>/<name> to build")
    ap.add_argument("--state", type=Path, default=STATE_FILE)
    args = ap.parse_args()
    state = json.loads(args.state.read_text())
    files = state["files"]
    for d in overviews.DEFS:
        ident = f"{d['collection']}/{d['name']}"
        if args.only and ident not in args.only:
            continue
        missing = [k for k in d["sources"] if k not in files]
        if missing:
            raise SystemExit(f"{ident}: sources not in the bucket listing: {missing}")
        # The record names the state's ETags, so read only those versions.
        for k in d["sources"]:
            live = live_etag(k)
            if live != files[k]["etag"]:
                raise SystemExit(f"{ident}: {k} is now ETag {live}, the state has "
                                 f"{files[k]['etag']}; run tools/sync.py with the listing")
        out = CATALOG / d["collection"] / f"overview-{d['name']}.tif"
        rec = build(d, out)
        rec["sources"] = {k: files[k]["etag"] for k in d["sources"]}
        rec["definition"] = overviews.definition_digest(d)
        state.setdefault("overviews", {})[ident] = rec
        write_json(args.state, state)
        print(f"{ident}: {rec['shape'][1]} x {rec['shape'][0]} px, {rec['size'] / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

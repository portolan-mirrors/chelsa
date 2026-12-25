#!/usr/bin/env python3
"""Measure each variable's display range and write tools/renders.json.

    .venv/bin/python tools/render_ranges.py            # every variable
    .venv/bin/python tools/render_ranges.py tas pr     # only these

portolan-browser draws a uint16, int16 or float32 COG only through a render
(the STAC render extension: a colormap and a rescale); without one it draws
grey or viridis stretched over the data type's whole range. tools/build_catalog.py
gives every item a `default` render from this file.

For each variable this reads its 1981-2010 climatology (January and July
for a monthly variable; this mirror's COG copy for a file that is not a COG
upstream) at its coarsest internal overview, a few hundred kB, and records
the 2nd and 98th percentiles of the stored values (raw, before raster:scale
and raster:offset, which is what a render's rescale applies to), skipping
nodata. An integer file whose data type's maximum fills part of the grid
without being its declared nodata (gsp) records that value as `fill`, which
the render treats as nodata. A category variable (Koppen-Geiger) records the
full range of its codes instead: its 1981-2010 file read at full resolution
joined with the coarsest overview of every projection. The ramp is chosen per variable family (RAMPS below); every name is
one both portolan-browser and titiler know, since the browser falls back to
viridis for a name it does not have. The file is committed: rerun this
script when a variable is added, and review the diff.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "work" / "state" / "upstream.json"
OUT = ROOT / "tools" / "renders.json"
sys.path.insert(0, str(ROOT / "tools"))
from upstream import HTTPS  # noqa: E402

VARIABLES = ROOT / "tools" / "variables.json"
PUBLISHED = "https://data.source.coop/portolan-mirrors/chelsa"

# Variable family -> colormap. Only viridis, magma, ylgn and rdylgn are
# built into portolan-browser and titiler alike. Water balances (dry
# negative, wet positive) use ylgn too: pale is dry, green is wet.
TEMPERATURE = {"bio01", "bio05", "bio06", "bio08", "bio09", "bio10", "bio11",
               "tas", "tasmax", "tasmin", "gst"}
WATER = {"bio12", "bio13", "bio14", "bio16", "bio17", "bio18", "bio19", "pr",
         "gsp", "swe", "npp"}
BALANCE = {"cmi", "cmimax", "cmimean", "cmimin", "swb"}


# Variables whose own percentiles are meaningless, measured through another
# variable in the same physical unit. gsp's overviews average its
# 4294967295 ocean fill into the land values, so a coarse read holds
# hundreds of millions where the real values are thousands; growing-season
# precipitation is a part of annual precipitation (bio12), so bio12's range,
# converted through the two files' scales, bounds it.
RANGE_FROM = {"gsp": "bio12"}


def header(state: dict, var: str) -> dict:
    keys = sorted(k for k in state["files"] if k.split("/")[3] == var and "/1981-2010/" in k)
    return state["files"][keys[0]]["header"]


def ramp(var: str) -> str:
    if var in TEMPERATURE:
        return "magma"
    if var in WATER:
        return "ylgn"
    if var in BALANCE:
        # Not rdylgn: the browser's rdylgn is weighted toward its top (a
        # confidence ramp), so a balance centred near 0 would read as red.
        return "ylgn"
    return "viridis"


def pick(state: dict, var: str) -> list[str]:
    """URLs to measure: the 1981-2010 file, or January and July of a monthly
    variable (so the range spans both hemispheres' seasons). A file that is
    not a COG upstream is read from this mirror's COG copy."""
    files = state["files"]
    keys = sorted(k for k in files if k.split("/")[3] == var)
    pref = [k for k in keys if "/1981-2010/" in k and len(k.split("/")) == 6] or keys
    months = [k for k in pref if "_01_" in k or "_07_" in k]
    chosen = months or pref[:1]
    urls = []
    for k in chosen:
        if files[k].get("header", {}).get("layout") == "COG":
            urls.append(f"{HTTPS}/{k}")
        elif k in state.get("converted", {}):
            urls.append(f"{PUBLISHED}/{state['converted'][k]['path']}")
    return urls


def measure(urls: list[str], q=(2, 98)) -> tuple[float, float, str, float | None]:
    """(p2, p98, data type, fill) of the stored values over the files'
    coarsest overviews. fill is the data type's maximum when it fills part
    of the grid without being the declared nodata (gsp's uint32 ocean).
    q=(0, 100) gives the full range, for category codes."""
    import numpy as np
    import rasterio
    vals, fill, dtype = [], None, None
    for u in urls:
        url = f"/vsicurl/{u}"
        with rasterio.open(url) as src:
            levels = len(src.overviews(1))
            nodata = src.nodata
            dtype = src.dtypes[0]
        kwargs = {"overview_level": levels - 1} if levels else {}
        with rasterio.open(url, **kwargs) as ov:
            a = ov.read(1).astype("float64")
        valid = np.isfinite(a)
        if nodata is not None:
            valid &= a != nodata
        if not dtype.startswith("float"):
            top = float(np.iinfo(dtype).max)
            if top != nodata and (a == top).any():
                fill = top
                valid &= a != top
            if dtype == "uint32":
                # gsp's ocean is 4294967295 and its overviews average it with
                # land into values near 2^32: no physical value is that large.
                valid &= a < 2 ** 31
        vals.append(a[valid])
    lo, hi = np.percentile(np.concatenate(vals), list(q))
    if hi <= lo:
        hi = lo + 1
    return float(lo), float(hi), dtype, fill


def category_range(state: dict, var: str, urls: list[str]) -> tuple[float, float]:
    """Smallest and largest code of a category variable: the 1981-2010 file
    read whole at full resolution (about 20 MB), joined with the coarsest
    overview of every other file of the variable (the cmip6 projections),
    since the same rescale draws them all."""
    import numpy as np
    import rasterio
    lo, hi = np.inf, -np.inf
    with rasterio.open(f"/vsicurl/{urls[0]}") as src:
        nodata = src.nodata
        for _, win in src.block_windows(1):
            a = src.read(1, window=win)
            v = a[a != nodata] if nodata is not None else a.ravel()
            if v.size:
                lo, hi = min(lo, v.min()), max(hi, v.max())
    others = sorted(k for k in state["files"] if k.split("/")[3] == var
                    and state["files"][k].get("header", {}).get("layout") == "COG"
                    and f"{HTTPS}/{k}" not in urls)
    for k in others:
        url = f"/vsicurl/{HTTPS}/{k}"
        with rasterio.open(url) as src:
            levels = len(src.overviews(1))
        with rasterio.open(url, **({"overview_level": levels - 1} if levels else {})) as ov:
            a = ov.read(1)
        v = a[a != nodata] if nodata is not None else a.ravel()
        if v.size:
            lo, hi = min(lo, v.min()), max(hi, v.max())
    return float(lo), float(hi)


def main() -> int:
    os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    state = json.loads(STATE.read_text())
    variables = sorted({k.split("/")[3] for k in state["files"]})
    wanted = sys.argv[1:] or variables
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    spec = json.loads(VARIABLES.read_text())["variables"]
    for var in wanted:
        # Category codes (Koppen-Geiger) keep every code its own colour:
        # their full range, not a percentile stretch that merges rare codes.
        category = spec.get(var, {}).get("spec_unit") == "category"
        q = (0, 100) if category else (2, 98)
        urls = pick(state, RANGE_FROM.get(var, var))
        if not urls:
            print(f"{var}: no COG to measure", file=sys.stderr)
            continue
        lo, hi, dtype, fill = measure(urls, q)
        if category:
            lo, hi = category_range(state, var, urls)
        if var in RANGE_FROM:
            own, other = header(state, var), header(state, RANGE_FROM[var])
            k = (other.get("scale") or 1) / (own.get("scale") or 1)
            lo, hi, dtype = lo * k, hi * k, own["data_type"]
            _, _, _, fill = measure(pick(state, var))
        # Integer storage gets integer bounds.
        if category:
            lo, hi = float(int(lo)), float(int(hi))
        elif not dtype.startswith("float"):
            lo, hi = float(int(lo)), float(int(hi) + 1)
        else:
            lo, hi = round(lo, 4), round(hi, 4)
        out[var] = {"colormap_name": ramp(var), "rescale": [lo, hi],
                    "basis": "full range of codes" if category else "2nd to 98th percentile",
                    "measured_on": [u.split("/")[-1] for u in urls]}
        if fill is not None:
            out[var]["fill"] = fill
        print(f"{var}: {ramp(var)} {lo:g}..{hi:g} fill={fill} ({len(urls)} files)", flush=True)
    OUT.write_text(json.dumps(dict(sorted(out.items())), indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

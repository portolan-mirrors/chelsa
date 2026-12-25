"""Generate the whole CHELSA catalog tree from the upstream state.

Inputs, all small and reproducible:

* ``work/state/upstream.json``: from tools/upstream.py. Every ``.tif`` key under
  the two mirrored prefixes, with its size, ETag, LastModified, MD5 and
  GeoTIFF header (grid, data type, nodata, scale, offset, tags), plus the
  overviews tools/make_overview.py built. ``--from-published`` downloads it
  from the bucket's ``sync/`` folder first.
* ``tools/variables.json``: definitions quoted from CHELSA's technical
  specification and from Brun et al. (2022), and the known quirks.
* ``catalog/<collection>/thumbnail.png`` when tools/make_thumbnail.py has
  rendered it.

Outputs under ``catalog/``: the root catalog, three collections, their
subcatalogs and items, each collection's ``items.parquet`` (stac-geoparquet),
README.md and AGENTS.md at every level, and the styles. Item JSON, the
subcatalogs and the parquet are git-ignored: generated here, published, never
committed. Running it twice gives identical bytes.

    python tools/build_catalog.py               # from work/state
    python tools/build_catalog.py --from-published
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from upstream import BUCKET, ENDPOINT, HTTPS  # noqa: E402
import overviews as ov_defs  # noqa: E402

CATALOG = ROOT / "catalog"
STATE = ROOT / "work" / "state"
STATE_FILE = Path(os.environ.get("CHELSA_STATE", STATE / "upstream.json"))
PUBLIC = "https://data.source.coop/portolan-mirrors/chelsa"
REPO = "https://github.com/portolan-mirrors/chelsa"
HOSTING = "https://source.coop/portolan-mirrors/chelsa"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
ENVIDAT = "https://www.envidat.ch/dataset/chelsa-climatologies"
ENVIBROWSER = ("https://envicloud.wsl.ch/#/?bucket=https://zhc-c.s3.cloud.switch.ch/chelsa02"
               "&prefix=chelsa/global/")
CHELSA_SITE = "https://www.chelsa-climate.org/"
BIOCLIM_PAGE = "https://www.chelsa-climate.org/datasets/chelsa_bioclim"
SPEC_PDF = ("https://www.envidat.ch/dataset/2adb0c83-4653-4337-af28-f75c63ab7c74/resource/"
            "61fff0a7-6abb-45f7-a5f6-48f6e2c24851/download/chelsa_file_specification.pdf")
ISIMIP = "https://www.isimip.org/documents/413/ISIMIP3b_bias_adjustment_fact_sheet_gWHNhgH.pdf"
LICENSE_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
CONTACT = "nissim@radiant.earth"
PORTOLAN_SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
EXT = {
    "classification": "https://stac-extensions.github.io/classification/v2.0.0/schema.json",
    "file": "https://stac-extensions.github.io/file/v2.1.0/schema.json",
    "proj": "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
    "raster": "https://stac-extensions.github.io/raster/v2.0.0/schema.json",
    "alternate": "https://stac-extensions.github.io/alternate-assets/v1.2.0/schema.json",
    "sci": "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
    "item_assets": "https://stac-extensions.github.io/item-assets/v1.0.0/schema.json",
    "contacts": "https://stac-extensions.github.io/contacts/v1.0.0/schema.json",
    "render": "https://stac-extensions.github.io/render/v2.0.0/schema.json",
}
COG = "image/tiff; application=geotiff; profile=cloud-optimized"
GEOTIFF = "image/tiff; application=geotiff"
MD5_MULTIHASH = "d50110"

DATA_DOI = "10.16904/envidat.228.v2.1"
DATA_CITATION = (
    "Karger, D.N., Conrad, O., Böhner, J., Kawohl, T., Kreft, H., Soria-Auza, R.W., "
    "Zimmermann, N.E., Linder, H.P. & Kessler, M. (2021) Climatologies at high resolution "
    "for the earth's land surface areas. EnviDat. https://doi.org/10.16904/envidat.228.v2.1")
PAPER = {"doi": "10.1038/sdata.2017.122", "citation": (
    "Karger, D.N., Conrad, O., Böhner, J., Kawohl, T., Kreft, H., Soria-Auza, R.W., "
    "Zimmermann, N.E., Linder, H.P. & Kessler, M. (2017) Climatologies at high resolution "
    "for the earth's land surface areas. Scientific Data 4, 170122. "
    "https://doi.org/10.1038/sdata.2017.122")}
BIOCLIMPLUS = {"doi": "10.5194/essd-14-5573-2022", "citation": (
    "Brun, P., Zimmermann, N. E., Hari, C., Pellissier, L., & Karger, D. N. (2022) Global "
    "climate-related predictors at kilometer resolution for the past and future. Earth "
    "System Science Data 14(12), 5573-5603. https://doi.org/10.5194/essd-14-5573-2022")}
BIOCLIMPLUS_DATA = ("Brun, P., Zimmermann, N. E., Hari, C., Pellissier, L., Karger, D. N. "
                    "(2022). CHELSA-BIOCLIM+ A novel set of global climate-related predictors "
                    "at kilometre-resolution. EnviDat. https://www.doi.org/10.16904/envidat.332")

# ISIMIP3b GCMs as the technical specification's Table 3.2 lists them: the
# folder name, the institution, the ensemble member and the ISIMIP priority.
MODELS = {
    "GFDL-ESM4": ("NOAA Geophysical Fluid Dynamics Laboratory", "r1i1p1f1", 1),
    "UKESM1-0-LL": ("Met Office Hadley Centre", "r1i1p1f2", 2),
    "MPI-ESM1-2-HR": ("Max Planck Institute for Meteorology", "r1i1p1f1", 3),
    "IPSL-CM6A-LR": ("Institut Pierre Simon Laplace", "r1i1p1f1", 4),
    "MRI-ESM2-0": ("Meteorological Research Institute, Tsukuba", "r1i1p1f1", 5),
}
SCENARIOS = {"ssp126": "SSP1-RCP2.6", "ssp370": "SSP3-RCP7", "ssp585": "SSP5-RCP8.5"}

COLLECTIONS = {
    "monthly-climatologies": {
        "title": "CHELSA V2.1 monthly climatologies (observed)",
        "short": "Monthly climatologies",
    },
    "bioclim": {
        "title": "CHELSA V2.1 bioclimatic and derived variables (observed)",
        "short": "Bioclim and derived variables",
    },
    "cmip6": {
        "title": "CHELSA V2.1 CMIP6 futures (ISIMIP3b, 2011-2100)",
        "short": "CMIP6 futures",
    },
}
FLAT_LIMIT = 20  # PORTO-CORE-078: group twenty or more children
MONTH_RE = re.compile(r"_(\d{2})_\d{4}-\d{4}_V\.?[\d.]+\.tif$")
MEMBER_RE = re.compile(r"_(r\d+i\d+p\d+f\d+)_")
VERSION_RE = re.compile(r"_V\.?(\d+(?:\.\d+)*)\.tif$")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


# ---------------------------------------------------------------- helpers

def multihash(md5_hex: str) -> str:
    return MD5_MULTIHASH + md5_hex


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def browser(rel_json: str) -> str:
    return BROWSER + f"{PUBLIC}/{rel_json}".removeprefix("https://")


def nav_links(rel_json: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser(rel_json), "type": "text/html",
         "title": "Open in the data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": f"{REPO}/issues", "type": "text/html",
         "title": "Report a problem"},
        {"rel": "about", "href": HOSTING, "type": "text/html",
         "title": "Hosting repository on Source Cooperative"},
    ]


def nav_line(rel_json: str) -> str:
    return (f"[Open in data browser]({browser(rel_json)}) · [Source repository]({REPO}) · "
            f"[Report a problem]({REPO}/issues) · [Hosting repository]({HOSTING})")


def doc_links(readme: str = "README", agents: str = "Agent guide") -> list[dict]:
    return [
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": readme},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": agents},
    ]


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n")


def dump(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def fmt_int(n: int) -> str:
    return f"{n:,}"


def slug(text: str) -> str:
    return text.lower()


def period_bounds(period: str) -> tuple[str, str]:
    start, end = period.split("-")
    return f"{start}-01-01T00:00:00Z", f"{end}-12-31T23:59:59Z"


def clean_number(v):
    """Round header floats (0.1 stored as 0.10000000149) to what CHELSA meant."""
    if v is None:
        return None
    r = round(float(v), 6)
    return int(r) if r == int(r) and abs(r) < 1e15 else r


# ---------------------------------------------------------------- the files

class File:
    """One upstream GeoTIFF, parsed from its key and its header."""

    def __init__(self, key: str, meta: dict):
        self.key = key
        self.meta = meta
        parts = key.split("/")
        # chelsa/global/<kind>/<var>/<period>/[<MODEL>/<ssp>/]<name>.tif
        self.kind, self.var, self.period = parts[2], parts[3], parts[4]
        self.model = parts[5] if len(parts) == 8 else None
        self.ssp = parts[6] if len(parts) == 8 else None
        self.name = parts[-1]
        m = MONTH_RE.search(self.name) if self.kind == "climatologies" else None
        self.month = int(m.group(1)) if m else None
        mm = MEMBER_RE.search(self.name)
        # Only the monthly filenames name a member; the bioclim ones do not, and
        # the specification's member for UKESM1-0-LL (r1i1p1f2) differs from the
        # monthly filenames' (r1i1p1f1), so nothing is inferred.
        self.member = mm.group(1) if mm else None
        vm = VERSION_RE.search(self.name)
        self.version = vm.group(1) if vm else None
        self.header = meta.get("header") or {}

    @property
    def collection(self) -> str:
        if self.model:
            return "cmip6"
        return "monthly-climatologies" if self.kind == "climatologies" else "bioclim"

    @property
    def item_id(self) -> str:
        bits = [self.var, self.period]
        if self.model:
            bits += [slug(self.model), self.ssp]
        return "-".join(bits)

    @property
    def href(self) -> str:
        return f"{HTTPS}/{self.key}"

    @property
    def is_cog(self) -> bool:
        return self.header.get("layout") == "COG"

    @property
    def asset_key(self) -> str:
        return f"month-{self.month:02d}" if self.month else "data"


def parse_files(state: dict) -> list[File]:
    """The files the build catalogs: those with an MD5 and a header.

    A file the sync has not hashed yet (its per-run budget ran out) is left
    out until a later run hashes it.
    """
    out = []
    for key, meta in state["files"].items():
        if not meta.get("md5") or not meta.get("header"):
            continue
        out.append(File(key, meta))
    return out


def key_problem(key: str) -> str | None:
    """Why a listed key does not fit the layout the generator knows, if it does not.

    An unknown layout is an error, not a silent skip: the file would drop out
    of the catalog and of the completeness gate together.
    """
    parts = key.split("/")
    if len(parts) not in (6, 8) or parts[:2] != ["chelsa", "global"] \
            or parts[2] not in ("climatologies", "bioclim"):
        return f"{key}: an unknown path layout; teach build_catalog.File about it"
    if not re.fullmatch(r"\d{4}-\d{4}", parts[4]):
        return f"{key}: the period folder {parts[4]!r} is not YYYY-YYYY"
    f = File(key, {})
    if f.kind == "climatologies" and f.month is None:
        return f"{key}: a monthly file with no month in its name"
    if f.version is None:
        return f"{key}: no version in the file name"
    return None


def grid_bbox(h: dict) -> list[float]:
    a, _b, c, _d, e, f = h["transform"]
    rows, cols = h["shape"]
    west, north = c, f
    east, south = c + a * cols, f + e * rows
    # The grid's outer pixel edges overhang the poles and the antimeridian by
    # half an arc-second (technical specification, section 4): clamp.
    return [round(max(west, -180.0), 6), round(max(south, -90.0), 6),
            round(min(east, 180.0), 6), round(min(north, 90.0), 6)]


# ---------------------------------------------------------------- variables

class Variables:
    def __init__(self, files: list[File]):
        doc = json.loads((ROOT / "tools" / "variables.json").read_text())
        self.sources = doc["_sources"]
        self.notes = doc["variables"]
        # Display ranges and ramps measured by tools/render_ranges.py.
        path = ROOT / "tools" / "renders.json"
        self.renders = json.loads(path.read_text()) if path.exists() else {}
        self.by_var: dict[str, list[File]] = defaultdict(list)
        for f in files:
            self.by_var[f.var].append(f)

    def header_tags(self, var: str) -> dict:
        """Tags of the variable's observed file, else its first future file."""
        files = sorted(self.by_var[var], key=lambda f: (f.model is not None, f.key))
        return files[0].header.get("tags", {}) if files else {}

    def long_name(self, var: str) -> str:
        if var == "swb":
            return "Site water balance"
        t = self.header_tags(var)
        name = t.get("variable_long_name")
        if name:
            return name
        if t.get("variable"):
            return t["variable"].replace("_", " ").capitalize()
        return var

    def unit(self, var: str) -> str | None:
        if var == "swb":
            return None
        return self.header_tags(var).get("variable_unit")

    def definition(self, var: str) -> tuple[str | None, str | None]:
        n = self.notes.get(var, {})
        src = self.sources.get(n.get("source", "header"), {})
        return n.get("definition"), src.get("url")

    def quirk(self, var: str) -> str | None:
        return self.notes.get(var, {}).get("quirk")

    def spec_mismatch(self, var: str, scale, offset, unit) -> str | None:
        """Where the header's scale, offset or unit differ from the spec table."""
        n = self.notes.get(var, {})
        if n.get("source") != "spec":
            return None
        diffs = []
        if "spec_scale" in n and scale is not None and abs(n["spec_scale"] - scale) > 1e-9:
            diffs.append(f"scale {n['spec_scale']} in the specification, {scale} in the file")
        if "spec_offset" in n and offset is not None and abs(n["spec_offset"] - offset) > 1e-9:
            diffs.append(f"offset {n['spec_offset']} in the specification, {offset} in the file")
        # Units are compared only where the difference changes a number (kelvin
        # against degrees Celsius); "kg m-2" against "kg m-2 month-1" is notation.
        if unit and {n.get("spec_unit"), unit} == {"°C", "K"}:
            diffs.append(f"unit {n['spec_unit']} in the specification, {unit} in the file")
        return "; ".join(diffs) or None

    def defined_by(self, var: str) -> str:
        n = self.notes.get(var, {})
        return n.get("source", "header")


# ---------------------------------------------------------------- items

def asset_for(f: File, v: Variables, converted: dict | None = None, depth: int = 0) -> dict:
    """The data asset of one file: the upstream COG, or this mirror's COG copy."""
    h = f.header
    scale, offset = clean_number(h.get("scale")), clean_number(h.get("offset"))
    unit = v.unit(f.var)
    when = MONTHS[f.month - 1] if f.month else None
    title = v.long_name(f.var) + (f", {when}" if when else "")
    desc = (f"CHELSA's GeoTIFF, linked in place on the SWITCH object store. "
            f"Physical value = stored value x {scale} + {offset}"
            + (f", in {unit}" if unit else "") + f"; {clean_number(h.get('nodata'))} is nodata.")
    if not f.is_cog:
        if not converted or converted.get("etag") != f.meta["etag"] \
                or converted.get("source_md5") != f.meta["md5"]:
            raise SystemExit(f"{f.key} is not a COG and has no converted copy; "
                             "run tools/convert_cogs.py")
        desc = (desc.replace("CHELSA's GeoTIFF, linked in place on the SWITCH object store",
                             "This mirror's lossless COG copy of CHELSA's GeoTIFF, which is "
                             "striped with no overviews (the `source` asset)")
                + " Every pixel, the data type, nodata, scale and offset equal the source's.")
        return {
            # Relative, so validators read the local copy; items.parquet gets
            # the absolute URL (absolute_links).
            "href": "../" * depth + converted["path"].split("/", 1)[1],
            "type": COG,
            "roles": ["data"],
            "title": title,
            "description": desc,
            "file:size": converted["size"],
            "file:checksum": multihash(converted["md5"]),
            "data_type": h.get("data_type"),
            "nodata": clean_number(h.get("nodata")),
            "raster:scale": scale,
            "raster:offset": offset,
            "raster:spatial_resolution": round(abs(h["transform"][0]) * 111320, 0),
            "proj:shape": h["shape"],
            "proj:transform": h["transform"],
            **({"unit": unit} if unit else {}),
        }
    asset = {
        "href": f.href,
        "type": COG,
        "roles": ["data"],
        "title": title,
        "description": desc,
        "file:size": f.meta["size"],
        "file:checksum": multihash(f.meta["md5"]),
        "alternate:name": "HTTPS",
        "alternate": {"s3": {"href": f"s3://{BUCKET}/{f.key}",
                             "alternate:name": f"S3 (anonymous, endpoint {ENDPOINT})"}},
        "data_type": h.get("data_type"),
        "nodata": clean_number(h.get("nodata")),
        "raster:scale": scale,
        "raster:offset": offset,
        "raster:spatial_resolution": round(abs(h["transform"][0]) * 111320, 0),
        "proj:shape": h["shape"],
        "proj:transform": h["transform"],
    }
    if unit:
        asset["unit"] = unit
    if f.month:
        asset["chelsa:month"] = f.month
    return asset


def source_asset(f: File) -> dict:
    return {
        "href": f.href,
        "type": GEOTIFF,
        "roles": ["source"],
        "title": "CHELSA's original GeoTIFF (striped, no overviews), linked in place",
        "description": "The file the `data` asset was converted from, on WSL's SWITCH "
                       "object store. Same pixels; read the `data` asset instead.",
        "file:size": f.meta["size"],
        "file:checksum": multihash(f.meta["md5"]),
    }


def item_for(files: list[File], v: Variables, coll: str, depth: int,
             parent_title: str, converted: dict) -> dict:
    f0 = files[0]
    start, end = period_bounds(f0.period)
    bbox = grid_bbox(f0.header)
    w, s, e, n = bbox
    assets = {f.asset_key: asset_for(f, v, converted.get(f.key), depth)
              for f in sorted(files, key=lambda f: f.asset_key)}
    for f in files:
        if not f.is_cog:
            assets["source"] = source_asset(f)
    props = {
        "title": item_title(f0, v),
        "datetime": None,
        "start_datetime": start,
        "end_datetime": end,
        "proj:code": f0.header.get("crs") or "EPSG:4326",
        "chelsa:variable": f0.var,
        "chelsa:period": f0.period,
        "chelsa:version": f0.version,
        "chelsa:source_updated": max(f.meta["last_modified"] for f in files),
    }
    if f0.model:
        props.update({
            "chelsa:model": f0.model,
            "chelsa:scenario": f0.ssp,
        })
        if f0.member:
            props["chelsa:ensemble_member"] = f0.member
    renders = item_renders(f0, v, [k for k in assets if k != "source"])
    exts = [PORTOLAN_SCHEMA, EXT["proj"], EXT["file"], EXT["raster"], EXT["alternate"]]
    if renders:
        props["renders"] = renders
        exts.append(EXT["render"])
    up = "../" * depth
    links = [
        {"rel": "root", "href": up + "../catalog.json", "type": "application/json",
         "title": "CHELSA V2.1 climatologies"},
        {"rel": "parent", "href": "../catalog.json" if depth > 1 else "../collection.json",
         "type": "application/json", "title": parent_title},
        {"rel": "collection", "href": up + "collection.json", "type": "application/json",
         "title": COLLECTIONS[coll]["title"]},
        {"rel": "license", "href": LICENSE_URL, "type": "text/html",
         "title": "CC0 1.0 Universal"},
    ]
    return {
        "type": "Feature",
        "stac_version": "1.1.0",
        "stac_extensions": exts,
        "id": f0.item_id,
        "collection": coll,
        "bbox": bbox,
        "geometry": {"type": "Polygon", "coordinates": [[
            [w, s], [e, s], [e, n], [w, n], [w, s]]]},
        "properties": props,
        "links": links,
        "assets": assets,
    }


def item_renders(f0: File, v: Variables, keys: list[str]) -> dict | None:
    """The item's renders: the variable's ramp over its measured range
    (tools/renders.json), one single-band render per asset (a render's
    `assets` are combined into one image, so twelve months in one render
    would ask for a 12-band composite). `default` draws the July month, or
    the only asset. portolan-browser draws a uint16 or float COG only
    through a render."""
    r = v.renders.get(f0.var)
    if not r or not keys:
        return None
    lo, hi = r["rescale"]
    basis = r.get("basis", "2nd to 98th percentile")
    # A data-type maximum that fills the grid in place of the declared nodata
    # (gsp) is what the render must leave transparent.
    nodata = r.get("fill", clean_number(f0.header.get("nodata")))

    def one(key: str, label: str) -> dict:
        out = {"title": f"{v.long_name(f0.var)}{label} ({r['colormap_name']}, {basis})",
               "assets": [key], "colormap_name": r["colormap_name"], "rescale": [[lo, hi]]}
        if nodata is not None:
            out["nodata"] = clean_number(nodata)
        return out

    keys = sorted(keys)
    if len(keys) == 1:
        return {"default": one(keys[0], "")}
    first = "month-07" if "month-07" in keys else keys[0]
    renders = {"default": one(first, f", {first}")}
    renders.update({k: one(k, f", {k}") for k in keys})
    return renders


def item_title(f: File, v: Variables) -> str:
    t = f"{v.long_name(f.var)} ({f.var}), {f.period}"
    if f.model:
        t += f", {f.model} {SCENARIOS.get(f.ssp, f.ssp)}"
    return t


# ---------------------------------------------------------------- tree layout

def layout(coll: str, files: list[File]) -> dict[tuple, list[list[File]]]:
    """Group a collection's files into items, and items into folders.

    Returns {folder path tuple: [item file lists]}. An item is one file, or
    the twelve monthly files of one variable, period, model and scenario.
    Folders follow the publisher's bucket layout: bioclim by variable, CMIP6
    by variable then period. The observed monthly climatologies stay flat
    while they hold fewer than twenty items.
    """
    items: dict[str, list[File]] = defaultdict(list)
    for f in files:
        items[f.item_id].append(f)
    groups: dict[tuple, list[list[File]]] = defaultdict(list)
    for iid in sorted(items):
        fs = items[iid]
        f0 = fs[0]
        if coll == "cmip6":
            path = (f0.var, f0.period)
        elif coll == "bioclim":
            path = (f0.var,)
        else:
            path = ()
        groups[path].append(sorted(fs, key=lambda f: f.asset_key))
    if coll == "monthly-climatologies" and len(groups.get((), [])) >= FLAT_LIMIT:
        regrouped: dict[tuple, list[list[File]]] = defaultdict(list)
        for fs in groups[()]:
            regrouped[(fs[0].var,)].append(fs)
        groups = regrouped
    return dict(groups)


# ---------------------------------------------------------------- overviews

def overview_assets(coll: str, state: dict) -> dict:
    out = {}
    for d in ov_defs.for_collection(coll):
        rec = state.get("overviews", {}).get(f"{coll}/{d['name']}")
        if not rec:
            continue
        w, s, e, n = rec["bbox"]
        h, wd = rec["shape"]
        out[f"overview-{d['name']}"] = {
            "href": f"./overview-{d['name']}.tif",
            "type": COG,
            "roles": ["overview", "visual"],
            "title": f"Overview: {d['title']}",
            "description": (
                f"{d['description']} Read from CHELSA's own internal overviews at "
                f"1/{round(1 / rec['resolution'])} degree, classed and coloured ("
                f"{d['legend']}; land only, transparent elsewhere) and stored as an 8-bit "
                "RGBA COG for maps. It is a picture of the data: read values from the "
                "linked items. Built by `tools/make_overview.py`."),
            "file:size": rec["size"],
            "file:checksum": multihash(rec["md5"]),
            "start_datetime": min(period_bounds(k.split("/")[4])[0] for k in d["sources"]),
            "end_datetime": max(period_bounds(k.split("/")[4])[1] for k in d["sources"]),
            "proj:code": "EPSG:4326",
            "proj:shape": [h, wd],
            "proj:transform": [(e - w) / wd, 0, w, 0, -(n - s) / h, n],
            "bands": [{"name": n, "data_type": "uint8"} for n in ("red", "green", "blue",
                                                                    "alpha")],
            "chelsa:legend": [{"color": f"#{k['color_hint']}", "label": k["title"]}
                              for k in ov_defs.classes(d) if k["value"]],
            "chelsa:overview_sources": rec["sources"],
        }
    return out


def style_for(coll: str, d: dict) -> dict:
    return {
        "version": 8,
        "name": d["title"],
        "metadata": {"portolan:description": (
            f"{d['title']}, from the collection's RGBA overview COG ({d['legend']}). "
            "No data is transparent. Needs maplibre-cog-protocol for cog:// sources.")},
        "sources": {
            "basemap": {"type": "raster", "tileSize": 256,
                        "attribution": "Esri, HERE, Garmin, (c) OpenStreetMap contributors",
                        "tiles": ["https://services.arcgisonline.com/ArcGIS/rest/services/"
                                  "Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"]},
            "chelsa": {"type": "raster", "tileSize": 256,
                       "url": f"cog://{PUBLIC}/{coll}/overview-{d['name']}.tif",
                       "attribution": "CHELSA V2.1, Karger et al. (CC0)"},
        },
        "layers": [
            {"id": "basemap", "type": "raster", "source": "basemap"},
            {"id": "chelsa", "type": "raster", "source": "chelsa",
             "paint": {"raster-resampling": "nearest", "raster-opacity": 0.9}},
        ],
    }


# ---------------------------------------------------------------- collections

class Coll:
    """One collection's files, items and folders."""

    def __init__(self, cid: str, files: list[File], v: Variables, state: dict):
        self.id = cid
        self.meta = COLLECTIONS[cid]
        self.title = self.meta["title"]
        self.files = files
        self.v = v
        self.state = state
        self.groups = layout(cid, files)
        self.items = [fs for g in self.groups.values() for fs in g]
        self.vars = sorted({f.var for f in files}, key=var_order)
        self.periods = sorted({f.period for f in files})
        self.models = sorted({f.model for f in files if f.model},
                             key=lambda m: MODELS.get(m, ("", "", 99))[2])
        self.ssps = sorted({f.ssp for f in files if f.ssp})
        self.bytes = sum(f.meta["size"] for f in files)
        self.source_updated = max(f.meta["last_modified"] for f in files)
        self.start = period_bounds(self.periods[0])[0]
        self.end = period_bounds(self.periods[-1])[1]
        boxes = [grid_bbox(f.header) for f in files]
        self.bbox = [min(b[0] for b in boxes), min(b[1] for b in boxes),
                     max(b[2] for b in boxes), max(b[3] for b in boxes)]
        self.overviews = ov_defs.for_collection(cid)
        self.default = next((d for d in self.overviews if d["default"]), None)

    @property
    def items_url(self) -> str:
        return f"{PUBLIC}/{self.id}/items.parquet"


def var_order(var: str):
    m = re.match(r"([a-zA-Z]+)(\d*)(.*)", var)
    return (m.group(1).lower(), int(m.group(2)) if m.group(2) else -1, m.group(3))


def collection_desc(c: Coll) -> str:
    what = {
        "monthly-climatologies": (
            "Long-term monthly means for 1981-2010 from CHELSA V2.1: one map per calendar "
            "month of temperature (mean, minimum, maximum), precipitation, cloud cover, "
            "climate moisture index, relative humidity, potential evapotranspiration, "
            "shortwave radiation, wind speed and vapour pressure deficit, downscaled from "
            "ERA5 to 30 arc seconds (about 1 km)."),
        "bioclim": (
            "The 19 bioclimatic variables (bio01 to bio19) and CHELSA's derived variables "
            "(growing degree days, growing season, Köppen-Geiger classes, snow, net primary "
            "productivity, and the CHELSA-BIOCLIM+ monthly summaries), for 1981-2010 and, for "
            "the snowfall variables, also 1941-1970 and 1991-2020, at 30 arc seconds."),
        "cmip6": (
            "CHELSA V2.1 climate projections for 2011-2040, 2041-2070 and 2071-2100: the "
            "monthly climatologies of pr, tas, tasmax and tasmin and the bioclimatic and "
            "derived variables, from five bias-adjusted ISIMIP3b CMIP6 models under SSP1-2.6, "
            "SSP3-7.0 and SSP5-8.5, at 30 arc seconds."),
    }[c.id]
    what += grid_exceptions(c)
    conv = sorted({f.var for f in c.files if not f.is_cog})
    copied = ("nothing is copied" if not conv else
              "nothing is copied except a lossless COG copy of "
              + ", ".join(f"`{v}`" for v in conv)
              + ", which is not cloud-optimized upstream")
    return (f"{what} Each item links CHELSA's GeoTIFFs in place on WSL's public SWITCH object "
            f"store; {copied}. `items.parquet` indexes every item. Read the "
            "[agent guide](AGENTS.md) before you query: the stored integers need the scale "
            "and offset on each asset.")


def item_assets_for(c: Coll) -> dict:
    out = {}
    if any(f.month for f in c.files):
        for m in range(1, 13):
            out[f"month-{m:02d}"] = {"type": COG, "roles": ["data"],
                                     "title": f"Climatology for {MONTHS[m - 1]}"}
    if any(not f.month for f in c.files):
        out["data"] = {"type": COG, "roles": ["data"], "title": "The variable's GeoTIFF"}
    return out


def collection_for(c: Coll, colls: list[Coll], thumb: Path) -> dict:
    assets = {
        "items": {
            "href": "./items.parquet",
            "type": "application/vnd.apache.parquet",
            "roles": ["collection-mirror"],
            "title": "Item index (stac-geoparquet)",
            "description": "Every item of this collection, one row per item. Query this "
                           "rather than crawling the item JSON.",
        },
    }
    assets.update(overview_assets(c.id, c.state))
    for d in c.overviews:
        assets[f"style-{d['name']}"] = {
            "href": f"./styles/{d['name']}.json",
            "type": "application/vnd.mapbox.style+json",
            "roles": ["style", "default"] if d["default"] else ["style"],
            "title": d["title"],
            "description": f"MapLibre style over overview-{d['name']}.tif ({d['legend']}).",
        }
    if thumb.exists():
        assets["thumbnail"] = {
            "href": "./thumbnail.png", "type": "image/png", "roles": ["thumbnail"],
            "title": "Thumbnail",
            "description": f"{c.default['frame'][3]}: {c.default['title'].lower()}, over Esri "
                           "World Light Gray. Rendered by tools/make_thumbnail.py.",
            "file:size": thumb.stat().st_size,
            "file:checksum": multihash(md5_file(thumb)),
        }
    links = [
        {"rel": "root", "href": "../catalog.json", "type": "application/json",
         "title": "CHELSA V2.1 climatologies"},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json",
         "title": "CHELSA V2.1 climatologies"},
        *doc_links("Collection README", "Collection agent guide"),
        {"rel": "license", "href": LICENSE_URL, "type": "text/html",
         "title": "CC0 1.0 Universal"},
        {"rel": "via", "href": ENVIDAT, "type": "text/html",
         "title": "CHELSA climatologies on EnviDat (WSL)"},
        {"rel": "via", "href": ENVIBROWSER + {"monthly-climatologies": "climatologies/",
                                              "bioclim": "bioclim/",
                                              "cmip6": "climatologies/"}[c.id],
         "type": "text/html", "title": "The source folder in WSL's EnviCloud browser"},
        {"rel": "cite-as", "href": f"https://doi.org/{DATA_DOI}", "type": "text/html",
         "title": "CHELSA V2.1 dataset DOI (EnviDat)"},
        {"rel": "describedby", "href": SPEC_PDF, "type": "application/pdf",
         "title": "CHELSA V2.1 technical specification (PDF, document version 1.2): "
                  "variable names, units, scale and offset, grid and file naming"},
    ]
    if c.id == "bioclim":
        links.append({"rel": "describedby", "href": BIOCLIM_PAGE, "type": "text/html",
                      "title": "CHELSA-bioclim V2.1 variable table (chelsa-climate.org)"})
    if c.id == "cmip6":
        links.append({"rel": "describedby", "href": ISIMIP, "type": "application/pdf",
                      "title": "ISIMIP3b bias adjustment fact sheet (model selection)"})
    if c.id in ("cmip6", "bioclim") or c.groups.keys() != {()}:
        for path in sorted({p[:1] for p in c.groups if p}, key=lambda p: var_order(p[0])):
            n = sum(len(g) for k, g in c.groups.items() if k[:1] == path)
            links.append({"rel": "child", "href": f"./{path[0]}/catalog.json",
                          "type": "application/json",
                          "title": f"{path[0]}: {c.v.long_name(path[0])} ({n} items)"})
    for fs in c.groups.get((), []):
        f0 = fs[0]
        links.append({"rel": "item", "href": f"./{f0.item_id}/{f0.item_id}.json",
                      "type": "application/geo+json", "title": item_title(f0, c.v)})
    for o in colls:
        if o.id != c.id:
            links.append({"rel": "related", "href": f"../{o.id}/collection.json",
                          "type": "application/json", "title": o.title})
    links += nav_links(f"{c.id}/collection.json")
    publications = [PAPER] + ([BIOCLIMPLUS] if c.id in ("bioclim", "monthly-climatologies")
                              else [])
    summaries = {
        "chelsa:variable": c.vars,
        "chelsa:period": c.periods,
        "proj:code": sorted({f.header.get("crs") or "EPSG:4326" for f in c.files}),
    }
    if c.models:
        summaries["chelsa:model"] = c.models
        summaries["chelsa:scenario"] = c.ssps
    coll = {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA, EXT["item_assets"],
                            EXT["file"], EXT["proj"], EXT["sci"], EXT["contacts"]],
        "id": c.id,
        "title": c.title,
        "description": collection_desc(c),
        "keywords": ["climate", "climatology", "CHELSA", "WSL", "downscaling", "1 km",
                     "30 arc seconds", "global", "temperature", "precipitation"]
        + {"monthly-climatologies": ["ERA5", "monthly", "1981-2010"],
           "bioclim": ["bioclim", "BIOCLIM+", "species distribution modelling", "1981-2010"],
           "cmip6": ["CMIP6", "ISIMIP3b", "SSP", "climate projections", "climate change"]}[c.id],
        "license": "CC0-1.0",
        "providers": [
            {"name": "Swiss Federal Institute for Forest, Snow and Landscape Research WSL",
             "roles": ["producer", "licensor"], "url": CHELSA_SITE,
             "description": "Produces CHELSA (Karger et al.), publishes it under CC0 on "
                            "EnviDat, and serves the GeoTIFFs from the chelsa02 bucket on "
                            "the SWITCH object store."},
            {"name": "Portolan Mirrors", "roles": ["host"], "url": HOSTING, "email": CONTACT,
             "description": "Maintains this mirror's STAC items, item index, overviews and "
                            "documentation. The GeoTIFFs stay in WSL's bucket."},
        ],
        "contacts": [{"name": "Portolan Mirrors", "organization": "Portolan Mirrors",
                      "roles": ["maintainer"], "emails": [{"value": CONTACT}]}],
        "extent": {"spatial": {"bbox": [c.bbox]},
                   "temporal": {"interval": [[c.start, c.end]]}},
        "updated": c.state["synced"],
        "chelsa:source_updated": c.source_updated,
        "sci:doi": DATA_DOI,
        "sci:citation": DATA_CITATION,
        "sci:publications": publications,
        "summaries": summaries,
        "item_assets": item_assets_for(c),
        "links": links,
        "assets": assets,
    }
    return coll


# ---------------------------------------------------------------- docs

def var_table(c: Coll) -> str:
    rows = ["| Variable | Name (from the file) | Unit (from the file) | Scale | Offset | "
            "Type, nodata | Defined by |",
            "|---|---|---|---:|---:|---|---|"]
    for var in c.vars:
        f = next(x for x in sorted(c.files, key=lambda x: x.key) if x.var == var)
        h = f.header
        src = c.v.defined_by(var)
        cite = {"spec": "[Technical specification][spec]",
                "bioclimplus": "[Brun et al. 2022][brun]",
                "header": "File header only"}[src]
        rows.append(f"| `{var}` | {c.v.long_name(var)} | {c.v.unit(var) or 'not stated'} | "
                    f"{clean_number(h.get('scale'))} | {clean_number(h.get('offset'))} | "
                    f"{h.get('data_type')}, {clean_number(h.get('nodata'))} | {cite} |")
    return "\n".join(rows)


def var_notes(c: Coll) -> list[str]:
    """Spec mismatches, one bullet per distinct mismatch, then per-variable quirks."""
    mismatches, quirks = defaultdict(list), []
    for var in c.vars:
        f = next(x for x in sorted(c.files, key=lambda x: x.key) if x.var == var)
        mism = c.v.spec_mismatch(var, clean_number(f.header.get("scale")),
                                 clean_number(f.header.get("offset")), c.v.unit(var))
        if mism:
            mismatches[mism].append(var)
        q = c.v.quirk(var)
        if q:
            quirks.append(f"- `{var}`: {q}")
    out = [f"- {', '.join(f'`{v}`' for v in vs)}: the file and the technical specification "
           f"disagree ({m}). The file's own scale and offset give the physical value; use them."
           for m, vs in mismatches.items()]
    return out + quirks


def definitions(c: Coll) -> list[str]:
    out, summaries = [], defaultdict(list)
    for var in c.vars:
        base = c.v.notes.get(var, {}).get("summary_of")
        if base:
            summaries[base].append(var)
            continue
        d, _ = c.v.definition(var)
        if d:
            if c.models:
                d = re.sub(r"from (hourly |daily )?ERA5( data)?",
                           "from the bias-adjusted, downscaled CMIP6 model output", d)
            out.append(f"- `{var}`: {d}")
    for base, members in sorted(summaries.items()):
        d, _ = c.v.definition(base)
        out.append(f"- {', '.join(f'`{m}`' for m in members)}: the annual maximum, mean, "
                   f"minimum and range of the monthly `{base}` climatology (Brun et al. 2022: "
                   "the climatologies include \"annual ranges and extrema\"). "
                   f"`{base}`: {d}")
    return out


def counts_line(c: Coll) -> str:
    n_files, n_items = len(c.files), len(c.items)
    return (f"{fmt_int(n_items)} items over {fmt_int(n_files)} GeoTIFFs "
            f"({c.bytes / 1e9:,.0f} GB in WSL's bucket), generated from the bucket listing.")


POINT = (8.5417, 47.3769, "Zurich")


def quickstart(c: Coll) -> list[str]:
    if c.id == "bioclim":
        iid, akey, what = "bio01-1981-2010", "data", "bio01 (mean annual air temperature, °C)"
    elif c.id == "monthly-climatologies":
        iid, akey, what = "tas-1981-2010", "month-07", "July tas (mean daily air temperature, K)"
    else:
        iid, akey, what = ("bio01-2071-2100-gfdl-esm4-ssp585", "data",
                           "bio01 for 2071-2100, GFDL-ESM4, SSP5-8.5 (°C)")
    lon, lat, place = POINT
    return [
        f"Read {what} at a point ({place}). The value the catalog's `raster:scale` and "
        "`raster:offset` give must equal the value GDAL computes from the GeoTIFF's own header:",
        "",
        "```python",
        "import duckdb, rasterio",
        "row = duckdb.sql(\"\"\"",
        f"    SELECT assets.\"{akey}\".href, assets.\"{akey}\".\"raster:scale\",",
        f"           assets.\"{akey}\".\"raster:offset\"",
        f"    FROM read_parquet('{c.items_url}')",
        f"    WHERE id = '{iid}'\"\"\").fetchall()[0]",
        "href, scale, offset = row",
        "with rasterio.open(href) as ds:",
        f"    raw = int(next(ds.sample([({lon}, {lat})]))[0])",
        "    from_header = raw * ds.scales[0] + ds.offsets[0]",
        "from_catalog = raw * scale + offset",
        "assert abs(from_catalog - from_header) < 1e-6, (from_catalog, from_header)",
        "print(href.rsplit('/', 1)[-1], raw, round(from_catalog, 2))",
        "```",
    ]


def grid_exceptions(c: Coll) -> str:
    """The variables whose grid is not the main 43200 x 20880 one, from the headers."""
    odd = defaultdict(set)
    for f in c.files:
        if f.header["shape"] != [20880, 43200]:
            a = f.header["transform"][0]
            odd[(tuple(f.header["shape"]), round(a, 6))].add(f.var)
    if not odd:
        return ""
    parts = [f"{', '.join(f'`{v}`' for v in sorted(vs))} ({rows[1]} x {rows[0]} pixels of "
             f"{res:g} degree)" for (rows, res), vs in sorted(odd.items())]
    return (" Not every file is on the 30 arc second grid: "
            + "; ".join(parts) + (" does" if len(parts) == 1 and "," not in parts[0]
                                  else " do") + " not align with the others. Resample onto one grid "
            "before you compare pixels.")


def legend_tables(c: Coll) -> list[str]:
    out = []
    for d in c.overviews:
        out += [f"`overview-{d['name']}`:", "", "| Colour | Class |", "|---|---|"]
        out += [f"| `#{k['color_hint']}` | {k['title']} |"
                for k in ov_defs.classes(d) if k["value"]]
        out.append("")
    return out


def collection_readme(c: Coll, colls: list[Coll]) -> str:
    lines = [
        f"# {c.title}",
        "",
        nav_line(f"{c.id}/collection.json"),
        "",
        collection_desc(c).replace("Read the [agent guide](AGENTS.md) before you query: ",
                                   "Read the [agent guide](AGENTS.md) before you query; "),
        "",
        "## About the data",
        "",
    ]
    if c.id == "monthly-climatologies":
        lines += [
            "CHELSA (Climatologies at high resolution for the earth's land surface areas) is "
            "made by Dirk N. Karger and colleagues at the Swiss Federal Institute for Forest, "
            "Snow and Landscape Research WSL. The technical specification describes it as "
            "\"downscaled model output temperature and precipitation estimates at a "
            "horizontal resolution of 30 arc sec\": the temperature algorithm \"is mainly "
            "based on statistical downscaling of atmospheric temperatures\", and the "
            "precipitation algorithm \"incorporates orographic predictors including wind "
            "fields, valley exposition, and boundary layer height, with a subsequent bias "
            f"correction\" ([specification, section 1]({SPEC_PDF})). Version 2 is forced by "
            "ERA5 instead of ERA-Interim and corrects precipitation for gauge undercatch "
            "(section 6).",
            "",
            "Each item is one variable for 1981-2010, with one asset per calendar month "
            "(`month-01` to `month-12`). A month's map is the mean over the 30 years of that "
            "month. clt, cmi, hurs, pet, rsds, sfcWind and vpd come from CHELSA-BIOCLIM+ "
            f"([Brun et al. 2022]({'https://doi.org/' + BIOCLIMPLUS['doi']})).",
        ]
    elif c.id == "bioclim":
        lines += [
            "The bioclimatic variables summarise the annual cycle of temperature and "
            "precipitation in the form species distribution models use (the WorldClim "
            "definitions, as CHELSA's technical specification gives them). The growing "
            "season variables follow the TREELIM model, and the CHELSA-BIOCLIM+ variables "
            f"([Brun et al. 2022]({'https://doi.org/' + BIOCLIMPLUS['doi']})) add the annual "
            "maximum, minimum, mean and range of the monthly cloud cover, climate moisture "
            "index, humidity, evapotranspiration, radiation, wind and vapour pressure "
            "deficit, and the site water balance. Each item is one variable for one period.",
            "",
            "The snowfall variables `esd`, `hsd`, `mds` and `sfd` were added to the bucket in "
            "December 2026 for three periods. CHELSA publishes no definition for them yet "
            "(see Known limitations).",
        ]
    else:
        lines += [
            "CHELSA downscales a selection of bias-adjusted CMIP6 models rather than every "
            "model and scenario. The selection \"follows the models given for the "
            "Intersectoral Impact Model Intercomparion Project (ISIMIP)\" and the models "
            "\"have been bias corrected using a trend-preserving bias correction following "
            f"(Lange 2019)\" ([specification, section 2.1]({SPEC_PDF})).",
            "",
            "| Model | Institution | Member (specification) | Member (monthly filenames) "
            "| ISIMIP3b priority |",
            "|---|---|---|---|---:|",
            *[f"| {m} | {MODELS[m][0]} | {MODELS[m][1]} | "
              f"{', '.join(sorted({f.member for f in c.files if f.model == m and f.member})) or 'none'}"
              f" | {MODELS[m][2]} |" for m in c.models if m in MODELS],
            "",
            "Only the monthly filenames name an ensemble member, and items carry "
            "`chelsa:ensemble_member` only from a filename; the bioclim filenames name none. "
            "For UKESM1-0-LL the specification lists r1i1p1f2 and the monthly filenames "
            "r1i1p1f1. This mirror reports both and infers neither.",
            "",
            "Scenarios: " + ", ".join(f"`{s}` ({SCENARIOS.get(s, s)})" for s in c.ssps)
            + ". Periods: " + ", ".join(f"`{p}`" for p in c.periods) + ". Each item is one "
            "variable, period, model and scenario; the monthly variables carry twelve "
            "month assets, the others one `data` asset. Compare a future with the observed "
            "1981-2010 maps in the sibling collections.",
        ]
    lines += [
        "",
        counts_line(c),
        "",
        "## Variables",
        "",
        "Each value is stored as an integer (or float). Physical value = stored value x "
        "scale + offset. The scale and offset are in each GeoTIFF's header, which GDAL "
        "applies when asked (rasterio: `ds.scales`, `ds.offsets`), and on each asset as "
        "`raster:scale` and `raster:offset`. Names and units are the file's own "
        "`variable_long_name` and `variable_unit` tags.",
        "",
        var_table(c),
        "",
        f"[spec]: {SPEC_PDF}",
        f"[brun]: {c.v.sources['bioclimplus']['url']}",
        "",
        "Definitions, from the source the table names:",
        "",
        *(["The specification writes the definitions for the observed climatologies, "
           "computed from ERA5. In this collection each variable is the same quantity "
           "computed from the bias-adjusted, downscaled CMIP6 model named by "
           "`chelsa:model`, not from ERA5.", ""] if c.models else []),
        *definitions(c),
        "",
        "## Quickstart",
        "",
        *quickstart(c),
        "",
        "The item ids are `<variable>-<period>`" + ("-<model>-<scenario>" if c.models else "")
        + ": the variable keeps CHELSA's case (`sfcWind`)"
        + (", the model is lowercased (`mpi-esm1-2-hr`)" if c.models else "")
        + ". The [agent guide](AGENTS.md) has recipes for the item index, windows "
        "and comparisons.",
        "",
        "## Maps",
        "",
        *[f"- `overview-{d['name']}.tif`{' (default style and thumbnail)' if d['default'] else ''}"
          f": {d['title']}. {d['description']}" for d in c.overviews],
        "",
        "The overviews are classed RGBA pictures at 1/15 degree, masked to land with Natural "
        "Earth 1:50m polygons. Do not read values from them. Their colours:",
        "",
        *legend_tables(c),
        "## Known limitations",
        "",
        *limitations(c),
        "",
        "## Citation and license",
        "",
        "CC0 1.0: no rights reserved. WSL asks that CHELSA be cited as "
        f"([specification, page 2]({SPEC_PDF})):",
        "",
        f"- {PAPER['citation']}",
        f"- {DATA_CITATION}",
    ]
    if c.id in ("bioclim", "monthly-climatologies"):
        lines += ["", "The CHELSA-BIOCLIM+ variables are also cited, as CHELSA's "
                  f"[bioclim page]({BIOCLIM_PAGE}) gives them, as:", "",
                  f"- {BIOCLIMPLUS['citation']}", f"- {BIOCLIMPLUS_DATA}"]
    lines += ["", "## Provenance", "",
              f"Listed and hashed from `s3://{BUCKET}/chelsa/global/` on {ENDPOINT} "
              "(anonymous). Every asset's `file:checksum` is the MD5 of the object as a "
              "multihash (`d50110` + hex): from the ETag when the object was uploaded in one "
              "part, else from one streamed read. The mirror's sync job compares the bucket "
              "listing with that state weekly; see the "
              f"[source repository]({REPO}#how-this-mirror-stays-current)."]
    return "\n".join(lines)


def limitations(c: Coll) -> list[str]:
    out = [
        "- CHELSA is a land product, but the grids also hold values over the oceans. Treat "
        "values over the sea as filler, not as a marine climatology.",
    ]
    if c.id == "monthly-climatologies":
        out.append("- `clt` is on a coarser grid (0.025 degree, 14401 x 7201, to 90N) than "
                   "the other variables (1/120 degree, 43200 x 20880, to 84N).")
    if c.id == "cmip6":
        out.append("- The specification warns: \"Some of the models show spatial "
                   "interpolation artefacts from the statistical downscaling employed in "
                   "ISIMIP3b_BA. These artefacts are an effect of the statistical downscaling "
                   "in ISIMIP3b_BA, not from CHELSA, and therefore we cannot remove them.\" "
                   "The block edges in the warming overview are such artefacts.")
        out.append("- Five models and three scenarios are a sample, not the CMIP6 ensemble. "
                   "Average over models before you draw a conclusion from one of them.")
    out += var_notes(c)
    out.append("- WSL's bucket sends CORS headers (`Access-Control-Allow-Origin: *`) but "
               "exposes only `ETag` and `x-amz-request-id`, not `Content-Range`. GDAL and "
               "rasterio are unaffected.")
    return out


def nodata_line(c: Coll) -> str:
    by = defaultdict(set)
    for f in c.files:
        by[(f.header.get("data_type"), clean_number(f.header.get("nodata")))].add(f.var)
    parts = []
    for (dt, nd), vs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        names = sorted(vs, key=var_order)
        who = "most files" if len(by) > 1 and len(vs) == max(len(x) for x in by.values()) \
            else ", ".join(f"`{v}`" for v in names[:6]) + (" and others" if len(names) > 6 else "")
        parts.append(f"{nd} for {who} ({dt})")
    return "; ".join(parts)


def collection_agents(c: Coll, colls: list[Coll]) -> str:
    others = [o for o in colls if o.id != c.id]
    lines = [
        f"# Agent guide: {c.title}",
        "",
        "Read the [README](README.md) for the variables table, units and citation. This "
        "guide is about getting correct answers.",
        "",
        "## Find items",
        "",
        "Query the stac-geoparquet index, not the item JSON:",
        "",
        "```sql",
        "SELECT id, \"chelsa:variable\", \"chelsa:period\""
        + (", \"chelsa:model\", \"chelsa:scenario\"" if c.models else ""),
        f"FROM read_parquet('{c.items_url}')",
    ]
    if c.id == "cmip6":
        lines += ["WHERE \"chelsa:variable\" = 'bio12' AND \"chelsa:period\" = '2041-2070'",
                  "ORDER BY \"chelsa:scenario\", \"chelsa:model\";"]
    elif c.id == "bioclim":
        lines += ["WHERE \"chelsa:variable\" LIKE 'bio%'", "ORDER BY id;"]
    else:
        lines += ["ORDER BY id;"]
    lines += ["```", ""]
    if c.models:
        lines += [
            "All model results for one variable and scenario, with the August asset href, "
            "for an ensemble mean:",
            "",
            "```sql",
            "SELECT \"chelsa:model\", assets.\"month-08\".href AS href",
            f"FROM read_parquet('{c.items_url}')",
            "WHERE \"chelsa:variable\" = 'tas' AND \"chelsa:period\" = '2071-2100'",
            "  AND \"chelsa:scenario\" = 'ssp370'",
            "ORDER BY 1;",
            "```",
            "",
        ]
    lines += [
        "## Read pixels",
        "",
        "Every href is an HTTPS URL that GDAL reads with range requests. Read a window, "
        "never the whole 43200 x 20880 grid (about 1.8 GB as 16-bit integers):",
        "",
        "```python",
        "import duckdb, rasterio",
        "from rasterio.windows import from_bounds",
        f"href = duckdb.sql(\"\"\"SELECT assets.{'\"month-01\"' if c.id == 'monthly-climatologies' else 'data'}.href",
        f"    FROM read_parquet('{c.items_url}')",
        f"    WHERE id = '{ {'monthly-climatologies': 'pr-1981-2010', 'bioclim': 'bio12-1981-2010', 'cmip6': 'bio12-2071-2100-mpi-esm1-2-hr-ssp126'}[c.id] }'\"\"\").fetchall()[0][0]",
        "with rasterio.open(href) as ds:",
        "    win = from_bounds(5.9, 45.8, 10.5, 47.8, ds.transform)  # Switzerland",
        "    a = ds.read(1, window=win, masked=True) * ds.scales[0] + ds.offsets[0]",
        "print(a.shape, round(float(a.mean()), 1))",
        "```",
        "",
        "## Join keys",
        "",
        "- `chelsa:variable` and `chelsa:period` name a layer in every collection; "
        + ("`chelsa:model` (as in the folder names, e.g. `GFDL-ESM4`) and `chelsa:scenario` "
           "(`ssp126`, `ssp370`, `ssp585`) complete the key here." if c.models else
           "the CMIP6 collection adds `chelsa:model` and `chelsa:scenario`."),
        "- Every 30 arc second file shares one grid (origin -180.000139, 83.999861; pixel "
        "1/120 degree), so pixels align across variables, periods, models and collections "
        "with no resampling." + grid_exceptions(c),
        "",
        "## CRS",
        "",
        "EPSG:4326, pixel-is-area; weight by cos(latitude) before you average (see the "
        "[root guide](../AGENTS.md#crs)).",
        "",
        "## Quirks that produce silently wrong answers",
        "",
        "- The stored integers are not physical values. Apply `raster:scale` and "
        "`raster:offset`; numpy and DuckDB do not.",
        "- Nodata is per file (`nodata` on each asset): " + nodata_line(c)
        + ". Mask it before arithmetic.",
        *[line for line in limitations(c) if "kelvin" in line or "disagree" in line
          or "striped" in line],
        "",
        "## Related collections",
        "",
        *[f"- [{o.title}](../{o.id}/collection.json)" for o in others],
        "",
        "## Provenance",
        "",
        f"Items, sizes and MD5s come from the listing of `s3://{BUCKET}` on {ENDPOINT} and "
        "the GeoTIFF headers; `chelsa:source_updated` is the object's LastModified. The "
        "overviews come from `tools/make_overview.py` and record their sources' ETags in "
        "the published sync state.",
    ]
    return "\n".join(lines)


def group_docs(c: Coll, path: tuple, items: list[list[File]], sub: list[tuple]) -> tuple[str, str]:
    var = path[0]
    name = c.v.long_name(var)
    where = [f"\"chelsa:variable\" = '{var}'"]
    if len(path) > 1:
        where.append(f"\"chelsa:period\" = '{path[1]}'")
    label = f"{var}" + (f", {path[1]}" if len(path) > 1 else "")
    n = len(items) if items else sum(len(c.groups[p]) for p in sub)
    readme = "\n".join([
        f"# {c.title}: {label}",
        "",
        nav_line("/".join([c.id, *path, "catalog.json"])),
        "",
        f"{name} (`{var}`)" + (f" for {path[1]}" if len(path) > 1 else "")
        + f": {n} items. Units, scale and definitions are in the "
        "[collection README](" + "../" * len(path) + "README.md). Read the "
        "[agent guide](AGENTS.md) for the query that lists them.",
    ])
    agents = "\n".join([
        f"# Agent guide: {label}",
        "",
        "List this folder's items from the collection's index:",
        "",
        "```sql",
        "SELECT id",
        f"FROM read_parquet('{c.items_url}')",
        "WHERE " + " AND ".join(where),
        "ORDER BY id;",
        "```",
    ])
    return readme, agents


def group_catalog(c: Coll, path: tuple, items: list[list[File]], sub: list[tuple]) -> dict:
    up = "../" * len(path)
    var = path[0]
    label = f"{var}" + (f", {path[1]}" if len(path) > 1 else "")
    if sub:
        members = [{"rel": "child", "href": f"./{p[-1]}/catalog.json",
                    "type": "application/json",
                    "title": f"{var}, {p[-1]} ({len(c.groups[p])} items)"} for p in sub]
    else:
        members = [{"rel": "item", "href": f"./{fs[0].item_id}/{fs[0].item_id}.json",
                    "type": "application/geo+json", "title": item_title(fs[0], c.v)}
                   for fs in items]
    parent = ("../collection.json", c.title) if len(path) == 1 else \
        ("../catalog.json", f"{c.title}: {var}")
    n = len(items) if items else sum(len(c.groups[p]) for p in sub)
    return {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA],
        "id": "-".join([c.id, *path]).lower(),
        "title": f"{c.v.long_name(var)} ({label})",
        "description": (f"The {n} items of `{var}`" + (f" for {path[1]}" if len(path) > 1
                                                        else "")
                        + f" in {c.title}. Read the [agent guide](AGENTS.md) before you "
                        "query."),
        "updated": c.state["synced"],
        "links": [
            {"rel": "root", "href": up + "../catalog.json", "type": "application/json",
             "title": "CHELSA V2.1 climatologies"},
            {"rel": "parent", "href": parent[0], "type": "application/json",
             "title": parent[1]},
            *doc_links(),
            *members,
            *nav_links("/".join([c.id, *path, "catalog.json"])),
        ],
    }


def root_readme(colls: list[Coll]) -> str:
    rows = ["| Collection | Items | GeoTIFFs | Periods | Docs |", "|---|---:|---:|---|---|"]
    for c in colls:
        rows.append(f"| [{c.title}]({browser(c.id + '/collection.json')}) | "
                    f"{fmt_int(len(c.items))} | {fmt_int(len(c.files))} | "
                    f"{', '.join(c.periods)} | [README]({c.id}/README.md) · "
                    f"[agent guide]({c.id}/AGENTS.md) |")
    return "\n".join([
        "# CHELSA V2.1 climatologies",
        "",
        nav_line("catalog.json"),
        "",
        "[CHELSA](" + CHELSA_SITE + ") (Climatologies at high resolution for the earth's land "
        "surface areas) is a global climate dataset at 30 arc seconds, about 1 km, made by "
        "Dirk N. Karger and colleagues at the Swiss Federal Institute for Forest, Snow and "
        "Landscape Research WSL by downscaling the ERA5 reanalysis and, for the future, "
        "bias-adjusted CMIP6 models. It is free of use restrictions (CC0). This catalog is a Portolan mirror of version "
        "2.1, the current version: STAC items that link WSL's GeoTIFFs in place, item indexes, "
        "variable documentation and map overviews. No GeoTIFF is copied, except a lossless "
        "COG copy of each file that is not cloud-optimized upstream ("
        + (", ".join(sorted({f"`{f.var}`" for c in colls for f in c.files if not f.is_cog}))
           or "none") + ").",
        "",
        *rows,
        "",
        "Counts are generated from the bucket listing. The annual and monthly time series in "
        "the same bucket are not mirrored yet. Read the [agent guide](AGENTS.md) before you "
        "query.",
        "",
        "## License and citation",
        "",
        "[CC0 1.0](" + LICENSE_URL + "), from WSL ([EnviDat](" + ENVIDAT + ")). WSL asks for "
        "two citations, which each collection README gives in full: the paper (Karger et al. "
        "2017, Scientific Data, https://doi.org/10.1038/sdata.2017.122) and the dataset "
        "(https://doi.org/" + DATA_DOI + ").",
        "",
        "## Maintenance",
        "",
        "Built and kept current by the scripts in the [source repository](" + REPO + "). A "
        "weekly job lists WSL's bucket and republishes only when a GeoTIFF was added, "
        f"replaced or removed. Contact: [{CONTACT}](mailto:{CONTACT}).",
    ])


def root_agents(colls: list[Coll]) -> str:
    urls = ",\n    ".join(f"'{c.items_url}'" for c in colls)
    lon, lat, place = POINT
    return "\n".join([
        "# Agent guide: CHELSA V2.1 climatologies",
        "",
        f"The root is <{PUBLIC}/catalog.json>. Three collections: "
        + ", ".join(f"`{c.id}`" for c in colls) + ". Each has an `items.parquet` index; "
        "query it rather than crawling the item JSON.",
        "",
        "## One question across collections",
        "",
        f"Annual mean temperature (bio01) at {place}, observed and in every future. HTTPS has "
        "no listing, so name the indexes:",
        "",
        "```sql",
        "SELECT collection, id, assets.data.href AS href",
        f"FROM read_parquet([\n    {urls}\n], union_by_name = true)",
        "WHERE \"chelsa:variable\" = 'bio01'",
        "ORDER BY collection, id",
        "LIMIT 50;",
        "```",
        "",
        "Then read each href at the point with rasterio and apply the asset's "
        "`raster:scale` and `raster:offset`; the [bioclim README](bioclim/README.md) has "
        "the recipe, checked against the GeoTIFF's own header.",
        "",
        "## What to know first",
        "",
        "- Stored values are integers, except the float32 snowfall files: physical = stored "
        "x `raster:scale` + `raster:offset`, per asset. Compute in floating point.",
        "- Monthly temperatures are in kelvin; bioclim temperatures in °C.",
        "- Ocean cells hold values although CHELSA is a land product.",
        "- `chelsa:variable` + `chelsa:period` (+ `chelsa:model` + `chelsa:scenario` for "
        "futures) identify a layer, and all 30 arc second layers share one pixel grid.",
        "- WSL's bucket is read anonymously; no account is needed.",
        "",
        "## CRS",
        "",
        "EPSG:4326, pixel-is-area. On the main 30 arc second grid a pixel is 1/120 degree: "
        "about 0.93 km north-south everywhere, and 0.93 km x cos(latitude) east-west, so a "
        "pixel mean over a large area weights the poles too much. Weight by cos(latitude) "
        "or reproject to an equal-area CRS before you average or count. That grid's outer "
        "edges sit half an arc-second off whole degrees (specification, section 4). The "
        "cloud cover files (`clt` and its bioclim summaries) are on a 0.025 degree grid "
        "instead; each asset's `proj:shape` and `proj:transform` give its exact grid.",
        "",
        "## Structure",
        "",
        "Structural links are relative; the root carries an absolute `self` link. Rows of "
        "`items.parquet` carry absolute links, since a row has no folder. Bioclim items sit "
        "in one subcatalog per variable, CMIP6 items in variable and period subcatalogs, "
        "following WSL's folder layout.",
    ])


def root_catalog(colls: list[Coll]) -> dict:
    return {
        "type": "Catalog",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA],
        "id": "chelsa",
        "title": "CHELSA V2.1 climatologies",
        "description": (
            "A Portolan mirror of [CHELSA V2.1](" + ENVIDAT + ") from WSL: global 30 arc "
            "second (about 1 km) monthly climatologies and bioclimatic variables for "
            "1981-2010, and CMIP6 projections to 2100. The GeoTIFFs are linked in place. "
            "Read the [agent guide](AGENTS.md) before you query."),
        "updated": max(c.state["synced"] for c in colls),
        "links": [
            {"rel": "root", "href": "./catalog.json", "type": "application/json",
             "title": "CHELSA V2.1 climatologies"},
            {"rel": "self", "href": f"{PUBLIC}/catalog.json", "type": "application/json"},
            *doc_links("Catalog README", "Catalog agent guide"),
            *[{"rel": "child", "href": f"./{c.id}/collection.json", "type": "application/json",
               "title": c.title} for c in colls],
            *nav_links("catalog.json"),
            {"rel": "icon", "href": "./_assets/logo.png", "type": "image/png",
             "title": "Portolan Mirrors logo (the host's)"},
        ],
    }


# ---------------------------------------------------------------- build

def absolute_links(item: dict, rel_path: str) -> dict:
    """A copy of ``item`` for items.parquet: every link and href absolute, plus self."""
    base = f"{PUBLIC}/{rel_path}"
    row = dict(item)
    row["assets"] = {k: dict(a, href=urllib.parse.urljoin(base, a["href"]))
                     for k, a in item["assets"].items()}
    row["links"] = [{"rel": "self", "href": base, "type": "application/geo+json"}] + [
        dict(link, href=urllib.parse.urljoin(base, link["href"])) for link in item["links"]]
    return row


def download_published() -> None:
    url = f"{PUBLIC}/sync/upstream.json"
    try:
        data = urllib.request.urlopen(url, timeout=120).read()
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"{url}: HTTP {exc.code}") from exc
    state = json.loads(data)
    problems = state_problems(state)
    if problems:
        raise SystemExit(f"{url} is not a usable state: {problems[:5]}")
    STATE.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_bytes(data)


def stale_overview_records(state: dict) -> list[str]:
    """Overviews whose record does not match the current definition and sources.

    The overview's metadata (legend, sources, dates) comes from the current
    definition and its bytes from the record: they must describe one raster.
    """
    out = []
    for d in ov_defs.DEFS:
        ident = f"{d['collection']}/{d['name']}"
        rec = state.get("overviews", {}).get(ident)
        if rec is None:
            continue
        sources = {k: state["files"].get(k, {}).get("etag") for k in d["sources"]}
        if rec.get("definition") != ov_defs.definition_digest(d) or rec.get("sources") != sources:
            out.append(ident)
    return out


def stale_thumbnail_records(state: dict) -> list[str]:
    """Thumbnails not rendered from the current default overview, frame and
    renderer: the metadata would describe a picture of something else."""
    out = []
    for coll in sorted({d["collection"] for d in ov_defs.DEFS}):
        d = next(x for x in ov_defs.for_collection(coll) if x["default"])
        rec = state.get("overviews", {}).get(f"{coll}/{d['name']}")
        thumb = state.get("thumbnails", {}).get(coll)
        png = CATALOG / coll / "thumbnail.png"
        if not rec:
            if png.exists():
                out.append(f"{coll}/thumbnail (no record of its default overview)")
            continue
        if not isinstance(thumb, dict) or thumb.get("digest") != ov_defs.thumbnail_digest(
                d, rec["md5"]):
            out.append(f"{coll}/thumbnail")
        elif png.exists() and md5_file(png) != thumb.get("md5"):
            out.append(f"{coll}/thumbnail (thumbnail.png is not the recorded render)")
    return out


def state_problems(state) -> list[str]:
    out = []
    if not isinstance(state, dict) or not isinstance(state.get("files"), dict):
        return ["no files map"]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", str(state.get("synced"))):
        out.append("synced is not a whole-second UTC time")
    for key, m in state["files"].items():
        if not isinstance(m, dict):
            out.append(f"{key}: not an object")
            continue
        if "md5" in m and not re.fullmatch(r"[0-9a-f]{32}", str(m["md5"])):
            out.append(f"{key}: a malformed MD5")
        if not isinstance(m.get("size"), int) or m["size"] <= 0:
            out.append(f"{key}: bad size")
        h = m.get("header")
        if not isinstance(h, dict) or not h.get("shape") or not h.get("transform"):
            out.append(f"{key}: no header")
        problem = key_problem(key)
        if problem:
            out.append(problem)
        if len(out) > 20:
            break
    return out


def build(from_published: bool = False) -> list[Coll]:
    import rustac

    if from_published:
        download_published()
    state = json.loads(STATE_FILE.read_text())
    problems = state_problems(state)
    if problems:
        raise SystemExit(f"{STATE_FILE}: {problems[:5]} ... run tools/sync.py")
    stale = stale_overview_records(state) + stale_thumbnail_records(state)
    if stale:
        raise SystemExit("these overviews were built from other sources or another definition "
                         f"than tools/overviews.py now gives: {stale}; run tools/sync.py "
                         "(CI: the sync workflow with force) to rebuild them")
    files = parse_files(state)
    v = Variables(files)
    by_coll: dict[str, list[File]] = defaultdict(list)
    for f in files:
        by_coll[f.collection].append(f)
    colls = [Coll(cid, by_coll[cid], v, state) for cid in COLLECTIONS if by_coll.get(cid)]
    for c in colls:
        cdir = CATALOG / c.id
        for sub in cdir.iterdir() if cdir.exists() else []:
            if sub.is_dir() and sub.name not in ("styles", "cog"):
                shutil.rmtree(sub)
        rows = []
        tops = sorted({p[:1] for p in c.groups if p}, key=lambda p: var_order(p[0]))
        for top in tops:
            subs = sorted(p for p in c.groups if p[:1] == top and len(p) > 1)
            tdir = cdir / top[0]
            dump(tdir / "catalog.json", group_catalog(c, top, c.groups.get(top, []), subs))
            for name, text in zip(("README.md", "AGENTS.md"),
                                  group_docs(c, top, c.groups.get(top, []), subs)):
                write_text(tdir / name, text)
            for p in subs:
                pdir = cdir.joinpath(*p)
                dump(pdir / "catalog.json", group_catalog(c, p, c.groups[p], []))
                for name, text in zip(("README.md", "AGENTS.md"),
                                      group_docs(c, p, c.groups[p], [])):
                    write_text(pdir / name, text)
        for path, items in sorted(c.groups.items()):
            pdir = cdir.joinpath(*path)
            ptitle = c.title if not path else f"{c.v.long_name(path[0])} ({', '.join(path)})"
            for fs in items:
                item = item_for(fs, v, c.id, len(path) + 1, ptitle,
                                state.get("converted", {}))
                rel = "/".join([c.id, *path, item["id"], f"{item['id']}.json"])
                dump(CATALOG / rel, item)
                rows.append(absolute_links(item, rel))
        if len(rows) != len(c.items) or len({r["id"] for r in rows}) != len(rows):
            raise SystemExit(f"{c.id}: {len(rows)} rows for {len(c.items)} items")
        if sum(len([k for k in r["assets"] if k != "source"]) for r in rows) != len(c.files):
            raise SystemExit(f"{c.id}: the assets do not cover the {len(c.files)} files")
        rows.sort(key=lambda r: r["id"])
        rustac.write_sync(str(cdir / "items.parquet"), rows)
        for d in c.overviews:
            dump(cdir / "styles" / f"{d['name']}.json", style_for(c.id, d))
        write_text(cdir / "README.md", collection_readme(c, colls))
        write_text(cdir / "AGENTS.md", collection_agents(c, colls))
        coll = collection_for(c, colls, cdir / "thumbnail.png")
        pq = cdir / "items.parquet"
        coll["assets"]["items"].update({"file:size": pq.stat().st_size,
                                        "file:checksum": multihash(md5_file(pq))})
        for d in c.overviews:
            sp = cdir / "styles" / f"{d['name']}.json"
            coll["assets"][f"style-{d['name']}"].update(
                {"file:size": sp.stat().st_size, "file:checksum": multihash(md5_file(sp))})
        dump(cdir / "collection.json", coll)
        print(f"{c.id}: {len(rows)} items, {len(c.files)} files", flush=True)
    dump(CATALOG / "catalog.json", root_catalog(colls))
    write_text(CATALOG / "README.md", root_readme(colls))
    write_text(CATALOG / "AGENTS.md", root_agents(colls))
    return colls


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true",
                    help="download the state from the bucket's sync/ folder first")
    args = ap.parse_args()
    build(args.from_published)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

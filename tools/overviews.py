"""The overview maps: which upstream files, which bins, which colours.

Each collection has two overviews of key variables, one of them the default
style and thumbnail. An overview is a picture, not data: the physical value
(stored value x scale + offset, read from the source GeoTIFF's own header) is
classed into the bins below and written as a paletted uint8 COG, where class
value i covers [edges[i-1], edges[i]), class 1 is everything below edges[0]
and the last class everything from edges[-1] up. 0 is nodata.

The palettes are ColorBrewer and matplotlib ramps, sampled at the class
count. Sibling collections use different default ramps so their cards differ.
"""
from __future__ import annotations

BASE = "chelsa/global"
FUTURE = ("GFDL-ESM4", "ssp585", "2071-2100")

# Ramps as hex stops, sampled evenly to the class count.
RAMPS = {
    # matplotlib "RdYlBu" reversed: cold blue to hot red
    "thermal": ["313695", "4575b4", "74add1", "abd9e9", "e0f3f8", "ffffbf",
                "fee090", "fdae61", "f46d43", "d73027", "a50026"],
    # ColorBrewer YlGnBu
    "wet": ["ffffd9", "edf8b1", "c7e9b4", "7fcdbb", "41b6c4", "1d91c0", "225ea8",
            "253494", "081d58"],
    # ColorBrewer PuBu, for the monthly precipitation
    "pubu": ["fff7fb", "ece7f2", "d0d1e6", "a6bddb", "74a9cf", "3690c0", "0570b0",
             "045a8d", "023858"],
    # ColorBrewer YlOrRd, for warming
    "warming": ["ffffcc", "ffeda0", "fed976", "feb24c", "fd8d3c", "fc4e2a", "e31a1c",
                "bd0026", "800026"],
    # ColorBrewer BrBG, for precipitation change (dry brown, wet teal)
    "brbg": ["8c510a", "bf812d", "dfc27d", "f6e8c3", "f5f5f5", "c7eae5", "80cdc1",
             "35978f", "01665e"],
}

# The northern edge of each collection's overviews: the collection's extent.
# The monthly and bioclim collections hold cloud cover (clt), whose grid
# reaches 90 N; everything else stops at 84 N.
NORTH = {"monthly-climatologies": 90, "bioclim": 90, "cmip6": 84}

DEFS = [
    {
        "collection": "monthly-climatologies", "name": "tas-07", "default": True,
        "title": "Mean daily air temperature in July, 1981-2010",
        "description": "CHELSA's July tas climatology (stored in kelvin), shown in degrees "
                       "Celsius (kelvin minus 273.15).",
        "sources": [f"{BASE}/climatologies/tas/1981-2010/CHELSA_tas_07_1981-2010_V.2.1.tif"],
        "op": "value", "convert": "K_to_C", "unit": "°C",
        "edges": [-10, 0, 5, 10, 14, 18, 22, 26, 30], "ramp": "thermal",
        "legend": "°C, 10 classes from below -10 to 30 and above",
        "frame": (10.0, 47.0, 40.0, "Europe and the Mediterranean"),
    },
    {
        "collection": "monthly-climatologies", "name": "pr-07", "default": False,
        "title": "Precipitation in July, 1981-2010",
        "description": "CHELSA's July pr climatology, in kg m-2 per month (mm).",
        "sources": [f"{BASE}/climatologies/pr/1981-2010/CHELSA_pr_07_1981-2010_V.2.1.tif"],
        "op": "value", "convert": None, "unit": "mm",
        "edges": [5, 10, 25, 50, 100, 200, 400, 800], "ramp": "pubu",
        "legend": "mm per month, 9 classes from below 5 to 800 and above",
        "frame": (85.0, 22.0, 45.0, "The Indian monsoon, South and East Asia"),
    },
    {
        "collection": "bioclim", "name": "bio12", "default": True,
        "title": "Annual precipitation (bio12), 1981-2010",
        "description": "CHELSA's bio12, in kg m-2 per year (mm).",
        "sources": [f"{BASE}/bioclim/bio12/1981-2010/CHELSA_bio12_1981-2010_V.2.1.tif"],
        "op": "value", "convert": None, "unit": "mm",
        "edges": [100, 250, 500, 750, 1000, 1500, 2000, 3000], "ramp": "wet",
        "legend": "mm per year, 9 classes from below 100 to 3000 and above",
        "frame": (-62.0, -18.0, 55.0, "South America"),
    },
    {
        "collection": "bioclim", "name": "bio01", "default": False,
        "title": "Mean annual air temperature (bio01), 1981-2010",
        "description": "CHELSA's bio01, in degrees Celsius.",
        "sources": [f"{BASE}/bioclim/bio01/1981-2010/CHELSA_bio01_1981-2010_V.2.1.tif"],
        "op": "value", "convert": None, "unit": "°C",
        "edges": [-20, -10, -5, 0, 5, 10, 15, 20, 25, 28], "ramp": "thermal",
        "legend": "°C, 11 classes from below -20 to 28 and above",
        "frame": (-100.0, 45.0, 70.0, "North America"),
    },
    {
        "collection": "cmip6", "name": "bio01-change", "default": True,
        "title": "Warming of mean annual temperature (bio01), 2071-2100 SSP5-8.5 "
                 "(GFDL-ESM4) minus 1981-2010",
        "description": "bio01 for 2071-2100 under SSP5-RCP8.5 from GFDL-ESM4 (ISIMIP3b "
                       "priority 1) minus the observed 1981-2010 bio01, in degrees Celsius. "
                       "One model and one scenario: not an ensemble estimate.",
        "sources": [f"{BASE}/bioclim/bio01/2071-2100/GFDL-ESM4/ssp585/"
                    "CHELSA_gfdl-esm4_ssp585_bio01_2071-2100_V.2.1.tif",
                    f"{BASE}/bioclim/bio01/1981-2010/CHELSA_bio01_1981-2010_V.2.1.tif"],
        "op": "change", "convert": None, "unit": "°C",
        "edges": [1, 2, 3, 4, 5, 6, 7, 8], "ramp": "warming",
        "legend": "°C of warming, 9 classes from below 1 to 8 and above",
        "frame": (60.0, 52.0, 110.0, "Northern Eurasia"),
    },
    {
        "collection": "cmip6", "name": "bio12-change", "default": False,
        "title": "Change in annual precipitation (bio12), 2071-2100 SSP5-8.5 (GFDL-ESM4) "
                 "relative to 1981-2010",
        "description": "bio12 for 2071-2100 under SSP5-RCP8.5 from GFDL-ESM4 relative to the "
                       "observed 1981-2010 bio12, in percent ((future - observed) / observed "
                       "x 100; cells with an observed bio12 of 0 are nodata). One model and "
                       "one scenario: not an ensemble estimate.",
        "sources": [f"{BASE}/bioclim/bio12/2071-2100/GFDL-ESM4/ssp585/"
                    "CHELSA_gfdl-esm4_ssp585_bio12_2071-2100_V.2.1.tif",
                    f"{BASE}/bioclim/bio12/1981-2010/CHELSA_bio12_1981-2010_V.2.1.tif"],
        "op": "pct_change", "convert": None, "unit": "%",
        "edges": [-40, -20, -10, -5, 5, 10, 20, 40], "ramp": "brbg",
        "legend": "percent, 9 classes from below -40 to 40 and above",
        "frame": (20.0, 5.0, 75.0, "Africa and the Middle East"),
    },
]


def for_collection(coll: str) -> list[dict]:
    return [d for d in DEFS if d["collection"] == coll]


def palette(d: dict) -> list[str]:
    stops = RAMPS[d["ramp"]]
    n = len(d["edges"]) + 1
    if n == len(stops):
        return stops
    out = []
    for i in range(n):
        t = i / (n - 1) * (len(stops) - 1)
        lo, frac = int(t), t - int(t)
        hi = min(lo + 1, len(stops) - 1)
        a, b = int(stops[lo], 16), int(stops[hi], 16)
        rgb = [round(((a >> s) & 255) * (1 - frac) + ((b >> s) & 255) * frac)
               for s in (16, 8, 0)]
        out.append("".join(f"{c:02x}" for c in rgb))
    return out


def fmt(x: float) -> str:
    return f"{x:g}"


def classes(d: dict) -> list[dict]:
    e, u, cols = d["edges"], d["unit"], palette(d)
    out = []
    for i in range(len(e) + 1):
        if i == 0:
            title = f"below {fmt(e[0])} {u}"
        elif i == len(e):
            title = f"{fmt(e[-1])} {u} and above"
        else:
            title = f"{fmt(e[i - 1])} to {fmt(e[i])} {u}"
        out.append({"value": i + 1, "name": f"class_{i + 1}", "title": title,
                    "color_hint": cols[i].upper()})
    out.append({"value": 0, "name": "no_data", "title": "No data", "nodata": True,
                "description": "Ocean, or no value in a source file."})
    return out


# Bump when tools/make_overview.py or tools/make_thumbnail.py changes how
# pixels are computed or drawn.
OVERVIEW_RECIPE = 2
THUMBNAIL_RECIPE = 1


def definition_digest(d: dict) -> str:
    """A digest of everything that shapes an overview's pixels: sources, the
    computation, the bins, the resolved colours, the grid and the recipe."""
    import hashlib
    import json
    keys = ("sources", "op", "convert", "edges")
    blob = json.dumps({**{k: d.get(k) for k in keys}, "palette": palette(d),
                       "north": NORTH[d["collection"]], "recipe": OVERVIEW_RECIPE},
                      sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def thumbnail_digest(d: dict, overview_md5: str) -> str:
    """A digest of what a collection thumbnail is drawn from: the default
    overview's bytes, its frame and the renderer."""
    import hashlib
    import json
    blob = json.dumps({"name": d["name"], "overview": overview_md5, "frame": d["frame"],
                       "recipe": THUMBNAIL_RECIPE}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]

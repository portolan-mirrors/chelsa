#!/usr/bin/env python3
"""Offline checks of the change detection, the overview staleness rule, the
preflight and the key parser.

No network: the bucket listing and the streamed MD5 are fakes. Covers: a
first run takes single-part MD5s from the ETag and streams only multipart
objects, and marks the catalog pending; an unchanged listing hashes nothing,
reuses MD5s and headers and keeps `synced`; a replaced object is rehashed and
loses its stale header; a removed object is reported and dropped; the hashing
budget defers objects and a later run hashes them and marks a rebuild; a
short listing is refused; a budget of 0 hashes nothing and an object larger
than the budget is refused; an overview is stale when a source ETag or its
definition changes, and the build refuses a stale record; a palette or frame
change invalidates a digest; the overview arithmetic on synthetic arrays;
unknown key layouts are state problems; the preflight refuses a foreign root
and a converted COG whose bytes differ from its record; item ids and
collections from keys.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_catalog  # noqa: E402
import overviews  # noqa: E402
import preflight  # noqa: E402
import sync  # noqa: E402
import upstream  # noqa: E402

failures = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


def key(i):
    return f"chelsa/global/bioclim/bio{i:04d}/1981-2010/CHELSA_bio{i:04d}_1981-2010_V.2.1.tif"


LISTING, HASHED = {}, []
for i in range(1200):
    etag = f"{i:032x}" if i % 2 else f"{i:032x}-3"
    LISTING[key(i)] = {"size": 100, "etag": etag, "last_modified": "2026-01-01T00:00:00Z"}

upstream.listing = lambda client=None: json.loads(json.dumps(LISTING))


def fake_md5(k, size):
    HASHED.append(k)
    return "f" * 32


upstream.md5_of = fake_md5

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "state.json"
    s = upstream.update_state(path)
    state = json.loads(path.read_text())
    check(len(HASHED) == 600, "first run streams only the 600 multipart objects")
    check(state["files"][key(1)]["md5"] == f"{1:032x}", "single-part MD5 comes from the ETag")
    check(state.get("pending") == ["catalog"], "first run marks the catalog pending")
    check(len(s["added"]) == 1200, "first run reports every object as added")

    for m in state["files"].values():
        m["header"], m["header_etag"] = {"layout": "COG"}, m["etag"]
    state.pop("pending")
    synced = state["synced"]
    upstream.write_json(path, state)
    HASHED.clear()
    s = upstream.update_state(path)
    state = json.loads(path.read_text())
    check(not HASHED, "an unchanged listing hashes nothing")
    check(state["synced"] == synced, "an unchanged listing keeps `synced`")
    check("pending" not in state, "an unchanged listing needs no rebuild")
    check(all(m.get("header") for m in state["files"].values()), "headers are reused")

    LISTING[key(0)]["etag"] = "e" * 32 + "-4"
    del LISTING[key(3)]
    HASHED.clear()
    s = upstream.update_state(path)
    state = json.loads(path.read_text())
    check(HASHED == [key(0)], "a replaced multipart object is rehashed, alone")
    check("header" not in state["files"][key(0)], "a replaced object loses its header")
    check(s["removed"] == [key(3)] and key(3) not in state["files"], "a removed object is dropped")
    check(state.get("pending") == ["catalog"], "a change marks the catalog pending")

    state.pop("pending")
    upstream.write_json(path, state)
    for i in (1200, 1202, 1204):
        LISTING[key(i)] = {"size": 100, "etag": f"{i:032x}-2",
                           "last_modified": "2026-02-01T00:00:00Z"}
    HASHED.clear()
    s = upstream.update_state(path, max_bytes=150)
    state = json.loads(path.read_text())
    check(len(HASHED) == 1 and len(s["deferred"]) == 2, "the budget defers what does not fit")
    check(sum(1 for k in s["deferred"] if "md5" in state["files"][k]) == 0,
          "deferred objects keep no MD5")
    state.pop("pending")
    upstream.write_json(path, state)
    HASHED.clear()
    s = upstream.update_state(path)
    state = json.loads(path.read_text())
    check(len(HASHED) == 2 and not s["added"], "the next run hashes the deferred objects")
    check(state.get("pending") == ["catalog"], "hashing deferred objects marks a rebuild")

    LISTING.clear()
    LISTING[key(1)] = {"size": 1, "etag": "a" * 32, "last_modified": "x"}
    try:
        upstream.update_state(path)
        check(False, "a short listing is refused")
    except SystemExit:
        check(True, "a short listing is refused")

    # build_catalog leaves an unhashed file out.
    state["files"]["chelsa/global/bioclim/x/1981-2010/CHELSA_x_1981-2010_V.2.1.tif"] = {
        "size": 1, "etag": "a-2", "header": {"layout": "COG"}}
    keys = {f.key for f in build_catalog.parse_files(state)}
    check("chelsa/global/bioclim/x/1981-2010/CHELSA_x_1981-2010_V.2.1.tif" not in keys,
          "the build leaves out a file with no MD5")

d = overviews.DEFS[0]
ident = f"{d['collection']}/{d['name']}"
st = {"files": {k: {"etag": "e1"} for k in d["sources"]},
      "overviews": {ident: {"sources": {k: "e1" for k in d["sources"]},
                            "definition": overviews.definition_digest(d)}}}
check(ident not in sync.stale_overviews(st, False), "an up-to-date overview is not rebuilt")
st["files"][d["sources"][0]]["etag"] = "e2"
check(ident in sync.stale_overviews(st, False), "a changed source ETag rebuilds the overview")
st["files"][d["sources"][0]]["etag"] = "e1"
st["overviews"][ident]["definition"] = "old"
check(ident in sync.stale_overviews(st, False), "a changed definition rebuilds the overview")

with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    (base / "catalog.json").write_text(json.dumps({"id": "template", "links": []}))
    found = preflight.problems(base)
    check(any("not 'chelsa'" in p for p in found), "preflight refuses a foreign root")
    check(any("no child" in p for p in found), "preflight refuses an empty root")

f = build_catalog.File("chelsa/global/bioclim/bio12/2071-2100/MPI-ESM1-2-HR/ssp126/"
                       "CHELSA_bio12_2071-2100_mpi-esm1-2-hr_ssp126_V.2.1.tif", {})
check(f.collection == "cmip6" and f.item_id == "bio12-2071-2100-mpi-esm1-2-hr-ssp126",
      "a future key parses to its cmip6 item")
f = build_catalog.File("chelsa/global/climatologies/tas/1981-2010/CHELSA_tas_07_1981-2010_V.2.1.tif",
                       {})
check(f.collection == "monthly-climatologies" and f.asset_key == "month-07",
      "a monthly key parses to its month asset")

# The hashing budget holds for the first object too, and 0 hashes nothing.
LISTING.clear()
for i in range(1200):
    LISTING[key(i)] = {"size": 100, "etag": f"{i:032x}", "last_modified": "x"}
LISTING[key(5000)] = {"size": 100, "etag": "b" * 32 + "-2", "last_modified": "x"}
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "state.json"
    HASHED.clear()
    s = upstream.update_state(path, max_bytes=0)
    check(not HASHED and s["deferred"] == [key(5000)], "a budget of 0 hashes nothing")
    try:
        upstream.update_state(path, max_bytes=50)
        check(False, "an object larger than the whole budget is refused")
    except SystemExit:
        check(True, "an object larger than the whole budget is refused")

# The overview arithmetic, on synthetic arrays.
import numpy as np  # noqa: E402
import make_overview  # noqa: E402

ma = np.ma.masked_array
d_val = {"op": "value", "convert": "K_to_C", "edges": [0, 10]}
v = make_overview.values_for(d_val, [ma([273.15, 283.15, 300.0], mask=[0, 0, 1])])
check(np.allclose(v.compressed(), [0, 10]) and v.mask[2], "K_to_C converts and keeps the mask")
cls = make_overview.classify(ma([-1.0, 0.0, 9.99, 10.0, 5.0], mask=[0, 0, 0, 0, 1]), [0, 10])
check(cls.tolist() == [1, 2, 2, 3, 0], "class edges: below, [e0, e1), e1 and above; masked is 0")
d_chg = {"op": "change", "convert": "K_to_C", "edges": [1]}
v = make_overview.values_for(d_chg, [ma([290.0]), ma([288.0])])
check(np.allclose(v, [2.0]), "change is future minus baseline, in degrees")
d_pct = {"op": "pct_change", "edges": [0]}
v = make_overview.values_for(d_pct, [ma([150.0, 10.0]), ma([100.0, 0.0])])
check(np.allclose(v[0], 50.0) and v.mask[1], "percent change; a zero baseline is masked")
dd = overviews.DEFS[0]
rgba = make_overview.colours(dd, np.array([[0, 1]], dtype="uint8"))
first = overviews.classes(dd)[0]["color_hint"]
check(rgba[:, 0, 0].tolist() == [0, 0, 0, 0] and rgba[3, 0, 1] == 255
      and rgba[0, 0, 1] == int(first[:2], 16), "class 0 is transparent, class 1 its colour")

# A palette or frame change invalidates the overview or thumbnail digest.
dd2 = dict(dd, ramp="wet" if dd["ramp"] != "wet" else "thermal")
check(overviews.definition_digest(dd2) != overviews.definition_digest(dd),
      "a new palette changes the overview digest")
check(overviews.thumbnail_digest(dict(dd, frame=(0, 0, 10, "x")), "m")
      != overviews.thumbnail_digest(dd, "m"), "a new frame changes the thumbnail digest")

# The build refuses an overview record from an older definition.
st = {"files": {k: {"etag": "e1"} for k in dd["sources"]},
      "overviews": {f"{dd['collection']}/{dd['name']}": {
          "sources": {k: "e1" for k in dd["sources"]}, "definition": "old"}}}
check(build_catalog.stale_overview_records(st) == [f"{dd['collection']}/{dd['name']}"],
      "a stale overview record is reported to the build")

# The build refuses a thumbnail rendered from another default or frame.
coll = dd["collection"]
st["overviews"][f"{coll}/{dd['name']}"].update(definition=overviews.definition_digest(dd),
                                               md5="m")
_real_catalog = build_catalog.CATALOG
build_catalog.CATALOG = Path(tempfile.mkdtemp())
st["thumbnails"] = {coll: {"digest": overviews.thumbnail_digest(dd, "m"), "md5": "x"}}
check(f"{coll}/thumbnail" not in build_catalog.stale_thumbnail_records(st),
      "a current thumbnail record passes")
(build_catalog.CATALOG / coll).mkdir()
(build_catalog.CATALOG / coll / "thumbnail.png").write_bytes(b"other")
check(any(r.startswith(f"{coll}/thumbnail") for r in build_catalog.stale_thumbnail_records(st)),
      "a thumbnail.png that is not the recorded render is reported")
build_catalog.CATALOG = _real_catalog
st["thumbnails"][coll] = {"digest": "old"}
check(f"{coll}/thumbnail" in build_catalog.stale_thumbnail_records(st),
      "a stale thumbnail record is reported to the build")

# A corrupt local converted copy is made again.
import convert_cogs  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    convert_cogs.CATALOG = Path(tmp)
    (Path(tmp) / "b").mkdir()
    (Path(tmp) / "b" / "x.tif").write_bytes(b"good")
    import hashlib  # noqa: E402
    rec = {"path": "b/x.tif", "size": 4, "md5": hashlib.md5(b"good").hexdigest()}
    check(convert_cogs.local_ok(rec), "a matching local copy is reused")
    (Path(tmp) / "b" / "x.tif").write_bytes(b"evil")
    check(not convert_cogs.local_ok(rec), "a corrupt local copy is converted again")
    check(convert_cogs.local_ok(dict(rec, path="b/absent.tif")),
          "an absent copy (clean checkout) is the published one")

# Unknown key layouts fail the state check instead of dropping out.
check(build_catalog.key_problem("chelsa/global/bioclim/bio01/1981-2010/x/"
                                "CHELSA_bio01_1981-2010_V.2.1.tif") is not None,
      "an unknown layout is a state problem")
check(build_catalog.key_problem("chelsa/global/climatologies/tas/1981-2010/"
                                "CHELSA_tas_1981-2010_V.2.1.tif") is not None,
      "a monthly file with no month is a state problem")
check(build_catalog.key_problem("chelsa/global/bioclim/bio01/1981-2010/"
                                "CHELSA_bio01_1981-2010_V.2.1.tif") is None,
      "a known layout passes")

# The preflight checks a local converted COG against its record.
with tempfile.TemporaryDirectory() as tmp:
    base, sd = Path(tmp) / "catalog", Path(tmp) / "state"
    (base / "bioclim" / "cog").mkdir(parents=True)
    sd.mkdir()
    (base / "catalog.json").write_text(json.dumps({"id": "chelsa", "links": [
        {"rel": "child", "href": "./bioclim/collection.json"}]}))
    (base / "bioclim" / "collection.json").write_text(json.dumps({"id": "bioclim",
                                                                   "assets": {}}))
    cog = base / "bioclim" / "cog" / "x.tif"
    cog.write_bytes(b"good")
    import hashlib  # noqa: E402
    rec = {"path": "bioclim/cog/x.tif", "size": 4, "md5": hashlib.md5(b"good").hexdigest()}
    (sd / "upstream.json").write_text(json.dumps({"files": {}, "converted": {"k": rec}}))
    check(not [p for p in preflight.problems(base, sd) if "cog/x.tif" in p],
          "a converted COG that matches its record passes")
    cog.write_bytes(b"evil")
    check([p for p in preflight.problems(base, sd) if "cog/x.tif" in p] != [],
          "a converted COG with other bytes is refused")

if failures:
    sys.exit(f"{len(failures)} check(s) failed")
print("sync checks passed")

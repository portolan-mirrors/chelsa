#!/usr/bin/env python3
"""Offline checks of the change detection, the overview staleness rule, the
preflight and the key parser.

No network: the bucket listing and the streamed MD5 are fakes. Covers: a
first run takes single-part MD5s from the ETag and streams only multipart
objects, and marks the catalog pending; an unchanged listing hashes nothing,
reuses MD5s and headers and keeps `synced`; a replaced object is rehashed and
loses its stale header; a removed object is reported and dropped; the hashing
budget defers objects and a later run hashes them and marks a rebuild; a
short listing is refused; an overview is stale when a source ETag or its
definition changes; the preflight refuses a tree whose root is not CHELSA's;
item ids and collections from keys.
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

if failures:
    sys.exit(f"{len(failures)} check(s) failed")
print("sync checks passed")

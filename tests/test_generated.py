#!/usr/bin/env python3
"""The generated tree is complete: every collection has its stac-geoparquet
index, one row per item, every hashed file in the state is an asset, and
every item of a variable in tools/renders.json has a default render, each
render naming one of its assets (a variable missing there only warns).

Run after tools/build_catalog.py (CI builds the tree from the published state
first). Fails when a collection that has items has no items.parquet, when the
parquet lacks a stac-geoparquet column, or when the state's files, the item
files, the item links and the parquet rows disagree. A collection whose data
sits at collection level, with no items (PORTO-CORE-017, rashid PTL-COL-001),
needs no index; this catalog has none, but the test allows it.
"""
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from build_catalog import CATALOG, STATE_FILE, parse_files  # noqa: E402

REQUIRED = {"id", "stac_version", "assets", "bbox", "geometry", "collection", "links"}
failures = []
unrendered = set()
_renders = ROOT / "tools" / "renders.json"
RENDERED = set(json.loads(_renders.read_text())) if _renders.exists() else set()
state = json.loads(STATE_FILE.read_text())
files = parse_files(state)
root = json.loads((CATALOG / "catalog.json").read_text())
children = [link["href"] for link in root["links"] if link["rel"] == "child"]
if len(children) != 3:
    failures.append(f"the root has {len(children)} collections, expected 3")
for href in children:
    cpath = (CATALOG / href).resolve()
    cdir = cpath.parent
    coll = json.loads(cpath.read_text())
    cid = coll["id"]
    item_files = sorted(p for p in cdir.rglob("*.json")
                        if p.stem == p.parent.name and p.parent != cdir)
    linked = []
    for doc in [cpath, *cdir.rglob("catalog.json")]:
        for link in json.loads(doc.read_text())["links"]:
            if link["rel"] == "item":
                linked.append((doc.parent / link["href"]).resolve())
    if not item_files:
        if (cdir / "items.parquet").exists():
            failures.append(f"{cid}: items.parquet without items")
        print(f"ok  {cid}: collection-level data, no items, no index needed")
        continue
    parquet = cdir / "items.parquet"
    if not parquet.exists():
        failures.append(f"{cid}: items.parquet is missing")
        continue
    if coll["assets"].get("items", {}).get("roles") != ["collection-mirror"]:
        failures.append(f"{cid}: no collection-mirror asset for items.parquet")
    table = pq.read_table(parquet)
    missing = REQUIRED - set(table.column_names)
    if missing:
        failures.append(f"{cid}: items.parquet lacks {sorted(missing)}")
    ids = table.column("id").to_pylist()
    file_ids = [p.stem for p in item_files]
    if sorted(ids) != sorted(file_ids) or len(set(ids)) != len(ids):
        failures.append(f"{cid}: parquet rows and item files differ")
    if sorted(set(linked)) != sorted(p.resolve() for p in item_files) or \
            len(linked) != len(item_files):
        failures.append(f"{cid}: the item links do not resolve to exactly the item files")
    # Every hashed file of this collection is one asset of one item, with its MD5.
    expected = {f.href: "d50110" + f.meta["md5"] for f in files if f.collection == cid}
    found = {}
    for p in item_files:
        item = json.loads(p.read_text())
        if item["id"] != p.stem:
            failures.append(f"{cid}: {p.name} holds the item {item['id']}")
        # A browser draws these COGs only through a render: one per asset.
        renders = item.get("properties", {}).get("renders", {})
        var = item["properties"].get("chelsa:variable", item["id"])
        if "default" not in renders:
            if var in RENDERED:
                failures.append(f"{cid}: {item['id']} lacks the default render of {var}")
            else:
                unrendered.add(var)
        for name, r in renders.items():
            if len(r.get("assets", [])) != 1 or r["assets"][0] not in item["assets"]:
                failures.append(f"{cid}: {item['id']} render {name} does not name one asset")
                break
        for key, a in item["assets"].items():
            if "data" in a["roles"] and a["href"].startswith("https://zhc-c"):
                found[a["href"]] = a.get("file:checksum")
            elif "source" in a["roles"]:
                found[a["href"]] = a.get("file:checksum")
    if found != expected:
        missing_files = sorted(set(expected) - set(found))[:3]
        wrong = sorted(k for k in expected if k in found and found[k] != expected[k])[:3]
        failures.append(f"{cid}: assets differ from the state: missing {missing_files}, "
                        f"wrong checksum {wrong}")
    for links in table.column("links").to_pylist()[:50]:
        if any("://" not in link["href"] for link in links):
            failures.append(f"{cid}: items.parquet holds a relative link")
            break
    print(f"ok  {cid}: {len(ids)} items, {len(expected)} files")

if unrendered:
    # A new upstream variable must not hold back a weekly sync: it publishes
    # undrawn, and the sync summary lists it under unrendered_variables.
    print(f"WARN no renders.json entry (run tools/render_ranges.py): {sorted(unrendered)}")
if failures:
    print("\n".join(f"FAIL {f}" for f in failures))
    sys.exit(1)
print("generated tree complete")

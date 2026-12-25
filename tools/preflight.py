"""Refuse to publish a catalog tree that is not complete and self-consistent.

tools/publish.py calls ``problems()`` before any upload, dry run included:

* the root is the CHELSA catalog, and every collection directory is one of
  its children, so a collection staged locally but not built is not uploaded;
* the state waits for no rebuild (``pending``);
* every child collection declares its ``items`` asset and each overview the
  definitions name, and has its generated ``items.parquet``;
* every local file a collection declares (index, overviews, styles,
  thumbnail) matches its declared size and MD5, every local converted COG
  matches the size and MD5 its conversion record (and so its item) gives,
  and no local overview, converted COG or thumbnail exists without a
  declaration.

A collection built from the published state has no local overview or
converted COG, which is fine: nothing is uploaded for it, and the published
file is the one the state describes.

    python tools/preflight.py      # prints the problems, exits 1 if any
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import overviews  # noqa: E402

MULTIHASH = "d50110"


def md5_multihash(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return MULTIHASH + digest.hexdigest()


def problems(base: Path, state_dir: Path | None = None) -> list[str]:
    out = []
    root_path = base / "catalog.json"
    if not root_path.exists():
        return [f"{root_path} is missing; run tools/build_catalog.py"]
    root = json.loads(root_path.read_text())
    if root.get("id") != "chelsa":
        out.append(f"the root catalog is {root.get('id')!r}, not 'chelsa'")
    children = [link["href"] for link in root.get("links", []) if link.get("rel") == "child"]
    if not children:
        out.append("the root catalog has no child collection; build the tree first")
    linked = {(base / href).resolve().parent for href in children}
    for d in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")
                    and p.name != "_assets"):
        if d.resolve() not in linked:
            out.append(f"{d.name}/ is not a child of the root; rebuild the tree")
    if state_dir is not None:
        state_path = state_dir / "upstream.json"
        if state_path.exists() and json.loads(state_path.read_text()).get("pending"):
            out.append("work/state/upstream.json still waits for a rebuild; finish tools/sync.py")
    converted = {}
    if state_dir is not None and (state_dir / "upstream.json").exists():
        state = json.loads((state_dir / "upstream.json").read_text())
        converted = {r["path"]: r for r in state.get("converted", {}).values()}
    for href in children:
        cpath = (base / href).resolve()
        if not cpath.exists():
            out.append(f"child {href} is missing")
            continue
        cdir = cpath.parent
        coll = json.loads(cpath.read_text())
        cid = coll.get("id")
        assets = coll.get("assets") or {}
        if not (cdir / "items.parquet").exists():
            out.append(f"{cid}: items.parquet is missing; build the tree first")
        if (assets.get("items") or {}).get("href") != "./items.parquet":
            out.append(f"{cid}: no items asset for ./items.parquet")
        for d in overviews.for_collection(cid):
            if f"overview-{d['name']}" not in assets:
                out.append(f"{cid}: no overview-{d['name']} asset; run tools/make_overview.py")
        declared = set()
        for key, asset in assets.items():
            href = asset.get("href") if isinstance(asset, dict) else None
            if not isinstance(href, str) or not href.strip():
                out.append(f"{cid}: the {key} asset has no usable href")
                continue
            if "://" in href:
                continue
            local = (cdir / href).resolve()
            declared.add(local)
            if not local.exists():
                continue  # published earlier, not rebuilt here
            if not local.is_file():
                out.append(f"{cid}: the {key} asset points at {href}, which is not a file")
                continue
            if asset.get("file:size") not in (None, local.stat().st_size):
                out.append(f"{cid}: {href} is {local.stat().st_size} bytes, the collection "
                           f"declares {asset['file:size']}")
            elif asset.get("file:checksum") and asset["file:checksum"] != md5_multihash(local):
                out.append(f"{cid}: {href} does not match its declared file:checksum")
        for local in sorted(cdir.glob("overview-*.tif")) + sorted(cdir.glob("thumbnail.*")):
            if local.resolve() not in declared:
                out.append(f"{cid}: {local.name} is on disk but no asset declares it")
        for local in sorted((cdir / "cog").glob("*.tif")) if (cdir / "cog").exists() else []:
            rel = f"{cid}/cog/{local.name}"
            rec = converted.get(rel)
            if rec is None:
                out.append(f"{rel} is on disk but the state records no conversion to it")
            elif local.stat().st_size != rec["size"] or \
                    md5_multihash(local) != MULTIHASH + rec["md5"]:
                out.append(f"{rel} does not match the size and MD5 the state records; "
                           "rerun tools/convert_cogs.py")
    return out


def main() -> int:
    found = problems(ROOT / "catalog", ROOT / "work" / "state")
    for p in found:
        print(f"FAIL {p}")
    if not found:
        print("preflight ok")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Read the CHELSA V2.1 bucket: listings, checksums and the upstream state.

CHELSA V2.1 is served by WSL from the SWITCH object store
(https://zhc-c.s3.cloud.switch.ch, bucket ``chelsa02``). The bucket is public,
so every call here is anonymous (UNSIGNED). This mirror covers two prefixes:

* ``chelsa/global/climatologies/<var>/<period>/[<MODEL>/<ssp>/]*.tif``
  (monthly climatologies, 1981-2010 and CMIP6 futures);
* ``chelsa/global/bioclim/<var>/<period>/[<MODEL>/<ssp>/]*.tif``
  (bioclimatic and derived variables, observed and CMIP6 futures).

The state is one JSON file: for each ``.tif`` key, its size, ETag,
LastModified and MD5. A single-part ETag (no ``-``) is the MD5 of the object,
as checked on a sample; a multipart ETag (``<md5 of part md5s>-<parts>``) is
not, so those objects are read once, streamed, to compute the MD5. A digest
is reused for as long as the size and ETag stay the same.

    python tools/upstream.py state --state work/state/upstream.json
    python tools/upstream.py state --state work/state/upstream.json --no-hash
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ENDPOINT = "https://zhc-c.s3.cloud.switch.ch"
BUCKET = "chelsa02"
HTTPS = f"{ENDPOINT}/{BUCKET}"
PREFIXES = ("chelsa/global/climatologies/", "chelsa/global/bioclim/")
WORKERS = 16


def s3():
    import boto3
    from botocore import UNSIGNED
    from botocore.config import Config
    return boto3.client("s3", endpoint_url=ENDPOINT, region_name="us-east-1",
                        config=Config(signature_version=UNSIGNED,
                                      retries={"max_attempts": 10, "mode": "standard"}))


def listing(client=None) -> dict[str, dict]:
    """Map every ``.tif`` key under PREFIXES to size, ETag and LastModified."""
    client = client or s3()
    out = {}
    for prefix in PREFIXES:
        for page in client.get_paginator("list_objects_v2").paginate(
                Bucket=BUCKET, Prefix=prefix):
            for obj in page.get("Contents", []):
                if not obj["Key"].endswith(".tif"):
                    continue
                out[obj["Key"]] = {
                    "size": obj["Size"],
                    "etag": obj["ETag"].strip('"'),
                    "last_modified": obj["LastModified"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                }
    return out


def md5_of(key: str, expected_size: int) -> str:
    """Stream one object over HTTPS and return its MD5 hex digest."""
    for attempt in range(6):
        try:
            digest, n = hashlib.md5(), 0
            with urllib.request.urlopen(f"{HTTPS}/{key}", timeout=180) as resp:
                while chunk := resp.read(1 << 20):
                    digest.update(chunk)
                    n += len(chunk)
            if n != expected_size:
                raise OSError(f"{key}: read {n} bytes, listing says {expected_size}")
            return digest.hexdigest()
        except OSError as exc:
            if attempt == 5:
                raise
            print(f"  retry {key}: {exc}", file=sys.stderr, flush=True)
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def single_part(etag: str) -> bool:
    return "-" not in etag and len(etag) == 32


def update_state(state_path: Path, hash_missing: bool = True,
                 checkpoint_every: int = 50, max_bytes: int | None = None) -> dict:
    """Refresh the state from a new listing.

    Keeps the MD5 of an object whose size and ETag did not change, takes the
    MD5 of a new single-part object from its ETag, streams new multipart
    objects, and drops objects the listing no longer has. The state is
    written every ``checkpoint_every`` hashes, so an interrupted run resumes.
    With ``max_bytes``, at most that many bytes are streamed in this run; the
    rest keep no MD5 (``deferred`` in the summary), tools/build_catalog.py
    leaves them out, and the next run hashes them. Returns a summary of what
    changed.
    """
    prior = json.loads(state_path.read_text()) if state_path.exists() else {}
    old = prior.get("files", {})
    new = listing()
    if len(new) < 1000:
        raise SystemExit(f"the listing holds only {len(new)} .tif objects; refusing")
    todo = []
    for key, meta in new.items():
        prev = old.get(key)
        if prev and prev["size"] == meta["size"] and prev["etag"] == meta["etag"]:
            for field in ("header", "header_etag"):
                if field in prev:
                    meta[field] = prev[field]
        if prev and prev["size"] == meta["size"] and prev["etag"] == meta["etag"] \
                and prev.get("md5"):
            meta["md5"] = prev["md5"]
        elif single_part(meta["etag"]):
            meta["md5"] = meta["etag"]
        else:
            todo.append(key)
    changed_keys = sorted(k for k in new if k in old and (
        old[k]["size"] != new[k]["size"] or old[k]["etag"] != new[k]["etag"]))
    summary = {"files": len(new),
               "added": sorted(k for k in new if k not in old),
               "changed": changed_keys,
               "removed": sorted(k for k in old if k not in new),
               "to_hash": len(todo)}
    any_change = bool(summary["added"] or summary["changed"] or summary["removed"])
    synced = prior.get("synced") if prior.get("synced") and not any_change else \
        time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    state = dict(prior, synced=synced, endpoint=ENDPOINT, bucket=BUCKET,
                 prefixes=list(PREFIXES), files=dict(sorted(new.items())))
    deferred = []
    if max_bytes is not None:
        todo.sort()
        kept, used = [], 0
        for k in todo:
            if used + new[k]["size"] > max_bytes:
                deferred.append(k)
            else:
                kept.append(k)
                used += new[k]["size"]
        todo = kept
        too_big = [k for k in deferred if new[k]["size"] > max_bytes]
        if too_big and max_bytes > 0:
            raise SystemExit(f"{too_big[0]} ({new[too_big[0]]['size'] / 1e9:.1f} GB) is larger "
                             "than the whole hashing budget; raise --max-gb")
    summary["deferred"] = deferred
    # A change, or a file hashed now that an earlier run deferred, needs a
    # rebuild; tools/sync.py clears it once the rebuild succeeded.
    pending = set(prior.get("pending", []))
    if any_change or (todo and hash_missing):
        pending.add("catalog")
    if pending:
        state["pending"] = sorted(pending)
    if todo and hash_missing:
        total = sum(new[k]["size"] for k in todo)
        print(f"hashing {len(todo)} multipart objects ({total / 1e9:.1f} GB)", flush=True)
        done, t0 = 0, time.time()
        with ThreadPoolExecutor(WORKERS) as pool:
            futs = {pool.submit(md5_of, k, new[k]["size"]): k for k in todo}
            for fut in as_completed(futs):
                new[futs[fut]]["md5"] = fut.result()
                done += 1
                if done % checkpoint_every == 0 or done == len(todo):
                    write_json(state_path, state)
                    rate = sum(new[k]["size"] for k in todo if "md5" in new[k]) \
                        / max(time.time() - t0, 1) / 1e6
                    print(f"  {done}/{len(todo)} ({rate:.0f} MB/s)", flush=True)
    write_json(state_path, state)
    return summary


HEADER_TAGS = ("variable", "variable_long_name", "variable_unit", "cf_standard_name",
               "note", "frequency", "forcing_source_id", "forcing_experiment_id",
               "forcing_institution_id", "forcing_citation", "statistic")


def header_of(key: str) -> dict:
    """Read one object's GeoTIFF header (a few ranged reads, no pixels)."""
    import os
    import rasterio
    os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "5")
    os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "2")
    with rasterio.open(f"/vsicurl/{HTTPS}/{key}") as ds:
        tags = ds.tags()
        layout = ds.tags(ns="IMAGE_STRUCTURE")
        block = ds.block_shapes[0]
        return {
            "shape": [ds.height, ds.width],
            "transform": [round(v, 12) for v in list(ds.transform)[:6]],
            "data_type": ds.dtypes[0],
            "nodata": ds.nodata,
            "scale": ds.scales[0],
            "offset": ds.offsets[0],
            "count": ds.count,
            "crs": ds.crs.to_string() if ds.crs else None,
            "tiled": block[0] > 1 and block[0] == block[1],
            "overviews": len(ds.overviews(1)),
            "compression": (ds.compression.name.lower() if ds.compression else None),
            "layout": layout.get("LAYOUT"),
            "tags": {k: tags[k] for k in HEADER_TAGS if k in tags},
        }


def update_headers(state_path: Path, workers: int = WORKERS) -> int:
    """Read the header of every object whose header is missing or stale.

    A header is reused while the object's ETag is unchanged. Returns the
    number of headers read.
    """
    state = json.loads(state_path.read_text())
    files = state["files"]
    todo = [k for k, m in files.items()
            if not m.get("header") or m.get("header_etag") != m["etag"]]
    if not todo:
        return 0
    print(f"reading {len(todo)} headers", flush=True)

    def one(key):
        for attempt in range(5):
            try:
                return key, header_of(key)
            except Exception as exc:  # rasterio raises its own error types
                if attempt == 4:
                    raise
                print(f"  retry header {key}: {exc}", file=sys.stderr, flush=True)
                time.sleep(2 ** attempt)

    with ThreadPoolExecutor(workers) as pool:
        for n, (key, head) in enumerate(pool.map(one, todo), 1):
            files[key]["header"] = head
            files[key]["header_etag"] = files[key]["etag"]
            if n % 500 == 0:
                print(f"  {n}/{len(todo)}", flush=True)
    write_json(state_path, state)
    return len(todo)


def write_json(path: Path, data: dict) -> None:
    """Write ``data`` atomically, keys sorted, so reruns give identical bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=0, sort_keys=True) + "\n")
    tmp.replace(path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("state")
    st.add_argument("--state", required=True, type=Path)
    st.add_argument("--no-hash", action="store_true")
    st.add_argument("--max-gb", type=float, help="stream at most this much in this run")
    args = ap.parse_args()
    s = update_state(args.state, not args.no_hash,
                     max_bytes=None if args.max_gb is None else int(args.max_gb * 1e9))
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in s.items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

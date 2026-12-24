"""Detect upstream changes and rebuild what changed.

One run:

1. Load the state the published catalog was built from (from the bucket's
   ``sync/upstream.json`` with ``--from-published``, as CI does, or from
   ``work/state/``).
2. List the two mirrored prefixes of WSL's ``chelsa02`` bucket, anonymously:
   about 4,400 objects in five list calls.
3. Compare the listing with the state on size and ETag. A new or replaced
   object gets its MD5 (from a single-part ETag, else one streamed read) and
   its header read; an unchanged object reuses both.
4. Convert any new or replaced non-COG file (tools/convert_cogs.py), and
   rebuild an overview whose sources changed or whose definition changed
   (tools/make_overview.py), with its thumbnail when it is a default.
5. When anything changed, regenerate the tree (cheap and deterministic), so
   the gates and the publish see the whole tree.

What the state still needs is kept as ``pending`` until the rebuild
succeeded, so a run that failed half way is finished by the next one.

It writes ``changed=true|false`` to ``$GITHUB_OUTPUT`` and a summary to
``work/sync/summary.json``, listing new variables that tools/variables.json
does not document. It never uploads: tools/publish.py and
tools/publish_state.py do that, in that order.

    python tools/sync.py                    # local state
    python tools/sync.py --from-published   # CI
    python tools/sync.py --force            # rebuild everything
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_catalog  # noqa: E402
import overviews  # noqa: E402
import upstream  # noqa: E402

STATE_FILE = build_catalog.STATE_FILE
SUMMARY = ROOT / "work" / "sync" / "summary.json"
PY = sys.executable


def stale_overviews(state: dict, force: bool) -> list[str]:
    """Overviews to rebuild: missing, a source changed, or a new definition."""
    out = []
    for d in overviews.DEFS:
        ident = f"{d['collection']}/{d['name']}"
        rec = state.get("overviews", {}).get(ident)
        sources = {k: state["files"].get(k, {}).get("etag") for k in d["sources"]}
        if force or not rec or rec.get("sources") != sources \
                or rec.get("definition") != overviews.definition_digest(d):
            out.append(ident)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true")
    ap.add_argument("--force", action="store_true", help="rebuild every overview and the tree")
    ap.add_argument("--max-gb", type=float, default=200,
                    help="stream at most this many GB for MD5s in one run (default 200, "
                         "about an hour from SWITCH); the rest waits for the next run")
    args = ap.parse_args()

    if args.from_published:
        build_catalog.download_published()
        print("published baseline downloaded")
    summary = upstream.update_state(STATE_FILE, max_bytes=int(args.max_gb * 1e9))
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in summary.items()}),
          flush=True)
    headers = upstream.update_headers(STATE_FILE)
    state = json.loads(STATE_FILE.read_text())
    pending = set(state.get("pending", []))
    if args.force:
        pending.add("catalog")

    if any(upstream_meta.get("header", {}).get("layout") != "COG"
           for upstream_meta in state["files"].values()):
        subprocess.run([PY, str(ROOT / "tools" / "convert_cogs.py"), "--state", str(STATE_FILE)], check=True)

    rebuild = stale_overviews(json.loads(STATE_FILE.read_text()), args.force)
    if rebuild:
        subprocess.run([PY, str(ROOT / "tools" / "make_overview.py"), "--state", str(STATE_FILE),
                        "--only", *rebuild],
                       check=True)
        pending.add("catalog")
        for ident in rebuild:
            coll, name = ident.split("/")
            d = next(x for x in overviews.for_collection(coll) if x["name"] == name)
            if d["default"]:
                subprocess.run([PY, str(ROOT / "tools" / "make_thumbnail.py"),
                                str(build_catalog.CATALOG / coll)], check=True)

    changed = bool(pending)
    if changed:
        state = json.loads(STATE_FILE.read_text())
        state["pending"] = sorted(pending)
        upstream.write_json(STATE_FILE, state)
        build_catalog.build()
        state = json.loads(STATE_FILE.read_text())
        state.pop("pending", None)
        upstream.write_json(STATE_FILE, state)

    state = json.loads(STATE_FILE.read_text())
    documented = set(json.loads((ROOT / "tools" / "variables.json").read_text())["variables"])
    seen = {k.split("/")[3] for k in state["files"]}
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps({
        "changed": changed,
        "added": summary["added"], "changed_files": summary["changed"],
        "removed": summary["removed"], "headers_read": headers,
        "deferred": summary["deferred"],
        "overviews_rebuilt": rebuild,
        "undocumented_variables": sorted(seen - documented),
    }, indent=1))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            out.write(f"changed={'true' if changed else 'false'}\n")
    print(f"changed={changed} added={len(summary['added'])} changed_files="
          f"{len(summary['changed'])} removed={len(summary['removed'])} "
          f"deferred={len(summary['deferred'])} overviews={rebuild}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

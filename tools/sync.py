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
    stale = set(build_catalog.stale_overview_records(state))
    out = []
    for d in overviews.DEFS:
        ident = f"{d['collection']}/{d['name']}"
        if force or ident in stale or ident not in state.get("overviews", {}):
            out.append(ident)
    return out


def stale_thumbnails(state: dict, force: bool) -> list[str]:
    """Collections whose thumbnail was not rendered from the current default
    overview, frame and renderer."""
    out = []
    for coll in sorted({d["collection"] for d in overviews.DEFS}):
        d = next(x for x in overviews.for_collection(coll) if x["default"])
        rec = state.get("overviews", {}).get(f"{coll}/{d['name']}")
        want = overviews.thumbnail_digest(d, rec["md5"]) if rec else None
        thumb = state.get("thumbnails", {}).get(coll)
        thumb = thumb if isinstance(thumb, dict) else {}
        png = build_catalog.CATALOG / coll / "thumbnail.png"
        if force or thumb.get("digest") != want or not png.exists() \
                or build_catalog.md5_file(png) != thumb.get("md5"):
            out.append(coll)
    return out


def overview_on_disk(state: dict, ident: str) -> bool:
    """True when the overview's local file is the one its record describes."""
    coll, name = ident.split("/")
    local = build_catalog.CATALOG / coll / f"overview-{name}.tif"
    rec = state.get("overviews", {}).get(ident)
    return bool(rec) and local.exists() and local.stat().st_size == rec["size"] \
        and build_catalog.md5_file(local) == rec["md5"]


def mark_pending(pending: set) -> None:
    state = json.loads(STATE_FILE.read_text())
    state["pending"] = sorted(pending)
    upstream.write_json(STATE_FILE, state)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true")
    ap.add_argument("--force", action="store_true", help="rebuild every overview and the tree")
    ap.add_argument("--no-listing", action="store_true",
                    help="do not list or hash the bucket: only rebuild derivatives and the "
                         "tree from the state (CI on a pull request, publish.yml)")
    ap.add_argument("--max-gb", type=float, default=200,
                    help="stream at most this many GB for MD5s in one run (default 200, "
                         "about an hour from SWITCH); the rest waits for the next run")
    args = ap.parse_args()

    if args.from_published:
        build_catalog.download_published()
        print("published baseline downloaded")
    if args.no_listing:
        summary = {"added": [], "changed": [], "removed": [], "deferred": []}
        headers = 0
        state = json.loads(STATE_FILE.read_text())
        stale = [k for k, m in state["files"].items()
                 if not m.get("header") or m.get("header_etag") != m["etag"]]
        if stale:
            raise SystemExit(f"{len(stale)} files have no current header (e.g. {stale[0]}); "
                             "run tools/sync.py with the listing first")
    else:
        summary = upstream.update_state(STATE_FILE, max_bytes=int(args.max_gb * 1e9))
        print(json.dumps({k: (len(v) if isinstance(v, list) else v)
                          for k, v in summary.items()}), flush=True)
        headers = upstream.update_headers(STATE_FILE)
    state = json.loads(STATE_FILE.read_text())
    pending = set(state.get("pending", []))
    if args.force:
        pending.add("catalog")

    # Every derivative step marks the rebuild pending before it starts, so a
    # failure part way leaves the next run (or a local retry) a rebuild to do.
    before = state.get("converted", {})
    if any(m.get("header", {}).get("layout") != "COG" for m in state["files"].values()):
        mark_pending(pending | {"catalog"})
        subprocess.run([PY, str(ROOT / "tools" / "convert_cogs.py"), "--state",
                        str(STATE_FILE)], check=True)
        if json.loads(STATE_FILE.read_text()).get("converted", {}) != before:
            pending.add("catalog")
        mark_pending(pending)

    rebuild = stale_overviews(json.loads(STATE_FILE.read_text()), args.force)
    # A thumbnail is drawn from its default overview's local file, which a
    # clean checkout does not have: rebuild that overview too.
    for coll in stale_thumbnails(json.loads(STATE_FILE.read_text()), args.force):
        d = next(x for x in overviews.for_collection(coll) if x["default"])
        ident = f"{coll}/{d['name']}"
        if ident not in rebuild and not overview_on_disk(json.loads(STATE_FILE.read_text()),
                                                         ident):
            rebuild.append(ident)
    if rebuild:
        pending.add("catalog")
        mark_pending(pending)
        subprocess.run([PY, str(ROOT / "tools" / "make_overview.py"), "--state",
                        str(STATE_FILE), "--only", *rebuild], check=True)
    thumbs = stale_thumbnails(json.loads(STATE_FILE.read_text()), args.force)
    for coll in thumbs:
        pending.add("catalog")
        mark_pending(pending)
        subprocess.run([PY, str(ROOT / "tools" / "make_thumbnail.py"),
                        str(build_catalog.CATALOG / coll)], check=True)
        # Recorded only after the render succeeded.
        state = json.loads(STATE_FILE.read_text())
        d = next(x for x in overviews.for_collection(coll) if x["default"])
        rec = state["overviews"][f"{coll}/{d['name']}"]
        if not overview_on_disk(state, f"{coll}/{d['name']}"):
            raise SystemExit(f"{coll}: the overview on disk is not the recorded one")
        state.setdefault("thumbnails", {})[coll] = {
            "digest": overviews.thumbnail_digest(d, rec["md5"]),
            "md5": build_catalog.md5_file(build_catalog.CATALOG / coll / "thumbnail.png")}
        upstream.write_json(STATE_FILE, state)

    changed = bool(pending)
    if changed:
        mark_pending(pending)
        build_catalog.build()
        state = json.loads(STATE_FILE.read_text())
        state.pop("pending", None)
        upstream.write_json(STATE_FILE, state)

    state = json.loads(STATE_FILE.read_text())
    documented = set(json.loads((ROOT / "tools" / "variables.json").read_text())["variables"])
    seen = {k.split("/")[3] for k in state["files"]}
    renders_file = ROOT / "tools" / "renders.json"
    rendered = set(json.loads(renders_file.read_text())) if renders_file.exists() else set()
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps({
        "changed": changed,
        "added": summary["added"], "changed_files": summary["changed"],
        "removed": summary["removed"], "headers_read": headers,
        "deferred": summary["deferred"],
        "overviews_rebuilt": rebuild, "thumbnails_rendered": thumbs,
        "undocumented_variables": sorted(seen - documented),
        # A new variable has no render until tools/render_ranges.py measures
        # it; the build still publishes it, drawn by no ramp.
        "unrendered_variables": sorted(seen - rendered),
    }, indent=1))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            out.write(f"changed={'true' if changed else 'false'}\n")
            out.write(f"unrendered={' '.join(sorted(seen - rendered))}\n")
    print(f"changed={changed} added={len(summary['added'])} changed_files="
          f"{len(summary['changed'])} removed={len(summary['removed'])} "
          f"deferred={len(summary['deferred'])} overviews={rebuild} thumbnails={thumbs}")
    if seen - rendered:
        print(f"unrendered variables (run tools/render_ranges.py): {sorted(seen - rendered)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

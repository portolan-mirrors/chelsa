"""Validate a seeded random sample of each collection's GeoTIFFs with rio-cogeo.

    python tools/validate_cogs.py --per-collection 20

Reads each sampled file's header and IFDs over HTTPS (no pixel data). The
files the mirror converted (not COGs upstream) are validated as their copies,
locally when present. Exits 1 when a sampled file is not a valid COG.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from build_catalog import PUBLIC, STATE_FILE, parse_files  # noqa: E402

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.pop("AWS_PROFILE", None)


def main() -> int:
    from rio_cogeo.cogeo import cog_validate

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--per-collection", type=int, default=20)
    ap.add_argument("--seed", type=int, default=110)
    args = ap.parse_args()
    if not STATE_FILE.exists():
        raise SystemExit("no state; run tools/sync.py or build_catalog.py --from-published")
    state = json.loads(STATE_FILE.read_text())
    by_coll = defaultdict(list)
    for f in parse_files(state):
        by_coll[f.collection].append(f)
    bad = 0
    for coll, files in sorted(by_coll.items()):
        files.sort(key=lambda f: f.key)
        sample = random.Random(args.seed).sample(files, min(args.per_collection, len(files)))
        sample += [f for f in files if not f.is_cog and f not in sample]
        ok = 0
        for f in sample:
            if f.is_cog:
                target = f.href
            else:
                rec = state["converted"][f.key]
                local = ROOT / "catalog" / rec["path"]
                target = str(local) if local.exists() else f"{PUBLIC}/{rec['path']}"
            valid, errors, warnings = cog_validate(target, quiet=True)
            ok += valid
            if not valid:
                bad += 1
                print(f"INVALID {target}: {errors}")
            elif warnings:
                print(f"warning {target}: {warnings}")
        print(f"{coll}: {ok}/{len(sample)} sampled files are valid COGs")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

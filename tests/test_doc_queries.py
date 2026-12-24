#!/usr/bin/env python3
"""Run every SQL and Python fence in the published docs; fail on an error or
an empty result.

The docs under catalog/ are the only copy of the queries: this reads them
from the Markdown. SQL runs in DuckDB (with httpfs and spatial), Python in a
subprocess with this interpreter. A fence preceded by ``<!-- no-rows -->``
may return no rows. The folder guides share one query shape per collection,
so the first folder guide of each collection runs; its query must return
exactly the items under that folder.

    python tests/test_doc_queries.py              # against the published URLs
    DOCS_BASE=catalog python tests/test_doc_queries.py   # before publishing
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
PUBLIC = "https://data.source.coop/portolan-mirrors/chelsa"
LOCAL = os.environ.get("DOCS_BASE")
FENCE = re.compile(r"(<!-- no-rows -->\s*)?```(sql|python)\n(.*?)```", re.S)


def docs() -> list[Path]:
    out = [CATALOG / "README.md", CATALOG / "AGENTS.md"]
    for coll in sorted(CATALOG.glob("*/collection.json")):
        cdir = coll.parent
        out += [cdir / "README.md", cdir / "AGENTS.md"]
        out += sorted(cdir.glob("*/AGENTS.md"))[:1]
        out += sorted(cdir.glob("*/*/AGENTS.md"))[:1]
    return [p for p in out if p.exists()]


def folder_items(guide: Path) -> set[str] | None:
    """The item ids a folder holds, or None for other docs."""
    cat = guide.parent / "catalog.json"
    if not cat.exists() or guide.parent == CATALOG:
        return None
    ids = set()
    for p in guide.parent.rglob("*.json"):
        if p.stem == p.parent.name:
            ids.add(p.stem)
    return ids


def localize(code: str, lang: str) -> str:
    """Point the published URLs of the catalog's own files at the local tree.
    The COG hrefs inside the index stay remote (WSL's bucket)."""
    if not LOCAL:
        return code
    return code.replace(PUBLIC, str((ROOT / LOCAL).resolve()))


def run_sql(code: str) -> list:
    con = duckdb.connect()
    con.sql("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")
    statements = [s.strip() for s in code.split(";") if s.strip()
                  and not all(line.strip().startswith("--") for line in s.strip().splitlines())]
    result = []
    for stmt in statements:
        rel = con.sql(stmt)
        if rel is not None:
            result = rel.fetchall()
            print("    " + repr(result[:3])[:300])
    return result


def run_python(code: str) -> int:
    # A reader's AWS keys must not matter: the recipes read public HTTPS URLs.
    # Run them with keys that are not valid and no AWS config. (A profile that
    # does not exist would make boto3, which rasterio loads, fail before any
    # read; that is the reader's broken setup, not the recipe's.)
    env = {k: v for k, v in os.environ.items() if k != "AWS_PROFILE"}
    env.update(AWS_CONFIG_FILE=os.devnull, AWS_SHARED_CREDENTIALS_FILE=os.devnull,
               AWS_ACCESS_KEY_ID="invalid", AWS_SECRET_ACCESS_KEY="invalid")
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                          timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip().splitlines()[-1] if proc.stderr else "failed")
    print("    " + proc.stdout.strip()[:300])
    return len(proc.stdout.strip().splitlines())


failures, ran = [], 0
for path in docs():
    for m in FENCE.finditer(path.read_text()):
        allow_empty, lang, code = bool(m.group(1)), m.group(2), localize(m.group(3), m.group(2))
        where = f"{path.relative_to(ROOT)} ({lang}, line {path.read_text()[:m.start()].count(chr(10)) + 1})"
        print(f"run {where}")
        ran += 1
        try:
            if lang == "sql":
                result = run_sql(code)
                rows = len(result)
            else:
                rows = run_python(code)
        except Exception as exc:  # noqa: BLE001 - report every failing fence
            failures.append(f"{where}: {exc}")
            continue
        if rows == 0 and not allow_empty:
            failures.append(f"{where}: returned no rows")
        expected = folder_items(path) if lang == "sql" else None
        if expected is not None and {r[0] for r in result} != expected:
            failures.append(f"{where}: returned {len(result)} items, the folder holds "
                            f"{len(expected)}")

print(f"\n{ran} fence(s) run")
if ran == 0:
    failures.append("no SQL or Python fence found under catalog/")
if failures:
    print("\n".join(f"FAIL {f}" for f in failures))
    sys.exit(1)
print("every documented query ran")

<!-- ops-sync:begin — synced from portolan-sdi/portolan-ops. Edit there, not here. -->
# Portolan agent norms

All agents MUST read this document before starting work, with no exceptions, ever. (Claude Code does not read `AGENTS.md` but imports this file via a one-line `CLAUDE.md`.) Most of this content is synced downstream from `portolan-ops`. Put repo-specific instructions in `AGENTS.md`, never in `CLAUDE.md`, which the sync overwrites.

## Ground rules

Before you start work, read [norms/repos.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md). Also read each norm the task touches: [norms/ci.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/ci.md) for a workflow or CI change, [norms/prose.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/prose.md) for prose you publish, and [norms/docs.md](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/docs.md) for docs. The [policies](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/) cover contribution, conduct, AI use, and security. Read the policy a task touches. Report a vulnerability as [SECURITY.md](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/SECURITY.md) says.

The [portolan-spec](https://github.com/portolan-sdi/portolan-spec) repo is the absolute ground truth for the Portolan spec. All other tools are downstream of it.

Before documenting any command, flag, or API, verify that it exists.

Use conventional commits always.

All tickets and PRs MUST follow the [templates](https://github.com/portolan-sdi/portolan-ops/blob/main/templates/).

GitHub applies issue forms only in the web UI. With `gh issue create`, write each form field as a `### <field label>` heading, in the form's order. Include each field the selected form requires. When the form has a Priority field, give one of `P0` to `P3` from the [priority rubric](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md#priority). Pass the form's type label with `--label`, and pass the body with `--body-file`.

## Org-wide facts

The canonical homepage is <https://www.portolan-sdi.org/>.

Community discussion happens in the [Portolan Google Group](https://groups.google.com/g/portolan) and the [Portolan channel](https://cloudnativegeo.slack.com/archives/C0A1JBH9529) in Cloud-Native Geo Slack. Planning happens in [org-level GitHub projects](https://github.com/orgs/portolan-sdi/projects/1).

Files between `ops-sync` markers are synced from [portolan-ops](https://github.com/portolan-sdi/portolan-ops). They are overwritten on every sync run. To change one, edit it in portolan-ops.

One canonical home per fact. If a value like a color, URL, or policy line exists in portolan-ops, link to it rather than copying it.
<!-- ops-sync:end -->

# CHELSA V2.1 climatologies: git-backed Portolan mirror

The tools and the tracked metadata of a Portolan catalog of CHELSA V2.1
(WSL's bucket `chelsa02` on SWITCH's object store,
`https://zhc-c.s3.cloud.switch.ch`), published to Source Cooperative at
`s3://portolan-mirrors/chelsa` and served at
<https://data.source.coop/portolan-mirrors/chelsa/catalog.json>.
Tracking issue: [portolan-data#110](https://github.com/portolan-sdi/portolan-data/issues/110).
Contact: nissim@radiant.earth.

CHELSA's GeoTIFFs (about 1.05 TB, 4,403 files) are never copied, with one
exception: a file that is not a COG upstream (in 2026-12 only `swb`) gets a
lossless COG copy, made and checked pixel by pixel by
`tools/convert_cogs.py`. The overviews, the converted copy, the item indexes
and the metadata are the only bytes this repository publishes.

### Edit the generator, not its output

`tools/build_catalog.py` writes every STAC object, every `README.md` and
`AGENTS.md` under `catalog/`, and the styles; `tools/make_thumbnail.py`
renders the thumbnails. Nothing under `catalog/` is hand-written: edit the
generator. Variable definitions, the specification's units and scale, and
known quirks live in `tools/variables.json`, quoted from CHELSA's technical
specification and Brun et al. (2022). The overview definitions (sources,
bins, colours, thumbnail frames) live in `tools/overviews.py`. Each item's
`default` render (colormap and rescale) comes from `tools/renders.json`,
which `tools/render_ranges.py` measures; rerun it when a variable is added. Item JSON,
subcatalogs, `items.parquet`, `overview-*.tif` and `cog/` are git-ignored:
they are built and published, never committed.

### State

`work/state/upstream.json` holds the bucket listing, the MD5 and header of
every file, the overviews' records and the converted copies; it is published
at `sync/upstream.json` in the bucket. `tools/build_catalog.py
--from-published` rebuilds the whole tree from it, so a fresh clone needs no
hashing; it replaces `work/state/upstream.json` with the published state. A
`pending` field means a sync still has to rebuild. A file with no MD5 yet
(over the per-run hashing budget) is left out of the build until a later run
hashes it. Never hand-edit the state.

### Publishing

CI publishes: `.github/workflows/sync.yml` (weekly, after a change upstream)
and `.github/workflows/publish.yml` (on every push to main, while that
commit is still the tip), both with the org's OIDC role. To publish by hand
from the VM:

```bash
eval "$(~/.cargo/bin/source-coop creds --format env)"
env -u AWS_PROFILE .venv/bin/python tools/publish.py --via-proxy --confirm \
  && env -u AWS_PROFILE .venv/bin/python tools/publish_state.py --via-proxy --confirm
```

`tools/publish.py` runs `tools/preflight.py` first, uploads only changed files
and never deletes. `tools/publish_state.py` refuses a state with a pending
rebuild. This repository does not use `portolan push`. The data.source.coop
gateway drops object metadata, so a publish through it cannot match the
converted COG's recorded MD5 and uploads that one file (about 300 MB) again;
CI writes to the bucket directly, where the metadata stays.

### Validation

`python3 tests/run_all.py` after a build. `tests/test_doc_queries.py` runs the
documented queries (published URLs, or `DOCS_BASE=catalog` before a publish).
Run `portolan check catalog --data-scope local`: the default data scope reads
the bytes of all 4,403 upstream files over HTTP.

### Upstream facts that are easy to get wrong

- The file headers, not the technical specification, give the scale and
  offset; they disagree for `tas`/`tasmax`/`tasmin` (kelvin in the files),
  `bio03` and `bio12`. The grid is 43200 x 20880, not 20800 rows.
- `clt` is on a coarser grid (0.025 degree) that reaches 90 N.
- `esd`, `hsd`, `mds`, `sfd` have no published definition or unit.
- The bucket serves CORS (`*`) but does not expose `Content-Range`.

# CHELSA V2.1 climatologies: Portolan mirror

The build tools and the tracked metadata of a [Portolan](https://www.portolan-sdi.org/)
catalog of [CHELSA V2.1](https://www.chelsa-climate.org/), the 30 arc second
(about 1 km) global climatologies by Karger et al. at WSL: monthly
climatologies for 1981-2010, the bioclimatic and derived variables, and the
CMIP6 futures (five ISIMIP3b models, three scenarios, three periods).

- Published catalog: <https://data.source.coop/portolan-mirrors/chelsa/catalog.json>
  ([data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/chelsa/catalog.json),
  [Source Cooperative](https://source.coop/portolan-mirrors/chelsa))
- Source: bucket `chelsa02` on `https://zhc-c.s3.cloud.switch.ch` (public,
  anonymous reads), and [EnviDat](https://www.envidat.ch/dataset/chelsa-climatologies)
- Tracking issue: [portolan-data#110](https://github.com/portolan-sdi/portolan-data/issues/110)
- Contact: nissim@radiant.earth

## What it publishes

Three collections:

| Collection | Items | Files | Item |
|---|---:|---:|---|
| `monthly-climatologies` | 11 | 132 | one variable for 1981-2010, with 12 monthly assets |
| `bioclim` | 86 | 86 | one variable for one period |
| `cmip6` | 2,205 | 4,185 | one variable, period, model and scenario (`chelsa:model`, `chelsa:scenario`, `chelsa:period`) |

Each item links CHELSA's GeoTIFFs in place with their size, MD5
(`file:checksum`), scale, offset, nodata and unit. Each collection also has
`items.parquet` (its stac-geoparquet index), two RGBA overview COGs at
1/15 degree with a MapLibre style each, a framed thumbnail, a variables table
with units, scale and offset, and the citation CHELSA asks for (`sci:doi`,
`sci:citation`, `cite-as`). The `swb` file, which is not a COG upstream, is
published as a lossless COG copy with the original linked as its `source`.

CHELSA's daily and monthly time series and the V1.2 archive are out of scope.

## Build

Prerequisites: Python 3.12, the GDAL command-line tools (`gdal_translate`,
`gdal_rasterize`, `gdalwarp`; `apt install gdal-bin`), and Node.js for the STAC
validator.

```bash
uv venv -p 3.12 .venv
uv pip install -p .venv -r requirements.txt 'rashid>=0.5.2,<0.6.0'
npm install --global stac-node-validator@2.0.0
source .venv/bin/activate                 # puts rashid on PATH for the gates
unset AWS_PROFILE                         # WSL's bucket is read anonymously
python tools/sync.py --max-gb 2000        # list, hash, headers, convert, overviews, build
python tests/run_all.py                   # gates on the full tree
DOCS_BASE=catalog python tests/test_doc_queries.py
python tools/validate_cogs.py             # rio cogeo validate on a sample per collection
```

A first run reads every multipart-uploaded file once to hash it: 1,381 files,
641.5 GB. That took about two hours at 16 parallel reads (85 to 93 MB/s) and
costs nothing. The other 3,022 files' MD5s are their ETags. To rebuild the tree
from the published state instead, with no hashing:
`.venv/bin/python tools/build_catalog.py --from-published`.

| Tool | Does |
|---|---|
| `tools/upstream.py` | Lists the bucket anonymously, hashes new or replaced files, reads headers, keeps the state |
| `tools/convert_cogs.py` | Makes a checked, lossless COG copy of a file that is not a COG upstream |
| `tools/make_overview.py` | Builds the overview COGs that `tools/overviews.py` defines |
| `tools/make_thumbnail.py` | Renders a collection's framed thumbnail over Esri World Light Gray |
| `tools/render_ranges.py` | Measures each variable's 2nd-98th percentile and picks its ramp, into the committed `tools/renders.json`, from which every item gets a `default` render (a browser draws uint16 and float COGs only through one) |
| `tools/build_catalog.py` | Writes every STAC object, index, README, agent guide and style |
| `tools/sync.py` | Runs the above for what changed |
| `tools/compare_published.py` | Compares every tracked catalog file with its published copy |
| `tools/preflight.py` | Refuses a publish of an unbuilt tree, or a local file that does not match its metadata |
| `tools/publish.py`, `tools/publish_state.py` | Upload the catalog, then the state |
| `tools/validate_cogs.py` | Runs `rio cogeo validate` on a seeded sample per collection |

## How this mirror stays current

`.github/workflows/sync.yml` runs every Monday with no agent or person in the
loop. CHELSA V2.1 is versioned and changes rarely, but WSL adds files (the
snowfall variables `esd`, `hsd`, `mds` and `sfd` arrived in December 2026), so a
weekly check catches a new or replaced file within a week.

1. It downloads the state the published catalog was built from
   (`sync/upstream.json` in the bucket: each file's size, ETag, MD5 and header).
2. It lists `chelsa/global/climatologies/` and `chelsa/global/bioclim/`
   anonymously, about 4,400 objects in five list calls.
3. Files whose size and ETag match the state are left alone. When nothing
   changed, the run stops there and publishes nothing.
4. A new or replaced file has its MD5 taken from its ETag, or streamed (at
   most 200 GB a run; the rest waits for the next run and stays out of the
   catalog until then), and its header read. A new non-COG file is converted.
   An overview whose sources changed is rebuilt with its thumbnail, and the
   tree is regenerated.
5. The job gates the tree with the same tests as CI and publishes the catalog.
   It publishes the state last, so a failed run is retried the next week. A
   second job commits the tracked files that changed. A third, on every run,
   checks that the tree rebuilt from the published state equals main and runs
   the documented queries. A fourth opens an issue on failure (and closes it
   after a clean run), and leaves a notice when a run published a change,
   listing any variable `tools/variables.json` does not document yet.

Credentials come from the org's OIDC role
(`arn:aws:iam::939788573396:role/source-coop-portolan-mirrors`). The
repository stores no secret. `publish.yml` publishes main after every push to
it. `docs-check.yml` runs the documented queries weekly and compares the
publication with main.

GitHub disables a scheduled workflow after 60 days without repository
activity. A quiet upstream can let the schedule lapse, so check the Actions
tab when CHELSA announces new data.

## Citation

CHELSA's authors ask for both:

- Karger, D.N., Conrad, O., Böhner, J., Kawohl, T., Kreft, H., Soria-Auza,
  R.W., Zimmermann, N.E., Linder, H.P., Kessler, M. (2017). Climatologies at
  high resolution for the earth's land surface areas. Scientific Data 4,
  170122. <https://doi.org/10.1038/sdata.2017.122>
- Karger, D.N., Conrad, O., Böhner, J., Kawohl, T., Kreft, H., Soria-Auza,
  R.W., Zimmermann, N.E., Linder, H.P., Kessler, M. (2021). Climatologies at
  high resolution for the earth's land surface areas. EnviDat.
  <https://doi.org/10.16904/envidat.228.v2.1>

The CHELSA-BIOCLIM+ variables also cite Brun et al. (2022),
<https://doi.org/10.5194/essd-14-5573-2022>.

## License

The code in this repository is under the [LICENSE](LICENSE). The data is
WSL's, under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).

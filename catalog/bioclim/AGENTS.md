# Agent guide: CHELSA V2.1 bioclimatic and derived variables (observed)

Read the [README](README.md) for the variables table, units and citation. This guide is about getting correct answers.

## Find items

Query the stac-geoparquet index, not the item JSON:

```sql
SELECT id, "chelsa:variable", "chelsa:period"
FROM read_parquet('https://data.source.coop/portolan-mirrors/chelsa/bioclim/items.parquet')
WHERE "chelsa:variable" LIKE 'bio%'
ORDER BY id;
```

## Read pixels

Every href is an HTTPS URL that GDAL reads with range requests. Read a window, never the whole 43200 x 20880 grid (about 1.8 GB as 16-bit integers):

```python
import duckdb, rasterio
from rasterio.windows import from_bounds
href = duckdb.sql("""SELECT assets.data.href
    FROM read_parquet('https://data.source.coop/portolan-mirrors/chelsa/bioclim/items.parquet')
    WHERE id = 'bio12-1981-2010'""").fetchall()[0][0]
with rasterio.open(href) as ds:
    win = from_bounds(5.9, 45.8, 10.5, 47.8, ds.transform)  # Switzerland
    a = ds.read(1, window=win, masked=True) * ds.scales[0] + ds.offsets[0]
print(a.shape, round(float(a.mean()), 1))
```

## Join keys

- `chelsa:variable` and `chelsa:period` name a layer in every collection; the CMIP6 collection adds `chelsa:model` and `chelsa:scenario`.
- Every 30 arc second file shares one grid (origin -180.000139, 83.999861; pixel 1/120 degree), so pixels align across variables, periods, models and collections with no resampling. The exceptions are on another grid and do not align with the others: `cltmax`, `cltmean`, `cltmin`, `cltrange` (14401 x 7201 pixels of 0.025 degree). Resample them (or the others) onto one grid before you compare pixels.

## CRS

EPSG:4326, pixel-is-area. A pixel is 1/120 degree: about 0.93 km north-south everywhere, and 0.93 km x cos(latitude) east-west, so a pixel mean over a large area weights the poles too much. Weight by cos(latitude) or reproject to an equal-area CRS before you average or count. The grid's outer edges sit half an arc-second off whole degrees (specification, section 4).

## Quirks that produce silently wrong answers

- The stored integers are not physical values. Apply `raster:scale` and `raster:offset`; numpy and DuckDB do not.
- Nodata is per file (`nodata` on each asset): 65535 for most unsigned files, 32767 for `cmi`, -9999 for the float snowfall files. Mask it before arithmetic.
- `bio03`: the file and the technical specification disagree (scale 0.1 in the specification, 0.001 in the file). The file's own scale and offset give the physical value; use them.
- `bio12`: the file and the technical specification disagree (scale 0.1 in the specification, 1 in the file). The file's own scale and offset give the physical value; use them.
- `swb`: The file's own metadata is a copy of bio01's (variable bio01, Mean Annual Near-Surface Air Temperature, °C). Do not trust it. The file is also a striped GeoTIFF with no overviews, not a COG.

## Related collections

- [CHELSA V2.1 monthly climatologies (observed)](../monthly-climatologies/collection.json)
- [CHELSA V2.1 CMIP6 futures (ISIMIP3b, 2011-2100)](../cmip6/collection.json)

## Provenance

Items, sizes and MD5s come from the listing of `s3://chelsa02` on https://zhc-c.s3.cloud.switch.ch and the GeoTIFF headers; `chelsa:source_updated` is the object's LastModified. The overviews come from `tools/make_overview.py` and record their sources' ETags in the published sync state.

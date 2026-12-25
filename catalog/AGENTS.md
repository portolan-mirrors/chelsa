# Agent guide: CHELSA V2.1 climatologies

The root is <https://data.source.coop/portolan-mirrors/chelsa/catalog.json>. Three collections: `monthly-climatologies`, `bioclim`, `cmip6`. Each has an `items.parquet` index; query it rather than crawling the item JSON.

## One question across collections

Annual mean temperature (bio01) at Zurich, observed and in every future. HTTPS has no listing, so name the indexes:

```sql
SELECT collection, id, assets.data.href AS href
FROM read_parquet([
    'https://data.source.coop/portolan-mirrors/chelsa/monthly-climatologies/items.parquet',
    'https://data.source.coop/portolan-mirrors/chelsa/bioclim/items.parquet',
    'https://data.source.coop/portolan-mirrors/chelsa/cmip6/items.parquet'
], union_by_name = true)
WHERE "chelsa:variable" = 'bio01'
ORDER BY collection, id
LIMIT 50;
```

Then read each href at the point with rasterio and apply the asset's `raster:scale` and `raster:offset`; the [bioclim README](bioclim/README.md) has the recipe, checked against the GeoTIFF's own header.

## What to know first

- Stored values are integers, except the float32 snowfall files: physical = stored x `raster:scale` + `raster:offset`, per asset. Compute in floating point.
- Monthly temperatures are in kelvin; bioclim temperatures in °C.
- Ocean cells hold values although CHELSA is a land product.
- `chelsa:variable` + `chelsa:period` (+ `chelsa:model` + `chelsa:scenario` for futures) identify a layer, and all 30 arc second layers share one pixel grid.
- WSL's bucket is read anonymously; no account is needed.

## CRS

EPSG:4326, pixel-is-area. On the main 30 arc second grid a pixel is 1/120 degree: about 0.93 km north-south everywhere, and 0.93 km x cos(latitude) east-west, so a pixel mean over a large area weights the poles too much. Weight by cos(latitude) or reproject to an equal-area CRS before you average or count. That grid's outer edges sit half an arc-second off whole degrees (specification, section 4). The cloud cover files (`clt` and its bioclim summaries) are on a 0.025 degree grid instead; each asset's `proj:shape` and `proj:transform` give its exact grid.

## Structure

Structural links are relative; the root carries an absolute `self` link. Rows of `items.parquet` carry absolute links, since a row has no folder. Bioclim items sit in one subcatalog per variable, CMIP6 items in variable and period subcatalogs, following WSL's folder layout.

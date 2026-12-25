# CHELSA V2.1 monthly climatologies (observed)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/chelsa/monthly-climatologies/collection.json) · [Source repository](https://github.com/portolan-mirrors/chelsa) · [Report a problem](https://github.com/portolan-mirrors/chelsa/issues) · [Hosting repository](https://source.coop/portolan-mirrors/chelsa)

Long-term monthly means for 1981-2010 from CHELSA V2.1: one map per calendar month of temperature (mean, minimum, maximum), precipitation, cloud cover, climate moisture index, relative humidity, potential evapotranspiration, shortwave radiation, wind speed and vapour pressure deficit, downscaled from ERA5 to 30 arc seconds (about 1 km). Not every file is on the 30 arc second grid: `clt` (14401 x 7201 pixels of 0.025 degree) do not align with the others. Resample onto one grid before you compare pixels. Each item links CHELSA's GeoTIFFs in place on WSL's public SWITCH object store; nothing is copied. `items.parquet` indexes every item. Read the [agent guide](AGENTS.md) before you query; the stored integers need the scale and offset on each asset.

## About the data

CHELSA (Climatologies at high resolution for the earth's land surface areas) is made by Dirk N. Karger and colleagues at the Swiss Federal Institute for Forest, Snow and Landscape Research WSL. The technical specification describes it as "downscaled model output temperature and precipitation estimates at a horizontal resolution of 30 arc sec": the temperature algorithm "is mainly based on statistical downscaling of atmospheric temperatures", and the precipitation algorithm "incorporates orographic predictors including wind fields, valley exposition, and boundary layer height, with a subsequent bias correction" ([specification, section 1](https://www.envidat.ch/dataset/2adb0c83-4653-4337-af28-f75c63ab7c74/resource/61fff0a7-6abb-45f7-a5f6-48f6e2c24851/download/chelsa_file_specification.pdf)). Version 2 is forced by ERA5 instead of ERA-Interim and corrects precipitation for gauge undercatch (section 6).

Each item is one variable for 1981-2010, with one asset per calendar month (`month-01` to `month-12`). A month's map is the mean over the 30 years of that month. clt, cmi, hurs, pet, rsds, sfcWind and vpd come from CHELSA-BIOCLIM+ ([Brun et al. 2022](https://doi.org/10.5194/essd-14-5573-2022)).

11 items over 132 GeoTIFFs (38 GB in WSL's bucket), generated from the bucket listing.

## Variables

Each value is stored as an integer (or float). Physical value = stored value x scale + offset. The scale and offset are in each GeoTIFF's header, which GDAL applies when asked (rasterio: `ds.scales`, `ds.offsets`), and on each asset as `raster:scale` and `raster:offset`. Names and units are the file's own `variable_long_name` and `variable_unit` tags.

| Variable | Name (from the file) | Unit (from the file) | Scale | Offset | Type, nodata | Defined by |
|---|---|---|---:|---:|---|---|
| `clt` | Total Cloud Cover Percentage | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `cmi` | Monthly Climate Moisture Index | kg m-2 month-1 | 0.1 | 0 | int16, 32767 | [Brun et al. 2022][brun] |
| `hurs` | Near-Surface Relative Humidity | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `pet` | Monthly Potential Evapotranspiration | kg m-2 month-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `pr` | Precipitation | kg m-2 month-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `rsds` | Surface Downwelling Shortwave Flux in Air | W m-2 | 1 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `sfcWind` | Near-Surface Wind Speed | m s-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `tas` | Daily Mean Near-Surface Air Temperature | K | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `tasmax` | Daily Maximum Near-Surface Air Temperature | K | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `tasmin` | Daily Minimum Near-Surface Air Temperature | K | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `vpd` | Vapor Pressure Deficit | Pa | 0.1 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |

[spec]: https://www.envidat.ch/dataset/2adb0c83-4653-4337-af28-f75c63ab7c74/resource/61fff0a7-6abb-45f7-a5f6-48f6e2c24851/download/chelsa_file_specification.pdf
[brun]: https://essd.copernicus.org/articles/14/5573/2022/

Definitions, from the source the table names:

- `clt`: The cloud area fraction represents the fraction of a grid cell that is covered by clouds across the entire atmospheric column, as seen from the Earth's surface or the top of the atmosphere.
- `cmi`: The climate moisture index (cmi, Hogg, 1997), i.e., the difference between precipitation and potential evapotranspiration (pet).
- `hurs`: Near-surface relative humidity; all hurs data are reported as percentages.
- `pet`: Potential evapotranspiration, calculated with the Penman-Monteith equation (GeoTIFF note).
- `pr`: "Amount" means mass per unit area. "Precipitation" in the earth's atmosphere means precipitation of water in all phases.
- `rsds`: Surface downwelling shortwave radiation.
- `sfcWind`: Near-surface wind speed.
- `tas`: Daily mean air temperatures at 2 metres from hourly ERA5 data.
- `tasmax`: Daily maximum air temperatures at 2 metres from hourly ERA5 data.
- `tasmin`: Daily minimum air temperatures at 2 metres from hourly ERA5 data.
- `vpd`: Vapor pressure deficit.

## Quickstart

Read July tas (mean daily air temperature, K) at a point (Zurich). The value the catalog's `raster:scale` and `raster:offset` give must equal the value GDAL computes from the GeoTIFF's own header:

```python
import duckdb, rasterio
row = duckdb.sql("""
    SELECT assets."month-07".href, assets."month-07"."raster:scale",
           assets."month-07"."raster:offset"
    FROM read_parquet('https://data.source.coop/portolan-mirrors/chelsa/monthly-climatologies/items.parquet')
    WHERE id = 'tas-1981-2010'""").fetchall()[0]
href, scale, offset = row
with rasterio.open(href) as ds:
    raw = int(next(ds.sample([(8.5417, 47.3769)]))[0])
    from_header = raw * ds.scales[0] + ds.offsets[0]
from_catalog = raw * scale + offset
assert abs(from_catalog - from_header) < 1e-6, (from_catalog, from_header)
print(href.rsplit('/', 1)[-1], raw, round(from_catalog, 2))
```

The item ids are `<variable>-<period>`: the variable keeps CHELSA's case (`sfcWind`). The [agent guide](AGENTS.md) has recipes for the item index, windows and comparisons.

## Maps

- `overview-tas-07.tif` (default style and thumbnail): Mean daily air temperature in July, 1981-2010. CHELSA's July tas climatology (stored in kelvin), shown in degrees Celsius (kelvin minus 273.15).
- `overview-pr-07.tif`: Precipitation in July, 1981-2010. CHELSA's July pr climatology, in kg m-2 per month (mm).

The overviews are classed RGBA pictures at 1/15 degree, masked to land with Natural Earth 1:50m polygons. Do not read values from them. Their colours:

`overview-tas-07`:

| Colour | Class |
|---|---|
| `#313695` | below -10 °C |
| `#4A7BB7` | -10 to 0 °C |
| `#80B7D6` | 0 to 5 °C |
| `#BDE2EE` | 5 to 10 °C |
| `#EEF8DF` | 10 to 14 °C |
| `#FEEEA5` | 14 to 18 °C |
| `#FDBF71` | 18 to 22 °C |
| `#F67B4A` | 22 to 26 °C |
| `#DA372A` | 26 to 30 °C |
| `#A50026` | 30 °C and above |

`overview-pr-07`:

| Colour | Class |
|---|---|
| `#FFF7FB` | below 5 mm |
| `#ECE7F2` | 5 to 10 mm |
| `#D0D1E6` | 10 to 25 mm |
| `#A6BDDB` | 25 to 50 mm |
| `#74A9CF` | 50 to 100 mm |
| `#3690C0` | 100 to 200 mm |
| `#0570B0` | 200 to 400 mm |
| `#045A8D` | 400 to 800 mm |
| `#023858` | 800 mm and above |

## Known limitations

- CHELSA is a land product, but the grids also hold values over the oceans. Treat values over the sea as filler, not as a marine climatology.
- The monthly temperatures (`tas`, `tasmin`, `tasmax`) are in kelvin. The technical specification lists them in °C with an offset of -273.15, but the files carry offset 0 and unit K. The bioclim temperatures are in °C.
- `clt` is on a coarser grid (0.025 degree, 14401 x 7201, to 90N) than the other variables (1/120 degree, 43200 x 20880, to 84N).
- `tas`: the file and the technical specification disagree (offset -273.15 in the specification, 0 in the file; unit °C in the specification, K in the file). The file's own scale and offset give the physical value; use them.
- `tasmax`: the file and the technical specification disagree (offset -273.15 in the specification, 0 in the file; unit °C in the specification, K in the file). The file's own scale and offset give the physical value; use them.
- `tasmin`: the file and the technical specification disagree (offset -273.15 in the specification, 0 in the file; unit °C in the specification, K in the file). The file's own scale and offset give the physical value; use them.
- WSL's bucket sends CORS headers (`Access-Control-Allow-Origin: *`) but exposes only `ETag` and `x-amz-request-id`, not `Content-Range`. GDAL and rasterio are unaffected.

## Citation and license

CC0 1.0: no rights reserved. WSL asks that CHELSA be cited as ([specification, page 2](https://www.envidat.ch/dataset/2adb0c83-4653-4337-af28-f75c63ab7c74/resource/61fff0a7-6abb-45f7-a5f6-48f6e2c24851/download/chelsa_file_specification.pdf)):

- Karger, D.N., Conrad, O., Böhner, J., Kawohl, T., Kreft, H., Soria-Auza, R.W., Zimmermann, N.E., Linder, H.P. & Kessler, M. (2017) Climatologies at high resolution for the earth's land surface areas. Scientific Data 4, 170122. https://doi.org/10.1038/sdata.2017.122
- Karger, D.N., Conrad, O., Böhner, J., Kawohl, T., Kreft, H., Soria-Auza, R.W., Zimmermann, N.E., Linder, H.P. & Kessler, M. (2021) Climatologies at high resolution for the earth's land surface areas. EnviDat. https://doi.org/10.16904/envidat.228.v2.1

The CHELSA-BIOCLIM+ variables are also cited, as CHELSA's [bioclim page](https://www.chelsa-climate.org/datasets/chelsa_bioclim) gives them, as:

- Brun, P., Zimmermann, N. E., Hari, C., Pellissier, L., & Karger, D. N. (2022) Global climate-related predictors at kilometer resolution for the past and future. Earth System Science Data 14(12), 5573-5603. https://doi.org/10.5194/essd-14-5573-2022
- Brun, P., Zimmermann, N. E., Hari, C., Pellissier, L., Karger, D. N. (2022). CHELSA-BIOCLIM+ A novel set of global climate-related predictors at kilometre-resolution. EnviDat. https://www.doi.org/10.16904/envidat.332

## Provenance

Listed and hashed from `s3://chelsa02/chelsa/global/` on https://zhc-c.s3.cloud.switch.ch (anonymous). Every asset's `file:checksum` is the MD5 of the object as a multihash (`d50110` + hex): from the ETag when the object was uploaded in one part, else from one streamed read. The mirror's sync job compares the bucket listing with that state weekly; see the [source repository](https://github.com/portolan-mirrors/chelsa#how-this-mirror-stays-current).

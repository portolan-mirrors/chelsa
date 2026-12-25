# CHELSA V2.1 CMIP6 futures (ISIMIP3b, 2011-2100)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/chelsa/cmip6/collection.json) · [Source repository](https://github.com/portolan-mirrors/chelsa) · [Report a problem](https://github.com/portolan-mirrors/chelsa/issues) · [Hosting repository](https://source.coop/portolan-mirrors/chelsa)

CHELSA V2.1 climate projections for 2011-2040, 2041-2070 and 2071-2100: the monthly climatologies of pr, tas, tasmax and tasmin and the bioclimatic and derived variables, from five bias-adjusted ISIMIP3b CMIP6 models under SSP1-2.6, SSP3-7.0 and SSP5-8.5, at 30 arc seconds. Each item links CHELSA's GeoTIFFs in place on WSL's public SWITCH object store; nothing is copied. `items.parquet` indexes every item. Read the [agent guide](AGENTS.md) before you query; the stored integers need the scale and offset on each asset.

## About the data

CHELSA downscales a selection of bias-adjusted CMIP6 models rather than every model and scenario. The selection "follows the models given for the Intersectoral Impact Model Intercomparion Project (ISIMIP)" and the models "have been bias corrected using a trend-preserving bias correction following (Lange 2019)" ([specification, section 2.1](https://www.envidat.ch/dataset/2adb0c83-4653-4337-af28-f75c63ab7c74/resource/61fff0a7-6abb-45f7-a5f6-48f6e2c24851/download/chelsa_file_specification.pdf)).

| Model | Institution | Member (specification) | Member (monthly filenames) | ISIMIP3b priority |
|---|---|---|---|---:|
| GFDL-ESM4 | NOAA Geophysical Fluid Dynamics Laboratory | r1i1p1f1 | r1i1p1f1 | 1 |
| UKESM1-0-LL | Met Office Hadley Centre | r1i1p1f2 | r1i1p1f1 | 2 |
| MPI-ESM1-2-HR | Max Planck Institute for Meteorology | r1i1p1f1 | r1i1p1f1 | 3 |
| IPSL-CM6A-LR | Institut Pierre Simon Laplace | r1i1p1f1 | r1i1p1f1 | 4 |
| MRI-ESM2-0 | Meteorological Research Institute, Tsukuba | r1i1p1f1 | r1i1p1f1 | 5 |

Only the monthly filenames name an ensemble member, and items carry `chelsa:ensemble_member` only from a filename; the bioclim filenames name none. For UKESM1-0-LL the specification lists r1i1p1f2 and the monthly filenames r1i1p1f1. This mirror reports both and infers neither.

Scenarios: `ssp126` (SSP1-RCP2.6), `ssp370` (SSP3-RCP7), `ssp585` (SSP5-RCP8.5). Periods: `2011-2040`, `2041-2070`, `2071-2100`. Each item is one variable, period, model and scenario; the monthly variables carry twelve month assets, the others one `data` asset. Compare a future with the observed 1981-2010 maps in the sibling collections.

2,205 items over 4,185 GeoTIFFs (987 GB in WSL's bucket), generated from the bucket listing.

## Variables

Each value is stored as an integer (or float). Physical value = stored value x scale + offset. The scale and offset are in each GeoTIFF's header, which GDAL applies when asked (rasterio: `ds.scales`, `ds.offsets`), and on each asset as `raster:scale` and `raster:offset`. Names and units are the file's own `variable_long_name` and `variable_unit` tags.

| Variable | Name (from the file) | Unit (from the file) | Scale | Offset | Type, nodata | Defined by |
|---|---|---|---:|---:|---|---|
| `bio01` | Mean Annual Near-Surface Air Temperature | °C | 0.1 | -273.15 | uint16, 65535 | [Technical specification][spec] |
| `bio02` | Mean Diurnal Near-Surface Air Temperature Range | °C | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio03` | Isothermality | °C | 0.001 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio04` | Temperature Seasonality | °C/100 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio05` | Mean Daily Maximum Near-Surface Air Temperature of the Warmest Month | °C | 0.1 | -273.15 | uint16, 65535 | [Technical specification][spec] |
| `bio06` | Mean Daily Minimum Near-Surface Air Temperature of the Coldest Month | °C | 0.1 | -273.15 | uint16, 65535 | [Technical specification][spec] |
| `bio07` | Annual Daily Mean Near-Surface Air Temperature Range | °C | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio08` | Mean Daily Near-Surface Air Temperature of the Wettest Quarter | °C | 0.1 | -273.15 | uint16, 65535 | [Technical specification][spec] |
| `bio09` | Mean Daily Near-Surface Air Temperature of the Driest Quarter | °C | 0.1 | -273.15 | uint16, 65535 | [Technical specification][spec] |
| `bio10` | Mean Daily Mean Near-Surface Air Temperature of the Warmest Quarter | °C | 0.1 | -273.15 | uint16, 65535 | [Technical specification][spec] |
| `bio11` | Mean Daily Mean Near-Surface Air Temperature of the Quarter | °C | 0.1 | -273.15 | uint16, 65535 | [Technical specification][spec] |
| `bio12` | Annual Precipitation | kg m-2 year-1 | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio13` | Precipitation of the Wettest Month | kg m-2 month-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio14` | Precipitation of the Driest Month | kg m-2 month-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio15` | Precipitation Seasonality | kg m-2 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio16` | Mean Monthly Precipitation of the Wettest Quarter | kg m-2 month-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio17` | Mean Monthly Precipitation of the Driest Quarter | kg m-2 month-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio18` | Mean Monthly Precipitation of the Warmest Quarter | kg m-2 month-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `bio19` | Mean Monthly Precipitation of the Coldest Quarter | kg m-2 month-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `fcf` | Frost Change Frequency | count | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `fgd` | First Day of the Growing Season TREELIM | julian day | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `gdd0` | Growing Degree Days Heat Sum above 0 °C | °C | 0.1 | 0 | int32, 2147483647 | [Technical specification][spec] |
| `gdd5` | Growing Degree Days Heat Sum above 5 °C | °C | 0.1 | 0 | int32, 2147483647 | [Technical specification][spec] |
| `gdd10` | Growing Degree Days Heat Sum above 10 °C | °C | 0.1 | 0 | int32, 2147483647 | [Technical specification][spec] |
| `gddlgd0` | Last Growing Degree Day above 0 °C | julian day | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `gddlgd5` | Last Growing Degree Day above 5 °C | julian day | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `gddlgd10` | Last Growing Degree Day above 10 °C | julian day | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `gdgfgd5` | First Growing Degree Day above 5 °C | julian day | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `gdgfgd10` | First Growing Degree Day above 10 °C | julian day | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `gsl` | Growing Season Length | days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `gsp` | Accumulated Precipiation Amount on Growing Season Days | kg m-2 gls-1 | 0.1 | 0 | uint32, 2147483647 | [Technical specification][spec] |
| `gst` | Mean Temperature of Growing Season Days | °C | 0.1 | -273.15 | uint16, 65535 | [Technical specification][spec] |
| `kg0` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg1` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg2` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg3` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg4` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg5` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `lgd` | Last Day of the Growing Season TREELIM | julian day | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `ngd0` | Number of Growing Degree Days above 0 °C | number of days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `ngd5` | Number of Growing Degree Days above 5 °C | number of days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `ngd10` | Number of Growing Degree Days above 10 °C | number of days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `npp` | Net Primary Production on Land as Carbon Mass Flux | g C m-2 yr-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `pr` | Precipitation | kg m-2 month-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `scd` | Snow Cover days | days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `swe` | Snow Water Equivalent | kg m-2 year-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `tas` | Daily Mean Near-Surface Air Temperature | K | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `tasmax` | Daily Maximum Near-Surface Air Temperature | K | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `tasmin` | Daily Minimum Near-Surface Air Temperature | K | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |

[spec]: https://www.envidat.ch/dataset/2adb0c83-4653-4337-af28-f75c63ab7c74/resource/61fff0a7-6abb-45f7-a5f6-48f6e2c24851/download/chelsa_file_specification.pdf
[brun]: https://essd.copernicus.org/articles/14/5573/2022/

Definitions, from the source the table names:

The specification writes the definitions for the observed climatologies, computed from ERA5. In this collection each variable is the same quantity computed from the bias-adjusted, downscaled CMIP6 model named by `chelsa:model`, not from ERA5.

- `bio01`: Mean annual daily mean air temperatures averaged over 1 year.
- `bio02`: Mean diurnal range of temperatures averaged over 1 year.
- `bio03`: Ratio of diurnal variation to annual variation in temperatures.
- `bio04`: Standard deviation of the monthly mean temperatures.
- `bio05`: The highest temperature of any monthly daily mean maximum temperature.
- `bio06`: The lowest temperature of any monthly daily mean maximum temperature.
- `bio07`: The difference between the Maximum Temperature of Warmest month and the Minimum Temperature of Coldest month.
- `bio08`: Mean daily mean air temperatures of the wettest quarter. The wettest quarter of the year is determined (to the nearest month).
- `bio09`: Mean daily mean air temperatures of the driest quarter. The driest quarter of the year is determined (to the nearest month).
- `bio10`: Mean daily mean air temperatures of the warmest quarter. The warmest quarter of the year is determined (to the nearest month).
- `bio11`: Mean daily mean air temperatures of the coldest quarter. The coldest quarter of the year is determined (to the nearest month).
- `bio12`: Accumulated precipitation amount over 1 year.
- `bio13`: The precipitation of the wettest month.
- `bio14`: The precipitation of the driest month.
- `bio15`: The Coefficient of Variation is the standard deviation of the monthly precipitation estimates expressed as a percentage of the mean of those estimates (i.e. the annual mean).
- `bio16`: Mean monthly precipitation amount of the wettest quarter. The wettest quarter of the year is determined (to the nearest month).
- `bio17`: Mean monthly precipitation amount of the driest quarter. The driest quarter of the year is determined (to the nearest month).
- `bio18`: Mean monthly precipitation amount of the warmest quarter. The warmest quarter of the year is determined (to the nearest month).
- `bio19`: Mean monthly precipitation amount of the coldest quarter. The coldest quarter of the year is determined (to the nearest month).
- `fcf`: Number of events in which tmin or tmax go above, or below 0°C.
- `fgd`: First day of the growing season according to TREELIM (https://doi.org/10.1007/s00035-014-0124-0).
- `gdd0`: Heat sum of all days above the 0°C temperature accumulated over 1 year.
- `gdd5`: Heat sum of all days above the 5°C temperature accumulated over 1 year.
- `gdd10`: Heat sum of all days above the 10°C temperature accumulated over 1 year.
- `gddlgd0`: Last day of the year above 0°C.
- `gddlgd5`: Last day of the year above 5°C.
- `gddlgd10`: Last day of the year above 10°C.
- `gdgfgd5`: First day of the year above 5°C.
- `gdgfgd10`: First day of the year above 10°C.
- `gsl`: Length of the growing season (TREELIM).
- `gsp`: Precipitation sum accumulated on all days during the growing season based on TREELIM (https://doi.org/10.1007/s00035-014-0124-0).
- `gst`: Mean temperature of all growing season days based on TREELIM (https://doi.org/10.1007/s00035-014-0124-0).
- `kg0`: Köppen-Geiger climate classification: Köppen Geiger (Koeppen, W., Geiger, R. (1936): Handbuch der Klimatologie. Gebrüder Borntraeger, Berlin).
- `kg1`: Köppen-Geiger climate classification: Köppen Geiger without As/Aw differentiation (Koeppen & Geiger 1936).
- `kg2`: Köppen-Geiger climate classification: Köppen Geiger after Peel et al. 2007 (Peel, M. C., Finlayson, B. L., McMahon, T. A. (2007): Updated world map of the Koeppen-Geiger climate classification. Hydrology and Earth System Sciences Discussions, 4(2), 439-473).
- `kg3`: Köppen-Geiger climate classification: Wissmann 1939 (Wissmann, H. (1939): Die Klima- und Vegetationsgebiete Eurasiens. Z. Ges. Erdk. Berlin, p.81-92).
- `kg4`: Köppen-Geiger climate classification: Thornthwaite 1931 (Thornthwaite, C. W. (1931): The climates of North America: according to a new classification. Geographical Review, 21(4), 633-655).
- `kg5`: Köppen-Geiger climate classification: Troll-Pfaffen (Troll, C. & Paffen, K.H. (1964): Karte der Jahreszeitenklimate der Erde. Erdkunde 18, p5-28).
- `lgd`: Last day of the growing season according to TREELIM (https://doi.org/10.1007/s00035-014-0124-0).
- `ngd0`: Number of days at which tas > 0°C.
- `ngd5`: Number of days at which tas > 5°C.
- `ngd10`: Number of days at which tas > 10°C.
- `npp`: Net primary productivity, calculated based on the 'Miami model' (Lieth, H., 1972. Modelling the primary productivity of the earth. Nature and Resources, UNESCO, VIII, 2:5-10).
- `pr`: "Amount" means mass per unit area. "Precipitation" in the earth's atmosphere means precipitation of water in all phases.
- `scd`: Number of days with snowcover calculated using the snowpack model implementation from TREELIM (https://doi.org/10.1007/s00035-014-0124-0).
- `swe`: Amount of liquid water if snow is melted.
- `tas`: Daily mean air temperatures at 2 metres from the bias-adjusted, downscaled CMIP6 model output.
- `tasmax`: Daily maximum air temperatures at 2 metres from the bias-adjusted, downscaled CMIP6 model output.
- `tasmin`: Daily minimum air temperatures at 2 metres from the bias-adjusted, downscaled CMIP6 model output.

## Quickstart

Read bio01 for 2071-2100, GFDL-ESM4, SSP5-8.5 (°C) at a point (Zurich). The value the catalog's `raster:scale` and `raster:offset` give must equal the value GDAL computes from the GeoTIFF's own header:

```python
import duckdb, rasterio
row = duckdb.sql("""
    SELECT assets."data".href, assets."data"."raster:scale",
           assets."data"."raster:offset"
    FROM read_parquet('https://data.source.coop/portolan-mirrors/chelsa/cmip6/items.parquet')
    WHERE id = 'bio01-2071-2100-gfdl-esm4-ssp585'""").fetchall()[0]
href, scale, offset = row
with rasterio.open(href) as ds:
    raw = int(next(ds.sample([(8.5417, 47.3769)]))[0])
    from_header = raw * ds.scales[0] + ds.offsets[0]
from_catalog = raw * scale + offset
assert abs(from_catalog - from_header) < 1e-6, (from_catalog, from_header)
print(href.rsplit('/', 1)[-1], raw, round(from_catalog, 2))
```

The item ids are `<variable>-<period>`-<model>-<scenario>: the variable keeps CHELSA's case (`sfcWind`), the model is lowercased (`mpi-esm1-2-hr`). The [agent guide](AGENTS.md) has recipes for the item index, windows and comparisons.

## Maps

- `overview-bio01-change.tif` (default style and thumbnail): Warming of mean annual temperature (bio01), 2071-2100 SSP5-8.5 (GFDL-ESM4) minus 1981-2010. bio01 for 2071-2100 under SSP5-RCP8.5 from GFDL-ESM4 (ISIMIP3b priority 1) minus the observed 1981-2010 bio01, in degrees Celsius. One model and one scenario: not an ensemble estimate.
- `overview-bio12-change.tif`: Change in annual precipitation (bio12), 2071-2100 SSP5-8.5 (GFDL-ESM4) relative to 1981-2010. bio12 for 2071-2100 under SSP5-RCP8.5 from GFDL-ESM4 relative to the observed 1981-2010 bio12, in percent ((future - observed) / observed x 100; cells with an observed bio12 of 0 are nodata). One model and one scenario: not an ensemble estimate.

The overviews are classed RGBA pictures at 1/15 degree, masked to land with Natural Earth 1:50m polygons. Do not read values from them. Their colours:

`overview-bio01-change`:

| Colour | Class |
|---|---|
| `#FFFFCC` | below 1 °C |
| `#FFEDA0` | 1 to 2 °C |
| `#FED976` | 2 to 3 °C |
| `#FEB24C` | 3 to 4 °C |
| `#FD8D3C` | 4 to 5 °C |
| `#FC4E2A` | 5 to 6 °C |
| `#E31A1C` | 6 to 7 °C |
| `#BD0026` | 7 to 8 °C |
| `#800026` | 8 °C and above |

`overview-bio12-change`:

| Colour | Class |
|---|---|
| `#8C510A` | below -40 % |
| `#BF812D` | -40 to -20 % |
| `#DFC27D` | -20 to -10 % |
| `#F6E8C3` | -10 to -5 % |
| `#F5F5F5` | -5 to 5 % |
| `#C7EAE5` | 5 to 10 % |
| `#80CDC1` | 10 to 20 % |
| `#35978F` | 20 to 40 % |
| `#01665E` | 40 % and above |

## Known limitations

- CHELSA is a land product, but the grids also hold values over the oceans. Treat values over the sea as filler, not as a marine climatology.
- The specification warns: "Some of the models show spatial interpolation artefacts from the statistical downscaling employed in ISIMIP3b_BA. These artefacts are an effect of the statistical downscaling in ISIMIP3b_BA, not from CHELSA, and therefore we cannot remove them." The block edges in the warming overview are such artefacts.
- Five models and three scenarios are a sample, not the CMIP6 ensemble. Average over models before you draw a conclusion from one of them.
- The monthly temperatures are in kelvin, the bioclim temperatures in °C (see the variables table).
- `bio03`: the file and the technical specification disagree (scale 0.1 in the specification, 0.001 in the file). The file's own scale and offset give the physical value; use them.
- `bio12`: the file and the technical specification disagree (scale 0.1 in the specification, 1 in the file). The file's own scale and offset give the physical value; use them.
- `kg0`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg1`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg2`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg3`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg4`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg5`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `tas`: the file and the technical specification disagree (offset -273.15 in the specification, 0 in the file; unit °C in the specification, K in the file). The file's own scale and offset give the physical value; use them.
- `tasmax`: the file and the technical specification disagree (offset -273.15 in the specification, 0 in the file; unit °C in the specification, K in the file). The file's own scale and offset give the physical value; use them.
- `tasmin`: the file and the technical specification disagree (offset -273.15 in the specification, 0 in the file; unit °C in the specification, K in the file). The file's own scale and offset give the physical value; use them.
- WSL's bucket sends CORS headers (`Access-Control-Allow-Origin: *`) but exposes only `ETag` and `x-amz-request-id`, not `Content-Range`. GDAL and rasterio are unaffected.

## Citation and license

CC0 1.0: no rights reserved. WSL asks that CHELSA be cited as ([specification, page 2](https://www.envidat.ch/dataset/2adb0c83-4653-4337-af28-f75c63ab7c74/resource/61fff0a7-6abb-45f7-a5f6-48f6e2c24851/download/chelsa_file_specification.pdf)):

- Karger, D.N., Conrad, O., Böhner, J., Kawohl, T., Kreft, H., Soria-Auza, R.W., Zimmermann, N.E., Linder, H.P. & Kessler, M. (2017) Climatologies at high resolution for the earth's land surface areas. Scientific Data 4, 170122. https://doi.org/10.1038/sdata.2017.122
- Karger, D.N., Conrad, O., Böhner, J., Kawohl, T., Kreft, H., Soria-Auza, R.W., Zimmermann, N.E., Linder, H.P. & Kessler, M. (2021) Climatologies at high resolution for the earth's land surface areas. EnviDat. https://doi.org/10.16904/envidat.228.v2.1

## Provenance

Listed and hashed from `s3://chelsa02/chelsa/global/` on https://zhc-c.s3.cloud.switch.ch (anonymous). Every asset's `file:checksum` is the MD5 of the object as a multihash (`d50110` + hex): from the ETag when the object was uploaded in one part, else from one streamed read. The mirror's sync job compares the bucket listing with that state weekly; see the [source repository](https://github.com/portolan-mirrors/chelsa#how-this-mirror-stays-current).

# CHELSA V2.1 bioclimatic and derived variables (observed)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/chelsa/bioclim/collection.json) · [Source repository](https://github.com/portolan-mirrors/chelsa) · [Report a problem](https://github.com/portolan-mirrors/chelsa/issues) · [Hosting repository](https://source.coop/portolan-mirrors/chelsa)

The 19 bioclimatic variables (bio01 to bio19) and CHELSA's derived variables (growing degree days, growing season, Köppen-Geiger classes, snow, net primary productivity, and the CHELSA-BIOCLIM+ monthly summaries), for 1981-2010 and, for the snowfall variables, also 1941-1970 and 1991-2020, at 30 arc seconds. Not every file is on the 30 arc second grid: `cltmax`, `cltmean`, `cltmin`, `cltrange` (14401 x 7201 pixels of 0.025 degree) do not align with the others. Resample onto one grid before you compare pixels. Each item links CHELSA's GeoTIFFs in place on WSL's public SWITCH object store; nothing is copied except a lossless COG copy of `swb`, which is not cloud-optimized upstream. `items.parquet` indexes every item. Read the [agent guide](AGENTS.md) before you query; the stored integers need the scale and offset on each asset.

## About the data

The bioclimatic variables summarise the annual cycle of temperature and precipitation in the form species distribution models use (the WorldClim definitions, as CHELSA's technical specification gives them). The growing season variables follow the TREELIM model, and the CHELSA-BIOCLIM+ variables ([Brun et al. 2022](https://doi.org/10.5194/essd-14-5573-2022)) add the annual maximum, minimum, mean and range of the monthly cloud cover, climate moisture index, humidity, evapotranspiration, radiation, wind and vapour pressure deficit, and the site water balance. Each item is one variable for one period.

The snowfall variables `esd`, `hsd`, `mds` and `sfd` were added to the bucket in December 2026 for three periods. CHELSA publishes no definition for them yet (see Known limitations).

86 items over 86 GeoTIFFs (27 GB in WSL's bucket), generated from the bucket listing.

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
| `cltmax` | Maximum Monthly Total Cloud Cover Percentage | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `cltmean` | Mean Monthly Total Cloud Cover Percentage | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `cltmin` | Minimum Monhtly Total Cloud Cover Percentage | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `cltrange` | Annual Total Cloud Cover Percentage Range | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `cmimax` | Maximum Monthly Climate Moisture Index | kg m-2 month-1 | 0.1 | 0 | int16, 32767 | [Brun et al. 2022][brun] |
| `cmimean` | Mean Monthly Climate Moisture Index | kg m-2 month-1 | 0.1 | 0 | int16, 32767 | [Brun et al. 2022][brun] |
| `cmimin` | Minimum Monthly Climate Moisture Index | kg m-2 month-1 | 0.1 | 0 | int16, 32767 | [Brun et al. 2022][brun] |
| `cmirange` | Annual Climate Moisture Index Range | kg m-2 month-1 | 0.1 | 0 | int16, 32767 | [Brun et al. 2022][brun] |
| `esd` | Extreme snowfall days | not stated | 1 | 0 | float32, -9999 | File header only |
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
| `hsd` | Heavy snowfall days | not stated | 1 | 0 | float32, -9999 | File header only |
| `hursmax` | Maximum Monthly Near-Surface Relative Humidity | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `hursmean` | Mean Monthly Near-Surface Relative Humidity | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `hursmin` | Minimum Monthly Near-Surface Relative Humidity | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `hursrange` | Annual Monthly Near-Surface Relative Humidity Range | percent | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `kg0` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg1` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg2` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg3` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg4` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `kg5` | Köppen-Geiger Climate Classification | category | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `lgd` | Last Day of the Growing Season TREELIM | julian day | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `mds` | Max daily snowfall | not stated | 1 | 0 | float32, -9999 | File header only |
| `ngd0` | Number of Growing Degree Days above 0 °C | number of days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `ngd5` | Number of Growing Degree Days above 5 °C | number of days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `ngd10` | Number of Growing Degree Days above 10 °C | number of days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `npp` | Net Primary Production on Land as Carbon Mass Flux | g C m-2 yr-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `petmax` | Maximum Monthly Potential Evapotranspiration | kg m-2 month-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `petmean` | Mean Monthly Potential Evapotranspiration | kg m-2 month-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `petmin` | Minimum Monthly Potential Evapotranspiration | kg m-2 month-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `petrange` | Annual Monthly Potential Evapotranspiration Range | kg m-2 month-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `rsdsmax` | Maximum Monthly Surface Downwelling Shortwave Flux in Air | W m-2 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `rsdsmean` | Mean Monthly Surface Downwelling Shortwave Flux in Air | W m-2 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `rsdsmin` | Minimum Monthly Surface Downwelling Shortwave Flux in Air | W m-2 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `rsdsrange` | Annual Monthly Surface Downwelling Shortwave Flux in Air Range | W m-2 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `scd` | Snow Cover days | days | 1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `sfcWindmax` | Maximum Monthly Near-Surface Wind Speed | m s-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `sfcWindmean` | Mean Monthly Near-Surface Wind Speed | m s-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `sfcWindmin` | Minimum Monthly Near-Surface Wind Speed | m s-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `sfcWindrange` | Annual Monthly Near-Surface Wind Speed Range | m s-1 | 0.01 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `sfd` | Snowfall days | not stated | 1 | 0 | float32, -9999 | File header only |
| `swb` | Site water balance | not stated | 1 | 0 | int16, -32768 | [Brun et al. 2022][brun] |
| `swe` | Snow Water Equivalent | kg m-2 year-1 | 0.1 | 0 | uint16, 65535 | [Technical specification][spec] |
| `vpdmax` | Maximum Monthly Vapor Pressure Deficit | Pa | 0.1 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `vpdmean` | Mean Monthly Vapor Pressure Deficit | Pa | 0.1 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `vpdmin` | Min Monthly Vapor Pressure Deficit | Pa | 0.1 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |
| `vpdrange` | Annual Monthly Vapor Pressure Deficit Range | Pa | 0.1 | 0 | uint16, 65535 | [Brun et al. 2022][brun] |

[spec]: https://www.envidat.ch/dataset/2adb0c83-4653-4337-af28-f75c63ab7c74/resource/61fff0a7-6abb-45f7-a5f6-48f6e2c24851/download/chelsa_file_specification.pdf
[brun]: https://essd.copernicus.org/articles/14/5573/2022/

Definitions, from the source the table names:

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
- `scd`: Number of days with snowcover calculated using the snowpack model implementation from TREELIM (https://doi.org/10.1007/s00035-014-0124-0).
- `swb`: Site water balance.
- `swe`: Amount of liquid water if snow is melted.
- `cltmax`, `cltmean`, `cltmin`, `cltrange`: the annual maximum, mean, minimum and range of the monthly `clt` climatology (Brun et al. 2022: the climatologies include "annual ranges and extrema"). `clt`: The cloud area fraction represents the fraction of a grid cell that is covered by clouds across the entire atmospheric column, as seen from the Earth's surface or the top of the atmosphere.
- `cmimax`, `cmimean`, `cmimin`, `cmirange`: the annual maximum, mean, minimum and range of the monthly `cmi` climatology (Brun et al. 2022: the climatologies include "annual ranges and extrema"). `cmi`: The climate moisture index (cmi, Hogg, 1997), i.e., the difference between precipitation and potential evapotranspiration (pet).
- `hursmax`, `hursmean`, `hursmin`, `hursrange`: the annual maximum, mean, minimum and range of the monthly `hurs` climatology (Brun et al. 2022: the climatologies include "annual ranges and extrema"). `hurs`: Near-surface relative humidity; all hurs data are reported as percentages.
- `petmax`, `petmean`, `petmin`, `petrange`: the annual maximum, mean, minimum and range of the monthly `pet` climatology (Brun et al. 2022: the climatologies include "annual ranges and extrema"). `pet`: Potential evapotranspiration, calculated with the Penman-Monteith equation (GeoTIFF note).
- `rsdsmax`, `rsdsmean`, `rsdsmin`, `rsdsrange`: the annual maximum, mean, minimum and range of the monthly `rsds` climatology (Brun et al. 2022: the climatologies include "annual ranges and extrema"). `rsds`: Surface downwelling shortwave radiation.
- `sfcWindmax`, `sfcWindmean`, `sfcWindmin`, `sfcWindrange`: the annual maximum, mean, minimum and range of the monthly `sfcWind` climatology (Brun et al. 2022: the climatologies include "annual ranges and extrema"). `sfcWind`: Near-surface wind speed.
- `vpdmax`, `vpdmean`, `vpdmin`, `vpdrange`: the annual maximum, mean, minimum and range of the monthly `vpd` climatology (Brun et al. 2022: the climatologies include "annual ranges and extrema"). `vpd`: Vapor pressure deficit.

## Quickstart

Read bio01 (mean annual air temperature, °C) at a point (Zurich). The value the catalog's `raster:scale` and `raster:offset` give must equal the value GDAL computes from the GeoTIFF's own header:

```python
import duckdb, rasterio
row = duckdb.sql("""
    SELECT assets."data".href, assets."data"."raster:scale",
           assets."data"."raster:offset"
    FROM read_parquet('https://data.source.coop/portolan-mirrors/chelsa/bioclim/items.parquet')
    WHERE id = 'bio01-1981-2010'""").fetchall()[0]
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

- `overview-bio12.tif` (default style and thumbnail): Annual precipitation (bio12), 1981-2010. CHELSA's bio12, in kg m-2 per year (mm).
- `overview-bio01.tif`: Mean annual air temperature (bio01), 1981-2010. CHELSA's bio01, in degrees Celsius.

The overviews are classed RGBA pictures at 1/15 degree, masked to land with Natural Earth 1:50m polygons. Do not read values from them. Their colours:

`overview-bio12`:

| Colour | Class |
|---|---|
| `#FFFFD9` | below 100 mm |
| `#EDF8B1` | 100 to 250 mm |
| `#C7E9B4` | 250 to 500 mm |
| `#7FCDBB` | 500 to 750 mm |
| `#41B6C4` | 750 to 1000 mm |
| `#1D91C0` | 1000 to 1500 mm |
| `#225EA8` | 1500 to 2000 mm |
| `#253494` | 2000 to 3000 mm |
| `#081D58` | 3000 mm and above |

`overview-bio01`:

| Colour | Class |
|---|---|
| `#313695` | below -20 °C |
| `#4575B4` | -20 to -10 °C |
| `#74ADD1` | -10 to -5 °C |
| `#ABD9E9` | -5 to 0 °C |
| `#E0F3F8` | 0 to 5 °C |
| `#FFFFBF` | 5 to 10 °C |
| `#FEE090` | 10 to 15 °C |
| `#FDAE61` | 15 to 20 °C |
| `#F46D43` | 20 to 25 °C |
| `#D73027` | 25 to 28 °C |
| `#A50026` | 28 °C and above |

## Known limitations

- CHELSA is a land product, but the grids also hold values over the oceans. Treat values over the sea as filler, not as a marine climatology.
- `bio03`: the file and the technical specification disagree (scale 0.1 in the specification, 0.001 in the file). The file's own scale and offset give the physical value; use them.
- `bio12`: the file and the technical specification disagree (scale 0.1 in the specification, 1 in the file). The file's own scale and offset give the physical value; use them.
- `esd`: CHELSA publishes no definition or unit for this variable. Its header names it only (extreme_snowfall_days, statistic mean_of_annual_values over 30 years). It has float32 values with -9999 as nodata. Its thresholds and unit are unknown.
- `hsd`: CHELSA publishes no definition or unit for this variable. Its header names it only (heavy_snowfall_days, statistic mean_of_annual_values over 30 years). It has float32 values with -9999 as nodata. Its thresholds and unit are unknown.
- `kg0`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg1`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg2`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg3`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg4`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `kg5`: Category codes. Neither the technical specification nor CHELSA's bioclim page publishes the meaning of each code, and this mirror found no code list, so the values are opaque integers here; do not guess a class from its number.
- `mds`: CHELSA publishes no definition or unit for this variable. Its header names it only (max_daily_snowfall, statistic mean_of_annual_values over 30 years). It has float32 values with -9999 as nodata. Its thresholds and unit are unknown.
- `sfd`: CHELSA publishes no definition or unit for this variable. Its header names it only (snowfall_days, statistic mean_of_annual_values over 30 years). It has float32 values with -9999 as nodata. Its thresholds and unit are unknown.
- `swb`: Both GeoTIFFs, the upstream file and this mirror's lossless COG copy (which keeps its tags), carry metadata copied from bio01's (variable bio01, air_temperature, Mean Annual Near-Surface Air Temperature, °C); do not trust those tags. The upstream file is a striped GeoTIFF with no overviews, so the `data` asset is the COG copy and the original is the `source` asset.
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

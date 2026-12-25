# CHELSA V2.1 climatologies

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/chelsa/catalog.json) · [Source repository](https://github.com/portolan-mirrors/chelsa) · [Report a problem](https://github.com/portolan-mirrors/chelsa/issues) · [Hosting repository](https://source.coop/portolan-mirrors/chelsa)

[CHELSA](https://www.chelsa-climate.org/) (Climatologies at high resolution for the earth's land surface areas) is a global climate dataset at 30 arc seconds, about 1 km, made by Dirk N. Karger and colleagues at the Swiss Federal Institute for Forest, Snow and Landscape Research WSL by downscaling the ERA5 reanalysis and, for the future, bias-adjusted CMIP6 models. Ecologists use it to model where species can live, and it is free of use restrictions (CC0). This catalog is a Portolan mirror of version 2.1, the current version: STAC items that link WSL's GeoTIFFs in place, item indexes, variable documentation and map overviews. No GeoTIFF is copied, except a lossless COG copy of each file that is not cloud-optimized upstream (`swb`).

| Collection | Items | GeoTIFFs | Periods | Docs |
|---|---:|---:|---|---|
| [CHELSA V2.1 monthly climatologies (observed)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/chelsa/monthly-climatologies/collection.json) | 11 | 132 | 1981-2010 | [README](monthly-climatologies/README.md) · [agent guide](monthly-climatologies/AGENTS.md) |
| [CHELSA V2.1 bioclimatic and derived variables (observed)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/chelsa/bioclim/collection.json) | 86 | 86 | 1941-1970, 1981-2010, 1991-2020 | [README](bioclim/README.md) · [agent guide](bioclim/AGENTS.md) |
| [CHELSA V2.1 CMIP6 futures (ISIMIP3b, 2011-2100)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/chelsa/cmip6/collection.json) | 2,205 | 4,185 | 2011-2040, 2041-2070, 2071-2100 | [README](cmip6/README.md) · [agent guide](cmip6/AGENTS.md) |

Counts are generated from the bucket listing. The annual and monthly time series in the same bucket are not mirrored yet. Read the [agent guide](AGENTS.md) before you query.

## License and citation

[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), from WSL ([EnviDat](https://www.envidat.ch/dataset/chelsa-climatologies)). WSL asks for two citations, which each collection README gives in full: the paper (Karger et al. 2017, Scientific Data, https://doi.org/10.1038/sdata.2017.122) and the dataset (https://doi.org/10.16904/envidat.228.v2.1).

## Maintenance

Built and kept current by the scripts in the [source repository](https://github.com/portolan-mirrors/chelsa). A weekly job lists WSL's bucket and republishes only when a GeoTIFF was added, replaced or removed. Contact: [nissim@radiant.earth](mailto:nissim@radiant.earth).

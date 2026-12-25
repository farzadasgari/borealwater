# borealwater

[![tests](https://github.com/farzadasgari/borealwater/actions/workflows/tests.yml/badge.svg)](https://github.com/farzadasgari/borealwater/actions/workflows/tests.yml)
[![docs](https://readthedocs.org/projects/borealwater/badge/?version=latest)](https://borealwater.readthedocs.io)
[![PyPI](https://img.shields.io/pypi/v/borealwater)](https://pypi.org/project/borealwater/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Account-free satellite monitoring of **floods**, **peatland rewetting** and **lake chlorophyll-a** in
boreal landscapes, from open Copernicus Sentinel-1 and Sentinel-2 data.

| Module                | Satellite             | Output                                                 |
| --------------------- | --------------------- | ------------------------------------------------------ |
| `borealwater.flood`   | Sentinel-1 radar      | Weekly flood extent, flooded hectares, flood frequency |
| `borealwater.wetland` | Sentinel-2 (B8A, B11) | NDMI per zone, BACI rewetting effect                   |
| `borealwater.bloom`   | Sentinel-2 (B5, B4)   | Chlorophyll-a per lake cell, risk classes              |

- **No account, no platform.** Reads public buckets (AWS, Google Cloud Storage) directly and downloads only
  the tiles over your site.
- **Built for northern conditions.** Floodplain mask and ice/wind filter for radar floods; reference bogs
  for rewetting; water-only pixels for chlorophyll-a.

> Status: pre-release `0.1.0.dev0`. All three pipelines run end to end and reproduce the reference results
> (see `examples/`).

## Install

```bash
pip install borealwater          # after the first release
pip install -e ".[dev]"          # from a clone, for development
```

## Quick start

The conventional alias is `bow`:

```python
import borealwater as bow

# Floods: weekly flood extent on three Estonian rivers, Nov 2024 - May 2025
flood = bow.flood.run(bow.flood.estonia(), "2024-11-04", "2025-06-01", ref_year=2025)
print(flood.peak("emajogi"))  # 488 ha in the week of 10 Feb 2025 (ice jam)
flood.to_files("out/flood")  # GeoJSON layers + JSON time series

# Peatlands: rewetting effect (BACI), summers 2022-25 vs 2017-18
wet = bow.wetland.run(bow.wetland.ESTONIA_SITES, before=(2017, 2018), after=(2022, 2025))
print(wet.assessments["sirtsi"]["effect"])  # +0.038 NDMI (95% CI -0.014 to +0.091, p = 0.20)

# Lakes: weekly chlorophyll-a, summer 2025
bloom = bow.bloom.run(bow.bloom.estonia(), year=2025)
print(bloom.timeseries["peipsi"][0])
```

The first run downloads only the pixels over each site (minutes to tens of minutes); results are
cached in `~/.cache/borealwater` (or `$BOREALWATER_CACHE`), so reruns take seconds to a minute.

From the command line (Estonian presets):

```bash
borealwater flood   --start 2024-11-04 --end 2025-06-01 --ref-year 2025 --out out/flood
borealwater wetland --before 2017 2018 --after 2022 2025 --out out/wetland
borealwater bloom   --year 2025 --out out/bloom
```

Own sites: pass your own `bow.flood.FloodSite`, `bow.wetland.WetlandSite` or `bow.bloom.BloomArea`.

Documentation: <https://borealwater.readthedocs.io>

## Validation

| Module    | Independent reference                        | Result                                        |
| --------- | -------------------------------------------- | --------------------------------------------- |
| Lakes     | 40 state monitoring lab samples, summer 2025 | r = 0.82, same risk class in 80 %             |
| Floods    | Copernicus Global Flood Monitoring, 48 weeks | weekly area r = 0.81 and 0.85, same peak week |
| Peatlands | four untouched bogs (negative controls)      | no false effect; restored Sirtsi above all    |

Details and figures: [docs/validation.md](docs/validation.md); each line is one script in `examples/`.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
ruff check . && pytest                         # offline tests
BOREALWATER_NETWORK_TESTS=1 pytest             # plus smoke tests against the public buckets
sphinx-build -W -b html docs docs/_build/html
```

## Citation

See [CITATION.cff](CITATION.cff). A SoftwareX paper is in preparation.

## Licence

This project is licensed under the [MIT](LICENSE). Contains modified Copernicus Sentinel data when run (processed outputs).

## Contact

For any inquiries, please contact:

- khufarzadasgari@gmail.com
- std_farzad.asgari@khu.ac.ir

## Links

### Farzad Asgari

<div align="center">

[![github](https://img.shields.io/badge/GitHub-6e5494?style=for-the-badge&logo=github&logoColor=white)](https://github.com/farzadasgari)
[![Google Scholar Badge](https://img.shields.io/badge/Google%20Scholar-4285F4?logo=googlescholar&logoColor=fff&style=for-the-badge)](https://scholar.google.com/citations?user=Rhue_kkAAAAJ&hl=en)
[![linkedin](https://custom-icon-badges.demolab.com/badge/linkedin-0A66C2?style=for-the-badge&logo=linkedin-white&logoColor=white)](https://www.linkedin.com/in/farzad-asgari)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0008--3800--0408-A6CE39?logo=orcid&logoColor=fff&style=for-the-badge)](https://orcid.org/0009-0008-3800-0408)

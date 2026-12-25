# borealwater

Account-free satellite monitoring of **floods**, **peatland rewetting** and **lake chlorophyll-a**
in boreal landscapes, from open Copernicus Sentinel-1 and Sentinel-2 data.

- No account and no cloud platform: data is read directly from public buckets.
- Safeguards for northern conditions: floodplain mask and ice/wind filter for radar floods,
  a reference-bog BACI design for rewetting, water-only pixels for chlorophyll-a.
- Plain outputs: GeoJSON layers and JSON time series.

:::{note}
Pre-release 0.1.0.dev0. All three pipelines run end to end; the `examples/` folder reproduces
the reference results (Emajõgi flood peak 488 ha, Sirtsi rewetting effect +0.038 NDMI).
:::

```python
import borealwater as bow

result = bow.flood.run(bow.flood.estonia(), "2024-11-04", "2025-06-01", ref_year=2025)
```

```{toctree}
:maxdepth: 2
:caption: Contents

installation
quickstart
methods
validation
api/index
changelog
```

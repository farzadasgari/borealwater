# Changelog

## 0.1.0.dev0 (unreleased)

- Package skeleton: `core`, `flood`, `wetland`, `bloom`, command line, tests, documentation.
- Science functions: radar water detection, floodplain mask, weekly scene choice, NDMI, BACI effect,
  NDCI, chlorophyll-a and risk classes.
- End-to-end pipelines `bow.flood.run`, `bow.wetland.run`, `bow.bloom.run` with result objects
  (`.to_files()`, `.peak()`, `.assessments`, `.timeseries`), ported from the VeeSeire prototype and
  checked to reproduce its outputs.
- Data access without an account: Sentinel-1 GRD and Sentinel-2 L2A buckets on AWS, Copernicus DEM,
  JRC Global Surface Water and ESA WorldCover; on-disk cache keyed by site and grid.
- Bundled Natural Earth layers for Estonia (`bow.data`) and Estonian presets for every module.
- Command line: `borealwater flood|wetland|bloom`.
- Examples reproducing the three paper figures; opt-in network smoke tests.
- Settings objects `FloodSettings`, `WetlandSettings`, `BloomSettings`: every former module constant is
  a field; `run(..., settings=..., **overrides)`; settings recorded in `metadata["settings"]`; cache
  entries separated when a setting changes per-scene results.
- BACI uncertainty: `yearly_differences`, `baci_uncertainty` (percentile bootstrap within periods and
  exact permutation test); wetland assessments gain `effect_ci95`, `p_value`, `n_permutations`.
- Negative-control example on four unrestored bogs (`examples/negative_control.py`).
- Copernicus GFM comparison: `bow.flood.gfm` finds the GFM maps of the same Sentinel-1 acquisition on
  the EODC STAC catalogue and compares them week by week; `examples/gfm_comparison.py`.
- In-situ validation: `bow.bloom.match_samples` and `matchup_stats` pair water samples with the closest
  clear Sentinel-2 scene; `examples/insitu_chlorophyll.py` compares 2025 Estonian state monitoring
  chlorophyll-a with the bloom module (r = 0.82, n = 40, no local calibration).
- Fixed: bloom cache key now includes the area geometry and cell settings; wetland first runs
  quantise like cached runs, so cold and warm runs give identical numbers.

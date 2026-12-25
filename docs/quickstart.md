# Quick start

The conventional alias is `bow`.

## End to end

```python
import borealwater as bow

# Floods: weekly flood extent on three Estonian rivers, Nov 2024 - May 2025
flood = bow.flood.run(bow.flood.estonia(), "2024-11-04", "2025-06-01", ref_year=2025)
print(flood.peak("emajogi"))  # 488 ha in the week of 10 Feb 2025 (ice jam)
flood.to_files("out/flood")  # GeoJSON layers + JSON time series

# Peatlands: rewetting effect (BACI), summers 2022-25 vs 2017-18
wet = bow.wetland.run(bow.wetland.ESTONIA_SITES, before=(2017, 2018), after=(2022, 2025))
a = wet.assessments["sirtsi"]
print(a["effect"], a["effect_ci95"], a["p_value"])  # +0.038, [-0.014, +0.091], p = 0.20

# Lakes: weekly chlorophyll-a, summer 2025
bloom = bow.bloom.run(bow.bloom.estonia(), year=2025)
print(bloom.timeseries["peipsi"][0])
```

The first run downloads only the pixels over each site; everything is cached in
`~/.cache/borealwater` (override with the `BOREALWATER_CACHE` environment variable), so
changing a parameter and rerunning takes seconds to a minute.

## Changing parameters

Every pipeline takes a frozen settings object. Pass a whole object, or override single fields
as keywords; the settings used are written to `result.metadata["settings"]`.

```python
import borealwater as bow

# One field: a stricter water threshold
flood = bow.flood.run(bow.flood.estonia(), "2024-11-04", "2025-06-01", ref_year=2025, threshold_db=-19)

# A reusable set
strict = bow.wetland.WetlandSettings(max_cloud=20, weak_effect=0.02)
wet = bow.wetland.run(bow.wetland.ESTONIA_SITES, settings=strict)

bloom = bow.bloom.run(bow.bloom.estonia(), year=2025, min_cell_valid=0.6)
```

Changing a setting that alters per-scene results (for example the wetland cloud limit) uses a
separate cache entry, so cached runs never mix settings.

## Is the effect real? Negative controls

A rewetting effect means little until it is compared with bogs where nothing was done.
`examples/negative_control.py` runs the same BACI on four unrestored bogs; their effects
(-0.028 to +0.017 NDMI) are the noise level a real effect must clear. Each assessment also
carries a bootstrap interval over the summers and an exact permutation p-value:

```python
import borealwater as bow

u = bow.wetland.baci_uncertainty(before=[0.010, 0.014], after=[0.05, 0.04, 0.06, 0.05])
print(u.effect, u.low, u.high, u.p_value, u.n_permutations)
```

With only two "before" summers the permutation test has 15 arrangements, so the smallest
possible p-value is 1/15 ≈ 0.067; read the interval and p-value together.

## Checking against water samples

```python
import datetime as dt
import borealwater as bow

samples = [bow.bloom.Sample("p1", 27.45, 58.85, dt.date(2025, 8, 12), 26.0, group="Peipsi")]
matches = bow.bloom.match_samples(samples, epsg=32635, max_days=1)
print(matches[0].chl_sat, matches[0].scene_date)
```

`examples/insitu_chlorophyll.py` runs this on all 2025 state monitoring samples from Peipsi,
Võrtsjärv and Pärnu Bay: r = 0.82 over 40 match-ups, risk class agreeing in 80 % of them.

## Your own sites

```python
import borealwater as bow
from shapely.geometry import box

# A flood site is a lon/lat box. Without `orbits` every product of each day is checked,
# which works anywhere but is slow; list the relative orbits over your site to speed it up.
region = bow.flood.FloodRegion(
    sites=[bow.flood.FloodSite("kemijoki", "Kemijoki at Rovaniemi", (25.5, 66.45, 25.9, 66.55))],
    orbits=None,
    epsg=32635,  # UTM zone of the site
)

# A peatland is its centre point; a lake is any lon/lat polygon.
bog = bow.wetland.WetlandSite("mybog", "My bog", (26.0, 59.0))
lake = bow.bloom.BloomArea("mylake", "My lake", box(26.0, 58.2, 26.1, 58.3), cell_km=0.5)
```

## The science functions alone

They work on plain NumPy arrays, so they can be tried without downloading anything.

```python
import numpy as np
import borealwater as bow

water, valid = bow.flood.detect_water(np.array([[0.1, 0.005], [0.004, 0.2]]), smooth=False)
chl = bow.bloom.chlorophyll_a(bow.bloom.ndci(np.array([0.06]), np.array([0.04])))
r = bow.wetland.baci_effect(site_before=0.20, site_after=0.28, reference_before=0.22, reference_after=0.26)
print(water, chl, r.effect, bow.wetland.classify_effect(r.effect))
```

## Command line

```bash
borealwater flood   --start 2024-11-04 --end 2025-06-01 --ref-year 2025 --out out/flood
borealwater wetland --before 2017 2018 --after 2022 2025 --out out/wetland
borealwater bloom   --year 2025 --out out/bloom
```

Add `--sites emajogi,soomaa` to run only some sites, `-v` to log progress and `--cache DIR` to
choose the cache folder.

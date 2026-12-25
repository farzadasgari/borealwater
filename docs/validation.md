# Validation

Every module is checked against independent data. Each result below is reproduced by one
script in `examples/`, with no account and no local calibration.

| Module | Independent reference | Result | Script |
| --- | --- | --- | --- |
| `bow.bloom` | 40 chlorophyll-a lab samples, Estonian state monitoring, summer 2025 (±1 day) | Pearson r = 0.82, Spearman ρ = 0.87; same risk class in 80 % | `insitu_chlorophyll.py` |
| `bow.flood` | Copernicus Global Flood Monitoring (GFM), same Sentinel-1 acquisitions, 48 weeks | Weekly flood area r = 0.81 (Emajõgi) and 0.85 (Soomaa); same Emajõgi peak week (10 Feb 2025) | `gfm_comparison.py` |
| `bow.flood` | Water threshold -17, -18, -19 dB | Peak week unchanged at Emajõgi and Soomaa | — |
| `bow.wetland` | Four bogs without restoration works (negative controls) | No significant effect (all p ≥ 0.07); restored Sirtsi +0.038 NDMI, 2.2 × the largest control | `negative_control.py` |

## Lakes: satellite against lab samples

![Sentinel-2 chlorophyll-a against state monitoring samples](_static/insitu_chlorophyll.png)

Samples come from the open API of the Estonian Environment Agency. Each is paired with the
closest Sentinel-2 scene whose 3 × 3 pixel window is mostly clear water
({func}`borealwater.bloom.match_samples`). The global NDCI fit ranks waters correctly and
places 32 of 40 samples in the right risk class; it compresses the range (slope 0.47), which a
regional fit from these samples can correct.

## Floods: against Copernicus GFM

![Weekly flood area from borealwater and Copernicus GFM](_static/gfm_comparison.png)

{mod}`borealwater.flood.gfm` reads the GFM ensemble map of the very acquisition borealwater used
for each week and counts both on the land where GFM gives an answer. GFM excludes 46-59 % of
these floodplains (forest, built-up land, low-sensitivity areas); borealwater maps them all,
and through ice weeks flags rather than guesses.

## Peatlands: negative controls

![Rewetting effect at restored and untouched bogs](_static/negative_control.png)

A rewetting effect is only meaningful against bogs where nothing was done. The same BACI run
on four untouched bogs gives effects between -0.028 and +0.017 NDMI, none significant;
restored Sirtsi lies above all of them.

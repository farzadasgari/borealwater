# Examples

Each script runs one pipeline end to end on the Estonian presets, writes its JSON/GeoJSON
files and saves the figure used in the paper. Install the plotting extra first:

```bash
pip install "borealwater[examples]"
python examples/emajogi_flood.py      # flood season 2024-25, Emajõgi
python examples/sirtsi_rewetting.py   # BACI rewetting effect, Sirtsi and Ohepalu
python examples/peipsi_bloom.py       # summer 2025 chlorophyll-a, Peipsi, Võrtsjärv, Pärnu Bay
python examples/negative_control.py   # BACI on 4 unrestored bogs: the noise level of the method
python examples/insitu_chlorophyll.py # satellite vs state monitoring chlorophyll-a, summer 2025
python examples/gfm_comparison.py     # weekly flood area vs Copernicus Global Flood Monitoring
```

| Script | Expected result |
| --- | --- |
| `emajogi_flood.py` | Peak flood 488 ha in the week of 10 Feb 2025 (ice jam) |
| `sirtsi_rewetting.py` | Effect +0.038 NDMI at Sirtsi (clear), +0.007 at Ohepalu (none) |
| `peipsi_bloom.py` | Highest weekly mean 25.7 mg/m³ (Peipsi), 31.8 mg/m³ (Võrtsjärv) |
| `negative_control.py` | No significant effect on any untouched bog (-0.028 to +0.017); Sirtsi +0.038 above all of them |
| `gfm_comparison.py` | Weekly flood area vs GFM: r = 0.81 (Emajõgi, same peak week) and 0.85 (Soomaa) |
| `insitu_chlorophyll.py` | 40 match-ups within ±1 day: r = 0.82, Spearman 0.87, risk class agrees in 80 % |

First runs download only the pixels over each site and take minutes (bloom, wetland) to about
half an hour (flood). Reruns use the cache and take about a minute.

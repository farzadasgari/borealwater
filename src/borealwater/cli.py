from __future__ import annotations

from . import __version__

MODULES = {
    "flood": "weekly flood extent from Sentinel-1 radar",
    "wetland": "peatland rewetting effect from Sentinel-2 NDMI (BACI)",
    "bloom": "lake chlorophyll-a from Sentinel-2 NDCI",
}
PRESETS = ("estonia",)

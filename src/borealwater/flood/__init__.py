"""
Calm open water reflects the radar pulse away from the satellite, so it looks
dark (low VV backscatter). Flood water is water that is not there in a normal
summer and lies on the floodplain. The method:

1. calibrated VV sigma0 on a 40 m grid, 3x3 median filter (:mod:`.sar`),
2. water where sigma0 is below -18 dB (:func:`.sar.detect_water`),
3. floodplain mask from height above the nearest drainage (:mod:`.floodplain`),
4. one scene per week, the one where normal water looks most open; weeks where
   under 60 % looks open are dropped as ice or wind (:mod:`.weekly`).

End to end::

    import borealwater as bow

    result = bow.flood.run(bow.flood.estonia(), "2024-11-04", "2025-06-01", ref_year=2025)
    result.peak("emajogi")
    result.to_files("out/flood")
"""

from . import gfm
from .floodplain import floodplain_mask, height_above_nearest_water
from .pipeline import (
    FloodRegion,
    FloodResult,
    FloodSettings,
    FloodSite,
    frequency_cells,
    run,
)
from .sar import WATER_DB, detect_water, median3, to_db
from .sentinel1 import relative_orbit
from .sites import ESTONIA_SITES, estonia
from .weekly import open_share, pick_scene, week_starts

__all__ = [
    "gfm",
    "ESTONIA_SITES",
    "WATER_DB",
    "FloodRegion",
    "FloodResult",
    "FloodSettings",
    "FloodSite",
    "detect_water",
    "estonia",
    "floodplain_mask",
    "frequency_cells",
    "height_above_nearest_water",
    "median3",
    "open_share",
    "pick_scene",
    "relative_orbit",
    "run",
    "to_db",
    "week_starts",
]

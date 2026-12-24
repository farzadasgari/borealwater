"""Lake chlorophyll-a from Sentinel-2.

The Normalised Difference Chlorophyll Index (NDCI, Mishra and Mishra 2012)
uses red-edge band B5 and red band B4 over water pixels only, and is turned
into chlorophyll-a (mg/m3) with the authors' quadratic fit. Without any local
calibration it reaches r = 0.82 against Estonian state monitoring samples;
:func:`match_samples` checks it against your own lab data.

End to end::

    import borealwater as bow

    result = bow.bloom.run(bow.bloom.estonia(), year=2025)
    result.timeseries["peipsi"]
"""

from .chlorophyll import THRESHOLDS, chlorophyll_a, ndci, risk_class
from .matchup import Matchup, Sample, match_samples, matchup_stats
from .pipeline import (
    BloomArea,
    BloomResult,
    BloomSettings,
    cell_medians,
    run,
    season_weeks,
)
from .sites import estonia

__all__ = [
    "THRESHOLDS",
    "BloomArea",
    "BloomResult",
    "BloomSettings",
    "Matchup",
    "Sample",
    "cell_medians",
    "chlorophyll_a",
    "estonia",
    "match_samples",
    "matchup_stats",
    "ndci",
    "risk_class",
    "run",
    "season_weeks",
]

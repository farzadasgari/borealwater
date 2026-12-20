from __future__ import annotations
import warnings

WATER_DB = -18.0

warnings.filterwarnings(
    "ignore",
    message="All-NaN slice encountered",
    category=RuntimeWarning,
    module=__name__,
)

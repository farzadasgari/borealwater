"""Radar backscatter to a water mask."""

from __future__ import annotations

import warnings

import numpy as np

#: VV sigma0 threshold for open water, in dB.
WATER_DB = -18.0

# All-NaN windows (outside the image) are expected and stay NaN. A module-scoped
# filter is used because warnings.catch_warnings() is not thread-safe and scenes
# are processed in threads.
warnings.filterwarnings(
    "ignore",
    message="All-NaN slice encountered",
    category=RuntimeWarning,
    module=__name__,
)


def to_db(sigma0: np.ndarray) -> np.ndarray:
    """Linear sigma0 to decibels; zero or negative values become NaN."""
    s = np.asarray(sigma0, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(s > 0, 10.0 * np.log10(np.where(s > 0, s, 1.0)), np.nan)


def median3(a: np.ndarray) -> np.ndarray:
    """3x3 median filter that ignores NaN and keeps the array shape (speckle reduction)."""
    padded = np.pad(np.asarray(a, dtype=np.float64), 1, mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(padded, (3, 3))
    return np.nanmedian(windows, axis=(2, 3))


def detect_water(
    sigma0: np.ndarray, threshold_db: float = WATER_DB, smooth: bool = True
) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(water, valid)`` boolean grids from linear VV sigma0.

    ``valid`` marks pixels with a usable measurement; ``water`` is valid and below
    ``threshold_db`` after the optional 3x3 median filter.
    """
    db = to_db(sigma0)
    if smooth:
        db = median3(db)
    valid = np.isfinite(db)
    return valid & (np.nan_to_num(db, nan=np.inf) < threshold_db), valid

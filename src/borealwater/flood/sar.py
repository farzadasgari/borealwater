from __future__ import annotations

import warnings

import numpy as np

WATER_DB = -18.0

warnings.filterwarnings(
    "ignore",
    message="All-NaN slice encountered",
    category=RuntimeWarning,
    module=__name__,
)


def to_db(sigma0: np.ndarray) -> np.ndarray:
    s = np.asarray(sigma0, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(s > 0, 10.0 * np.log10(np.where(s > 0, s, 1.0)), np.nan)


def median3(a: np.ndarray) -> np.ndarray:
    padded = np.pad(np.asarray(a, dtype=np.float64), 1, mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(padded, (3, 3))
    return np.nanmedian(windows, axis=(2, 3))


def detect_water(
    sigma0: np.ndarray, threshold_db: float = WATER_DB, smooth: bool = True
) -> tuple[np.ndarray, np.ndarray]:
    db = to_db(sigma0)
    if smooth:
        db = median3(db)
    valid = np.isfinite(db)
    return valid & (np.nan_to_num(db, nan=np.inf) < threshold_db), valid

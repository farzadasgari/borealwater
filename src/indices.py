"""Normalised-difference indices shared by the optical modules."""

from __future__ import annotations

import numpy as np


def normalized_difference(a: np.ndarray, b: np.ndarray, min_sum: float = 0.0) -> np.ndarray:
    """``(a - b) / (a + b)``; NaN where the sum is not above ``min_sum`` or an input is NaN."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    total = a + b
    ok = np.isfinite(total) & (total > min_sum)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(ok, (a - b) / np.where(ok, total, 1.0), np.nan)

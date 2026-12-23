"""Moisture index for peatlands."""

from __future__ import annotations

import numpy as np

from ..indices import normalized_difference


def ndmi(nir: np.ndarray, swir: np.ndarray, min_sum: float = 0.02) -> np.ndarray:
    """Normalised Difference Moisture Index from reflectance: Sentinel-2 B8A (NIR) and B11 (SWIR)."""
    return normalized_difference(nir, swir, min_sum=min_sum)

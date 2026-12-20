"""Pixel masks from the Sentinel-2 Scene Classification Layer (SCL)."""

from __future__ import annotations

import numpy as np

SCL_NO_DATA = 0
SCL_CLOUD_SHADOW = 3
SCL_VEGETATION = 4
SCL_NOT_VEGETATED = 5
SCL_WATER = 6
SCL_UNCLASSIFIED = 7
SCL_CLOUD_MEDIUM = 8
SCL_CLOUD_HIGH = 9
SCL_CIRRUS = 10

#: Classes treated as cloud or shadow.
SCL_CLOUDY = (SCL_CLOUD_SHADOW, SCL_CLOUD_MEDIUM, SCL_CLOUD_HIGH, SCL_CIRRUS)
#: Classes treated as a clear view of the ground or water.
SCL_CLEAR = (SCL_VEGETATION, SCL_NOT_VEGETATED, SCL_WATER, SCL_UNCLASSIFIED)


def clear_mask(scl: np.ndarray) -> np.ndarray:
    """True where the pixel is a clear view (vegetation, bare, water, unclassified)."""
    return np.isin(scl, SCL_CLEAR)


def cloud_mask(scl: np.ndarray) -> np.ndarray:
    """True for cloud, cloud shadow and cirrus."""
    return np.isin(scl, SCL_CLOUDY)


def water_mask(scl: np.ndarray) -> np.ndarray:
    """True where SCL classifies the pixel as water."""
    return np.asarray(scl) == SCL_WATER

"""NDCI and chlorophyll-a."""

from __future__ import annotations

import numpy as np

from ..indices import normalized_difference

#: Chlorophyll-a class limits in mg/m3: low < 20 <= moderate < 50 <= elevated.
THRESHOLDS = (20.0, 50.0)
#: NDCI is clipped to this range before conversion (outside it the fit is not meaningful).
NDCI_RANGE = (-0.2, 0.6)


def ndci(red_edge: np.ndarray, red: np.ndarray, min_sum: float = 0.005) -> np.ndarray:
    """NDCI from reflectance: Sentinel-2 B5 (red edge, 705 nm) and B4 (red, 665 nm)."""
    return normalized_difference(red_edge, red, min_sum=min_sum)


def chlorophyll_a(
    ndci_values: np.ndarray, clip: tuple[float, float] = NDCI_RANGE
) -> np.ndarray:
    """Chlorophyll-a (mg/m3) = 14.039 + 86.115 NDCI + 194.325 NDCI^2 (Mishra and Mishra 2012)."""
    x = np.clip(np.asarray(ndci_values, dtype=np.float64), *clip)
    return 14.039 + 86.115 * x + 194.325 * x**2


def risk_class(
    chl: float | None, thresholds: tuple[float, float] = THRESHOLDS
) -> str | None:
    """``"low"``, ``"moderate"`` or ``"elevated"`` for a chlorophyll-a value; ``None`` if missing."""
    if chl is None or not np.isfinite(chl):
        return None
    low, high = thresholds
    return "low" if chl < low else "moderate" if chl < high else "elevated"

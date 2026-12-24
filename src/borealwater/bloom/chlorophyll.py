from __future__ import annotations

import numpy as np

from ..indices import normalized_difference

#: Chlorophyll-a class limits in mg/m3: low < 20 <= moderate < 50 <= elevated.
THRESHOLDS = (20.0, 50.0)
#: NDCI is clipped to this range before conversion (outside it the fit is not meaningful).
NDCI_RANGE = (-0.2, 0.6)


def ndci(red_edge: np.ndarray, red: np.ndarray, min_sum: float = 0.005) -> np.ndarray:
    return normalized_difference(red_edge, red, min_sum=min_sum)

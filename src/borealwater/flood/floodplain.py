from __future__ import annotations

import numpy as np
from scipy import ndimage

#: Maximum height above the nearest water, metres.
HAND_MAX = 4.0
#: Maximum distance from the nearest water, metres.
HAND_DIST = 5000.0


def height_above_nearest_water(
    dem: np.ndarray, seeds: np.ndarray, res: float
) -> tuple[np.ndarray, np.ndarray]:
    dem = np.asarray(dem, dtype=np.float64)
    seeds = np.asarray(seeds, dtype=bool) & np.isfinite(dem)
    if not seeds.any():
        raise ValueError("no water seed pixels with a valid elevation")
    dist, (ii, jj) = ndimage.distance_transform_edt(~seeds, return_indices=True)
    return dem - dem[ii, jj], dist * res


def floodplain_mask(
    dem: np.ndarray,
    seeds: np.ndarray,
    res: float,
    hand_max: float = HAND_MAX,
    dist_max: float = HAND_DIST,
) -> np.ndarray:
    hand, dist = height_above_nearest_water(dem, seeds, res)
    plain = (hand <= hand_max) & (dist <= dist_max)
    return plain | ~np.isfinite(np.asarray(dem, dtype=np.float64))

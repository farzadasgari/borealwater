"""Site, buffer and reference zones for a peatland, from a land-cover map.

The restored area is taken as the open-bog patch (ESA WorldCover classes 90
and 100) nearest the reserve centre; the buffer is a ring around it; the
reference is every other open-bog pixel at least ``ref_gap`` metres away.
The reference carries the year-to-year weather, which the BACI design removes.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

from ..core.sources import WORLDCOVER_BOG

#: Radius (m) around the centre that the site patch must touch.
SITE_RADIUS = 4500.0
#: Width (m) of the buffer ring.
BUFFER = 1000.0
#: Minimum distance (m) between site and reference.
REF_GAP = 2000.0


def build_zones(
    landcover: np.ndarray,
    res: float,
    bog_classes=WORLDCOVER_BOG,
    site_radius: float = SITE_RADIUS,
    buffer: float = BUFFER,
    ref_gap: float = REF_GAP,
) -> dict[str, np.ndarray]:
    """``{"site", "buffer", "reference"}`` boolean grids for a square grid centred on the reserve.

    Small gaps (paths, single trees) are closed so one bog is one patch; the
    largest patch touching the ``site_radius`` circle becomes the site, cut at
    ``site_radius + 2 km`` and with holes filled. Raises ``ValueError`` if no
    open bog lies within ``site_radius``.
    """
    bog = np.isin(landcover, bog_classes)
    bog = ndimage.binary_closing(bog, structure=np.ones((5, 5)), iterations=1)
    labels, _ = ndimage.label(bog, structure=np.ones((3, 3)))
    rows, cols = landcover.shape
    yy, xx = np.mgrid[0:rows, 0:cols]
    dist = np.hypot((xx - cols / 2) * res, (yy - rows / 2) * res)
    near = (dist <= site_radius) & (labels > 0)
    if not near.any():
        raise ValueError(f"no open bog within {site_radius:g} m of the centre")
    ids = np.unique(labels[near])
    best = max(ids, key=lambda i: int((labels == i).sum()))
    site = (labels == best) & (dist <= site_radius + 2000)
    site = ndimage.binary_fill_holes(site)
    d_out = ndimage.distance_transform_edt(~site) * res
    return {
        "site": site,
        "buffer": (d_out > 0) & (d_out <= buffer),
        "reference": bog & (d_out > ref_gap),
    }


def zone_mean(
    values: np.ndarray, zone: np.ndarray, min_share: float = 0.3
) -> float | None:
    """Mean of finite ``values`` in ``zone`` (4 decimals); ``None`` if under ``min_share`` of it is finite."""
    v = values[zone & np.isfinite(values)]
    return round(float(v.mean()), 4) if v.size > min_share * zone.sum() else None

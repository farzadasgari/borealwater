from dataclasses import dataclass


def _snap(v: float, res: float, rounding) -> float:
    return rounding(v / res) * res


@dataclass(frozen=True)
class Grid:
    """A raster grid: ``epsg`` CRS, ``bounds`` (west, south, east, north) in metres, ``res`` metres."""

    epsg: int
    bounds: tuple[float, float, float, float]
    res: float

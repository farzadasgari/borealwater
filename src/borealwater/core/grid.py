import math
from dataclasses import dataclass
from pyproj import Transformer

#: UTM zone 35N covers all of Estonia; other regions pass their own EPSG code.
DEFAULT_EPSG = 32635


def _snap(v: float, res: float, rounding) -> float:
    return rounding(v / res) * res


@dataclass(frozen=True)
class Grid:
    """A raster grid: ``epsg`` CRS, ``bounds`` (west, south, east, north) in metres, ``res`` metres."""

    epsg: int
    bounds: tuple[float, float, float, float]
    res: float

    @classmethod
    def from_bounds(
        cls,
        bounds: tuple[float, float, float, float],
        res: float,
        epsg: int = DEFAULT_EPSG,
    ) -> Grid:
        """Grid covering projected ``bounds``, snapped outwards to multiples of ``res``."""
        west, south, east, north = bounds
        return cls(
            epsg,
            (
                _snap(west, res, math.floor),
                _snap(south, res, math.floor),
                _snap(east, res, math.ceil),
                _snap(north, res, math.ceil),
            ),
            res,
        )

    @classmethod
    def from_lonlat_bbox(
        cls,
        bbox: tuple[float, float, float, float],
        res: float,
        epsg: int = DEFAULT_EPSG,
    ) -> Grid:
        """Grid covering a lon/lat box, snapped outwards to whole pixels."""
        to_proj = Transformer.from_crs(4326, epsg, always_xy=True)
        return cls.from_bounds(to_proj.transform_bounds(*bbox), res, epsg)

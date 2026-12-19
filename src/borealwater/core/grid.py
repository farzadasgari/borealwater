"""The analysis grid: a north-up raster in a projected CRS around one site."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

import numpy as np
import shapely
from affine import Affine
from pyproj import Transformer
from rasterio.features import rasterize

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

    @classmethod
    def from_center(
        cls,
        lonlat: tuple[float, float],
        half_size: float,
        res: float,
        epsg: int = DEFAULT_EPSG,
    ) -> Grid:
        """Square grid of side ``2 * half_size`` metres centred on a lon/lat point (not snapped)."""
        x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(*lonlat)
        return cls(
            epsg, (x - half_size, y - half_size, x + half_size, y + half_size), res
        )

    @property
    def shape(self) -> tuple[int, int]:
        """(rows, cols)."""
        west, south, east, north = self.bounds
        return round((north - south) / self.res), round((east - west) / self.res)

    @property
    def transform(self) -> Affine:
        """Affine transform of the top-left pixel corner, as rasterio expects."""
        return Affine(self.res, 0.0, self.bounds[0], 0.0, -self.res, self.bounds[3])

    @property
    def crs(self) -> str:
        return f"EPSG:{self.epsg}"

    @property
    def key(self) -> str:
        """Short, stable id of the grid, used to name cache entries."""
        text = f"{self.epsg}:{','.join(f'{b:.3f}' for b in self.bounds)}:{self.res:g}"
        return hashlib.sha1(text.encode()).hexdigest()[:10]

    def pixel_area_ha(self) -> float:
        """Area of one pixel in hectares."""
        return self.res * self.res / 10_000

    def xy_centers(self) -> tuple[np.ndarray, np.ndarray]:
        """Projected x and y of every pixel centre, each of shape :attr:`shape`."""
        rows, cols = self.shape
        c, r = np.meshgrid(np.arange(cols) + 0.5, np.arange(rows) + 0.5)
        return self.bounds[0] + c * self.res, self.bounds[3] - r * self.res

    def lonlat_centers(self) -> tuple[np.ndarray, np.ndarray]:
        """Longitude and latitude of every pixel centre."""
        x, y = self.xy_centers()
        lon, lat = Transformer.from_crs(self.epsg, 4326, always_xy=True).transform(
            x.ravel(), y.ravel()
        )
        return np.asarray(lon).reshape(self.shape), np.asarray(lat).reshape(self.shape)

    def lonlat_bounds(self) -> tuple[float, float, float, float]:
        """(west, south, east, north) of the grid in degrees."""
        return Transformer.from_crs(self.epsg, 4326, always_xy=True).transform_bounds(
            *self.bounds
        )

    def to_projected(self, geom):
        """Lon/lat shapely geometry in the grid's CRS."""
        return reproject_geometry(geom, 4326, self.epsg)

    def to_lonlat(self, geom):
        """Shapely geometry in the grid's CRS back to lon/lat."""
        return reproject_geometry(geom, self.epsg, 4326)

    def rasterize(self, geoms, all_touched: bool = False) -> np.ndarray:
        """Boolean mask of projected shapely geometries on the grid (empty list gives all False)."""
        geoms = [g for g in geoms if g is not None and not g.is_empty]
        if not geoms:
            return np.zeros(self.shape, bool)
        return rasterize(
            geoms,
            out_shape=self.shape,
            transform=self.transform,
            fill=0,
            default_value=1,
            all_touched=all_touched,
        ).astype(bool)


def reproject_geometry(geom, src_epsg: int, dst_epsg: int):
    """Shapely geometry transformed between two CRSs (axis order lon/lat, x/y)."""
    t = Transformer.from_crs(src_epsg, dst_epsg, always_xy=True)
    return shapely.transform(
        geom, lambda xy: np.column_stack(t.transform(xy[:, 0], xy[:, 1]))
    )

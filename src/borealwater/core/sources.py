from __future__ import annotations

import math

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject
from rasterio.errors import RasterioIOError

from .access import configure_gdal
from .grid import Grid

DEM_URL = (
    "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM/"
    "Copernicus_DSM_COG_10_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM.tif"
)
JRC_URL = (
    "https://storage.googleapis.com/global-surface-water/downloads2021/occurrence/"
    "occurrence_{lon}{ew}_{lat}{ns}v1_4_2021.tif"
)
WORLDCOVER_URL = (
    "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
    "ESA_WorldCover_10m_2021_v200_{ns}{lat:02d}{ew}{lon:03d}_Map.tif"
)
WORLDCOVER_BOG = (90, 100)


def _hemi(lat: int, lon: int) -> dict:
    return {
        "ns": "N" if lat >= 0 else "S",
        "ew": "E" if lon >= 0 else "W",
        "lat": abs(lat),
        "lon": abs(lon),
    }


def _tiles(grid: Grid, size: int, anchor_top: bool = False) -> list[tuple[int, int]]:
    west, south, east, north = grid.lonlat_bounds()
    lons = range(
        math.floor(west / size) * size, math.floor(east / size) * size + 1, size
    )
    lats = range(
        math.floor(south / size) * size, math.floor(north / size) * size + 1, size
    )
    if anchor_top:
        lats = range(lats.start + size, lats.stop + size, size)
    return [(lat, lon) for lat in lats for lon in lons]


def warp_to_grid(
    url: str,
    grid: Grid,
    resampling: Resampling = Resampling.bilinear,
    nodata: float | None = None,
    dtype: str = "float32",
    fill: float = np.nan,
) -> np.ndarray:
    configure_gdal()
    out = np.full(grid.shape, fill, dtype)
    with rasterio.open(f"/vsicurl/{url}") as src:
        reproject(
            source=rasterio.band(src, 1),
            destination=out,
            dst_transform=grid.transform,
            dst_crs=grid.crs,
            src_nodata=nodata if nodata is not None else src.nodata,
            dst_nodata=fill,
            resampling=resampling,
        )
    return out


def copernicus_dem(grid: Grid) -> np.ndarray:
    dem = np.full(grid.shape, np.nan, np.float32)
    for lat, lon in _tiles(grid, 1):
        try:
            part = warp_to_grid(
                DEM_URL.format(**_hemi(lat, lon)), grid, Resampling.bilinear, -32767
            )
        except RasterioIOError:
            continue
        dem = np.where(np.isnan(dem), part, dem)
    return dem


def jrc_occurrence(grid: Grid) -> np.ndarray:
    occ = np.full(grid.shape, np.nan, np.float32)
    for lat, lon in _tiles(grid, 10, anchor_top=True):
        part = warp_to_grid(
            JRC_URL.format(**_hemi(lat, lon)), grid, Resampling.max, 255
        )
        occ = np.where(np.isnan(occ), part, occ)
    return occ


def worldcover(grid: Grid) -> np.ndarray:
    out = np.zeros(grid.shape, np.uint8)
    for lat, lon in _tiles(grid, 3):
        try:
            part = warp_to_grid(
                WORLDCOVER_URL.format(**_hemi(lat, lon)),
                grid,
                Resampling.mode,
                nodata=0,
                dtype="uint8",
                fill=0,
            )
        except RasterioIOError:
            continue
        out = np.where(out == 0, part, out)
    return out

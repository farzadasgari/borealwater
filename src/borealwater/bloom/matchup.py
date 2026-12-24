from __future__ import annotations

import datetime as dt
import logging
from dataclasses import asdict, dataclass

import numpy as np
from rasterio.enums import Resampling

from ..core import sentinel2 as s2
from ..core.grid import Grid
from ..core.masks import SCL_WATER
from .chlorophyll import ndci

log = logging.getLogger(__name__)

ASSETS = ("red", "rededge1", "scl")


@dataclass(frozen=True)
class Sample:
    id: str
    lon: float
    lat: float
    date: dt.date
    chl: float
    group: str = ""  #: e.g. the lake name, used to split statistics


@dataclass(frozen=True)
class Matchup:
    sample: Sample
    scene: str | None = None
    scene_date: dt.date | None = None
    days: int | None = None
    n_water: int = 0
    ndci: float | None = None
    chl_sat: float | None = None

    def as_dict(self) -> dict:
        d = asdict(self.sample) | {
            k: v for k, v in asdict(self).items() if k != "sample"
        }
        return {
            k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in d.items()
        }


def _window(item: dict, s: Sample, epsg: int, size: int, res: float, min_water: int):
    grid = Grid.from_center(
        (s.lon, s.lat), half_size=size * res / 2, res=res, epsg=epsg
    )
    scl = s2.read_window(item["href"]["scl"], grid)
    water = scl == SCL_WATER
    if water.sum() < min_water:
        return None
    red = s2.reflectance(item["href"]["red"], grid, item["offset"])
    re1 = (
        s2.read_window(item["href"]["rededge1"], grid, Resampling.average).astype(
            np.float32
        )
        * 1e-4
        + item["offset"]
    )
    x = ndci(re1, red)[water]
    x = x[np.isfinite(x)]
    if x.size < min_water:
        return None
    return int(x.size), float(np.median(x))

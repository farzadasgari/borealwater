from __future__ import annotations
import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)

RES = 60  # metres; enough for 0.7-2.2 km cells, and fast
MAX_TILE_CLOUD = 80  # skip scenes that are almost fully cloudy tile-wide
MIN_CELL_VALID = 0.4  # share of a cell's water pixels that must be clear
SITE_RADIUS = 3000  # metres: cells used for a point site
ASSETS = ("red", "rededge1", "scl")
MONTHS = (6, 7, 8, 9)


@dataclass(frozen=True)
class BloomSettings:
    res: float = RES  #: pixel size, metres
    max_tile_cloud: float = MAX_TILE_CLOUD  #: skip scenes with more tile cloud (%)
    min_cell_valid: float = MIN_CELL_VALID  #: share of a cell that must be clear water
    site_radius: float = (
        SITE_RADIUS  #: cells within this distance (m) make a point site's value
    )
    months: tuple[int, ...] = MONTHS  #: months listed for scenes
    season_start: tuple[int, int] = (6, 2)  #: (month, day) inside the first week
    n_weeks: int = 14  #: weeks in the season
    ndci_min_sum: float = 0.005  #: B5 + B4 must exceed this for NDCI


@dataclass(frozen=True)
class BloomArea:
    id: str
    name: str
    water: object
    cell_km: float = 1.0
    inner_buffer: float = 200.0
    land: object | None = None
    center: tuple[float, float] | None = None
    zoom: float = 10
    site: dict | None = None

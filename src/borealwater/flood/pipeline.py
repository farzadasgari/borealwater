from __future__ import annotations
from dataclasses import dataclass
from collections.abc import Collection, Sequence
import re
from dataclasses import dataclass, field
import numpy as np
from ..core.grid import DEFAULT_EPSG, Grid

from ..core.grid import DEFAULT_EPSG
from .. import __version__
from .floodplain import HAND_DIST, HAND_MAX
from .sar import WATER_DB
from .weekly import MIN_COVERAGE, MIN_OPEN

RES = 40  # grid, metres
JRC_MIN = 10  # % water occurrence 1984-2021 that marks a river or lake
MIN_POLY_HA = 1.0  # smallest flood patch kept in the polygons
FREQ_CELL = 400  # metres, flood-frequency cells
REF_MONTHS = (7, 8)  # summer months for the reference water
WINTER_MONTHS = (12, 1, 2, 3)


@dataclass(frozen=True)
class FloodSettings:
    threshold_db: float = WATER_DB  #: VV sigma0 below this (dB) is water
    min_coverage: float = MIN_COVERAGE  #: share of the site a pass must cover
    min_open: int = (
        MIN_OPEN  #: % of normal water that must look open, else "Ice or wind"
    )
    hand_max: float = HAND_MAX  #: floodplain: metres above the nearest water
    hand_dist: float = HAND_DIST  #: floodplain: metres from the nearest water
    jrc_min: float = JRC_MIN  #: JRC occurrence (%) that marks permanent water
    res: float = RES  #: grid size, metres
    min_poly_ha: float = MIN_POLY_HA  #: smallest flood patch drawn as a polygon
    freq_cell: float = (
        FREQ_CELL  #: flood-frequency cell size, metres (a multiple of ``res``)
    )
    ref_months: tuple[int, ...] = (
        REF_MONTHS  #: months of the reference (normal water) season
    )
    winter_months: tuple[int, ...] = (
        WINTER_MONTHS  #: weeks in these months are flagged "Low (winter)"
    )


@dataclass(frozen=True)
class FloodSite:
    id: str
    name: str
    bbox: tuple[float, float, float, float]
    center: tuple[float, float] | None = None
    zoom: float = 10
    description: dict | None = None


@dataclass
class FloodRegion:
    sites: Sequence[FloodSite]
    land: object | None = None
    rivers: Sequence = ()
    orbits: Collection[int] | None = None
    pass_time: re.Pattern | None = None
    epsg: int = DEFAULT_EPSG


@dataclass
class _State:
    site: FloodSite
    grid: Grid
    mask: np.ndarray
    lon: np.ndarray
    lat: np.ndarray
    footprint: object
    ref: list = field(default_factory=list)
    weeks: dict = field(default_factory=dict)

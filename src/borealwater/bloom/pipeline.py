from __future__ import annotations

import datetime as dt
import hashlib
import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from rasterio.features import rasterize
from shapely.geometry import box, mapping

from .. import __version__
from ..core.geometry import feature_collection
from ..core.cache import cache_dir
from ..core.grid import Grid, reproject_geometry
from ..core.output import write_json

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


@dataclass
class _State:
    area: BloomArea
    geom: object
    grid: Grid
    aoi: np.ndarray
    cell_index: np.ndarray
    cells: list = field(default_factory=list)  # [(polygon_projected, polygon_lonlat)]
    cfg: BloomSettings = field(default_factory=BloomSettings)

    @property
    def cache_key(self) -> str:
        text = f"{self.geom.wkb_hex}|{self.area.cell_km}|{self.cfg.min_cell_valid}|{self.cfg.ndci_min_sum}|{self.grid.key}"
        return f"{self.area.id}-{hashlib.sha1(text.encode()).hexdigest()[:10]}"


@dataclass
class BloomResult:
    metadata: dict
    weeks: list[str]
    areas: list[dict]
    timeseries: dict[str, list[dict]]
    cells: list[dict]
    sites: list[dict]

    def to_files(self, out_dir: str | Path) -> list[Path]:
        out, meta = Path(out_dir), self.metadata
        return [
            write_json(
                out / "index.json",
                {
                    "metadata": meta,
                    "weeks": self.weeks,
                    "areas": self.areas,
                    "timeseries": self.timeseries,
                },
            ),
            write_json(
                out / "chlorophyll.json",
                {
                    "type": "FeatureCollection",
                    "metadata": {**meta, "dates": self.weeks},
                    "features": self.cells,
                },
            ),
            write_json(
                out / "bathing_sites.json", feature_collection(self.sites, meta)
            ),
        ]


def season_weeks(
    year: int, start: tuple[int, int] = (6, 2), n: int = 14
) -> list[dt.date]:
    first = dt.date(year, *start)
    first -= dt.timedelta(days=first.weekday())
    return [first + dt.timedelta(weeks=k) for k in range(n)]


def _prepare(area: BloomArea, epsg: int, cfg: BloomSettings | None = None) -> _State:
    cfg = cfg or BloomSettings()
    water = reproject_geometry(area.water, 4326, epsg)
    if area.land is not None:
        geom = water.difference(
            reproject_geometry(area.land, 4326, epsg).buffer(area.inner_buffer)
        )
    else:
        geom = water.buffer(-area.inner_buffer)
    grid = Grid.from_bounds(geom.bounds, cfg.res, epsg)
    step = area.cell_km * 1000
    minx, miny, maxx, maxy = geom.bounds
    cells = []
    for x in np.arange(np.floor(minx / step) * step, maxx, step):
        for y in np.arange(np.floor(miny / step) * step, maxy, step):
            c = box(x, y, x + step, y + step)
            inter = c.intersection(geom)
            if inter.area >= 0.5 * c.area:
                cells.append((inter, grid.to_lonlat(c)))
    aoi = grid.rasterize([geom])
    index = rasterize(
        [(mapping(c[0]), i) for i, c in enumerate(cells)],
        out_shape=grid.shape,
        transform=grid.transform,
        fill=-1,
        dtype="int32",
    )
    log.info("%s: %d cells of %.1f km", area.id, len(cells), area.cell_km)
    return _State(area, geom, grid, aoi, index, cells, cfg)


def cell_medians(
    values: np.ndarray,
    ok: np.ndarray,
    cell_index: np.ndarray,
    totals: np.ndarray,
    min_valid: float = MIN_CELL_VALID,
) -> np.ndarray:
    out = np.full(len(totals), np.nan)
    ids, vals = cell_index[ok], values[ok]
    if not ids.size:
        return out
    order = np.argsort(ids, kind="stable")
    ids, vals = ids[order], vals[order]
    uniq, starts = np.unique(ids, return_index=True)
    for u, s, e in zip(uniq, starts, [*starts[1:], ids.size], strict=True):
        if u >= 0 and totals[u] and (e - s) / totals[u] >= min_valid:
            out[u] = float(np.median(vals[s:e]))
    return out


def _scene(item: dict, st: _State):
    f = cache_dir("bloom", "scenes", st.cache_key) / f"{item['id']}.npz"
    if f.exists():
        z = np.load(f)
        return (
            None
            if z["cells"].size == 0
            else (z["cells"], float(z["cloud"]), float(z["valid"]))
        )
    res = _compute_scene(item, st)
    if res is None:
        np.savez(f, cells=np.zeros(0), cloud=0.0, valid=0.0)
    else:
        np.savez(f, cells=res[0], cloud=res[1], valid=res[2])
    return res

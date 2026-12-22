from __future__ import annotations

import logging
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from shapely.geometry import box
from shapely.ops import unary_union

from .. import __version__
from ..core.cache import cache_dir
from ..core.geometry import (
    as_multipolygon,
    feature,
    feature_collection,
    mask_to_geometry,
)
from ..core.grid import DEFAULT_EPSG, Grid
from ..core.output import write_json
from ..core.sources import copernicus_dem, jrc_occurrence
from .floodplain import HAND_DIST, HAND_MAX, floodplain_mask
from .sar import WATER_DB, detect_water
from .sentinel1 import scene_date, sigma0_on_grid
from .weekly import MIN_COVERAGE, MIN_OPEN

log = logging.getLogger(__name__)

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


@dataclass
class FloodResult:
    metadata: dict
    dates: list[str]
    sites: list[dict]
    timeseries: dict[str, list[dict]]
    extent: list[dict]
    reference: list[dict]
    frequency: list[dict]
    layers: dict[str, dict] = field(default_factory=dict, repr=False)

    def peak(self, site_id: str) -> dict | None:
        """The week with the largest flood (excess) area at a site."""
        rows = [r for r in self.timeseries[site_id] if r.get("excess_ha") is not None]
        return max(rows, key=lambda r: r["excess_ha"]) if rows else None

    def to_files(self, out_dir: str | Path) -> list[Path]:
        """Write ``index.json``, ``extent.json``, ``reference_water.json`` and ``frequency.json``."""
        out = Path(out_dir)
        meta = self.metadata
        return [
            write_json(
                out / "index.json",
                {
                    "metadata": meta,
                    "dates": self.dates,
                    "sites": self.sites,
                    "timeseries": self.timeseries,
                },
            ),
            write_json(out / "extent.json", feature_collection(self.extent, meta)),
            write_json(
                out / "reference_water.json", feature_collection(self.reference, meta)
            ),
            write_json(
                out / "frequency.json",
                feature_collection(
                    self.frequency,
                    {
                        **meta,
                        "period": meta["period"],
                        "frequency_of": "weeks with data",
                    },
                ),
            ),
        ]


def _prepare(site: FloodSite, region: FloodRegion, res: float = RES) -> _State:
    grid = Grid.from_lonlat_bbox(site.bbox, res, region.epsg)
    aoi = box(*site.bbox)
    keep = aoi.intersection(region.land) if region.land is not None else aoi
    mask = grid.rasterize([grid.to_projected(keep)])
    lon, lat = grid.lonlat_centers()
    log.info(
        "%s: grid %d x %d at %d m, %.0f km2 on land",
        site.id,
        grid.shape[1],
        grid.shape[0],
        res,
        mask.sum() * grid.pixel_area_ha() / 100,
    )
    return _State(site, grid, mask, lon, lat, aoi)


def _cached_sigma0(scene: dict, st: _State) -> np.ndarray | None:
    f = (
        cache_dir("flood", "sigma0", f"{st.site.id}-{st.grid.key}")
        / f"{scene['id']}.npy"
    )
    if f.exists():
        a = np.load(f)
        return None if a.size == 1 else a.astype(np.float32)
    s0 = sigma0_on_grid(scene, st.lon, st.lat)
    if s0 is None:
        np.save(f, np.zeros(1, np.float16))
        return None
    s0 = s0.astype(np.float16)
    np.save(f, s0)
    return s0.astype(np.float32)


def _process(
    scene: dict, st: _State, threshold_db: float, min_coverage: float
) -> dict | None:
    try:
        s0 = _cached_sigma0(scene, st)
    except Exception as e:
        log.warning("%s / %s failed: %s", scene["id"], st.site.id, e)
        return None
    if s0 is None:
        return None
    water, valid = detect_water(s0, threshold_db)
    valid &= st.mask
    cov = valid.sum() / st.mask.sum()
    if cov < min_coverage:
        return None
    return {
        "id": scene["id"],
        "date": scene_date(scene).isoformat(),
        "water": water & valid,
        "valid": valid,
        "coverage": float(cov),
    }


def _floodplain(
    st: _State, ref: np.ndarray, rivers: Sequence, cfg: FloodSettings
) -> np.ndarray:
    f = cache_dir("flood", "floodplain") / f"{st.site.id}-{st.grid.key}.npz"
    if f.exists():
        z = np.load(f)
        dem, jrc = z["dem"], z["jrc"]
    else:
        dem, jrc = copernicus_dem(st.grid), jrc_occurrence(st.grid)
        np.savez_compressed(f, dem=dem, jrc=jrc)
    lines = st.grid.rasterize(
        [st.grid.to_projected(r) for r in rivers], all_touched=True
    )
    seeds = ref | lines | (np.nan_to_num(jrc) >= cfg.jrc_min)
    if not (seeds & np.isfinite(dem)).any():
        return np.ones(st.grid.shape, bool)
    return floodplain_mask(dem, seeds, st.grid.res, cfg.hand_max, cfg.hand_dist)


def _reference(results: list[dict], shape: tuple[int, int]) -> np.ndarray:
    if not results:
        return np.zeros(shape, bool)
    water = np.sum([r["water"] for r in results], axis=0)
    seen = np.sum([r["valid"] for r in results], axis=0)
    return (water / np.maximum(seen, 1) >= 0.5) & (seen > 0)


def _lonlat_multipolygon(mask: np.ndarray, grid: Grid, min_ha: float) -> dict | None:
    g = mask_to_geometry(
        mask, grid.transform, min_ha, simplify=grid.res * 0.6, connectivity=8
    )
    return None if g is None else as_multipolygon(grid.to_lonlat(g))


def frequency_cells(
    grid: Grid,
    excess_count: np.ndarray,
    seen: np.ndarray,
    site_id: str,
    cell: float = FREQ_CELL,
    min_pct: float = 5,
) -> list[dict]:
    k = int(cell // grid.res)
    h, w = (grid.shape[0] // k) * k, (grid.shape[1] // k) * k
    ex = excess_count[:h, :w].reshape(h // k, k, w // k, k).sum(axis=(1, 3))
    sn = seen[:h, :w].reshape(h // k, k, w // k, k).sum(axis=(1, 3))
    out = []
    for i, j in zip(*np.nonzero(sn > 0), strict=True):
        pct = 100 * ex[i, j] / sn[i, j]
        if pct < min_pct:
            continue
        x0, y0 = grid.bounds[0] + j * cell, grid.bounds[3] - (i + 1) * cell
        out.append(
            feature(
                grid.to_lonlat(box(x0, y0, x0 + cell, y0 + cell)),
                {"site": site_id, "frequency_pct": int(round(pct))},
            )
        )
    return out

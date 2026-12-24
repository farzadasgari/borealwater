"""End-to-end weekly chlorophyll-a for lakes and coastal waters: :func:`run`.

Per area: a 60 m grid, map cells of ``cell_km``, every summer Sentinel-2 L2A
scene of the covering MGRS tiles, then per scene the median chlorophyll-a of
the clear water pixels in each cell (SCL class 6, NDCI after Mishra and
Mishra 2012). A week's value per cell is the median over that week's scenes.
"""

from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import hashlib
import logging
import warnings
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np
from rasterio.enums import Resampling
from rasterio.features import rasterize
from shapely.geometry import Point, box, mapping

from .. import __version__
from ..core import sentinel2 as s2
from ..core.cache import cache_dir
from ..core.geometry import feature, feature_collection
from ..core.grid import DEFAULT_EPSG, Grid, reproject_geometry
from ..core.masks import SCL_CLOUDY, SCL_WATER
from ..core.output import write_json
from .chlorophyll import THRESHOLDS, chlorophyll_a, ndci, risk_class

log = logging.getLogger(__name__)

RES = 60  # metres; enough for 0.7-2.2 km cells, and fast
MAX_TILE_CLOUD = 80  # skip scenes that are almost fully cloudy tile-wide
MIN_CELL_VALID = 0.4  # share of a cell's water pixels that must be clear
SITE_RADIUS = 3000  # metres: cells used for a point site
ASSETS = ("red", "rededge1", "scl")
MONTHS = (6, 7, 8, 9)


@dataclass(frozen=True)
class BloomSettings:
    """Every method choice of the bloom pipeline. The defaults are the ones used in the paper.

    Change one with ``run(..., min_cell_valid=0.5)`` or pass ``settings=BloomSettings(...)``.
    The settings used are written into the output metadata.
    """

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
    """A lake or coastal water body.

    ``water`` is its outline (lon/lat). Pixels within ``inner_buffer`` metres of
    the shore are dropped (mixed pixels, reeds): measured inwards from the
    outline, or, if ``land`` is given (for a sea box), outwards from the land.
    ``site`` is an optional point of interest (``id``, ``name``, ``lonlat``).
    """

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
        """Names the per-scene cache: area geometry, cells and the settings that change cell values."""
        text = f"{self.geom.wkb_hex}|{self.area.cell_km}|{self.cfg.min_cell_valid}|{self.cfg.ndci_min_sum}|{self.grid.key}"
        return f"{self.area.id}-{hashlib.sha1(text.encode()).hexdigest()[:10]}"


@dataclass
class BloomResult:
    """Output of :func:`run`. ``timeseries[area_id]`` has one row per week."""

    metadata: dict
    weeks: list[str]
    areas: list[dict]
    timeseries: dict[str, list[dict]]
    cells: list[dict]
    sites: list[dict]

    def to_files(self, out_dir: str | Path) -> list[Path]:
        """Write ``index.json``, ``chlorophyll.json`` and ``bathing_sites.json``."""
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
    """``n`` Mondays from the week containing ``start`` (month, day)."""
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
    """Median of ``values[ok]`` per cell, where at least ``min_valid`` of the cell's ``totals`` is ok."""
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
    """(per-cell chl-a medians, cloud % over the area, valid %), or ``None`` if the tile misses the area."""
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


def _compute_scene(item: dict, st: _State):
    scl = s2.read_window(item["href"]["scl"], st.grid)
    in_tile = st.aoi & (scl > 0)
    if in_tile.sum() < 0.05 * st.aoi.sum():
        return None
    cloud_pct = 100.0 * (np.isin(scl, SCL_CLOUDY) & in_tile).sum() / in_tile.sum()
    water = (scl == SCL_WATER) & in_tile
    if not water.any():
        return np.full(len(st.cells), np.nan), cloud_pct, 0.0
    red_dn = s2.read_window(item["href"]["red"], st.grid, Resampling.average).astype(
        np.float32
    )
    re_dn = s2.read_window(
        item["href"]["rededge1"], st.grid, Resampling.average
    ).astype(np.float32)
    x = ndci(
        re_dn * 1e-4 + item["offset"],
        red_dn * 1e-4 + item["offset"],
        min_sum=st.cfg.ndci_min_sum,
    )
    ok = water & (red_dn > 0) & (re_dn > 0) & np.isfinite(x)
    chl = chlorophyll_a(np.where(ok, x, 0.0))
    totals = np.bincount(
        st.cell_index[in_tile & (st.cell_index >= 0)], minlength=len(st.cells)
    )
    return (
        cell_medians(chl, ok, st.cell_index, totals, st.cfg.min_cell_valid),
        cloud_pct,
        100.0 * ok.sum() / in_tile.sum(),
    )


def _r1(v):
    return None if v is None or not np.isfinite(v) else round(float(v), 1)


def _summarise_area(result: BloomResult, st: _State, weeks, per_week) -> None:
    area = st.area
    weekly = np.full((len(weeks), len(st.cells)), np.nan)
    ts = []
    for k, obs in enumerate(per_week):
        if obs:
            with warnings.catch_warnings():
                warnings.simplefilter(
                    "ignore", RuntimeWarning
                )  # all-NaN cells stay NaN
                weekly[k] = np.nanmedian(np.vstack([o[0] for o in obs]), axis=0)
        vals = weekly[k][np.isfinite(weekly[k])]
        ts.append(
            {
                "week": weeks[k].isoformat(),
                "chl_mean": _r1(vals.mean()) if vals.size else None,
                "chl_p90": _r1(np.percentile(vals, 90)) if vals.size else None,
                "valid_pixels_pct": (
                    round(100.0 * vals.size / len(st.cells)) if st.cells else 0
                ),
                "cloud_cover_pct": round(min(o[1] for o in obs)) if obs else 100,
                "scenes": len(obs),
                "sensor": "Sentinel-2 MSI L2A",
            }
        )
    result.timeseries[area.id] = ts
    for i, (_, ll) in enumerate(st.cells):
        vals = [_r1(v) for v in weekly[:, i]]
        if any(v is not None for v in vals):
            result.cells.append(feature(ll, {"area": area.id, "chl": vals}))
    if area.site:
        p = st.grid.to_projected(Point(*area.site["lonlat"]))
        near = [
            i for i, c in enumerate(st.cells) if c[0].distance(p) <= st.cfg.site_radius
        ]
        series = []
        for k in range(len(weeks)):
            v = weekly[k, near]
            v = v[np.isfinite(v)]
            chl = _r1(v.mean()) if v.size else None
            series.append(
                {"week": weeks[k].isoformat(), "chl": chl, "risk": risk_class(chl)}
            )
        result.sites.append(
            {
                "type": "Feature",
                "properties": {
                    "id": area.site["id"],
                    "name": area.site["name"],
                    "area": area.id,
                    "series": series,
                },
                "geometry": {"type": "Point", "coordinates": list(area.site["lonlat"])},
            }
        )
    center = area.center or tuple(area.water.centroid.coords[0])
    result.areas.append(
        {
            "id": area.id,
            "name": area.name,
            "cell": area.cell_km,
            "center": list(center),
            "zoom": area.zoom,
            "sensor": "Sentinel-2 MSI L2A (ESA Copernicus)",
        }
    )


def run(
    areas: Sequence[BloomArea],
    year: int,
    settings: BloomSettings | None = None,
    *,
    epsg: int = DEFAULT_EPSG,
    workers: int = 8,
    **overrides,
) -> BloomResult:
    """Weekly chlorophyll-a for every area over one summer (default: 14 weeks from early June).

    Any :class:`BloomSettings` field can be given as a keyword, e.g. ``n_weeks=16``.
    """
    cfg = replace(settings or BloomSettings(), **overrides)
    weeks = season_weeks(year, cfg.season_start, cfg.n_weeks)

    def week_of(d: dt.date) -> int:
        return (d - weeks[0]).days // 7

    meta = {
        "demo": False,
        "source": "Copernicus Sentinel-2 L2A (ESA), via AWS Open Data (sentinel-cogs)",
        "processing_level": "Experimental indicator",
        "quality": "Uncalibrated",
        "generated_by": f"borealwater {__version__} (borealwater.bloom)",
        "generated_at": dt.datetime.now(dt.timezone.utc)
        .replace(microsecond=0)
        .isoformat(),
        "method": "NDCI (B05, B04) to chlorophyll-a after Mishra & Mishra (2012); SCL water pixels only; weekly median per cell",
        "disclaimer": "Real Sentinel-2 observations. Chlorophyll-a is an uncalibrated estimate for relative change, "
        "not a measurement. Not bathing advice.",
        "units": "mg/m3 (chlorophyll-a, estimated)",
        "thresholds_mg_m3": {
            "low": f"<{THRESHOLDS[0]:g}",
            "moderate": f"{THRESHOLDS[0]:g}-{THRESHOLDS[1]:g}",
            "elevated": f">={THRESHOLDS[1]:g}",
        },
        "attribution": f"Contains modified Copernicus Sentinel data {year}",
        "settings": asdict(cfg),
    }
    result = BloomResult(meta, [w.isoformat() for w in weeks], [], {}, [], [])
    for area in areas:
        st = _prepare(area, epsg, cfg)
        tiles = s2.mgrs_tiles(st.geom, st.grid)
        listed = [it for t in tiles for it in s2.list_items(t, year, cfg.months)]
        with cf.ThreadPoolExecutor(workers) as ex:
            items = [
                i
                for i in ex.map(
                    lambda it: s2.get_item(it, ASSETS, epsg, cfg.max_tile_cloud), listed
                )
                if i
            ]
        items = [i for i in items if 0 <= week_of(i["datetime"].date()) < len(weeks)]
        log.info(
            "%s: tiles %s, %d candidate scenes", area.id, ", ".join(tiles), len(items)
        )

        def work(item, st=st):
            try:
                return item, _scene(item, st)
            except Exception as e:  # one broken scene must not stop a run
                log.warning("%s %s failed: %s", st.area.id, item["id"], e)
                return item, None

        per_week: list[list] = [[] for _ in weeks]
        with cf.ThreadPoolExecutor(workers) as ex:
            for item, res in ex.map(work, items):
                if res is not None:
                    per_week[week_of(item["datetime"].date())].append(res)
        _summarise_area(result, st, weeks, per_week)
    return result

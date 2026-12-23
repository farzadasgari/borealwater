from __future__ import annotations

import concurrent.futures as cf
import hashlib
import logging
import warnings
from collections.abc import Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from shapely.geometry import box

from .. import __version__
from ..core import sentinel2 as s2
from ..core.cache import cache_dir
from ..core.geometry import feature_collection
from ..core.grid import DEFAULT_EPSG, Grid
from ..core.masks import SCL_CLEAR
from ..core.output import write_json
from ..core.sources import worldcover
from ..indices import normalized_difference
from .baci import CLEAR_EFFECT, WEAK_EFFECT
from .zones import BUFFER, REF_GAP, SITE_RADIUS, build_zones

log = logging.getLogger(__name__)

RES = 20  # metres
HALF_SIZE = 9000  # analysis box half-width, metres
CELL = 200  # map cells, metres
MAX_CLOUD = 40  # tile cloud cover, %
MIN_CLEAR = 0.6  # share of the site that must be clear for a scene to count
MONTHS = (6, 7, 8)


@dataclass(frozen=True)
class WetlandSettings:
    res: float = RES  #: pixel size, metres
    half_size: float = HALF_SIZE  #: half-width of the square analysis box, metres
    cell: float = CELL  #: map-cell size, metres (a multiple of ``res``)
    max_cloud: float = MAX_CLOUD  #: skip scenes with more tile cloud (%)
    min_clear: float = (
        MIN_CLEAR  #: share of the site that must be clear for a scene to count
    )
    months: tuple[int, ...] = MONTHS  #: months that make up a "summer"
    site_radius: float = (
        SITE_RADIUS  #: the site patch must touch this circle around the centre, metres
    )
    buffer: float = BUFFER  #: width of the buffer ring, metres
    ref_gap: float = REF_GAP  #: minimum distance between site and reference, metres
    clear_effect: float = CLEAR_EFFECT  #: effect above this is a clear signal
    weak_effect: float = WEAK_EFFECT  #: effect above this is a weak signal

    def scene_cache_tag(self) -> str:
        """Extra cache-name part when a setting that changes per-scene results differs from the default."""
        keys = (self.min_clear, self.site_radius, self.buffer, self.ref_gap)
        if keys == (MIN_CLEAR, SITE_RADIUS, BUFFER, REF_GAP):
            return ""
        return "-" + hashlib.sha1(repr(keys).encode()).hexdigest()[:8]


ASSETS = ("scl", "nir08", "swir16", "green")
STATUS = {"clear": "green", "weak": "amber", "none": "red"}


@dataclass(frozen=True)
class WetlandSite:
    id: str
    name: str
    center: tuple[float, float]
    zoom: float = 11.5
    restored_ha: int | None = None
    ditches_km: int | None = None
    works: str | None = None
    restoration_date: str | None = None
    description: dict | None = None


@dataclass
class _State:
    site: WetlandSite
    grid: Grid
    zones: dict
    cell: np.ndarray
    cells: list
    cfg: WetlandSettings = field(default_factory=WetlandSettings)
    years: dict = field(default_factory=dict)


@dataclass
class WetlandResult:
    index: dict
    boundaries: list[dict]
    wetness: list[dict]
    open_water: list[dict]
    layers: dict[str, dict] = field(default_factory=dict, repr=False)

    @property
    def metadata(self) -> dict:
        return self.index["metadata"]

    @property
    def assessments(self) -> dict[str, dict]:
        return self.index["assessments"]

    @property
    def timeseries(self) -> dict[str, list[dict]]:
        return self.index["timeseries"]

    def to_files(self, out_dir: str | Path) -> list[Path]:
        """Write ``index.json``, ``boundaries.json``, ``wetness.json``, ``open_water.json``, ``ground_motion.json``."""
        out, meta = Path(out_dir), self.metadata
        return [
            write_json(out / "index.json", self.index),
            write_json(
                out / "boundaries.json", feature_collection(self.boundaries, meta)
            ),
            write_json(out / "wetness.json", feature_collection(self.wetness, meta)),
            write_json(
                out / "open_water.json", feature_collection(self.open_water, meta)
            ),
            write_json(
                out / "ground_motion.json",
                {"type": "FeatureCollection", "metadata": meta, "features": []},
            ),
        ]


def _cells(zones: dict, grid: Grid, cell: float) -> tuple[np.ndarray, list]:
    k = int(cell // grid.res)
    n = grid.shape[0]
    ids = np.full(grid.shape, -1, np.int32)
    cells = []
    site, buf = zones["site"], zones["buffer"]
    for i in range(0, n, k):
        for j in range(0, grid.shape[1], k):
            s, b = site[i : i + k, j : j + k].mean(), buf[i : i + k, j : j + k].mean()
            if s >= 0.5 or b >= 0.5:
                x0, y1 = grid.bounds[0] + j * grid.res, grid.bounds[3] - i * grid.res
                ids[i : i + k, j : j + k] = len(cells)
                cells.append(
                    (
                        "site" if s >= b else "buffer",
                        grid.to_lonlat(box(x0, y1 - cell, x0 + cell, y1)),
                    )
                )
    return ids, cells


def _prepare(
    site: WetlandSite, epsg: int, cfg: WetlandSettings | None = None
) -> _State:
    cfg = cfg or WetlandSettings()
    grid = Grid.from_center(site.center, cfg.half_size, cfg.res, epsg)
    f = cache_dir("wetland", "worldcover") / f"{site.id}-{grid.key}.npy"
    if f.exists():
        wc = np.load(f)
    else:
        wc = worldcover(grid)
        np.save(f, wc)
    zones = build_zones(
        wc, cfg.res, site_radius=cfg.site_radius, buffer=cfg.buffer, ref_gap=cfg.ref_gap
    )
    log.info(
        "%s: site %.0f ha, buffer %.0f ha, reference %.0f ha of open bog",
        site.id,
        *(z.sum() * grid.pixel_area_ha() for z in zones.values()),
    )
    ids, cells = _cells(zones, grid, cfg.cell)
    return _State(site, grid, zones, ids, cells, cfg)


def _scenes(st: _State, years: Sequence[int], workers: int) -> list[dict]:
    tile = s2.mgrs_tile(*st.site.center)
    listed = [it for y in years for it in s2.list_items(tile, y, st.cfg.months)]
    with cf.ThreadPoolExecutor(workers) as ex:
        items = [
            x
            for x in ex.map(
                lambda it: s2.get_item(it, ASSETS, st.grid.epsg, st.cfg.max_cloud),
                listed,
            )
            if x
        ]
    log.info(
        "%s: tile %s, %d items listed, %d usable",
        st.site.id,
        tile,
        len(listed),
        len(items),
    )
    return items


def _process(item: dict, st: _State) -> dict | None:
    f = (
        cache_dir(
            "wetland", "scenes", f"{st.site.id}-{st.grid.key}{st.cfg.scene_cache_tag()}"
        )
        / f"{item['id']}.npz"
    )
    if f.exists():
        z = np.load(f)
        return (
            None
            if z["ndmi"].size == 1
            else {
                "date": item["date"],
                "ndmi": z["ndmi"].astype(np.float32),
                "water": z["water"],
            }
        )
    scl = s2.read_window(item["href"]["scl"], st.grid)
    clear = np.isin(scl, SCL_CLEAR)
    result = None
    if clear[st.zones["site"]].mean() >= st.cfg.min_clear:
        nir, swir, green = (
            s2.reflectance(item["href"][b], st.grid, item["offset"]) for b in ASSETS[1:]
        )
        ndmi = np.where(clear, normalized_difference(nir, swir, min_sum=0.02), np.nan)
        ndmi = ndmi.astype(np.float16).astype(np.float32)
        with np.errstate(invalid="ignore", divide="ignore"):
            water = np.where(
                clear, ((green - nir) / (green + nir) > 0).astype(np.uint8), 255
            ).astype(np.uint8)
        result = {"date": item["date"], "ndmi": ndmi, "water": water}
    if result is None:
        np.savez_compressed(
            f, ndmi=np.zeros(1, np.float16), water=np.zeros(1, np.uint8)
        )
    else:
        np.savez_compressed(
            f, ndmi=result["ndmi"].astype(np.float16), water=result["water"]
        )
    return result


def summer_composites(results: list[dict], years: Sequence[int]) -> dict[int, dict]:
    out = {}
    for y in years:
        rs = [r for r in results if int(r["date"][:4]) == y]
        if not rs:
            continue
        w = np.stack([r["water"] for r in rs]).astype(np.float32)
        w[w == 255] = np.nan
        with np.errstate(invalid="ignore"), _quiet():
            out[y] = {
                "ndmi": np.nanmedian(np.stack([r["ndmi"] for r in rs]), axis=0),
                "water": np.nanmean(w, axis=0),
                "scenes": len(rs),
            }
    return out


@contextmanager
def _quiet():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        yield


def run(
    sites: Sequence[WetlandSite],
    years: Sequence[int] = tuple(range(2017, 2026)),
    before: tuple[int, int] = (2017, 2018),
    after: tuple[int, int] = (2022, 2025),
    settings: WetlandSettings | None = None,
    *,
    epsg: int = DEFAULT_EPSG,
    workers: int = 10,
    **overrides,
) -> WetlandResult:
    cfg = replace(settings or WetlandSettings(), **overrides)
    years = list(years)
    states = []
    for site in sites:
        st = _prepare(site, epsg, cfg)
        items = _scenes(st, years, workers)
        with cf.ThreadPoolExecutor(workers) as ex:
            results = [
                r for r in ex.map(lambda it, st=st: _process(it, st), items) if r
            ]
        st.years = summer_composites(results, years)
        log.info(
            "%s: scenes per summer %s",
            site.id,
            {y: v["scenes"] for y, v in st.years.items()},
        )
        states.append(st)
    return _summarise(states, years, before, after, cfg)


def _metadata(states, before, after) -> dict:
    first = states[0].site if states else WetlandSite("", "", (0, 0))
    return {
        "demo": False,
        "source": "Copernicus Sentinel-2 L2A (AWS Open Data, sentinel-cogs); ESA WorldCover 2021 v200",
        "processing_level": "Experimental: summer NDMI medians, before-after-control-impact comparison",
        "quality": "Experimental",
        "generated_by": f"borealwater {__version__} (borealwater.wetland)",
        "units": "NDMI (dimensionless, -1..1, higher = wetter); open water in ha",
        "restoration_date": first.restoration_date,
        "restoration_works": first.works,
        "before": [f"{before[0]}-07", f"{before[1]}-07"],
        "after": [f"{after[0]}-07", f"{after[1]}-07"],
        "method": (
            "Summer (June-August) per-pixel median NDMI = (B8A-B11)/(B8A+B11) over clear Sentinel-2 L2A pixels, 20 m. "
            "Site: the open bog (ESA WorldCover 2021 classes 90/100) around the reserve centre; buffer: 1 km ring; "
            "reference: other open bog in an 18 x 18 km box, at least 2 km from the site. "
            f"Effect = change of the site minus change of the reference, {after[0]}-{after[1]} vs {before[0]}-{before[1]}."
        ),
        "limits": [
            "NDMI is an indicator of surface and vegetation moisture, not the water table.",
            "Only two before summers, and 2018 was a drought year.",
            "The analysed area is the open bog, not the official restoration boundary.",
            "No ground-motion (EGMS) or rainfall data yet.",
        ],
        "sources_sites": "LIFE Mires Estonia final report (Estonian Fund for Nature, 2021)",
        "attribution": "Contains modified Copernicus Sentinel data 2017-2025. ESA WorldCover 10 m 2021 v200 (Zanaga et al. 2022), CC BY 4.0.",
    }

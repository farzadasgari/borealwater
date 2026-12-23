"""End-to-end peatland rewetting assessment: :func:`run`.

Per site: a 20 m grid around the reserve, zones from ESA WorldCover, every
June-August Sentinel-2 L2A scene of the site's tile, summer per-pixel median
NDMI and open-water share, then the BACI effect (site change minus reference
change, after vs before). Outputs follow the VeeSeire web app's file format.
"""

from __future__ import annotations

import concurrent.futures as cf
import hashlib
import logging
import warnings
from collections.abc import Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np
from rasterio.features import geometry_mask, shapes
from scipy import ndimage
from shapely.geometry import box, shape

from .. import __version__
from ..core import sentinel2 as s2
from ..core.cache import cache_dir
from ..core.geometry import feature, feature_collection, mask_to_geometry
from ..core.grid import DEFAULT_EPSG, Grid
from ..core.masks import SCL_CLEAR
from ..core.output import write_json
from ..core.sources import worldcover
from ..indices import normalized_difference
from .baci import (
    CLEAR_EFFECT,
    WEAK_EFFECT,
    baci_uncertainty,
    classify_effect,
    period_mean,
    yearly_differences,
)
from .zones import BUFFER, REF_GAP, SITE_RADIUS, build_zones, zone_mean

log = logging.getLogger(__name__)

RES = 20  # metres
HALF_SIZE = 9000  # analysis box half-width, metres
CELL = 200  # map cells, metres
MAX_CLOUD = 40  # tile cloud cover, %
MIN_CLEAR = 0.6  # share of the site that must be clear for a scene to count
MONTHS = (6, 7, 8)


@dataclass(frozen=True)
class WetlandSettings:
    """Every method choice of the wetland pipeline. The defaults are the ones used in the paper.

    Change one with ``run(..., min_clear=0.7)`` or pass ``settings=WetlandSettings(...)``.
    The settings used are written into the output metadata.
    """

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
    """A restored peatland, given by its centre (lon, lat) and the restoration facts."""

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
    """Output of :func:`run`. ``assessments[site_id]["effect"]`` is the BACI effect in NDMI units."""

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


# ---------------------------------------------------------------- preparation
def _cells(zones: dict, grid: Grid, cell: float) -> tuple[np.ndarray, list]:
    """Map cells over site and buffer: an id grid and ``[(zone, lon/lat polygon)]``."""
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


# ---------------------------------------------------------------- scenes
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
    """Per-scene NDMI and open-water flags (cached); ``None`` if the site is not clear enough."""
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
        ndmi = ndmi.astype(np.float16).astype(
            np.float32
        )  # cache precision, so reruns match the first run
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
    """Per year: median NDMI, share of clear looks that are open water, and the scene count."""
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
    """Silence all-NaN / empty-slice warnings (those pixels simply stay NaN)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        yield


# ---------------------------------------------------------------- main entry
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
    """BACI rewetting assessment of every site: ``after`` summers vs ``before`` summers (inclusive).

    Any :class:`WetlandSettings` field can be given as a keyword, e.g. ``min_clear=0.7``.
    """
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


def _summarise(
    states, years, before, after, cfg: WetlandSettings | None = None
) -> WetlandResult:
    cfg = cfg or WetlandSettings()
    meta = _metadata(states, before, after)
    meta["settings"] = asdict(cfg)
    months = [f"{y}-07" for y in years]
    index = {
        "metadata": meta,
        "restoration_date": meta["restoration_date"],
        "months": months,
        "quarters": months,
        "sites": [],
        "timeseries": {},
        "assessments": {},
    }
    result = WetlandResult(index, [], [], [])
    for st in states:
        s, grid, zones = st.site, st.grid, st.zones
        ha = grid.pixel_area_ha()
        series = []
        for y in years:
            yr = st.years.get(y)
            if yr is None:
                series.append(
                    {
                        "month": f"{y}-07",
                        "wetness_site": None,
                        "wetness_buffer": None,
                        "wetness_reference": None,
                        "open_water_ha": None,
                        "precipitation_mm": None,
                        "scenes": 0,
                    }
                )
                continue
            series.append(
                {
                    "month": f"{y}-07",
                    "wetness_site": zone_mean(yr["ndmi"], zones["site"]),
                    "wetness_buffer": zone_mean(yr["ndmi"], zones["buffer"]),
                    "wetness_reference": zone_mean(yr["ndmi"], zones["reference"]),
                    "open_water_ha": round(
                        float(((yr["water"] >= 0.5) & zones["site"]).sum() * ha), 1
                    ),
                    "precipitation_mm": None,
                    "scenes": yr["scenes"],
                }
            )
        index["timeseries"][s.id] = series

        def change(key, series=series):
            a, b = period_mean(series, key, before, "month"), period_mean(
                series, key, after, "month"
            )
            return None if a is None or b is None else round(b - a, 4)

        d = {
            k: change(k)
            for k in (
                "wetness_site",
                "wetness_buffer",
                "wetness_reference",
                "open_water_ha",
            )
        }
        effect = (
            None
            if d["wetness_site"] is None or d["wetness_reference"] is None
            else round(d["wetness_site"] - d["wetness_reference"], 4)
        )
        verdict = classify_effect(effect, cfg.clear_effect, cfg.weak_effect)
        b_diff = yearly_differences(
            series, "wetness_site", "wetness_reference", before, "month"
        )
        a_diff = yearly_differences(
            series, "wetness_site", "wetness_reference", after, "month"
        )
        unc = baci_uncertainty(b_diff, a_diff) if b_diff and a_diff else None
        index["assessments"][s.id] = {
            "wetness_change_site": d["wetness_site"],
            "wetness_change_buffer": d["wetness_buffer"],
            "wetness_change_reference": d["wetness_reference"],
            "open_water_change_ha": d["open_water_ha"],
            "effect": effect,
            "egms_point_availability_pct": None,
            "status": STATUS.get(verdict),
            "effect_ci95": (
                None if unc is None else [round(unc.low, 4), round(unc.high, 4)]
            ),
            "p_value": None if unc is None else round(unc.p_value, 3),
            "n_permutations": None if unc is None else unc.n_permutations,
        }
        west, south, east, north = grid.to_lonlat(box(*grid.bounds)).bounds
        index["sites"].append(
            {
                "id": s.id,
                "name": s.name,
                "center": list(s.center),
                "zoom": s.zoom,
                "bbox": [
                    round(west, 4),
                    round(south, 4),
                    round(east, 4),
                    round(north, 4),
                ],
                "area_ha": round(float(zones["site"].sum() * ha)),
                "restored_ha": s.restored_ha,
                "ditches_km": s.ditches_km,
                "works": s.works,
                "description": s.description or {},
            }
        )
        for kind, zone, simplify in (
            ("restoration", "site", 40),
            ("buffer", "buffer", 40),
            ("reference", "reference", 60),
        ):
            g = mask_to_geometry(zones[zone], grid.transform, 2.0, simplify)
            if g is not None:
                result.boundaries.append(
                    feature(
                        grid.to_lonlat(g),
                        {
                            "site": s.id,
                            "name": s.name,
                            "kind": kind,
                            "area_ha": round(float(zones[zone].sum() * ha)),
                            "restoration_date": meta["restoration_date"],
                        },
                    )
                )
        result.wetness.extend(
            _wetness_cells(st, years, before, after, d["wetness_reference"] or 0.0)
        )
        result.open_water.extend(_new_open_water(st, before, after))
        result.layers[s.id] = {"grid": grid, "zones": zones, "years": st.years}
        a = index["assessments"][s.id]
        log.info(
            "%s: site %+.3f, reference %+.3f, effect %+.3f NDMI",
            s.id,
            a["wetness_change_site"] or 0,
            a["wetness_change_reference"] or 0,
            a["effect"] or 0,
        )
    return result


def _wetness_cells(st: _State, years, before, after, ref_change: float) -> list[dict]:
    """Per map cell: yearly NDMI means and the change relative to the reference."""
    grid = st.grid
    cell = st.cfg.cell
    k = int(cell // grid.res)
    n = grid.shape[0]
    vals = np.full((len(st.cells), len(years)), np.nan)
    for yi, y in enumerate(years):
        yr = st.years.get(y)
        if yr is None:
            continue
        with _quiet():
            means = np.nanmean(
                yr["ndmi"][: n // k * k, : n // k * k].reshape(n // k, k, n // k, k),
                axis=(1, 3),
            )
        for ci, (_, poly) in enumerate(st.cells):
            cx, cy = grid.to_projected(poly.centroid).coords[0]
            i, j = int((grid.bounds[3] - cy) // cell), int(
                (cx - grid.bounds[0]) // cell
            )
            if 0 <= i < means.shape[0] and 0 <= j < means.shape[1]:
                vals[ci, yi] = means[i, j]
    bi = [years.index(y) for y in range(before[0], before[1] + 1) if y in years]
    ai = [years.index(y) for y in range(after[0], after[1] + 1) if y in years]
    out = []
    for ci, (zone, poly) in enumerate(st.cells):
        v = vals[ci]
        if np.isnan(v).all():
            continue
        with _quiet():
            ch = np.nanmean(v[ai]) - np.nanmean(v[bi]) - ref_change
        out.append(
            feature(
                poly,
                {
                    "site": st.site.id,
                    "zone": zone,
                    "values": [None if np.isnan(x) else round(float(x), 3) for x in v],
                    "change": None if np.isnan(ch) else round(float(ch), 3),
                },
            )
        )
    return out


def _new_open_water(st: _State, before, after) -> list[dict]:
    """Open water present in most after summers but rarely before (new pools behind dams)."""
    yrs, grid = st.years, st.grid
    b_years, a_years = range(before[0], before[1] + 1), range(after[0], after[1] + 1)
    if not all(y in yrs for y in (*b_years, *a_years)):
        return []
    with _quiet():
        before_w = np.nanmax(np.stack([yrs[y]["water"] for y in b_years]), axis=0)
    after_w = np.stack([yrs[y]["water"] >= 0.5 for y in a_years]).mean(axis=0)
    new = (
        (after_w >= 0.75)
        & (np.nan_to_num(before_w, nan=1) < 0.2)
        & (st.zones["site"] | st.zones["buffer"])
    )
    new = ndimage.binary_opening(new, structure=np.ones((2, 2)))
    out = []
    for geom, _ in shapes(new.astype(np.uint8), mask=new, transform=grid.transform):
        g = shape(geom)
        if g.area / 1e4 < 0.2:
            continue
        inside = geometry_mask([geom], grid.shape, grid.transform, invert=True)
        first = next(
            (
                y
                for y in range(before[1] + 1, after[1] + 1)
                if y in yrs and (yrs[y]["water"][inside] >= 0.5).mean() > 0.5
            ),
            after[0],
        )
        out.append(
            feature(
                grid.to_lonlat(g),
                {
                    "site": st.site.id,
                    "kind": "open_water",
                    "first_seen": f"{first}-07",
                    "area_ha": round(g.area / 1e4, 1),
                },
            )
        )
    return out

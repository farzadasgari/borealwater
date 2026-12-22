"""End-to-end weekly flood mapping for a set of sites: :func:`run`.

For every site the pipeline builds a 40 m UTM grid, finds the Sentinel-1
passes that cover it, maps open water in each pass, derives the normal
(summer reference) water and the floodplain, and then keeps one trustworthy
scene per week. The result holds per-week areas, flood polygons, reference
water and a flood-frequency layer, and writes them as GeoJSON/JSON files.
"""

from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import logging
import re
from collections.abc import Collection, Sequence
from dataclasses import asdict, dataclass, field, replace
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
from .sentinel1 import coverage, find_scenes, scene_date, sigma0_on_grid
from .weekly import MIN_COVERAGE, MIN_OPEN, open_share, pick_scene, week_starts

log = logging.getLogger(__name__)

RES = 40  # grid, metres
JRC_MIN = 10  # % water occurrence 1984-2021 that marks a river or lake
MIN_POLY_HA = 1.0  # smallest flood patch kept in the polygons
FREQ_CELL = 400  # metres, flood-frequency cells
REF_MONTHS = (7, 8)  # summer months for the reference water
WINTER_MONTHS = (12, 1, 2, 3)


@dataclass(frozen=True)
class FloodSettings:
    """Every method choice of the flood pipeline. The defaults are the ones used in the paper.

    Change one with ``run(..., threshold_db=-19)`` or pass a whole object:
    ``run(..., settings=FloodSettings(hand_max=3))``. The settings used are
    written into the output metadata.
    """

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
    """A flood-monitoring site: a lon/lat box (``west, south, east, north``)."""

    id: str
    name: str
    bbox: tuple[float, float, float, float]
    center: tuple[float, float] | None = None
    zoom: float = 10
    description: dict | None = None


@dataclass
class FloodRegion:
    """Sites plus the region's helpers: land outline, river lines and the passes to search.

    ``land`` (lon/lat geometry) keeps sea out of the analysis; ``rivers``
    (lon/lat lines) seed the floodplain together with JRC water; ``orbits`` and
    ``pass_time`` make the scene search fast (see :func:`.sentinel1.find_scenes`).
    """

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
    """Output of :func:`run`. ``timeseries[site_id]`` is one row per week."""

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
    """sigma0 on the site grid, kept as float16 (about 0.004 dB) so method changes rerun in seconds."""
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
    s0 = s0.astype(np.float16)  # same precision on the first run as on cached reruns
    np.save(f, s0)
    return s0.astype(np.float32)


def _process(
    scene: dict, st: _State, threshold_db: float, min_coverage: float
) -> dict | None:
    try:
        s0 = _cached_sigma0(scene, st)
    except Exception as e:  # one broken product must not stop a run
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
    """Normal water: water in at least half of the summer scenes that saw the pixel."""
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
    """Share of observed weeks with flood water, on ``cell`` m squares (cells >= ``min_pct`` % only)."""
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


def run(
    region: FloodRegion,
    start: str | dt.date,
    end: str | dt.date,
    ref_year: int,
    settings: FloodSettings | None = None,
    *,
    workers: int = 8,
    **overrides,
) -> FloodResult:
    """Weekly flood extent for every site of ``region`` from ``start`` to ``end``.

    The July-August scenes of ``ref_year`` define the normal water. Weeks run
    Monday to Sunday; each keeps the scene in which normal water looks most
    open, and weeks under ``min_open`` % open are reported as "Ice or wind".
    Any :class:`FloodSettings` field can be given as a keyword, e.g. ``threshold_db=-19``.
    """
    cfg = replace(settings or FloodSettings(), **overrides)
    start = dt.date.fromisoformat(str(start))
    end = dt.date.fromisoformat(str(end))
    states = [_prepare(s, region, cfg.res) for s in region.sites]
    days = [start + dt.timedelta(days=k) for k in range((end - start).days + 1)]
    ref_days = [
        d
        for m in cfg.ref_months
        for k in range(31)
        if (d := dt.date(ref_year, m, 1) + dt.timedelta(days=k)).month == m
    ]
    scenes = find_scenes(
        days + ref_days,
        unary_union([st.footprint for st in states]),
        region.orbits,
        region.pass_time,
        workers,
    )
    weeks = week_starts(start, end)

    jobs = []
    for st in states:
        cands = [sc for sc in scenes if coverage(sc, st.footprint) >= cfg.min_coverage]
        for sc in cands:
            d = scene_date(sc)
            if d.year == ref_year and d.month in cfg.ref_months:
                jobs.append(("ref", None, sc, st))
            for w in weeks:
                if w <= d < w + dt.timedelta(days=7):
                    jobs.append(("week", w, sc, st))

    def work(job):
        return job, _process(job[2], job[3], cfg.threshold_db, cfg.min_coverage)

    with cf.ThreadPoolExecutor(workers) as ex:
        for (kind, week, _, st), res in ex.map(work, jobs):
            if res is None:
                continue
            if kind == "ref":
                st.ref.append(res)
            else:
                st.weeks.setdefault(week, []).append(res)

    return _summarise(states, region, start, end, ref_year, weeks, cfg)


def _summarise(states, region, start, end, ref_year, weeks, cfg: FloodSettings):
    dates = [w.isoformat() for w in weeks]
    meta = {
        "demo": False,
        "source": "Copernicus Sentinel-1 GRD (IW, VV), AWS Open Data s3://sentinel-s1-l1c",
        "processing_level": "Experimental: VV backscatter threshold, no terrain correction",
        "quality": "Experimental",
        "generated_by": f"borealwater {__version__} (borealwater.flood)",
        "method": (
            f"Calibrated VV sigma0 at {cfg.res:g} m (4x4 multilook, 3x3 median), water where sigma0 < {cfg.threshold_db:g} dB. "
            f"Reference water: water in at least half of the July-August {ref_year} scenes. "
            f"Flood (excess) water: water outside the reference on the floodplain (at most {cfg.hand_max:g} m above the "
            "nearest river or lake, Copernicus DEM GLO-30 and JRC Global Surface Water). One scene per site and week: "
            f"the one in which the rivers and lakes look most open; weeks under {cfg.min_open} % open (ice or wind) are left empty."
        ),
        "limits": [
            "Water under trees (flooded forest) is mostly missed.",
            "Wind can hide open water; wet snow and smooth frozen ground can look like water (winter weeks are low confidence).",
            "No terrain correction: positions can shift by up to about 100 m.",
        ],
        "attribution": (
            f"Contains modified Copernicus Sentinel data {start.year}-{ref_year}. Copernicus DEM GLO-30 (c) DLR e.V. 2010-2014 "
            "and (c) Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA. "
            "JRC Global Surface Water (Pekel et al. 2016, Nature)."
        ),
        "units": "ha",
        "period": f"{start.isoformat()} to {end.isoformat()}",
        "sensor": "Sentinel-1 C-band SAR (VV)",
        "date_kind": "week",
        "reference_year": ref_year,
    }
    result = FloodResult(meta, dates, [], {}, [], [], [])
    used: set[str] = set()
    for st in states:
        s, grid = st.site, st.grid
        ha = grid.pixel_area_ha()
        ref = _reference(st.ref, grid.shape)
        plain = _floodplain(st, ref, region.rivers, cfg)
        geom = _lonlat_multipolygon(ref, grid, 0.5)
        if geom is not None:
            result.reference.append(
                feature(
                    geom,
                    {
                        "site": s.id,
                        "name": s.name,
                        "kind": "reference",
                        "area_ha": round(float(ref.sum() * ha)),
                        "scenes": len(st.ref),
                    },
                )
            )
        series = []
        excess_count = np.zeros(grid.shape, np.int32)
        seen = np.zeros(grid.shape, np.int32)
        for w in weeks:
            candidates = st.weeks.get(w, [])
            for r in candidates:
                r["open_ref"] = open_share(r["water"], r["valid"], ref)
            r = pick_scene(candidates, min_open=None)
            if r is None or (
                r["open_ref"] is not None and r["open_ref"] < cfg.min_open
            ):
                row = {
                    "date": w.isoformat(),
                    "flooded_area_ha": None,
                    "excess_ha": None,
                    "quality": "No data" if r is None else "Ice or wind",
                }
                if r is not None:
                    row.update(
                        acquired=r["date"], open_ref_pct=r["open_ref"], scene=r["id"]
                    )
                series.append(row)
                continue
            used.add(r["id"])
            excess = r["water"] & ~ref & plain
            excess_count += excess
            seen += r["valid"]
            area, ex = float((r["water"] & (ref | plain)).sum() * ha), float(
                excess.sum() * ha
            )
            if w.month in cfg.winter_months:
                q = "Low (winter)"
            else:
                q = (
                    "Good"
                    if r["coverage"] > 0.97 and (r["open_ref"] or 0) >= 80
                    else "Moderate"
                )
            series.append(
                {
                    "date": w.isoformat(),
                    "acquired": r["date"],
                    "flooded_area_ha": round(area),
                    "excess_ha": round(ex),
                    "quality": q,
                    "coverage_pct": round(r["coverage"] * 100),
                    "open_ref_pct": r["open_ref"],
                    "scene": r["id"],
                }
            )
            geom = _lonlat_multipolygon(excess, grid, cfg.min_poly_ha)
            if geom is not None:
                result.extent.append(
                    feature(
                        geom,
                        {
                            "site": s.id,
                            "name": s.name,
                            "date": w.isoformat(),
                            "acquired": r["date"],
                            "kind": "flood",
                            "area_ha": round(area),
                            "excess_ha": round(ex),
                            "sensor": "Sentinel-1 (VV)",
                            "quality": q,
                        },
                    )
                )
        result.timeseries[s.id] = series
        result.sites.append(
            {
                "id": s.id,
                "name": s.name,
                "center": list(s.center or box(*s.bbox).centroid.coords[0]),
                "zoom": s.zoom,
                "bbox": list(s.bbox),
                "reference_ha": round(float(ref.sum() * ha)),
                "description": s.description or {},
            }
        )
        result.frequency.extend(
            frequency_cells(grid, excess_count, seen, s.id, cfg.freq_cell)
        )
        result.layers[s.id] = {
            "grid": grid,
            "mask": st.mask,
            "reference": ref,
            "floodplain": plain,
            "excess_weeks": excess_count,
            "seen_weeks": seen,
        }
        peak = result.peak(s.id)
        if peak:
            log.info(
                "%s: reference %.0f ha, peak excess %s ha on %s",
                s.id,
                ref.sum() * ha,
                peak["excess_ha"],
                peak["acquired"],
            )
    ref_ids = {r["id"] for st in states for r in st.ref}
    meta["settings"] = asdict(cfg)
    meta["scenes_used"] = len(used | ref_ids)
    meta["scenes_weekly"] = len(used)
    meta["scenes_reference"] = len(ref_ids)
    return result

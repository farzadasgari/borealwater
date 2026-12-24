"""Satellite / in-situ match-ups for chlorophyll-a.

A match-up pairs a water sample with the Sentinel-2 scene closest in time
(within ``max_days``) whose small window around the sample point is mostly
clear water. The satellite value is the median NDCI of the water pixels in
the window, converted with the same fit as the bloom pipeline. This is the
standard way to validate an ocean-colour algorithm against monitoring data.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass

import numpy as np
from rasterio.enums import Resampling
from scipy import stats

from ..core import sentinel2 as s2
from ..core.grid import Grid
from ..core.masks import SCL_WATER
from .chlorophyll import chlorophyll_a, ndci

log = logging.getLogger(__name__)

ASSETS = ("red", "rededge1", "scl")


@dataclass(frozen=True)
class Sample:
    """One in-situ chlorophyll-a sample (mg/m³ = µg/l) at a lon/lat point."""

    id: str
    lon: float
    lat: float
    date: dt.date
    chl: float
    group: str = ""  #: e.g. the lake name, used to split statistics


@dataclass(frozen=True)
class Matchup:
    """A sample with its satellite value, or the reason there is none."""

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


def match_samples(
    samples: Iterable[Sample],
    epsg: int,
    *,
    max_days: int = 2,
    size: int = 3,
    res: float = 20,
    min_water: int | None = None,
    max_cloud: float = 90,
    workers: int = 8,
) -> list[Matchup]:
    """Find the closest usable Sentinel-2 scene for every sample.

    ``size`` x ``size`` pixels of ``res`` metres around each sample are read;
    at least ``min_water`` of them (default: more than half) must be SCL water.
    Scenes are tried from the closest in time outwards, so the first usable
    one wins. Samples without a usable scene are returned with ``scene=None``.
    """
    samples = list(samples)
    min_water = min_water if min_water is not None else size * size // 2 + 1
    zone = s2.utm_zone(epsg)

    # list each tile-month once
    need: dict[tuple[str, int, int], None] = {}
    tile_of = {}
    for s in samples:
        tile = s2.mgrs_tile(s.lon, s.lat)
        if not tile.startswith(f"{zone:02d}"):
            raise ValueError(f"sample {s.id} is outside UTM zone {zone}")
        tile_of[s.id] = tile
        for d in (
            s.date - dt.timedelta(days=max_days),
            s.date + dt.timedelta(days=max_days),
        ):
            need[(tile, d.year, d.month)] = None
    listed = {}
    for tile, year, month in need:
        listed.setdefault(tile, []).extend(s2.list_items(tile, year, [month]))

    def candidates(s: Sample) -> list[dict]:
        out = []
        for it in listed[tile_of[s.id]]:
            ymd = it["name"].split("_")[2]  # e.g. S2B_35VME_20250714_0_L2A
            d = dt.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
            if abs((d - s.date).days) <= max_days:
                out.append((abs((d - s.date).days), d, it))
        return [it for _, _, it in sorted(out, key=lambda t: (t[0], t[1]))]

    items_cache: dict[str, dict | None] = {}

    def one(s: Sample) -> Matchup:
        for it in candidates(s):
            if it["url"] not in items_cache:
                items_cache[it["url"]] = s2.get_item(it, ASSETS, epsg, max_cloud)
            item = items_cache[it["url"]]
            if item is None:
                continue
            got = _window(item, s, epsg, size, res, min_water)
            if got is None:
                continue
            n, x = got
            d = dt.date.fromisoformat(item["date"])
            return Matchup(
                s, item["id"], d, (d - s.date).days, n, x, float(chlorophyll_a(x))
            )
        return Matchup(s)

    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(one, samples))


def matchup_stats(insitu: Sequence[float], satellite: Sequence[float]) -> dict:
    """Agreement statistics: n, bias, MAE, RMSE (mg/m³), log10 RMSE, Pearson r, Spearman rho, OLS slope."""
    a = np.asarray(insitu, dtype=float)
    b = np.asarray(satellite, dtype=float)
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    n = int(a.size)
    if n < 3:
        return {"n": n}
    diff = b - a
    pos = (a > 0) & (b > 0)
    return {
        "n": n,
        "bias": float(diff.mean()),
        "mae": float(np.abs(diff).mean()),
        "rmse": float(np.sqrt((diff**2).mean())),
        "log_rmse": float(np.sqrt(((np.log10(b[pos]) - np.log10(a[pos])) ** 2).mean())),
        "pearson_r": float(stats.pearsonr(a, b).statistic),
        "spearman_rho": float(stats.spearmanr(a, b).statistic),
        "slope": float(np.polyfit(a, b, 1)[0]),
    }

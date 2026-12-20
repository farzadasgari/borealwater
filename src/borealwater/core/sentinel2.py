from __future__ import annotations

import datetime as dt
import json
import logging
import re
from collections.abc import Iterable, Sequence

import mgrs
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import from_bounds, configure_gdal
from shapely.geometry import Point

from .access import http_get
from .grid import Grid

log = logging.getLogger(__name__)
BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
PREFIX = "sentinel-s2-l2a-cogs"


def mgrs_tile(lon: float, lat: float) -> str:
    return mgrs.MGRS().toMGRS(lat, lon, MGRSPrecision=0)


def utm_zone(epsg: int) -> int:
    if not (32601 <= epsg <= 32660 or 32701 <= epsg <= 32760):
        raise ValueError(f"EPSG:{epsg} is not a WGS 84 UTM zone")
    return epsg % 100


def mgrs_tiles(geom, grid: Grid, step: float = 5000, buffer: float = 2000) -> list[str]:
    zone = utm_zone(grid.epsg)
    west_edge = (zone - 1) * 6 - 180
    area = geom.buffer(buffer)
    minx, miny, maxx, maxy = geom.bounds
    out = set()
    for x in np.arange(minx, maxx + step, step):
        for y in np.arange(miny, maxy + step, step):
            if not area.contains(Point(x, y)):
                continue
            lon, lat = grid.to_lonlat(Point(x, y)).coords[0]
            lon = min(max(lon, west_edge + 0.01), west_edge + 5.99)
            tile = mgrs_tile(lon, lat)
            if tile.startswith(f"{zone:02d}"):
                out.add(tile)
    return sorted(out)


def list_items(tile: str, year: int, months: Iterable[int]) -> list[dict]:
    zone, band, square = tile[:2], tile[2], tile[3:]
    items = []
    for month in months:
        prefix = f"{PREFIX}/{int(zone)}/{band}/{square}/{year}/{month}/"
        xml = http_get(f"{BUCKET}/?list-type=2&delimiter=/&prefix={prefix}").decode()
        for p in re.findall(r"<Prefix>([^<]+_L2A/)</Prefix>", xml):
            name = p.rstrip("/").split("/")[-1]
            items.append(
                {"tile": tile, "name": name, "url": f"{BUCKET}/{p}{name}.json"}
            )
    return items


def get_item(
    item: dict, assets: Sequence[str], epsg: int, max_cloud: float = 100
) -> dict | None:
    try:
        d = json.loads(http_get(item["url"]))
    except Exception as e:
        log.debug("item %s skipped: %s", item.get("name"), e)
        return None
    p, a = d["properties"], d["assets"]
    if p.get("proj:epsg") != epsg or p.get("eo:cloud_cover", 100) > max_cloud:
        return None
    if not all(k in a for k in assets):
        return None
    if p.get("earthsearch:boa_offset_applied"):
        offset = 0.0
    else:
        first = next((k for k in assets if k != "scl"), assets[0])
        offset = (a[first].get("raster:bands") or [{}])[0].get("offset", 0.0)
    when = dt.datetime.fromisoformat(p["datetime"].replace("Z", "+00:00"))
    return {
        "id": d["id"],
        "tile": item.get("tile"),
        "datetime": when,
        "date": when.date().isoformat(),
        "cloud": p.get("eo:cloud_cover"),
        "offset": offset,
        "href": {k: a[k]["href"] for k in assets},
    }


def read_window(
    href: str, grid: Grid, resampling: Resampling = Resampling.nearest
) -> np.ndarray:
    configure_gdal()
    with rasterio.open("/vsicurl/" + href) as r:
        w = from_bounds(*grid.bounds, transform=r.transform)
        return r.read(
            1,
            window=w,
            out_shape=grid.shape,
            boundless=True,
            fill_value=0,
            resampling=resampling,
        )


def reflectance(href: str, grid: Grid, offset: float = 0.0) -> np.ndarray:
    return (
        read_window(href, grid, Resampling.average).astype(np.float32) * 1e-4 + offset
    )

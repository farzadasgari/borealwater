from __future__ import annotations

import numpy as np
from collections.abc import Iterable

import mgrs
from shapely.geometry import Point

from .access import http_get
from .grid import Grid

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

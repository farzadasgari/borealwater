from __future__ import annotations

import mgrs

BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
PREFIX = "sentinel-s2-l2a-cogs"


def mgrs_tile(lon: float, lat: float) -> str:
    return mgrs.MGRS().toMGRS(lat, lon, MGRSPrecision=0)


def utm_zone(epsg: int) -> int:
    if not (32601 <= epsg <= 32660 or 32701 <= epsg <= 32760):
        raise ValueError(f"EPSG:{epsg} is not a WGS 84 UTM zone")
    return epsg % 100

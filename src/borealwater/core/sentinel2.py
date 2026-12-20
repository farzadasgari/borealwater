from __future__ import annotations

import mgrs

BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
PREFIX = "sentinel-s2-l2a-cogs"


def mgrs_tile(lon: float, lat: float) -> str:
    return mgrs.MGRS().toMGRS(lat, lon, MGRSPrecision=0)

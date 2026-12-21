"""Sentinel-1 GRD scenes from the public AWS bucket ``sentinel-s1-l1c``, calibrated onto a grid.

The bucket is listed per day over plain HTTPS. Each product folder has a
``productInfo.json`` (footprint, start time), the VV measurement GeoTIFF and
its calibration annotation. Only the window of the GeoTIFF over the site is
read (the files are internally tiled).

Geolocation uses a thin-plate spline through the product's ground control
points (GDAL's GCP transformer): exact at every GCP and smooth in between.
There is no terrain correction, which is acceptable on flat terrain such as
Estonia's (shifts up to about 100 m) but not in mountains.
"""

from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import json
import logging
import re
import urllib.parse
import xml.etree.ElementTree as ET
from collections.abc import Collection, Iterable

import numpy as np
import rasterio
from rasterio.transform import GCPTransformer
from rasterio.windows import Window
from shapely.geometry import shape

from ..core.access import configure_gdal, http_get
from ..core.cache import cache_dir

log = logging.getLogger(__name__)

BUCKET = "https://sentinel-s1-l1c.s3.eu-central-1.amazonaws.com"
#: Absolute-orbit offsets per satellite: relative = (absolute - offset) % 175 + 1.
ORBIT_OFFSET = {"S1A": 73, "S1C": 172}
#: GRD pixels averaged per side (10 m pixels, 4 x 4 = 40 m).
LOOKS = 4

#: Relative orbits that cross Estonia.
ESTONIA_ORBITS = frozenset({7, 51, 58, 80, 87, 131, 153, 160})
#: Product start times of the passes over Estonia: about 04:10-05:10 UTC
#: (descending) and 15:30-16:20 UTC (ascending).
ESTONIA_PASS_TIME = re.compile(r"_\d{8}T(04[1-5]\d|050\d|15[3-5]\d|16[01]\d)\d\d_")

_NAME = re.compile(r"(S1[A-D])_\w+?_\d{8}T\d{6}_\d{8}T\d{6}_(\d{6})_")


def relative_orbit(product_name: str) -> int | None:
    """Relative orbit (1-175) from a Sentinel-1 product name, or ``None`` if unknown."""
    m = _NAME.match(product_name)
    if not m or m.group(1) not in ORBIT_OFFSET:
        return None
    return (int(m.group(2)) - ORBIT_OFFSET[m.group(1)]) % 175 + 1


def scene_date(scene: dict) -> dt.date:
    """Acquisition date (UTC) of a scene from :func:`product_info`."""
    return dt.date.fromisoformat(scene["startTime"][:10])


def list_day(day: dt.date) -> list[str]:
    """Folder prefixes of all IW dual-polarisation GRD products of one day."""
    out, token = [], None
    while True:
        url = f"{BUCKET}/?list-type=2&delimiter=/&prefix=GRD/{day.year}/{day.month}/{day.day}/IW/DV/"
        if token:
            url += "&continuation-token=" + urllib.parse.quote(token)
        xml = http_get(url).decode()
        out += re.findall(r"<Prefix>(GRD/[^<]+/)</Prefix>", xml)
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", xml)
        if not m:
            return out
        token = m.group(1)


def product_info(prefix: str) -> dict | None:
    """``id``, ``path``, ``startTime`` and ``footprint`` of a product, cached on disk (it never changes)."""
    name = prefix.rstrip("/").split("/")[-1]
    f = cache_dir("flood", "info") / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text())
    try:
        j = json.loads(http_get(f"{BUCKET}/{prefix}productInfo.json"))
    except Exception as e:
        log.warning("productInfo %s skipped: %s", name, e)
        return None
    keep = {
        "id": j["id"],
        "path": j["path"],
        "startTime": j["startTime"],
        "footprint": j["footprint"],
    }
    f.write_text(json.dumps(keep))
    return keep


def find_scenes(
    days: Iterable[dt.date],
    region,
    orbits: Collection[int] | None = None,
    pass_time: re.Pattern | None = None,
    workers: int = 8,
) -> list[dict]:
    """Products whose footprint intersects ``region`` (lon/lat shapely geometry).

    ``orbits`` and ``pass_time`` filter product names before any product
    description is read. Without them every product of the day is checked,
    which is correct anywhere on Earth but slow (thousands of small requests).
    """
    days = list(days)
    with cf.ThreadPoolExecutor(workers) as ex:
        listed = [p for day in ex.map(list_day, days) for p in day]
    names = [(p, p.rstrip("/").split("/")[-1]) for p in listed]
    candidates = [
        p
        for p, n in names
        if (pass_time is None or pass_time.search(p))
        and (orbits is None or relative_orbit(n) in orbits)
    ]
    log.info("%d days listed, %d candidate products", len(days), len(candidates))
    with cf.ThreadPoolExecutor(workers) as ex:
        infos = [i for i in ex.map(product_info, candidates) if i]
    scenes = [i for i in infos if shape(i["footprint"]).intersects(region)]
    log.info("%d products over the region", len(scenes))
    return scenes


def coverage(scene: dict, footprint) -> float:
    """Share (0-1) of a lon/lat ``footprint`` that the scene covers."""
    return shape(scene["footprint"]).intersection(footprint).area / footprint.area


def calibration(
    path: str, pol: str = "vv"
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """sigmaNought look-up table of a product: (lines, pixels, values[lines, pixels])."""
    root = ET.fromstring(
        http_get(f"{BUCKET}/{path}/annotation/calibration/calibration-iw-{pol}.xml")
    )
    lines, pixels, values = [], None, []
    for v in root.iter("calibrationVector"):
        lines.append(int(v.findtext("line")))
        px = np.array(v.findtext("pixel").split(), dtype=float)
        sg = np.array(v.findtext("sigmaNought").split(), dtype=float)
        if pixels is None:
            pixels = px
        values.append(np.interp(pixels, px, sg))
    return np.array(lines, float), pixels, np.array(values)


def interp_lut(
    lines: np.ndarray,
    pixels: np.ndarray,
    table: np.ndarray,
    rows: np.ndarray,
    cols: np.ndarray,
) -> np.ndarray:
    """Bilinear interpolation of a calibration table at image ``rows`` x ``cols``."""
    along = np.array([np.interp(cols, pixels, t) for t in table])
    return np.array(
        [np.interp(rows, lines, along[:, j]) for j in range(along.shape[1])]
    ).T


def sigma0_on_grid(
    scene: dict, lon: np.ndarray, lat: np.ndarray, looks: int = LOOKS, pol: str = "vv"
) -> np.ndarray | None:
    """Calibrated sigma0 (linear) at the given pixel-centre ``lon``/``lat``; NaN where no data.

    The window over the grid is read at full resolution, squared to intensity,
    averaged in ``looks`` x ``looks`` blocks (at least 75 % valid pixels) and
    divided by the squared sigmaNought LUT. Each grid cell takes its nearest block.
    Returns ``None`` if the scene barely overlaps the grid.
    """
    configure_gdal()
    url = f"/vsicurl/{BUCKET}/{scene['path']}/measurement/iw-{pol}.tiff"
    shape_ = lon.shape
    with rasterio.open(url) as ds:
        gcp_t = GCPTransformer(ds.gcps[0], tps=True)
        rows, cols = gcp_t.rowcol(lon.ravel(), lat.ravel(), op=lambda v: v)
        rows = np.asarray(rows, float).reshape(shape_)
        cols = np.asarray(cols, float).reshape(shape_)
        r0, r1 = int(max(0, np.floor(rows.min()) - looks)), int(
            min(ds.height, np.ceil(rows.max()) + looks)
        )
        c0, c1 = int(max(0, np.floor(cols.min()) - looks)), int(
            min(ds.width, np.ceil(cols.max()) + looks)
        )
        if r1 - r0 < looks * 4 or c1 - c0 < looks * 4:
            return None
        r1 = r0 + (r1 - r0) // looks * looks  # whole multilook blocks
        c1 = c0 + (c1 - c0) // looks * looks
        dn = ds.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)).astype(np.float32)
    valid = dn > 0
    intensity = dn * dn
    hb, wb = intensity.shape[0] // looks, intensity.shape[1] // looks

    def block_sum(a):
        return a.reshape(hb, looks, wb, looks).sum(axis=(1, 3))

    n = block_sum(valid.astype(np.float32))
    with np.errstate(invalid="ignore", divide="ignore"):
        ml = np.where(n >= looks * looks * 0.75, block_sum(intensity) / n, np.nan)
    lines, pixels, table = calibration(scene["path"], pol)
    lut = interp_lut(
        lines,
        pixels,
        table,
        r0 + (np.arange(hb) + 0.5) * looks,
        c0 + (np.arange(wb) + 0.5) * looks,
    )
    s0 = ml / (lut * lut)
    bi = np.floor((rows - r0) / looks).astype(int)
    bj = np.floor((cols - c0) / looks).astype(int)
    inside = (bi >= 0) & (bi < hb) & (bj >= 0) & (bj < wb)
    out = np.full(shape_, np.nan, np.float32)
    out[inside] = s0[bi[inside], bj[inside]]
    return out

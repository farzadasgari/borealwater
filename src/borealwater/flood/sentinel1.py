from __future__ import annotations
import datetime as dt
import logging
import urllib.parse
import re
import json
from ..core.access import http_get
from ..core.cache import cache_dir

log = logging.getLogger(__name__)

BUCKET = "https://sentinel-s1-l1c.s3.eu-central-1.amazonaws.com"
ORBIT_OFFSET = {"S1A": 73, "S1C": 172}
LOOKS = 4

ESTONIA_ORBITS = frozenset({7, 51, 58, 80, 87, 131, 153, 160})
ESTONIA_PASS_TIME = re.compile(r"_\d{8}T(04[1-5]\d|050\d|15[3-5]\d|16[01]\d)\d\d_")

_NAME = re.compile(r"(S1[A-D])_\w+?_\d{8}T\d{6}_\d{8}T\d{6}_(\d{6})_")


def relative_orbit(product_name: str) -> int | None:
    m = _NAME.match(product_name)
    if not m or m.group(1) not in ORBIT_OFFSET:
        return None
    return (int(m.group(2)) - ORBIT_OFFSET[m.group(1)]) % 175 + 1


def scene_date(scene: dict) -> dt.date:
    return dt.date.fromisoformat(scene["startTime"][:10])


def list_day(day: dt.date) -> list[str]:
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

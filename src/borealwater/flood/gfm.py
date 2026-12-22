from __future__ import annotations

import datetime as dt
import json
import re
import urllib.request

STAC_SEARCH = "https://stac.eodc.eu/api/v1/search"
COLLECTION = "GFM"
NODATA = 255


def scene_time(scene_id: str) -> dt.datetime:
    m = re.search(r"_(\d{8}T\d{6})_", scene_id)
    if not m:
        raise ValueError(f"no start time in {scene_id!r}")
    return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%S")


def search(
    bbox: tuple[float, float, float, float], when: dt.datetime, tolerance_s: int = 90
) -> list[dict]:
    t0 = (when - dt.timedelta(seconds=tolerance_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
    t1 = (when + dt.timedelta(seconds=tolerance_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = json.dumps(
        {
            "collections": [COLLECTION],
            "bbox": list(bbox),
            "datetime": f"{t0}/{t1}",
            "limit": 50,
        }
    )
    req = urllib.request.Request(
        STAC_SEARCH, body.encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["features"]

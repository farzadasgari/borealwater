from __future__ import annotations

import datetime as dt
import re

STAC_SEARCH = "https://stac.eodc.eu/api/v1/search"
COLLECTION = "GFM"
NODATA = 255


def scene_time(scene_id: str) -> dt.datetime:
    m = re.search(r"_(\d{8}T\d{6})_", scene_id)
    if not m:
        raise ValueError(f"no start time in {scene_id!r}")
    return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%S")

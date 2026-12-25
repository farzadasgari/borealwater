import datetime as dt

import pytest

from borealwater.flood import sentinel1 as s1
from borealwater.core import sentinel2 as s2

pytestmark = pytest.mark.network


def test_sentinel1_listing_and_product_info():
    prefixes = s1.list_day(dt.date(2025, 2, 10))
    estonia = [
        p
        for p in prefixes
        if s1.ESTONIA_PASS_TIME.search(p)
        and s1.relative_orbit(p.rstrip("/").split("/")[-1]) in s1.ESTONIA_ORBITS
    ]
    assert estonia
    info = s1.product_info(estonia[0])
    assert info and info["startTime"].startswith("2025-02-10")


def test_sentinel2_listing_and_item():
    items = s2.list_items("35VNE", 2025, [7])
    assert items
    item = next(
        i
        for i in (
            s2.get_item(it, ("red", "rededge1", "scl"), 32635) for it in items[:5]
        )
        if i
    )
    assert item["date"].startswith("2025-07") and set(item["href"]) == {
        "red",
        "rededge1",
        "scl",
    }

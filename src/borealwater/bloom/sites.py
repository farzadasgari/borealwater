"""Ready-made Estonian bloom areas: Lake Peipsi, Lake Võrtsjärv and Pärnu Bay."""

from __future__ import annotations

from shapely.geometry import box

from .. import data
from .pipeline import BloomArea


def estonia() -> list[BloomArea]:
    """The three Estonian areas used in the examples (outlines from the bundled Natural Earth layers)."""
    return [
        BloomArea(
            "peipsi",
            "Lake Peipsi",
            data.lake("Lake Peipus"),
            2.2,
            center=(27.45, 58.75),
            zoom=8.6,
            site={
                "id": "rs-kallaste",
                "name": "Kallaste shore, Lake Peipsi",
                "lonlat": (27.17, 58.66),
            },
        ),
        BloomArea(
            "vortsjarv",
            "Lake Võrtsjärv",
            data.lake("Võrtsjärv"),
            0.7,
            center=(26.0, 58.28),
            zoom=10,
            site={
                "id": "rs-vortsjarv",
                "name": "Võrtsjärv, open lake",
                "lonlat": (26.02, 58.27),
            },
        ),
        BloomArea(
            "parnu-bay",
            "Pärnu Bay",
            box(23.95, 58.10, 24.56, 58.39),
            1.0,
            inner_buffer=400,
            land=data.land("estonia"),
            center=(24.3, 58.3),
            zoom=9.6,
            site={
                "id": "rs-parnu",
                "name": "Pärnu beach area",
                "lonlat": (24.49, 58.365),
            },
        ),
    ]

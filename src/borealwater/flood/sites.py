"""Ready-made Estonian flood sites (the ones behind the paper's examples)."""

from __future__ import annotations

from .. import data
from .pipeline import FloodRegion, FloodSite
from .sentinel1 import ESTONIA_ORBITS, ESTONIA_PASS_TIME

ESTONIA_SITES = (
    FloodSite(
        "emajogi",
        "Emajõgi River, Tartu to Lake Peipsi",
        (26.66, 58.33, 27.24, 58.45),
        (26.95, 58.39),
        10,
        {
            "en": "The Emajõgi flows from Tartu to Lake Peipsi through the low-lying Emajõe Suursoo floodplain. "
            "In February 2025 an ice jam near Veibri pushed the river in Tartu to a 13-year high.",
            "et": "Emajõgi voolab Tartust Peipsi järve, läbides madala Emajõe Suursoo lammiala. "
            "2025. aasta veebruaris tõstis Veibri lähedal tekkinud jääummistus jõe Tartus 13 aasta kõrgeimale tasemele.",
        },
    ),
    FloodSite(
        "soomaa",
        "Soomaa National Park",
        (24.80, 58.33, 25.25, 58.52),
        (25.03, 58.43),
        10,
        {
            "en": 'Soomaa is known for its "fifth season": floods across rivers, meadows and forests after snowmelt or heavy rain.',
            "et": "Soomaa on tuntud oma „viienda aastaaja“ poolest: pärast lumesulamist või tugevaid sademeid ujutab "
            "vesi üle jõed, luhad ja metsad.",
        },
    ),
    FloodSite(
        "parnu",
        "Lower Pärnu River",
        (24.45, 58.36, 24.80, 58.48),
        (24.62, 58.42),
        11,
        {
            "en": "The lower Pärnu River flows past Sindi into Pärnu Bay, where river floods and coastal storm surges can combine.",
            "et": "Pärnu jõe alamjooks voolab Sindi kaudu Pärnu lahte, kus jõe üleujutused ja tormiaegne veetõus "
            "võivad kokku langeda.",
        },
    ),
)


def estonia(site_ids: list[str] | None = None) -> FloodRegion:
    """The Estonian flood region: sites, land outline, river lines and the passes over Estonia."""
    sites = [s for s in ESTONIA_SITES if site_ids is None or s.id in site_ids]
    return FloodRegion(
        sites,
        land=data.land("estonia"),
        rivers=data.rivers("estonia"),
        orbits=ESTONIA_ORBITS,
        pass_time=ESTONIA_PASS_TIME,
    )

from __future__ import annotations

import datetime as dt
import logging
from dataclasses import asdict, dataclass

log = logging.getLogger(__name__)

ASSETS = ("red", "rededge1", "scl")


@dataclass(frozen=True)
class Sample:
    id: str
    lon: float
    lat: float
    date: dt.date
    chl: float
    group: str = ""  #: e.g. the lake name, used to split statistics


@dataclass(frozen=True)
class Matchup:
    sample: Sample
    scene: str | None = None
    scene_date: dt.date | None = None
    days: int | None = None
    n_water: int = 0
    ndci: float | None = None
    chl_sat: float | None = None

    def as_dict(self) -> dict:
        d = asdict(self.sample) | {
            k: v for k, v in asdict(self).items() if k != "sample"
        }
        return {
            k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in d.items()
        }

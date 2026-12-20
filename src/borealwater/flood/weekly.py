from __future__ import annotations

import datetime as dt

import numpy as np

#: Minimum share (%) of normal water that must look open for a usable week.
MIN_OPEN = 60
#: Minimum share of the site a scene must cover.
MIN_COVERAGE = 0.85


def week_starts(start: dt.date, end: dt.date) -> list[dt.date]:
    d = start - dt.timedelta(days=start.weekday())
    out = []
    while d <= end:
        out.append(d)
        d += dt.timedelta(days=7)
    return out

"""One trustworthy scene per week.

Wind-roughened or ice-covered water is bright to radar. The scene in which the
normal (summer) water looks most open is therefore the most trustworthy one
for mapping floods; if even that scene shows under ``min_open`` percent, the
week is left empty.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

import numpy as np

#: Minimum share (%) of normal water that must look open for a usable week.
MIN_OPEN = 60
#: Minimum share of the site a scene must cover.
MIN_COVERAGE = 0.85


def week_starts(start: dt.date, end: dt.date) -> list[dt.date]:
    """Mondays from the week containing ``start`` up to ``end``."""
    d = start - dt.timedelta(days=start.weekday())
    out = []
    while d <= end:
        out.append(d)
        d += dt.timedelta(days=7)
    return out


def open_share(water: np.ndarray, valid: np.ndarray, reference: np.ndarray, min_pixels: int = 50) -> int | None:
    """Percent of the observed normal water that looks open; ``None`` if under ``min_pixels`` seen."""
    seen = int((reference & valid).sum())
    if seen < min_pixels:
        return None
    return round(100 * int((reference & water).sum()) / seen)


def pick_scene(
    scenes: Sequence[dict], min_coverage: float = MIN_COVERAGE, min_open: int | None = MIN_OPEN
) -> dict | None:
    """The best scene of a week.

    Each scene is a dict with ``coverage`` (0-1) and ``open_ref`` (percent or None).
    Scenes below ``min_coverage`` are skipped; the winner has the highest
    ``open_ref``, then the highest coverage. If ``min_open`` is set and the
    winner is below it, the week is rejected (``None``). A winner whose
    ``open_ref`` is unknown (too little normal water seen) is kept.
    """
    good = [s for s in scenes if s.get("coverage", 0) >= min_coverage]
    if not good:
        return None
    best = max(good, key=lambda s: (s.get("open_ref") or 0, s["coverage"]))
    if min_open is not None and best.get("open_ref") is not None and best["open_ref"] < min_open:
        return None
    return best

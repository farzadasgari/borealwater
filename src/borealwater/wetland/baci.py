from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Iterable, Mapping

#: Effect (NDMI units) above which the signal is called clear.
CLEAR_EFFECT = 0.03
#: Effect above which the signal is called weak; below it, no clear signal.
WEAK_EFFECT = 0.01


def period_mean(
    series: Iterable[Mapping], key: str, period: tuple[int, int], year_key: str = "year"
) -> float | None:
    values = []
    for rec in series:
        year = int(str(rec[year_key])[:4])
        if period[0] <= year <= period[1] and rec.get(key) is not None:
            values.append(float(rec[key]))
    return sum(values) / len(values) if values else None


@dataclass(frozen=True)
class BaciResult:
    site_change: float
    reference_change: float

    @property
    def effect(self) -> float:
        return self.site_change - self.reference_change


def baci_effect(
    site_before: float,
    site_after: float,
    reference_before: float,
    reference_after: float,
) -> BaciResult:
    return BaciResult(site_after - site_before, reference_after - reference_before)


def classify_effect(
    effect: float | None, clear: float = CLEAR_EFFECT, weak: float = WEAK_EFFECT
) -> str | None:
    if effect is None:
        return None
    return "clear" if effect > clear else "weak" if effect > weak else "none"


def yearly_differences(
    series: Iterable[Mapping],
    site_key: str,
    reference_key: str,
    period: tuple[int, int],
    year_key: str = "year",
) -> list[float]:
    out = []
    for rec in series:
        year = int(str(rec[year_key])[:4])
        s, r = rec.get(site_key), rec.get(reference_key)
        if period[0] <= year <= period[1] and s is not None and r is not None:
            out.append(float(s) - float(r))
    return out


@dataclass(frozen=True)
class BaciUncertainty:
    effect: float
    low: float
    high: float
    level: float
    p_value: float
    n_permutations: int
    n_before: int
    n_after: int

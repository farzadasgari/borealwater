"""Before-After-Control-Impact (BACI) estimate of a restoration effect."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations

import numpy as np

#: Effect (NDMI units) above which the signal is called clear.
CLEAR_EFFECT = 0.03
#: Effect above which the signal is called weak; below it, no clear signal.
WEAK_EFFECT = 0.01


def period_mean(
    series: Iterable[Mapping], key: str, period: tuple[int, int], year_key: str = "year"
) -> float | None:
    """Mean of ``key`` over records whose year lies in ``period`` (inclusive); ``None`` if empty.

    ``year_key`` may hold an int (2022) or a date string ("2022-07").
    """
    values = []
    for rec in series:
        year = int(str(rec[year_key])[:4])
        if period[0] <= year <= period[1] and rec.get(key) is not None:
            values.append(float(rec[key]))
    return sum(values) / len(values) if values else None


@dataclass(frozen=True)
class BaciResult:
    """Changes in the site and the reference, and the effect (site change minus reference change)."""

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
    """BACI effect from the four period means."""
    return BaciResult(site_after - site_before, reference_after - reference_before)


def classify_effect(
    effect: float | None, clear: float = CLEAR_EFFECT, weak: float = WEAK_EFFECT
) -> str | None:
    """``"clear"``, ``"weak"`` or ``"none"`` for an effect; ``None`` if the effect is unknown."""
    if effect is None:
        return None
    return "clear" if effect > clear else "weak" if effect > weak else "none"


# ---------------------------------------------------------------- uncertainty
def yearly_differences(
    series: Iterable[Mapping],
    site_key: str,
    reference_key: str,
    period: tuple[int, int],
    year_key: str = "year",
) -> list[float]:
    """Site minus reference, one value per year of ``period`` that has both (the BACI building block)."""
    out = []
    for rec in series:
        year = int(str(rec[year_key])[:4])
        s, r = rec.get(site_key), rec.get(reference_key)
        if period[0] <= year <= period[1] and s is not None and r is not None:
            out.append(float(s) - float(r))
    return out


@dataclass(frozen=True)
class BaciUncertainty:
    """Spread of a BACI effect estimated from the year-to-year variation.

    ``effect`` = mean(after differences) - mean(before differences);
    ``low``/``high`` = percentile bootstrap interval over years (``level``);
    ``p_value`` = exact one-sided permutation test: the share of all ways to
    label the years "before"/"after" (same group sizes) whose effect is at
    least the observed one. With few years the smallest possible p-value is
    ``1 / n_permutations``, which is reported so readers can judge it.
    """

    effect: float
    low: float
    high: float
    level: float
    p_value: float
    n_permutations: int
    n_before: int
    n_after: int


def baci_uncertainty(
    before: Sequence[float],
    after: Sequence[float],
    level: float = 0.95,
    n_boot: int = 10_000,
    seed: int = 0,
) -> BaciUncertainty:
    """Bootstrap interval and permutation p-value of a BACI effect from yearly site-minus-reference values."""
    b, a = np.asarray(before, float), np.asarray(after, float)
    if b.size < 1 or a.size < 1:
        raise ValueError("need at least one before and one after year")
    effect = float(a.mean() - b.mean())
    rng = np.random.default_rng(seed)
    boots = rng.choice(a, (n_boot, a.size)).mean(axis=1) - rng.choice(
        b, (n_boot, b.size)
    ).mean(axis=1)
    tail = (1 - level) / 2
    low, high = np.quantile(boots, [tail, 1 - tail])
    pooled = np.concatenate([b, a])
    perms = [np.asarray(idx) for idx in combinations(range(pooled.size), a.size)]
    hits = 0
    for idx in perms:
        mask = np.zeros(pooled.size, bool)
        mask[idx] = True
        if pooled[mask].mean() - pooled[~mask].mean() >= effect - 1e-12:
            hits += 1
    return BaciUncertainty(
        effect,
        float(low),
        float(high),
        level,
        hits / len(perms),
        len(perms),
        b.size,
        a.size,
    )

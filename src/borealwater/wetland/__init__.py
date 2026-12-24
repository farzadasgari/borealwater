"""Peatland rewetting effect from Sentinel-2.

NDMI (B8A, B11) rises when vegetation and peat are wetter. A Before-After-
Control-Impact (BACI) design compares the restored bog with reference bogs
before and after the works, so a wet or dry year affects both and cancels out:

    effect = (site_after - site_before) - (reference_after - reference_before)

End to end::

    import borealwater as bow

    result = bow.wetland.run(bow.wetland.ESTONIA_SITES, before=(2017, 2018), after=(2022, 2025))
    result.assessments["sirtsi"]["effect"]
"""

from .baci import (
    BaciResult,
    BaciUncertainty,
    baci_effect,
    baci_uncertainty,
    classify_effect,
    period_mean,
    yearly_differences,
)
from .indices import ndmi
from .pipeline import (
    WetlandResult,
    WetlandSettings,
    WetlandSite,
    run,
    summer_composites,
)
from .sites import ESTONIA_SITES
from .zones import build_zones, zone_mean

__all__ = [
    "ESTONIA_SITES",
    "BaciResult",
    "BaciUncertainty",
    "WetlandResult",
    "WetlandSettings",
    "WetlandSite",
    "baci_effect",
    "baci_uncertainty",
    "build_zones",
    "classify_effect",
    "ndmi",
    "period_mean",
    "run",
    "summer_composites",
    "yearly_differences",
    "zone_mean",
]

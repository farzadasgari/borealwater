"""borealwater: account-free satellite monitoring of boreal waters.

Turns open Copernicus Sentinel-1 and Sentinel-2 data into three indicators:

* :mod:`borealwater.flood`   - weekly flood extent from Sentinel-1 radar,
* :mod:`borealwater.wetland` - peatland rewetting effect (NDMI, BACI design),
* :mod:`borealwater.bloom`   - lake chlorophyll-a from Sentinel-2 (NDCI).

Shared data access, grids and masks live in :mod:`borealwater.core`. The
conventional alias is ``bow``::

    import borealwater as bow

    result = bow.flood.run(bow.flood.estonia(), "2024-11-04", "2025-06-01", ref_year=2025)

Submodules are imported on first use, so ``import borealwater`` stays fast.
"""

from __future__ import annotations

import importlib

__version__ = "0.1.0.dev0"

_SUBMODULES = ("core", "flood", "wetland", "bloom")

__all__ = ["__version__", *_SUBMODULES]


def __getattr__(name: str):
    if name in _SUBMODULES:
        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(__all__)

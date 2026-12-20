from __future__ import annotations

import json
from functools import cache
from importlib import resources

#: Regions with bundled layers.
REGIONS = ("estonia",)
#: Layers available per region.
LAYERS = ("estonia", "lakes", "rivers")


@cache
def load(layer: str, region: str = "estonia") -> dict:
    """A bundled layer as a GeoJSON FeatureCollection (dict)."""
    if region not in REGIONS or layer not in LAYERS:
        raise KeyError(f"no bundled layer {layer!r} for region {region!r}")
    text = (
        resources.files(__name__)
        .joinpath(region, f"{layer}.json")
        .read_text(encoding="utf-8")
    )
    return json.loads(text)

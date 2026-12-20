from __future__ import annotations

import json
from functools import cache
from importlib import resources

from shapely.geometry import shape
from shapely.ops import unary_union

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


def features(layer: str, region: str = "estonia", name: str | None = None) -> list:
    return [
        shape(f["geometry"])
        for f in load(layer, region)["features"]
        if name is None or f["properties"].get("name") == name
    ]


def land(region: str = "estonia"):
    return unary_union(features(region, region))


def lake(name: str, region: str = "estonia"):
    found = features("lakes", region, name)
    if not found:
        raise KeyError(f"no lake named {name!r} in {region!r}")
    return unary_union(found)


def rivers(region: str = "estonia") -> list:
    return features("rivers", region)

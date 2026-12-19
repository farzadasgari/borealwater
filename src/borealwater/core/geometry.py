from typing import Any
from shapely.geometry import mapping


def round_coords(geometry: dict[str, Any], ndigits: int = 5) -> dict[str, Any]:
    """GeoJSON geometry with coordinates rounded (5 decimals of a degree is about 1 m)."""

    def rnd(c):
        if isinstance(c[0], (int, float)):
            return [round(float(v), ndigits) for v in c]
        return [rnd(x) for x in c]

    return {"type": geometry["type"], "coordinates": rnd(geometry["coordinates"])}


def feature_collection(features: list[dict], metadata: dict | None = None) -> dict:
    """A GeoJSON FeatureCollection with an optional top-level ``metadata`` block."""
    fc: dict[str, Any] = {"type": "FeatureCollection", "features": features}
    if metadata:
        fc["metadata"] = metadata
    return fc


def feature(geometry, properties: dict, ndigits: int = 5) -> dict:
    """GeoJSON Feature from a shapely geometry (or GeoJSON dict), coordinates rounded."""
    geom = geometry if isinstance(geometry, dict) else mapping(geometry)
    return {
        "type": "Feature",
        "properties": properties,
        "geometry": round_coords(geom, ndigits),
    }

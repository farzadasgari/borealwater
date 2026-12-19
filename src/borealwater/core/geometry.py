"""GeoJSON and vector helpers shared by all modules."""

from __future__ import annotations

from typing import Any

import numpy as np
import shapely
from rasterio.features import shapes
from shapely.geometry import mapping, shape
from shapely.ops import unary_union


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


def mask_to_geometry(
    mask: np.ndarray,
    transform,
    min_ha: float = 1.0,
    simplify: float = 0.0,
    connectivity: int = 4,
):
    """Merge the True patches of a boolean grid into one projected geometry.

    Patches under ``min_ha`` hectares are dropped; the union is simplified with
    tolerance ``simplify`` (map units). Returns ``None`` if nothing is left.
    """
    mask = np.asarray(mask, dtype=bool)
    if not mask.any():
        return None
    parts = [
        shape(g)
        for g, _ in shapes(
            mask.astype(np.uint8),
            mask=mask,
            transform=transform,
            connectivity=connectivity,
        )
    ]
    parts = [p for p in parts if p.area / 1e4 >= min_ha]
    if not parts:
        return None
    merged = unary_union(parts)
    if simplify:
        merged = merged.simplify(simplify, preserve_topology=True)
    return None if merged.is_empty else merged


def as_multipolygon(geom) -> shapely.MultiPolygon | None:
    """Polygon or MultiPolygon (or a list of them) as one MultiPolygon; ``None`` if empty."""
    items = geom if isinstance(geom, (list, tuple)) else [geom]
    parts = []
    for g in items:
        if g is None or g.is_empty:
            continue
        parts.extend(g.geoms if hasattr(g, "geoms") else [g])
    return shapely.MultiPolygon(parts) if parts else None

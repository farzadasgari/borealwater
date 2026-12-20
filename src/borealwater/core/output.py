"""Writing results as compact JSON files (GeoJSON layers and time series)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_json(path: str | Path, obj: Any, compact: bool = True) -> Path:
    """Write ``obj`` as UTF-8 JSON, creating parent folders. Returns the path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(
        obj,
        ensure_ascii=False,
        separators=(",", ":") if compact else None,
        indent=None if compact else 2,
    )
    path.write_text(text, encoding="utf-8")
    return path

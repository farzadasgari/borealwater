from __future__ import annotations

import argparse
from pathlib import Path

from . import __version__
MODULES = {
    "flood": "weekly flood extent from Sentinel-1 radar",
    "wetland": "peatland rewetting effect from Sentinel-2 NDMI (BACI)",
    "bloom": "lake chlorophyll-a from Sentinel-2 NDCI",
}
PRESETS = ("estonia",)


def _common(p: argparse.ArgumentParser, out: str) -> None:
    p.add_argument(
        "--preset",
        choices=PRESETS,
        default="estonia",
        help="region preset (default: estonia)",
    )
    p.add_argument(
        "--sites", help="comma-separated site ids of the preset (default: all)"
    )
    p.add_argument(
        "--out", type=Path, default=Path(out), help=f"output folder (default: {out})"
    )
    p.add_argument(
        "--workers", type=int, default=8, help="parallel downloads (default: 8)"
    )
    p.add_argument(
        "--cache",
        type=Path,
        help="cache folder (default: $BOREALWATER_CACHE or ~/.cache/borealwater)",
    )
    p.add_argument("-v", "--verbose", action="store_true", help="log progress")

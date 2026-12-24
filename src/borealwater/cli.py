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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="borealwater", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    sub = parser.add_subparsers(dest="command", metavar="command")
    sub.add_parser("info", help="list the modules and presets")

    p = sub.add_parser("flood", help=MODULES["flood"])
    _common(p, "out/flood")
    p.add_argument("--start", default="2024-11-04", help="first day, YYYY-MM-DD")
    p.add_argument("--end", default="2025-06-01", help="last day, YYYY-MM-DD")
    p.add_argument(
        "--ref-year",
        type=int,
        default=2025,
        help="summer (July-August) used as normal water",
    )

    p = sub.add_parser("wetland", help=MODULES["wetland"])
    _common(p, "out/wetland")
    p.add_argument(
        "--before", type=int, nargs=2, default=(2017, 2018), metavar=("FIRST", "LAST")
    )
    p.add_argument(
        "--after", type=int, nargs=2, default=(2022, 2025), metavar=("FIRST", "LAST")
    )

    p = sub.add_parser("bloom", help=MODULES["bloom"])
    _common(p, "out/bloom")
    p.add_argument("--year", type=int, default=2025, help="summer to process")
    return parser


def _pick(items, ids: str | None):
    if not ids:
        return list(items)
    wanted = [i.strip() for i in ids.split(",") if i.strip()]
    known = {x.id for x in items}
    unknown = [i for i in wanted if i not in known]
    if unknown:
        raise SystemExit(
            f"unknown site id(s): {', '.join(unknown)}; choose from {', '.join(sorted(known))}"
        )
    return [x for x in items if x.id in wanted]

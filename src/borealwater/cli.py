"""Command line interface: ``borealwater <command> [options]``.

Each module command runs the end-to-end pipeline on a preset region and
writes its JSON/GeoJSON files to ``--out``. For your own sites use the Python
API (``bow.flood.run``, ``bow.wetland.run``, ``bow.bloom.run``).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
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


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command in (None, "info"):
        print(f"borealwater {__version__}")
        for name, text in MODULES.items():
            print(f"  {name:8s} {text}")
        print(f"presets: {', '.join(PRESETS)}")
        return 0
    if args.cache:
        os.environ["BOREALWATER_CACHE"] = str(args.cache)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(name)s %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.command == "flood":
        from . import flood

        region = flood.estonia()
        region.sites = _pick(region.sites, args.sites)
        result = flood.run(
            region, args.start, args.end, args.ref_year, workers=args.workers
        )
        for s in region.sites:
            peak = result.peak(s.id)
            text = (
                f"peak flood {peak['excess_ha']} ha in the week of {peak['date']}"
                if peak
                else "no usable weeks"
            )
            print(f"{s.id}: {text}")
    elif args.command == "wetland":
        from . import wetland

        result = wetland.run(
            _pick(wetland.ESTONIA_SITES, args.sites),
            before=tuple(args.before),
            after=tuple(args.after),
            workers=args.workers,
        )
        for sid, a in result.assessments.items():
            print(
                f"{sid}: effect {a['effect']:+.3f} NDMI ({a['status']})"
                if a["effect"] is not None
                else f"{sid}: effect unknown"
            )
    else:
        from . import bloom

        result = bloom.run(
            _pick(bloom.estonia(), args.sites), args.year, workers=args.workers
        )
        for aid, rows in result.timeseries.items():
            vals = [r["chl_mean"] for r in rows if r["chl_mean"] is not None]
            print(
                f"{aid}: highest weekly mean {max(vals):.1f} mg/m3"
                if vals
                else f"{aid}: no clear weeks"
            )
    for path in result.to_files(args.out):
        print(f"wrote {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

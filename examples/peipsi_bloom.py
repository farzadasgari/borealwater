"""Figure: summer 2025 chlorophyll-a in Lake Peipsi, Lake Võrtsjärv and Pärnu Bay, from Sentinel-2.

    python examples/peipsi_bloom.py [--out out/bloom]

Expected: highest weekly lake means of about 25.7 mg/m3 (Peipsi) and 31.8 mg/m3 (Võrtsjärv).
Values are an uncalibrated NDCI estimate: read them as relative change.
"""

import argparse
import datetime as dt
import logging
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from _style import AQUA, BLUE, MUTED, ORANGE, apply

import borealwater as bow


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--year", type=int, default=2025)
    ap.add_argument("--out", type=Path, default=Path("out/bloom"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    areas = bow.bloom.estonia()
    result = bow.bloom.run(areas, args.year)
    result.to_files(args.out)

    apply()
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    low = bow.bloom.THRESHOLDS[0]
    ax.axhline(low, color=MUTED, linewidth=0.8, linestyle=(0, (4, 3)))
    ax.text(dt.date(args.year, 6, 2), low + 0.6, f"{low:g} mg/m³: moderate", color=MUTED, fontsize=7.5)
    for area, color in zip(areas, (BLUE, ORANGE, AQUA), strict=True):
        rows = [r for r in result.timeseries[area.id] if r["chl_mean"] is not None]
        x = [dt.date.fromisoformat(r["week"]) for r in rows]
        y = [r["chl_mean"] for r in rows]
        ax.plot(x, y, color=color, marker="o", markersize=4)
        ax.text(x[-1] + dt.timedelta(days=2), y[-1], area.name, va="center", fontsize=8)
        print(f"{area.name}: highest weekly mean {max(y):.1f} mg/m3, {len(rows)} clear weeks")
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.set_xlim(right=ax.get_xlim()[1] + 22)
    ax.set_ylim(bottom=0)
    ax.set_ylabel("Weekly mean chlorophyll-a (mg/m³)")
    ax.set_title(f"Chlorophyll-a estimate (NDCI), summer {args.year}, Sentinel-2")
    args.out.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out / "bloom_weekly.png")
    print(f"Figure: {args.out / 'bloom_weekly.png'}")


if __name__ == "__main__":
    main()

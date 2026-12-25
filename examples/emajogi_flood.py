"""Figure: the 2024-25 flood season on the Emajõgi (Tartu to Lake Peipsi) from Sentinel-1.

    python examples/emajogi_flood.py [--out out/emajogi]

Downloads only the radar pixels over the site (first run about 15-30 min,
cached reruns under a minute). Expected: peak flood of 488 ha in the week of
10 February 2025, the ice-jam period.
"""

import argparse
import datetime as dt
import logging
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from _style import BLUE, MUTED, apply

import borealwater as bow


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=Path("out/emajogi"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    region = bow.flood.estonia(["emajogi"])
    result = bow.flood.run(region, "2024-11-04", "2025-06-01", ref_year=2025)
    result.to_files(args.out)
    peak = result.peak("emajogi")
    print(f"Peak flood: {peak['excess_ha']} ha in the week of {peak['date']} (scene of {peak['acquired']})")
    print(f"Radar passes used: {result.metadata['scenes_used']}")

    rows = result.timeseries["emajogi"]
    apply()
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    for r in rows:
        week = dt.date.fromisoformat(r["date"])
        if r["excess_ha"] is not None:
            ax.bar(week, r["excess_ha"], width=5.5, color=BLUE, align="edge")
        elif r["quality"] == "Ice or wind":
            ax.bar(week, 25, width=5.5, align="edge", facecolor="none", edgecolor="#a6a6a6", hatch="///", linewidth=0)
    ymax = max(r["excess_ha"] or 0 for r in rows)
    ax.set_ylim(0, ymax * 1.18)
    pw = dt.date.fromisoformat(peak["date"])
    ax.annotate(
        f"{peak['excess_ha']} ha, ice jam\n(week of {pw:%d %b %Y})",
        (pw + dt.timedelta(days=3), peak["excess_ha"]),
        xytext=(14, -4),
        textcoords="offset points",
        va="top",
        fontsize=8,
    )
    ax.text(
        0.99,
        0.97,
        "hatched: river ice or wind, week left empty",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=7.5,
        color=MUTED,
    )
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    ax.set_ylabel("Flood water outside normal channels (ha)")
    ax.set_title("Emajõgi, Tartu to Lake Peipsi: weekly flood extent, Sentinel-1 VV")
    args.out.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out / "emajogi_flood.png")
    print(f"Figure: {args.out / 'emajogi_flood.png'}")


if __name__ == "__main__":
    main()

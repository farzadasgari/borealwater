"""Figure: summer wetness of two restored bogs versus reference bogs (BACI), from Sentinel-2.

    python examples/sirtsi_rewetting.py [--out out/wetland]

Expected: Sirtsi effect +0.038 NDMI (clear signal), Ohepalu +0.007 (no clear signal).
"""

import argparse
import logging
from pathlib import Path

import matplotlib.pyplot as plt
from _style import BLUE, GRID, MUTED, ORANGE, apply

import borealwater as bow

BEFORE, AFTER = (2017, 2018), (2022, 2025)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=Path("out/wetland"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    result = bow.wetland.run(bow.wetland.ESTONIA_SITES, before=BEFORE, after=AFTER)
    result.to_files(args.out)
    print(f"{'site':10s} {'site change':>12s} {'ref change':>11s} {'effect':>8s}  verdict")
    for sid, a in result.assessments.items():
        verdict = bow.wetland.classify_effect(a["effect"])
        print(
            f"{sid:10s} {a['wetness_change_site']:+12.3f} {a['wetness_change_reference']:+11.3f} "
            f"{a['effect']:+8.3f}  {verdict}"
        )

    apply()
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True)
    for ax, site in zip(axes, bow.wetland.ESTONIA_SITES, strict=True):
        rows = [r for r in result.timeseries[site.id] if r["wetness_site"] is not None]
        years = [int(r["month"][:4]) for r in rows]
        for lo, hi in (BEFORE, AFTER):
            ax.axvspan(lo - 0.4, hi + 0.4, color=GRID, alpha=0.5, linewidth=0)
        ax.plot(years, [r["wetness_site"] for r in rows], color=BLUE, marker="o", markersize=4)
        ax.plot(years, [r["wetness_reference"] for r in rows], color=ORANGE, marker="o", markersize=4)
        ax.text(years[-1] + 0.25, rows[-1]["wetness_site"], "restored", color="#191919", va="center", fontsize=8)
        ax.text(years[-1] + 0.25, rows[-1]["wetness_reference"], "reference", color="#191919", va="center", fontsize=8)
        a = result.assessments[site.id]
        ax.set_title(f"{site.name}: effect {a['effect']:+.3f}")
        ax.set_xlim(years[0] - 0.6, years[-1] + 2.2)
        ax.set_xticks([2017, 2019, 2021, 2023, 2025])
        ax.text(
            sum(BEFORE) / 2,
            0.985,
            "before",
            transform=ax.get_xaxis_transform(),
            ha="center",
            va="top",
            color=MUTED,
            fontsize=7.5,
        )
        ax.text(
            sum(AFTER) / 2,
            0.985,
            "after",
            transform=ax.get_xaxis_transform(),
            ha="center",
            va="top",
            color=MUTED,
            fontsize=7.5,
        )
    axes[0].set_ylabel("Summer median NDMI (wetter = higher)")
    args.out.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out / "rewetting_baci.png")
    print(f"Figure: {args.out / 'rewetting_baci.png'}")


if __name__ == "__main__":
    main()

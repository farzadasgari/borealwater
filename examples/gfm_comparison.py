"""Figure: weekly flood area from borealwater against Copernicus Global Flood Monitoring (GFM), winter 2024-25.

    python examples/gfm_comparison.py [--out out/gfm]

For every week, GFM's ensemble flood map of the same Sentinel-1 acquisition is
read from the open EODC catalogue and both maps are counted on the same
pixels: the land where GFM gives an answer (outside its exclusion mask).
"""

import argparse
import json
import logging
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from _style import BLUE, MUTED, ORANGE, apply
from scipy import stats

import borealwater as bow

PANELS = ("emajogi", "soomaa")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=Path("out/gfm"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    result = bow.flood.run(bow.flood.estonia(), "2024-11-04", "2025-06-01", ref_year=2025)
    names = {s["id"]: s["name"] for s in result.sites}
    tables = {}
    for site in names:
        rows = [r for r in bow.flood.gfm.compare(result, site) if r["gfm_items"]]
        tables[site] = rows
        ours = np.array([r["ours_ha"] for r in rows], float)
        gfm = np.array([r["gfm_ha"] for r in rows], float)
        r = stats.pearsonr(ours, gfm).statistic
        peak_ours, peak_gfm = rows[int(ours.argmax())]["date"], rows[int(gfm.argmax())]["date"]
        caught = sum(x["both_ha"] for x in rows) / max(gfm.sum(), 1)
        print(
            f"{names[site]:28s} weeks {len(rows):2d}  r = {r:.2f}  GFM flood also mapped by borealwater {caught:.0%}  "
            f"peak: borealwater {peak_ours}, GFM {peak_gfm}  GFM answers on {np.median([x['gfm_answer_pct'] for x in rows]):.0f}% of land"
        )
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "gfm_comparison.json").write_text(json.dumps(tables, indent=1))

    apply()
    fig, axes = plt.subplots(1, len(PANELS), figsize=(8.4, 3.0), sharey=False)
    for ax, site in zip(axes, PANELS, strict=True):
        rows = tables[site]
        ours = [r["ours_ha"] for r in rows]
        gfm = [r["gfm_ha"] for r in rows]
        r = stats.pearsonr(ours, gfm).statistic
        # break the lines where weeks are missing (ice, wind or no GFM map), so no week is interpolated
        x, y1, y2 = [], [], []
        for i, row in enumerate(rows):
            day = np.datetime64(row["date"])
            if i and (day - x[-1]).astype(int) > 7:
                x.append(day - 1)
                y1.append(np.nan)
                y2.append(np.nan)
            x.append(day)
            y1.append(row["ours_ha"])
            y2.append(row["gfm_ha"])
        ax.plot(x, y1, "-o", color=BLUE, markersize=3.5, label="borealwater")
        ax.plot(x, y2, "-o", color=ORANGE, markersize=3.5, label="Copernicus GFM")
        ax.set_title(f"{names[site].split(' (')[0]}: r = {r:.2f}")
        ax.set_ylabel("Flooded area (ha)")
        ax.set_ylim(bottom=0)
        ax.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%b"))
    axes[0].legend(loc="upper left", frameon=False)
    fig.text(
        0.01,
        -0.04,
        "Same Sentinel-1 acquisitions, counted on the land where GFM gives an answer; gaps are weeks without a map.",
        color=MUTED,
        fontsize=7.5,
    )
    fig.tight_layout()
    fig.savefig(args.out / "gfm_comparison.png")
    print(f"Figure: {args.out / 'gfm_comparison.png'}")


if __name__ == "__main__":
    main()

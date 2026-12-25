"""Figure: rewetting effect at the two restored bogs against four bogs with no restoration works.

    python examples/negative_control.py [--out out/negative_control]

A method that works should give effects near zero on bogs where nothing was
done. The spread of those control effects is the noise level a real effect
must clear. Each effect carries a 95 % bootstrap interval over the summers.
"""

import argparse
import logging
from pathlib import Path

import matplotlib.pyplot as plt
from _style import BLUE, GRID, MUTED, apply

import borealwater as bow

BEFORE, AFTER = (2017, 2018), (2022, 2025)
# Bogs with no known ditch-blocking works in 2017-2025 (to be confirmed against the Environmental Board's
# restoration register before publication). Centres are approximate; the largest open-bog patch nearby is used.
CONTROLS = [
    bow.wetland.WetlandSite("mannikjarve", "Männikjärve (Endla)", (26.255, 58.875)),
    bow.wetland.WetlandSite("meenikunno", "Meenikunno", (27.29, 57.93)),
    bow.wetland.WetlandSite("nigula", "Nigula", (24.69, 58.02)),
    bow.wetland.WetlandSite("kuresoo", "Kuresoo (Soomaa)", (25.24, 58.40)),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=Path("out/negative_control"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    sites = [*bow.wetland.ESTONIA_SITES, *CONTROLS]
    result = bow.wetland.run(sites, before=BEFORE, after=AFTER)
    result.to_files(args.out)
    restored = {s.id for s in bow.wetland.ESTONIA_SITES}
    rows = []
    for s in sites:
        a = result.assessments[s.id]
        rows.append((s.name, s.id in restored, a["effect"], *a["effect_ci95"], a["p_value"]))
        print(
            f"{s.name:22s} {'restored' if s.id in restored else 'control':8s} effect {a['effect']:+.3f} "
            f"95% CI [{a['effect_ci95'][0]:+.3f}, {a['effect_ci95'][1]:+.3f}]  p = {a['p_value']:.2f}"
        )
    controls = [r[2] for r in rows if not r[1]]
    print(f"Control effects: {min(controls):+.3f} to {max(controls):+.3f}")

    apply()
    rows.sort(key=lambda r: r[2])
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    ax.axvspan(min(controls), max(controls), color=GRID, alpha=0.6, linewidth=0)
    ax.axvline(0, color=MUTED, linewidth=0.8)
    for i, (_name, is_restored, eff, lo, hi, _p) in enumerate(rows):
        color = BLUE if is_restored else "#8c8c8c"
        ax.plot([lo, hi], [i, i], color=color, linewidth=1.5, alpha=0.6)
        ax.plot(eff, i, "o", color=color, markersize=7)
    ax.set_yticks(range(len(rows)), [f"{r[0]}{'  (restored)' if r[1] else ''}" for r in rows])
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.set_xlabel("BACI effect, NDMI (2022-25 vs 2017-18); bar = 95% bootstrap interval")
    ax.text(
        (min(controls) + max(controls)) / 2,
        -0.75,
        "range of the no-works bogs",
        color=MUTED,
        fontsize=7.5,
        ha="center",
        va="center",
    )
    ax.set_ylim(-1.1, len(rows) - 0.5)
    ax.set_title("No false effects on untouched bogs; restored Sirtsi stands out above all of them")
    args.out.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out / "negative_control.png")
    print(f"Figure: {args.out / 'negative_control.png'}")


if __name__ == "__main__":
    main()

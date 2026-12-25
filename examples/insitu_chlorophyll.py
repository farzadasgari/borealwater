"""Figure: Sentinel-2 chlorophyll-a against the Estonian state monitoring samples, summer 2025.

    python examples/insitu_chlorophyll.py [--days 1] [--out out/insitu]

The in-situ values come from the open API of the Estonian Environment Agency
(keskkonnaandmed.envir.ee, national environmental monitoring programme): every
chlorophyll-a sample from Lake Peipsi, Lake Võrtsjärv and Pärnu Bay taken
between mid-May and mid-October 2025. Each sample is paired with the closest
Sentinel-2 scene within ``--days`` days whose 3 x 3 pixel window (60 m) is
mostly clear water. No calibration to these data is applied: the satellite
values use the global NDCI fit of the bloom module unchanged.
"""

import argparse
import datetime as dt
import json
import logging
import urllib.parse
import urllib.request
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from _style import AQUA, BLUE, MUTED, ORANGE, apply
from pyproj import Transformer

import borealwater as bow

API = "https://keskkonnaandmed.envir.ee/f_keskkonnaseire"
CHL_CODES = ("N100002487", "N100002488")  # chlorophyll-a, µg/l (= mg/m³)
WATERS = {
    "Peipsi järv": "Peipsi",
    "Võrtsjärv": "Võrtsjärv",
    "Pärnu lahe keskosa": "Pärnu Bay",
    "Pärnu lahe avaosa": "Pärnu Bay",
}
COLORS = {"Peipsi": BLUE, "Võrtsjärv": ORANGE, "Pärnu Bay": AQUA}


def fetch_samples(start: str, end: str) -> list[bow.bloom.Sample]:
    """Chlorophyll-a samples from the Estonian monitoring API (coordinates are L-EST97, EPSG:3301)."""
    query = [
        (
            "select",
            "naitaja_kood,vaartus_arv_moodetud,seireaeg_algus,proov_vaatlus_koordx,proov_vaatlus_koordy,"
            "seirekoht_koordx,seirekoht_koordy,veekogu_nimi,vaartus_staatus",
        ),
        ("naitaja_kood", f"in.({','.join(CHL_CODES)})"),
        ("seireaeg_algus", f"gte.{start}"),
        ("seireaeg_algus", f"lt.{end}"),
    ]
    with urllib.request.urlopen(f"{API}?{urllib.parse.urlencode(query)}", timeout=120) as r:
        rows = json.load(r)
    to_lonlat = Transformer.from_crs(3301, 4326, always_xy=True)
    samples = []
    for i, r in enumerate(rows):
        group = WATERS.get(r["veekogu_nimi"])
        if not group or r["vaartus_arv_moodetud"] is None or r["vaartus_staatus"] != "VALID":
            continue
        north = float(r["proov_vaatlus_koordx"] or r["seirekoht_koordx"])  # L-EST97 x is northing
        east = float(r["proov_vaatlus_koordy"] or r["seirekoht_koordy"])
        lon, lat = to_lonlat.transform(east, north)
        when = dt.date.fromisoformat(r["seireaeg_algus"][:10])
        samples.append(bow.bloom.Sample(f"s{i}", lon, lat, when, float(r["vaartus_arv_moodetud"]), group))
    return samples


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--days", type=int, default=1, help="largest time gap between sample and scene")
    ap.add_argument("--out", type=Path, default=Path("out/insitu"))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    samples = fetch_samples("2025-05-15", "2025-10-15")
    matches = bow.bloom.match_samples(samples, epsg=32635, max_days=args.days)
    ok = [m for m in matches if m.chl_sat is not None]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "matchups.json").write_text(json.dumps([m.as_dict() for m in matches], indent=1, ensure_ascii=False))

    insitu = np.array([m.sample.chl for m in ok])
    sat = np.array([m.chl_sat for m in ok])
    s = bow.bloom.matchup_stats(insitu, sat)
    classes = np.mean([bow.bloom.risk_class(a) == bow.bloom.risk_class(b) for a, b in zip(insitu, sat, strict=True)])
    print(f"{len(samples)} samples, {s['n']} match-ups within ±{args.days} day(s)")
    print(
        f"Pearson r = {s['pearson_r']:.2f}, Spearman rho = {s['spearman_rho']:.2f}, RMSE = {s['rmse']:.1f} mg/m³, "
        f"bias = {s['bias']:+.1f} mg/m³, risk class agreement = {classes:.0%}"
    )

    apply()
    fig, ax = plt.subplots(figsize=(4.8, 4.4))
    top = 60
    ax.plot([0, top], [0, top], color=MUTED, linewidth=0.8, linestyle="--")
    for limit in bow.bloom.THRESHOLDS:
        ax.axvline(limit, color="#e6e6e6", linewidth=0.8, zorder=0)
        ax.axhline(limit, color="#e6e6e6", linewidth=0.8, zorder=0)
    for group, color in COLORS.items():
        sel = [m for m in ok if m.sample.group == group]
        ax.scatter(
            [m.sample.chl for m in sel],
            [m.chl_sat for m in sel],
            s=34,
            color=color,
            edgecolor="white",
            linewidth=1,
            label=f"{group} (n = {len(sel)})",
            zorder=3,
        )
    ax.set_xlim(0, top)
    ax.set_ylim(0, top)
    ax.set_aspect("equal")
    ax.grid(axis="both", visible=False)
    ax.set_xlabel("In-situ chlorophyll-a (mg/m³), state monitoring")
    ax.set_ylabel("Sentinel-2 chlorophyll-a (mg/m³), borealwater")
    ax.legend(loc="upper left", frameon=False)
    ax.text(
        top * 0.97,
        top * 0.04,
        f"r = {s['pearson_r']:.2f}   ρ = {s['spearman_rho']:.2f}\n"
        f"risk class agrees in {classes:.0%}\nno local calibration",
        ha="right",
        va="bottom",
        fontsize=8,
        color=MUTED,
    )
    ax.set_title(f"Satellite chlorophyll follows the lab samples (n = {s['n']})")
    fig.savefig(args.out / "insitu_chlorophyll.png")
    print(f"Figure: {args.out / 'insitu_chlorophyll.png'}")


if __name__ == "__main__":
    main()

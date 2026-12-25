import datetime as dt
import json

import numpy as np
import pytest
from shapely.geometry import box

import borealwater as bow
from borealwater.bloom import pipeline as bp
from borealwater.core.grid import Grid
from borealwater.flood import pipeline as fp
from borealwater.wetland import pipeline as wp


def _flood_state():
    site = bow.flood.FloodSite("t", "Test", (27.0, 58.40, 27.02, 58.41))
    grid = Grid.from_bounds((500000, 6470000, 500800, 6470800), 40)
    mask = np.ones(grid.shape, bool)
    lon, lat = grid.lonlat_centers()
    st = fp._State(site, grid, mask, lon, lat, box(*site.bbox))
    river = np.zeros(grid.shape, bool)
    river[:, 8:11] = True
    for k in range(4):
        st.ref.append({"id": f"ref{k}", "water": river.copy(), "valid": mask.copy()})
    flood = river.copy()
    flood[5:15, 11:16] = True
    iced = np.zeros(grid.shape, bool)
    w1, w2 = dt.date(2025, 2, 10), dt.date(2025, 4, 14)
    st.weeks = {
        w1: [
            {
                "id": "a",
                "date": "2025-02-11",
                "water": flood,
                "valid": mask,
                "coverage": 1.0,
            }
        ],
        w2: [
            {
                "id": "b",
                "date": "2025-04-15",
                "water": iced,
                "valid": mask,
                "coverage": 1.0,
            }
        ],
    }
    return st, [w1, dt.date(2025, 3, 3), w2]


def test_flood_summary(monkeypatch, tmp_path):
    st, weeks = _flood_state()
    monkeypatch.setattr(
        fp, "_floodplain", lambda st, ref, *a: np.ones(st.grid.shape, bool)
    )
    region = bow.flood.FloodRegion([st.site])
    r = fp._summarise(
        [st], region, weeks[0], weeks[-1], 2025, weeks, bow.flood.FloodSettings()
    )
    rows = {row["date"]: row for row in r.timeseries["t"]}
    assert (
        rows["2025-02-10"]["excess_ha"] == 8
        and rows["2025-02-10"]["quality"] == "Low (winter)"
    )
    assert rows["2025-03-03"]["quality"] == "No data"
    assert (
        rows["2025-04-14"]["quality"] == "Ice or wind"
        and rows["2025-04-14"]["open_ref_pct"] == 0
    )
    assert r.peak("t")["acquired"] == "2025-02-11"
    assert r.metadata["scenes_used"] == 5 and r.sites[0]["reference_ha"] == round(
        60 * 0.16
    )
    assert len(r.extent) == 1 and len(r.reference) == 1
    paths = r.to_files(tmp_path)
    assert {p.name for p in paths} == {
        "index.json",
        "extent.json",
        "reference_water.json",
        "frequency.json",
    }
    assert (
        json.loads((tmp_path / "frequency.json").read_text())["metadata"][
            "frequency_of"
        ]
        == "weeks with data"
    )


def test_wetland_summary(tmp_path):
    site = bow.wetland.WetlandSite(
        "w", "Bog", (26.8, 59.27), works="2018-2021", restoration_date="2019-07"
    )
    grid = Grid.from_center(site.center, 400, 20)
    zones = {k: np.zeros(grid.shape, bool) for k in ("site", "buffer", "reference")}
    zones["site"][10:30, 10:30] = True
    zones["buffer"][5:10, 10:30] = True
    zones["reference"][:3, :3] = True
    ids, cells = wp._cells(zones, grid, 200)
    st = wp._State(site, grid, zones, ids, cells)
    for y, site_v, ref_v in (
        (2017, 0.20, 0.20),
        (2018, 0.20, 0.20),
        (2022, 0.30, 0.22),
        (2023, 0.30, 0.22),
    ):
        nd = np.full(grid.shape, ref_v, np.float32)
        nd[zones["site"] | zones["buffer"]] = site_v
        st.years[y] = {
            "ndmi": nd,
            "water": np.zeros(grid.shape, np.float32),
            "scenes": 3,
        }
    r = wp._summarise([st], [2017, 2018, 2022, 2023], (2017, 2018), (2022, 2023))
    a = r.assessments["w"]
    assert a["effect"] == pytest.approx(0.08) and a["status"] == "green"
    assert (
        r.timeseries["w"][0]["scenes"] == 3
        and r.metadata["restoration_works"] == "2018-2021"
    )
    site_cells = [f for f in r.wetness if f["properties"]["zone"] == "site"]
    assert site_cells and any(
        f["properties"]["change"] == pytest.approx(0.08) for f in site_cells
    )
    assert len(r.to_files(tmp_path)) == 5


def test_bloom_summary(tmp_path):
    area = bow.bloom.BloomArea(
        "l",
        "Lake",
        box(27.0, 58.4, 27.1, 58.45),
        1.0,
        site={"id": "s", "name": "Shore", "lonlat": (27.05, 58.42)},
    )
    st = bp._prepare(area, 32635)
    n = len(st.cells)
    weeks = bow.bloom.season_weeks(2025, n=3)
    obs = [
        [(np.full(n, 10.0), 20.0, 80.0), (np.full(n, 30.0), 50.0, 60.0)],
        [],
        [(np.full(n, 60.0), 5.0, 90.0)],
    ]
    result = bow.bloom.BloomResult({}, [w.isoformat() for w in weeks], [], {}, [], [])
    bp._summarise_area(result, st, weeks, obs)
    ts = result.timeseries["l"]
    assert [t["chl_mean"] for t in ts] == [20.0, None, 60.0]
    assert ts[0]["cloud_cover_pct"] == 20 and ts[1]["cloud_cover_pct"] == 100
    risks = [x["risk"] for x in result.sites[0]["properties"]["series"]]
    assert risks == ["moderate", None, "elevated"]
    assert len(result.cells) == n and len(result.to_files(tmp_path)) == 3

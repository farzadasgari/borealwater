import datetime as dt

import numpy as np
import pytest

import borealwater as bow
from borealwater.core.grid import Grid
from borealwater.flood.pipeline import _reference


def test_reference_water_is_majority_of_summer_looks():
    a = {"water": np.array([[1, 1, 0]], bool), "valid": np.array([[1, 1, 1]], bool)}
    b = {"water": np.array([[1, 0, 0]], bool), "valid": np.array([[1, 1, 0]], bool)}
    assert _reference([a, b], (1, 3)).tolist() == [[True, True, False]]
    assert not _reference([], (1, 3)).any()


def test_frequency_cells_counts_share_of_weeks():
    g = Grid.from_bounds((500000, 6500000, 500800, 6500400), 40)
    excess = np.zeros(g.shape, np.int32)
    excess[:, :10] = 2
    seen = np.full(g.shape, 4, np.int32)
    feats = bow.flood.frequency_cells(g, excess, seen, "x")
    assert [f["properties"]["frequency_pct"] for f in feats] == [50]


def test_build_zones_finds_central_bog_and_reference():
    lc = np.zeros((200, 200), np.uint8)
    lc[80:120, 80:120] = 100
    lc[5:20, 5:20] = 90
    z = bow.wetland.build_zones(lc, res=20, site_radius=1000, buffer=200, ref_gap=400)
    assert z["site"][100, 100] and not z["site"][10, 10]
    assert z["reference"][10, 10] and not z["reference"][100, 100]
    assert z["buffer"][78, 100] and not (z["buffer"] & z["site"]).any()
    with pytest.raises(ValueError):
        bow.wetland.build_zones(np.zeros((50, 50), np.uint8), res=20, site_radius=100)


def test_zone_mean_needs_enough_finite_pixels():
    v = np.array([0.2, 0.4, np.nan, np.nan])
    assert bow.wetland.zone_mean(v, np.ones(4, bool)) == pytest.approx(0.3)
    assert (
        bow.wetland.zone_mean(
            np.array([0.2, np.nan, np.nan, np.nan, np.nan]), np.ones(5, bool)
        )
        is None
    )


def test_summer_composites_median_and_water_share():
    r = [
        {
            "date": "2022-07-01",
            "ndmi": np.array([0.1, np.nan]),
            "water": np.array([1, 255], np.uint8),
        },
        {
            "date": "2022-07-11",
            "ndmi": np.array([0.3, 0.2]),
            "water": np.array([0, 1], np.uint8),
        },
        {
            "date": "2023-07-01",
            "ndmi": np.array([0.5, 0.5]),
            "water": np.array([0, 0], np.uint8),
        },
    ]
    c = bow.wetland.summer_composites(r, [2022, 2023, 2024])
    assert set(c) == {2022, 2023} and c[2022]["scenes"] == 2
    assert c[2022]["ndmi"].tolist() == pytest.approx([0.2, 0.2])
    assert c[2022]["water"].tolist() == pytest.approx([0.5, 1.0])


def test_cell_medians_respect_min_valid():
    idx = np.array([0, 0, 0, 0, 1, 1, 1, 1, -1])
    vals = np.arange(9, dtype=float)
    ok = np.array([1, 1, 1, 0, 1, 0, 0, 0, 1], bool)
    totals = np.array([4, 4])
    out = bow.bloom.cell_medians(vals, ok, idx, totals, min_valid=0.4)
    assert out[0] == 1.0 and np.isnan(out[1])


def test_season_weeks_start_on_monday():
    w = bow.bloom.season_weeks(2025)
    assert (
        w[0] == dt.date(2025, 6, 2)
        and len(w) == 14
        and all(d.weekday() == 0 for d in w)
    )


def test_presets():
    assert [s.id for s in bow.flood.ESTONIA_SITES] == ["emajogi", "soomaa", "parnu"]
    region = bow.flood.estonia(["emajogi"])
    assert [s.id for s in region.sites] == ["emajogi"] and region.orbits
    assert [s.id for s in bow.wetland.ESTONIA_SITES] == ["sirtsi", "ohepalu"]
    assert [a.id for a in bow.bloom.estonia()] == ["peipsi", "vortsjarv", "parnu-bay"]


def test_settings_overrides_and_cache_tags():
    f = bow.flood.FloodSettings()
    assert f.threshold_db == -18.0 and f.min_open == 60 and f.ref_months == (7, 8)
    assert dt.replace(f, threshold_db=-19).threshold_db == -19
    w = bow.wetland.WetlandSettings()
    assert w.scene_cache_tag() == ""
    assert bow.wetland.WetlandSettings(min_clear=0.7).scene_cache_tag().startswith("-")
    assert bow.bloom.BloomSettings().n_weeks == 14
    with pytest.raises(TypeError):
        dt.replace(f, not_a_setting=1)


def test_matchup_stats_perfect_and_biased():
    a = np.array([5.0, 10.0, 20.0, 40.0])
    s = bow.bloom.matchup_stats(a, a)
    assert (
        s["n"] == 4
        and s["rmse"] == 0
        and abs(s["pearson_r"] - 1) < 1e-12
        and abs(s["slope"] - 1) < 1e-12
    )
    s = bow.bloom.matchup_stats(a, a + 2)
    assert abs(s["bias"] - 2) < 1e-12 and abs(s["mae"] - 2) < 1e-12
    assert bow.bloom.matchup_stats([1.0, np.nan], [1.0, 2.0]) == {"n": 1}


def test_gfm_scene_time():
    t = bow.flood.gfm.scene_time(
        "S1A_IW_GRDH_1SDV_20250210T042557_20250210T042622_058334_073456_ABCD"
    )
    assert t == dt.datetime(2025, 2, 10, 4, 25, 57)
    with pytest.raises(ValueError):
        bow.flood.gfm.scene_time("no-time-here")

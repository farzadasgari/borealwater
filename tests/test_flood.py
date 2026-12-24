import datetime as dt

import numpy as np
import pytest

from borealwater.flood import (
    detect_water,
    floodplain_mask,
    median3,
    open_share,
    pick_scene,
    relative_orbit,
    to_db,
    week_starts,
)


def test_to_db_and_detect_water():
    s0 = np.full((5, 5), 0.1)
    s0[1:4, 1:4] = 0.005
    assert np.isclose(to_db(np.array([0.01]))[0], -20)
    water, valid = detect_water(s0, smooth=False)
    assert valid.all() and water.sum() == 9
    assert np.isnan(to_db(np.array([0.0]))[0])


def test_median3_removes_single_speckle():
    a = np.zeros((5, 5))
    a[2, 2] = 100
    assert median3(a)[2, 2] == 0


def test_floodplain_mask_height_and_distance():
    dem = np.array([[0.0, 1.0, 2.0, 10.0]])
    seeds = np.array([[True, False, False, False]])
    m = floodplain_mask(dem, seeds, res=40, hand_max=4, dist_max=100)
    assert m.tolist() == [[True, True, True, False]]
    with pytest.raises(ValueError):
        floodplain_mask(dem, np.zeros_like(seeds), res=40)


def test_week_starts_are_mondays():
    weeks = week_starts(dt.date(2025, 2, 12), dt.date(2025, 2, 24))
    assert weeks == [dt.date(2025, 2, 10), dt.date(2025, 2, 17), dt.date(2025, 2, 24)]


def test_open_share_and_pick_scene():
    ref = np.zeros((10, 10), bool)
    ref[:, :6] = True
    valid = np.ones_like(ref)
    water = ref.copy()
    water[:, :2] = False
    assert open_share(water, valid, ref) == 67
    assert open_share(water, valid, np.zeros_like(ref)) is None
    scenes = [
        {"coverage": 0.9, "open_ref": 55},
        {"coverage": 0.95, "open_ref": 80},
        {"coverage": 0.5, "open_ref": 99},
    ]
    assert pick_scene(scenes)["open_ref"] == 80
    assert pick_scene([{"coverage": 0.9, "open_ref": 40}]) is None


def test_relative_orbit():
    name = "S1A_IW_GRDH_1SDV_20250210T044512_20250210T044537_057863_0720C5_ABCD"
    assert relative_orbit(name) == (57863 - 73) % 175 + 1
    assert relative_orbit("not a product") is None

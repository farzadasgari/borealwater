import datetime as dt

import numpy as np

from borealwater.flood import (
    detect_water,
    median3,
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


def test_week_starts_are_mondays():
    weeks = week_starts(dt.date(2025, 2, 12), dt.date(2025, 2, 24))
    assert weeks == [dt.date(2025, 2, 10), dt.date(2025, 2, 17), dt.date(2025, 2, 24)]

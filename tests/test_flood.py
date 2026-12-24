import numpy as np

from borealwater.flood import (
    detect_water,
    median3,
    to_db,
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

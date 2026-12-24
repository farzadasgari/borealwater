import numpy as np

from borealwater.flood import (
    detect_water,
    to_db,
)


def test_to_db_and_detect_water():
    s0 = np.full((5, 5), 0.1)
    s0[1:4, 1:4] = 0.005
    assert np.isclose(to_db(np.array([0.01]))[0], -20)
    water, valid = detect_water(s0, smooth=False)
    assert valid.all() and water.sum() == 9
    assert np.isnan(to_db(np.array([0.0]))[0])

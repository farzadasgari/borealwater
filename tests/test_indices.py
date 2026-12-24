import numpy as np

from borealwater.indices import normalized_difference


def test_normalized_difference_basic_and_guard():
    out = normalized_difference(np.array([0.3, 0.0, np.nan]), np.array([0.1, 0.0, 0.2]))
    assert np.isclose(out[0], 0.5)
    assert np.isnan(out[1]) and np.isnan(out[2])

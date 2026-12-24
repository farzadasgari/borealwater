import numpy as np

from borealwater.indices import normalized_difference
from borealwater.wetland import ndmi


def test_normalized_difference_basic_and_guard():
    out = normalized_difference(np.array([0.3, 0.0, np.nan]), np.array([0.1, 0.0, 0.2]))
    assert np.isclose(out[0], 0.5)
    assert np.isnan(out[1]) and np.isnan(out[2])


def test_ndmi_needs_some_signal():
    assert np.isnan(ndmi(np.array([0.01]), np.array([0.005])))[0]
    assert np.isclose(ndmi(np.array([0.4]), np.array([0.2]))[0], 1 / 3)

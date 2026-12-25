import numpy as np

from borealwater.flood.pipeline import _reference


def test_reference_water_is_majority_of_summer_looks():
    a = {"water": np.array([[1, 1, 0]], bool), "valid": np.array([[1, 1, 1]], bool)}
    b = {"water": np.array([[1, 0, 0]], bool), "valid": np.array([[1, 1, 0]], bool)}
    assert _reference([a, b], (1, 3)).tolist() == [[True, True, False]]
    assert not _reference([], (1, 3)).any()

import numpy as np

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

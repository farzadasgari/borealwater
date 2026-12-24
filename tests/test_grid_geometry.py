from borealwater.core.grid import Grid


def test_from_bounds_snaps_outwards():
    g = Grid.from_bounds((101, 199, 379, 421), 40)
    assert g.bounds == (80, 160, 400, 440) and g.shape == (7, 8)

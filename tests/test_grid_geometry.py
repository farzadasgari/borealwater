import pytest
from shapely.geometry import Point

from borealwater.core.grid import Grid


def test_from_bounds_snaps_outwards():
    g = Grid.from_bounds((101, 199, 379, 421), 40)
    assert g.bounds == (80, 160, 400, 440) and g.shape == (7, 8)


def test_from_center_is_square_and_centred():
    g = Grid.from_center((26.8, 59.27), 9000, 20)
    assert g.shape == (900, 900)
    lon, lat = g.to_lonlat(
        Point((g.bounds[0] + g.bounds[2]) / 2, (g.bounds[1] + g.bounds[3]) / 2)
    ).coords[0]
    assert lon == pytest.approx(26.8) and lat == pytest.approx(59.27)

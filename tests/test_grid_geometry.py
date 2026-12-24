import numpy as np
import pytest
from shapely.geometry import Point, box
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


def test_grid_key_is_stable_and_specific():
    a = Grid.from_lonlat_bbox((26.66, 58.33, 27.24, 58.45), 40)
    assert a.key == Grid.from_lonlat_bbox((26.66, 58.33, 27.24, 58.45), 40).key
    assert a.key != Grid.from_lonlat_bbox((26.66, 58.33, 27.24, 58.45), 20).key


def test_lonlat_centres_and_rasterize():
    g = Grid.from_bounds((500000, 6500000, 500400, 6500400), 40)
    lon, lat = g.lonlat_centers()
    assert lon.shape == g.shape and np.all(np.diff(lat[:, 0]) < 0)
    m = g.rasterize([box(500000, 6500000, 500200, 6500400)])
    assert m.sum() == 50 and m[:, :5].all()
    assert not g.rasterize([]).any()

import numpy as np
from shapely.geometry import Point

from borealwater import __version__
from borealwater.core.grid import Grid, reproject_geometry
from borealwater.core.masks import clear_mask, cloud_mask, water_mask


def test_grid_snaps_to_pixels():
    g = Grid.from_lonlat_bbox((26.66, 58.33, 27.24, 58.45), res=40)
    rows, cols = g.shape
    assert rows > 0 and cols > 0
    assert all(v % 40 == 0 for v in g.bounds)
    assert g.transform.a == 40 and g.pixel_area_ha() == 0.16


def test_reproject_roundtrip():
    p = reproject_geometry(
        reproject_geometry(Point(26.7, 58.4), 4326, 32635), 32635, 4326
    )
    assert abs(p.x - 26.7) < 1e-9 and abs(p.y - 58.4) < 1e-9


def test_scl_masks():
    scl = np.array([0, 3, 4, 6, 9])
    assert clear_mask(scl).tolist() == [False, False, True, True, False]
    assert cloud_mask(scl).tolist() == [False, True, False, False, True]
    assert water_mask(scl).tolist() == [False, False, False, True, False]

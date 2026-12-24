from borealwater import __version__
from borealwater.core.grid import Grid


def test_grid_snaps_to_pixels():
    g = Grid.from_lonlat_bbox((26.66, 58.33, 27.24, 58.45), res=40)
    rows, cols = g.shape
    assert rows > 0 and cols > 0
    assert all(v % 40 == 0 for v in g.bounds)
    assert g.transform.a == 40 and g.pixel_area_ha() == 0.16

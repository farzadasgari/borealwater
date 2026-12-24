import numpy as np
import pytest
from shapely.geometry import Point, box

import borealwater as bow
from borealwater.core.geometry import as_multipolygon, feature, mask_to_geometry
from borealwater.core.grid import Grid
from borealwater.core.sentinel2 import mgrs_tile, utm_zone
from borealwater.core.sources import _tiles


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


def test_mask_to_geometry_drops_small_patches():
    g = Grid.from_bounds((0, 0, 400, 400), 40)
    m = np.zeros(g.shape, bool)
    m[:5, :5] = True
    m[9, 9] = True
    geom = mask_to_geometry(m, g.transform, min_ha=1.0)
    assert geom.area == pytest.approx(40_000)
    assert mask_to_geometry(np.zeros(g.shape, bool), g.transform) is None
    mp = as_multipolygon([geom, None])
    assert mp.geom_type == "MultiPolygon" and len(mp.geoms) == 1
    f = feature(box(0.1234567, 0, 1, 1), {"a": 1})
    assert f["geometry"]["coordinates"][0][0][0] in (0.12346, 1.0)


def test_tile_naming():
    g = Grid.from_lonlat_bbox((26.66, 58.33, 27.24, 58.45), 40)
    assert _tiles(g, 1) == [(58, 26), (58, 27)]
    assert _tiles(g, 10, anchor_top=True) == [(60, 20)]
    assert mgrs_tile(26.95, 58.39).startswith("35V")
    assert utm_zone(32635) == 35
    with pytest.raises(ValueError):
        utm_zone(3301)


def test_bundled_layers_and_lazy_modules():
    assert bow.data.land().contains(Point(24.75, 59.43))
    assert bow.data.lake("Võrtsjärv").contains(Point(26.0, 58.28))
    assert len(bow.data.rivers()) >= 3
    with pytest.raises(KeyError):
        bow.data.lake("Loch Ness")
    assert (
        callable(bow.flood.run)
        and callable(bow.wetland.run)
        and callable(bow.bloom.run)
    )
    with pytest.raises(AttributeError):
        bow.nothing

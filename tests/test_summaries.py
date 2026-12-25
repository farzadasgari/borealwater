import datetime as dt

import numpy as np
from shapely.geometry import box

import borealwater as bow
from borealwater.core.grid import Grid
from borealwater.flood import pipeline as fp


def _flood_state():
    site = bow.flood.FloodSite("t", "Test", (27.0, 58.40, 27.02, 58.41))
    grid = Grid.from_bounds((500000, 6470000, 500800, 6470800), 40)
    mask = np.ones(grid.shape, bool)
    lon, lat = grid.lonlat_centers()
    st = fp._State(site, grid, mask, lon, lat, box(*site.bbox))
    river = np.zeros(grid.shape, bool)
    river[:, 8:11] = True
    for k in range(4):
        st.ref.append({"id": f"ref{k}", "water": river.copy(), "valid": mask.copy()})
    flood = river.copy()
    flood[5:15, 11:16] = True
    iced = np.zeros(grid.shape, bool)
    w1, w2 = dt.date(2025, 2, 10), dt.date(2025, 4, 14)
    st.weeks = {
        w1: [
            {
                "id": "a",
                "date": "2025-02-11",
                "water": flood,
                "valid": mask,
                "coverage": 1.0,
            }
        ],
        w2: [
            {
                "id": "b",
                "date": "2025-04-15",
                "water": iced,
                "valid": mask,
                "coverage": 1.0,
            }
        ],
    }
    return st, [w1, dt.date(2025, 3, 3), w2]

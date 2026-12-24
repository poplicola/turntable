"""Regression checks for water projection and exposed trail edges."""

import numpy as np

from turntable.render import _PATH, _WATER, _water, _wavelets, indexed_render


def test_water_tracks_the_same_world_points_around_the_turn():
    x, z, _ = _wavelets()
    select = (abs(x) < 8) & (abs(z) < 8)
    for c, s in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        sea = _water("meadow", c, s, None)
        u = np.rint(128 + 12 * (x[select] * c - z[select] * s)).astype(int)
        v = np.rint(114 + 8 * (x[select] * s + z[select] * c)).astype(int)
        assert np.all(sea[v, u] != _WATER)


def test_isolated_raised_trail_never_spills_down_the_seawall():
    grid = ["~" * 15] * 15
    grid[7] = "~~~=========~~~"
    heights = ["0" * 15] * 15
    heights[7] = "000222222222000"
    world = {"camera": "perspective", "theme": "meadow", "map": grid, "heights": heights, "views": 64}
    for angle in (0, 32):
        pixels, xy = indexed_render(world, angle)
        x, y = map(int, xy[112])
        assert pixels[y, x] == _PATH
        assert np.all(pixels[y + 4 : y + 13, x - 20 : x + 20] != _PATH)

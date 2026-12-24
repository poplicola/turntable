"""Rendered terrain checks at cartridge resolution."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from turntable.create import example
from turntable.pack import pack_view
from turntable.render import _PATH, _TREE, _WATER, _colors, _horizon, render


def test_foothills_move_twice_as_fast_as_the_sky():
    def scene(shift):
        pixels = np.full((224, 256), _WATER, np.uint8)
        _horizon(pixels, shift, 0)
        return pixels

    start, moved = scene(0), scene(16)
    assert np.array_equal(start, scene(512))
    # Crop out the overlapping foreground. The moon, stars and peaks move together.
    assert np.array_equal(np.roll(start[:36], 8, axis=1), moved[:36])
    hills = start[:48] == _TREE
    assert hills.any()
    assert np.array_equal(np.roll(hills, 16, axis=1), moved[:48] == _TREE)


def test_path_survives_the_step_and_every_zoom_frame():
    world = {
        "theme": "meadow",
        "map": ["~" * 15] * 5 + ["~~~~~..=..~~~~~"] * 5 + ["~" * 15] * 5,
        "heights": ["0" * 15] * 5 + ["000001111100000"] * 2 + ["0" * 15] * 8,
        "views": 64,
    }
    path = _colors(world)[_PATH] & 248
    for camera in ("orthographic", "perspective"):
        world["camera"] = camera
        for grade in range(1 if camera == "orthographic" else 9):
            _, (frame, xy), stats = pack_view(world, 0, lens=grade / 4)
            assert stats["tiles"] <= 240
            x, start = map(int, xy[6 * 15 + 7])
            stop = int(xy[7 * 15 + 7, 1])
            # A 1-level step used to paint over the lower trail. At intermediate
            # zooms the tile palette could also erase a whole row of the path.
            section = np.asarray(frame)[start : stop + 1, x - 2 : x + 3]
            assert np.all(np.any(np.all(section == path, axis=2), axis=1)), (camera, grade)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional")
def test_daylight_terrain_matches_the_browser_before_packing():
    worlds = [
        example("lighthouse"),
        example("north"),
        dict(example("cinder"), camera="perspective", colors={"grass": "#9973ae"}),
    ]
    shots = [(0, 0), (3, 1.25), (7, 2), (15, 0)]
    js = """
    require('./turntable/terrain.js');
    const [worlds,shots] = JSON.parse(process.argv[1]);
    for (const world of worlds)
      for (const [angle,lens] of shots) {
        const {rgb,xy,actors} = TTTerrain.render(world,angle,lens);
        for (const data of [rgb,xy,actors]) process.stdout.write(data);
      }
    """
    browser = subprocess.check_output(
        ["node", "-e", js, json.dumps([worlds, shots])],
        cwd=Path(__file__).resolve().parents[1],
        timeout=30,
    )
    expected = bytearray()
    for world in worlds:
        for angle, lens in shots:
            actors = bytearray(225)
            frame, xy = render(world, angle, actors, lens)
            expected.extend(frame.tobytes())
            expected.extend(xy.tobytes())
            expected.extend(actors)
    assert browser == expected


@pytest.mark.parametrize("lift", [0, 2, 4])
def test_dawn_paints_the_sun_and_wraps_with_the_camera(lift):
    from turntable.render import _LIGHT

    def sky(shift, dawn):
        pixels = np.full((224, 256), _WATER, np.uint8)
        _horizon(pixels, shift, lift, dawn)
        return pixels

    sunrise = sky(0, True)
    assert np.array_equal(sunrise, sky(512, True))
    assert np.all(sunrise[32 - lift, 105:114] == _LIGHT)
    assert sky(0, False)[32 - lift, 109] != _LIGHT
    assert sky(16, True)[32 - lift, 117] == _LIGHT

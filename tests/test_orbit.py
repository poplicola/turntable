"""Check the orbit theme against both the offline and native tile packers."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from turntable.create import example
from turntable.pack import pack_view
from turntable.render import _DEEP, _SUN, _WATER, _starfield, render


def test_parallax_closes_at_wrap():
    def sky(shift):
        pixels = np.full((224, 256), _WATER, np.uint8)
        _starfield(pixels, shift)
        return pixels

    start = sky(0)
    assert np.array_equal(sky(512), start)
    assert not np.array_equal(sky(256), start)
    # When the planet moves 8 px, the distant stars move 2 px.
    other = sky(8)
    ring = start == _SUN
    assert ring.any() and np.array_equal(np.roll(ring, 8, axis=1), other == _SUN)
    # A few distant stars can disappear behind brighter foreground stars.
    far = start[100:] == _DEEP
    moved = other[100:] == _DEEP
    assert (np.roll(far, 2, axis=1) & moved).sum() > 0.9 * far.sum()


@pytest.mark.parametrize("camera", ["orthographic", "perspective"])
def test_orbit_does_not_move_anchors(camera):
    world = dict(example("moonfall"), camera=camera)
    orbit = dict(world, theme="orbit", colors={})
    _, a = render(world, 5)
    _, b = render(orbit, 5)
    assert np.array_equal(a, b)
    _, _, stats = pack_view(orbit, 5)
    assert 0 < stats["tiles"] <= 240
    assert stats["error"] < 7


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional")
@pytest.mark.parametrize("camera", ["orthographic", "perspective"])
def test_orbit_editor_parity(camera):
    world = dict(example("moonfall"), theme="orbit", colors={}, camera=camera)
    # This example contains crystals, antennae, a habitat and raised terrain.
    angles = (0, 5, 16, 32, 63)
    js = """
    require('./turntable/terrain.js');
    require('./turntable/pack.js');
    const [world,angles] = JSON.parse(process.argv[1]);
    const pal = TTTerrain.palettes(world);
    for (const i of angles) {
      const {rgb,xy,actors} = TTTerrain.render(world,i);
      process.stdout.write(TTPack.pack(rgb,xy,pal,i,actors).data);
    }
    """
    browser = subprocess.check_output(
        ["node", "-e", js, json.dumps([world, angles])],
        cwd=Path(__file__).resolve().parents[1],
        timeout=30,
    )
    assert browser == b"".join(pack_view(world, a)[0] for a in angles)

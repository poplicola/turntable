"""Exercise the same perspective camera at walking, survey and flight altitude."""

import json
import shutil
import subprocess
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest

from turntable.create import example
from turntable.pack import pack_view
from turntable.render import render


def island():
    grid = ["~" * 15, *(["~" + "." * 13 + "~"] * 13), "~" * 15]
    grid[7] = "~@=====*=====>~"
    return {
        "theme": "meadow",
        "map": grid,
        "views": 64,
        "camera": "perspective",
        "heights": ["0" * 15] * 15,
    }


def test_sky_frames_all_playable_cells_at_every_bearing():
    world = island()
    # Opposite corners at the two elevation extremes stress top and bottom clipping.
    world["heights"][1] = "030000000000000"
    world["heights"][13] = "000000000000030"
    open_sea = dict(world, map=["~" * 15] * 15)
    for angle in range(world["views"]):
        frame, xy = render(world, angle, lens=2)
        water, _ = render(open_sea, angle, lens=2)
        # Isolate the island, including the seawall and its one-pixel foam.
        y, x = np.where(np.any(np.asarray(frame) != np.asarray(water), axis=-1))
        assert x.min() >= 48 and x.max() < 48 + 160
        assert y.min() >= 32 and y.max() < 32 + 128
        active = xy.reshape(15, 15, 2)[1:-1, 1:-1].astype(int) - [48, 32]
        assert active[:, :, 0].min() >= 8
        assert active[:, :, 0].max() <= 152
        # Leave room for a 16px hero raised above the terrain, and keep
        # near feet clear of the bottom two rows of instructions.
        assert active[:, :, 1].min() >= 24
        assert active[:, :, 1].max() < 128


def test_approach_changes_depth_and_sprite_scale():
    world = island()
    widths, ratios, tiers = [], [], []
    for grade in range(9):
        actors = bytearray(225)
        _, xy = render(world, 0, actors, grade / 4)
        x = xy[:, 0].reshape(15, 15).astype(int)
        widths.append(x[7, 13] - x[7, 1])
        ratios.append((x[13, 13] - x[13, 1]) / (x[1, 13] - x[1, 1]))
        tiers.append(actors[12 * 15 + 7] % 42)
    assert widths[0] == 144
    assert all(a > b for a, b in pairwise(widths))
    # A flat shrink would keep the ratio of near to distant ground unchanged.
    assert ratios[0] > ratios[4] > ratios[8] > 1
    assert (tiers[0], tiers[4], tiers[8]) == (0, 14, 28)


def test_legacy_projection_ignores_lens():
    world = dict(island(), camera="orthographic")
    first, xy = render(world, 8)
    other, moved = render(world, 8, lens=2)
    assert np.array_equal(first, other)
    assert np.array_equal(xy, moved)


@pytest.mark.parametrize("lens", [-0.25, 2.25, float("nan")])
def test_lens_outside_the_camera_path(lens):
    with pytest.raises(ValueError, match="Lens"):
        render(island(), 0, lens=lens)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional")
@pytest.mark.parametrize("name", ["moonfall", "last-orbit"])
def test_browser_lenses_export_exact_cartridge_banks(name):
    world = dict(example(name), camera="perspective", views=64)
    shots = [(i, lens) for lens in (1, 2) for i in (0, 5, 9, 16, 63)]
    shots.extend((16, g / 4) for g in (1, 2, 3, 5, 6, 7))
    js = """
    require('./turntable/terrain.js');
    require('./turntable/pack.js');
    const [world,shots] = JSON.parse(process.argv[1]);
    const pal = TTTerrain.palettes(world);
    for (const [angle,lens] of shots) {
      const {rgb,xy,actors} = TTTerrain.render(world,angle,lens);
      const page = Number.isInteger(lens) ? angle : 4*lens;
      process.stdout.write(TTPack.pack(rgb,xy,pal,page,actors).data);
    }
    """
    banks = subprocess.check_output(
        ["node", "-e", js, json.dumps([world, shots])],
        cwd=Path(__file__).resolve().parents[1],
        timeout=30,
    )
    assert banks == b"".join(pack_view(world, angle, lens)[0] for angle, lens in shots)

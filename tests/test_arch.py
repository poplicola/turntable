"""Inspect the packed arch, both actor planes, and browser parity."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from turntable.pack import pack_view
from turntable.render import indexed_render


def arches():
    grid = [list("~" * 15) for _ in range(15)]
    heights = [list("0" * 15) for _ in range(15)]
    crossings = []
    for x, z, axis in [(7, 7, "x"), (3, 4, "z"), (11, 11, "x")]:
        crossings.append({"x": x, "z": z, "axis": axis})
        grid[z][x] = "="
        for d in (-1, 1):
            grid[z + d][x] = grid[z][x + d] = "="
            heights[z + d][x] = "2" if axis == "z" else "0"
            heights[z][x + d] = "2" if axis == "x" else "0"
    return {
        "map": ["".join(row) for row in grid],
        "heights": ["".join(row) for row in heights],
        "theme": "meadow",
        "camera": "perspective",
        "views": 64,
        "crossings": crossings,
    }


def test_lcd_portal_below_continuous_deck():
    world = arches()
    for angle in (0, 32):
        data, (image, xy), _ = pack_view(world, angle)
        x, floor = map(int, xy[112])
        deck = data[6146]
        assert (x, deck, floor) == (128, 82, 94)
        path = image.getpixel((x, floor + 4))
        assert all(image.getpixel((x + dx, deck)) == path for dx in range(-6, 7))
        # The tunnel is darker than the trail. The rim catches light on both sides.
        shadow = image.getpixel((x, floor - 2))
        assert sum(shadow) < sum(path)
        for side in (-1, 1):
            rim = image.getpixel((x + 6 * side, floor - 2))
            assert sum(rim) > sum(path)


def test_three_decks_share_projection_with_height_two_trails():
    world = arches()
    plain = dict(world, crossings=[])
    raised = [list(row) for row in world["heights"]]
    for entry in world["crossings"]:
        raised[entry["z"]][entry["x"]] = "2"
    upper = dict(plain, heights=["".join(row) for row in raised])
    for angle in (0, 7, 16, 32, 47, 63):
        for lens in (0, 1, 2):
            actors = bytearray(225)
            _, xy = indexed_render(world, angle, actors, lens)
            _, bottom = indexed_render(plain, angle, lens=lens)
            _, top = indexed_render(upper, angle, lens=lens)
            assert xy.tobytes() == bottom.tobytes()
            for index, entry in enumerate(world["crossings"]):
                cell = 15 * entry["z"] + entry["x"]
                assert actors[index] == top[cell, 1] < xy[cell, 1]
                assert actors[index + 3] in (0, 14, 28)
                assert actors[cell] == actors[index + 3] + 84


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional")
def test_browser_arch_banks():
    world = arches()
    shots = [(angle, lens) for angle in (0, 5, 16, 29, 53) for lens in (0, 1, 2)]
    js = """
    require('./turntable/terrain.js');
    require('./turntable/pack.js');
    const [world,shots]=JSON.parse(process.argv[1]);
    const pal=TTTerrain.palettes(world);
    for(const [angle,lens] of shots){
      const {rgb,xy,actors}=TTTerrain.render(world,angle,lens);
      process.stdout.write(TTPack.pack(rgb,xy,pal,angle,actors).data);
    }
    """
    banks = subprocess.check_output(
        ["node", "-e", js, json.dumps([world, shots])],
        cwd=Path(__file__).resolve().parents[1],
        timeout=30,
    )
    assert banks == b"".join(pack_view(world, angle, lens)[0] for angle, lens in shots)

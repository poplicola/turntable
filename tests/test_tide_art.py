"""Check sandbar visibility, whitecaps and cartridge/browser equivalence."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from turntable.pack import pack_view
from turntable.render import _LIGHT, _PATH, _SURF, indexed_render


def shoal():
    grid = ["~" * 15 for _ in range(15)]
    grid[6:9] = ["~~...~~~~~...~~", "~~@========*>~~", "~~...~~~~~...~~"]
    heights = ["0" * 15 for _ in range(15)]
    heights[6] = "001100000001100"
    return {
        "map": grid,
        "heights": heights,
        "theme": "meadow",
        "camera": "perspective",
        "terrain": "rolling",
        "views": 32,
        "tides": [{"x": x, "z": 7, "bearing": 1} for x in range(5, 10)],
    }


@pytest.mark.parametrize("terrain", ["rolling", "terraced"])
@pytest.mark.parametrize("bearing", range(4))
def test_only_low_tide_connects_banks(terrain, bearing):
    world = dict(shoal(), terrain=terrain)
    for point in world["tides"]:
        point["bearing"] = bearing
    for lens in (0, 1, 2):
        exposed = 8 * bearing
        frame, xy = indexed_render(world, exposed, lens=lens)
        x, z = xy[110:115].astype(int).T
        bar = frame[z.min() : z.max() + 1, x.min() : x.max() + 1]
        assert np.all(bar == _PATH)
        for angle in ((exposed + 1) % 32, (exposed - 1) % 32, (exposed + 16) % 32):
            wet, feet = indexed_render(world, angle, lens=lens)
            u, v = feet[112].astype(int)
            near = wet[v - 6 : v + 7, u - 6 : u + 7]
            assert not np.any(near == _PATH)
            assert np.any(np.isin(near, (_SURF, _LIGHT)))


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional")
@pytest.mark.parametrize("projection", ["rolling", "terraced", "orthographic"])
def test_browser_shoal_banks(projection):
    world = shoal()
    if projection == "orthographic":
        world["camera"] = "orthographic"
        del world["terrain"]
    else:
        world["terrain"] = projection
    lenses = [0] if projection == "orthographic" else [0, 1, 2]
    shots = [(angle, lens) for angle in (0, 6, 7, 8, 9, 19, 31) for lens in lenses]
    if projection != "orthographic":
        shots.extend((8, lens / 4) for lens in (1, 2, 3, 5, 6, 7))
    script = """
    require('./turntable/terrain.js');
    require('./turntable/pack.js');
    const [world,shots]=JSON.parse(process.argv[1]);
    const pal=TTTerrain.palettes(world);
    for (const [angle,lens] of shots) {
      const {rgb,xy,actors}=TTTerrain.render(world,angle,lens);
      const bank = Number.isInteger(lens) ? angle : lens * 4;
      process.stdout.write(TTPack.pack(rgb,xy,pal,bank,actors).data);
    }
    """
    banks = subprocess.check_output(
        ["node", "-e", script, json.dumps([world, shots])],
        cwd=Path(__file__).resolve().parents[1],
        timeout=30,
    )
    assert banks == b"".join(pack_view(world, angle, lens)[0] for angle, lens in shots)

"""The waterfront scrolls with the turntable and leaves map anchors in place."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from turntable.create import example
from turntable.pack import pack_view
from turntable.render import _SUN, _harbor, indexed_render


def city():
    return dict(example("moonfall"), camera="perspective", scenery="city", colors={})


def test_waterfront_wrap_and_anchors():
    world = city()
    ordinary = {k: v for k, v in world.items() if k != "scenery"}
    for angle in (0, 7, 16, 32, 63):
        frame, xy = indexed_render(world, angle)
        reference, old = indexed_render(ordinary, angle)
        assert np.array_equal(xy, old)
        assert not np.array_equal(frame, reference)
        shift = angle * 512 // world["views"]
        sky = np.roll(_harbor(), shift, axis=1)[:30, :256]
        assert np.array_equal(frame[:30], sky)
    assert _SUN in _harbor()
    first, _ = indexed_render(world, 0)
    last, _ = indexed_render(world, world["views"])
    assert np.array_equal(first, last)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional")
def test_city_packed_views_match_the_offline_editor():
    world = city()
    poses = [(0, 0), (1, 0), (12, 1), (16, 0.75), (32, 1.25), (63, 2)]
    js = """
    require('./turntable/terrain.js');
    require('./turntable/pack.js');
    const [world,poses] = JSON.parse(process.argv[1]);
    const pal = TTTerrain.palettes(world);
    for (const [angle,lens] of poses) {
      const {rgb,xy,actors} = TTTerrain.render(world,angle,lens);
      const page = Number.isInteger(lens) ? angle : lens*4;
      process.stdout.write(TTPack.pack(rgb,xy,pal,page,actors).data);
    }
    """
    browser = subprocess.check_output(
        ["node", "-e", js, json.dumps([world, poses])],
        cwd=Path(__file__).resolve().parents[1],
        timeout=30,
    )
    assert browser == b"".join(pack_view(world, *pose)[0] for pose in poses)


def test_scenery_schema_and_validation():
    import jsonschema

    from turntable.world import WorldError, validate

    schema = json.loads((Path(__file__).resolve().parents[1] / "docs/world.schema.json").read_text())
    world = city()
    jsonschema.validate(world, schema)
    assert validate(world)["scenery"] == "city"
    for fields in (
        {"scenery": None},
        {"scenery": "unknown"},
        {"terrain": "rolling"},
        {"camera": "orthographic"},
    ):
        invalid = dict(world, **fields)
        with pytest.raises(WorldError, match="scenery"):
            validate(invalid)
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(invalid, schema)


def test_city_keeps_rider_visible_and_colors_never_select_it():
    world = city()
    ordinary = dict(world, colors={"tree": "#201F50"})
    del ordinary["scenery"]
    regular, _ = indexed_render(ordinary, 7)
    ordinary["colors"] = {}
    assert np.array_equal(regular, indexed_render(ordinary, 7)[0])
    for angle in (0, 7, 16, 32, 63):
        actors = bytearray(225)
        indexed_render(world, angle, actors)
        assert max(actors) < 84

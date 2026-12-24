"""Rolling terrain is optional. Only the projected landscape and anchors change."""

import json
import shutil
import subprocess
from pathlib import Path

import jsonschema
import numpy as np
import pytest

from turntable.create import example
from turntable.pack import pack_view
from turntable.render import _PATH, _colors
from turntable.world import WorldError, route, validate

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "docs/world.schema.json").read_text())


def test_roll_settings_do_not_change_walkability_or_older_worlds():
    world = example("lighthouse")
    world.pop("terrain", None)  # older maps omit this field
    terraced = validate(dict(world, terrain="terraced"))
    rolling = validate(dict(world, terrain="rolling"))
    jsonschema.validate(rolling, SCHEMA)
    assert route(world) == route(rolling)
    for angle in (0, 7, 24):
        first = pack_view(world, angle)[0]
        assert pack_view(terraced, angle)[0] == first
        assert pack_view(rolling, angle)[0] != first


@pytest.mark.parametrize(
    "override",
    [{"camera": "orthographic"}, {"theme": "orbit"}, {"terrain": "curved"}, {"terrain": None}],
)
def test_invalid_landform(override):
    world = {**example("willow"), "camera": "perspective", "terrain": "rolling", **override}
    with pytest.raises(WorldError, match="terrain"):
        validate(world)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(world, SCHEMA)


def test_path_and_actor_anchors_share_the_same_slope():
    # The boundary between a plateau and lowland rounds over. The uphill
    # anchor sits lower and the downhill anchor higher than on terraces.
    world = {
        "camera": "perspective",
        "theme": "meadow",
        "map": ["~" * 15] * 5 + ["~~~~~..=..~~~~~"] * 5 + ["~" * 15] * 5,
        "heights": ["0" * 15] * 5 + ["000001111100000"] * 2 + ["0" * 15] * 8,
    }
    path = _colors(world)[_PATH] & 248
    rolling = dict(world, terrain="rolling")
    for grade in range(9):
        _, (frame, xy), stats = pack_view(rolling, 0, lens=grade / 4)
        assert stats["tiles"] <= 240
        x, start = map(int, xy[6 * 15 + 7])
        stop = int(xy[7 * 15 + 7, 1])
        section = np.asarray(frame)[start : stop + 1, x - 2 : x + 3]
        assert np.all(np.any(np.all(section == path, axis=2), axis=1)), grade
        if grade == 0:
            _, (_, steps), _ = pack_view(world, 0)
            assert stop < steps[7 * 15 + 7, 1]
            assert start >= steps[6 * 15 + 7, 1]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is optional")
def test_rolling_pages_match_browser_including_landmarks_and_clipping():
    js = """
    require('./turntable/terrain.js');
    require('./turntable/pack.js');
    const [worlds,shots] = JSON.parse(process.argv[1]);
    for (const w of worlds) for(const [angle,lens] of shots) {
      const {rgb,xy,actors}=TTTerrain.render(w,angle,lens);
      const page=Number.isInteger(lens)?angle:4*lens;
      process.stdout.write(TTPack.pack(rgb,xy,TTTerrain.palettes(w),page,actors).data);
    }
    """
    w = example("lighthouse")
    w.pop("terrain", None)
    rolling = dict(w, terrain="rolling")
    worlds = [w, rolling, dict(rolling, theme="frost"), dict(rolling, theme="ember"), w]
    shots = [(0, 0), (7, 1), (16, 1.25), (51, 2)]
    browser = subprocess.check_output(
        ["node", "-e", js, json.dumps([worlds, shots])], cwd=ROOT, timeout=30
    )
    assert browser == b"".join(pack_view(w, a, l)[0] for w in worlds for a, l in shots)

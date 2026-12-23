"""Exercise the public bridge format without depending on a game checkout."""

import pytest

from turntable.create import example
from turntable.render import render
from turntable.world import WorldError, encoded_heights, validate


def test_bridge_visibility():
    world = example("moonfall")
    cell = "".join(world["map"]).index("+")
    lock = {"x": cell % 15, "z": cell // 15, "bearing": 1}
    gated = validate({**world, "bridges": [lock]})
    assert encoded_heights(gated)[cell] == 5
    for angle in [0, 16, 32, 48]:
        same = render(world, angle)[0].tobytes() == render(gated, angle)[0].tobytes()
        assert same == (angle == 16)
    for bad in [[lock, lock], [{**lock, "bearing": 4}], [{**lock, "z": 0}], False]:
        with pytest.raises(WorldError):
            validate({**world, "bridges": bad})

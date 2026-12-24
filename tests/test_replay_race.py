"""Optional timed replay is separate from the untimed campaign."""

import pytest

from turntable.journey import journey
from turntable.playtest import Controller
from turntable.world import WorldError

STAGE = {
    "title": "SHORT WAY",
    "map": ["~" * 15] * 7 + ["~~~~~~@*>~~~~~~"] + ["~" * 15] * 7,
    "auto_walk": False,
    "story": {"ending": [["FOUND", "THE WAY"]]},
}


@pytest.mark.parametrize("limits", [None, [], [2, 0], [True, 2], [300, 1], [1, 1, 1], "15", [1, 3.5]])
def test_bad_race(tmp_path, limits):
    maps = [STAGE, STAGE]
    if limits is None:
        maps[1] = {**STAGE, "seconds": 1}
        limits = [1, 2]
    with pytest.raises(WorldError, match="Race needs"):
        journey(maps, tmp_path / "bad", race=limits)


def test_switch_modes(tmp_path):
    dest = tmp_path / "trial"
    journey([STAGE, STAGE], dest, race=[1, 3])
    c = Controller(dest / "game.gbc")
    try:

        def tap(key, delay=96):
            c.act(4, key)
            c.act(delay)

        def state():
            return c.m[0xC51B], c.m[0xC51E], c.m[0xC500], c.m[0xC515]

        def win():
            tap("start", 12)
            tap("right", 18)
            tap("right", 34)
            assert c.m[0xC500] == 2

        c.act(220)
        assert state() == (0, 0, 0, 0)
        tap("select")
        assert state() == (0, 1, 0, 1)
        tap("start", 100)
        assert state() == (0, 1, 5, 0)
        tap("start")
        assert state() == (0, 1, 0, 1)
        tap("left")
        assert state() == (1, 1, 0, 3)
        tap("select")
        assert state() == (1, 0, 0, 0)
        win()
        tap("select")
        assert state() == (0, 1, 0, 1)
        win()
        tap("start")
        assert state() == (1, 1, 0, 3)
        win()
        tap("start")
        assert state() == (0, 0, 0, 0)
    finally:
        c.stop()

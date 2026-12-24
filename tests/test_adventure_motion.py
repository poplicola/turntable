"""Check the displayed CGB background page, including during the dawn palette fade."""

from itertools import pairwise

from turntable import adventure, cinema
from turntable.playtest import Controller


def test_adventure_motion(tmp_path):
    room = {
        "title": "SKY WATCH",
        "item": "key",
        "map": ["~" * 15] * 7 + ["~~@.....*.>~~~~"] + ["~" * 15] * 7,
        "camera": "perspective",
        "views": 32,
        "cinema": {
            "light": "dawn",
            "orbit": True,
            "shots": [{"x": 7, "z": 7, "lens": 2, "frames": 98}],
        },
    }
    folder = tmp_path / "cart"
    adventure.build({"worlds": [room, room], "quests": [{}, {}]}, folder)
    player = Controller(folder / "game.gbc")

    def flips(count, buttons="", hold=0):
        changes = []
        page = player.m[0xFF40] & 8
        for frame in range(count):
            player.act(1, buttons if frame < hold else "")
            current = player.m[0xFF40] & 8
            if current != page:
                changes.append(frame)
                page = current
        return [b - a for a, b in pairwise(changes)]

    try:
        player.act(185)
        player.act(2, "start")
        assert player.m[0xC500] == 4
        assert flips(98) == [3] * 31
        player.act(cinema.RETURN + 10)
        assert player.m[0xC500] == 1
        cell = player.m[0xC501]
        for direction in ("right", "left"):
            assert flips(80, f"b {direction}", hold=57) == [2] * 31
            assert player.m[0xC502] == 0
        for direction in ("up", "down"):
            assert flips(25, f"b {direction}", hold=5) == [2] * 3
        assert player.m[0xC50F] == 0
        assert player.m[0xC501] == cell
    finally:
        player.stop()

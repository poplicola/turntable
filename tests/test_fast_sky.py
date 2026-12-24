"""Check one-frame sky turns and the untouched ordinary turn path."""

from itertools import pairwise

import pytest

from turntable import adventure
from turntable.cartridge import BANK
from turntable.playtest import Controller
from turntable.sky import pack_sky


def test_density_fallback():
    # Give every bearing 240 mutually distinct visible tiles.
    views = [None] * 96
    ids = bytearray([128]) * 896
    for k in range(240):
        ids[32 * (4 + k // 20) + 6 + k % 20] = k ^ 128
    for i in range(64, 96):
        views[i] = b"".join(bytes([k, i]) * 8 for k in range(240)) + ids
    rom = bytearray(128 * BANK)
    assert not pack_sky(rom, 0, views, 61)
    assert not any(rom)


@pytest.mark.parametrize("fast", [False, True])
def test_sky_rotation(tmp_path, fast):
    room = {
        "title": "SKY WATCH",
        "item": "key",
        "map": ["~" * 15] * 7 + ["~~@.....*.>~~~~"] + ["~" * 15] * 7,
        "camera": "perspective",
        "views": 32,
        "cinema": {"zoom": True},
    }
    folder = tmp_path / "cart"
    report = adventure.build({"worlds": [room, room], "quests": [{"fastSky": fast}, {}]}, folder)
    assert report["sky_turns"] == {"accelerated": [1] if fast else [], "fallback": []}
    player = Controller(folder / "game.gbc")
    try:
        player.act(200)
        player.act(4, "start")
        player.act(16)
        for grade in (4, 8, 4, 8):
            player.act(4, "b up" if grade > player.m[0xC50F] else "b down")
            player.act(20)
            assert player.m[0xC50F] == grade
            for direction in ("right", "left"):
                changes = []
                page = player.m[0xFF40] & 8
                for frame in range(80):
                    player.act(1, f"b {direction}" if frame < 50 else "")
                    current = player.m[0xFF40] & 8
                    if current != page:
                        changes.append(frame)
                        page = current
                assert len(changes) >= 24
                interval = 1 if fast and grade == 8 else 2
                assert all(b - a == interval for a, b in pairwise(changes))
        assert player.m[0xC502] == 0
    finally:
        player.stop()

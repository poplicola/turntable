"""Regression tests for the cartridge actor tiles and per-view depth lookup."""

from turntable.build import build
from turntable.pack import pack_view
from turntable.playtest import Controller, verify_build
from turntable.world import validate


def fixture(camera):
    rows = ["~" * 15 for _ in range(15)]
    rows[3] = "~~~~~~*@.>~~~~~"
    rows[4] = "~~~~~~~^~~~~~~~"
    return validate({"title": "ACTORS", "map": rows, "views": 16, "camera": camera})


def test_orthographic_actor_bank():
    data, _, _ = pack_view(fixture("orthographic"), 0)
    assert data[6146:6371] == bytes(225)


def test_depth_in_cartridge(tmp_path):
    folder = tmp_path / "depth"
    build(fixture("perspective"), folder)
    _, _, banks = verify_build(folder)
    hero = 3 * 15 + 7
    bases = [bank[6146 + hero] for bank in banks]
    # Distant behind a pine, profile view, then fully visible in front.
    assert bases[0] == 2 * 14 + 2 * 42
    assert bases[4] == 14
    assert bases[8] == 0
    r = Controller(folder / "game.gbc")
    try:
        r.act(180)
        r.act(5, "start")
        r.act(26)
        m = r.m
        assert m[0xC501] == hero
        # Standing, stride, pickup and exit tiles have separate 8x16 pairs.
        # Deep and shallow shadows keep alternating pixels below the cut.
        for tile in range(0, 42, 2):
            addr = 0x8000 + 16 * tile
            raw = bytes(m[addr : addr + 32])
            assert any(raw)
            for offset, crop in ((42, 4), (84, 6)):
                start = addr + offset * 16
                cut = 2 * ((12 if tile % 14 == 8 else 16) - crop)
                stipple = bytes(raw[i] & (0x55 if i & 2 else 0xAA) for i in range(cut, 32))
                assert bytes(m[start : start + 32]) == raw[:cut] + stipple
        seen = set()
        for _ in range(64):
            angle = m[0xC502]
            seen.add(angle)
            assert m[0xFE02] == bases[angle]
            assert m[0xFE06] == bases[angle] + 2
            if len(seen) == 16:
                break
            r.act(1, "b right")
        assert len(seen) == 16
    finally:
        r.stop()

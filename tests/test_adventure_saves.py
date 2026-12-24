"""Cold-boot real SRAM after controller chords and interrupted checkpoint writes."""

import re
from io import BytesIO

import pytest
from pyboy import PyBoy

from turntable.adventure import build
from turntable.lcd import font, hud
from turntable.questtest import CHAPTER, COVER, PANEL, SCENE, Player
from turntable.trio import reflow
from turntable.world import validate

ROOM = {
    "title": "SAVE TEST",
    "map": ["~" * 15] * 7 + ["~~@....*..>~~~~"] + ["~" * 15] * 7,
    "item": "key",
}
KEEPER = {"keeper": [3, 7]}


def boot(rom, data, chapter):
    player = Player.__new__(Player)
    player.keys = set()
    player.log, player.frames = [], 0
    player.events, player.photos, player.points = [], [], {}
    player.gift, player.reach = "reach", 2
    player.gb = PyBoy(BytesIO(rom), window="null", ram_file=BytesIO(data))
    player.gb.set_emulation_speed(0)
    player.m = player.gb.memory
    player.act(185)
    assert (player.m[SCENE], player.m[CHAPTER]) == (COVER, chapter)
    return player


def close(player):
    out = BytesIO()
    player.gb.stop(ram_file=out)
    assert len(out.getvalue()) == 8192
    return out.getvalue()


@pytest.fixture(scope="module", params=["compact", "standard", "trio", "dual"])
def cart(request, tmp_path_factory):
    folder = tmp_path_factory.mktemp("save") / "cart"
    n = 2 if request.param == "compact" else 3
    doc = {"worlds": [ROOM] * n, "quests": [KEEPER] + [{}] * (n - 1)}
    if request.param == "dual":
        doc["quests"][0] = {**KEEPER, "fastSky": True}
    build(doc, folder)
    rom = (folder / "game.gbc").read_bytes()
    if request.param in ("trio", "dual"):
        rom = reflow(rom)[0]
        assert (b"TTDENSE2" in rom) == (request.param == "dual")
    p = boot(rom, bytes(8192), 0)
    p.gift = "heart"
    p.area(0, validate(ROOM), KEEPER)
    p.act(36)
    p.tap("start")
    p.act(70)
    data = close(p)
    assert data[:9] == data[16:25] and data[1] == 1 and data[7] == 2
    return rom, data, n


def test_erase_chords(cart):
    rom, save, _ = cart
    for keys in ("select start a", "select start a b"):
        p = boot(rom, save, 1)
        p.act(60, keys)
        assert p.m[PANEL] == 0 and close(p) == save
    for keys in ("b", "b start a", "start", "a", "start a"):
        p = boot(rom, save, 1)
        p.tap("select")
        assert hud(p.gb, font())[0] == "ERASE CHECKPOINT"
        p.tap(keys)
        p.act(60)
        assert p.m[PANEL] == (5 if keys in ("start", "a") else 0)
        data = close(p)
        if keys == "start a":
            assert data[0] == data[16] == 0
            close(boot(rom, data, 0))
        else:
            assert data == save


def test_interrupted_save(cart):
    rom, save, n = cart
    # Locate the compiler's marker store in the quest bank, regardless of link address.
    bank = rom.index(b"TTQUEST2") // 0x4000
    code = rom[bank * 0x4000 : (bank + 1) * 0x4000]
    (marker,) = re.finditer(rb"\x36\xad|\x3e\xad\x02", code)
    for bad in (None, 0, 16):
        data = bytearray(save)
        if bad is not None:
            data[bad + 2] ^= 1
        p = boot(rom, data, 1)
        p.area(1, validate(ROOM), {})
        cuts = []

        def capture(player, cuts=cuts):
            cuts.append(bytes(player.m[0xA000:0xC000]))

        p.gb.hook_register(bank, 0x4000 + marker.start(), capture, p)
        p.act(36)
        p.tap("start")
        p.act(70)
        after = close(p)
        assert len(cuts) == 2
        new = 2 % n
        assert after[:9] == after[16:25] and after[1] == new
        assert after[7] == (2 if new else 0)
        for image, chapter in zip([*cuts, after], [1, new, new], strict=True):
            close(boot(rom, image, chapter))


def test_local_player(cart, tmp_path, monkeypatch):
    """Play the CLI loop, substituting only a headless window and controller inputs."""
    from pathlib import Path

    import pyboy

    from turntable.__main__ import parser, run
    from turntable.checkpoints import session

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    rom, save, n = cart
    path = tmp_path / "game.gbc"
    path.write_bytes(rom)
    neighbors = [tmp_path / ("game" + ext) for ext in (".sav", ".gbc.ram", ".gbc.state", ".gbc.rtc")]
    for file in neighbors:
        file.write_bytes(b"outside")
    with session(rom) as checkpoint:
        with pytest.raises(RuntimeError, match="lock"), session(rom):
            pass
        slots = checkpoint.paths
    for ch, data, quest in [(0, bytes(8192), KEEPER), (1, save, {})]:
        player = boot(rom, data, ch)
        player.gift = "heart"
        player.area(ch, validate(ROOM), quest)
        player.act(36)
        player.tap("start")
        player.act(70)
        close(player)
        if not ch:
            first = player.log
        else:
            second = player.log

    class Window:
        def __init__(self, stream, *, window, scale, ram_file):
            assert isinstance(stream, BytesIO)
            self.game = PyBoy(stream, window="null", ram_file=ram_file)
            self.memory = self.game.memory
            self.held = set()
            self.buttons = iter(script)

        def set_emulation_speed(self, speed):
            self.game.set_emulation_speed(0)

        def tick(self):
            keys = next(self.buttons, None)
            if keys is None:
                assert self.memory[CHAPTER] == expected
                return False
            for k in self.held - keys:
                self.game.button_release(k)
            for k in keys - self.held:
                self.game.button_press(k)
            self.held = keys
            return self.game.tick()

        def stop(self, save):
            assert not save
            self.game.stop(False)

    monkeypatch.setattr(pyboy, "PyBoy", Window)

    def play(log, chapter, resume=True):
        nonlocal script, expected
        expected = chapter
        script = [set(r["buttons"].split()) for r in log for _ in range(r["frames"])]
        run(parser().parse_args(["play", str(path)] + (["--resume"] if resume else [])))

    script = expected = None
    title = [{"buttons": "", "frames": 185}]
    play(first, 1, resume=False)
    assert not any(p.exists() for p in slots)
    play(first, 1)
    with session(rom) as checkpoint:
        assert checkpoint.ram() == save
    play(title, 0, resume=False)
    play(title, 1)
    play(second, 2 % n)
    with session(rom) as checkpoint:
        assert checkpoint.version == 2 and checkpoint.record[7] == (2 if n == 3 else 0)
    slots[0].write_bytes(slots[0].read_bytes()[:-1])
    play(title, 1)
    erase = title + [
        {"buttons": "select", "frames": 4},
        {"buttons": "", "frames": 14},
        {"buttons": "start a", "frames": 4},
        {"buttons": "", "frames": 60},
    ]
    play(erase, 0)
    play(title, 0)
    with session(rom) as checkpoint:
        assert checkpoint.ram() == bytes(8192)
    assert all(f.read_bytes() == b"outside" for f in neighbors)
    assert path.read_bytes() == rom


def test_local_recovery(cart, tmp_path, monkeypatch):
    import os
    from pathlib import Path

    from turntable.checkpoints import session

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    rom, data, _ = cart
    p = boot(rom, data, 1)
    try:
        with session(rom) as slot:
            slot.update(p.gb)
            p.tap("select")
            p.tap("start a")
            p.act(60)

            def interrupt(*args):
                raise OSError("interrupted write")

            with monkeypatch.context() as patch:
                patch.setattr(os, "replace", interrupt)
                with pytest.raises(OSError, match="interrupted"):
                    slot.update(p.gb)
        with session(rom) as slot:
            assert slot.version == 1 and slot.ram() == data
            assert len(list(slot.paths[0].parent.iterdir())) == 2
            previous = slot.paths[1].read_bytes()

        # A different ROM with the same in-game save ID must start fresh.
        other = bytearray(rom)
        other[-2:] = bytes([1, 1])
        other[0x14E:0x150] = bytes(2)
        other[0x14E:0x150] = (sum(other) & 65535).to_bytes(2, "big")
        with session(other) as changed:
            assert changed.version == 0 and changed.ram() == bytes(8192)
            changed.paths[1].write_bytes(previous)
        with pytest.raises(ValueError, match="No intact"), session(other):
            pass
        with pytest.raises(ValueError, match="Adventure"), session(bytes(8192)):
            pass
        with session(rom) as slot:
            assert slot.ram() == data
            slot.update(p.gb)
            assert slot.ram() == bytes(8192)
    finally:
        close(p)

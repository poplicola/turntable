"""Listen to the cartridge mix across the title and ordinary gameplay."""

from io import BytesIO

import numpy as np
from pyboy import PyBoy

from turntable.build import build
from turntable.create import example


def test_music_keeps_playing(tmp_path):
    melodies = []
    for name in ("willow", "last-orbit"):
        folder = tmp_path / name
        build(example(name), folder)
        player = PyBoy(
            str(folder / "game.gbc"), window="null", ram_file=BytesIO(), sound_emulated=True
        )
        try:
            player.set_emulation_speed(0)
            player.tick(180, False, False)
            phrase = []
            for frame in range(1080):
                if frame == 120:
                    player.button("start")
                player.tick(1, False, True)
                if frame % 12 == 0:
                    # The bass should remain audible even on melody rests.
                    assert np.ptp(player.sound.ndarray) > 0
                if frame < 120:
                    phrase.append(player.sound.ndarray.copy())
            assert player.memory[0xC500] == 1
            melodies.append(np.concatenate(phrase))
        finally:
            player.stop(False)
    assert not np.array_equal(*melodies)

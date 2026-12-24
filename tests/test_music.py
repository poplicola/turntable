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


def test_lighthouse_preset_and_custom_lead():
    from turntable import music
    from turntable.world import validate

    w = example("lighthouse")
    preset = music.song_bytes(validate({**w, "music": "lighthouse"}))
    assert len(preset) == 105 and preset[:9] == b"TTSCORE1\x0e"
    assert preset[9:12] == bytes([8, 8, 6])
    assert preset[73:] != music.song_bytes({**w, "music": "coast"})[73:]
    phrase = ["D5", "D5", "B4", "-", "-", "G4", "A4", "-"]
    custom = music.song_bytes(validate({**w, "music": {"backing": "lighthouse", "notes": phrase}}))
    assert custom[8] == preset[8] and custom[73:] == preset[73:]
    assert custom[9:73] == bytes(music.NOTES.index(n) for n in phrase) * 8

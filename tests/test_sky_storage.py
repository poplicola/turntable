"""The 41st generated campaign needs both partial banks to fit."""

from pathlib import Path

from turntable.adventure import build
from turntable.cartridge import BANK, NOTICE
from turntable.create import generate
from turntable.trio import reflow


def test_sky_storage(tmp_path: Path):
    worlds = []
    for i, (theme, layout) in enumerate(
        [("meadow", "crater"), ("orbit", "crater"), ("ember", "causeways")]
    ):
        w = generate(943 + i, theme=theme, layout=layout)
        w.update(
            camera="perspective", item="key", auto_walk=False, cinema={"zoom": True, "flight": 0}
        )
        worlds.append(w)
    full = tmp_path / "source"
    build({"worlds": worlds, "quests": [{"fastSky": True}] * 3}, full)
    original = (full / "game.gbc").read_bytes()
    image, stats = reflow(original)
    assert len(image) == 128 * BANK
    assert stats["trimmed_patterns"] > 0
    assert stats["tail_banks"] == 2
    assert image[127 * BANK : 127 * BANK + len(NOTICE)] == NOTICE
    for area in range(3):
        source = (151 + area * 20) * BANK + 15264
        dest = 123 * BANK + 1024 * area
        assert image[dest : dest + 897] == original[source : source + 897]

    directory = image.index(b"TTDENSE2") + 8
    starts = {123: 3072, 127: 1280}
    used = set()
    for p in range(360):
        record = image[directory + 6 * p : directory + 6 * p + 6]
        tb = record[0] & 127
        mb = record[4]
        tile = (record[2] << 8 | (record[1] & 240)) - 0x4000
        field = (record[5] << 8 | (record[1] & 15) << 4) - 0x4000
        assert starts.get(tb, 0) <= tile
        assert starts.get(mb, 0) <= field
        used.update((tb, mb))
        assert tile + 16 * (240 if record[0] & 128 else record[3]) <= BANK
    assert set(starts) <= used

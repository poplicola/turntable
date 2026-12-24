"""Compare the original and repacked cartridge at every settled angle."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quest_matrix import replay

from turntable.cartridge import BANK
from turntable.playtest import Controller
from turntable.trio import trim


def validate(full, compact):
    before = (full / "game.gbc").read_bytes()
    after = (compact / "game.gbc").read_bytes()
    dual = b"TTDENSE2" in after
    directory = after.index(b"TTDENSE2" if dual else b"TTDENSE1") + 8
    sets = {}
    for p in range(360):
        top = trim(p % 120)
        b = directory + (6 if dual else 7) * p
        fast = bool(after[b] & 128)
        if dual:
            tb = ((after[b] & 127) - 1) * BANK + after[b + 2] * 256 + (after[b + 1] & 240)
            m = (after[b + 4] - 1) * BANK + after[b + 5] * 256 + (after[b + 1] & 15) * 16
        else:
            tb = after[b] * BANK + int.from_bytes(after[b + 1 : b + 3], "little") - 0x4000
            m = after[b + 4] * BANK + int.from_bytes(after[b + 5 : b + 7], "little") - 0x4000
        t = (1 + p // 4) * BANK + p % 4 * 3840
        q = (151 + p // 6) * BANK + p % 6 * 2544
        length = 32 * (28 - 3 * top)
        # The runtime uses the transfer count to schedule its DMA bursts.
        # A shared suffix may change the source address but never the count.
        left = 3 * top // 2
        visible = {before[q + 32 * top + n] for n in range(length) if left <= n % 32 < 32 - left}
        if fast:
            assert 64 <= p % 120 < 96
            assert after[b + 3] == before[(1 + p // 4) * BANK + 15360 + p % 4]
            hot = after[b + 3] * 16
            assert after[tb : tb + hot] == before[t : t + hot]
            # At any angle reached by partial uploads, each non-hot tile
            # must already be present after any prime of the same parity.
            key = (p // 120, p % 2)
            windows, pinned = sets.setdefault(key, ([], set()))
            windows.append((tb, after[b + 3]))
            for y in range(16):
                start = m + (y + (4 if p % 120 == 64 else 0)) * 32 + 6
                pinned.update(i ^ 128 for i in after[start : start + 20] if (i ^ 128) >= after[b + 3])
            count = 240
        else:
            count = after[b + 3]
            assert count == max(33, len(visible))
        assert tb % 16 == m % 16 == 0
        assert tb % BANK + 16 * count <= BANK
        assert m % BANK + length * 2 + 739 <= BANK
        assert before[q + 1792 : q + 2531] == after[m + length * 2 : m + length * 2 + 739]
        for n in range(length):
            x = n % 32
            if x < 3 * top // 2 or x >= 32 - 3 * top // 2:
                continue
            i = before[q + 32 * top + n] ^ 128
            j = after[m + n] ^ 128
            assert j < count
            assert before[q + 896 + 32 * top + n] == after[m + length + n]
            assert before[t + 16 * i : t + 16 * i + 16] == after[tb + 16 * j : tb + 16 * j + 16]
    for windows, pinned in sets.values():
        assert len(windows) == 16
        for i in pinned:
            assert all(i >= n for _, n in windows)
            assert len({after[tb + i * 16 : tb + i * 16 + 16] for tb, _ in windows}) == 1
    a = Controller(full / "game.gbc")
    b = Controller(compact / "game.gbc")
    try:

        def play(count, key=""):
            for r in (a, b):
                r.act(count, key)
            assert a.m[0xC500:0xC503] == b.m[0xC500:0xC503]

        def compare(i):
            f = np.array(a.snap())
            g = np.array(b.snap())
            diff = np.any(f != g, axis=2)
            if diff.sum():
                print(i, diff.sum(), a.m[0xC51C], b.m[0xC51C])
            return int(diff.sum())

        play(185)
        assert compare("title") == 0
        play(6, "start")
        play(330)
        err = compare("spawn")
        for lens in range(3):
            if lens:
                play(4, "b up")
                play(46)
            for pulse in range(4):
                play(3, "b right")
                play(56)
                err += compare((lens, pulse))
        assert not err, err
    finally:
        a.stop()
        b.stop()


if __name__ == "__main__":
    full, compact, probe = map(Path, sys.argv[1:])
    validate(full, compact)
    print("replay", replay(compact, probe))

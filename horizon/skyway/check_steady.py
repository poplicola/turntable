"""Small, offline tests for the steady exporter and the signed CGB tile map."""

import itertools
import random

import numpy as np
from inspect_pages import indices, view
from steady import RECORD, select_pages, sequence


def test_flip():
    page = bytearray(4096)
    page[2816:3392] = bytes([128]) * 576
    for tile in [0, 127, 128, 175]:
        for y in range(8):
            page[16 * tile + 2 * y] = 128 >> y
            page[16 * tile + 2 * y + 1] = 128 >> ((y + 3) & 7)
        for bank, flips in itertools.product(range(2), range(4)):
            page[2816 + 32 + 1] = tile ^ 128
            page[3392 + 32 + 1] = 32 * flips + 8 * bank + 5
            out = indices(page)
            assert out[0, 0] == 1 and out[0, 3] == 2
            for row in range(8):
                y = 7 - row if flips & 2 else row
                for col in range(8):
                    x = 7 - col if flips & 1 else col
                    assert out[8 + row, 8 + col] == 20 + (x == y) + 2 * (x == ((y + 3) & 7))
    colors = bytearray(64)
    colors[2:4] = bytes([31, 0])
    assert view(page, colors)[0, 0].tolist() == [248, 0, 0]
    for addr, value in ((2816, 176 ^ 128), (3392, 0x10), (3392, 0x80)):
        p = page.copy()
        p[addr] = value
        with np.testing.assert_raises(ValueError):
            indices(p)


def test_paths():
    rng = random.Random(40)
    for n in range(1, 10):
        for _ in range(9):
            a = np.array([rng.randrange(30) for _ in range(n * 4)]).reshape(2, n, 2)
            tx = np.array([rng.randrange(13) for _ in range(4 * (n - 1))], dtype=int).reshape(
                n - 1, 2, 2
            )
            selected = sequence(*a, tx)

            def allowed(seq, a=a):
                return all(np.all(a[:, i, j] <= a[:, i, 0]) for i, j in enumerate(seq))

            def cost(seq, a=a, tx=tx):
                return sum(int(a[0, i, j]) for i, j in enumerate(seq)) + sum(
                    int(tx[i, u, v]) for i, (u, v) in enumerate(itertools.pairwise(seq))
                )

            assert allowed(selected)
            assert cost(selected) == min(
                cost(s) for s in itertools.product(range(2), repeat=n) if allowed(s)
            )


def test_empty_sky():
    n = 120
    raw = bytearray(64 + n * RECORD)
    for i in range(n):
        for a in (0, 3968):
            p = 64 + i * RECORD + 23040 + a
            raw[p + 2816 : p + 3392] = bytes([128]) * 576
            raw[p + 3392 : p + 3968] = bytes([8 * (i & 1)]) * 576
    pages, stats = select_pages(raw, n)
    assert pages.shape == (n, 4096) and not pages[:, 3968:].any()
    assert stats["replaced"] == 0 and stats["steady"] == stats["classic"]
    with np.testing.assert_raises(ValueError):
        select_pages(raw[:-1], n)
    raw[64 + 23040 + 3392] = 8
    with np.testing.assert_raises(ValueError):
        select_pages(raw, n)


if __name__ == "__main__":
    test_flip()
    test_paths()
    test_empty_sky()
    print("Tile orientations, VRAM banks, exact path costs, ties and invalid pages passed")

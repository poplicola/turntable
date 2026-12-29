"""Sunspire ghost payload. One direction sample per view, two bytes per five samples or run."""

import itertools
from random import Random

D = [(x, y) for x in (0, -1, 1) for y in (0, -1, 1)]


def direction(v):
    return (-1 if v & 32 else 1 if v & 16 else 0, -1 if v & 64 else 1 if v & 128 else 0)


def reconstruct(values):
    sx = sy = x = y = 0

    def steer(n, d):
        return max(-3, min(3, n + d)) if d else 0

    for dx, dy in values:
        sx, sy = steer(sx, dx), steer(sy, dy)
        x = max(-59, min(59, x + sx))
        y = max(-43, min(36, y + sy))
        yield (x, y)


def encode(seq):
    out = bytearray()
    index = 0
    while index < len(seq):
        cur = seq[index]
        length = 1
        while length < 260 and index + length < len(seq) and seq[index + length] == cur:
            length += 1
        if length >= 6:
            out.extend([243 + D.index(cur), length - 5])
            index += length
        else:
            v = seq[index : index + 5] + [(0, 0)] * 5
            for axis in (0, 1):
                code = 0
                for pair in v[:5]:
                    code = code * 3 + pair[axis] + 1
                out.append(code)
            index += 5
    return bytes(out)


def decode(blob, n):
    assert len(blob) % 2 == 0
    pads = []
    for a, b in zip(blob[::2], blob[1::2]):
        if a >= 243:
            assert a < 252 and b
            pads += [D[a - 243]] * (b + 5)
        else:
            assert b < 243
            for _ in range(5):
                pads.append((a // 81 - 1, b // 81 - 1))
                a = (a % 81) * 3
                b = (b % 81) * 3
    assert n <= len(pads) < n + 5
    return pads[:n]


def check(v):
    b = encode(v)
    assert len(b) <= 2 * ((len(v) + 4) // 5)
    assert decode(b, len(v)) == v


if __name__ == "__main__":
    for value in itertools.product(D, repeat=5):
        check(list(value))
    for n in [1, 4, 5, 6, 7, 10, 11, 255, 256, 260, 261, 262, 265, 266, 521, 1079, 1080]:
        for item in D:
            check([item] * n)
            for x in range(5):
                check([D[(i + 3) % 9] for i in range(x)] + [item] * n + [(-1, 1)] * 7)
    for item in D:
        for length in range(6, 261):
            b = encode([item] * length)
            assert len(b) == 2 and decode(b, length) == [item] * length
    r = Random(8300)
    for i in range(150):
        seq = [r.choice(D) for _ in range(1080)]
        check(seq)
    print(
        "Passed 59,049 five-direction blocks and 2,295 run codes. All 1,080-view samples <= 432 bytes."
    )

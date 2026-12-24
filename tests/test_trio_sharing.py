"""Two views may share ROM tile data without changing their DMA timing."""

from turntable.trio import share


def page(numbers):
    tiles = b"".join(n.to_bytes(16, "little") for n in numbers)
    ids = bytes(128 ^ (i % len(numbers)) for i in range(896))
    attrs = bytes((i % 4) << 5 | i % 7 for i in range(896))
    return tiles, ids + attrs + bytes(739)


def test_dma_overlap():
    original = [page(range(240)), page(range(329, 89, -1)), page(range(330, 365))]
    pages = original.copy()
    chunks = list(share(pages))
    assert len(chunks) == 2
    assert sum(len(data) for _, data in chunks) == 365 * 16
    for records, data in chunks:
        for p, start, count in records:
            before, field = original[p]
            after = data[start * 16 : (start + count) * 16]
            assert len(before) == len(after)
            new = pages[p][1]
            assert field[896:] == new[896:]
            for old, current in zip(field[:896], new[:896]):
                i, j = (old ^ 128) * 16, (current ^ 128) * 16
                assert before[i : i + 16] == after[j : j + 16]


def test_short_dma_padding():
    prior = [page([0] * 33), page(range(40))]
    pages = prior.copy()
    assert len(list(share(pages))) == 2
    assert pages == prior

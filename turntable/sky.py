"""Lossless fixed-camera packing for the 32 far views of an Adventure area."""

from collections import Counter

from .cartridge import BANK


def pack_sky(rom, area, views, map_base):
    """Reorder tiles and map IDs, leaving all full views valid for film shots.

    Give each VRAM page its own permanent suffix of frequent tiles. Fill the
    beginning with visible tiles that aren't already resident. The runtime
    reads the length of this prefix from the spare 1 KiB of each tile bank.
    Leave the entire area at normal speed if even one angle exceeds budget.
    """
    changes = []
    for parity in range(2):
        pages = []
        counts = Counter()
        for i in range(64 + parity, 96, 2):
            data = views[i]
            patterns = [data[k : k + 16] for k in range(0, 3840, 16)]
            cells = [patterns[x ^ 128] for x in data[3840:4736]]
            visible = {cells[32 * y + x] for y in range(4, 20) for x in range(6, 26)}
            pages.append((i, cells, set(cells), visible))
            counts.update(visible)

        # Greedily admit patterns by number of angles saved. Skip candidates
        # that would displace a required offscreen tile in any full view.
        pinned = set()
        for tile in sorted(counts, key=lambda t: (-counts[t], t)):
            if counts[tile] < 2:
                break
            if all(len(whole | pinned | {tile}) <= 240 for _, _, whole, _ in pages):
                pinned.add(tile)
        suffix = sorted(pinned)
        for i, cells, whole, visible in pages:
            hot = sorted(visible - pinned)
            if len(hot) > 120:
                return False
            cold = sorted(whole - pinned - visible)
            # Leave a one-block DMA even on a completely static page.
            count = max(1, len(hot))
            slots = hot + cold + [None] * (240 - len(whole | pinned)) + suffix
            ids = {t: k ^ 128 for k, t in enumerate(slots) if t is not None}
            patterns = b"".join(t or bytes(16) for t in slots)
            changes.append((area * 120 + i, count, patterns, bytes(ids[t] for t in cells)))

    for page, count, patterns, ids in changes:
        bank = (1 + page // 4) * BANK
        a = bank + 3840 * (page % 4)
        b = (map_base + page // 6) * BANK + 2544 * (page % 6)
        rom[bank + 15360 + page % 4] = count
        rom[a : a + 3840] = patterns
        rom[b : b + 896] = ids
    return True

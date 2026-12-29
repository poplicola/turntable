"""Compare the two Sunspire scenery encoders using the shipped camera path."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
skyway = here.parent / "skyway"
sys.path.insert(0, str(skyway))
from path import camera


def stock_decode(page):
    q = page[:, :2816].reshape(-1, 176, 8, 2, 1)
    code = (q >> np.arange(7, -1, -1, dtype="u1")) & 1
    shades = code[:, :, :, 0] + 2 * code[:, :, :, 1]
    tiles = page[:, 2816:3392].reshape(-1, 18, 32)[:, :, :20] ^ 128
    assert np.all(tiles < 176)
    attrs = page[:, 3392:].reshape(-1, 18, 32)[:, :, :20]
    assert np.all(attrs < 16)
    block = shades[np.arange(len(tiles))[:, None, None], tiles] + 4 * (attrs[..., None, None] & 7)
    return block.transpose(0, 1, 3, 2, 4).reshape(-1, 144, 160)


def unpack(page):
    attrs = page[:, 3392:].reshape(-1, 18, 32)[:, :, :20]
    assert not np.any(attrs & 0x90)
    stripped = page.copy()
    stripped[:, 3392:] &= 15
    cells = stock_decode(stripped).reshape(-1, 18, 8, 20, 8)
    cells = np.where((attrs & 32)[:, :, None, :, None], cells[..., ::-1], cells)
    cells = np.where((attrs & 64)[:, :, None, :, None], cells[:, :, ::-1], cells)
    return cells.reshape(-1, 144, 160)


def independently_verify(page, decoded):
    # A second decoder operates on rows of packed 16-bit words. It doesn't reuse NumPy slicing for the flips.
    from random import Random

    r = Random(29340)
    flags = set()
    for i in range(1080):
        for _ in range(10):
            x = r.randrange(160)
            y = r.randrange(144)
            m = y // 8 * 32 + x // 8
            idx = int(page[i, 2816 + m]) ^ 128
            a = int(page[i, 3392 + m])
            flags.add((a >> 5) & 3)
            bit = x % 8 if a & 32 else 7 - x % 8
            at = idx * 16 + 2 * (7 - y % 8 if a & 64 else y % 8)
            shade = sum(((int(page[i, at + b]) >> bit) & 1) << b for b in range(2))
            assert decoded[i, y, x] == shade + 4 * (a & 7)
    return sorted(flags)


def calc(src, colors, raw):
    d = colors[None, :, :] - colors[:, None, :]
    table = ((d * d) @ [2, 3, 1]).astype("int32")
    keys = np.array([np.flatnonzero(row == 0)[0] for row in table], dtype="u1")
    result = {
        "err": 0,
        "edge": 0,
        "tower": 0,
        "action": 0,
        "still": 0,
        "flash": 0,
        "hardflash": 0,
        "wrong": 0,
        "edgepix": 0,
        "lightpix": 0,
    }
    each = []
    for n in range(0, len(src), 30):
        start = max(0, n - 1)
        actual = unpack(raw[start : n + 30])
        truth = src[start : n + 30]
        unchanged = keys[truth[1:]] == keys[truth[:-1]]
        result["still"] += int(unchanged.sum())
        movement = table[actual[1:], actual[:-1]]
        result["flash"] += int(((movement != 0) & unchanged).sum())
        result["hardflash"] += int(((movement >= 100) & unchanged).sum())
        art = truth[n - start :]
        visible = actual[n - start :]
        err = table[art, visible]
        ocean = (art >= 8) & (art < 12)
        ground = (art >= 12) & (art < 24)
        beacon = (art >= 20) & (art < 24)
        boundary = np.zeros_like(ground)
        for a, b in [(np.s_[:, :, :-1], np.s_[:, :, 1:]), (np.s_[:, :-1, :], np.s_[:, 1:, :])]:
            touch = (ground[a] & ocean[b]) | (ocean[a] & ground[b])
            boundary[a] |= touch
            boundary[b] |= touch
        result["err"] += int(err.sum())
        result["wrong"] += int((err > 0).sum())
        result["edge"] += int(err[boundary].sum())
        result["edgepix"] += int(boundary.sum())
        result["tower"] += int(err[beacon].sum())
        result["lightpix"] += int(beacon.sum())
        result["action"] += int(err[:, 32:120, 32:128].sum())
        each.extend(err.sum(axis=(1, 2)).tolist())
    result["p95"] = int(np.percentile(each, 95))
    result["max"] = max(each)
    return result, each


def selection(eligible, before, after, transition):
    # Dynamic programming. Forbid regressions on listed metrics and penalize changes
    # to color where the uncompressed target didn't change. Both endpoints are legal.
    best = np.zeros((len(eligible), 2), dtype=np.int64)
    parent = np.zeros_like(best)
    best[0] = [before[0], after[0] if eligible[0] else 10**14]
    for i in range(1, len(eligible)):
        for mode in range(2):
            options = best[i - 1] + transition[i - 1, :, mode]
            parent[i, mode] = np.argmin(options)
            best[i, mode] = (after[i] if mode else before[i]) + np.min(options)
            if mode and not eligible[i]:
                best[i, 1] = 10**14
    use = np.zeros(len(eligible), dtype="i1")
    use[-1] = np.argmin(best[-1])
    for i in range(len(eligible) - 1, 0, -1):
        use[i - 1] = parent[i, use[i]]
    return use


def compare(raw):
    colors = (raw[:64].view("<u2")[:, None] >> [0, 5, 10]) & 31
    frames = raw[64:].reshape(1080, 23040 + 2 * 3968)
    art = frames[:, :23040].reshape(-1, 144, 160)
    original = frames[:, 23040 : 23040 + 3968]
    new = frames[:, 23040 + 3968 :]
    base = calc(art, colors, original)[0]
    pix = [unpack(f) for f in (original, new)]
    assert independently_verify(new, pix[1]) == [0, 1, 2, 3]
    for pages in (original, new):
        flags = pages[:, 3392:].reshape(-1, 18, 32)[:, :, :20]
        assert np.all((flags & 8) == ((np.arange(1080) & 1) << 3)[:, None, None])
    cc = colors[None, :, :] - colors[:, None, :]
    table = ((cc * cc) @ [2, 3, 1]).astype("int32")
    same = table[art[:-1], art[1:]] == 0
    penalty = np.zeros((1079, 2, 2), dtype=np.int64)
    for a in range(2):
        for b in range(2):
            delta = table[pix[a][:-1], pix[b][1:]]
            changes = (delta != 0) & same
            severe = (delta >= 100) & same
            if a == b == 0:
                assert int(changes.sum()) == base["flash"]
                assert int(severe.sum()) == base["hardflash"]
            penalty[:, a, b] = changes.sum((1, 2)) * 32 + severe.sum((1, 2)) * 64

    # Reject any view with higher aggregate error or more off-target pixels.
    def score(p):
        err = table[art, p]
        return err.sum((1, 2)), (err > 0).sum((1, 2))

    before, old_wrong = score(pix[0])
    after, new_wrong = score(pix[1])
    eligible = (after <= before) & (new_wrong <= old_wrong)
    use = selection(eligible, before, after, penalty).astype(bool)
    assert np.all(eligible[use])
    result = np.where(use[:, None], new, original)
    vals, seq = calc(art, colors, result)
    assert np.all(np.asarray(seq) <= before)
    print(
        "Improved",
        int((seq < before).sum()),
        "of",
        len(use),
        "views. Kept",
        int((~use).sum()),
        "originals.",
    )
    for key in ("err", "edge", "flash", "wrong", "p95"):
        print(key, base[key], vals[key], f"{(vals[key] / base[key] - 1) * 100:+.3f}%")
    print("Background SHA-256", hashlib.sha256(result.tobytes()).hexdigest())


def main():
    settings = json.loads((skyway / "sunspire.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        camera(settings).astype("<f8").tofile(work / "camera.bin")
        tool = work / ("fit.exe" if os.name == "nt" else "fit")
        subprocess.run(
            [
                os.environ.get("CXX", "c++"),
                "-std=c++17",
                "-O3",
                str(here / "fit.cpp"),
                "-o",
                str(tool),
            ],
            check=True,
        )
        subprocess.run(
            [str(tool), "camera.bin", "both.bin", str(settings["focal"]), str(settings["seed"])],
            cwd=work,
            check=True,
        )
        compare(np.fromfile(work / "both.bin", dtype="u1"))


if __name__ == "__main__":
    main()

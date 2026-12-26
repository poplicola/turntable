"""Link once, patch boards and view banks in pure Python for players."""

import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_start_method
from pathlib import Path

from channel.link import checksums
from orbit128.cartridge import NOTICE
from soundtrack import compile_track, validate

from .figures import COLORS, figures, font, rgb
from .rules import Board, check_name
from .scenery import COMMON, STEPS, pack_stage, palette
from .stages import MODES, THEMES

ROOT = Path(__file__).resolve().parent
SOURCES = [ROOT / x for x in ("arc.h", "play.c", "deck.c", "../runtime/score.h")]


def signature():
    return hashlib.sha256(b"".join(p.read_bytes() for p in SOURCES)).hexdigest()


def relink(gbdk, path):
    root = Path(gbdk).resolve()
    with tempfile.TemporaryDirectory() as d:
        for src in SOURCES:
            shutil.copyfile(src, Path(d) / src.name)
        subprocess.run(
            [
                str(root / "bin" / ("lcc.exe" if os.name == "nt" else "lcc")),
                "-Wl-m",
                "-Wm-yC",
                "-Wm-yo64",
                "-Wm-yt0x1b",
                "-Wm-ya1",
                "-Wm-ynTURNTABLE",
                "-o",
                "play.gbc",
                "play.c",
                "deck.c",
            ],
            cwd=d,
            check=True,
            env={**os.environ, "GBDK_HOME": str(root) + os.sep},
            timeout=120,
        )
        raw = (Path(d) / "play.gbc").read_bytes()
        if len(raw) != 1048576 or not set(raw[32768:]) <= {0, 255}:
            raise ValueError("Arcade overflow")
        template = {
            "source": signature(),
            "data": base64.b64encode(zlib.compress(raw[:32768], 9)).decode(),
        }
        with Path(path).open("x") as f:
            json.dump(template, f, indent=2)
            f.write("\n")


def scene_record(board, game, number, base):
    s = board.spec
    m = board.mode
    record = bytearray(256)
    feature = {
        "vault": board.keys,
        "flight": board.rings,
        "tactics": board.enemies,
        "slide": board.crates,
    }.get(m, [])
    record[:9] = bytes(
        [
            MODES.index(m),
            number,
            len(game["stages"]),
            base,
            s["limit"],
            board.a,
            board.b,
            len(feature),
            len(board.guards),
        ]
    )
    if m == "vault":
        record[9 : 9 + len(feature)] = bytes(feature)
        for j, path in enumerate(board.guards):
            record[13 + 4 * j : 17 + 4 * j] = bytes(path)
    elif m == "flight":
        for j, (p, h) in enumerate(board.rings):
            record[9 + 2 * j : 11 + 2 * j] = bytes([p, h])
    else:
        record[9 : 9 + len(feature)] = bytes(feature)
        if m == "slide":
            record[12 : 12 + len(feature)] = bytes(board.pads)
    record[25:74] = bytes(
        {".": 0, "0": 0, "1": 1, "2": 2, "#": 254, "~": 255, "=": 3}[ch]
        for ch in board.h
    )
    for pos, title in ((74, game["title"]), (91, s["name"])):
        record[pos : pos + len(title)] = title.encode("ascii")
    record[128:] = compile_track(
        s.get("music", game.get("music", "auto")),
        THEMES[MODES.index(m)],
        s.get("variation", number - 1),
    )
    return record


def _cache_path(job):
    mode, k, stage, cache = job
    name = hashlib.sha256(
        json.dumps(
            [mode, k, stage["terrain"], stage.get("place"), cache[1]], sort_keys=True
        ).encode()
    ).hexdigest()
    return cache[0] / (name + ".bin")


def _cached(job):
    path = _cache_path(job)
    if path.is_file():
        data = path.read_bytes()
        if (
            len(data) == STEPS * 4096 + 32 + 16 * COMMON
            and hashlib.sha256(data[32:]).digest() == data[:32]
        ):
            return data[32:]
    return None


def bake(job):
    # A concurrent build may have populated a miss while this job waited.
    page = _cached(job)
    if page is not None:
        return page
    mode, k, stage, cache = job
    path = _cache_path(job)
    page = pack_stage(mode, k, stage)
    with tempfile.NamedTemporaryFile(delete=False, dir=cache[0]) as f:
        f.write(hashlib.sha256(page).digest() + page)
    os.replace(f.name, path)
    return page


def check(games):
    if not isinstance(games, list) or not games:
        raise ValueError("Provide an array of games")
    boards = []
    for game in games:
        if (
            type(game) != dict
            or game.get("mode") not in MODES
            or set(game) - {"title", "stages", "mode", "music"}
        ):
            raise ValueError("Check the game mode and fields")
        if not {"title", "stages"} <= set(game):
            raise ValueError("Each game needs a title and stages")
        check_name(game["title"])
        validate(game.get("music", "auto"))
        stages = game["stages"]
        if type(stages) != list or not 1 <= len(stages) <= 15:
            raise ValueError("Provide 1–15 stages per game")
        base = len(boards)
        if base + len(stages) > 15:
            raise ValueError("Up to 15 stages fit in a cartridge")
        for i, s in enumerate(stages):
            try:
                b = Board(game["mode"], s)
                route = b.solve()
                boards.append((b, scene_record(b, game, i + 1, base), route))
            except (ValueError, KeyError, TypeError, IndexError) as e:
                raise ValueError(f"{game['title']} stage {i + 1}: {e}") from e
    return boards


def background(mode, stage, place=None):
    pal = palette(mode, stage, place).astype("<u2").reshape(-1, 3) >> 3
    return (pal[:, 0] + (pal[:, 1] << 5) + (pal[:, 2] << 10)).astype("<u2").tobytes()


def grade(colors, mood):
    """Map seven packed background palettes. Keep in sync with rules.js."""
    if mood == "original":
        return colors
    # Each channel has an integer gain in sixteenths and a black level.
    gains, bias = {
        "dusk": ((18, 13, 13), (1, 0, 3)),
        "daylight": ((16, 17, 14), (2, 2, 0)),
        "nocturne": ((12, 14, 17), (0, 0, 3)),
        "contrast": ((20, 20, 20), (-3, -3, -3)),
    }[mood]
    result = bytearray()
    for i in range(0, len(colors), 2):
        c = int.from_bytes(colors[i : i + 2], "little")
        out = 0
        for k in range(3):
            v = (c >> (5 * k)) & 31
            v = (v * gains[k] + 8) // 16 + bias[k]
            out |= min(31, max(0, v)) << (5 * k)
        result.extend(out.to_bytes(2, "little"))
    return bytes(result)


def _pages(jobs, workers):
    # Validate every hit before launching workers. Most edits only affect
    # pieces, rules or sound and can reuse all of the original scenery.
    pages = [_cached(job) for job in jobs]
    todo = [i for i, page in enumerate(pages) if page is None]
    if not todo:
        return pages
    startup = get_start_method() != "fork"
    if workers == 1 or len(todo) == 1 or (startup and len(todo) <= 3):
        for i in todo:
            pages[i] = bake(jobs[i])
        return pages

    # Keep one of the requested slots for the caller. On a cold launch
    # it can render two additional boards while the interpreters start.
    workers = min(workers, len(todo))
    extra = 2 if startup else 0
    split = min(len(todo) - workers + 1, (len(todo) + workers - 1) // workers + extra)
    with ProcessPoolExecutor(max_workers=workers - 1) as pool:
        futures = {i: pool.submit(bake, jobs[i]) for i in todo[split:]}
        for i in todo[:split]:
            pages[i] = bake(jobs[i])
        for i, future in futures.items():
            pages[i] = future.result()
    return pages


def build(boards, cache):
    runtime = json.loads((ROOT / "runtime.json").read_text())
    if runtime["source"] != signature():
        raise ValueError("Relink arcade after changing its runtime")
    count = len(boards)
    banks = 32 if count == 1 else 64 if count <= 3 else 128 if count <= 7 else 256
    data = bytearray(16384 * banks)
    data[:32768] = zlib.decompress(base64.b64decode(runtime["data"]))
    data[328] = banks.bit_length() - 2
    title = (
        "POCKET WORLDS"
        if count > boards[0][1][2]
        else boards[0][1][74:90].split(b"\0")[0].decode()
    )
    data[308:323] = title.encode()[:15].ljust(15, b"\0")
    data[0x8000:0x8009] = bytes([count]) + b"TTARCADE"
    data[0x9400:0x9440] = rgb(COLORS)
    data[0x9500:0x9800] = figures()
    data[0x9900:0x9BA0] = font()
    assert len(data) == banks * 16384
    cache = Path(cache)
    cache.mkdir(exist_ok=True, parents=True)
    from PIL import __version__ as pillow
    from numpy import __version__ as numpy

    fingerprint = hashlib.sha256(
        f"{pillow}/{numpy}/".encode()
        + (ROOT / "scenery.py").read_bytes()
        + (ROOT / "places.py").read_bytes()
        + (ROOT.parent / "orbit128/pack.py").read_bytes()
    ).hexdigest()
    jobs = []
    for j, (b, r, solution) in enumerate(boards):
        at = 0x9C00 + 128 * j
        path = bytes(
            (d[1] << 3 | d[0]) if isinstance(d, tuple) else d for d in solution
        )
        data[at : at + 1 + len(path)] = bytes([len(path)]) + path
        data[0x8100 + 256 * j : 0x8200 + 256 * j] = r
        colors = background(
            b.mode, b.spec.get("variation", r[1] - 1), b.spec.get("place")
        ) + rgb(["101529 fff0bb f4ae50 55d7de"])
        data[0x9000 + 64 * j : 0x9040 + 64 * j] = colors
        jobs.append(
            (b.mode, b.spec.get("variation", r[1] - 1), b.spec, (cache, fingerprint))
        )
    workers = max(1, min(count, int(os.getenv("TURNTABLE_JOBS", "4"))))
    pages = _pages(jobs, workers)
    for i, blob in enumerate(pages):
        pos = 0xC000 + i * COMMON * 16
        data[pos : pos + COMMON * 16] = blob[: COMMON * 16]
        off = 0x10000 + i * STEPS * 4096
        data[off : off + STEPS * 4096] = blob[COMMON * 16 :]
    for j, (b, _, _) in enumerate(boards):
        at = 0x9000 + 64 * j
        data[at : at + 56] = grade(data[at : at + 56], b.spec.get("mood", "original"))
    data[-len(NOTICE) :] = NOTICE
    checksums(data)
    return bytes(data)

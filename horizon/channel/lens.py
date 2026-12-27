"""Exercise the racing camera using only a cartridge and controller inputs."""

from hashlib import sha256
import json
from struct import unpack_from

import numpy as np
from PIL import Image

from .course import MAGIC
from .link import validate


def patterns(rom, offset, count):
    rows = np.frombuffer(rom, "u1", count * 16, offset).reshape(-1, 8, 2, 1)
    bits = (rows >> np.arange(7, -1, -1, dtype="u1")) & 1
    return bits[:, :, 0] + 2 * bits[:, :, 1]


def colors(rom, offset):
    words = np.frombuffer(rom, "<u2", 32, offset).reshape(8, 4, 1)
    return (((words >> [0, 5, 10]) & 31) * 8).astype("u1")


def pictures(rom, start):
    """Decode each water phase once. This also handles mirrored bank tiles."""
    key, tiles, attrs, obj, pens, objects, changes, post, arrow, check = unpack_from(
        "<8s4H5B", rom, 0x7C80
    )
    if key != b"TTWAVE01":
        raise ValueError("Rebuild this race to check its camera.")
    style = rom[start + 60]
    if (
        style > 2
        or not 1 <= objects <= 60
        or not 1 <= changes <= 64
        or tiles + 1024 > 0x5000
        or attrs + 1024 > 0x5000
        or obj + 16 * objects > 0x5000
        or pens + 64 > 0x5000
    ):
        raise ValueError("Check the racing artwork in this cartridge.")
    atlas = np.zeros((512, 8, 8), dtype="u1")
    atlas[:336] = patterns(rom, 0x5000, 336)
    atlas[:changes] = patterns(rom, (0x5000, 0x6800, 0x6C00)[style], changes)
    light = colors(rom, start + 64)
    prop = np.frombuffer(rom, "u1", 1024, attrs)
    ids = np.frombuffer(rom, "u1", 1024, tiles).astype("u2") + 32 * (
        prop.astype("u2") & 8
    )
    maps = []
    for addr in (*range(0x7000, 0x7600, 96), *range(0x6500, 0x6800, 96)):
        atlas[380:386] = patterns(rom, addr, 6)
        cells = atlas[ids]
        cells[prop & 32 != 0] = cells[prop & 32 != 0, :, ::-1]
        cells[prop & 64 != 0] = cells[prop & 64 != 0, ::-1, :]
        rgb = light[prop[:, None, None] & 7, cells]
        maps.append(
            rgb.reshape(32, 32, 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(256, 256, 3)
        )
    sprites = np.zeros((256, 8, 8), dtype="u1")
    sprites[180 : 180 + objects] = patterns(rom, obj, objects)
    sprites[76:124] = patterns(rom, 0x7D00, 48)
    return maps, sprites, colors(rom, pens), (post, arrow, check)


def signed(v):
    return (v + 128) % 256 - 128


def scroll(lane, bend, heading, phase):
    """Reconstruct each line independently of the console's scroll registers."""
    x = [48 + (heading >> 10) - (bend >> 3) + (lane >> 3)] * 24
    x += [48 + (heading >> 8) - (bend >> 1) + (lane >> 1)] * 32
    y = [0] * 56
    for j in range(72):
        offset = (abs(lane) * (j + 5) + 52) // 104
        x.append(
            48
            + (-offset if lane < 0 else offset)
            - round(bend * max(0, 1 - j / 48) ** 2)
        )
        d = (round(302 - 5000 / (j + 1 + 5000 / 302)) - phase) & 31
        y.append(128 if j >= 24 and d < 1 else 72 if 1 <= d < 7 and j >= 8 else 0)
    return np.array(x) & 255, np.array(y)


def view(pad, state, art, where):
    maps, sprites, pens, (post, arrow, check) = art
    m = pad.m
    lane, bend, phase, speed = signed(state[1]), signed(state[2]), state[3], state[6]
    heading = int.from_bytes(state[24:28], "little")
    sx, sy = scroll(lane, bend, heading, phase)
    page = m[0xC50A] << 8
    if not np.array_equal(np.r_[sx, sy], m[page : page + 256]):
        raise RuntimeError(f"Incorrect raster table at {where}")
    frame = 16 + ((phase >> 1) & 7) if speed >= 30 else (phase - (phase >> 2)) & 15
    expected = maps[frame][
        (np.arange(128) + sy)[:, None], (np.arange(160) + sx[:, None]) & 255
    ]
    oam = np.array(m[0xFE00:0xFEA0]).reshape(40, 4)
    lines = np.zeros(128, dtype=int)
    for y, x, n, prop in oam[::-1]:
        if y == 0:
            continue
        x -= 8
        y -= 16
        if not (0 <= y <= 120 and -8 < x < 160):
            raise RuntimeError(f"Sprite outside the playfield at {where}")
        lines[y : y + 8] += 1
        tile = sprites[n]
        if prop & 32:
            tile = tile[:, ::-1]
        left, right = max(0, x), min(160, x + 8)
        tile = tile[:, left - x : right - x]
        region = expected[y : y + 8, left:right]
        visible = tile != 0
        region[visible] = pens[prop & 7, tile[visible]]
    if lines.max() > 10:
        raise RuntimeError(f"More than ten sprites on line {lines.argmax()} at {where}")
    meter = [168 + max(0, min(4, speed - 10 - 4 * i)) for i in range(6)]
    if list(m[0x9C2E:0x9C34]) != meter:
        raise RuntimeError(f"Stale speed gauge at {where}")
    if state[11]:
        hull = oam[0, 1] + 4
        poles = oam[(oam[:, 2] == post) & (oam[:, 0] != 0), 1] - 4
        offset = lane - 16 * (state[13] - 2)
        if list(poles) != [hull - offset - 16, hull - offset + 16]:
            raise RuntimeError(f"Flag projection disagrees with steering at {where}")
        inside = poles[0] < hull < poles[1]
        if (state[19] == 1) != inside or oam[9, 2] != (check if inside else arrow):
            raise RuntimeError(
                f"Steering cue or score disagrees with the flags at {where}"
            )
    return int(lines.max()), expected


def shown(pad, expected, where):
    diff = np.any(pad.gb.screen.ndarray[:128, :, :3] != expected, axis=2)
    if diff.any():
        y, x = np.argwhere(diff)[0]
        raise RuntimeError(f"Race differs at ({x}, {y}) on {where}")


def measure(path, rom, folder, course=None):
    """Test both sides of the scoring boundary, then finish on the racing line."""
    from verify import Tester

    validate(rom)
    if course is not None and not 1 <= course <= 3:
        raise ValueError("Choose a course from 1 to 3")
    report = dict(
        rom=path.name, sha256=sha256(rom).hexdigest(), camera=[], verified_views=0
    )
    for i in range(1, 4):
        if course is not None and i != course:
            continue
        start = rom.index(MAGIC) + len(MAGIC) + 128 * (i - 1)
        name = rom[start : start + 16].split(b"\0")[0].decode("ascii")
        art = pictures(rom, start)
        pad = Tester(path)
        try:
            pad.act(205)
            for _ in range(i - 1):
                pad.tap("right")
            pad.act(1, "start")
            m = pad.m
            if m[0xC500] != 1 or m[0xC507] != i - 1:
                raise RuntimeError(f"Could not start {name}")
            shots = Image.new("RGB", (480, 144))
            checks = []
            photo = None
            count = peak = 0
            speeds = set()
            pending = None
            while m[0xC500] == 1 and count < 5000:
                lane, gate = signed(m[0xC501]), m[0xC504]
                # Hold a line just inside the posts, then touch the opposite
                # pole. Both targets fit the full range of editable courses.
                edge = (
                    (15 if i & 1 else -15)
                    if gate == 1
                    else (-16 if i & 1 else 16)
                    if gate == 2
                    else 0
                )
                dx = 16 * (m[0xC50D] - 2) + edge - lane
                thrust = "b" if count < 9 or abs(dx) > 24 else "a"
                key = thrust + (" left" if dx < 0 else " right" if dx > 0 else "")
                pad.act(1, key)
                count += 1
                where = f"{name}, frame {count}"
                if m[0xC50F] != 1 or not (144 <= m[0xC517] < 154 and m[0xC516] < 144):
                    raise RuntimeError(f"Missed a frame at {where}")
                # At VBlank the previous image is visible and the raster
                # page and hardware object table for the next image are live.
                if pending is not None:
                    shown(pad, *pending)
                    if photo is not None:
                        shots.paste(
                            pad.gb.screen.image.convert("RGB"), (photo * 160, 0)
                        )
                state = list(m[0xC520:0xC53C])
                n, pic = view(pad, state, art, where)
                peak = max(peak, n)
                pending = pic, where
                photo = None
                speeds.add(state[6])
                if state[11]:
                    if (
                        16 * (state[13] - 2) + edge != signed(state[1])
                        or state[5] + state[9] != gate + 1
                        or state[9] != (gate >= 2)
                    ):
                        raise RuntimeError(f"Unexpected crossing at {where}")
                    checks.append(dict(frame=count, offset=edge, score=state[5]))
                    if gate < 3:
                        photo = gate
            pad.act(1)
            shown(pad, *pending)
            result = 3 if len(checks) - 1 >= rom[start + 17] else 4
            if (
                len(checks) != rom[start + 16]
                or m[0xC500] != result
                or not {10, 34} <= speeds
            ):
                raise RuntimeError(f"Incomplete camera run on {name}")
            shots.save(folder / f"course-{i}.png")
            (folder / f"course-{i}-inputs.json").write_text(json.dumps(pad.log))
            report["verified_views"] += count
            report["camera"].append(
                dict(
                    course=i,
                    title=name,
                    frames=count,
                    crossings=checks,
                    peak_sprites_per_line=peak,
                    speeds=sorted(speeds),
                )
            )
            print(i, name, count, "frames,", len(checks), "gates checked", flush=True)
        except Exception:
            pad.gb.screen.image.save(folder / f"failure-{i}.png")
            raise
        finally:
            pad.gb.stop(False)
    (folder / "camera.json").write_text(json.dumps(report, indent=2) + "\n")
    return report

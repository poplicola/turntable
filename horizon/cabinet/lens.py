"""Record the cartridge and verify its camera without reading a project or touching a save."""

from hashlib import sha256
import json
from collections import Counter
import numpy as np
from PIL import Image
from channel.link import checksums
from .scenery import decode, STEPS, COMMON
from .replay import AIM, DIRECTIONS


def directory(rom):
    expected = bytearray(rom)
    checksums(expected)
    if (
        rom[0x8001:0x8009] != b"TTARCADE"
        or expected != rom
        or rom[323] != 192
        or rom[327] != 27
    ):
        raise ValueError("Choose a Pocket Worlds cartridge built with this kit.")
    count = rom[0x8000]
    if not 1 <= count <= 15 or len(rom) < 65536 + count * STEPS * 4096:
        raise ValueError("Invalid stage count")
    levels = []
    base = 0
    game = -1
    for i in range(count):
        rec = rom[0x8100 + 256 * i : 0x8200 + 256 * i]
        if i == base:
            game += 1
            base = i + rec[2]
        if (
            rec[0] > 4
            or rec[3] + rec[1] != i + 1
            or rec[3] + rec[2] != base
            or not 1 <= rec[1] <= rec[2] <= count
            or base > count
        ):
            raise ValueError("Check stage order in the ROM")
        place = 0x9C00 + 128 * i
        steps = rom[place]
        if not 1 <= steps <= rec[4] <= 99:
            raise ValueError("Invalid route length")
        levels.append(
            dict(
                index=i,
                game=game,
                stage=rec[1],
                mode=rec[0],
                name=rec[91:107].split(b"\0")[0].decode("ascii"),
                route=rom[place + 1 : place + 1 + steps],
            )
        )
    return levels


def select(pad, entry):
    def tap(key):
        pad.pad(4, key)
        pad.pad(32)

    pad.pad(210)
    for _ in range(entry["game"]):
        tap("right")
    if entry["stage"] > 1:
        tap("select")
        for _ in range(1, entry["stage"]):
            tap("right")
    tap("start")
    if pad.m[0xC500] != 1 or pad.m[0xC503] != entry["index"]:
        raise RuntimeError("Stage picker didn't reach " + entry["name"])


def take(camera, rom):
    """Pick up to five scenes. Every cut starts with a real button-driven boot."""
    levels = directory(rom)
    games = 1 + levels[-1]["game"]
    if games >= 3:
        selected = []
        for game in np.linspace(0, games - 1, min(games, 5), dtype=int):
            group = [e for e in levels if e["game"] == game]
            selected.append(group[len(group) // 2])
    else:
        selected = [levels[i] for i in np.linspace(0, len(levels) - 1, 3, dtype=int)]
    for i, entry in enumerate(selected):
        pad = type(camera)(rom)

        def hold(frames, key=""):
            left = 900 // len(selected) - len(pad.shots)
            if left > 0:
                pad.pad(min(left, frames), key, True)

        def tap(key, frames):
            hold(4, key)
            hold(frames - 4)

        try:
            select(pad, entry)
            hold(12)
            for _ in range(1 + (i if len(selected) == 3 else 0)):
                tap("b left" if i % 2 else "b right", 39)
            for step in entry["route"]:
                if len(pad.shots) >= 900 // len(selected):
                    break
                angle = pad.m[0xC502] // 16
                if entry["mode"] == 1:
                    turn = (AIM[step & 7] + 2 * angle - pad.m[0xC511]) % 8
                    for _ in range(min(turn, 8 - turn)):
                        tap("left" if turn > 4 else "right", 8)
                    change = (step >> 3) - pad.m[0xC512]
                    for _ in range(abs(change)):
                        tap("up" if change > 0 else "down", 8)
                    tap("a", 72)
                else:
                    key = (
                        DIRECTIONS[(step + angle) % 4]
                        if step < 4
                        else "a"
                        if step == 4
                        else "b a"
                    )
                    tap(key, 22 if entry["mode"] == 4 else 15)
            hold(300)
            camera.cuts.add(len(camera.shots))
            camera.shots.extend(pad.shots)
            camera.audio.extend(pad.audio)
        finally:
            pad.gb.stop(False)


def pictures(rom, i):
    start = 0x9000 + 64 * i
    words = np.frombuffer(rom[start : start + 56], "<u2")
    pal = (
        (((words[:, None] >> np.array([0, 5, 10])) & 31) * 8)
        .astype("uint8")
        .reshape(7, 4, 3)
    )
    start = 0xC000 + i * COMMON * 16
    atlas = rom[start : start + COMMON * 16]
    pages = []
    loads = []
    for n in range(STEPS):
        addr = 65536 + (i * STEPS + n) * 4096
        page = rom[addr : addr + 4096]
        loads.append(page[-2])
        pages.append(np.asarray(decode(page, pal, atlas)))
    return pages, loads


def mask_objects(pad):
    mask = np.ones((112, 160), bool)
    oam = pad.m[0xFE00:0xFEA0]
    for k in range(0, 160, 4):
        y, x = oam[k] - 16, oam[k + 1] - 8
        mask[max(0, y) : max(0, y + 16), max(0, x) : max(0, x + 8)] = False
    return mask


def measure(path, rom, folder, stage=None):
    from reel import Camera

    levels = directory(rom)
    if stage is not None and not 1 <= stage <= len(levels):
        raise ValueError(f"Choose a stage from 1 to {len(levels)}")
    report = dict(
        rom=path.name, sha256=sha256(rom).hexdigest(), camera=[], verified_views=0
    )
    for entry in levels:
        i = entry["index"]
        if stage and stage != i + 1:
            continue
        pad = Camera(rom)
        try:
            select(pad, entry)
            pages, loads = pictures(rom, i)
            pos = pad.m[0xC501]
            prior = mask_objects(pad)
            angle = 0
            gaps = Counter()
            sheet = Image.new("RGB", (640, 288))
            for sign, key in ((1, "right"), (-1, "left")):
                for quarter in range(4):
                    stamps = []
                    for k in range(44):
                        pad.pad(1, "b " + key if k < 4 else "")
                        f = pad.gb.screen.ndarray[:112, :, :3] & 248
                        current = mask_objects(pad)
                        mask = prior & current
                        prior = current
                        # An OAM update and LCD readout may be one frame apart.
                        if not np.any(np.any(pages[angle] != f, axis=2) & mask):
                            continue
                        angle = (angle + sign) % STEPS
                        if np.any(np.any(pages[angle] != f, axis=2) & mask):
                            raise RuntimeError(
                                f"Stage {i + 1}, unexpected background at view {angle}"
                            )
                        stamps.append(k)
                    if (
                        len(stamps) != 16
                        or pad.m[0xC501] != pos
                        or pad.m[0xC502] != angle
                    ):
                        raise RuntimeError(
                            f"Stage {i + 1}: missed a view or changed position"
                        )
                    gaps.update(np.diff(stamps).tolist())
                    report["verified_views"] += len(stamps)
                    sheet.paste(
                        pad.gb.screen.image.convert("RGB"),
                        (quarter * 160, 0 if sign == 1 else 144),
                    )
            sheet.save(folder / f"stage-{i + 1:02}.png")
            report["camera"].append(
                dict(
                    stage=i + 1,
                    name=entry["name"],
                    peak_tiles=max(loads),
                    frames_per_step=dict(gaps),
                )
            )
        except Exception:
            pad.gb.screen.image.save(folder / f"failure-{i + 1}.png")
            raise
        finally:
            pad.gb.stop(False)
    (folder / "camera.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Checked", report["verified_views"], "turning views against the ROM in PyBoy")
    return report

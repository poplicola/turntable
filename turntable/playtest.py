"""Exercise the linked ROM only through controller inputs.

Read the public runtime counters at C500 and compare visible, unmasked
background pixels to the tiles in ROM. Never inject position or save data.
"""

import hashlib
import itertools
import json
import tempfile
from collections import Counter
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from .build import dump, staging, world_hash
from .cartridge import BANK, DATA_SIZE, inspect_rom
from .cinema import banks, lenses, pose, track
from .pack import decode
from .world import DIRECTIONS, cells, load, route


def check(condition, reason):
    if not condition:
        raise RuntimeError(f"Playtest failed: {reason}")


class Controller:
    def __init__(self, rom):
        from pyboy import PyBoy

        self.gb = PyBoy(str(rom), window="null", ram_file=BytesIO(bytes(8192)))
        self.gb.set_emulation_speed(0)
        self.m = self.gb.memory
        self.keys = set()
        self.log = []
        self.frames = 0

    def act(self, n=1, buttons=""):
        held = set(buttons.split())
        for k in sorted(self.keys - held):
            self.gb.button_release(k)
        for k in sorted(held - self.keys):
            self.gb.button_press(k)
        self.keys = held
        if self.log and self.log[-1]["buttons"] == buttons:
            self.log[-1]["frames"] += n
        else:
            self.log.append({"buttons": buttons, "frames": n})
        self.gb.tick(n, True)
        self.frames += n

    def snap(self):
        return self.gb.screen.image.convert("RGB")

    def stop(self):
        self.gb.stop(False)


def assert_landscape(r, view, xy, cell):
    m = r.m
    sx, sy, px, py = m[0xC506:0xC50A]
    sprites = m[0xFE00:0xFE30]
    check([px, py] == list(xy), f"anchor {px},{py} at cell {cell}, expected {list(xy)}")
    check((m[0xFF43], m[0xFF42]) == (sx, sy + 32), "camera registers disagree")
    check(0 <= sx <= 96 and 0 <= sy <= 96, "camera left the terrain")
    # Scroll and OAM were latched in VBlank. The LCD scanout follows.
    return sx, sy, sprites, view[sy : sy + 128, sx : sx + 160]


def verify_lcd(r, latched):
    sx, sy, sprites, expected = latched
    actual = r.gb.screen.ndarray[:128, :, :3]
    wrong = np.any(actual != expected, axis=2)
    for y, x in zip(sprites[::4], sprites[1::4]):
        if y and x:
            wrong[max(y - 16, 0) : y, max(x - 8, 0) : x] = False
    if wrong.any():
        y, x = np.argwhere(wrong)[0]
        raise RuntimeError(
            f"LCD mismatch on frame {r.frames} at {x},{y}, camera {sx},{sy}, {wrong.sum()} differing pixels"
        )


def orbit(r, world, payloads, step, snaps=None, decoded=None):
    count = world["views"]
    start = r.m[0xC501]
    first = r.m[0xC502]
    seen = 0
    last = first
    changes = []
    key = "b right" if step == 1 else "b left"
    begin = r.frames
    while r.frames - begin < count * 10 + 48:
        a = r.m[0xC502]
        latch = None
        if a != last:
            check(a == (last + step) % count, f"missed angle {last} to {a}")
            check(r.m[0xC501] == start, "moved while turning")
            check(r.m[0xFF4D] & 128, "double speed disabled")
            data = payloads[a]
            image = decoded[a] if decoded is not None else np.asarray(decode(data))
            latch = assert_landscape(r, image, data[5632 + start * 2 : 5634 + start * 2], start)
            seen += 1
            last = a
            changes.append(r.frames - begin)
        r.act(1, key if seen < count - 2 else "")
        if latch:
            verify_lcd(r, latch)
            if snaps is not None and seen in (count // 8, count // 4, count // 2):
                snaps.append(r.snap())
        if seen == count:
            break
    r.act(15)
    check(
        seen == count and r.m[0xC502] == first and not r.m[0xC504],
        f"orbit did not settle after {seen} views",
    )
    return changes


def verify_build(folder):
    world = load(folder / "world.json")
    binary = (folder / "game.gbc").read_bytes()
    report = json.loads((folder / "report.json").read_text())
    if "world_sha256" in report:
        check(
            world_hash(world) == report["world_sha256"]
            or world_hash(json.loads((folder / "world.json").read_text())) == report["world_sha256"],
            "world.json changed. Build again before testing.",
        )
    check(
        hashlib.sha256(binary).hexdigest() == report.get("rom", {}).get("sha256"),
        "wrong ROM for this build",
    )
    payloads = [binary[(i + 1) * BANK : (i + 1) * BANK + DATA_SIZE] for i in range(world["views"])]
    inspect_rom(binary, payloads)
    return world, binary, payloads


def play_opening(r, world, binary, images, dest):
    """Read each published camera page back from the LCD on the following frame.

    Starting the next transfer can change the working projection before
    the last one is scanned out. The visible page bit is the commit point.
    """
    poses = list(lenses(world))
    pages = [binary[(i + 1) * BANK : (i + 1) * BANK + DATA_SIZE] for i in range(len(poses))]
    from .cinema import lighting

    keys = lighting(world, pages[0])
    script = track(world, pages)
    ticks = len(script) // 3
    # Reel ticks can skip a duplicate view during a two-frame transfer.
    # Use the actual playhead, then allow one frame for the LCD to scan out.
    ends = list(itertools.accumulate(shot["frames"] for shot in world["cinema"]["shots"]))
    frames = []
    changes = [g for i, g in enumerate(script[::3]) if i == 0 or script[(i - 1) * 3] != g]
    m = r.m
    initial = r.frames
    previous = (m[0xFF40] >> 3) & 1
    r.act(2, "start")
    check(m[0xC500] == 4, "opening did not start")
    seen = 0
    while m[0xC500] == 4 and r.frames - initial <= ticks + len(changes) * 2 + 24:
        page = (m[0xFF40] >> 3) & 1
        latch = None
        if page != previous:
            check(seen < len(changes), "unexpected projection during opening")
            code = changes[seen]
            data = pages[poses.index(pose(code))]
            level = m[0xC51C]
            if keys and level < 16:
                k = 1 + level * 56
                data = data[:6082] + keys[k : k + 56] + data[6138:]
            offset = 5632 + 2 * m[0xC501]
            latch = assert_landscape(
                r, np.asarray(decode(data)), data[offset : offset + 2], m[0xC501]
            )
            previous = page
            seen += 1
        r.act(1, "start" if r.frames - initial < 5 else "")
        if latch is not None:
            verify_lcd(r, latch)
        reel = m[0xC512] + 256 * m[0xC513]
        if len(frames) < len(ends) and reel > ends[len(frames)]:
            frames.append(r.snap())
        elapsed = r.frames - initial
        if elapsed in (9, ticks // 5, ticks // 2, 3 * ticks // 4):
            images.append(r.snap())
            if elapsed == 9:
                images[-1].save(dest / "opening.png")
    check(m[0xC512] + 256 * m[0xC513] == ticks and m[0xC500] == 1, "opening did not finish")
    check(seen == len(changes), "missing camera projection")
    check(len(frames) == len(ends), "opening missed a shot")
    cols = min(3, len(frames))
    sheet = Image.new("RGB", (320 * cols, 288 * ((len(frames) + cols - 1) // cols)), "#0c0d29")
    for index, frame in enumerate(frames):
        tile = frame.resize((320, 288), Image.Resampling.NEAREST)
        sheet.paste(tile, (320 * (index % cols), 288 * (index // cols)))
    sheet.save(dest / "shots.png")
    return {"opening_ticks": ticks, "opening_frames": r.frames - initial, "opening_views": seen}


def test_build(folder, output):
    folder = Path(folder)
    world, binary, payloads = verify_build(folder)
    start = cells(world).index("@")
    goal = cells(world).index(">")
    plan = route(world)
    limit = world.get("seconds")
    locks = {
        a["z"] * 15 + a["x"]: a["bearing"]
        for field in ("bridges", "tides")
        for a in world.get(field, [])
    }
    quarter = world["views"] // 4
    # A camera stress test spends time on the clock. Keep short trials
    # focused on the actual route, including every required bridge turn.
    budget = 15 * len(plan) + 4 * world["views"] + 480
    budget += sum(a["cell"] in locks for a in plan) * (6 * quarter + 38)
    quick = bool(limit and limit * 60 < budget)
    with staging(output) as dest, tempfile.TemporaryDirectory() as d:
        rom = Path(d) / "run.gbc"
        rom.write_bytes(binary)
        r = Controller(rom)
        m = r.m
        try:
            r.act(180)
            check(m[0xC500] == 0 and m[0xFF4D] & 128, "expected title and GBC double speed")
            snaps = [r.snap()]
            snaps[0].save(dest / "title.png")
            film = world.get("cinema", {})
            shots = film.get("shots", [])
            flight = film.get("flight")
            camera_frames = []
            camera = {}
            if shots:
                camera = play_opening(r, world, binary, camera_frames, dest)
            else:
                r.act(5, "start")
            r.act(3 if quick else 26)
            check(m[0xC500:0xC504] == [1, start, 0, 0], "wrong starting point")
            marks = {}

            def mark(name):
                marks[name] = {
                    "frame": r.frames,
                    "cell": m[0xC501],
                    "angle": m[0xC502],
                    "scene": m[0xC500],
                    "items": m[0xC503],
                    **({"seconds_left": m[0xC515]} if limit else {}),
                }

            mark("spawn")
            snaps.append(r.snap())
            snaps[-1].save(dest / "spawn.png")

            def tap(key):
                r.act(4, key)
                r.act(21)

            def confirm_view(grade):
                check(m[0xC50F] == m[0xC511] == grade, "wrong camera height")
                offset = (1 + world["views"] * (grade // 4) + m[0xC502]) * BANK
                data = binary[offset : offset + DATA_SIZE]
                xy = 5632 + 2 * m[0xC501]
                latch = assert_landscape(r, np.asarray(decode(data)), data[xy : xy + 2], m[0xC501])
                r.act()
                verify_lcd(r, latch)

            spans = {
                c["x"] + 15 * c["z"]: (i + 1, c["axis"])
                for i, c in enumerate(world.get("crossings", []))
            }

            def try_flight():
                if quick or flight is None or camera.get("landed") or m[0xC503].bit_count() < flight:
                    return
                at = m[0xC501]
                if (
                    at in spans
                    or at in locks
                    or m[0xC500] != 1
                    or m[0xC50D]
                    or m[0xC50E]
                    or cells(world)[at] not in ".=@"
                ):
                    return
                tap("b a")
                check(m[0xC510] == 1, "flight failed to launch")
                confirm_view(4)
                mark("flight")
                camera_frames.append(r.snap())
                r.snap().save(dest / "flight.png")
                tap("b up")
                confirm_view(8)
                camera_frames.append(r.snap())
                tap("a")
                confirm_view(0)
                check(not m[0xC510] and m[0xC501] == at, "did not land where expected")
                camera["landed"] = True

            if film and not quick:
                camera_frames.append(r.snap())
                confirm_view(0)
                if flight:
                    tap("b a")
                    check(not m[0xC510], "glider unlocked too soon")
                if film["zoom"]:
                    for level in (4, 8, 4, 0):
                        tap("b up" if level > m[0xC50F] else "b down")
                        confirm_view(level)
                        if level == 8:
                            mark("overview")
                            r.snap().save(dest / "overview.png")
                        if len(camera_frames) < (7 if shots else 3):
                            camera_frames.append(r.snap())
                    camera["zoom"] = True
                try_flight()
            cw, ccw = [], []
            if not quick:
                r.act(5, "start")
                r.act(10)
                check(m[0xC500] == 3, "help did not open")
                snaps.append(r.snap())
                r.act(5, "b")
                r.act(12)
                check(m[0xC500] == 1, "help did not close")
                cw = orbit(r, world, payloads, 1, snaps)
                ccw = orbit(r, world, payloads, -1)
            pages = []

            def check_time():
                check(
                    m[0xC500] != 5,
                    f"The walking replay ran out of time at {limit}s. Increase seconds or shorten the route.",
                )

            def aim(target):
                for _ in range(2):
                    diff = (target - m[0xC502] // quarter) % 4
                    if not diff:
                        break
                    r.act(3, "b left" if diff == 3 else "b right")
                    r.act(quarter * 2 + 2 if quick else quarter * 3 + 16)
                    check_time()
                check(m[0xC502] == target * quarter, "camera not aligned")

            crossings = 0
            collected = 0
            story = world.get("story", {})
            signals = story.get("signals", [])
            for i, action in enumerate(plan):
                dest_cell = action["cell"]
                if dest_cell in locks:
                    crossings += 1
                    mark(f"bridge-{crossings}")
                    aim(locks[dest_cell])
                face = DIRECTIONS.index(action["button"])
                r.act(3, DIRECTIONS[(face + m[0xC502] // quarter) % 4])
                r.act(7 if quick else 12)
                check_time()
                check(
                    m[0xC501] == action["cell"] and not m[0xC50A],
                    f"step {i + 1} expected {action['cell']}, got {m[0xC501]}",
                )
                if spans:
                    index, axis = spans.get(dest_cell, (0, ""))
                    high = index if axis == ("z" if face % 2 else "x") else 0
                    check(m[0xC51D] == high, f"wrong deck after step {i + 1}")
                    if index:
                        layer = "over" if high else "under"
                        mark(f"{layer}-{index}-{i}")
                        r.snap().save(dest / f"{layer}-{index}-{i}.png")
                count = m[0xC503].bit_count()
                if count > collected:
                    mark(f"pickup-{count}")
                if count > collected and count <= len(signals):
                    if quick:
                        r.act(5)
                    check(m[0xC50D] == count, "missing pickup story")
                    pages.append(r.snap())
                    r.act(3, "a")
                    r.act(2 if quick else 14)
                    check(not m[0xC50D], "pickup text stuck")
                collected = count
                try_flight()
                if i in (len(plan) // 3, 2 * len(plan) // 3):
                    snaps.append(r.snap())
            for j, letter in enumerate(world.get("frequency", "")):
                check(m[0xC50E] == j + 1, "radio not active")
                if j == 0:
                    if quick:
                        r.act(5)
                    mark("receiver")
                    pages.append(r.snap())
                if letter in "AB":
                    r.act(3, letter.lower())
                else:
                    aim("NESW".index(letter))
                    r.act(3, "a")
                r.act(15)
            for j, _ in enumerate(story.get("ending", [])):
                if j:
                    r.act(3, "a")
                r.act(52)
                check(m[0xC50D] == 6 + j, "ending text missing")
                if world.get("postcards"):
                    from .postcards import verify_lcd as check_card

                    check_card(world, j, r.snap())
                mark(f"ending-{j + 1}")
                pages.append(r.snap())
            if pages:
                panel = Image.new("RGB", (320, 144 * ((len(pages) + 1) // 2)), "#0c0d29")
                for k, im in enumerate(pages):
                    panel.paste(im, (160 * (k % 2), 144 * (k // 2)))
                panel.save(dest / "story.png")
            r.act(42)
            check(
                m[0xC500] == 2
                and m[0xC501] == goal
                and m[0xC503] == (1 << cells(world).count("*")) - 1,
                "quest incomplete",
            )
            snaps.append(r.snap())
            snaps[-1].save(dest / "won.png")
            mark("won")
            r.act(4, "start")
            r.act(80)
            check(m[0xC500] == 0 and m[0xC503] == 0, "replay did not reset")
            sheet = Image.new("RGB", (480, 144 * ((len(snaps) + 2) // 3)), "#0c0d29")
            for k, image in enumerate(snaps):
                sheet.paste(image, (160 * (k % 3), 144 * (k // 3)))
            sheet.save(dest / "proof.png")
            gaps = Counter(y - x for steps in (cw, ccw) for x, y in itertools.pairwise(steps))
            results = {
                "sha256": hashlib.sha256(binary).hexdigest(),
                "frames": r.frames,
                "steps": len(plan),
                "checkpoints": list(marks),
                "signals": len(signals),
                "radio_steps": len(world.get("frequency", "")),
                "ending_pages": len(story.get("ending", [])),
                "checked_views": len(cw) + len(ccw),
                "turn_frames": [cw[-1], ccw[-1]] if cw else [],
                **(
                    {
                        "seconds": limit,
                        "seconds_left": marks["won"]["seconds_left"],
                        "skipped_camera_checks": quick,
                    }
                    if limit
                    else {}
                ),
                "intervals": {str(k): v for k, v in sorted(gaps.items())},
                "double_speed": True,
                "won": True,
                "restarted": True,
            }
            if camera_frames:
                results["camera"] = camera
                width = min(3, len(camera_frames))
                sheet = Image.new(
                    "RGB", (160 * width, 144 * ((len(camera_frames) + width - 1) // width)), "#0c0d29"
                )
                for i, frame in enumerate(camera_frames):
                    sheet.paste(frame, (160 * (i % width), 144 * (i // width)))
                sheet.save(dest / "camera.png")
            dump(dest / "checkpoints.json", {"sha256": results["sha256"], "points": marks})
            dump(dest / "buttons.json", r.log)
            dump(dest / "results.json", results)
        finally:
            r.stop()
    return results


def test_download(rom, world_path, output):
    """Pair a single-file editor export with its map before launching PyBoy."""
    from .build import build
    from .kernel import templates

    rom = Path(rom)
    world_path = Path(world_path) if world_path else rom.with_suffix(".json")
    if not world_path.is_file():
        raise ValueError(f"Missing {world_path.name}. Download Source JSON and pass --world FILE.")
    world = load(world_path)
    if rom.stat().st_size != banks(world) * BANK:
        raise ValueError("ROM size does not match the number of views in the map")
    if not templates():
        raise ValueError("This installation has no matching linked runtime for browser exports")
    binary = rom.read_bytes()
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch) / "expected"
        build(world, folder)
        cartridge = folder / "game.gbc"
        if cartridge.read_bytes() != binary:
            raise ValueError(
                "ROM and map don't match this editor version. Export both together. "
                "For a native build, pass its build folder instead."
            )
        cartridge.write_bytes(binary)
        return test_build(folder, output)

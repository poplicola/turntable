"""Drive the cartridge with joypad inputs. Compare the displayed picture pixel by pixel."""

import itertools
import json
from hashlib import sha256
from io import BytesIO

import numpy as np
from PIL import Image

from .layout import COMMANDS, FIRST_BANK, SPECIAL, TURN, parse
from .lens import decode
from .stone import colors


def camera_path(maze, before, button, after, ending):
    """View numbers for a legal player action, including its settled frame."""
    if button == "a":
        return []
    if button == "right":
        frames = range(before.frame + 1, before.frame + TURN)
    elif button == "left":
        frames = range(after.frame + TURN - 1, after.frame, -1)
    else:
        start = before if button == "up" else after
        origin = maze.first_walk[start.cell, start.direction]
        frames = range(origin, origin + maze.walk - 1)
        if button == "down":
            frames = reversed(frames)
    return [*frames, ending if ending is not None else after.frame]


def _tiles(blob, height):
    bits = np.unpackbits(np.frombuffer(blob, dtype=np.uint8)).reshape(-1, height, 2, 8)
    return bits[:, :, 0] + 2 * bits[:, :, 1]


class Display:
    """A second decoder reads the ROM artwork, the live HUD indices and the OAM list.

    Read the front page before ticking. PyBoy has already reached the next vertical
    blank by the time the just-rendered picture is available to Python.
    """

    def __init__(self, rom, nights):
        self.rom = rom
        self.lights = [n.spec["light"] for n in nights]
        self.sprites = _tiles(rom[0x5000:0x5800], 16)
        self.font = _tiles(rom[0x4800:0x5000], 8)
        obj = np.frombuffer(rom[0x5800:0x5840], "<u2")
        self.inks = ((((obj[:, None] >> [0, 5, 10]) & 31) << 3).astype(np.uint8)).reshape(8, 4, 3)
        self.chart = np.full((6, 20, 1, 1), 7, dtype=np.uint8)
        self.chart[2, 6:] = 3
        self.last = None
        self.checked = 0
        self.views = 0
        self.peak_objects = 0

    def predict(self, memory):
        index = memory[0xC516] + memory[0xC517] * 256
        chapter = (index - SPECIAL) // 2 if index >= SPECIAL else memory[0xC501]
        if (chapter, index) != self.last:
            at = FIRST_BANK * 16384 + index * 4096
            frame = self.rom[at : at + 4096]
            self.background = decode(frame, self.lights[chapter]) & 248
            self.colors = colors(self.lights[chapter]) & 248
            self.last = chapter, index
            self.views += 1
        result = np.empty((144, 160, 3), np.uint8)
        result[:96] = self.background
        ids = np.array(memory[0, 0x9980:0x9A40], dtype=np.uint8).reshape(6, 32)[:, :20]
        chart = self.font[ids] + self.chart * 4
        result[96:] = self.colors[chart.transpose(0, 2, 1, 3).reshape(48, 160)]
        # Objects are front to back. The ten-object limit applies per scanline,
        # including transparent cells of a vertically flipped object.
        remaining = np.ones((144, 160), dtype=bool)
        load = np.zeros(144, dtype=np.uint8)
        for y, x, tile, attr in np.array(memory[0xFE00:0xFEA0]).reshape(-1, 4):
            if not y or y >= 160:
                continue
            left = max(0, x - 8)
            right = min(160, x)
            top = max(0, y - 16)
            bottom = min(144, y)
            load[top:bottom] += 1
            if right <= left:
                continue
            shape = self.sprites[tile // 2]
            if attr & 32:
                shape = shape[:, ::-1]
            if attr & 64:
                shape = shape[::-1]
            area = np.s_[top:bottom, left:right]
            dots = shape[top + 16 - y : bottom + 16 - y, left + 8 - x : right + 8 - x]
            front = (dots != 0) & (load[top:bottom, None] <= 10) & remaining[area]
            result[area][front] = self.inks[attr & 7][dots[front]]
            remaining[area][front] = False
        self.peak_objects = max(self.peak_objects, int(load.max()))
        return result, index

    def check(self, expected, image, frame):
        different = np.any(expected != (image[:, :, :3] & 248), axis=2)
        if different.any():
            y, x = np.argwhere(different)[0]
            raise RuntimeError(f"Frame {frame} disagrees with the ROM at ({x}, {y})")
        self.checked += 1


def play(rom, spec, folder=None):
    """Verify the shortest route on each night. Never patch memory or set the PC."""
    from pyboy import PyBoy

    from soundcheck import Monitor
    from soundtrack import describe

    from .layout import LIGHTS

    maze, nights = parse(spec)
    game = PyBoy(BytesIO(rom), window="null", sound_emulated=True, sound_sample_rate=48000)
    game.set_emulation_speed(0)
    m = game.memory
    display = Display(rom, nights)
    ear = Monitor(game) if folder else None
    held = ""
    inputs, reports, motion, checks = [], [], [], []
    frame = 0
    previous_view = None
    images = Image.new("RGB", (640, 144 * len(nights)))
    title = first = finish = None

    def pad(n, key="", inspect=True):
        nonlocal held, frame, previous_view
        if key != held:
            if held:
                game.button_release(held)
            if key:
                game.button_press(key)
            held = key
        if inputs and inputs[-1]["buttons"] == key:
            inputs[-1]["frames"] += n
        else:
            inputs.append({"buttons": key, "frames": n})
        for _ in range(n):
            frame += 1
            if inspect:
                expected, index = display.predict(m)
            if ear:
                ear.tick(1)
            else:
                game.tick(1, True, True)
            if inspect:
                display.check(expected, game.screen.ndarray, frame)
                if index != previous_view:
                    motion.append((index, frame))
                    previous_view = index

    def mark(label):
        checks.append({"frame": frame, "label": label, "state": list(m[0xC500:0xC507])})

    def picture():
        return game.screen.image.convert("RGB")

    def require(ok, message):
        if not ok:
            raise RuntimeError(f"Frame {frame} · {message}")

    try:
        pad(100, inspect=False)
        for i, night in enumerate(nights):
            name = night.spec["name"]
            if ear:
                setting = night.spec.get("music", "auto")
                ear.start(name, setting, describe(setting, LIGHTS[night.spec["light"]]))
            if not i:
                pad(105)
                require(m[0xC500] == 0 and previous_view == SPECIAL, "Missing cover")
                title = picture()
                mark("title")
            start_frame = frame
            pad(3, "a")
            pad(32)
            require(m[0xC500] == 1 and m[0xC501] == i, "Could not start " + name)
            require(previous_view == night.start.frame, "Wrong starting direction")
            pose = night.start
            opening = picture()
            mark("start")
            if not i:
                first = opening
            turn = reward = None
            views = 0
            for j, (button, nxt) in enumerate(night.route):
                require(
                    COMMANDS[m[0xC50C]] == button, f"Wrong guide action on {name}, move {j + 1}"
                )
                require(night.target(pose) == m[0xC510], "Wrong line of sight")
                # Leave the prompt on screen before using the lamp.
                if button == "a":
                    pad(48)
                before = len(motion)
                pad(3, button)
                distance = TURN if button in ("left", "right") else maze.walk
                if button == "a":
                    pad(10)
                    reward = picture()
                    pad(27)
                else:
                    pad(distance - 2)
                    if button in ("left", "right") and turn is None:
                        turn = picture()
                    pad(distance + 2)
                if pose.mask != nxt.mask and reward is None:
                    reward = picture()
                observed = motion[before:]
                end = SPECIAL + 2 * i + 1 if night.won(nxt) else None
                expected = camera_path(maze, pose, button, nxt, end)
                require([v for v, _ in observed] == expected, "Unexpected camera path on " + button)
                require(
                    all(b[1] - a[1] == 2 for a, b in itertools.pairwise(observed)),
                    f"Camera cadence {name} move {j} {button}: {observed}, late={m[0xC514]}",
                )
                views += len(observed)
                actual = tuple(m[0xC502:0xC505])
                require(
                    actual == (nxt.cell, nxt.direction, nxt.mask), f"Move {j + 1} missed its target"
                )
                if not night.won(nxt):
                    mark("path")
                pose = nxt
            require(
                m[0xC500] == 2 and m[0xC506] == night.count and m[0xC505] == len(night.route),
                "Could not collect every moth and reach the arch",
            )
            pad(240 if i + 1 == len(nights) else 100)
            finish = picture()
            mark("win")
            for k, photo in enumerate(
                (opening, turn or reward or opening, reward or opening, finish)
            ):
                images.paste(photo, (160 * k, 144 * i))
            reports.append(
                {
                    "name": name,
                    "par": len(night.route),
                    "moths": night.count,
                    "states": night.states,
                    "start": start_frame,
                    "frames": frame - start_frame,
                    "motion_views": views,
                    "actions": [b for b, _ in night.route],
                }
            )
        report = {
            "sha256": sha256(rom).hexdigest(),
            "frames": frame,
            "checks": len(checks),
            "pixel_frames": display.checked,
            "peak_objects_per_line": display.peak_objects,
            "views": maze.frames,
            "turn": TURN,
            "walk": maze.walk,
            "nights": reports,
        }
        if folder:
            ear.save(folder)
            images.save(folder / "play.png")
            title.save(folder / "title.png")
            first.save(folder / "screen.png")
            finish.save(folder / "ending.png")
            for filename, payload in (
                ("inputs", inputs),
                ("checkpoints", checks),
                ("verified", report),
            ):
                (folder / (filename + ".json")).write_text(json.dumps(payload, indent=2) + "\n")
        return report
    finally:
        game.stop(False)

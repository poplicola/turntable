"""Controller-only campaign smoke test, contact sheet and reproducible replay."""

import json
from io import BytesIO
from pathlib import Path
from hashlib import sha256
from PIL import Image
from orbit128 import world
from navigator import turns, COMPASS
from islands import inspect_campaign, verify_header


class Tester:
    def __init__(self, path, monitor=False):
        from pyboy import PyBoy

        self.gb = PyBoy(
            str(path),
            window="null",
            ram_file=BytesIO(bytes([255]) * 8192),
            sound_emulated=monitor,
            sound_sample_rate=48000,
        )
        self.gb.set_emulation_speed(0)
        self.ear = None
        if monitor:
            from soundcheck import Monitor

            self.ear = Monitor(self.gb)
        self.m = self.gb.memory
        self.frames = 0
        self.keys = set()
        self.log = []
        self.images = []
        self.shots = []

    def act(self, n, buttons=""):
        held = set(buttons.split())
        for k in sorted(self.keys - held):
            self.gb.button_release(k)
        for k in sorted(held - self.keys):
            self.gb.button_press(k)
        self.keys = held
        self.log.append(dict(buttons=buttons, frames=n))
        if self.ear:
            self.ear.tick(n)
        else:
            self.gb.tick(n, True)
        self.frames += n

    def tap(self, buttons, rest=13):
        self.act(4, buttons)
        self.act(rest)

    def expect(self, test, message):
        if not test:
            raise RuntimeError(
                f"{message} on frame {self.frames}, chapter {self.m[0xC51B] + 1}, cell {self.m[0xC501]}, scene {self.m[0xC500]}"
            )

    def snap(self, label):
        self.shots.append(
            dict(
                label=label,
                frame=self.frames,
                chapter=self.m[0xC51B] + 1,
                night=self.m[0xC539] == 1,
                sky=self.m[0xC539] == 2,
                state=list(self.m[0xC500:0xC504]),
            )
        )
        self.images.append(self.gb.screen.image.convert("RGB"))

    def face(self, q):
        for key in turns(self.m[0xC502] // 32, q):
            self.tap(key, 38)
        self.expect(self.m[0xC502] == 32 * q, "Camera failed to reach a compass stop")

    def storm(self, trial=None):
        m = self.m
        self.tap("b a", 30)
        self.snap("launch")
        self.expect(m[0xC510], "Launch failed")
        for i in range(280):
            if m[0xC501] == m[0xC536] and not m[0xC537]:
                self.tap("a")
                return
            if m[0xC501] != m[0xC536] and m[0xC530] < 30:
                self.act(33, "a")
                self.act(3)
                continue
            alt = m[0xC537]
            if alt and alt != m[0xC50F]:
                self.tap("b up" if alt == 8 else "b down", 22)
                continue
            if trial and alt:
                ring = m[0xC503].bit_count()
                heading = COMPASS.index(trial["facing"][ring])
                if heading * 32 != m[0xC502]:
                    self.snap("align")
                    self.face(heading)
                    continue
            self.tap(self.direction())
            if i == 10:
                self.snap("rings")
        self.expect(False, "Storm timeout")

    def direction(self):
        key = {1: "right", 2: "left", 4: "up", 8: "down"}.get(self.m[0xC505])
        self.expect(key, "No guide direction")
        return key

    def duel(self):
        m = self.m
        self.act(28)
        self.snap("arena")
        self.tap("a", 2)
        for i in range(5):
            self.expect(m[0xC528] == 2, "Missed the attack window")
            self.face(m[0xC52B])
            if not i:
                self.snap("locked")
            self.tap("a", 48)
            if not m[0xC529]:
                self.act(56)
                return
        self.expect(False, "Duel timeout")

    def walk(self, w):
        m = self.m
        h = world.encoded_heights(w)
        for i in range(450):
            if m[0xC500] != 1:
                break
            if m[0xC50D]:
                self.tap("a")
                continue
            if m[0xC528]:
                self.duel()
                break
            if m[0xC50E]:
                self.snap("signal")
                for c in w["frequency"]:
                    if c in COMPASS:
                        self.face(COMPASS.index(c))
                        self.tap("a")
                    else:
                        self.tap(c.lower())
                break
            origin = m[0xC501]
            d = (world.DIRECTIONS.index(self.direction()) - m[0xC502] // 32) % 4
            pos = origin + world.STEPS[d]
            if 4 <= h[pos] < 8:
                self.face(h[pos] - 4)
            if m[0xC53C] == 2:
                stops = world.cable(w)
                pos = stops[-1] if origin == stops[0] else stops[0]
                self.tap("a", 27)
                self.snap("cable")
                self.act(44)
            else:
                self.tap(self.direction())
            self.expect(m[0xC501] == pos or m[0xC528], "Guide stopped at a blocked step")
            if i == 5:
                self.snap("path")
            if (
                w.get("medal") == "land"
                and not m[0xC523]
                and m[0xC503].bit_count() >= w["cinema"]["flight"]
                and not m[0xC50D]
                and m[0xC500] == 1
            ):
                self.tap("b a", 30)
                self.snap("glide")
                self.expect(m[0xC510], "Flight medal needs an open launch tile")
                # Launch tiles can be unsafe to land on. Prefer the previous
                # tile, then the nearest safe point on the connected path.
                allowed = [i for i in range(225) if m[0xC700 + 992 + i] == 2]
                self.expect(allowed, "No reachable landing area")
                dest = (
                    pos
                    if pos in allowed
                    else origin
                    if origin in allowed
                    else min(
                        allowed,
                        key=lambda i: abs(pos % 15 - i % 15) + abs(pos // 15 - i // 15),
                    )
                )
                dx, dz = dest % 15 - pos % 15, dest // 15 - pos // 15
                for axis in [0 if dx > 0 else 2] * abs(dx) + [1 if dz > 0 else 3] * abs(dz):
                    self.tap(world.DIRECTIONS[(axis + m[0xC502] // 32) % 4])
                self.tap("a", 40)
                self.expect(not m[0xC510], "Failed to land")
        self.expect(m[0xC500] == 2, "Walk did not end in victory")

    def campaign(self, files, night, trials):
        self.act(205)
        m = self.m
        for n, p in enumerate(files + night + (files if trials else [])):
            run, i = divmod(n, len(files))
            w = world.load(p)
            self.expect(m[0xC539] == run and m[0xC51B] == i and not m[0xC500], "Expected title")
            if self.ear:
                from soundtrack import island_setting, island_theme, describe

                setting = island_setting(w, run, trials[i] if run == 2 else None)
                self.ear.start(
                    ("Day", "Night", "Sky")[run] + f" {i + 1} · " + w["title"],
                    setting,
                    describe(setting, island_theme(w, i, run)),
                )
            self.snap("title")
            self.tap("start", 32)
            if m[0xC500] == 4:
                self.snap("intro")
                self.tap("start", 30)
            self.expect(
                m[0xC500] == 1 and m[0xC501] == world.cells(w).index("@"),
                "Wrong starting cell",
            )
            self.snap("start")
            if run == 2:
                self.storm(trials[i])
            elif "storm" in w.get("encounter", {}):
                self.storm()
            else:
                self.walk(w)
            self.act(35)
            self.snap("win")
            self.expect(m[0xC500] == 2 and m[0xC520] == (2 << i) - 1, "Missing clear")
            print(
                ("Day", "Night", "Sky")[run],
                i + 1,
                w["title"],
                "cleared",
                self.frames,
                "frames",
                "medal" if m[0xC521] & (1 << i) else "",
                flush=True,
            )
            for j in range(3):
                self.tap("start", 56)
                if m[0xC500] != 2:
                    break
            self.snap("harbor" if i == len(files) - 1 else "map")
            if i == len(files) - 1:
                self.tap("a" if run == 0 and night or run == 1 and trials else "start", 92)
            else:
                self.act(136)
        self.expect(m[0xC500] == 0 and not m[0xC51B], "Could not return to title")

    def capture(self, folder):
        if not self.images:
            return
        sheet = Image.new("RGB", (800, 144 * ((len(self.images) + 4) // 5)))
        for i, shot in enumerate(self.images):
            sheet.paste(shot, (160 * (i % 5), 144 * (i // 5)))
        sheet.save(folder / "play.png")
        (folder / "inputs.json").write_text(json.dumps(self.log))
        (folder / "checkpoints.json").write_text(json.dumps(self.shots, indent=2))


def verify(path, maps, out):
    rom = Path(path).read_bytes()
    verify_header(rom)
    files = sorted(Path(maps).glob("*.json"))
    night, metrics = inspect_campaign(files)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    t = Tester(path, monitor=True)
    try:
        t.campaign(
            files,
            night,
            [item["course"] for item in metrics if item["voyage"] == "sky"],
        )
    except Exception:
        t.snap("failure")
        raise
    finally:
        t.gb.stop(False)
        t.capture(out)
    t.ear.save(out.parent)
    results = dict(
        sha256=sha256(rom).hexdigest(),
        frames=t.frames,
        missions=len(metrics),
        checks=len(t.shots),
    )
    (out / "verified.json").write_text(json.dumps(results, indent=2) + "\n")
    return results


if __name__ == "__main__":
    import sys

    print(verify(*sys.argv[1:]))

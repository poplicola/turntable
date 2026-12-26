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
    def __init__(self, path, monitor=False, *, save=None, partner=1, trade=True):
        from pyboy import PyBoy

        self.gb = PyBoy(
            BytesIO(path) if isinstance(path, (bytes, bytearray)) else str(path),
            window="null",
            ram_file=BytesIO(bytes([255]) * 8192 if save is None else save),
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
        self.partner = partner
        self.trade = trade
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

    def meet(self):
        """Use only the controller to answer a crew member or repel a dive."""
        m = self.m
        for _ in range(16):
            card = m[0xC542]
            if not card:
                return
            self.act(3)
            if card == 1:
                self.snap("meeting")
                self.tap("a")
            elif card == 2:
                self.snap("guides")
                self.tap("a" if self.partner == 1 else "b")
            elif card == 3:
                self.snap("route")
                self.expect(m[0xC545] == self.partner, "Wrong guide preview")
                self.tap("a")
            elif card == 4:
                self.snap("crew")
                self.tap("a", 22)
            elif card == 5:
                self.snap("trade")
                self.tap("a" if self.trade else "b", 22)
            elif card == 6:
                self.snap("foe")
                self.tap("a", 50)
            elif card == 7:
                self.act(6)
            elif card == 8:
                self.snap("dive")
                self.tap("b" if m[0xC548] == 1 else "up")
            elif card == 9:
                self.snap("counter")
                self.tap("a", 38)
            elif card == 10:
                self.act(26)
            else:
                self.expect(False, f"Unexpected quest result {card}")
        self.expect(False, "Quest did not release controls")

    def duel(self):
        m = self.m
        self.act(28)
        self.snap("arena")
        self.tap("a", 2)
        for i in range(5):
            if m[0xC528] == 9:
                self.snap("fire")
                self.tap("b", 26)
            self.expect(m[0xC528] == 2, "Missed the attack window")
            self.face(m[0xC52B])
            if not i:
                self.snap("locked")
            self.tap("a", 48)
            if not m[0xC529]:
                self.act(56)
                return
        self.expect(False, "Duel timeout")

    def glide(self, origin):
        m = self.m
        pos = m[0xC501]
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
        # On a relaxed route, demonstrate a real crossing if the next bank
        # is in sight. Use only landing points connected to the exit.
        if pos == dest and not m[0xC700 + 605] and not m[0xC700 + 1240]:
            for delta in world.STEPS:
                if m[0xC700 + 992 + pos + delta]:
                    continue
                for distance in range(2, 6):
                    candidate = pos + distance * delta
                    if not 0 <= candidate < 225 or (
                        abs(delta) == 1 and candidate // 15 != pos // 15
                    ):
                        break
                    if candidate in allowed:
                        dest = candidate
                        break
                if dest != pos:
                    break
        dx, dz = dest % 15 - pos % 15, dest // 15 - pos // 15
        for axis in [0 if dx > 0 else 2] * abs(dx) + [1 if dz > 0 else 3] * abs(dz):
            self.tap(world.DIRECTIONS[(axis + m[0xC502] // 32) % 4])
        self.tap("a", 40)
        self.expect(not m[0xC510], "Failed to land")

    def walk(self, w=None):
        m = self.m
        # A standalone ROM has the same stepping information in the
        # active day record. Source verification checks the JSON itself.
        if w is None:
            h = m[0xC700 + 38 : 0xC700 + 263]
            frequency = bytes(m[0xC700 + 607 : 0xC700 + 613]).split(b"\0")[0].decode("ascii")
            stops = m[0xC700 + 1274 : 0xC700 + 1276]
            flight = m[0xC700 + 991] if m[0xC700 + 1234] == 1 else None
        else:
            h = world.encoded_heights(w)
            frequency = w["frequency"]
            stops = world.cable(w)
            flight = w["cinema"]["flight"] if w.get("medal") == "land" else None
        for i in range(450):
            if m[0xC500] != 1:
                break
            if m[0xC542]:
                self.meet()
                continue
            if m[0xC50D]:
                self.tap("a")
                continue
            if m[0xC528]:
                self.duel()
                break
            if m[0xC50E]:
                self.snap("signal")
                for c in frequency:
                    if c in COMPASS:
                        self.face(COMPASS.index(c))
                        self.tap("a")
                    else:
                        self.tap(c.lower())
                break
            origin = m[0xC501]
            d = (world.DIRECTIONS.index(self.direction()) - m[0xC502] // 32) % 4
            pos = origin + world.STEPS[d]
            # Bridges and water can be walked across but not flown from.
            # Launch before leaving the last legal square on the route.
            if (
                flight is not None
                and not m[0xC523]
                and m[0xC503].bit_count() >= flight
                and m[0xC700 + 992 + origin] == 2
                and not m[0xC700 + 992 + pos]
            ):
                self.glide(origin)
                continue
            if 4 <= h[pos] < 8:
                self.face(h[pos] - 4)
            if m[0xC53C] == 2:
                pos = stops[-1] if origin == stops[0] else stops[0]
                self.tap("a", 27)
                self.snap("cable")
                self.act(44)
            else:
                self.tap(self.direction())
            self.expect(m[0xC501] == pos or m[0xC528], "Guide stopped at a blocked step")
            if m[0xC500] == 1 and m[0xC542]:
                self.meet()
            if i == 5:
                self.snap("path")
            if (
                flight is not None
                and not m[0xC523]
                and m[0xC503].bit_count() >= flight
                and not m[0xC50D]
                and m[0xC500] == 1
            ):
                # A pickup can allow launch even when it forbids landing.
                if m[0xC700 + 992 + m[0xC501]]:
                    self.glide(origin)
        self.expect(m[0xC500] == 2, "Walk did not end in victory")

    def campaign(self, files, night, trials, *, quest=None):
        self.act(205)
        m = self.m
        day = files if not quest else [files[j - 1] for j in quest["routes"][self.partner - 1]]
        for n, p in enumerate(day + night + (files if trials else [])):
            run, slot = divmod(n, len(files))
            i = files.index(p) if not run else slot
            if not slot:
                expected = 0
            expected |= 1 << i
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
            if quest and run == 0:
                self.expect(m[0xC544], "Quest was not installed")
                if slot:
                    self.tap("start", 23)
                    self.tap("right", 34)
                    self.expect(m[0xC546] and m[0xC500] == 3, "Bag did not open")
                    self.snap("bag")
                    self.tap("b", 21)
            if run == 2:
                self.storm(trials[i])
            elif "storm" in w.get("encounter", {}):
                self.storm()
            else:
                self.walk(w)
            self.act(35)
            if quest and run == 0:
                self.expect(m[0xC542] == 13 and m[0xC581] == expected, "Missing cargo")
                self.expect(m[0xC580] == self.partner, "Guide selection was lost")
                self.snap("gift")
                self.tap("a", 35)
            self.snap("win")
            self.expect(m[0xC500] == 2 and m[0xC520] == expected, "Missing clear")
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
    from quest import read

    story = read(maps)
    t = Tester(path, monitor=True)
    try:
        t.campaign(
            files,
            night,
            [item["course"] for item in metrics if item["voyage"] == "sky"],
            quest=story,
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
    if story:
        alternate = out / "alternate"
        alternate.mkdir()
        second = Tester(path, partner=2, trade=False)
        try:
            second.campaign(files, [], [], quest=story)
            results["alternate"] = dict(
                partner=story["partners"][1],
                islands=story["routes"][1],
                frames=second.frames,
                checks=len(second.shots),
            )
        except Exception:
            second.snap("failure")
            raise
        finally:
            second.gb.stop(False)
            second.capture(alternate)
    (out / "verified.json").write_text(json.dumps(results, indent=2) + "\n")
    return results


if __name__ == "__main__":
    import sys

    print(verify(*sys.argv[1:]))

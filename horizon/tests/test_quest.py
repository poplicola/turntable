"""Connected campaigns. All game actions go through a controller.

Run with python -m unittest discover -s tests -p test_quest.py. A battery
is exported by PyBoy itself, then opened by a fresh emulator instance.
"""

from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import islands
import maker
import quest
import quest_art
from orbit128 import world
from verify import Tester as Pad

ROOT = Path(__file__).resolve().parents[1]
PAGE = 0xC542
PATH = 0xC580
GIFTS = PATH + 1
TRADED = PATH + 4
WARDS = PATH + 5
PIN = PATH + 6
CHAPTER = 0xC51B
PLAYER = 0xC501
FOUND = 0xC503
BATTLE = 0xC528
HEARTS = 0xC52A
REFUGE = 0xC518
SHIELD = 0xC547
DETOUR = 0xC54A
GUARD_SPENT = 0xC54B


def enter(t):
    t.tap("start", 32)
    if t.m[0xC500] == 4:
        t.tap("start", 32)
    t.expect(t.m[0xC500] == 1, "Did not enter the island")


def guide(t, expected):
    for _ in range(40):
        if t.m[PAGE]:
            break
        t.act(12, "a")
    t.act(10)
    t.expect(t.m[PAGE] == expected, f"Expected interaction {expected}")


def leave(t):
    t.tap("start", 20)
    t.tap("select")
    t.tap("a", 95)
    t.expect(t.m[0xC500] == 0, "Cannot return to the cover")


def sail(t):
    t.expect(t.m[0xC500] == 2 and t.m[PAGE] == 13, "Missing gift")
    t.tap("a", 35)
    t.tap("start", 56)
    t.act(136)
    t.expect(t.m[0xC500] == 0, "Cannot sail to the next title")


class QuestFormat(unittest.TestCase):
    def test_all_campaign_sizes(self):
        with TemporaryDirectory() as temp:
            for n in range(2, 6):
                with self.subTest(islands=n):
                    folder = Path(temp) / str(n)
                    maker.make(folder, 855 + n, "HARBOR", n)
                    quest.dress(folder)
                    boards = sorted(folder.glob("*.json"))
                    _, rows = islands.inspect_campaign(boards)
                    self.assertEqual(len(rows), n * 3)
                    self.assertIn("quest", rows[0])
                    self.assertNotIn("quest", rows[n])
                    packed = quest.encode(quest.read(folder), [world.load(p) for p in boards])
                    self.assertEqual(len(packed), 1101)
                    self.assertEqual(packed[0], 1)
                    self.assertEqual(packed[1:1 + n], bytes(range(n)))
                    if n >= 4:
                        self.assertEqual(list(packed[6:9]), [0, 2, 1])

    def test_malformed_story(self):
        files = sorted((ROOT / "islands").glob("*.json"))
        maps = [world.load(p) for p in files]
        original = quest.default(maps)
        for key, value in (
            ("routes", [[1, 2, 2, 4, 5], [1, 2, 3, 4, 5]]),
            ("routes", [[True, 2, 3, 4, 5], [1, 2, 3, 4, 5]]),
            ("partners", ["LARK", "LARK"]),
            ("partners", ["LARK", "ROOK!"]),
            ("hook", ["H" * 21, "A"]),
            ("stops", original["stops"][1:]),
            ("mistake", 0),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                quest.encode({**original, key: value}, maps)
        for key, value in (
            ("actor", "unknown"),
            ("enemy", "bad"),
            ("gift", original["stops"][1]["gift"]),
            ("talk", [["SHORT"]]),
            ("thanks", [["A", "B"], ["A", "B6"]]),
        ):
            spec = deepcopy(original)
            spec["stops"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                quest.encode(spec, maps)
        spec = deepcopy(original)
        spec["stops"][3]["enemy"] = "claw"
        with self.assertRaisesRegex(ValueError, "walking pickups"):
            quest.encode(spec, maps)

    def test_expand_preserves_edits_and_old_files(self):
        with TemporaryDirectory() as temp:
            maps = Path(temp) / "source"
            maker.make(maps, 17, "TEST", 2)
            story = quest.attach(maps)
            spec = quest.read(maps)
            spec["stops"][1]["npc"] = "VEGA"
            spec["hook"] = ["A NEW CALL", "A LONG VOYAGE"]
            story.write_text(json.dumps(spec))
            before = story.read_bytes()
            with self.assertRaises(FileExistsError):
                quest.attach(maps)
            grown = maker.expand(maps, Path(temp) / "expanded", 855, 5)
            self.assertEqual(before, story.read_bytes())
            result = quest.read(grown)
            self.assertEqual(result["hook"], spec["hook"])
            self.assertEqual(result["stops"][-1], spec["stops"][-1])
            self.assertEqual(result["routes"][1], [1, 3, 2, 4, 5])

    def test_sprite_sheet(self):
        self.assertEqual((ROOT / "runtime/quest_tiles.h").read_text(), quest_art.header())


class Battery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        storage = TemporaryDirectory()
        cls.addClassCleanup(storage.cleanup)
        folder = Path(storage.name)
        maps = folder / "maps"
        maker.make(maps, 707, "KITEFALL", 4)
        quest.dress(maps)
        cls.files = sorted(maps.glob("*.json"))
        cls.spec = quest.read(maps)
        cls.worlds = [world.load(f) for f in cls.files]
        cls.rom = bytes(islands.build(cls.files, ROOT / "island-runtime.json", folder / "cache"))
        cls.cache = folder / "cache"
        cls.maps = maps

    def boot(self, save=None, rom=None, **options):
        pad = Pad(rom or self.rom, save=save, **options)
        pad.closed = False
        self.addCleanup(lambda: None if pad.closed else pad.gb.stop(False))
        pad.act(210)
        self.assertEqual(pad.m[0xC544], 1)
        return pad

    def battery(self, pad):
        data = BytesIO()
        pad.gb.stop(ram_file=data)
        pad.closed = True
        self.assertEqual(len(data.getvalue()), 8192)
        return data.getvalue()

    def first(self, partner=1):
        pad = self.boot(partner=partner)
        enter(pad)
        guide(pad, 1)
        pad.meet()
        self.assertEqual(pad.m[PATH], partner)
        self.assertEqual(pad.m[FOUND], 1)
        return pad

    def through_two(self):
        pad = self.boot()
        for i in range(2):
            enter(pad)
            pad.walk(self.worlds[i])
            sail(pad)
        self.assertEqual(pad.m[GIFTS], 3)
        self.assertEqual(pad.m[TRADED], 1)
        self.assertEqual(pad.m[WARDS], 1)
        return pad

    def test_locked_title_and_chart_then_preview_cancel(self):
        t = self.boot()
        t.tap("left", 96)
        self.assertEqual(t.m[CHAPTER], 3)
        t.tap("start", 96)
        self.assertEqual(t.m[CHAPTER], 0)
        self.assertEqual(t.m[0xC500], 0)
        t.tap("select", 55)
        t.tap("right", 35)
        t.tap("a", 95)
        self.assertEqual(t.m[CHAPTER], 0)
        enter(t)
        guide(t, 1)
        t.tap("a")
        t.tap("b")
        self.assertEqual(t.m[PAGE], 3)
        self.assertEqual(t.m[PATH], 0)
        t.tap("b")
        self.assertEqual(t.m[PAGE], 2)
        t.meet()
        self.assertEqual(t.m[PATH], 1)

    def test_real_checkpoint_torn_writes_and_erase(self):
        t = self.first(2)
        cell = t.m[PLAYER]
        raw = self.battery(t)
        self.assertEqual(raw[:0x1F00], bytes([255]) * 0x1F00)
        self.assertEqual(raw[0x1F80:], bytes([255]) * 128)
        for offset in (0, 64):
            for index in (0, 16):
                damaged = bytearray(raw)
                damaged[0x1F00 + offset + index] ^= 1
                u = self.boot(bytes(damaged))
                self.assertEqual((u.m[PATH], u.m[PLAYER], u.m[FOUND]), (2, cell, 1))
        damaged[0x1F00] ^= 1
        u = self.boot(bytes(damaged))
        self.assertEqual((u.m[PATH], u.m[FOUND]), (0, 0))
        v = self.boot(raw)
        v.tap("select", 55)
        v.tap("select")
        v.tap("a")
        v.act(30, "a start")
        v.act(12)
        v.tap("b")
        v.tap("b")
        self.assertEqual(self.battery(v), raw)
        v = self.boot(raw)
        v.tap("select", 55)
        v.tap("select")
        v.tap("a")
        v.act(92, "a start")
        v.act(85)
        blank = self.boot(self.battery(v))
        self.assertEqual((blank.m[PATH], blank.m[FOUND]), (0, 0))

    def test_wrong_campaign_cannot_reuse_checkpoint(self):
        raw = self.battery(self.first())
        story = self.maps / quest.BOOK
        before = story.read_bytes()
        try:
            spec = deepcopy(self.spec)
            spec["stops"][0]["npc"] = "MIRI"
            story.write_text(json.dumps(spec))
            rom = islands.build(self.files, ROOT / "island-runtime.json", self.cache)
            t = self.boot(raw, rom)
            self.assertFalse(t.m[FOUND] or t.m[PATH])
        finally:
            story.write_bytes(before)

    def test_enemy_loss_retreat_and_counter(self):
        t = self.first()
        safe = t.m[PLAYER]
        guide(t, 6)
        t.tap("a", 180)
        self.assertEqual(t.m[PAGE], 11)
        t.tap("b")
        self.assertEqual((t.m[PAGE], t.m[PLAYER], t.m[FOUND]), (0, safe, 1))
        guide(t, 6)
        t.meet()
        self.assertEqual(t.m[FOUND], 3)

    def test_rook_free_block_survives_a_reboot(self):
        t = self.first(2)
        guide(t, 6)
        t.tap("a", 180)
        # A free block gives an untimed counter. Waiting alone can never win.
        self.assertEqual((t.m[PAGE], t.m[FOUND], t.m[SHIELD]), (12, 1, 0))
        t.act(240)
        self.assertEqual((t.m[PAGE], t.m[FOUND]), (12, 1))
        t.tap("a", 42)
        self.assertEqual((t.m[PAGE], t.m[FOUND], t.m[SHIELD]), (0, 3, 0))
        u = self.boot(self.battery(t))
        self.assertEqual((u.m[FOUND], u.m[0xC547]), (3, 0))
        enter(u)
        u.walk(self.worlds[0])
        sail(u)
        self.assertEqual(u.m[CHAPTER], 2)

    def test_return_quest_unlocks_permanent_flight(self):
        t = self.boot(self.battery(self.through_two()))
        self.assertEqual((t.m[CHAPTER], t.m[GIFTS], t.m[TRADED], t.m[WARDS]), (2, 3, 1, 1))
        t.tap("left", 94)
        enter(t)
        t.tap("b a", 32)
        self.assertFalse(t.m[0xC510])
        leave(t)
        t.tap("left", 94)
        enter(t)
        guide(t, 14)
        t.tap("a")
        self.assertEqual(t.m[PAGE], 15)
        t.tap("a", 26)
        u = self.boot(self.battery(t))
        self.assertEqual((u.m[PIN], u.m[TRADED]), (1, 3))
        u.tap("left", 94)
        enter(u)
        u.tap("b a", 32)
        self.assertTrue(u.m[0xC510])

    def test_storm_resume_and_ward_spent_at_boss(self):
        t = self.through_two()
        enter(t)
        t.tap("b a", 30)
        for _ in range(60):
            if t.m[FOUND]:
                break
            if t.m[0xC537] != t.m[0xC50F]:
                t.tap("b up" if t.m[0xC537] == 8 else "b down", 26)
            else:
                t.tap(t.direction())
        self.assertEqual(t.m[FOUND], 1)
        t = self.boot(self.battery(t))
        self.assertEqual((t.m[CHAPTER], t.m[FOUND]), (2, 1))
        enter(t)
        t.storm()
        t.act(35)
        sail(t)
        enter(t)

        class InArena(Exception):
            pass

        def pause_on_arrival():
            raise InArena

        t.duel = pause_on_arrival
        with self.assertRaises(InArena):
            t.walk(self.worlds[3])
        t.act(30)
        self.assertEqual(t.m[BATTLE], 1)
        self.assertEqual(t.m[WARDS], 2)
        t.tap("a")
        for _ in range(400):
            if t.m[WARDS] < 2:
                break
            t.act(1)
        t.act(20)
        self.assertEqual(t.m[WARDS], 1)
        u = self.boot(self.battery(t))
        self.assertEqual(u.m[WARDS], 1)
        self.assertIn(u.m[PLAYER], world.targets(self.worlds[3])[:-1])
        enter(u)
        u.walk(self.worlds[3])
        self.assertEqual((u.m[GIFTS], u.m[0xC520]), (15, 15))

    def test_plain_glider_lesson_accepts_hold_tap_or_launch(self):
        # A campaign without quest data still gets the same walking controls.
        with TemporaryDirectory() as temp:
            files = []
            for src in self.files:
                dst = Path(temp) / src.name
                doc = json.loads(src.read_text())
                if not files:
                    doc["story"]["signals"] = [["GLIDER READY", "B AND A TO LAUNCH"]]
                dst.write_text(json.dumps(doc))
                files.append(dst)
            rom = bytes(islands.build(files, ROOT / "island-runtime.json", self.cache))

        for mode in ("tap", "hold", "launch"):
            with self.subTest(mode=mode):
                pad = Pad(rom)
                self.addCleanup(pad.gb.stop, False)
                pad.act(205)
                self.assertEqual(pad.m[0xC544], 0)
                enter(pad)
                for _ in range(240):
                    if pad.m[0xC50D]:
                        break
                    pad.act(1, "a")
                pad.act(12)
                self.assertEqual(pad.m[0xC50D], 1)
                cell = pad.m[PLAYER]
                if mode == "hold":
                    pad.act(45, "a")
                    self.assertNotEqual(pad.m[PLAYER], cell)
                elif mode == "launch":
                    pad.tap("b a", 30)
                    self.assertTrue(pad.m[0xC510])
                else:
                    pad.tap("a")
                    self.assertEqual(pad.m[PLAYER], cell)
                self.assertEqual(pad.m[0xC50D], 0)

    def test_spent_block_and_safe_retreat_survive_power_loss(self):
        t = self.first(2)
        safe = t.m[PLAYER]
        guide(t, 6)
        t.tap("a", 170)
        self.assertEqual(t.m[PAGE], 12)
        u = self.boot(self.battery(t))
        self.assertEqual((u.m[PLAYER], u.m[FOUND], u.m[SHIELD]), (safe, 1, 0))
        enter(u)
        guide(u, 6)
        u.tap("a", 170)
        self.assertEqual(u.m[PAGE], 11)
        u.tap("b", 30)
        self.assertEqual((u.m[PAGE], u.m[PLAYER], u.m[FOUND]), (0, safe, 1))
        guide(u, 6)
        u.meet()
        self.assertEqual(u.m[FOUND], 3)

    def day_finale(self, partner):
        t = self.boot(partner=partner)
        for _ in range(3):
            enter(t)
            w = self.worlds[t.m[CHAPTER]]
            if "storm" in w.get("encounter", {}):
                t.storm()
                t.act(35)
            else:
                t.walk(w)
            sail(t)
        self.assertEqual(t.m[CHAPTER], 3)
        enter(t)
        return t

    def approach(self, t, night=False):
        """Stop at the Wyrm after proving the sprite marks a reachable tile."""
        class InArena(Exception):
            pass

        m = t.m
        tap = t.tap
        duel = t.duel
        steps = []
        if night:
            tap("select")

        def follow(keys, rest=13):
            marker = m[DETOUR]
            if not marker or keys not in world.DIRECTIONS:
                return tap(keys, rest)
            # Take one wrong step into the cliff on the foreshortened view.
            if not night and m[PLAYER] == 102 and m[0xC502] == 96:
                tap("up", 28)
                self.assertEqual((m[PLAYER], m[DETOUR]), (102, 87))
            # Check actual shadow OAM. Two poses occupy 124 and 126 in bank 1.
            pin = any(
                m[i + 2] in (124, 126) and m[i + 3] in (9, 11)
                and 0 < m[i] < 144 and 0 < m[i + 1] < 168
                for i in range(0xC000, 0xC030, 4)
            )
            self.assertTrue(pin, f"Missing marker over {marker}")
            steps.append((m[PLAYER], marker))
            tap(keys, rest)
            self.assertEqual(m[PLAYER], marker)

        def halt():
            raise InArena

        t.tap = follow
        t.duel = halt
        try:
            with self.assertRaises(InArena):
                t.walk()
        finally:
            t.tap, t.duel = tap, duel
        self.assertIn((141, 126) if night else (102, 87), steps)
        t.act(24)
        self.assertEqual(m[BATTLE], 1)

    def await_phase(self, t, phase, limit=450):
        for _ in range(limit):
            if t.m[BATTLE] == phase:
                return
            t.act(1)
        self.fail(f"Expected battle phase {phase}, saw {t.m[BATTLE]}")

    def shoot(self, t):
        self.await_phase(t, 2)
        t.face(t.m[0xC52B])
        t.tap("a", 48)
        self.assertEqual(t.m[BATTLE], 9)

    def lose_and_leave(self, t):
        self.await_phase(t, 7, 1800)
        self.assertEqual(t.m[HEARTS], 0)
        t.act(30)
        t.tap("a", 20)
        self.assertEqual((t.m[BATTLE], t.m[HEARTS]), (2, 3))
        self.await_phase(t, 7, 1800)
        before = t.m[FOUND]
        t.tap("b", 30)
        self.assertEqual((t.m[BATTLE], t.m[PLAYER], t.m[FOUND]), (0, t.m[REFUGE], before))
        t.walk()
        t.act(36)
        self.assertEqual((t.m[0xC500], t.m[HEARTS]), (2, 3))

    def test_missed_waves_cost_hearts_until_an_active_block(self):
        for partner in (1, 2):
            with self.subTest(guide=partner):
                t = self.day_finale(partner)
                self.approach(t)
                t.tap("a", 4)
                self.shoot(t)
                self.await_phase(t, 10)
                wards = t.m[WARDS]
                self.assertGreater(wards, 0)
                self.assertEqual((t.m[HEARTS], t.m[GUARD_SPENT]), (3, 1))
                self.shoot(t)
                self.await_phase(t, 6)
                self.assertEqual((t.m[HEARTS], t.m[WARDS]), (2, wards))
                self.shoot(t)
                t.tap("b", 8)
                self.assertEqual(t.m[GUARD_SPENT], 0)
                self.await_phase(t, 2)
                self.await_phase(t, 10)
                self.assertEqual((t.m[HEARTS], t.m[WARDS]), (2, wards - 1))
                self.lose_and_leave(t)

    def test_night_route_does_not_spend_day_wards(self):
        t = self.day_finale(1)
        t.walk()
        t.act(35)
        wards = t.m[WARDS]
        self.assertGreater(wards, 0)
        t.tap("a", 35)
        t.tap("start", 56)
        t.tap("a", 92)
        self.assertEqual((t.m[0xC539], t.m[CHAPTER]), (1, 0))
        t.tap("left", 95)
        enter(t)
        self.approach(t, night=True)
        t.tap("a", 6)
        self.lose_and_leave(t)
        self.assertEqual(t.m[WARDS], wards)

    def test_camera_earns_its_own_unlock_for_a_locked_island(self):
        import cadence

        with TemporaryDirectory() as temp:
            folder = Path(temp)
            rom = folder / "camera.gbc"
            rom.write_bytes(self.rom)
            report = cadence.measure(rom, folder, island=2)
            self.assertIn("day_unlock", report)
            self.assertEqual(report["verified_views"], 384)
            self.assertFalse(rom.with_suffix(".ram").exists())

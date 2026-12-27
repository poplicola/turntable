"""Regression tests for route-specific terrain data and live cartridge changes."""

import json
import unittest
from copy import deepcopy
from io import BytesIO

import numpy as np
from pyboy import PyBoy

from firmament import build, land, routes, world
from firmament.display import Display
from firmament.replay import play


def demo():
    spec = routes.generate("77", "NORTH PASS", world_seed=317)
    for route in spec["routes"]:
        route["gates"] = route["gates"][:3]
        route["need"] = 2
    spec["routes"][0]["world"].update(
        path=[0, 22, 10, -16, -30, -24, -6, 18] * 2,
        ridge=[3, 4, 6, 12, 10, 6, 3, 5] * 4,
        landmarks="stamp",
        stamp=[0, 66, 102, 126, 255, 60, 24, 0],
    )
    for route in spec["routes"]:
        world.fit_rings(route)
    return spec


class Drawing(unittest.TestCase):
    def test_seeds_and_drawings_are_independent(self):
        self.assertNotIn("world", routes.generate()["routes"][0])
        first = routes.generate(world_seed=42)
        self.assertEqual(first, routes.generate(world_seed=42))
        self.assertEqual(first, json.loads(json.dumps(first)))
        first["routes"][0]["world"]["stamp"][0] = 255
        self.assertNotEqual(first, routes.generate(world_seed=42))
        for seed in (-1, 65536, True, "42"):
            with self.assertRaisesRegex(ValueError, "seed"):
                routes.generate(world_seed=seed)
        for seed in (0, 1, 42, 65535):
            for light in routes.LIGHTS:
                row = world.profile({"seed": seed}, light)
                world.check(row, "Test")
                self.assertEqual(world.ridge(row).shape, (16, 256))
                self.assertEqual(len(world.sprites(row["stamp"])), 384)

    def test_reject_unknown_or_out_of_bounds_edits(self):
        bad = [
            ("path", [0] * 15), ("path", [33] * 16), ("path", [-33] * 16),
            ("ridge", [2] * 31), ("ridge", [17] * 32), ("stamp", [256] * 8),
            ("stamp", [False] * 8), ("glints", 4), ("width", 23), ("relief", 49),
            ("sky", "#ccc"), ("water", "#00ff0g"), ("turn", 1.5), ("towers", "none"),
            ("landmarks", "star"), ("shape", 0), ("trees", 9), ("seed", True),
        ]
        spec = demo()
        for key, value in bad:
            with self.subTest(key=key):
                spec["routes"][1]["world"] = {"seed": 1, key: value}
                with self.assertRaisesRegex(ValueError, "Route 2 landscape"):
                    routes.check(spec)
        for invalid in (None, {}, 1, [], "sun"):
            spec["routes"][1]["world"] = invalid
            with self.assertRaisesRegex(ValueError, "Route 2 landscape"):
                routes.check(spec)

    def test_fit_samples_each_gate_at_its_world_depth(self):
        spec = demo()
        for r in spec["routes"]:
            r["gates"] = [dict(r["gates"][j % 3]) for j in range(28)]
            heights = [g["height"] for g in r["gates"]]
            for speed in (3, 4, 5):
                r["speed"] = speed
                world.fit_rings(r)
                style = world.profile(r["world"], r["light"])
                for i, g in enumerate(r["gates"]):
                    self.assertEqual(g["height"], heights[i])
                    t = (340 + i * 256) / (speed * 10)
                    j, f = int(t), t % 1
                    center = 0
                    for side in (-1, 1):
                        for k, weight in [(j, 1-f), (j+1, f)]:
                            edge = world.shore(style["seed"], style["width"], style["path"], k % 16, side)
                            center += weight * edge / 2
                    self.assertLessEqual(abs(g["x"] - center), 0.500001)
                routes.check(spec)

    def test_closed_loops_at_extreme_shapes(self):
        course = [-32, 32] * 8
        for speed in (3, 4, 5):
            for shape in world.SHAPES:
                scene = world.Terrain(speed, 65535, shape, 24, course, 48, 3)
                np.testing.assert_array_equal(scene.view(0), scene.view(160))
                np.testing.assert_array_equal(scene.view(159), scene.view(319))

    def test_precise_tiles_favor_the_visible_camera(self):
        # 16 moderately wrong offscreen tiles compete with a slightly
        # better match beneath the plane. Give it the last custom cell.
        patterns = np.zeros((320, 8, 8), np.uint8)
        patterns[[row * 32 + col for row in range(8) for col in (0, 31)], :2] = 1
        middle = 5 * 32 + 16
        patterns[middle, 0] = 1
        ids = np.zeros(320, np.int32)
        book = np.zeros((240, 8, 8), np.uint8)
        page, = land.compress(patterns, ids, book, ids.copy(), ids.copy())
        self.assertEqual(len(page), 896)
        self.assertEqual(page[middle] ^ 128, 240)
        self.assertEqual(page[640:656], land.encode(patterns[middle]))

    def test_river_reflections_stay_out_of_the_distant_approach(self):
        for shape in world.SHAPES:
            scene = world.Terrain(4, 65535, shape, 68, [-32, 32] * 8, 32, 3)
            water = np.empty((80, 256), np.uint8)
            for frame in range(0, 160, 5):
                scene.sea(water, frame * 4)
                self.assertTrue((water[:35] < 3).all())
                self.assertTrue((water[35:] == 3).any())
            scene.glints = 0
            scene.sea(water, 0)
            self.assertFalse((water == 3).any())

    def test_stock_slots_remain_available(self):
        original = routes.generate()["routes"]
        for mask in range(8):
            selected = [deepcopy(r) for i, r in enumerate(original) if mask & 1 << i]
            assigned = [world.SLOTS[i] for i in range(3) if mask & 1 << i]
            for j in range(6 - len(selected)):
                selected.append({**original[j % 3], "world": {"seed": j}})
            slots = [bank for _, bank, _ in world.assignment(selected)]
            self.assertEqual(sorted(assigned + slots), list(world.SLOTS))


class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = demo()
        cls.small = build.cartridge(cls.spec)
        cls.spec4 = deepcopy(cls.spec)
        route = deepcopy(cls.spec4["routes"][0])
        route["world"].update(shape="isles", seed=1, stamp=[0] * 8)
        cls.spec4["routes"].append(route)
        cls.large = build.cartridge(cls.spec4)

    def test_bank_size_and_deduplication(self):
        build.validate(self.small)
        build.validate(self.large)
        self.assertEqual(len(self.small), 512 * 1024)
        self.assertEqual(len(self.large), 1024 * 1024)
        self.assertEqual(self.large[0x4415:0x4418], bytes((32, 0, 0)))
        cloned = deepcopy(self.spec)
        cloned["routes"].append(deepcopy(cloned["routes"][0]))
        packed = build.cartridge(cloned)
        self.assertEqual(len(packed), len(self.small))
        self.assertEqual(packed[0x4115], packed[0x4415])
        for i, r in enumerate(self.spec4["routes"]):
            at = 0x4180 + i * 256
            self.assertEqual(self.large[at:at+128], routes.encode(r)[128:])
        damaged = bytearray(self.small)
        damaged[0x4115] = 41
        with self.assertRaisesRegex(ValueError, "landscape"):
            build.validate(damaged)

    def test_color_and_stamp_edits_leave_geometry_intact(self):
        edit = deepcopy(self.spec)
        w = edit["routes"][0]["world"]
        w.update(water="#658bde", tower="#73a572", stamp=[170, 85] * 4)
        new = build.cartridge(edit)
        base = 3 * 16384
        ridge = base + 8 * 16384 + 0x3800
        self.assertEqual(new[base:ridge], self.small[base:ridge])
        self.assertNotEqual(new[ridge:ridge+1024], self.small[ridge:ridge+1024])
        self.assertNotEqual(new[ridge+1024:ridge+1112], self.small[ridge+1024:ridge+1112])
        self.assertNotEqual(new[ridge+1120:ridge+1504], self.small[ridge+1120:ridge+1504])
        self.assertEqual(new[0x64C0:0x64E8], self.small[0x64C0:0x64E8])

    def test_every_route_with_changed_terrain(self):
        records = play(self.large, self.spec4)
        self.assertEqual([r["rings"] for r in records], [3] * 4)
        self.assertLessEqual(max(r["peak_objects_per_line"] for r in records), 10)

    def test_quick_route_change_returns_title_art(self):
        gb = PyBoy(BytesIO(self.large), window="null", sound_emulated=False)
        self.addCleanup(gb.stop, False)
        gb.set_emulation_speed(0)
        gb.tick(155, True)
        m = gb.memory
        logo = bytes(m[1, 0x8680:0x8800])
        self.assertEqual(len(logo), 384)
        lcd = Display(self.large)

        def tap(button, n=3):
            gb.button(button, delay=1)
            for _ in range(n):
                expected = lcd.predict(m)
                gb.tick(1, True)
                lcd.check(expected, gb.screen.ndarray, gb.frame_count)
                self.assertEqual(m[0xC519], 0)

        for _ in range(4):
            tap("a", 6)
            self.assertEqual(m[0xC500], 1)
            if m[0xC507] == 0:
                self.assertNotEqual(bytes(m[1, 0x8680:0x8800]), logo)
            tap("start")
            tap("b")
            self.assertEqual(m[0xC500], 0)
            self.assertEqual(bytes(m[1, 0x8680:0x8800]), logo)
            tap("right")


if __name__ == "__main__":
    unittest.main()

"""Check field geometry, route contrast and all ground headings in Mosswater."""

import unittest
from pathlib import Path

import numpy as np

from bank import bake, key
from islands import check_pair, fine_key, frame
from navigator import audit
from orbit128 import highlands, pack, render, world
from orbit128.refit import ground_points

ROOT = Path(__file__).resolve().parents[1]


class Highlands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps = [
            world.load(ROOT / "mosswater" / f"{index}.json") for index in (1, 2)
        ]

    def test_slope_anchors_and_paths(self):
        for scene in self.maps:
            grid, heights = tuple(scene["map"]), tuple(scene["heights"])
            data = grid, heights, scene["theme"]
            field, inks = highlands.surface(*data)
            _, _, levels, cells = render._coordinates(*data, highlands=True)
            self.assertGreater(field.max(), 420)
            # The samples have grassy slopes, with no abrupt one-tile walls.
            for axis in (0, 1):
                self.assertLess(np.abs(np.diff(field, axis=axis)).max(), 48)
            for x, z, tile in cells:
                v, u = z * 24 + 12, x * 24 + 12
                if tile == "+":
                    self.assertEqual(levels[z * 15 + x], 0)
                    continue
                self.assertEqual(levels[z * 15 + x] * 256, field[v, u])
                self.assertNotEqual(inks[v, u], 255)
                if tile == "=":
                    self.assertEqual(inks[v, u], render._PATH)
            route = audit(scene)
            self.assertEqual(route["pickups"], 3)
            self.assertEqual(route["quarter_turns"], 1)

    def test_full_turn(self):
        for scene in self.maps:
            spots = ground_points(scene)
            first, first_xy = render.indexed_render(scene, 0)
            for angle in range(1, 129):
                picture, xy = render.indexed_render(scene, angle)
                anchors = xy[spots]
                # Leave room for the whole 16x16 hero and HUD.
                self.assertTrue(np.all(anchors >= (8, 16)))
                self.assertTrue(np.all(anchors <= (248, 218)))
            np.testing.assert_array_equal(picture, first)
            np.testing.assert_array_equal(xy, first_xy)

    def test_climbing_keeps_the_walk_moving_forward(self):
        # Check each traversable edge with the camera looking straight
        # along it. A ridge must not reverse a forward step on the LCD.
        for scene in self.maps:
            marks = world.cells(scene)
            levels = "".join(scene["heights"])
            locks = {15 * b["z"] + b["x"]: b["bearing"] for b in scene["bridges"]}
            for q, step in enumerate((15, 1, -15, -1)):
                _, feet = render.indexed_render(scene, 32 * q)
                for i, tile in enumerate(marks):
                    j = i + step
                    if tile not in world.WALK or marks[j] not in world.WALK:
                        continue
                    if locks.get(i, q) != q or locks.get(j, q) != q:
                        continue
                    if abs(int(levels[i]) - int(levels[j])) > 1:
                        continue
                    with self.subTest(map=scene["title"], start=i, end=j):
                        self.assertGreaterEqual(int(feet[j, 1]) - int(feet[i, 1]), 2)

    def test_author_palette(self):
        scene = {**self.maps[0], "colors": {"tree": "#123456", "grass": "#789abc"}}
        table = render._colors(scene)
        np.testing.assert_array_equal(table[render._TREE], (18, 52, 86))
        np.testing.assert_array_equal(table[render._GRASS], (120, 154, 188))
        custom = [[0, 1, 2, 3]] * 7
        np.testing.assert_array_equal(
            render.palettes({**scene, "inkSets": custom}), table[custom]
        )

    def test_fields_change_art_only(self):
        stock = world.load(ROOT / "examples/ember-wood.json")
        relief = world.validate(dict(stock, shading="fields"))
        self.assertNotEqual(key(stock, True), key(relief, True))
        self.assertNotEqual(fine_key(stock), fine_key(relief))
        np.testing.assert_array_equal(render.palettes(stock), render.palettes(relief))
        for lens in (0, 1, 2):
            with self.subTest(lens=lens):
                before = pack.pack_view(stock, 115, lens)[0]
                after = pack.pack_view(relief, 115, lens)[0]
                self.assertNotEqual(before[:5632], after[:5632])
                # All anchors, palette bytes and sprite bases stay fixed.
                self.assertEqual(before[5632:], after[5632:])
                self.assertEqual(before, pack.pack_view(stock, 115, lens)[0])
        with self.assertRaisesRegex(ValueError, "shading"):
            check_pair(stock, relief)
        for change in ({"shading": "typo"}, {"terrain": "rolling"}):
            with self.assertRaisesRegex(world.WorldError, "shading"):
                world.validate({**relief, **change})

    def test_incompatible_terrain(self):
        for change in (
            {"camera": "orthographic"},
            {"theme": "orbit"},
            {"scenery": "city"},
        ):
            with self.assertRaises(world.WorldError):
                world.validate({**self.maps[0], **change})

    def test_retractable_decks(self):
        # Crossing at a compass stop should show a continuous deck, including
        # the two moving views on either side. A locked stop needs a clear gap.
        for scene in self.maps:
            archive, _ = bake(scene)
            cell = world.cells(scene).index("+")
            opened = scene["bridges"][0]["bearing"] * 32
            path = (np.minimum(render._colors(scene)[render._PATH], 248) + 4) & 248
            for angle in [*range(opened - 2, opened + 3), 0, 32, 64, 96]:
                with self.subTest(title=scene["title"], angle=angle):
                    page = frame(archive, angle, scene)
                    pos = 5632 + 2 * cell
                    x, y = page[pos : pos + 2]
                    picture = np.asarray(pack.decode(page))
                    center = picture[y - 2 : y + 3, x - 2 : x + 3]
                    decking = (center == path).all(axis=2).sum()
                    if abs(angle - opened) <= 2:
                        self.assertGreaterEqual(decking, 9)
                    else:
                        self.assertLess(decking, 8)

"""A playtest must describe the recording, even if projects have grown apart."""

import unittest
from copy import deepcopy

from fieldwork import island_checkpoints
from jury import pairs


class RouteMatchTests(unittest.TestCase):
    def compare(self, left, right, kind="islands"):
        key = "voyage" if kind == "islands" else "mode"

        def part(rows):
            return {"kind": kind, "rows": [{key: entry} for entry in rows]}

        return pairs([part(left), part(right)], [left, right])

    def test_day_night_sky(self):
        long = [name for name in ["day", "night", "sky"] for _ in range(5)]
        short = [name for name in ["day", "night", "sky"] for _ in range(2)]
        self.assertEqual(
            self.compare(short, long), [(0, 0), (1, 4), (2, 5), (3, 9), (4, 10), (5, 14)]
        )
        self.assertEqual(self.compare(long, short[:2]), [(0, 0), (4, 1)])
        self.assertEqual(self.compare(long, long), [(i, i) for i in range(15)])

    def test_gallery_against_a_single_game(self):
        gallery = [
            mode for mode in ("vault", "golf", "flight", "tactics", "slide") for _ in range(3)
        ]
        self.assertEqual(self.compare(gallery, ["golf"] * 7, "pocket"), [(3, 0), (4, 1), (5, 6)])
        self.assertEqual(self.compare(["golf"], gallery, "pocket"), [(0, 3)])
        self.assertEqual(
            self.compare(["vault", "flight"], ["slide", "tactics"], "pocket"), [(0, 0), (1, 1)]
        )

    def test_all_courses(self):
        self.assertEqual(self.compare([1, 2, 3], [1, 2, 3], "race"), [(0, 0), (1, 1), (2, 2)])


class RecordedMenus(unittest.TestCase):
    def setUp(self):
        self.replay = {
            "frames": 160,
            "rows": [{"voyage": "day"}],
            "shots": [
                {"label": label, "state": [state], "chapter": 1, "frame": 10 * i}
                for i, (label, state) in enumerate(
                    [("title", 0), ("start", 1), ("win", 2), ("harbor", 0)], 1
                )
            ],
        }

    def test_ending_only_when_recorded(self):
        self.assertEqual(list(island_checkpoints(self.replay)), [range(4)])
        self.replay["shots"].pop()
        self.assertEqual(list(island_checkpoints(self.replay)), [range(3)])

    def test_no_false_menu(self):
        for edit in (
            {"frame": 30},
            {"frame": 200},
            {"state": [2]},
            {"state": None},
            {"label": "map"},
            {"chapter": 2},
            {"night": True},
            {"sky": True},
        ):
            bad = deepcopy(self.replay)
            bad["shots"][-1].update(edit)
            with self.subTest(change=edit), self.assertRaisesRegex(ValueError, "Menu"):
                list(island_checkpoints(bad))

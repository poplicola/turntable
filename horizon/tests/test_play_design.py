"""Mechanics that should survive a new playtest round. No review data outside temp files."""

import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import lab_boards
import lab_depths
import lab_design
import lab_history
import lab_islands
import lab_putt
import lab_race
import maker
import quest
import variant
from cabinet.remix import series
from cabinet.rules import Board
from channel.course import defaults
from depths.layout import generate, parse
from fieldwork import read
from play_probes import stages
from playlab import map_files


class StageChoice(unittest.TestCase):
    def test_missed_gate_marks_and_aim_for_retry(self):
        from lab_capture import misses

        first = {
            "gates": [
                {"gate": 1, "hit": False, "target": 16, "lane": -6},
                {"gate": 2, "hit": True, "target": 0, "lane": 8},
                {"gate": 3, "hit": False, "target": -32, "lane": 3},
            ]
        }
        second = {"gates": [{"gate": n, "hit": n != 3} for n in (1, 2, 3)]}
        a, b = misses(first, second)
        self.assertEqual((a["first"], a["second"]), ("Late gate 1", "Early gate 1"))
        self.assertEqual((a["side"], a["aim"], a["recovered"]), ("left", "right", True))
        self.assertEqual((b["side"], b["aim"], b["recovered"]), ("right", "left", False))
        rings = [{"x": 16, "height": 3}, {"x": 0, "height": 11}, {"x": -15, "height": 54}]
        for g in first["gates"]:
            g.update(x=0, height=17)
        a, b = misses(first, second, rings)
        self.assertEqual((a["first"], a["second"]), ("Boost ring 1", "Brake ring 1"))
        self.assertEqual((a["side"], a["aim"]), ("left and high", "right and down"))
        self.assertEqual((b["side"], b["aim"]), ("low", "up"))

    def test_request_and_fresh_stage(self):
        courses = defaults(74)
        before = deepcopy(courses)
        plan = lab_design.assess("race", courses, "harder")
        self.assertEqual(courses, before)
        self.assertEqual(plan["stage"], 2)
        self.assertEqual(len(plan["stages"]), 3)
        prior = [{"stage": 2, "focus": "harder"}]
        other = lab_design.assess("race", courses, "harder", history=prior)
        self.assertNotEqual(other["stage"], 2)
        again = lab_design.assess("race", courses, history=prior, request="gentler")
        self.assertEqual((again["stage"], again["focus"]), (2, "gentler"))
        manual = lab_design.assess("race", courses, "layout", 3, prior, "gentler")
        self.assertEqual((manual["stage"], manual["focus"]), (3, "layout"))
        with self.assertRaisesRegex(ValueError, "1 to 3"):
            lab_design.assess("race", courses, "harder", 0)

    def test_keep_room_to_retry_without_weakening_the_target(self):
        source = defaults(74)
        run = lab_race.forecast(source[1])
        self.assertEqual((run["score"], run["early"]["score"]), (7, 10))
        plan = lab_design.assess("race", source, "harder")
        revision = deepcopy(source)
        edit = lab_design.change("race", revision, run, plan)
        self.assertIsNotNone(edit["motif"])
        test = lab_race.forecast(revision[1])
        self.assertLess(test["score"], run["score"])
        self.assertEqual(test["early"]["score"], 10)
        self.assertEqual(test["missed"], edit["predicted_late_misses"])
        self.assertEqual(test["early"]["missed"], edit["predicted_early_misses"])
        for key in source[1]:
            if key != "gates":
                self.assertEqual(source[1][key], revision[1][key])
        self.assertEqual(source[0], revision[0])
        self.assertEqual(source[2], revision[2])
        self.assertEqual(source[1]["gates"][::9], revision[1]["gates"][::9])
        # A rejected edit should not reappear on a fresh attempt at the same course.
        history = [
            {"stage": 2, "focus": "harder", "skip": lab_history.layout("race", revision, 1)}
        ]
        repeat = lab_design.assess("race", source, "harder", 2, history)
        alternative = deepcopy(source)
        lab_design.change("race", alternative, run, repeat)
        self.assertNotEqual(revision, alternative)

    def test_race_lesson_repeats_a_turn_later_at_a_larger_distance(self):
        data = defaults(74)
        plan = lab_design.assess("race", data, "lesson")
        course = data[plan["stage"] - 1]
        edit = lab_race.propose(data, lab_race.forecast(course), plan)
        a, b = edit["motif"]
        gates = course["gates"]
        left, right = gates[a] - gates[a - 1], gates[b] - gates[b - 1]
        self.assertGreater(left * right, 0)
        self.assertLess(abs(left), abs(right))
        self.assertNotIn(a + 1, edit["predicted_late_misses"])


class BoardChoice(unittest.TestCase):
    def test_all_modes_have_a_solved_harder_layout_with_unchanged_limit(self):
        for mode in ("golf", "vault", "flight", "tactics", "slide"):
            with self.subTest(mode=mode):
                data = [series(mode, 4, "spring")]
                before = deepcopy(data)
                plan = lab_design.assess("pocket", data, "harder")
                index = plan["stage"] - 1
                board = Board(*stages(data)[index])
                old = lab_boards.inspect(board)
                (_rank, chosen, stats, *_), count = lab_boards.select(data, plan)
                self.assertGreater(count, 0)
                self.assertGreater(stats["par"], old["par"])
                for name in ("name", "music", "start", "limit"):
                    self.assertEqual(board.spec[name], chosen.spec[name])
                self.assertEqual(data, before)
                self.assertLessEqual(len(chosen.solve()), chosen.spec["limit"])

    def test_extra_straight_push_is_not_a_new_ice_problem(self):
        game = [series("slide", 6, "sills")]
        mode, level = stages(game)[2]
        first = Board(mode, level)
        old = lab_boards.profile(first)
        farther = deepcopy(level)
        farther["pads"][0] = farther["exit"] = [3, 0]
        extra = lab_boards.profile(Board(mode, farther))
        self.assertGreater(extra["pushes"], old["pushes"])
        self.assertEqual(extra["lines"], old["lines"])
        self.assertIsNone(lab_boards.grade(old, extra, "harder"))
        plan = lab_design.assess("pocket", game, "harder", 3)
        best, _ = lab_boards.select(game, plan)
        self.assertGreater(len(best[2]["corners"]), len(old["corners"]))
        self.assertGreaterEqual(best[-1], 2)

    def test_putt_stops_at_the_right_edge_after_a_quarter_turn(self):
        board = Board("golf", series("golf", 7, "spring")["stages"][1])
        terrain = board.spec["terrain"].copy()
        terrain[1] = terrain[1][:1] + "2" + terrain[1][2:]
        ledge = Board("golf", dict(board.spec, terrain=terrain))
        cmd = lab_putt.test_shot(board, ledge)
        self.assertEqual(cmd, (0, 4))
        for b in (board, ledge):
            for d in range(8):
                for power in range(1, 7):
                    info = lab_putt.line(b, (d, power))
                    self.assertEqual(
                        info["path"][-1], lab_putt.on_screen(b.putt(b.a, d, power))
                    )
        clue = lab_putt.line(ledge, cmd)
        self.assertEqual((clue["reason"], clue["direction"]), ("ledge", "→"))
        self.assertEqual(clue["blocked"], clue["path"][-1] + 1)
        self.assertEqual(clue["blocked"], lab_putt.line(board, cmd)["path"][-1])


class Realms(unittest.TestCase):
    def test_dungeon_retains_a_late_obstacle_and_a_walk_or_call_choice(self):
        data = generate("fern")
        before = deepcopy(data)
        plan = lab_design.assess("depths", data, "lesson", 2)
        current = lab_depths.profile(parse(data)[1][1])
        edit = lab_depths.propose(data, current, plan)
        maze, nights = parse(data)
        after = lab_depths.profile(nights[1])
        self.assertEqual(after["par"], edit["predicted_par"])
        self.assertEqual(maze.rows, parse(before)[0].rows)
        self.assertGreater(after["favor_walk"], 0)
        self.assertGreater(after["favor_call"], 0)
        self.assertGreater(after["briars_after_rescue"], 0)
        self.assertEqual(current["opening"], after["opening"])
        self.assertEqual(data["nights"][0], before["nights"][0])
        self.assertEqual(data["nights"][2], before["nights"][2])
        self.assertEqual(data["nights"][1]["music"], before["nights"][1]["music"])
        self.assertEqual(len(lab_depths.path(nights[1])), after["moves"])

    def test_rejected_camera_finds_another_shot_with_same_dialogue(self):
        with TemporaryDirectory() as tmp:
            maps = Path(tmp) / "maps"
            maker.make(maps, 707, "KITEFALL", 2)
            quest.dress(maps)
            source = {"maps": variant.source_maps(maps)}
            intro = lab_islands.profile(source["maps"]["1.json"])
            run = {"trail": intro["trail"], "walk": 99, "approach": 246}
            skip = []
            cuts = []
            for _ in range(3):
                trial = deepcopy(source)
                edit = lab_design.change(
                    "islands", trial, run, {"focus": "lesson", "skip": skip}
                )
                self.assertNotIn(edit["after"], cuts)
                cuts.append(edit["after"])
                skip.append(lab_history.layout("islands", trial, 0))
                self.assertEqual(
                    source["maps"]["quest/story.json"], trial["maps"]["quest/story.json"]
                )
            source["maps"]["1.json"]["auto_walk"] = False
            with self.assertRaisesRegex(ValueError, "guided"):
                lab_design.assess("islands", source)

    def test_preserve_quest_extra_files_and_unrecognized_maps(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            maps = folder / "maps"
            maker.make(maps, 707, "KITEFALL", 2)
            quest.dress(maps)
            extra = maps / "unrecognized" / "district"
            extra.mkdir(parents=True)
            (extra / "2.json").write_bytes(b'{   "unknown": true }\r\n')
            (extra / "tiles.dat").write_bytes(bytes(range(256)))
            original = map_files(folder)
            levels = variant.source_maps(maps)
            self.assertIn("quest/story.json", levels)
            story = read(maps / "quest/story.json")
            start = lab_islands.profile(levels["1.json"])
            data = {"maps": levels}
            plan = lab_design.assess("islands", data, "layout")
            lab_islands.propose(data, {"walk": 30, "trail": start["trail"]}, plan)
            dest = folder / "another"
            dest.mkdir()
            variant.copy_maps(maps, dest / "maps", levels)
            self.assertEqual(read(dest / "maps/quest/story.json"), story)
            after = map_files(dest)
            self.assertEqual(original, map_files(folder))
            self.assertEqual(original.keys(), after.keys())
            self.assertEqual([f for f in original if original[f] != after[f]], ["1.json"])
            with self.assertRaisesRegex(ValueError, "outside"):
                variant.copy_maps(maps, maps / "nested", levels)

"""Exercise all ground anchor slots, including three independent bridge decks."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from bank import (
    DIRECT_ANCHORS,
    GROUND_ANCHORS,
    INLINE_ANCHORS,
    anchors,
    ground_record,
    write_tracks,
)
from cadence import measure
from inspector import extract
from islands import (
    B,
    FINE_AT,
    FINE_TAG,
    build,
    cropped_sky,
    frame,
    upper_counts,
    verify_header,
)
from orbit128 import pack, render, world
from verify import Tester as Pad

ROOT = Path(__file__).resolve().parents[1]


def bridges():
    # 117 squares in the rectangle, three along the bottom and six
    # reserved along the north border. Start in the last slot.
    land, height = ["~"] * 225, ["0"] * 225
    for z in range(3, 12):
        for x in range(1, 14):
            land[z * 15 + x] = "=" if z == 7 else "."
            height[z * 15 + x] = "2" if z == 7 else "1"
    land[186:189] = "..@"
    for x in (4, 7, 10):
        height[105 + x] = height[90 + x] = height[120 + x] = "0"
    land[117], land[107] = "*", ">"

    def rows(grid):
        return ["".join(grid[i : i + 15]) for i in range(0, 225, 15)]

    return {
        "title": "THREE BRIDGES",
        "camera": "perspective",
        "views": 128,
        "map": rows(land),
        "heights": rows(height),
        "crossings": [{"x": x, "z": 7, "axis": "x"} for x in (4, 7, 10)],
        "cinema": {
            "zoom": True,
            "flight": None,
            "shots": [],
            "smooth": True,
            "pocket": True,
        },
    }


def full_island():
    w = bridges()
    for z in range(1, 14):
        interior = w["map"][z][1:14].replace("~", ".").replace("@", ".")
        w["map"][z] = "~" + interior + "~"
    w["map"][13] = "~............@~"
    return w


class GroundAnchors(unittest.TestCase):
    def test_camera_profiles(self):
        blob = bytearray(47 * B)
        self.assertEqual(upper_counts(blob), (32, 32))
        for tag in (FINE_TAG, b"TTUPPER4"):
            for a, b in ((1, 1), (1, 2), (2, 1), (2, 2)):
                blob[FINE_AT : FINE_AT + 10] = tag + bytes((a, b))
                self.assertEqual(upper_counts(blob), (128 // a, 128 // b))
                self.assertEqual(cropped_sky(blob), tag == FINE_TAG)
                with self.assertRaisesRegex(ValueError, "Incomplete single"):
                    frame(blob, 128, None)
        blob[FINE_AT + 8] = 3
        with self.assertRaisesRegex(ValueError, "camera steps"):
            upper_counts(blob)

    def test_limit(self):
        w = bridges()
        slots, lookup = anchors(w)
        self.assertEqual((len(slots), lookup[188]), (126, 125))
        w["map"][12] = w["map"][12][:5] + "." + w["map"][12][6:]
        self.assertEqual(len(anchors(w)[0]), 127)
        w = full_island()
        slots, lookup = anchors(w)
        self.assertEqual((len(slots), lookup[208]), (175, 174))
        w["map"][0] = "~~~~~~.~~~~~~~~"
        with self.assertRaisesRegex(ValueError, "175 anchor"):
            anchors(w)

    def test_archive_boundary_and_all_sprite_sizes(self):
        page = bytearray(6371)
        page[5632:6082] = bytes(i % 256 for i in range(450))
        page[6146:6149] = bytes([223, 87, 4])
        page[6149:] = bytes(14 * (x % 9) for x in range(222))
        prefix = bytes([9]) * 3328
        for n in (INLINE_ANCHORS, INLINE_ANCHORS + 1, DIRECT_ANCHORS):
            blob = bytearray(47 * B)
            record = ground_record(prefix, page, range(n))
            if n == INLINE_ANCHORS:
                # Exactly the previous XY and actor layout.
                self.assertEqual(record, prefix + page[5632:5802] + page[6146:6231])
            else:
                self.assertEqual(len(record), 3583)
            blob[: len(record)] = record
            lookup = bytes(range(n)) + b"\xff" * (225 - n)
            decoded = frame(blob, 0, None, lookup=lookup)
            self.assertEqual(decoded[4736:5632], prefix[-896:])
            self.assertEqual(decoded[5632 : 5632 + 2 * n], page[5632 : 5632 + 2 * n])
            self.assertEqual(decoded[6146 : 6146 + n], page[6146 : 6146 + n])

    def test_four_heading_tracks(self):
        # Hit all four packed coordinate limits. The last track abuts
        # the deck heights and must leave the weather byte untouched.
        pages = []
        for x, y in ((120, 70), (110, 62), (115, 69), (105, 76)):
            page = bytearray(6371)
            page[5632:6082] = bytes((x, y)) * 225
            page[6146:6149] = bytes((223, 121, 71))
            page[6149:] = bytes(14 * (j % 9) for j in range(222))
            pages.append(page)
        for n in (127, GROUND_ANCHORS):
            blob = bytearray(47 * B)
            lookup = bytes(range(n)) + b"\xff" * (225 - n)
            for i in range(128):
                at = (i // 4) * B + (i & 3) * 3584
                record = ground_record(bytes(3328), pages[i & 3], range(n))
                blob[at : at + 3583] = record
                blob[at + 3583] = 16
            write_tracks(blob, pages * 32, range(n))
            for i in range(128):
                page = pages[i & 3]
                data = frame(blob, i, None, lookup=lookup)
                self.assertEqual(data[5632 : 5632 + 2 * n], page[5632 : 5632 + 2 * n])
                self.assertEqual(data[6146 : 6146 + n], page[6146 : 6146 + n])
                self.assertEqual(blob[(i // 4) * B + (i & 3) * 3584 + 3583], 16)
        pages[1][5632 + 2 * 43] = 109
        with self.assertRaisesRegex(ValueError, "track range"):
            write_tracks(blob, pages * 32, range(n))

    def test_invalid_metadata(self):
        page = bytearray(6371)
        page[6149] = 113
        with self.assertRaisesRegex(ValueError, "sprite base"):
            ground_record(bytes(3328), page, range(86))
        page[6149] = 0
        with self.assertRaisesRegex(ValueError, "already in use"):
            ground_record(bytes([16]) * 3328, page, range(86))


class WideCartridge(unittest.TestCase):
    island = staticmethod(bridges)
    slots = DIRECT_ANCHORS

    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        src = cls.folder / "1.json"
        src.write_text(json.dumps(cls.island()))
        cls.w = world.load(src)
        rom = build([src], ROOT / "island-runtime.json", cls.folder / "cache")
        verify_header(rom)
        cls.level = extract(rom)["maps"][0]
        cls.blob = rom[B : (1 + cls.level["banks"]) * B]
        cls.path = cls.folder / "test.gbc"
        cls.path.write_bytes(rom)

    def test_every_ground_anchor(self):
        lookup = self.level["lookup"]
        self.assertEqual(self.level["compact"], self.slots - 1)
        self.assertEqual(self.level["tracks"], self.slots > DIRECT_ANCHORS)
        for angle in range(128):
            page = frame(self.blob, angle, None, lookup=lookup)
            actors = bytearray(225)
            _, xy = render.indexed_render(self.w, angle, actors)
            for cell, slot in enumerate(lookup):
                if slot != 255:
                    pos = 5632 + 2 * cell
                    self.assertEqual(tuple(page[pos : pos + 2]), tuple(xy[cell]))
                    self.assertEqual(page[6146 + cell], actors[cell])

    def test_all_solo_survey_and_sky_views(self):
        self.assertEqual(self.path.stat().st_size, 128 * B)
        slot = 128
        for lens, count in enumerate(self.level["upper_views"], 1):
            self.assertIn(count, (64, 128))
            for index in range(count):
                angle = 128 * index // count
                page = frame(self.blob, slot, None)
                slot += 1
                actors = bytearray(225)
                _, xy = render.indexed_render(self.w, angle, actors, lens)
                self.assertEqual(page[5632:6082], xy.astype("uint8").tobytes())
                self.assertEqual(page[6146:], actors)
                banks = [attr >> 3 & 1 for attr in page[4736:5632]]
                ids = [tile ^ 128 for tile in page[3840:4736]]
                local = 128 if lens == 2 else 112
                expected = [
                    int(bool(count == 128 and angle % 32 and tile >= local)) | index & 1
                    for tile in ids
                ]
                self.assertEqual(banks, expected)

    def test_native_turns(self):
        report = measure(self.path, self.folder)
        self.assertEqual(
            report["verified_views"], 2 * (128 + sum(self.level["upper_views"]))
        )
        for camera in report["camera"]:
            for lap in camera["laps"]:
                fine = lap["angles"] == 128
                self.assertEqual(lap["total_frames"], 135 if fine else 130)
                self.assertEqual(
                    lap["interval_histogram"], {1: 123, 2: 4} if fine else {2: 63}
                )

    def test_survey_and_sky_sprites_wait_for_the_map(self):
        self.check_motion(self.path, self.level["upper_views"])

    def check_motion(self, path, counts):
        # OAM and the background must change on the same VBlank. Moving
        # the sprites two frames early makes pickups slide over terrain.
        pad = Pad(path)
        self.addCleanup(pad.gb.stop, False)
        pad.act(205)
        pad.tap("start", 32)
        for grade, key, count in ((4, "b right", counts[0]), (8, "b left", counts[1])):
            pad.tap("b up", 35)
            self.assertEqual(pad.m[0xC50F], grade)
            beat = pad.m[0xC554]
            previous, pose = 0, None
            changes = 0
            for _ in range(150):
                pad.act(1, key if changes < count - 2 else "")
                angle = pad.m[0xC502]
                sprites = bytes(pad.m[0xFE00:0xFE30])
                if angle != previous:
                    changes += 1
                elif changes:
                    self.assertEqual(sprites, pose, (grade, angle, pad.frames))
                previous, pose = angle, sprites
                if changes == count:
                    break
            self.assertEqual((changes, previous), (count, 0))
            self.assertGreaterEqual((pad.m[0xC554] - beat) % 256, 4)
            pad.act(15)

    def test_native_decks(self):
        pad = Pad(self.path)
        self.addCleanup(pad.gb.stop, False)
        pad.act(205)
        pad.tap("start", 32)
        page = frame(self.blob, 0, self.w)
        crossed = set()
        for _ in range(24):
            if pad.m[0xC500] == 2:
                break
            cell, deck = pad.m[0xC501], pad.m[0xC51D]
            foot = page[6146 + deck - 1] if deck else page[5633 + 2 * cell]
            self.assertEqual(pad.m[0xC509], foot)
            if deck:
                crossed.add(deck)
                # Facing left exchanges the two halves of the hero.
                base = page[6146 + deck + 2]
                self.assertEqual({pad.m[0xFE02], pad.m[0xFE06]}, {base, base + 2})
            pad.tap(pad.direction())
        self.assertEqual(crossed, {1, 2, 3})
        self.assertEqual(pad.m[0xC500], 2)

    def test_timed_orbit_pause_and_timeout(self):
        # A running timer and roaming patrol strain the VBlank deadline.
        w = self.island()
        w["map"][5] = "~..*.......*..~"
        w["patrol"] = [[2, 10], [12, 10]]
        if self.slots == GROUND_ANCHORS:
            # All five tokens and the patrol can be on screen at once.
            # This is the tightest upper-camera sprite deadline.
            w["map"][9] = "~....*....*...~"
        for seconds in (90, 2):
            folder = self.folder / f"timer{seconds}"
            folder.mkdir()
            src = folder / "1.json"
            src.write_text(json.dumps(dict(w, seconds=seconds)))
            path = folder / "timer.gbc"
            path.write_bytes(
                build([src], ROOT / "island-runtime.json", self.folder / "cache")
            )
            if seconds == 90:
                report = measure(path, folder)
                if self.slots == GROUND_ANCHORS:
                    self.assertEqual(report["camera"][2]["laps"][0]["angles"], 128)
                for camera in report["camera"]:
                    target = 135 if camera["laps"][0]["angles"] == 128 else 130
                    self.assertEqual(
                        [lap["total_frames"] for lap in camera["laps"]],
                        [target, target],
                    )
            pad = Pad(path)
            self.addCleanup(pad.gb.stop, False)
            pad.act(205)
            pad.tap("start", 32)
            self.assertEqual(pad.m[0xC515], seconds)
            if seconds == 90:
                pad.act(12, "b right")
                pad.act(2, "b right start")
                pad.act(35)
                self.assertEqual((pad.m[0xC500], pad.m[0xC502]), (3, 32))
                stopped = pad.m[0xC515]
                pad.act(125)
                self.assertEqual(pad.m[0xC515], stopped)
                pad.tap("start", 24)
                self.assertEqual(pad.m[0xC500], 1)
            else:
                pad.act(134, "b right")
                self.assertEqual((pad.m[0xC500], pad.m[0xC515]), (5, 0))
                pad.tap("start", 55)
                self.assertEqual((pad.m[0xC500], pad.m[0xC515]), (0, 2))


class FullCartridge(WideCartridge):
    island = staticmethod(full_island)
    slots = GROUND_ANCHORS

    def test_multi_island_keeps_32_upper_angles_and_sprite_sync(self):
        src = self.folder / "1.json"
        rom = build([src, src], ROOT / "island-runtime.json", self.folder / "cache")
        for level in extract(rom)["maps"]:
            self.assertEqual((level["upper_views"], level["banks"]), ((32, 32), 47))
        self.check_motion(rom, (32, 32))

    def test_mixed_lenses_hold_only_the_open_bridge_heading(self):
        folder = self.folder / "sunrise"
        folder.mkdir()
        src = folder / "1.json"
        src.write_bytes((ROOT / "mosswater/2.json").read_bytes())
        rom = build([src], ROOT / "island-runtime.json", self.folder / "cache")
        counts = extract(rom)["maps"][0]["upper_views"]
        self.assertEqual(counts, (64, 128))
        path = folder / "mixed.gbc"
        path.write_bytes(rom)
        self.check_motion(path, counts)
        report = measure(path, folder)
        self.assertEqual(report["verified_views"], 640)
        for lap in report["camera"][2]["laps"]:
            self.assertEqual(lap["total_frames"], 136)
            frames = lap["change_frames"]
            holds = [
                i + 1 for i, (a, b) in enumerate(zip(frames, frames[1:])) if b - a == 2
            ]
            # A normal transfer takes two frames just before each compass
            # stop. The bridge at 96 stays open for one more frame.
            crossing = 96 if lap["direction"] == "right" else 32
            self.assertEqual(holds, sorted([31, 63, 95, 127, crossing]))

    def test_sky_pointer_stays_clear_of_keys(self):
        folder = self.folder / "keys"
        folder.mkdir()
        src = folder / "1.json"
        src.write_bytes((ROOT / "mosswater/1.json").read_bytes())
        rom = build([src], ROOT / "island-runtime.json", self.folder / "cache")
        pad = Pad(rom)
        self.addCleanup(pad.gb.stop, False)
        pad.act(205)
        pad.tap("start", 32)
        for _ in range(2):
            pad.tap("b up", 35)
        self.assertEqual(pad.m[0xC50F], 8)
        angles = set()
        for _ in range(145):
            pad.act(1, "b right")
            angle = pad.m[0xC502]
            if not angles and not angle:
                continue
            angles.add(angle)
            sprites = np.array(pad.m[0xFE00:0xFE30]).reshape(-1, 4)
            gold = [
                (y, x, tile) for y, x, tile, attr in sprites if y and x and attr == 1
            ]
            marks = [(y, x) for y, x, tile in gold if tile == 126]
            self.assertEqual(len(marks), 1, angle)
            y, x = marks[0]
            # At Sky size a key uses rows 2..7, the pointer uses 2..6.
            # Its outline is a pixel wider on each side than the key.
            for ky, kx, tile in gold:
                if tile % 14 == 8 and abs(x - kx) < 7:
                    self.assertTrue(y + 6 < ky + 2 or ky + 7 < y + 2, (angle, y, ky))
            if len(angles) == 128:
                break
        self.assertEqual(len(angles), 128)

    def test_lookout_alternates_video_pages(self):
        pad = Pad(self.path)
        self.addCleanup(pad.gb.stop, False)
        pad.act(205)
        pad.tap("start", 32)
        pad.tap("start", 22)
        pad.tap("up", 18)
        count = self.level["upper_views"][0]
        step = 128 // count
        angles = []
        for _ in range(400):
            angle = pad.m[0xC53E] - 1
            self.assertIn(angle, range(0, 128, step))
            self.assertEqual((pad.m[0xFF40] >> 3) & 1, (angle // step) & 1)
            changed = not angles or angles[-1] != angle
            if changed:
                if angles:
                    self.assertEqual(angle, (angles[-1] + step) & 127)
                angles.append(angle)
                page = frame(self.blob, 128 + angle // step, None)
                x, y = pad.m[0xFF43], pad.m[0xFF42] - 32
                expected = np.asarray(pack.decode(page))[y : y + 144, x : x + 160]
            pad.act(1, "right")
            if changed:
                np.testing.assert_array_equal(expected, pad.gb.screen.ndarray[:, :, :3])
            if len(angles) == count:
                break
        self.assertEqual(len(set(angles)), count)
        pad.tap("start", 20)
        self.assertEqual((pad.m[0xC500], pad.m[0xC53E]), (1, 0))

    def test_opening_skip_keeps_all_28_map_rows(self):
        # A bank switch during HBlank DMA can leave code bytes in the sky.
        # Compare the whole map, including rows above the current viewport.
        w = self.island()
        w["cinema"].update(
            flight=1,
            dive=True,
            light="dawn",
            shots=[
                {"x": 11, "z": 9, "lens": 0, "frames": 257, "circle": "swing-left"},
                {"x": 13, "z": 13, "lens": 2, "frames": 50},
            ],
        )
        folder = self.folder / "opening"
        folder.mkdir()
        src = folder / "1.json"
        src.write_text(json.dumps(w))
        rom = build([src], ROOT / "island-runtime.json", self.folder / "cache")
        expected = rom[B + 1536 : B + 1536 + 896]
        for delay in (32, 77):
            pad = Pad(rom)
            self.addCleanup(pad.gb.stop, False)
            pad.act(205)
            pad.tap("start", delay)
            self.assertEqual(pad.m[0xC500], 4)
            pad.tap("start", 30)
            self.assertEqual(pad.m[0xC500], 1)
            self.assertEqual(bytes(pad.m[0x9880:0x9C00]), expected)

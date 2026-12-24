"""Play an Adventure cartridge through the controller and record a replay."""

import json
from collections import deque
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageDraw

from .build import dump
from .playtest import Controller, check
from .world import DIRECTIONS, STEPS, _Paths, cells, encoded_heights, patrol_cells, targets, validate

SCENE, CELL, BEARING, KEYS = range(0xC500, 0xC504)
GUIDE, STEP, TURN, RADIO, AIR = 0xC505, 0xC50A, 0xC50B, 0xC50D, 0xC510
GHOST, CHAPTER = 0xC516, 0xC51B
PANEL, HP, CRATE, LOCKED = range(0xC520, 0xC524)
BOLT, AIM, SHOT = range(0xC524, 0xC527)
COVER, PLAY, WON, HELP, OPENING = range(5)


def distance(a, b):
    return abs(a % 15 - b % 15) + abs(a // 15 - b // 15)


def position(quest, name):
    x, z = quest.get(name, (0, 0))
    return 15 * z + x


def plan(world, quest):
    """Search player/deck, box and quest state together. Keep off live patrols."""
    paths = _Paths(world)
    heights = encoded_heights(world)
    keeper, box, plate = (position(quest, k) for k in ("keeper", "crate", "plate"))
    lane = () if quest.get("airbattle") else patrol_cells(world)
    gate = cells(world).index(">")
    first = (cells(world).index("@"), box, bool(keeper), bool(lane))
    prev = {first: None}
    queue = deque([first])

    def add(state, action):
        if state not in prev:
            prev[state] = (current, action)
            queue.append(state)

    while queue:
        current = queue.popleft()
        node, box, talk, fight = current
        at = paths.cells[node]
        if not (box or talk or fight):
            result = []
            while prev[current]:
                current, action = prev[current]
                result.append(action)
            return result[::-1]
        if fight and any(distance(at, p) <= 2 for p in lane):
            add((node, box, talk, False), "fight")
        if talk and distance(at, keeper) <= 1:
            add((node, box, False, fight), "talk")
        for step in STEPS:
            other = paths.move(node, step)
            if other is None:
                continue
            dest = paths.cells[other]
            if fight and dest in lane:
                continue
            pushed = box
            if dest == box:
                pushed += step
                if heights[pushed] != heights[box] or pushed in (keeper, gate):
                    continue
                if pushed == plate:
                    pushed = 0
            add((other, pushed, talk, fight), dest)
    raise RuntimeError(f"{world['title']}: no safe walking route for the keeper, crate and guard")


class Player(Controller):
    def __init__(self, rom):
        super().__init__(rom)
        self.photos = []
        self.events = []
        self.points = {}
        self.gift = "reach"
        self.reach = 2

    def tap(self, key):
        self.act(4, key)
        self.act(14)

    def photo(self, label):
        self.photos.append((label, self.snap()))
        area = self.m[CHAPTER] + 1
        event = {"frame": self.frames, "area": area, "label": label}
        self.events.append(event)
        key = f"{area}-" + label.lower().replace(" ", "-")
        point = dict(zip(("scene", "cell", "angle", "items"), self.m[SCENE : SCENE + 4]))
        self.points[key] = {**point, "frame": self.frames}
        if label == "Choice":
            self.points.setdefault("choice", self.points[key])

    def airbattle(self, strafe):
        # The start square is also a legal landing site.
        self.tap("b a")
        self.act(24)
        check(self.m[AIR], "failed to launch")
        home = self.m[CELL]
        for i in range(12):
            before = self.m[HP]
            self.act(3, "a")
            self.act(5)
            if i == 0:
                check(self.m[SHOT], "air strike did not launch")
                self.photo("Air strike")
            self.act(16)
            if self.m[HP] < before:
                self.hits += 1
                if strafe:
                    self.tap("left" if self.m[CELL] == home else "right")
                    if i == 0:
                        self.photo("Strafe")
            if not self.m[HP]:
                break
        check(not self.m[HP] and self.m[AIR], "guard survived air battle")
        if self.m[CELL] != home:
            self.tap("right")
        check(self.m[CELL] == home, "failed to return to launch site")
        self.tap("b a")
        self.act(24)
        check(not self.m[AIR], "failed to land")

    def dodge(self):
        # Leave the marked cell before impact and return to the planned path.
        m = self.m
        at = m[CELL]
        node = 224 + m[0xC51D] if m[0xC51D] else at
        for step in STEPS:
            dest = at + step
            if (
                self.paths.move(node, step) is not None
                and dest not in self.lane
                and dest not in (self.lift, m[CRATE])
            ):
                if not self.dodges:
                    self.photo("Incoming")
                self.walk(dest)
                self.act(12)
                self.walk(at)
                self.dodges += 1
                return
        raise RuntimeError(f"No safe step to dodge a projectile at {at}")

    def fight(self):
        # A away from the enemy can reset a box. Wait in a safe square
        # until the patrol comes within range. The keeper's gift persists.
        for _ in range(2400):
            if not self.m[HP]:
                return
            if self.m[BOLT] >= 45 and self.m[AIM] == self.m[CELL]:
                self.dodge()
            elif distance(self.m[CELL], self.m[GHOST]) <= self.reach:
                before = self.m[HP]
                self.act(3, "a")
                self.act(4)
                if self.m[HP] < before and not self.hits:
                    self.photo("Strike")
                self.hits += before - self.m[HP]
            else:
                self.act(4)
        raise RuntimeError("Patrol did not enter striking distance")

    def walk(self, dest):
        m = self.m
        h = self.heights[dest]
        if 4 <= h < 8:
            for _ in range(3):
                q = m[BEARING] // 8
                if q == h - 4:
                    break
                self.tap("b left" if (h - 4 - q) % 4 == 3 else "b right")
                for _ in range(120):
                    if not m[TURN]:
                        break
                    self.act()
            check(m[BEARING] == (h - 4) * 8, "bridge did not rotate into place")
        key = DIRECTIONS[(STEPS.index(dest - m[CELL]) + m[BEARING] // 8) % 4]
        for _ in range(12 if dest == self.lift else 1):
            self.tap(key)
            if m[CELL] == dest:
                break
            self.waits += 1
        check(m[CELL] == dest, f"blocked walking {key} to {dest} at frame {self.frames}")
        if dest == self.lift:
            self.photo("Lift")
        if m[PANEL] == 3:
            check(not m[CRATE], "plate failed to engage")
            self.photo("Plate")
            self.tap("a")
        for _ in range(24):
            if not m[STEP]:
                break
            self.act()
        check(not m[STEP], "unfinished step")
        if m[SCENE] == PLAY:
            if m[RADIO]:
                self.tap("a")
            if m[PANEL] == 4:
                self.tap("a")
            check(not m[PANEL] and not m[RADIO], "unexpected dialogue")

    def area(self, i, w, q):
        m = self.m
        self.heights = encoded_heights(w)
        self.lift = position(q, "lift")
        self.paths = _Paths(w)
        self.lane = patrol_cells(w)
        self.hits = self.waits = self.dodges = 0
        direct = bool(i and q.get("direct") and not w.get("cinema", {}).get("shots"))
        check(
            m[CHAPTER] == i and m[SCENE] == (PLAY if direct else COVER),
            f"wrong entry for area {i + 1}",
        )
        if not direct:
            self.photo("Area " + str(i + 1))
            self.tap("start")
        if m[SCENE] == OPENING:
            self.tap("start")
        check(m[SCENE] == PLAY and m[CELL] == cells(w).index("@"), "wrong starting position")
        check(
            m[CRATE] == position(q, "crate") and m[HP] == q.get("guard", int("patrol" in w)),
            "quest probes disagree with the adventure",
        )
        self.photo("Area " + str(i + 1) if direct else "Start")
        if i == 0:
            self.tap("start")
            check(m[SCENE] == HELP, "Start did not open help")
            self.photo("Help")
            self.tap("start")
            check(m[SCENE] == PLAY, "Start did not close help")
        if q.get("airbattle"):
            self.airbattle(q.get("projectile"))
        for action in plan(w, q):
            if action == "fight":
                self.fight()
            elif action == "talk":
                if m[HP] and distance(m[CELL], m[GHOST]) <= self.reach:
                    self.fight()
                self.tap("a")
                check(m[PANEL] == 1, "keeper did not answer")
                self.photo("Choice")
                self.tap("b" if self.gift == "heart" else "a")
                check(m[PANEL] == 2, "keeper choice was not accepted")
                self.reach = 2 if self.gift == "heart" else 3
                self.photo("Extra heart" if self.gift == "heart" else "Long strike")
                self.tap("a")
            else:
                self.walk(action)
        check(not (m[LOCKED] or m[CRATE] or m[HP]), "unfinished quest")
        # Follow the game's own guide from the actual pickup mask and deck.
        # Re-read it after each step, including after a bridge rotation.
        items = targets(w)[:-1]
        full = (1 << len(items)) - 1
        for _ in range(225 * (len(items) + 1)):
            if m[SCENE] == WON:
                break
            # Finishing a quest while standing on a locked gate requires
            # leaving and re-entering it to trigger the arrival check.
            if m[CELL] == cells(w).index(">") and m[KEYS] == full:
                self.walk(
                    next(
                        m[CELL] + step for step in STEPS if self.paths.move(m[CELL], step) is not None
                    )
                )
                continue
            button = m[GUIDE]
            check(button in (1, 2, 4, 8), f"no guide from cell {m[CELL]}")
            face = ((1, 8, 2, 4).index(button) - m[BEARING] // 8) % 4
            before = m[KEYS]
            self.walk(m[CELL] + STEPS[face])
            if before != full and m[KEYS] == full:
                self.photo("All keys")
        check(
            m[SCENE] == WON and m[KEYS] == full and m[CELL] == cells(w).index(">"),
            f"area {i + 1} did not end with every key at the gate",
        )
        self.act(36)
        self.photo("Won")
        endings = w["story"].get("ending", [])
        for page in range(1, len(endings)):
            self.tap("a")
            check(m[RADIO] == 6 + page, "missing ending page")
            self.photo("Ending")
        return {
            "title": w["title"],
            "won": True,
            "keys": len(items),
            "hits": self.hits,
            "dodges": self.dodges,
            "direct": direct,
            "airbattle": bool(q.get("airbattle")),
            "lift_waits": self.waits,
            "frame": self.frames,
        }


def sheet(photos):
    cols = min(4, len(photos))
    image = Image.new(
        "RGB", (168 * cols + 8, 168 * ((len(photos) + cols - 1) // cols) + 8), "#141723"
    )
    draw = ImageDraw.Draw(image)
    for i, (label, photo) in enumerate(photos):
        x, y = 8 + (i % cols) * 168, 8 + (i // cols) * 168
        image.paste(photo, (x, y))
        draw.text((x, y + 146), label, fill="white")
    return image.resize((2 * image.width, 2 * image.height), Image.Resampling.NEAREST)


def verify(folder, doc, *, gift="reach", battery=None):
    folder = Path(folder)
    rom = folder / "game.gbc"
    data = rom.read_bytes()
    spec = data.index(b"TTQUEST2")
    fingerprint = sha256(json.dumps(doc, sort_keys=True).encode()).digest()
    check(data[spec + 9 : spec + 13] == fingerprint[:4], "adventure and ROM differ")
    player = Player(rom)
    player.gift = gift
    chapters = []
    try:
        player.act(185)
        for i, (world, quest) in enumerate(zip(doc["worlds"], doc["quests"], strict=True)):
            if i:
                player.act(30)
                player.tap("start")
                player.act(65)
            chapters.append(player.area(i, validate(world), quest))
        check(len(chapters) == data[spec + 8], "chapter count mismatch")
    finally:
        if battery is None:
            player.stop()
        else:
            player.gb.stop(ram_file=battery)
    result = {
        "sha256": sha256(data).hexdigest(),
        "frames": player.frames,
        "won": True,
        "chapters": chapters,
        "events": player.events,
        "gift": gift,
    }
    dest = folder / "test"
    dest.mkdir(exist_ok=True)
    dump(dest / "checkpoints.json", {"points": player.points, "sha256": result["sha256"]})
    dump(dest / "buttons.json", player.log)
    sheet(player.photos).save(dest / "proof.png")
    dump(dest / "result.json", result)
    return result

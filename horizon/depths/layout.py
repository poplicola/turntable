"""One walkable floor, up to five trips through it and an exact guide for every pose."""

import random
import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import soundtrack

HERE = Path(__file__).resolve().parent
HEADINGS = "^>v<"
VECTORS = ((0, -1), (1, 0), (0, 1), (-1, 0))
WALLS = "#WLVR"
FLOOR = ".M!O" + HEADINGS
COMMANDS = ("", "a", "up", "left", "right", "down")
LIGHTS = {"dusk": "lantern", "tide": "crystal", "dawn": "harbor"}
TURN = 10
FIRST_BANK = 8
SPECIAL = 2000  # ten cards after the last accessible camera slot
MAX_FRAMES = SPECIAL
SIZE = 9


def _maze(rng):
    """Backtracker on a four-by-four lattice. Add two alternate paths."""
    grid = [["#"] * SIZE for _ in range(SIZE)]
    nodes = [(x, y) for y in range(1, SIZE, 2) for x in range(1, SIZE, 2)]
    stack = [rng.choice(nodes)]
    while stack:
        x, y = stack[-1]
        grid[y][x] = "."
        exits = [
            (x + 2 * dx, y + 2 * dy)
            for dx, dy in VECTORS
            if (x + 2 * dx, y + 2 * dy) in nodes and grid[y + 2 * dy][x + 2 * dx] == "#"
        ]
        if exits:
            nx, ny = rng.choice(exits)
            grid[(ny + y) // 2][(nx + x) // 2] = "."
            stack.append((nx, ny))
        else:
            stack.pop()
    gaps = [
        (x, y)
        for y in range(1, SIZE - 1)
        for x in range(1, SIZE - 1)
        if (x + y) % 2 and grid[y][x] == "#"
    ]
    for x, y in rng.sample(gaps, 2):
        grid[y][x] = "."
    return ["".join(row) for row in grid]


def _label(text, field):
    if not isinstance(text, str) or not re.fullmatch(r"[A-Z0-9 ]{1,12}", text) or not text.strip():
        raise ValueError(f"{field} must be 1 to 12 uppercase letters, spaces or digits")


def _keys(obj, required, optional, what):
    if not isinstance(obj, dict) or not required <= set(obj) or set(obj) - required - optional:
        raise ValueError(f"Expected {what} fields " + ", ".join(sorted(required | optional)))


def _floor(rows):
    if (
        not isinstance(rows, list)
        or len(rows) != SIZE
        or any(not isinstance(s, str) or len(s) != SIZE for s in rows)
    ):
        raise ValueError("Each night needs nine rows of nine characters")
    if any(c not in WALLS + FLOOR for row in rows for c in row):
        raise ValueError("Use # W L V R for walls, . for paths, M ! O and one of ^ > v <")
    if any(c not in WALLS for c in rows[0] + rows[-1] + "".join(r[0] + r[-1] for r in rows)):
        raise ValueError("Keep a solid wall around the outside")
    return tuple("".join(c if c in WALLS else "." for c in row) for row in rows)


class Maze:
    def __init__(self, rows):
        self.rows = _floor(rows)
        self.cells = [
            (x, y) for y, row in enumerate(self.rows) for x, c in enumerate(row) if c == "."
        ]
        ids = {p: i for i, p in enumerate(self.cells)}
        self.edges = [
            tuple(ids.get((x + dx, y + dy), 255) for dx, dy in VECTORS) for x, y in self.cells
        ]
        if not self.cells or len(self.cells) > 35:
            raise ValueError("Use 1 to 35 open squares in the maze")
        if len(self.distances(0)) != len(self.cells):
            raise ValueError("All open squares must connect")
        # Reversing the camera along a directed edge costs no extra frames.
        self.strides = [
            (p, d) for p, links in enumerate(self.edges) for d in range(4) if links[d] != 255
        ]
        stills = len(self.cells) * TURN * 4
        self.walk = min(10, 1 + (MAX_FRAMES - stills) // max(1, len(self.strides)))
        self.first_walk = {
            pose: stills + i * (self.walk - 1) for i, pose in enumerate(self.strides)
        }
        self.frames = stills + len(self.strides) * (self.walk - 1)

    def distances(self, start):
        frontier = deque([start])
        d = {start: 0}
        while frontier:
            p = frontier.popleft()
            for q in self.edges[p]:
                if q != 255 and q not in d:
                    d[q] = d[p] + 1
                    frontier.append(q)
        return d

    def corridor(self, cell, direction):
        result = []
        q = self.edges[cell][direction]
        while q != 255:
            result.append(q)
            q = self.edges[q][direction]
        return result


@dataclass(frozen=True)
class Pose:
    cell: int
    direction: int
    mask: int

    @property
    def code(self):
        return self.mask * 256 + self.cell * 4 + self.direction

    @property
    def frame(self):
        return (4 * self.cell + self.direction) * TURN


class Night:
    def __init__(self, maze, spec):
        _keys(spec, {"name", "light", "rows"}, {"music"}, "night")
        _label(spec["name"], "Night name")
        if spec["light"] not in tuple(LIGHTS):
            raise ValueError("Choose dusk, tide or dawn for the light")
        soundtrack.validate(spec.get("music", "auto"))
        if _floor(spec["rows"]) != maze.rows:
            raise ValueError("The walls must match across all nights")
        self.maze, self.spec = maze, spec
        marks = [spec["rows"][y][x] for x, y in maze.cells]
        starts = [i for i, c in enumerate(marks) if c in HEADINGS]
        if len(starts) != 1 or marks.count("O") != 1 or "M" not in marks:
            raise ValueError("Add one facing arrow, one O arch and at least one M moth")
        moths = [i for i, c in enumerate(marks) if c == "M"]
        thorns = [i for i, c in enumerate(marks) if c == "!"]
        self.count = len(moths)
        self.goals = (1 << self.count) - 1
        self.objects = moths + thorns
        if len(self.objects) > 6:
            raise ValueError("Use at most six moths and briars combined")
        self.bits = {p: 1 << i for i, p in enumerate(self.objects)}
        self.exit = marks.index("O")
        self.start = Pose(starts[0], HEADINGS.index(marks[starts[0]]), (1 << len(self.objects)) - 1)
        self._solve()

    def target(self, pose):
        for p in self.maze.corridor(pose.cell, pose.direction):
            if p == self.exit and pose.mask & self.goals:
                break
            if (bit := self.bits.get(p, 0)) & pose.mask:
                return bit
        return 0

    def won(self, pose):
        return pose.cell == self.exit and not (pose.mask & self.goals)

    def options(self, pose):
        p, d, m = pose.cell, pose.direction, pose.mask
        if self.won(pose):
            return
        target = self.target(pose)
        if target:
            yield "a", Pose(p, d, m ^ target)
        for key, heading in (("up", d), ("down", d ^ 2)):
            q = self.maze.edges[p][heading]
            if q == 255 or (q == self.exit and m & self.goals):
                continue
            bit = self.bits.get(q, 0)
            if not (bit & m & ~self.goals):
                yield key, Pose(q, d, m & ~bit)
        yield "left", Pose(p, (d - 1) % 4, m)
        yield "right", Pose(p, (d + 1) % 4, m)

    def _solve(self):
        """Traverse the actual state graph, including backsteps and remote calls."""
        incoming = {self.start: []}
        win = []
        queue = deque([self.start])
        while queue:
            pose = queue.popleft()
            if self.won(pose):
                win.append(pose)
            for button, nxt in self.options(pose):
                if nxt not in incoming:
                    queue.append(nxt)
                    incoming[nxt] = []
                incoming[nxt].append((button, pose))
        distance = {p: 0 for p in win}
        queue = deque(win)
        while queue:
            p = queue.popleft()
            for _, prev in incoming[p]:
                if prev not in distance:
                    distance[prev] = distance[p] + 1
                    queue.append(prev)
        if self.start not in distance:
            raise ValueError(
                f"{self.spec['name']} has no route. Check the arch isn't blocking a moth."
            )
        if len(incoming) != len(distance):
            raise ValueError("A player can get stuck. Change the arch or moth placement")
        self.guide = bytearray(16384)
        for pose, steps in distance.items():
            if not steps:
                continue
            choices = [
                COMMANDS.index(key) for key, nxt in self.options(pose) if distance[nxt] == steps - 1
            ]
            self.guide[pose.code] = min(choices)
        self.route = []
        pose = self.start
        while not self.won(pose):
            key = COMMANDS[self.guide[pose.code]]
            pose = dict(self.options(pose))[key]
            self.route.append((key, pose))
        self.states = len(distance)


def parse(spec):
    _keys(spec, {"title", "nights"}, {"seed"}, "game")
    _label(spec["title"], "Title")
    if "seed" in spec and type(spec["seed"]) not in (int, str):
        raise ValueError("Seed should be an integer or a word")
    nights = spec["nights"]
    if not isinstance(nights, list) or not 1 <= len(nights) <= 5:
        raise ValueError("Make 1 to 5 nights")
    if not isinstance(nights[0], dict) or "rows" not in nights[0]:
        raise ValueError("The first night needs rows")
    maze = Maze(nights[0]["rows"])
    return maze, [Night(maze, n) for n in nights]


def generate(seed="moon", title="MOTHLIGHT", count=3):
    title = " ".join(title.upper().split())
    _label(title, "Title")
    if type(count) != int or not 1 <= count <= 5:
        raise ValueError("Make 1 to 5 nights")
    rng = random.Random(str(seed))
    maze = Maze(_maze(rng))
    views = [(len(maze.corridor(p, d)), rng.random(), p, d) for p, d in maze.strides]
    choices = sorted(views, reverse=True)
    distant = {p: maze.distances(p) for p in range(len(maze.cells))}
    leaves = [p for p, links in enumerate(maze.edges) if links.count(255) == 3]
    # When every hall loops, reserve any square that isn't a cut vertex.
    if not leaves:
        for p in range(len(maze.cells)):
            x, y = maze.cells[p]
            rows = list(maze.rows)
            rows[y] = rows[y][:x] + "#" + rows[y][x + 1 :]
            try:
                Maze(rows)
            except ValueError:
                continue
            leaves.append(p)
    identity = soundtrack.signature(seed, title)
    nights = []
    starts = set()
    for i in range(count):
        # Put the first moth in sight and leave room to learn walking.
        _, _, start, facing = next(
            v
            for v in choices
            if v[2] not in starts
            and any(p not in (v[2], *maze.corridor(v[2], v[3])[:2]) for p in leaves)
        )
        starts.add(start)
        line = maze.corridor(start, facing)
        first = line[min(1, len(line) - 1)]
        gate = max(
            (p for p in leaves if p not in (start, *line[:2])),
            key=lambda p: distant[start][p] + 2 * rng.random(),
        )
        picks = [start, first, gate]
        for _ in range(min(1 + i, 3)):
            picks.append(
                max(
                    (p for p in distant if p not in picks),
                    key=lambda p: min(distant[p][q] for q in picks) + rng.random(),
                )
            )
        thorns = []
        for _ in range(min(i, 2)):
            thorns.append(
                max(
                    (p for p in distant if p not in (*picks, *thorns, *line[:2])),
                    key=lambda p: (
                        sum(
                            distant[a][p] + distant[p][b] == distant[a][b]
                            for a in picks
                            for b in picks
                        )
                        + rng.random()
                    ),
                )
            )
        rows = [list(r) for r in maze.rows]
        for p, mark in zip(
            picks + thorns,
            HEADINGS[facing] + "MO" + "M" * (len(picks) - 3) + "!" * len(thorns),
            strict=True,
        ):
            x, y = maze.cells[p]
            rows[y][x] = mark
        light = ("dusk", "tide", "dawn", "tide", "dusk")[i]
        nights.append(
            {
                "name": ("VESPERS", "HIGH TIDE", "DAYBREAK", "BLUE HOUR", "ECLIPSE")[i],
                "light": light,
                "rows": ["".join(r) for r in rows],
                "music": soundtrack.arrange(identity, LIGHTS[light], i),
            }
        )
    return {"title": title, "seed": seed, "nights": nights}

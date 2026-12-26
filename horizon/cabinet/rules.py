"""Small deterministic search model, independent of the cartridge implementation."""

from collections import deque
from heapq import heappush, heappop
import re
from soundtrack import validate

DIRS = ((0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (1, 1), (-1, 1), (-1, -1))


def cell(pt):
    if (
        type(pt) != list
        or len(pt) != 2
        or any(type(n) != int or not 0 <= n <= 6 for n in pt)
    ):
        raise ValueError(f"Use a column and row from 0 to 6. Got {pt!r}")
    return pt[1] * 7 + pt[0]


def neighbor(p, d):
    dx, dz = DIRS[d]
    x = p % 7 + dx
    z = p // 7 + dz
    return x + z * 7 if 0 <= x < 7 and 0 <= z < 7 else -1


def distance(a, b):
    return abs(a % 7 - b % 7) + abs(a // 7 - b // 7)


class Board:
    def __init__(self, mode, s):
        self.mode = mode
        required_fields = {"name", "start", "exit", "limit", "terrain"}
        if not isinstance(s, dict) or required_fields - set(s):
            raise ValueError("Each stage needs a name, start, exit, limit and terrain")
        from .places import PLACES

        if "place" in s and (
            not isinstance(s["place"], str) or s["place"] not in PLACES
        ):
            raise ValueError("Unknown backdrop")
        if "variation" in s and (
            type(s["variation"]) is not int or not 0 <= s["variation"] < 15
        ):
            raise ValueError("Stage variation must be 0 to 14")
        check_name(s["name"])
        self.spec = s
        if s.get("mood", "original") not in (
            "original",
            "dusk",
            "daylight",
            "nocturne",
            "contrast",
        ):
            raise ValueError("Unknown stage mood")
        validate(s.get("music", "auto"))
        if type(s["limit"]) != int or not 1 <= s["limit"] <= 99:
            raise ValueError("Use a move budget from 1 to 99")
        required = {
            "vault": {"keys", "guards"},
            "flight": {"rings"},
            "slide": {"crates", "pads"},
            "tactics": {"enemies"},
            "golf": set(),
        }[mode]
        if (
            set(s)
            - {
                "name",
                "start",
                "exit",
                "limit",
                "terrain",
                "music",
                "mood",
                "place",
                "variation",
            }
            != required
        ):
            raise ValueError(f"Check the pieces in {mode}. Expected {sorted(required)}")
        if any(type(s[k]) != list for k in required):
            raise ValueError("Write the pieces as arrays of coordinates")
        grid = s["terrain"]
        if (
            type(grid) != list
            or len(grid) != 7
            or not all(
                isinstance(row, str) and re.fullmatch("[.#~=012]{7}", row)
                for row in grid
            )
        ):
            raise ValueError("Each course needs seven rows of seven terrain symbols")
        self.h = "".join(grid)
        self.a = cell(s["start"])
        self.b = cell(s["exit"])

        def pts(k):
            return tuple(cell(p) for p in s.get(k, []))

        self.keys = pts("keys")
        self.guards = [tuple(cell(pt) for pt in group) for group in s.get("guards", [])]
        self.enemies = pts("enemies")
        self.crates = pts("crates")
        self.pads = pts("pads")
        self.rings = []
        for r in s.get("rings", []):
            if (
                type(r) != list
                or len(r) != 3
                or type(r[2]) != int
                or r[2] not in (0, 1)
            ):
                raise ValueError("Write each ring as [column, row, altitude 0 or 1]")
            self.rings.append((cell(r[:2]), r[2]))
        if mode == "vault":
            if (
                not 1 <= len(self.keys) <= 4
                or len(self.guards) > 2
                or any(
                    len(g) != 4 or any(distance(g[i], g[i - 1]) > 1 for i in range(4))
                    for g in self.guards
                )
            ):
                raise ValueError("Use 1–4 keys and up to two four-step patrol loops")
        if mode == "flight" and not 1 <= len(self.rings) <= 5:
            raise ValueError("Use 1–5 rings")
        if mode == "tactics" and not 1 <= len(self.enemies) <= 3:
            raise ValueError("Use 1–3 foes")
        if mode == "slide" and (
            not 1 <= len(self.crates) <= 3
            or len(self.pads) != len(self.crates)
            or self.b != self.pads[0]
        ):
            raise ValueError(
                "Use 1–3 pairs of crates and pads. Set exit to the first pad"
            )
        pieces = [
            self.a,
            *self.keys,
            *self.pads,
            *self.crates,
            *self.enemies,
            *[r[0] for r in self.rings],
        ]
        if self.mode != "slide":
            pieces.append(self.b)
        if len(set(pieces)) != len(pieces):
            raise ValueError("Two pieces start in the same place")
        if self.a in [g[0] for g in self.guards] or any(
            self.h[p] in "~#" for p in pieces + sum([list(g) for g in self.guards], [])
        ):
            raise ValueError("Place actors on clear ground")
        if mode == "tactics":
            self.chase = {}
            self.steps = [[self.go(here, d) for d in range(4)] for here in range(49)]
        if mode == "flight" and self.h[self.a] == "2":
            raise ValueError("Start the plane on a low tile")
        self.init = (
            self.a,
            0,
            0,
            self.crates if mode == "slide" else tuple((p, 2) for p in self.enemies),
            3,
            1,
        )

    def height(self, p):
        ch = self.h[p]
        return int(ch) if ch.isdigit() else 0

    def go(self, p, d):
        q = neighbor(p, d)
        if q < 0 or self.h[q] in "~#" or abs(self.height(p) - self.height(q)) > 1:
            return -1
        return q

    def putt(self, p, d, force):
        # Each tile costs one, climbing costs two and downhill travel is free.
        while force:
            q = neighbor(p, d)
            if q < 0 or self.h[q] in "~#":
                return p
            dh = self.height(q) - self.height(p)
            if dh > 1 or force < 1 + dh:
                return p
            p = q
            force = max(0, force - 1 - dh)
            if p == self.b and force <= 1:
                break
        return p

    def step(self, state, cmd):
        p, phase, items, mobs, hp, potion = state
        q = p
        if self.mode == "golf":
            q = self.putt(p, *cmd)
            if q == p:
                return
        elif cmd < 4:
            q = neighbor(p, cmd) if self.mode == "flight" else self.go(p, cmd)
            if q < 0:
                return
        if self.mode == "vault":
            for path in self.guards:
                here, after = path[phase], path[(phase + 1) % 4]
                if q == after or (q == here and p == after):
                    return
            if q in self.keys:
                items |= 1 << self.keys.index(q)
            phase = (phase + 1) % 4
        elif self.mode == "flight":
            if cmd == 4:
                phase ^= 1
            if not phase and self.h[q] in "2#":
                return
            if items < len(self.rings) and self.rings[items] == (q, phase):
                items += 1
        elif self.mode == "slide":
            if q in mobs:
                dest = self.go(q, cmd)
                if dest < 0 or dest in mobs:
                    return
                while self.h[dest] == "=" and dest not in self.pads:
                    other = self.go(dest, cmd)
                    if other < 0 or other in mobs:
                        break
                    dest = other
                mobs = tuple(dest if a == q else a for a in mobs)
        elif self.mode == "tactics":
            troops = list(mobs)
            if cmd == 4:
                for i, (a, life) in enumerate(troops):
                    if life and distance(a, p) == 1:
                        troops[i] = (a, life - 1)
                        break
                else:
                    return
            elif cmd == 5:
                if not potion or hp == 3:
                    return
                potion = 0
                hp = 3
            elif any(a == q and life for a, life in troops):
                return
            for i, (a, life) in enumerate(troops):
                if not life:
                    continue
                if phase:
                    if distance(a, q) == 1:
                        hp -= 1
                elif distance(a, q) > 1:
                    if (a, q) not in self.chase:
                        gap = distance(a, q)
                        self.chase[a, q] = tuple(
                            b for b in self.steps[a] if b >= 0 and distance(b, q) < gap
                        )
                    for b in self.chase[a, q]:
                        if all(b != pos or not n for pos, n in troops):
                            troops[i] = (b, life)
                            break
            if hp <= 0:
                return
            mobs = tuple(troops)
            phase ^= 1
        return q, phase, items, mobs, hp, potion

    def won(self, state):
        p, _, items, mobs, *_ = state
        if self.mode == "slide":
            return set(mobs) == set(self.pads)
        if p != self.b:
            return False
        if self.mode == "vault":
            return items == (1 << len(self.keys)) - 1
        if self.mode == "flight":
            return items == len(self.rings)
        if self.mode == "tactics":
            return all(not life for _, life in mobs)
        return True

    def battle_route(self):
        """A* with the same directional tie-breaks as the handheld guide.

        A turn moves, strikes, or heals. No winning route can use fewer
        turns than an empty walk to the arch plus one hit per enemy heart.
        Order equal estimates by the buttons pressed so the browser, the handheld
        guide and this solver return the same route.
        """
        budget = self.spec["limit"]
        distance_left = [budget + 1] * 49
        distance_left[self.b] = 0
        frontier = deque([self.b])
        while frontier:
            p = frontier.popleft()
            for other in self.steps[p]:
                if other >= 0 and distance_left[other] > distance_left[p] + 1:
                    distance_left[other] = distance_left[p] + 1
                    frontier.append(other)
        queue = [(0, b"", self.init)]
        visited = set()
        while queue:
            cost, path, state = heappop(queue)
            if state in visited:
                continue
            if self.won(state):
                return list(path)
            if len(visited) >= 200000:
                raise ValueError("Simplify the battle to stay under 200,000 states")
            visited.add(state)
            steps = len(path) + 1
            for cmd in range(6):
                new = self.step(state, cmd)
                if new is None or new in visited:
                    continue
                bound = steps + distance_left[new[0]] + sum(life for _, life in new[3])
                if bound <= budget:
                    heappush(queue, (bound, path + bytes([cmd]), new))
        raise ValueError("No winning route within the move budget")

    def solve(self):
        if self.mode == "tactics":
            return self.battle_route()
        choices = range(
            {"vault": 5, "golf": 0, "slide": 4, "flight": 5, "tactics": 6}[self.mode]
        )
        if self.mode == "golf":
            choices = [(d, p) for p in range(1, 7) for d in range(8)]
        queue = deque([(self.init, [])])
        seen = {self.init}
        while queue:
            state, path = queue.popleft()
            if len(path) >= self.spec["limit"]:
                continue
            for cmd in choices:
                new = self.step(state, cmd)
                if new is None or new in seen:
                    continue
                if self.won(new):
                    return path + [cmd]
                if len(seen) > 200000:
                    raise ValueError(
                        "Simplify the board to keep the search under 200,000 states"
                    )
                seen.add(new)
                queue.append((new, path + [cmd]))
        raise ValueError("No winning route within the move budget")


def check_name(s):
    if (
        not isinstance(s, str)
        or not re.fullmatch(r"[A-Z0-9 ]{1,16}", s)
        or not s.strip()
    ):
        raise ValueError("Use a name of 1–16 uppercase letters, digits and spaces")

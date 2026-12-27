"""Reconstruct playable geometry for standalone cartridge benchmarks and video.

Only coordinates and goal rules are needed. The simulator reads the original
pixels and music directly from the supplied ROM. No scene is re-rendered.
"""

import json
from hashlib import sha256


def text(data):
    return data.split(b"\0", 1)[0].decode("ascii")


def flights(data):
    from firmament import build, routes

    build.validate(data)
    spec = dict(title=text(data[0x4000:0x400F]), routes=[])

    def signed(n):
        return n - 256 if n > 127 else n

    for i in range(data[0x4010]):
        p = data[0x4100 + i * 256 : 0x4200 + i * 256]
        n, need, speed, light, radius = p[16:21]
        if light >= len(routes.LIGHTS) or n > 28:
            raise ValueError("Bad route header")
        gates = [
            dict(x=signed(p[j]), height=p[j + 1], bend=signed(p[j + 2]))
            for j in range(32, 32 + 3 * n, 3)
        ]
        spec["routes"].append(
            dict(
                name=text(p[:14]),
                need=need,
                speed=speed,
                light=list(routes.LIGHTS)[light],
                radius=radius,
                gates=gates,
            )
        )
    if data[0x4028:0x4030] == b"RESCUE01":
        for i, route in enumerate(spec["routes"]):
            duration = data[0x4119 + i * 256]
            if duration:
                route["hover"] = duration
    routes.check(spec)
    return spec


def dungeon(data):
    from depths import layout, build, stone

    build.validate(data)
    spec = dict(title=text(data[0x4000:0x400F]), nights=[])
    if not 1 <= data[0x4012] <= 35:
        raise ValueError("Unexpected floor size")
    cells = []
    for i in range(data[0x4012]):
        x, y = data[0x4100 + 2 * i : 0x4102 + 2 * i]
        if any(not 8 <= v <= 38 or v % 5 != 3 for v in (x, y)):
            raise ValueError("Unexpected chart coordinate")
        cells.append((x // 5, y // 5))
    for i in range(data[0x4010]):
        rows = [list("#########") for _ in range(9)]

        def place(n, value):
            if n >= len(cells):
                raise ValueError("Unknown floor position")
            x, y = cells[n]
            rows[y][x] = value

        for j in range(len(cells)):
            place(j, ".")
        p = data[0x4300 + i * 256 : 0x4400 + i * 256]
        if p[1] >= 4 or not 1 <= p[4] <= p[5] <= 6:
            raise ValueError("Bad placement list")
        place(p[0], layout.HEADINGS[p[1]])
        place(p[6], "O")
        for j in range(p[5]):
            place(p[8 + j], "M" if j < p[4] else "!")
        light = next(
            (k for k in layout.LIGHTS if stone.hardware(stone.colors(k)) == p[32:96]),
            None,
        )
        if not light:
            raise ValueError("Unknown lighting")
        spec["nights"].append(
            dict(name=text(p[16:32]), light=light, rows=["".join(s) for s in rows])
        )
    maze, nights = layout.parse(spec)
    if maze.cells != cells or maze.walk != data[0x4011]:
        raise ValueError("Movement and chart disagree")
    for i, w in enumerate(nights):
        if bytes(w.guide) != data[(i + 2) * 16384 : (i + 3) * 16384]:
            raise ValueError("Guide does not match the floor")
    return spec


def bench(path, folder):
    data = path.read_bytes()
    if data[0x4020:0x4028] == b"TTFLY001":
        from firmament.replay import play

        rows = play(data, flights(data))
        report = dict(sha256=sha256(data).hexdigest(), routes=rows)
        for w in rows:
            print(
                w["name"],
                w["pilots"] if "pilots" in w else w["rings"],
                "pilots saved," if "pilots" in w else "rings,",
                w["flight_frames"],
                "flight frames,",
                w["peak_objects_per_line"],
                "peak sprites per line,",
                w["profile"]["draw_finish_ly"]["p95"],
                "p95 draw scanline,",
                w["profile"]["late_loops"],
                "late loops in sampled interval",
            )
    else:
        from depths.replay import play

        report = play(data, dungeon(data))
        print(
            report["pixel_frames"],
            "frames compared with the cartridge,",
            report["walk"],
            "views per step",
        )
    target = folder / "camera.json"
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Report", target.resolve())


def take(camera, rom):
    from firmament.replay import steer

    routes = flights(rom)["routes"]
    rescue = rom[0x4028:0x4030] == b"RESCUE01"
    # Show the opening, then cut between complete approaches from up to three
    # different skies. Each course starts through the real route selector.
    camera.pad(185)
    camera.pad(48, "", True)
    n = min(3, len(routes))
    for i in range(n):
        if i:
            for key in (
                ("start", "b", "right") if camera.m[0xC500] == 1 else ("b", "right")
            ):
                camera.pad(4, key)
                camera.pad(24)
        if camera.m[0xC500] or camera.m[0xC507] != i:
            raise ValueError("Could not select the flight")
        end = 48 + (i + 1) * 852 // n
        camera.pad(4, "a", True)
        while len(camera.shots) < end:
            state = camera.m[0xC500:0xC520]
            if state[0] == 1:
                controls = steer(state, routes[i])
                if rescue:
                    motion = [k for k in controls.split() if k not in ("a", "b")]
                    motion.append("a" if state[4] & 1 and state[3] >= 210 else "b")
                    controls = " ".join(motion)
                camera.pad(1, controls, True)
            elif state[0] in (3, 4):
                # On a very short course the next Start action advances.
                if i + 1 < n:
                    camera.pad(3, "b")
                    camera.pad(20)
                    camera.pad(3, "a")
                    camera.pad(10)
                else:
                    camera.pad(min(35, end - len(camera.shots)), "", True)
                    if len(camera.shots) < end:
                        camera.pad(3, "b")
                        camera.pad(18)
                        camera.pad(3, "a")
                        camera.pad(10)
            else:
                raise ValueError("Unexpected flight mode in the recorder")

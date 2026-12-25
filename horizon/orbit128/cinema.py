"""Generate a camera path from projected map anchors, independent of frame rate."""

from .world import WorldError, cells, directions, patrol_cells

# One copy in the director bank alongside the sprite loader. This fits
# 8 shots at 240 ticks, the return to the player, and a landing mask.
MAGIC = b"TTFILM01"
SIZE = 6144
TRACK = 237
RETURN = 48

# 21 custom positions plus the regular north-facing Ground view. The
# final 48 ticks are unchanged. Use two ticks per projection, then settle on Ground for six.
# Keep the middle pose 1/256 above Survey. That way every custom view
# has its own anchor key and cannot alias a compressed gameplay view.
DIVE = tuple(
    (512 + (i == 11) - (512 * i * i * (66 - 2 * i) + 5324) // 10648) / 256
    for i in range(1, 22)
)
DIVE_PAGE = {lens: i % 2 for i, lens in enumerate(DIVE, 1)}


def dive(w):
    # Finish the last quarter of a circle on the descent, easing into
    # north. Straight shots keep the route upright all the way down.
    scene = w["cinema"]
    circle = scene["shots"][-1].get("circle")
    orbit = scene.get("orbit") and len(scene["shots"]) == 1
    direction = 1 if circle == "left" else -1 if circle == "right" or orbit else 0
    offsets = (15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 1, 1, 0, 0)
    return [
        (direction * n * (w["views"] // 64) % w["views"], lens)
        for n, lens in zip(offsets, DIVE, strict=True)
    ]


def settings(raw, pickups, views):
    if not isinstance(raw, dict) or raw.keys() - {
        "zoom",
        "flight",
        "shots",
        "orbit",
        "light",
        "smooth",
        "pocket",
        "dive",
        "ease",
    }:
        raise WorldError(
            "cinema accepts zoom, flight, orbit, light, dive, smooth, pocket, ease and shots"
        )
    zoom, flight, shots = raw.get("zoom", True), raw.get("flight"), raw.get("shots", [])
    if type(zoom) is not bool:
        raise WorldError("cinema.zoom must be true or false")
    if flight is not None and (type(flight) is not int or not 0 <= flight <= pickups):
        raise WorldError(
            f"cinema.flight must be null or an integer from 0 to {pickups}"
        )
    if not isinstance(shots, list) or len(shots) > 8:
        raise WorldError("cinema.shots takes up to 8 shots")
    limits = {
        "x": (0, 14),
        "z": (0, 14),
        "lens": (0, 2),
        "frames": (12, 480 if views == 128 else 240),
    }
    for n, shot in enumerate(shots, 1):
        if not isinstance(shot, dict) or shot.keys() - {"circle"} != limits.keys():
            raise WorldError(f"Camera shot {n} needs x, z, lens and frames")
        if "circle" in shot:
            if shot["circle"] not in ("left", "right", "swing-left", "swing-right"):
                raise WorldError(
                    f"Camera shot {n} circle needs left or right, or swing-left or swing-right"
                )
            if n == 1 and raw.get("orbit"):
                raise WorldError("Use circle or the opening orbit, not both in shot 1")
            minimum = views * 2 + 1 + (48 if n > 1 else 0)
            if type(shot["frames"]) is not int or shot["frames"] < minimum:
                raise WorldError(
                    f"Camera shot {n} needs at least {minimum} frames to circle"
                )
        for key, (lo, hi) in limits.items():
            if type(shot[key]) is not int or not lo <= shot[key] <= hi:
                raise WorldError(
                    f"Camera shot {n} needs integer {key} from {lo} to {hi}"
                )
    orbit = raw.get("orbit", False)
    if type(orbit) is not bool:
        raise WorldError("cinema.orbit must be true or false")
    if orbit and (
        not shots or shots[0]["lens"] != 2 or shots[0]["frames"] < 2 * views + 1
    ):
        raise WorldError(
            f"An opening orbit needs a sky shot first (lens 2, at least {2 * views + 1} frames)"
        )
    result = {"zoom": zoom, "flight": flight, "shots": shots, "orbit": orbit}
    if "ease" in raw:
        if type(raw["ease"]) is not bool or views != 64:
            raise WorldError("cinema.ease is a boolean for 64-view input only")
        result["ease"] = raw["ease"]
    if "dive" in raw:
        if type(raw["dive"]) is not bool:
            raise WorldError("cinema.dive must be true or false")
        if raw["dive"] and (
            views not in (64, 128) or not shots or shots[-1]["lens"] != 2
        ):
            raise WorldError("A dive needs 64 views and a final Sky shot")
        result["dive"] = raw["dive"]
    if "pocket" in raw:
        if type(raw["pocket"]) is not bool:
            raise WorldError("cinema.pocket must be true or false")
        if raw["pocket"] and views not in (64, 128):
            raise WorldError("Pocket needs 64 views")
        result["pocket"] = raw["pocket"]
    if "smooth" in raw:
        if type(raw["smooth"]) is not bool:
            raise WorldError("cinema.smooth must be true or false")
        if raw["smooth"] and views not in (64, 128):
            raise WorldError("Smooth turns need 64 views")
        result["smooth"] = raw["smooth"]
    if "light" in raw:
        if raw["light"] not in ("dawn", "mist") or not shots:
            raise WorldError("cinema.light needs a shot and either dawn or mist")
        result["light"] = raw["light"]
    return result


def lighting(w, payload):
    """CGB 5-bit colour keys. The last stage reuses the daylight palette."""
    import struct

    light = w.get("cinema", {}).get("light")
    if not light:
        return b""
    source = struct.unpack_from("<28H", payload, 6082)
    result = bytearray([0x71])
    for step in range(16):
        for ink in source:
            r, g, b = ink & 31, (ink >> 5) & 31, (ink >> 10) & 31
            if light == "dawn":
                luma = (2 * r + 3 * g + b) // 6
                shade = (r * 4 // 8 + 2, g * 3 // 8 + 2, b * 4 // 8 + 6 + luma // 5)
            else:
                shade = (r // 3 + 15, g // 3 + 18, b // 3 + 20)
            channels = [
                (start * (16 - step) + end * step + 8) // 16
                for start, end in zip(shade, (r, g, b))
            ]
            result.extend(
                struct.pack("<H", channels[0] | channels[1] << 5 | channels[2] << 10)
            )
    return bytes(result)


def lenses(w):
    n = w["views"]
    for lens in range(3 if "cinema" in w else 1):
        for i in range(n):
            yield i, lens
    if "cinema" in w:
        for grade in (1, 2, 3, 5, 6, 7):
            for i in range(0, n, n // 4):
                yield i, grade / 4
        if w["cinema"].get("dive"):
            yield from dive(w)


def pocket(w):
    return w.get("cinema", {}).get("pocket", False)


def banks(w):
    if "cinema" in w:
        return 256 if w["views"] == 128 or w["views"] == 64 and not pocket(w) else 128
    return 2 * w["views"]


def pose(code, w=None):
    """Unpack one opening projection into its bearing and lens."""
    if 200 <= code <= 220:
        return dive(w)[code - 200]
    if code <= 8:
        return 0, code / 4
    if w and w["views"] == 128:
        return (code & 255) - 8, 2 - (code >> 8)
    layer, angle = divmod(code - 8, 64)
    return angle, 2 - layer


def track(w, pages):
    shots = w.get("cinema", {}).get("shots", [])
    if not shots:
        return b""
    projections = dict(zip(lenses(w), pages, strict=True))
    camera = bytearray()
    start = cells(w).index("@")
    home = {"x": start % 15, "z": start // 15, "lens": 0, "frames": RETURN}
    prev = shots[0]
    for j, target in enumerate([*shots, home]):
        if target is home and w["cinema"].get("dive"):
            for code in [*range(200, 221), 0, 0, 0]:
                buf = projections[pose(code, w)]
                mix = max(0, int(pose(code, w)[1] * 256) - 256)
                frame = bytearray([code])
                for axis, center, wide in ((0, 80, 48), (1, 72, 32)):
                    follow = min(96, max(0, buf[5632 + 2 * start + axis] - center))
                    frame.append((wide * mix + follow * (256 - mix) + 128) // 256)
                camera.extend(frame * 2)
            continue
        length = target["frames"]
        circle = target.get("circle")
        # Glide to the subject before tracking it. All zoom changes
        # happen at north where the intermediate projections exist.
        swing = bool(circle and circle.startswith("swing-"))
        # A swing between subjects at the same zoom travels for the whole shot.
        # Do not pan and change lenses simultaneously at a non-cardinal angle.
        travel = swing and prev["lens"] == target["lens"]
        approach = 48 if j and circle and not travel else 0
        pan = approach or length
        duration = pan**3
        for tick in range(1, length + 1):
            # Smoothstep keeps the contact points still at each end of a shot.
            frame = min(tick, pan)
            i = frame * frame * (3 * pan - 2 * frame)
            # Keep all arithmetic integral, including ties on a descending pan.
            t = duration - i
            grade = (8 * (prev["lens"] * t + target["lens"] * i) + duration) // (
                2 * duration
            )
            # A projection swap needs two VBlanks. For a fast two-lens
            # move, leave two ticks per view and always alternate VRAM
            # pages. Jumping three grades still flips the page bit.
            if pan < 23 and abs(prev["lens"] - target["lens"]) == 2:
                grades = (
                    (0, 1, 4, 7, 8)
                    if pan < 14
                    else (0, 1, 2, 3, 6, 7, 8)
                    if pan < 18
                    else range(9)
                )
                grade = grades[tick * len(grades) // (pan + 1)]
                if prev["lens"] == 2:
                    grade = 8 - grade
            angle = 0
            if tick > approach and (circle or (not j and w["cinema"].get("orbit"))):
                span = length - approach - 1
                u = tick - approach - 1
                if swing:
                    # Eased quarter turn and return. Integer smoothstep leaves
                    # at least two display frames for every projection swap.
                    leg = 2 * min(u, span - u)
                    q = w["views"] // 4
                    step = (2 * q * leg**2 * (3 * span - 2 * leg) + span**3) // (
                        2 * span**3
                    )
                else:
                    bank = w["cinema"].get("dive") and j == len(shots) - 1
                    step = u * (3 * w["views"] // 4 if bank else w["views"]) // span
                angle = (-step if circle in ("left", "swing-left") else step) % w[
                    "views"
                ]
            code = 8 + (2 - target["lens"]) * 64 + angle if angle else grade
            # Two free upper bits in the scroll pair extend the angle byte.
            # 0..8 are zoom grades and 200..220 are dive frames.
            if w["views"] == 128 and angle:
                code = 8 + angle + ((2 - target["lens"]) << 8)
            camera.append(code & 255)
            buf = projections[pose(code, w)]
            for axis, center, wide in ((0, 80, 48), (1, 72, 32)):

                def anchor(point, axis=axis, center=center, buf=buf):
                    xy = buf[5632 + 2 * (point["z"] * 15 + point["x"]) + axis]
                    return max(0, min(96, xy - center))

                mix = anchor(prev) * t + anchor(target) * i
                k = max(0, grade - 4)
                camera.append(
                    ((4 - k) * mix + wide * k * duration + 2 * duration)
                    // (4 * duration)
                )
            camera[-2] |= (code >> 8 & 1) << 7
            camera[-1] |= (code >> 9 & 1) << 7
        prev = target
    return bytes(camera)


def film_codes(script):
    return [
        a + ((x & 128) << 1) + ((y & 128) << 2)
        for a, x, y in zip(script[::3], script[1::3], script[2::3])
    ]


def program(w, pages):
    scene = w["cinema"]
    path = track(w, pages)
    flights = scene["flight"]
    data = bytearray(MAGIC)
    data.extend(
        [
            int(scene["zoom"]) | (2 if w.get("postcards") else 0),
            255 if flights is None else flights,
        ]
    )
    data.extend((len(path) // 3).to_bytes(2, "little"))
    terrain = cells(w)
    reachable = directions(w, terrain.index(">"))
    lane = patrol_cells(w)
    # Always launch and land on solid ground, even at low tide.
    unstable = {
        15 * e["z"] + e["x"] for e in w.get("crossings", []) + w.get("tides", [])
    }
    for i, c in enumerate(terrain):
        clear = (
            c in ".=@" and i not in lane and i not in unstable and reachable[i] != 255
        )
        data.append(2 if clear else int(c in "*>" or i in lane))
    assert len(data) == TRACK
    data.extend(path)
    # Even eight maximum shots plus the return leave these three bytes.
    assert len(data) <= SIZE - 3
    data = data.ljust(SIZE, b"\0")
    if lane:
        data[-3:] = bytes([lane[0], lane[-1], (lane[1] - lane[0]) & 255])
    return data

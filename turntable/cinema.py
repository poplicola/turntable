"""Generate a camera path from projected map anchors, independent of frame rate."""

from .world import WorldError, cells, directions, patrol_cells

# One copy in the director bank alongside the sprite loader. This fits
# 8 shots at 240 ticks, the return to the player, and a landing mask.
MAGIC = b"TTFILM01"
SIZE = 6144
TRACK = 237
RETURN = 48


def settings(raw, pickups, views):
    if not isinstance(raw, dict) or raw.keys() - {"zoom", "flight", "shots", "orbit", "light"}:
        raise WorldError("cinema accepts zoom, flight, orbit, light and shots")
    zoom, flight, shots = raw.get("zoom", True), raw.get("flight"), raw.get("shots", [])
    if type(zoom) is not bool:
        raise WorldError("cinema.zoom must be true or false")
    if flight is not None and (type(flight) is not int or not 0 <= flight <= pickups):
        raise WorldError(f"cinema.flight must be null or an integer from 0 to {pickups}")
    if not isinstance(shots, list) or len(shots) > 8:
        raise WorldError("cinema.shots takes up to 8 shots")
    limits = {"x": (0, 14), "z": (0, 14), "lens": (0, 2), "frames": (12, 240)}
    for n, shot in enumerate(shots, 1):
        if not isinstance(shot, dict) or shot.keys() - {"circle"} != limits.keys():
            raise WorldError(f"Camera shot {n} needs x, z, lens and frames")
        if "circle" in shot:
            if shot["circle"] not in ("left", "right"):
                raise WorldError(f"Camera shot {n} circle needs left or right")
            if n == 1 and raw.get("orbit"):
                raise WorldError("Use circle or the opening orbit, not both in shot 1")
            minimum = views * 2 + 1 + (48 if n > 1 else 0)
            if type(shot["frames"]) is not int or shot["frames"] < minimum:
                raise WorldError(f"Camera shot {n} needs at least {minimum} frames to circle")
        for key, (lo, hi) in limits.items():
            if type(shot[key]) is not int or not lo <= shot[key] <= hi:
                raise WorldError(f"Camera shot {n} needs integer {key} from {lo} to {hi}")
    orbit = raw.get("orbit", False)
    if type(orbit) is not bool:
        raise WorldError("cinema.orbit must be true or false")
    if orbit and (not shots or shots[0]["lens"] != 2 or shots[0]["frames"] < 2 * views + 1):
        raise WorldError(
            f"An opening orbit needs a sky shot first (lens 2, at least {2 * views + 1} frames)"
        )
    result = {"zoom": zoom, "flight": flight, "shots": shots, "orbit": orbit}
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
                (start * (16 - step) + end * step + 8) // 16 for start, end in zip(shade, (r, g, b))
            ]
            result.extend(struct.pack("<H", channels[0] | channels[1] << 5 | channels[2] << 10))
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


def banks(w):
    if "cinema" in w:
        return 256 if w["views"] == 64 else 128
    return 2 * w["views"]


def pose(code):
    """Unpack one opening projection into its bearing and lens."""
    if code <= 8:
        return 0, code / 4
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
        length = target["frames"]
        circle = target.get("circle")
        # Glide to the subject before tracking it. All zoom changes
        # happen at north where the intermediate projections exist.
        approach = 48 if j and circle else 0
        pan = approach or length
        duration = pan**3
        for tick in range(1, length + 1):
            # Smoothstep keeps the contact points still at each end of a shot.
            frame = min(tick, pan)
            i = frame * frame * (3 * pan - 2 * frame)
            # Keep all arithmetic integral, including ties on a descending pan.
            t = duration - i
            grade = (8 * (prev["lens"] * t + target["lens"] * i) + duration) // (2 * duration)
            # A projection swap needs two VBlanks. For a fast two-lens
            # move, leave two ticks per view and always alternate VRAM
            # pages. Jumping three grades still flips the page bit.
            if pan < 23 and abs(prev["lens"] - target["lens"]) == 2:
                grades = (
                    (0, 1, 4, 7, 8) if pan < 14 else (0, 1, 2, 3, 6, 7, 8) if pan < 18 else range(9)
                )
                grade = grades[tick * len(grades) // (pan + 1)]
                if prev["lens"] == 2:
                    grade = 8 - grade
            angle = 0
            if tick > approach and (circle or (not j and w["cinema"].get("orbit"))):
                step = (tick - approach - 1) * w["views"] // (length - approach - 1)
                angle = (-step if circle == "left" else step) % w["views"]
            code = 8 + (2 - target["lens"]) * 64 + angle if angle else grade
            camera.append(code)
            buf = projections[pose(code)]
            for axis, center, wide in ((0, 80, 48), (1, 72, 32)):

                def anchor(point, axis=axis, center=center, buf=buf):
                    xy = buf[5632 + 2 * (point["z"] * 15 + point["x"]) + axis]
                    return max(0, min(96, xy - center))

                mix = anchor(prev) * t + anchor(target) * i
                k = max(0, grade - 4)
                camera.append(((4 - k) * mix + wide * k * duration + 2 * duration) // (4 * duration))
        prev = target
    return bytes(camera)


def program(w, pages):
    scene = w["cinema"]
    path = track(w, pages)
    flights = scene["flight"]
    data = bytearray(MAGIC)
    data.extend(
        [int(scene["zoom"]) | (2 if w.get("postcards") else 0), 255 if flights is None else flights]
    )
    data.extend((len(path) // 3).to_bytes(2, "little"))
    terrain = cells(w)
    reachable = directions(w, terrain.index(">"))
    lane = patrol_cells(w)
    # Always launch and land on solid ground, even at low tide.
    unstable = {15 * e["z"] + e["x"] for e in w.get("crossings", []) + w.get("tides", [])}
    for i, c in enumerate(terrain):
        clear = c in ".=@" and i not in lane and i not in unstable and reachable[i] != 255
        data.append(2 if clear else int(c in "*>" or i in lane))
    assert len(data) == TRACK
    data.extend(path)
    # Even eight maximum shots plus the return leave these three bytes.
    assert len(data) <= SIZE - 3
    data = data.ljust(SIZE, b"\0")
    if lane:
        data[-3:] = bytes([lane[0], lane[-1], (lane[1] - lane[0]) & 255])
    return data

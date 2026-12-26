"""Listen to the verified Flightway and Mothlight cartridges through the CGB APU."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from channel.link import checksums
from soundcheck import CUES, MIX, mark_pairs, page, waveform
from soundtrack import compile_track, describe

# Offsets in the trace from mixcheck.replay. The six bytes after the game's
# state come from 0xc550..0xc555. The final byte is the low nibble of NR52.
FLAGS, CUE_COUNT, SECTION, SIGNAL, VOICES = 29, 31, 32, 34, 35
KEYS = {"a", "b", "select", "start", "up", "down", "left", "right"}


def kind(rom):
    if rom[0x4020:0x4028] == b"TTFLY001":
        return "flightway"
    if rom[0x4030:0x4038] == b"TTDEPTH1":
        return "depths"


def slots(rom):
    """A flight has geometry at 4100. A dungeon uses that area for its map."""
    if kind(rom) == "flightway":
        # Stock and extended landscape builds use the same route page format.
        size = {512 * 1024: 4, 1024 * 1024: 5}.get(len(rom))
        if (
            not size
            or rom[323] != 192
            or rom[327:330] != bytes((25, size, 0))
            or not 1 <= rom[0x4010] <= 6
        ):
            raise ValueError("Invalid Flightway cartridge or route count")
        copy = bytearray(rom)
        checksums(copy)
        if copy != rom:
            raise ValueError("Invalid Flightway checksum")
        return 0x4180, rom[0x4010], 256
    from depths.build import validate

    validate(rom)
    return 0x4380, rom[0x4010], 256


def location(rom, at, flight):
    if flight:
        from firmament.routes import LIGHTS, THEMES

        light = rom[at + 19]
        if light >= len(LIGHTS):
            raise ValueError("Unknown Flightway lighting")
        raw, theme = rom[at : at + 14], THEMES[list(LIGHTS)[light]]
    else:
        from depths.layout import LIGHTS
        from depths.stone import colors, hardware

        raw = rom[at + 16 : at + 32]
        theme = next(
            (v for k, v in LIGHTS.items() if hardware(colors(k)) == rom[at + 32 : at + 96]), None
        )
        if theme is None:
            raise ValueError("Unknown dungeon lighting")
    return raw.rstrip(b"\0").decode("ascii"), theme


def verified(root, data, digest):
    flight = kind(data) == "flightway"
    offset, count, stride = slots(data)
    proof = json.loads((root / ("results.json" if flight else "verified.json")).read_text())
    rows = json.loads((root / "audio.json").read_text())
    buttons = json.loads((root / "inputs.json").read_text())
    message = "The replay and cartridge disagree. Rebuild the game with playtesting enabled."
    if not isinstance(proof, dict) or proof.get("sha256") != digest:
        raise ValueError(message)
    marks = proof.get("marks") if flight else json.loads((root / "checkpoints.json").read_text())
    results = proof.get("routes" if flight else "nights")
    total = proof.get("frames")
    if not (
        type(total) is int
        and 0 < total <= 300000
        and isinstance(buttons, list)
        and all(
            isinstance(b, dict)
            and type(b.get("frames")) is int
            and b["frames"] > 0
            and isinstance(b.get("buttons"), str)
            and set(b["buttons"].split()) <= KEYS
            for b in buttons
        )
        and sum(b["frames"] for b in buttons) == total
        and isinstance(rows, list)
        and isinstance(results, list)
        and len(rows) == len(results) == count
        and isinstance(marks, list)
        and marks
        and all(isinstance(m, dict) for m in marks)
        and (flight or proof.get("checks") == len(marks))
        and sum(m.get("label") == ("clear" if flight else "win") for m in marks) == count
        and marks[-1].get("frame") == total
    ):
        raise ValueError(message)
    end = None
    for i, (row, result) in enumerate(zip(rows, results)):
        at = offset + stride * i
        name, theme = location(data, at - 128, flight)
        if not (
            isinstance(row, dict)
            and isinstance(result, dict)
            and row.get("name") == result.get("name") == name
            and type(row.get("frame")) is int
            and type(row.get("frames")) is int
            and type(result.get("start")) is int
            and type(result.get("frames")) is int
            and 0 < row["frame"] <= result["start"]
            and (end is None or row["frame"] == end == result["start"])
            and row["frames"] > 0
            and row["frame"] + row["frames"] == result["start"] + result["frames"] <= total
            and isinstance(row.get("cues"), list)
            and all(isinstance(c, dict) and type(c.get("frame")) is int for c in row["cues"])
            and "setting" in row
            and compile_track(row["setting"], theme) == data[at : at + 128]
        ):
            raise ValueError(message)
        end = row["frame"] + row["frames"]
        row.update(
            chapter=i,
            mode=kind(data),
            profile=describe(row["setting"], theme),
            status="captured" if data[at] else "silent by choice",
            seconds=round(row["frames"] / 60, 2),
        )
    if end != total:
        raise ValueError(message)
    return rows, buttons, marks, total


def check_points(trace, marks, flight):
    width = 22 if flight else 7
    for mark in marks:
        f = mark.get("frame")
        if (
            type(f) is not int
            or not 1 <= f <= len(trace)
            or mark.get("state") != trace[f - 1, :width].tolist()
        ):
            raise ValueError("Controller replay differs from the recorded checkpoints")


def signals(row, trace):
    """Use the game's names for the shared driver's cue and mix IDs."""
    first, end = row["frame"], row["frame"] + row["frames"]
    block = trace[first:end]
    if row["mode"] == "flightway":
        names = {2: "target reached", 4: "finish", 8: "brake", 9: "ring", 14: "miss"}
        sections = {2: "boost"}
    else:
        names = {2: "moth", 4: "exit", 11: "briar", 13: "empty lamp", 14: "blocked"}
        sections = {2: "arch open", 3: "briar in sight"}
    events = np.flatnonzero(block[:, CUE_COUNT] != trace[first - 1 : end - 1, CUE_COUNT])
    if [c.get("frame") for c in row["cues"]] != events.tolist():
        raise ValueError("Recorded cue timing differs from the game")
    row["cues"] = []
    for i in events:
        cue = block[i, SIGNAL]
        row["cues"].append({"frame": int(i), "name": names.get(cue, CUES[cue])})
    row["sections"] = list(dict.fromkeys(sections.get(n, MIX[n]) for n in block[:, SECTION]))
    mark_pairs(row)


def save_takes(data, buttons, total, rows, dest, *, root=None, marks=None, original=None):
    from mixcheck import remix, replay

    flight = kind(data) == "flightway"
    offset, _, stride = slots(data)
    for key, mask in (("full", 3), ("music", 1), ("effects", 2)):
        print("Recording", key, flush=True)
        pictures = []
        pcm, trace = replay(remix(data, mask), buttons, total, trace=True, pictures=pictures)
        if mask == 3:
            reference = pictures
            if marks is not None:
                check_points(trace, marks, flight)
            if root and flight and (root / "audio.wav").is_file():
                with TemporaryDirectory() as directory:
                    file = Path(directory) / "play.wav"
                    waveform(pcm[rows[0]["frame"] :], file)
                    if file.read_bytes() != (root / "audio.wav").read_bytes():
                        raise ValueError("Recorded mix differs from the verified build")
        for row in rows:
            i = row["chapter"]
            first, stop = row["frame"], row["frame"] + row["frames"]
            block = trace[first:stop]
            # A shorter sound routine can let the CPU start computing the next
            # gate before the emulator returns. Compare the displayed frames.
            changed = sum(pictures[j] != reference[j] for j in range(first, stop))
            expected = data[offset + stride * i] & mask
            # On a night change the index advances one frame before tune().
            # The previous win can still have active oscillators on that frame.
            after_load = 1 if not flight and i and root and block[0, 0] == 2 else 0
            if not changed and (
                np.any(block[after_load:, FLAGS] != expected)
                or np.any(block[:, 7 if flight else 1] != i)
            ):
                raise ValueError("Wrong active score on " + row["name"])
            stem = f"{i + 1:02d}" if root else "retry"
            path = Path("audio") / f"{stem}-{key}.wav"
            levels = waveform(pcm[first:stop], dest / path)
            if not expected and max(levels):
                raise ValueError("Sound in a muted take for " + row["name"])
            if expected and not max(levels):
                raise ValueError("Unexpected silence in " + row["name"])
            audible = int(np.count_nonzero(np.ptp(pcm[first:stop], axis=1)))
            if mask == 3:
                if (
                    root
                    and (dest / path).read_bytes() != (root / "audio" / f"{stem}.wav").read_bytes()
                ):
                    raise ValueError("Recorded mix differs from the verified build")
                if original is not None and pcm[first:stop].tobytes() != original:
                    raise ValueError("Retry replay differed from the live run")
                signals(row, trace)
                row.update(file=path.as_posix(), levels=levels, audible=audible, takes={})
            row["takes"][key] = {
                "file": path.as_posix(),
                "levels": levels,
                "changed_frames": changed,
                "apu": "".join("0123456789abcdef"[n] for n in block[:, VOICES]),
                "audible": audible,
                "mask": expected,
            }
        del pcm


def missed_rings(pad):
    from firmament.replay import signed

    m = pad.m
    pad.tap("start", 30)
    pad.expect(m[0xC500] == 2 and not m[0xFF25], "Flight did not mute on pause")
    pad.tap("start", 4)
    # Brake and steer towards the edge opposite each ring. After the loss,
    # use the same plane to demonstrate a successful first crossing.
    for _ in range(3800):
        if m[0xC500] != 1:
            break
        pad.act(1, "b left" if signed(m[0xC50A]) >= 0 else "b right")
    pad.expect(m[0xC500] == 4 and not m[0xC505], "Expected to miss every ring")
    pad.act(80)
    pad.tap("a", 5)
    for _ in range(140):
        if m[0xC504]:
            break
        dx = signed(m[0xC50A]) - signed(m[0xC501])
        dy = m[0xC50B] - m[0xC502]
        buttons = ["b"]
        if abs(dx) > 2:
            buttons.append("right" if dx > 0 else "left")
        if abs(dy) > 1:
            buttons.append("up" if dy > 0 else "down")
        pad.act(1, " ".join(buttons))
    pad.expect(m[0xC500] == 1 and m[0xC505] == 1, "Missing ring on retry")
    pad.act(40)


def blocked_move(pad, data, index):
    # Walk towards a wall or briar. Never cross a cleared arch in this take.
    spec = data[0x4300 + index * 256 : 0x4380 + index * 256]
    paths = []
    for turns in range(4):
        cell = spec[0]
        for steps in range(8):
            cell = data[0x4040 + 4 * cell + (spec[1] + turns) % 4]
            if cell == spec[6]:
                break
            if cell == 255 or cell in spec[8 + spec[4] : 8 + spec[5]]:
                paths.append((steps, turns))
                break
    steps, turns = min(paths)
    for _ in range(turns):
        pad.tap("right", 28)
    for _ in range(steps + 1):
        pad.tap("up", 30)
    m = pad.m
    pad.expect(m[0xC50D] in (1, 3), "Expected to be blocked")
    pad.tap("start", 34)
    pad.expect(m[0xC500] == 3 and not m[0xFF25], "Dungeon did not mute on pause")
    pad.tap("a", 48)
    pad.expect(m[0xC500] == 1 and not m[0xC505] and m[0xC502] == spec[0], "Restart failed")


def retry(path, data, rows):
    """Capture a mistake that the winning controller route never makes."""
    from verify import Tester

    offset, _, stride = slots(data)
    focus = next((row for row in rows if data[offset + row["chapter"] * stride] & 2), None)
    if focus is None:
        return
    i = focus["chapter"]
    flight = focus["mode"] == "flightway"
    pad = Tester(path, monitor=True)
    try:
        pad.act(205)
        for _ in range(i):
            pad.tap("right", 20)
        pad.act(24)
        pad.expect(pad.m[0xC507 if flight else 0xC501] == i, "Wrong selection for retry")
        pad.ear.start(
            "Try again · " + focus["name"], focus["setting"], focus["profile"], race=flight
        )
        pad.tap("start", 28)
        if flight:
            missed_rings(pad)
        else:
            blocked_move(pad, data, i)
        row = pad.ear.entries[0]
        row.update(
            chapter=i,
            mode=focus["mode"],
            replay="retry.json",
            seconds=round(row["frames"] / 60, 2),
            status="captured",
        )
        return row, pad.log, pad.ear.clips[0]
    finally:
        pad.gb.stop(False)


def export(path, data, digest, dest):
    root = path.parent
    rows, buttons, marks, total = verified(root, data, digest)
    (dest / "audio").mkdir()
    save_takes(data, buttons, total, rows, dest, root=root, marks=marks)
    extra = retry(path, data, rows)
    if extra:
        print("Recording a mistake and the retry", flush=True)
        row, log, original = extra
        save_takes(data, log, sum(b["frames"] for b in log), [row], dest, original=original)
        (dest / "retry.json").write_text(json.dumps(log, separators=(",", ":")) + "\n")
        rows.append(row)
    (dest / "audio.json").write_text(json.dumps(rows, indent=2) + "\n")
    page(dest, rows)
    return dest / "Listen.html"

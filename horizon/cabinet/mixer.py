"""Replay Pocket Worlds cartridges with the score and effects isolated."""

import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from channel.link import checksums
from soundcheck import CUES, MIX, mark_pairs, page, waveform
from soundtrack import GROOVES, TONES

from .build import check
from .replay import AIM, DIRECTIONS

# mixcheck.replay(trace=True) adds these fields after the gameplay checkpoint.
FLAGS, CUE_COUNT, SECTION, LAST_CUE, VOICES = 29, 31, 32, 34, 35


def slots(data):
    count = data[0x8000]
    size = (1 if count <= 3 else 2 if count <= 7 else 4) << 20
    if count == 1 and len(data) == 1 << 19:
        size = 1 << 19  # Original single-stage cartridges also exist at 1 MiB.
    if not 1 <= count <= 15 or len(data) != size or data[0x8001:0x8009] != b"TTARCADE":
        raise ValueError("Invalid Pocket Worlds stage table")
    copy = bytearray(data)
    checksums(copy)
    if copy != data:
        raise ValueError("Pocket Worlds checksum mismatch")
    return 0x8180, count, 256


def verified(root, data, digest):
    """Bind the project, score bytes, controller log and checkpoints to the build."""
    _, count, _ = slots(data)
    proof = json.loads((root / "solved.json").read_text())
    document = (root / "project.json").read_bytes()
    fail = "Rebuild Pocket Worlds after changing the cartridge, project or replay"
    if (
        not isinstance(proof, dict)
        or proof.get("sha256") != digest
        or proof.get("source") != sha256(document).hexdigest()
    ):
        raise ValueError(fail)
    games = json.loads(document)
    boards = check(games)
    if count != len(boards):
        raise ValueError(fail)
    rows = []
    owners = (game for game in games for _ in game["stages"])
    for i, ((board, record, _), game) in enumerate(zip(boards, owners, strict=True)):
        at = 0x8100 + i * 256
        if data[at : at + 256] != record:
            raise ValueError("Stage or score differs from project.json")
        setting = board.spec.get("music", game.get("music", "auto"))
        score = record[128:]
        profile = "Silent" if not score[0] else "Effects only"
        if score[0] & 1:
            lead = TONES[(score[2] >> 2) & 3].title()
            rhythm = GROOVES[(score[3] >> 1) & 7]
            drums = "No drums" if rhythm == "none" else rhythm.title() + " drums"
            profile = f"{lead} · {drums} · {round(1800 / score[1])} BPM"
        rows.append(
            {
                "stage": i,
                "name": f"{game['title']} · {record[1]} · {board.spec['name']}",
                "setting": setting,
                "profile": profile,
                "mode": board.mode,
            }
        )
    buttons = json.loads((root / "inputs.json").read_text())
    marks = json.loads((root / "checkpoints.json").read_text())
    total = proof.get("frames")
    keys = {"a", "b", "select", "start", *DIRECTIONS}
    if not (
        type(total) is int
        and 0 < total <= 300000
        and isinstance(buttons, list)
        and all(
            isinstance(b, dict)
            and type(b.get("frames")) is int
            and b["frames"] > 0
            and isinstance(b.get("buttons"), str)
            and set(b["buttons"].split()) <= keys
            for b in buttons
        )
        and sum(b["frames"] for b in buttons) == total
        and isinstance(marks, list)
        and len(marks) == proof.get("checks")
        and len(marks) >= 3 * count
    ):
        raise ValueError(fail)
    return rows, boards, buttons, marks, total


def describe(row, trace, first, stop):
    block = trace[first:stop]
    row.update(
        frame=int(first),
        frames=len(block),
        seconds=round(len(block) / 60, 2),
        sections=list(dict.fromkeys(MIX[n] for n in block[:, SECTION])),
        cues=[],
        takes={},
    )
    signals = {
        2: {
            "golf": "cup",
            "flight": "ring",
            "vault": "key",
            "tactics": "heal",
            "slide": "pad",
        }[row["mode"]],
        4: "victory",
        6: "aim or turn" if row["mode"] == "golf" else "turn",
        12: "putt" if row["mode"] == "golf" else "push",
        14: "blocked",
    }
    for j in np.flatnonzero(
        block[:, CUE_COUNT] != trace[first - 1 : stop - 1, CUE_COUNT]
    ):
        cue = block[j, LAST_CUE]
        row["cues"].append({"frame": int(j), "name": signals.get(cue, CUES[cue])})
    mark_pairs(row)


def stage_bounds(rows, trace, marks):
    for point in marks:
        frame = point.get("frame") if isinstance(point, dict) else None
        if (
            type(frame) is not int
            or not 1 <= frame <= len(trace)
            or point.get("state") != trace[frame - 1, :29].tolist()
        ):
            raise ValueError("Game diverged from the original checkpoints")
    clears = [point["frame"] for point in marks if point.get("label") == "clear"]
    if len(clears) != len(rows):
        raise ValueError("Missing stage clear checkpoints")
    for row, clear in zip(rows, clears, strict=True):
        same = trace[:, 3] == row["stage"]
        # The stage index changes while the prior win sound is still live.
        # Wait for gameplay AND its mix before opening the new clip.
        playing = np.flatnonzero(
            same & (trace[:, 0] == 1) & np.isin(trace[:, SECTION], [1, 2, 3])
        )
        if (
            not len(playing)
            or clear <= playing[-1]
            or not same[clear - 1]
            or trace[clear - 1, 0] != 2
        ):
            raise ValueError("The replay didn't clear every stage")
        # Leaving a game's last board briefly restores the first stage
        # number before returning to the title. Keep only this clear.
        stop = clear
        while stop < len(trace) and same[stop] and trace[stop, 0] == 2:
            stop += 1
        first = int(playing[0])
        if not np.all(same[first:stop]):
            raise ValueError("Stage changed midway through a recording")
        describe(row, trace, first, stop)


def retry(rows, boards, buttons):
    """Rewind to a blocked putt or a rejected move. Use only real pad presses."""
    targets = []
    for i, (board, record, _) in enumerate(boards):
        golf = board.mode == "golf"
        if not record[128] & 2:
            continue
        for d in range(8 if golf else 4):
            if golf:
                blocked = board.putt(board.a, d, 2) == board.a
            elif board.mode == "flight":
                blocked = board.step(board.init, d) is None
            else:
                blocked = board.go(board.a, d) < 0
            if not blocked:
                continue
            targets.append((not golf, record[128] != 3, i, AIM[d] if golf else d))
            break
    if not targets:
        return None
    other, _, i, aim = min(targets)
    row = rows[i]
    target = row["frame"] + 20
    log = []
    left = target
    for step in buttons:
        if not left:
            break
        n = min(left, step["frames"])
        log.append({"buttons": step["buttons"], "frames": n})
        left -= n

    def hit(button, length):
        log.extend(
            [{"buttons": button, "frames": 4}, {"buttons": "", "frames": length - 4}]
        )

    def putt(heading, power):
        for _ in range(min(heading, 8 - heading)):
            hit("right" if heading <= 4 else "left", 9)
        for _ in range(abs(power - 2)):
            hit("up" if power > 2 else "down", 9)
        hit("a", 80)

    hit("start", 40)
    hit("start", 24)
    if other:
        hit(DIRECTIONS[aim], 55)
    else:
        putt(aim, 2)
    hit("select", 40)
    # Follow the reset with a legal action from the verified solution.
    first = boards[i][2][0]
    if other:
        hit(DIRECTIONS[first] if first < 4 else "a" if first == 4 else "b a", 70)
    else:
        direction, power = first
        putt(AIM[direction], power)
    title = "Blocked move" if other else "Blocked putt"
    return dict(row, name=title + " · " + row["name"], replay="retry.json"), log, target


def save_takes(
    data, buttons, total, rows, dest, *, original=None, marks=None, branch=None
):
    from mixcheck import remix, replay

    for key, mask in (("full", 3), ("music", 1), ("effects", 2)):
        print("Recording", key, flush=True)
        pcm, trace = replay(remix(data, mask), buttons, total, trace=True)
        if mask == 3:
            reference = trace
            if branch is None:
                with TemporaryDirectory() as folder:
                    rendered = Path(folder) / "replay.wav"
                    waveform(pcm, rendered)
                    if rendered.read_bytes() != original.read_bytes():
                        raise ValueError("Recorded mix differs from the verified build")
                stage_bounds(rows, trace, marks)
            else:
                describe(rows[0], trace, branch - 20, total)
                if "blocked" not in {e["name"] for e in rows[0]["cues"]}:
                    raise ValueError("Missing blocked move cue")
        if branch is not None and (
            trace[branch + 20, 0] != 3
            or trace[branch + 20, VOICES]
            or trace[branch + 45, 0] != 1
            or trace[-1, 4] != 1
            or trace[-1, 3] != rows[0]["stage"]
        ):
            raise ValueError("Pause or restart failed during sound check")
        for i, row in enumerate(rows):
            start = row["frame"]
            end = start + row["frames"]
            clip = pcm[start:end]
            span = trace[start:end]
            changed = np.any(span[:, [0, 3]] != reference[start:end, [0, 3]], axis=1)
            label = "retry" if branch is not None else f"{i + 1:02}"
            filename = f"audio/{label}-{key}.wav"
            levels = waveform(clip, dest / filename)
            expected = data[0x8180 + row["stage"] * 256] & mask
            if not expected and max(levels):
                raise ValueError("Sound in a muted take for " + row["name"])
            if not changed.any() and np.any(span[:, FLAGS] != expected):
                raise ValueError("Unexpected score mask for " + row["name"])
            row["takes"][key] = {
                "file": filename,
                "levels": levels,
                "changed_frames": int(changed.sum()),
            }
            if changed.any():
                print(
                    row["name"],
                    key,
                    int(changed.sum()),
                    "frames with a scene or stage timing difference",
                )
            if mask == 3:
                status = "silent by choice" if row["setting"] == "off" else "captured"
                if status == "captured" and not max(levels):
                    raise ValueError("No sound captured for " + row["name"])
                row.update(file=filename, levels=levels, status=status)
        del clip, pcm


def export(root, data, digest, dest):
    rows, boards, buttons, marks, total = verified(root, data, digest)
    (dest / "audio").mkdir()
    save_takes(
        data, buttons, total, rows, dest, original=root / "audio.wav", marks=marks
    )
    extra = retry(rows, boards, buttons)
    if extra:
        row, log, target = extra
        print("Recording pause, blocked action and restart")
        save_takes(data, log, sum(b["frames"] for b in log), [row], dest, branch=target)
        (dest / "retry.json").write_text(json.dumps(log, indent=2) + "\n")
        rows.append(row)
    (dest / "audio.json").write_text(json.dumps(rows, indent=2) + "\n")
    page(dest, rows)
    return dest / "Listen.html"

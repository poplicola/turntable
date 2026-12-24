"""Local video export of an already verified cartridge. No frames from the editor."""

import hashlib
import json
import shutil
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path

import numpy as np

# 70,224 dots per frame at 4,194,304 Hz, irrespective of CPU speed.
RATE = "262144/4389"
HIGHLIGHT = 896


def plan(folder, report, end, full):
    """Return 1-based inclusive ranges in controller order. Skip the boot ROM."""
    start = 121
    if full or end - start + 1 <= HIGHLIGHT:
        return [(start, end)]
    chapters = report.get("chapters")
    segments = []
    offset = 0
    for j, entry in enumerate(chapters or [{"end_frame": end}]):
        source = folder / f"island-{j + 1}" if chapters else folder
        points = json.loads((source / "test/checkpoints.json").read_text())["points"]
        start = 121 if j == 0 else 181
        stop = points["won"]["frame"]
        if not start < stop <= entry["end_frame"] - offset:
            raise ValueError("Invalid checkpoint order")
        segments.append((offset, start, stop, points))
        offset = entry["end_frame"]
    if offset != end:
        raise ValueError("Wrong recording length")
    # Short islands donate remaining time to longer ones.
    budgets = [0] * len(segments)
    for _ in range(HIGHLIGHT):
        available = [i for i, (_, a, b, _) in enumerate(segments) if budgets[i] < b - a + 1]
        if not available:
            break
        budgets[min(available, key=budgets.__getitem__)] += 1
    spans = []
    bridge_shown = False
    for budget, (origin, first, last, marks) in zip(budgets, segments, strict=True):
        if budget == last - first + 1:
            spans.append((origin + first, origin + last))
            continue
        # A second island can show how turning reveals a bridge, instead of
        # repeating a flyover. Keep the approach and the crossing uncut.
        if origin and not bridge_shown and "bridge-1" in marks:
            crossing = marks["bridge-1"]["frame"]
            a = max(first, min(last - budget + 1, crossing + 11 - budget))
            spans.append((origin + a, origin + a + budget - 1))
            bridge_shown = True
            continue
        opening = marks["spawn"]["frame"]
        # Establish the first island, then favor play on subsequent ones.
        intro = min(budget * (43 if origin else 60) // 100, opening - first + 80)
        duration = budget - intro
        focus = marks.get("flight") or marks.get("pickup-1") or marks["won"]
        lead = duration // (5 if chapters else 3)
        action = min(last - duration + 1, max(first + intro, focus["frame"] - lead))
        # The last part of a long approach is often a move towards the hero.
        a = first if first == 121 else min(action - intro, max(first, opening - intro - 28))
        spans.extend(
            [(origin + a, origin + a + intro - 1), (origin + action, origin + action + duration - 1)]
        )
    return spans


def _capture(rom, actions, spans, temp, *, require_title=True):
    from pyboy import PyBoy

    gb = PyBoy(
        BytesIO(rom),
        window="null",
        ram_file=BytesIO(bytes(8192)),
        sound_emulated=True,
        sound_sample_rate=48000,
    )
    gb.set_emulation_speed(0)
    held = set()
    frame = 0
    index = 0
    count = 0
    peak = 0
    try:
        with (temp / "rgb").open("xb") as pixels, (temp / "audio").open("xb") as audio:
            for action in actions:
                keys = set(action["buttons"].split())
                for k in sorted(held - keys):
                    gb.button_release(k)
                for k in sorted(keys - held):
                    gb.button_press(k)
                held = keys
                for _ in range(action["frames"]):
                    gb.tick(1, True, True)
                    frame += 1
                    if index >= len(spans) or frame < spans[index][0]:
                        continue
                    begin, end = spans[index]
                    image = gb.screen.ndarray[:, :, :3]
                    pixels.write(image.tobytes())
                    chunk = gb.sound.ndarray.astype(np.int16)
                    peak = max(peak, int(np.abs(chunk).max()))
                    chunk *= 256
                    # A tiny ramp suppresses clicks at hard cuts without
                    # replacing the cartridge music or sound effects.
                    n = min(360, len(chunk))
                    if frame == begin:
                        chunk[:n] = (chunk[:n] * np.linspace(0, 1, n)[:, None]).astype(np.int16)
                    if frame == end:
                        chunk[-n:] = (chunk[-n:] * np.linspace(1, 0, n)[:, None]).astype(np.int16)
                        index += 1
                    audio.write(chunk.astype("<i2", copy=False).tobytes())
                    count += 1
        if index != len(spans) or (require_title and gb.memory[0xC500] != 0):
            raise RuntimeError("Controller recording did not complete")
        return count, peak
    finally:
        gb.stop(save=False)


def recording(source, digest):
    """Read a button log from the automated route or an actual pad session."""
    from .pad import BUTTONS

    source = Path(source)
    evidence = source.with_name("result.json")
    if source.name == "buttons.json" and evidence.exists():
        metadata = json.loads(evidence.read_text())
        if not isinstance(metadata, dict) or metadata.get("sha256") != digest:
            raise ValueError("That pad recording belongs to a different ROM.")
    if source.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Button recording exceeds 32 MiB")
    actions = json.loads(source.read_text())
    if not isinstance(actions, list) or not actions:
        raise ValueError("Expected a list from buttons.json")
    end = 0
    for action in actions:
        if not isinstance(action, dict) or set(action) != {"frames", "buttons"}:
            raise ValueError("Use buttons.json with frames and buttons in each entry")
        frames, keys = action["frames"], action["buttons"]
        if type(frames) is not int or frames < 1 or not isinstance(keys, str) or len(keys) > 64:
            raise ValueError("Invalid frame count or button string")
        held = set(keys.split())
        if held - BUTTONS or {"up", "down"} <= held or {"left", "right"} <= held:
            raise ValueError("Invalid or opposing buttons")
        end += frames
    if not 120 < end <= 500000:
        raise ValueError("Expected 121 to 500000 frames in the recording")
    return actions, end


def edit_ranges(cuts, end):
    """Keep one-based ranges, including both endpoints, in playback order."""
    previous = 120
    total = 0
    spans = []
    for a, b in cuts:
        if not previous < a <= b <= end:
            raise ValueError(f"Choose ordered, non-overlapping cuts in frames 121 to {end}")
        total += b - a + 1
        if total > HIGHLIGHT:
            raise ValueError(f"Keep cuts within {HIGHLIGHT} frames (15 seconds) in total")
        spans.append((a, b))
        previous = b
    return spans


def adventure_ranges(result, actions, end):
    """Select measured moments. On older tapes locate attacks using the button log."""
    if end - 120 <= HIGHLIGHT:
        return [(121, end)]
    chapters = result.get("chapters", [])
    marks = {}
    for event in result.get("events", []):
        frame = event["frame"]
        if type(frame) is not int or not 1 <= frame <= end:
            raise ValueError("Adventure event outside this recording")
        marks.setdefault(event["label"].casefold(), []).append(frame)
    presses = []
    time = 0
    for action in actions:
        keys = set(action["buttons"].split())
        if "a" in keys:
            presses.append((time + 1, "b" in keys))
        time += action["frames"]
    # Old recordings include only chapter boundaries. A+B launches the
    # air battle. A dismisses the plate panel and fires ground attacks.
    previous = 120
    for chapter in chapters:
        stop = chapter["frame"]
        if type(stop) is not int or not previous < stop <= end:
            raise ValueError("Invalid Adventure chapter order")
        if chapter.get("airbattle"):
            label, launch = "air strike", True
        elif chapter.get("lift_waits"):
            label, launch = "plate", False
        elif chapter.get("hits"):
            label, launch = "strike", False
        else:
            previous = stop
            continue
        for frame, flying in presses:
            if previous < frame <= stop and flying == launch:
                marks.setdefault(label, [frame + 49 if launch else frame])
                break
        previous = stop

    # Anchor each beat first, then grow non-overlapping windows one frame
    # at a time. Nearby events share time and donate unused frames elsewhere.
    choices = [(121, 140, 0), (end, 130, 1)]
    for labels, weight, lead in (
        (("plate", "lift"), 155, 0.27),
        (("incoming", "strike", "long strike"), 140, 0.22),
        (("air strike", "strafe"), 331, 0.19),
    ):
        for label in labels:
            if marks.get(label):
                index = -1 if label in {"air strike", "strafe"} else 0
                choices.append((marks[label][index], weight, lead))
                break
    if len(choices) == 2 and not chapters and not marks:
        return [(121, 120 + HIGHLIGHT)]
    if len(choices) < 4:
        for chapter in chapters[:-1]:
            if not any(abs(frame - chapter["frame"]) < 180 for frame, _, _ in choices):
                choices.append((chapter["frame"], 150, 0.86))
                if len(choices) >= 4:
                    break
    anchors = {max(121, min(end, t)): (weight, lead) for t, weight, lead in choices}
    windows = [[t, t, t, *anchors[t]] for t in sorted(anchors)]
    for _ in range(HIGHLIGHT - len(windows)):
        available = []
        for i, (a, b, t, weight, lead) in enumerate(windows):
            left = i > 0 and a > windows[i - 1][1] + 1
            right = i + 1 < len(windows) and b + 1 < windows[i + 1][0]
            if left or right:
                available.append(
                    ((b - a + 1) / weight, i, left and (not right or t - a < (b - a + 1) * lead))
                )
        _, i, extend_left = min(available)
        if extend_left:
            windows[i][0] -= 1
        else:
            windows[i][1] += 1
    spans = []
    for a, b, *_ in windows:
        if spans and spans[-1][1] + 1 == a:
            spans[-1] = (spans[-1][0], b)
        else:
            spans.append((a, b))
    return edit_ranges(spans, end)


def capture_ranges(folder, report, actions, end, custom, buttons, cuts, full=False):
    if cuts:
        if full:
            raise ValueError("Choose either cuts or the full recording")
        return edit_ranges(cuts, end)
    if not custom:
        return plan(folder, report, end, full)
    if full:
        return [(121, end)]
    if "areas" in report:
        standard = folder / "test/buttons.json"
        source = Path(buttons) if buttons is not None else standard
        evidence = source.with_name("result.json")
        result = {}
        if source.name == "buttons.json" and evidence.is_file():
            result = json.loads(evidence.read_text())
        elif source.resolve() == standard.resolve():
            result = report.get("gameplay", {})
        if result.get("frames", end) != end:
            raise ValueError("Adventure evidence and recording lengths disagree")
        return adventure_ranges(result, actions, end)
    return [(121, min(end, 120 + HIGHLIGHT))]


def read_capture(folder, buttons):
    """Resolve ordinary and battery-backed Adventure reports without touching save files."""
    report = json.loads((folder / "report.json").read_text())
    rom = (folder / "game.gbc").read_bytes()
    sha = hashlib.sha256(rom).hexdigest()
    if sha != report.get("rom", report)["sha256"]:
        raise ValueError("The ROM has changed. Rebuild before recording.")
    if "areas" in report and buttons is None:
        buttons = folder / "test/buttons.json"
        if not buttons.is_file():
            raise ValueError("Supply an Adventure recording with --buttons PATH_TO_BUTTONS_JSON")
    source = buttons if buttons is not None else folder / "test/buttons.json"
    actions, end = recording(source, sha)
    return report, rom, sha, actions, end, buttons is not None


def movie(folder, output, full=False, *, buttons=None, cuts=None):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("MP4 export needs FFmpeg on PATH. Normal builds and GIFs work without it.")
    folder = Path(folder)
    output = Path(output)
    if output.suffix.lower() != ".mp4":
        raise ValueError("Choose a new .mp4 file")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Choose a fresh output. {output} already exists")
    report, rom, sha, actions, end, custom = read_capture(folder, buttons)
    spans = capture_ranges(folder, report, actions, end, custom, buttons, cuts, full)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        temp = Path(tmp)
        needed = sum(b - a + 1 for a, b in spans) * 74000
        if shutil.disk_usage(temp).free < 2 * needed:
            raise RuntimeError("Insufficient temporary storage for the requested recording")
        count, peak = _capture(rom, actions, spans, temp, require_title=not custom)
        gain = min(6.0, 96 / max(1, peak))
        args = [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "160x144",
            "-framerate",
            RATE,
            "-i",
            "rgb",
            "-f",
            "s16le",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-i",
            "audio",
            "-vf",
            "fps=60,scale=960:864:flags=neighbor,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "16",
            "-threads",
            "3",
            "-af",
            f"highpass=f=38,volume={gain:.3f},alimiter=limit=0.93:latency=1",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
        ]
        if not full:
            args += ["-t", "15"]
        result = subprocess.run(
            [*args, "movie.mp4"], cwd=temp, capture_output=True, timeout=1200, check=False
        )
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace")[-400:])
        with (temp / "movie.mp4").open("rb") as src, output.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    return {
        "movie": str(output.resolve()),
        "frames": count,
        "ranges": spans,
        "audio_peak": peak,
        "rom_sha256": sha,
    }

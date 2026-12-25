"""Render the same button replay three ways. Never touch the ROM or a save."""

import json
from hashlib import sha256
from io import BytesIO

import numpy as np
from channel.link import checksums, validate
from islands import B, verify_header
from soundcheck import audio_frame, downsample, mark_pairs, page, waveform
from soundtrack import MAGIC, RACE_OFFSET


def remix(source, mask):
    if len(source) == 32768:
        validate(source)
        start, count = RACE_OFFSET, 3
    else:
        verify_header(source)
        base = len(source) - 4 * B
        start = source.index(MAGIC, base, base + B) + len(MAGIC)
        count = 15
    rom = bytearray(source)
    for i in range(count):
        k = start + 128 * i
        if rom[k] > 3 or (rom[k] & 1 and not 8 <= rom[k + 1] <= 28):
            raise ValueError("This cartridge has no Horizon audio table")
        rom[k] &= mask
    checksums(rom)
    return bytes(rom)


def replay(rom, buttons, total):
    from pyboy import PyBoy

    gb = PyBoy(
        BytesIO(rom),
        window="null",
        ram_file=BytesIO(bytes([255]) * 8192),
        sound_emulated=True,
        sound_sample_rate=48000,
    )
    gb.set_emulation_speed(0)
    held = set()
    pcm = np.empty((total, 400), dtype="<i2")
    scene = np.empty((total, 2), dtype=np.uint8)
    control = 0xC507 if len(rom) == 32768 else 0xC51B
    frame = 0
    try:
        for record in buttons:
            keys = set(record["buttons"].split())
            for k in sorted(held - keys):
                gb.button_release(k)
            for k in sorted(keys - held):
                gb.button_press(k)
            held = keys
            for _ in range(record["frames"]):
                if frame >= total:
                    return pcm, scene
                gb.tick(1, False, True)
                scene[frame] = (gb.memory[0xC500], gb.memory[control])
                pcm[frame] = downsample(audio_frame(gb)[:, 0])
                frame += 1
    finally:
        gb.stop(False)
    if frame != total:
        raise ValueError("Replay ended early")
    return pcm, scene


def retry(path, buttons, logs, dest):
    """Take the first duel or race down a losing branch using only the pad."""
    from verify import Tester

    race = path.stat().st_size == 32768
    if race:
        focus = logs[0]
        target = focus["frame"]
    else:
        arena = next(
            (
                e
                for e in json.loads((path.parent / "replay/checkpoints.json").read_text())
                if e["label"] == "arena"
            ),
            None,
        )
        if not arena:
            return None
        target = arena["frame"]
        focus = next(e for e in logs if e["frame"] <= target < e["frame"] + e["frames"])
    pad = Tester(path, monitor=True)
    try:
        for record in buttons:
            if pad.frames >= target:
                break
            pad.act(min(record["frames"], target - pad.frames), record["buttons"])
        pad.expect(pad.frames == target, "Missing route to retry")
        pad.ear.start("Try again · " + focus["name"], focus["setting"], focus["profile"], race=race)
        m = pad.m
        if race:
            pad.tap("start")
            pad.tap("start", 30)
            pad.expect(m[0xC500] == 2 and not (m[0xFF26] & 15), "Sound during pause")
            pad.tap("start", 7)
            # Miss on purpose. Brake while crossing from one side to the other.
            for _ in range(5000):
                if m[0xC500] != 1:
                    break
                dest_lane = 24 if m[0xC50D] < 2 else -24
                dx = dest_lane - ((m[0xC501] + 128) % 256 - 128)
                pad.act(1, "left b" if dx < 0 else "right b" if dx > 0 else "a")
            pad.expect(m[0xC500] == 4 and not m[0xC505], "Expected all gates missed")
        else:
            pad.expect(m[0xC528] == 1, "Missing boss")
            pad.tap("a")
            for _ in range(1800):
                if m[0xC553] == 6:
                    break
                pad.act(1)
            pad.expect(not m[0xC52A], "Expected no hearts")
        pad.act(65)
        pad.expect(m[0xC553] == 6, "Missing defeat")
        pad.tap("a", 35)
        pad.expect(m[0xC500] == 1 and m[0xC553] != 6, "Retry failed")
        row = pad.ear.entries[0]
        if pad.m[0xC550] & 2:
            names = {c["name"] for c in row["cues"]}
            required = {"miss", "loss"} if race else {"last chance", "damage", "loss"}
            pad.expect(required <= names, "Missing warning or loss sound")
        row.update(seconds=round(row["frames"] / 60, 2), status=focus["status"], replay="retry.json")
        (dest / "retry.json").write_text(json.dumps(pad.log, separators=(",", ":")) + "\n")
        return row, pad.log, pad.ear.clips[0]
    finally:
        pad.gb.stop(False)


def compare(path, dest):
    root = path.parent
    data = path.read_bytes()
    digest = sha256(data).hexdigest()
    if not (root / "audio.json").is_file() or not (root / "SHA256.txt").is_file():
        raise ValueError(
            "Use a verified build folder with the ROM, audio and button replay. Rebuild with playtesting enabled."
        )
    if (root / "SHA256.txt").read_text().split()[:1] != [digest]:
        raise ValueError("This cartridge doesn't match the replay. Rebuild the game first.")
    src = root if len(data) == 32768 else root / "replay"
    buttons = json.loads((src / "inputs.json").read_text())
    logs = json.loads((root / "audio.json").read_text())
    total = logs[-1]["frame"] + logs[-1]["frames"]
    if not 0 < total <= 300000 or total > sum(b["frames"] for b in buttons):
        raise ValueError("Check the replay length")
    if remix(data, 3) != data:
        raise ValueError("Invalid audio table")
    (dest / "audio").mkdir()
    for key, mask in (("full", 3), ("music", 1), ("effects", 2)):
        print("Recording", key, flush=True)
        raw, scene = replay(remix(data, mask), buttons, total)
        if mask == 3:
            original = scene
        for i, e in enumerate(logs):
            start = e["frame"]
            stop = start + e["frames"]
            if not 0 <= start < stop <= total:
                raise ValueError("Invalid audio span")
            filename = f"audio/{i + 1:02d}-{key}.wav"
            peaks = waveform(raw[start:stop], dest / filename)
            if mask == 3:
                e["file"] = filename
                e["levels"] = peaks
                e["takes"] = {}
                # If the on-disk game or its replay changed, don't present
                # a different run as the verified mix.
                if (dest / filename).read_bytes() != (root / f"audio/{i + 1:02d}.wav").read_bytes():
                    raise ValueError("Recorded mix differs from the verified build")
            shifted = int(np.any(scene[start:stop] != original[start:stop], axis=1).sum())
            e["takes"][key] = dict(file=filename, levels=peaks, changed_frames=shifted)
            if shifted:
                print(e["name"], key, shifted, "frames with a scene or level timing difference")
        del raw
    branch = retry(path, buttons, logs, dest)
    if branch:
        print(
            "Recording missed gates and retry"
            if len(data) == 32768
            else "Recording boss damage and retry",
            flush=True,
        )
        e, loss_buttons, source = branch
        e["takes"] = {}
        start = e["frame"]
        stop = start + e["frames"]
        for key, mask in (("full", 3), ("music", 1), ("effects", 2)):
            raw, scene = replay(remix(data, mask), loss_buttons, stop)
            filename = f"audio/retry-{key}.wav"
            peaks = waveform(raw[start:], dest / filename)
            if mask == 3:
                original = scene
                if raw[start:].tobytes() != source:
                    raise ValueError("Retry replay differed from the live run")
                e.update(file=filename, levels=peaks)
            shifted = int(np.any(scene[start:] != original[start:], axis=1).sum())
            e["takes"][key] = dict(file=filename, levels=peaks, changed_frames=shifted)
        logs.append(e)
    for e in logs:
        mark_pairs(e)
    pairs = sum("gap_frames" in c for e in logs for c in e["cues"])
    if pairs:
        print(f"Listen for {pairs} pairs of cues less than a quarter second apart.")
    (dest / "audio.json").write_text(json.dumps(logs, indent=2) + "\n")
    page(dest, logs)
    return dest / "Listen.html"

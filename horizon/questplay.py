"""Play a fresh day voyage for the camera benchmark and clip recorder.

These tools can run with a cartridge alone. Earn the unlock by playing it
and keep that battery in memory, entirely separate from the player's save.
"""

from io import BytesIO

from orbit128.cartridge import BANK
from quest import OFFSET


def installed(rom):
    return rom[-3 * BANK + OFFSET] == 1


def voyage(rom):
    from verify import Tester

    count = rom[rom.index(b"TTRUN128", 0, BANK) + 9]
    pad = Tester(rom)
    try:
        pad.act(205)
        m = pad.m
        pad.expect(m[0xC544], "Cartridge has no connected voyage")
        for i in range(count):
            pad.expect(m[0xC500] == 0, "Expected an island title")
            pad.snap("title")
            pad.tap("start", 32)
            if m[0xC500] == 4:
                # Let the first shot play, then follow the land route.
                pad.snap("approach")
                pad.act(90)
                if m[0xC500] == 4:
                    pad.tap("start", 32)
            pad.expect(m[0xC500] == 1, "Could not enter the next island")
            pad.snap("start")
            if i:
                pad.tap("start", 23)
                pad.tap("right", 34)
                pad.snap("bag")
                pad.tap("b", 21)
            if m[0xC700 + 1217] == 1:
                pad.storm()
            else:
                pad.walk()
            pad.act(35)
            pad.expect(m[0xC542] == 13 and m[0xC500] == 2, "Missing quest gift")
            pad.snap("gift")
            pad.tap("a", 35)
            for _ in range(3):
                pad.tap("start", 56)
                if m[0xC500] != 2:
                    break
            if i + 1 == count:
                pad.snap("harbor")
                pad.act(70)
            else:
                pad.snap("map")
                pad.act(136)
        pad.expect(m[0xC520] == (1 << count) - 1, "Incomplete camera unlock")
    except Exception:
        pad.gb.stop(False)
        raise
    save = BytesIO()
    pad.gb.stop(ram_file=save)
    return save.getvalue(), pad.log, pad.shots


def reel(camera, rom):
    """Cut native game frames at real inputs. No camera unlock or save required."""
    _, buttons, shots = voyage(rom)
    points = {}
    for shot in shots:
        points.setdefault(shot["label"], shot["frame"])
    # Ship a playable reel even for a one-pickup custom map with no boss.
    start = points["start"]
    windows = [
        (points.get("approach", start) - 12, 75),
        (start - 8, 96),
        (points["meeting"] - 19, 92),
        (points.get("foe", points["gift"]) - 14, 141),
        (points.get("cable", points["bag"]) - 40, 88),
        (points.get("launch", points.get("glide", points["bag"])) - 20, 105),
        (points.get("arena", points["bag"]) - 25, 224),
        (points["harbor"] - 28, 79),
    ]
    assert sum(n for _, n in windows) == 900
    # Collect clips from a single pad replay. If two clips share frames,
    # capture their union once, then place them in the storyboard order.
    intervals = []
    for lo, length in sorted(windows):
        hi = lo + length
        if intervals and lo <= intervals[-1][1]:
            intervals[-1][1] = max(hi, intervals[-1][1])
        else:
            intervals.append([lo, hi])
    frame = 0
    captured = {}
    for event in buttons:
        end = frame + event["frames"]
        while frame < end and intervals:
            lo, hi = intervals[0]
            record = frame >= lo
            stop = min(end, hi if record else lo)
            camera.pad(stop - frame, event["buttons"], record)
            if record:
                for f in range(frame, stop):
                    captured[f] = len(camera.shots) - (stop - f)
            if stop == hi:
                intervals.pop(0)
            frame = stop
        if not intervals:
            break
    frames, audio = camera.shots, camera.audio
    camera.shots, camera.audio, camera.cuts = [], [], set()
    for lo, length in windows:
        camera.cuts.add(len(camera.shots))
        for f in range(lo, lo + length):
            camera.shots.append(frames[captured[f]])
            camera.audio.append(audio[captured[f]])

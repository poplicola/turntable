"""Build varied campaigns, press every button twice in separate emulators and cold-boot saves."""

import argparse
import hashlib
import json
import random
import subprocess
import sys
import tempfile
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyboy import PyBoy

from turntable.adventure import build
from turntable.movie import recording


def case(seed):
    pool = []
    for key in ("castle", "star-salvage"):
        doc = json.loads(
            (Path(__file__).resolve().parents[1] / "turntable" / f"{key}.json").read_text()
        )
        pool.extend(zip(doc["worlds"], doc["quests"]))
    rng = random.Random(seed)
    worlds = []
    quests = []
    for w, q in rng.sample(pool, 2 + seed % 4):
        if "patrol" in w:
            q["guard"] = rng.randint(1, 5)
            if rng.choice((False, True)):
                w["patrol"].reverse()
        q["rain"] = rng.choice((False, True))
        q["night"] = rng.randrange(4) == 0
        if worlds and not w["cinema"].get("shots"):
            q["direct"] = rng.choice((False, True))
        worlds.append(w)
        quests.append(q)
    return {"worlds": worlds, "quests": quests}


def boot(image, save, expected):
    p = PyBoy(BytesIO(image), window="null", ram_file=BytesIO(save))
    try:
        p.set_emulation_speed(0)
        p.tick(185, True)
        assert (p.memory[0xC500], p.memory[0xC51B]) == (0, expected), (
            "reload",
            expected,
            p.memory[0xC51B],
        )
        assert p.memory[0xFF4D] & 128
    finally:
        p.stop(False)


def replay(d, probe):
    image = (d / "game.gbc").read_bytes()
    report = json.loads((d / "report.json").read_text())
    tape, total = recording(d / "test/buttons.json", hashlib.sha256(image).hexdigest())
    inputs = b"".join(
        bytes(
            [
                sum(
                    1 << ["a", "b", "select", "start", "right", "left", "up", "down"].index(k)
                    for k in a["buttons"].split()
                )
            ]
        )
        * a["frames"]
        for a in tape
    )
    assert len(inputs) == total
    trace = subprocess.run(
        [probe, d / "game.gbc"], input=inputs, cwd=d, stdout=subprocess.PIPE, check=True, timeout=60
    ).stdout
    assert len(trace) == 14 * total
    for ch in report["gameplay"]["chapters"]:
        n = (ch["frame"] - 1) * 14
        assert trace[n + 1] == 2 and trace[n + 4] == (1 << ch["keys"]) - 1, (ch, trace[n : n + 14])
    p = PyBoy(BytesIO(image), window="null", ram_file=BytesIO(bytes(8192)))
    p.set_emulation_speed(0)
    held = set()
    stream = BytesIO()
    try:
        for action in tape:
            keys = set(action["buttons"].split())
            for k in held - keys:
                p.button_release(k)
            for k in keys - held:
                p.button_press(k)
            held = keys
            p.tick(action["frames"], True)
        assert p.memory[0xC500] == 2 and p.memory[0xC51B] == report["areas"] - 1
    finally:
        p.stop(ram_file=stream)
    save = bytearray(stream.getvalue())
    assert len(save) == 8192
    boot(image, save, report["areas"] - 1)
    save[2] ^= 1
    boot(image, save, report["areas"] - 1)
    save[18] ^= 1
    boot(image, save, 0)
    return total


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("output", type=Path)
    arg.add_argument("--count", type=int, default=12)
    arg.add_argument("--start", type=int, default=1)
    arg.add_argument("--probe", type=Path, required=True)
    args = arg.parse_args()
    args.output.mkdir()
    total = 0
    failures = []
    for seed in range(args.start, args.start + args.count):
        with tempfile.TemporaryDirectory(dir=args.output) as td:
            doc = case(seed)
            d = Path(td).resolve() / "campaign"
            try:
                report = build(doc, d, verify=True)
                frames = replay(d, args.probe.resolve())
                total += frames
                with (args.output / "results.jsonl").open("a") as fh:
                    print(json.dumps({"seed": seed, "frames": frames, **report}), file=fh)
            except (ValueError, AssertionError, RuntimeError, subprocess.SubprocessError) as e:
                failures.append(seed)
                (args.output / f"case-{seed}.json").write_text(json.dumps(doc))
                print("FAIL", seed, repr(e), flush=True)
                if len(failures) >= 5:
                    break
        if (seed - args.start + 1) % 5 == 0:
            print(
                seed - args.start + 1,
                "campaigns",
                total,
                "frames",
                len(failures),
                "failures",
                flush=True,
            )
    if failures:
        raise RuntimeError(f"Failed seeds {failures}")
    print("PASS", args.count, total)


if __name__ == "__main__":
    main()

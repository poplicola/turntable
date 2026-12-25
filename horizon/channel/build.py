"""Compile tracks into a cartridge and drive the result with real pad inputs."""

from .course import HERE, encode, defaults
from .link import signature, validate, checksums
from hashlib import sha256
from io import BytesIO
import json, base64, zlib


def cartridge(courses):
    patch = encode(courses)
    runtime = json.loads((HERE / "runtime.json").read_text())
    if signature() != runtime["source"]:
        raise ValueError("Channel source changed. Relink the runtime first.")
    rom = bytearray(zlib.decompress(base64.b64decode(runtime["data"])))
    validate(rom)
    pos = rom.index(encode(defaults()))
    rom[pos : pos + len(patch)] = patch
    from soundtrack import racing, RACE_OFFSET

    for i, course in enumerate(courses):
        start = RACE_OFFSET + 128 * i
        rom[start : start + 128] = racing(course)
    checksums(rom)
    validate(rom)
    return bytes(rom)


def drive(rom, courses, folder=None):
    from pyboy import PyBoy
    from PIL import Image

    game = PyBoy(BytesIO(rom), window="null", sound_emulated=bool(folder), sound_sample_rate=48000)
    game.set_emulation_speed(0)
    from soundcheck import Monitor

    ear = Monitor(game) if folder else None
    state = game.memory
    keys = set()
    inputs = []
    results = []
    shots = Image.new("RGB", (480, 432))

    def pad(n, buttons=""):
        nxt = set(buttons.split())
        for key in keys - nxt:
            game.button_release(key)
        for key in nxt - keys:
            game.button_press(key)
        keys.clear()
        keys.update(nxt)
        if inputs and inputs[-1]["buttons"] == buttons:
            inputs[-1]["frames"] += n
        else:
            inputs.append(dict(buttons=buttons, frames=n))
        if ear:
            ear.tick(n)
        else:
            game.tick(n, True)

    try:
        pad(205)
        for i, c in enumerate(courses):
            if ear:
                from soundtrack import describe, LIGHT

                setting = c.get("music", "auto")
                ear.start(c["name"], setting, describe(setting, LIGHT[c["light"]]), race=True)
            pad(4, "start")
            pad(4)
            if state[0xC500] != 1 or state[0xC507] != i:
                raise RuntimeError(f"Could not start {c['name']}")
            frames = 0
            photos = set()
            while state[0xC500] == 1 and frames < 5000:
                gate = state[0xC504]
                lane = (state[0xC501] + 128) % 256 - 128
                if gate >= len(c["gates"]):
                    raise RuntimeError("Unexpected gate")
                dx = (c["gates"][gate] - 2) * 16 - lane
                if folder and gate < 3 and state[0xC503] >= 190 and gate not in photos:
                    shots.paste(game.screen.image.convert("RGB"), (gate * 160, i * 144))
                    photos.add(gate)
                pad(1, "right" if dx > 0 else "left" if dx < 0 else "")
                frames += 1
            # Let the four-note finish phrase ring before starting the next run.
            pad(66)
            score = state[0xC505]
            if state[0xC500] != 3 or score != len(c["gates"]):
                raise RuntimeError(f"{c['name']} only passed {score} gates")
            results.append(dict(name=c["name"], frames=frames + 8, score=score))
        if folder:
            ear.save(folder)
            shots.save(folder / "Races.png")
            (folder / "inputs.json").write_text(json.dumps(inputs, indent=2))
            (folder / "results.json").write_text(json.dumps(results, indent=2))
    finally:
        game.stop(False)
    return results


def run(args):
    from workshop import next_build

    if args.cmd == "race":
        courses = defaults(args.seed)
        if args.seed is not None:
            from soundtrack import signature, arrange, LIGHT

            identity = signature(args.seed, "Wakebreak")
            for i, course in enumerate(courses):
                course["music"] = arrange(identity, LIGHT[course["light"]], i)
        root = args.folder
        root.mkdir(parents=True, exist_ok=False)
        (root / "courses.json").write_text(json.dumps(courses, indent=2) + "\n")
    else:
        source = args.folder
        if source.is_dir():
            source = source / "courses.json"
        elif source.suffix.lower() != ".json":
            raise ValueError("Choose your race folder or its courses.json file")
        root = source.parent
        courses = json.loads(source.read_text())
    rom = cartridge(courses)
    folder = next_build(root / "builds")
    digest = sha256(rom).hexdigest()
    path = folder / f"Wakebreak-{digest[:8]}.gbc"
    path.write_bytes(rom)
    (folder / "SHA256.txt").write_text(f"{digest}  {path.name}\n")
    print("ROM", path.resolve(), flush=True)
    from .editor import write

    print("Editor", write(folder / "Water Race.html", courses).resolve())
    results = drive(rom, courses, folder)
    print("Listen", (folder / "Listen.html").resolve())
    for race in results:
        print(race["name"], race["score"], "gates verified in PyBoy")

"""A worked example of changing Far Vale, with a controller-only scenic flight."""

from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from consolekit import standalone
from consolekit.runs import from_buttons
from verify import Tester

SOURCE = Path(__file__).resolve().parent / "examples"
FILES = (
    "Ember Wood.gbc",
    "Play.html",
    "Project.zip",
    "Run.json",
    "Ridge.png",
    "Ridge.gif",
)


def record(rom, dest=None):
    events = json.loads((SOURCE / "ember-flight.json").read_bytes())
    tape = from_buttons(events)
    pad = Tester(rom)
    frames = []
    try:
        for event in events:
            for _ in range(event["frames"]):
                pad.act(1, event["buttons"])
                if pad.frames == 1002 and dest:
                    pad.gb.screen.image.save(dest / "Ridge.png")
                if dest and 855 <= pad.frames < 1575 and pad.frames % 5 == 0:
                    frames.append(pad.gb.screen.image.convert("RGB"))
                if pad.frames == 1342:
                    pad.expect(pad.m[0xC510], "Landing on the peak should fail")
                if pad.frames == 1923:
                    pad.expect(
                        pad.m[0xC500] == 2 and pad.m[0xC520] == pad.m[0xC521] == 1,
                        "Ember Wood did not award a glider medal",
                    )
        pad.expect(pad.frames == 2130 and pad.m[0xC500] == 0, "Missed return to harbor")
    finally:
        pad.gb.stop(save=False)
    if dest:
        frames[0].save(
            dest / "Ridge.gif",
            save_all=True,
            append_images=frames[1:],
            duration=[80, 80, 90] * 48,
            loop=0,
            disposal=1,
        )
    return tape


def make(dest):
    import fieldkit
    import remix

    dest.mkdir()
    with ZipFile(dest / "Project.zip", "x", ZIP_DEFLATED) as z:
        z.write(SOURCE / "ember-wood.json", "Ember Wood/maps/1.json")
    with TemporaryDirectory() as work:
        rom = remix.build(dest / "Project.zip", Path(work) / "Forest")
        copyfile(rom, dest / "Ember Wood.gbc")
        bits = record(rom, dest)
        run = {
            "format": "Turntable Run 1",
            "sha256": sha256(rom.read_bytes()).hexdigest(),
            "frames": len(bits),
            "buttons": b64encode(bits).decode(),
        }
        (dest / "Run.json").write_text(
            json.dumps(run, indent=2) + "\n", encoding="utf-8"
        )
        standalone(rom, dest / "Play.html", run=dest / "Run.json")
        fieldkit.introduce(dest / "Play.html", "Ember Wood")


def verify(folder, quick):
    import kitcheck
    import remix
    from consolekit.runs import export

    image = (folder / "Ember Wood.gbc").read_bytes()
    bits = export(image, json.loads((folder / "Run.json").read_bytes()))
    if kitcheck.tape((folder / "Play.html").read_text(encoding="utf-8"), image) != bits:
        raise ValueError("The glider recording does not match the player")
    if not quick:
        with TemporaryDirectory() as work:
            rom = remix.build(folder / "Project.zip", Path(work) / "Forest")
            if rom.read_bytes() != image or record(rom) != bits:
                raise ValueError("The glider replay has changed")
    print("Checked Ember Wood", len(bits), "frames")

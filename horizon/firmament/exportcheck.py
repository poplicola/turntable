"""Rebuild exported flights and check that their portable files belong together."""

from base64 import b64decode
from hashlib import sha256
from io import BytesIO
import gzip
import json
from pathlib import Path
import re
import zlib

from . import build, rescue
from consolekit.runs import export


def source_path(path):
    path = Path(path)
    if path.is_dir():
        choices = [path / name for name in ("flightway.json", "rescue.json")
                   if (path / name).is_file()]
        if len(choices) != 1:
            raise ValueError("Choose flightway.json or rescue.json explicitly")
        path = choices[0]
    return path


def player_data(page, image):
    """Read the standalone factory without executing JavaScript or fetching assets."""
    factories = re.findall(r"^const createROM=/\*startGame\*/(.*?)/\*endGame\*/;", page, re.S | re.M)
    demos = re.findall(r"^const bundled=/\*demostart\*/(.*?)/\*demoend\*/;", page, re.S | re.M)
    if len(factories) != 1 or len(demos) != 1:
        raise ValueError("Choose an unambiguous standalone Play.html export")
    payloads = re.findall(r"decode\('([A-Za-z0-9+/=]+)'\)", factories[0])
    if len(payloads) != 1:
        raise ValueError("Standalone player cartridge is missing")
    try:
        with gzip.GzipFile(fileobj=BytesIO(b64decode(payloads[0], validate=True))) as stream:
            if stream.read(len(image) + 1) != image:
                raise ValueError("Player contains a different cartridge")
    except (OSError, EOFError, zlib.error) as exc:
        raise ValueError("Damaged cartridge in player") from exc
    demo = json.loads(demos[0])
    if demo is None:
        return None
    if not isinstance(demo, str) or len(demo) > 400000:
        raise ValueError("Invalid player recording")
    return export(image, dict(format="Turntable Run 1", sha256=sha256(image).hexdigest(),
                             buttons=demo, frames=len(b64decode(demo, validate=True))))


def verify(project, rom, *, player=None, run=None, play=False):
    source = source_path(project)
    files = {"project": source, "cartridge": Path(rom)}
    if player is not None:
        files["player"] = Path(player)
    if run is not None:
        files["run"] = Path(run)
    snapshots = {key: path.read_bytes() for key, path in files.items()}
    spec = json.loads(snapshots["project"])
    image = snapshots["cartridge"]
    build.validate(image)
    is_rescue = isinstance(spec, dict) and spec.get("mission") == "rescue"
    fresh = rescue.cartridge(spec) if is_rescue else build.cartridge(spec)
    if fresh != image:
        raise ValueError("Project rebuild differs from the exported cartridge")
    demo = recording = None
    if player is not None:
        demo = player_data(snapshots["player"].decode("utf-8"), image)
    if run is not None:
        recording = export(image, json.loads(snapshots["run"]))
        if player is not None and demo != recording:
            raise ValueError("Saved run differs from the player's bundled recording")
    report = dict(format="Turntable Flight Export Check 1", title=spec["title"],
                  mission="rescue" if is_rescue else "rings", sha256=sha256(image).hexdigest(),
                  rebuild_matches=True, player_matches=player is not None,
                  player_recording_frames=len(demo) if demo is not None else None,
                  saved_run_matches=run is not None,
                  saved_run_frames=len(recording) if recording is not None else None,
                  native_replay="not run", hardware_verified=False,
                  player_runtime="not checked",
                  native_replay_kind="controller-steered" if play else None,
                  files={key: dict(name=p.name, sha256=sha256(snapshots[key]).hexdigest())
                         for key, p in files.items()})
    if play:
        from .replay import play as replay
        results = replay(image, rescue.flight(spec) if is_rescue else spec)
        report["native_replay"] = "passed"
        report["routes"] = results
    for key, path in files.items():
        if path.read_bytes() != snapshots[key]:
            raise ValueError(f"The {key} changed during verification. Save your edits and check again.")
    return report


def run(args):
    if args.out is not None and args.out.exists():
        raise FileExistsError(f"Keep the existing receipt and choose a new filename: {args.out}")
    report = verify(args.project, args.rom, player=args.player, run=args.run, play=args.play)
    if args.out is not None:
        with args.out.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
    print(json.dumps(report, indent=2))
    return report

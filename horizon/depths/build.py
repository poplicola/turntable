"""Pack the maze, lights, actor placements, guide and camera pages into MBC5 ROM."""

import json
import struct
from hashlib import sha256

import soundtrack
from channel.link import checksums

from .layout import FIRST_BANK, HERE, LIGHTS, SPECIAL, generate, parse
from .lens import Lens
from .link import runtime
from .objects import chart, sprites
from .panels import outside, title
from .stone import colors, hardware

BANK = 16384
MAGIC = b"TTDEPTH1"


def _write(rom, at, data):
    rom[at : at + len(data)] = data


def _stage(night):
    spec = night.spec
    data = bytearray(256)
    data[:8] = bytes(
        (
            night.start.cell,
            night.start.direction,
            night.start.mask,
            night.goals,
            night.count,
            len(night.objects),
            night.exit,
            len(night.route),
        )
    )
    _write(data, 8, bytes(night.objects))
    _write(data, 16, spec["name"].encode("ascii"))
    _write(data, 32, hardware(colors(spec["light"])))
    _write(data, 128, soundtrack.compile_track(spec.get("music", "auto"), LIGHTS[spec["light"]]))
    return data


def cartridge(spec, runtime_path=HERE / "runtime.json", *, cache=None):
    maze, nights = parse(spec)
    rom = bytearray(b"\xff") * (512 * BANK)
    _write(rom, 0, runtime(runtime_path))
    label = spec["title"].encode("ascii").ljust(15, b"\x00")
    _write(rom, 0x134, label)
    rom[0x148] = 8
    _write(rom, 0x4000, label)
    _write(rom, 0x4010, bytes((len(nights), maze.walk, len(maze.cells))))
    _write(rom, 0x4030, MAGIC)
    for i, (x, y) in enumerate(maze.cells):
        _write(rom, 0x4040 + 4 * i, bytes(maze.edges[i]))
        _write(rom, 0x4100 + 2 * i, bytes((5 * x + 3, 5 * y + 3)))
    for (p, direction), first in maze.first_walk.items():
        struct.pack_into("<H", rom, 0x4180 + 8 * p + 2 * direction, first)
    for i, night in enumerate(nights):
        _write(rom, 0x4300 + 256 * i, _stage(night))
        _write(rom, (2 + i) * BANK, night.guide)
    _write(rom, 0x4800, chart(maze))
    atlas, inks = sprites()
    _write(rom, 0x5000, atlas)
    _write(rom, 0x5800, inks)
    _write(rom, 0x5900, (HERE.parent / "LICENSE").read_bytes())
    where = FIRST_BANK * BANK
    camera = Lens(maze, nights)
    if cache is None:
        pages = b"".join(camera.render())
    else:
        from .pages import bake

        pages = bake(spec, camera, cache)
    _write(rom, where, pages)
    where += len(pages)
    if where != FIRST_BANK * BANK + maze.frames * 4096 or len(rom) != 512 * BANK:
        raise ValueError("Camera doesn't match the cartridge layout")
    for i, night in enumerate(nights):
        where = FIRST_BANK * BANK + 4096 * (SPECIAL + 2 * i)
        first = FIRST_BANK * BANK + 4096 * night.start.frame
        _write(rom, where, title(bytes(rom[first : first + 4096]), spec["title"]))
        _write(rom, where + 4096, outside(night.spec["light"]))
    checksums(rom)
    return bytes(rom)


def validate(rom):
    if (
        len(rom) != 512 * BANK
        or rom[323] != 192
        or rom[327:330] != bytes([25, 8, 0])
        or rom[0x4030:0x4038] != MAGIC
    ):
        raise ValueError("Expected an 8 MiB Vault cartridge for Game Boy Color")
    if not 1 <= rom[0x4010] <= 5:
        raise ValueError("Bad chapter count")
    if (-sum(rom[308:333]) - 25) & 255 != rom[333]:
        raise ValueError("Invalid cartridge header")
    if (sum(rom) - sum(rom[334:336])) & 65535 != int.from_bytes(rom[334:336], "big"):
        raise ValueError("Cartridge checksum mismatch")


def run(args):
    from workshop import next_build

    if args.cmd == "depths":
        root = args.folder
        spec = generate(args.seed, args.title, args.count)
        source = root / "depths.json"
    else:
        source = args.folder
        if source.is_dir():
            source = source / "depths.json"
        if source.suffix.lower() != ".json":
            raise ValueError("Choose a project folder or the saved JSON file")
        root = source.parent
        spec = json.loads(source.read_text(encoding="utf-8"))
    maze, nights = parse(spec)
    if args.cmd == "depths":
        root.mkdir(parents=True, exist_ok=False)
        source.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print("Source", source.resolve(), flush=True)
    for night in nights:
        noun = "moth" if night.count == 1 else "moths"
        print(
            f"{night.spec['name']:12}  {night.count} {noun}  {len(night.route)} moves  "
            f"{night.states} reachable states checked"
        )
    print(f"{maze.frames} camera views for {len(maze.cells)} walkable squares", flush=True)
    if args.cmd == "depths-check" or getattr(args, "maps_only", False):
        return
    data = cartridge(spec, cache=HERE.parent / ".cache" / "depths")
    validate(data)
    folder = next_build(root / "builds")
    digest = sha256(data).hexdigest()
    title = "-".join(spec["title"].title().split())
    path = folder / f"{title}-{digest[:8]}.gbc"
    path.write_bytes(data)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise RuntimeError("Saved ROM differs from its build")
    (folder / "SHA256.txt").write_text(f"{digest}  {path.name}\n")
    print("ROM", path.resolve(), flush=True)
    if not args.no_play:
        from .replay import play

        results = play(data, spec, folder)
        noun = "night" if len(nights) == 1 else "nights"
        print(f"PyBoy cleared {len(nights)} {noun} and verified {results['pixel_frames']} frames")
        print("Screens", (folder / "play.png").resolve())
        print("Listen", (folder / "Listen.html").resolve())
    return path

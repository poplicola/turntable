"""Pack instrument data, route pages, object poses and terrain for the native renderer."""

from functools import lru_cache
from hashlib import sha256
import json

from . import HERE, instruments, land, objects, routes, world
from .link import runtime

SIZE = 512 * 1024
BANK = 16384
MAGIC = b"TTFLY001"


def _blit(buf, where, src):
    memoryview(buf)[where : where + len(src)] = src


def _lines(height):
    horizon = 57 - (height - 8) * 2 // 5
    camera = 54 + height // 3
    for line in range(128):
        if line < horizon:
            yield 64 - horizon
        else:
            yield (64 + min(land.HEIGHT - 1, round((line - horizon) * 64 / camera)) - line) & 255


@lru_cache(maxsize=1)
def _graphics():
    rom = bytearray([255]) * SIZE
    for height in range(8, 49):
        _blit(rom, 0x4800 + 128 * (height - 8), bytes(_lines(height)))
    _blit(rom, 0x5D00, bytes(min(255, round(84 * 64 / max(z, 1))) for z in range(768)))
    sprites, metas, inks = objects.pack()
    if len(metas) > 1216 or len(sprites) > 3776:
        raise ValueError("Flightway objects exceed the atlas budget")
    _blit(rom, 0x6000, metas)
    _blit(rom, 0x64C0, inks)
    _blit(rom, 0x6500, instruments.panel_font())
    _blit(rom, 0x6500, instruments.panel_font())
    _blit(rom, 0x6800, sprites)
    notice = (HERE.parent / "LICENSE").read_bytes()
    if len(notice) > 2048:
        raise ValueError("License needs more room")
    _blit(rom, 0xB000, notice)
    _blit(rom, 0xA800, instruments.masthead())
    for i, key in enumerate(land.LIGHTS):
        _blit(rom, 0x4700 + i * 64, land.rgb555(land.colors(key)))
        _blit(rom, 0x4040 + i * 32, objects.column_pens(key))
    sky, ids, colors = land.sky_data()
    _blit(rom, 0x9000, sky + ids + colors)
    atlas, pages = land.atlas()
    if len(atlas) != 3840 or len(pages) != 512 or any(len(page) != 896 for page in pages):
        raise ValueError("Unexpected terrain frame size")
    _blit(rom, 0x8000, atlas)
    for i, page in enumerate(pages):
        # Move the ice islands eight strips to the next bank boundary.
        # Now any of the three stock slots can house an independent map.
        slot = i + (8 if i >= 352 else 0)
        pos = 896 * (slot % 18)
        bank = 3 + slot // 18
        _blit(rom, bank * BANK + pos, page)
        _blit(rom, 0x7800 + 3 * i, bytes((bank, 64 + (pos >> 8), pos & 255)))
    for i in range(160):
        pos = 896 * (i % 18)
        _blit(rom, 0x7E00 + 3 * i, bytes((i // 18, 64 + (pos >> 8), pos & 255)))
    return bytes(rom)


def cartridge(spec, runtime_path=HERE / "runtime.json", *, rescue=False):
    routes.check(spec)
    if not rescue and any("hover" in r for r in spec["routes"]):
        raise ValueError("Hover is only supported in rescue missions")
    code = runtime(runtime_path, rescue=rescue)
    rom = bytearray(_graphics())
    _blit(rom, 0, code)
    name = spec["title"].encode("ascii").ljust(15, b"\0")
    _blit(rom, 0x134, name)
    rom[0x148] = 4
    _blit(rom, 0x4000, name + b"\0")
    rom[0x4010] = len(spec["routes"])
    _blit(rom, 0x4020, MAGIC)
    if rescue:
        _blit(rom, 0x4028, b"RESCUE01")
        sprites, metas, inks = objects.pack(rescue=True)
        if len(metas) > 1216 or len(sprites) > 3712:
            raise ValueError("Rescue markers exceed the object atlas")
        _blit(rom, 0x6000, metas)
        _blit(rom, 0x64C0, inks)
        _blit(rom, 0x6800, sprites)
    for i, route in enumerate(spec["routes"]):
        _blit(rom, 0x4100 + 256 * i, routes.encode(route))
    world.pack(rom, spec["routes"])
    rom[333] = (-sum(rom[308:333]) - 25) & 255
    rom[334:336] = bytes(2)
    rom[334:336] = (sum(rom) & 65535).to_bytes(2, "big")
    return bytes(rom)


def validate(rom):
    if (
        len(rom) not in (SIZE, 2 * SIZE)
        or rom[323] != 192
        or rom[327:330] != bytes((25, 4 if len(rom) == SIZE else 5, 0))
        or rom[0x4020:0x4028] != MAGIC
        or not 1 <= rom[0x4010] <= 6
    ):
        raise ValueError("Expected a 512 KiB or 1 MiB Flightway cartridge for Game Boy Color")
    stock = set()
    custom = set()
    for i in range(rom[0x4010]):
        at = 0x4100 + i * 256
        light, _, bank, spacing, kind = rom[at + 19 : at + 24]
        if rom[at + 26] not in (0, 1):
            raise ValueError("Invalid Flightway smooth motion flag")
        if light >= len(land.LIGHTS):
            raise ValueError("Unknown Flightway lighting")
        if not bank:
            stock.add(world.SLOTS[light])
        elif (bank not in world.SLOTS or (bank + 9) * BANK > len(rom)
              or spacing not in world.TOWERS or kind >= len(world.LANDMARKS)):
            raise ValueError("Invalid Flightway landscape banks")
        else:
            custom.add(bank)
    if custom & stock:
        raise ValueError("Flightway routes overlap a stock landscape")
    if not rom[0xB000:].startswith((HERE.parent / "LICENSE").read_bytes()):
        raise ValueError("Incomplete license in Flightway cartridge")
    if (-sum(rom[308:333]) - 25) & 255 != rom[333]:
        raise ValueError("Invalid cartridge header")
    if (sum(rom) - sum(rom[334:336])) & 65535 != int.from_bytes(rom[334:336], "big"):
        raise ValueError("Cartridge checksum mismatch")


def run(args):
    from workshop import next_build

    from . import rescue

    is_rescue = getattr(args, "mission", None) == "rescue"
    if args.cmd == "flightway":
        root = args.folder
        source = root / ("rescue.json" if is_rescue else "flightway.json")
        seed = getattr(args, "world_seed", None)
        if is_rescue:
            spec = rescue.generate(args.seed, args.title or "AIRLIFT", 317 if seed is None else seed)
            rescue.flight(spec)
        else:
            spec = routes.generate(args.seed, args.title or "FLIGHTWAY", seed)
            routes.check(spec)
        root.mkdir(parents=True, exist_ok=False)
        source.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    else:
        source = args.folder
        if source.is_dir():
            if (source / "rescue.json").is_file() and (source / "flightway.json").is_file():
                raise ValueError("Choose flightway.json or rescue.json")
            source = source / ("rescue.json" if (source / "rescue.json").is_file() else "flightway.json")
        if source.suffix.lower() != ".json":
            raise ValueError("Choose a Flightway project folder or its JSON file")
        root = source.parent
        spec = json.loads(source.read_text(encoding="utf-8"))
        is_rescue = isinstance(spec, dict) and spec.get("mission") == "rescue"
    print("Source", source.resolve(), flush=True)
    data = rescue.cartridge(spec) if is_rescue else cartridge(spec)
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

        results = play(data, rescue.flight(spec) if is_rescue else spec, folder)
        for item in results:
            if is_rescue:
                print(item["name"], item["pilots"], "pilots saved in PyBoy")
            else:
                print(item["name"], item["rings"], "rings verified in PyBoy")
        if is_rescue:
            from consolekit import standalone

            standalone(path, folder / "Play.html", run="auto")
        print("Screens", (folder / "play.png").resolve())
        print("Listen", (folder / "Listen.html").resolve())
    return path

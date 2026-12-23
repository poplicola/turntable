"""Public compiler entry point. Check and stage everything before publishing."""

import hashlib
import json
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import __version__, cartridge, kernel, toolchain
from .inspector import write_inspector
from .pack import pack_view
from .world import WALK, cells, directions, route, validate


def dump(path, doc):
    path.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n", encoding="utf-8")


@contextmanager
def staging(target):
    target = Path(target).expanduser()
    if target.is_symlink() or target.exists():
        raise FileExistsError(f"Output already exists: {target}. Choose a new folder with -o.")
    target.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".turntable-") as scratch:
        folder = Path(scratch) / "result"
        folder.mkdir()
        yield folder
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Output appeared during build: {target}")
        folder.rename(target)


def world_hash(w):
    canonical = json.dumps(w, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def analyze(w):
    grid = cells(w)
    reachable = 1 + sum(d != 255 for d in directions(w, grid.index("@")))
    return {
        "title": w["title"],
        "rule": w["rule"],
        "camera": w["camera"],
        "relief": max(int(h) for row in w["heights"] for h in row),
        "rotating_bridges": len(w.get("bridges", [])),
        "ending_pages": len(w.get("story", {}).get("ending", [])),
        "radio_steps": len(w.get("frequency", "")),
        "views": w["views"],
        "walkable": sum(c in WALK for c in grid),
        "reachable": reachable,
        "items": grid.count("*"),
        "shortest_steps": len(route(w)),
        "estimated_rom_bytes": 2 * w["views"] * cartridge.BANK,
    }


def build(world, output, *, preview=False, gbdk=None, source=False, verify=False):
    world = validate(world)
    if preview and (source or verify):
        raise ValueError("Preview cannot include C source or run a ROM check")
    cores = kernel.templates()
    native = not preview and (gbdk is not None or source or not cores)
    tool = toolchain.locate(gbdk) if native else None
    with staging(output) as folder:
        data, frames, stats = zip(*(pack_view(world, i) for i in range(world["views"])))
        report = {
            "turntable": __version__,
            "world_sha256": world_hash(world),
            **analyze(world),
            "patterns_limit": 240,
            "peak_patterns": max(s["tiles"] for s in stats),
            "mean_color_error": round(sum(s["error"] for s in stats) / len(stats), 3),
            "bytes_per_view": cartridge.DATA_SIZE,
            "frames": stats,
        }
        dump(folder / "world.json", world)
        dump(folder / "route.json", route(world))
        write_inspector(folder / "inspector.html", world, frames, stats, data, cores)
        frames[0][0].save(folder / "island.png")
        if native:
            report["rom"] = cartridge.compile_rom(world, data, folder, tool, source)
            report["rom"]["method"] = "source"
        elif not preview:
            report["rom"] = kernel.assemble(world, data, folder, cores)
        dump(folder / "report.json", report)
        if verify:
            from .playtest import test_build

            report["gameplay"] = test_build(folder, folder / "test")
            dump(folder / "report.json", report)
    return report

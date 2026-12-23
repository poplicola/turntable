"""Replay actual files downloaded from the offline browser studio."""

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tempfile import TemporaryDirectory

from turntable.build import dump
from turntable.cinema import lenses
from turntable.kernel import MAGIC, SIZE, assemble, configuration, templates
from turntable.pack import pack_view
from turntable.playtest import test_build
from turntable.world import load

root = Path(sys.argv[1])
for f in sorted(root.glob("*.gbc")):
    w = load(f.with_suffix(".json"))
    folder = root / f.stem
    folder.mkdir()
    rom = f.read_bytes()
    (folder / "game.gbc").write_bytes(rom)
    offset = rom.index(MAGIC)
    assert rom[offset : offset + SIZE] == configuration(w)
    banks = [pack_view(w, a, lens)[0] for a, lens in lenses(w)]
    with TemporaryDirectory() as tmp:
        assemble(w, banks, Path(tmp), templates())
        expected = (Path(tmp) / "game.gbc").read_bytes()
        assert expected == rom, (f, "Browser output differs from Python")
    dump(folder / "world.json", w)
    dump(folder / "report.json", {"rom": {"sha256": hashlib.sha256(rom).hexdigest()}})
    result = test_build(folder, folder / "test")
    print(
        "PASS",
        f.name,
        result["steps"],
        "steps",
        result["checked_views"],
        "views",
        result["intervals"],
    )

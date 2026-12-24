"""Local chapter checkpoints for the optional Adventure player."""

import os
import sys
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

BLANK = bytes(9)


def _lock(handle):
    # The OS releases this lock even if the window or interpreter crashes.
    try:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        raise RuntimeError(
            "Can't lock this checkpoint. Close any other --resume game first."
        ) from exc


def _safe(path):
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        raise ValueError("Expected a local checkpoint file, not a link or directory")
    return path


@contextmanager
def session(rom):
    spec = rom.find(b"TTQUEST2", len(rom) - 3 * 16384)
    if not (
        len(rom) in (2097152, 4194304)
        and rom[0x143] == 0xC0
        and rom[0x147] == 0x1B
        and len(rom) == 32768 << rom[0x148]
        and rom[0x149] == 2
        and 0 <= spec <= len(rom) - 656
        and 2 <= rom[spec + 8] <= 5
    ):
        raise ValueError("--resume needs a Turntable Adventure ROM. Omit it for temporary play.")
    key = sha256(rom).digest()
    directory = Path.home()
    for part in (".turntable", "checkpoints-v1", key.hex()):
        directory /= part
        directory.mkdir(exist_ok=True)
        if directory.is_symlink() or directory.resolve() != directory.parent.resolve() / part:
            raise ValueError("Checkpoint folders must be local directories")
    with _safe(directory / "lock").open("a+b") as handle:
        handle.seek(0)
        _lock(handle)
        yield Checkpoint(directory, key, rom[spec + 8 : spec + 13])


class Checkpoint:
    def __init__(self, directory, key, spec):
        self.key, self.spec = key, spec
        self.paths = [directory / f"{n}.tt" for n in range(2)]
        self.version, self.record = 0, BLANK
        for index, path in enumerate(self.paths):
            if not _safe(path).exists():
                continue
            # 8-byte sequence, 9-byte quest record, 32-byte ROM-bound digest.
            with path.open("rb") as handle:
                data = handle.read(50)
            version, record = int.from_bytes(data[:8], "big"), data[8:17]
            if not (
                len(data) == 49
                and 0 < version < 2**63
                and version % 2 == index
                and data[17:] == sha256(key + data[:17]).digest()
                and self.valid(record)
            ):
                print("Skipping a damaged checkpoint.", file=sys.stderr)
            elif version > self.version:
                self.version, self.record = version, record
        if not self.version and any(path.exists() for path in self.paths):
            raise ValueError("No intact checkpoint. Files preserved. Omit --resume to play.")

    def valid(self, record):
        # Match runtime/adventure/quest.c. Never import external RAM or emulator states.
        return record == BLANK or (
            record[0] == 0xAD
            and record[1] < self.spec[0]
            and record[2] == 255 - record[1]
            and record[3:7] == self.spec[1:]
            and record[7] <= 2
            and record[8] == 255 - record[7]
        )

    def ram(self):
        return (self.record.ljust(16, b"\0") * 2).ljust(8192, b"\0")

    def update(self, game):
        data = bytes(game.memory[0, 0xA000:0xA019])
        record = data[:9]
        if record != data[16:]:
            return  # Cartridge is still writing its second copy.
        if not record[0]:
            record = BLANK
        if record == self.record or not self.valid(record):
            return
        version = self.version + 1
        path = _safe(self.paths[version % 2])
        body = version.to_bytes(8, "big") + record
        with TemporaryDirectory(dir=path.parent) as staging:
            temp = Path(staging) / "next.tt"
            with temp.open("xb") as handle:
                handle.write(body + sha256(self.key + body).digest())
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, path)
        self.version, self.record = version, record
        print(f"Saved area {record[1] + 1}." if record[1] else "Back to area 1.", flush=True)

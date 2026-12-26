"""Cache only camera pages. Actors, maps, guides, songs and titles stay live."""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import islice
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

import numpy as np
import PIL

from .layout import HERE, parse
from .lens import Lens


def fingerprint(camera):
    # Auto-decorated walls depend on moth sight lines. Hash the actual surfaces
    # and geometry, so a placement edit that changes a lamp gets a new key.
    key = sha256(b"Turntable vault 1")
    for name in ("lens.py", "layout.py", "stone.py"):
        key.update(sha256((HERE / name).read_bytes()).digest())
    key.update(
        repr(
            (
                np.__version__,
                PIL.__version__,
                sys.version,
                sys.byteorder,
                camera.maze.walk,
                camera.maze.strides,
            )
        ).encode()
    )
    for field in ("segments", "spans", "zones", "floor", "walls", "ceiling"):
        key.update(sha256(getattr(camera, field).tobytes()).digest())
    return key.digest()


def section(camera, start, end):
    points = islice(camera.poses(), start, end)
    return b"".join(camera.frame(*p) for p in points)


def stripe(data, start, end):
    # Re-import only the module, never the calling user's script.
    worker = run(
        [sys.executable, "-m", "depths.pages", str(start), str(end)],
        input=data,
        cwd=HERE.parent,
        stdout=-1,
        stderr=-1,
    )
    if worker.returncode or len(worker.stdout) != (end - start) * 4096:
        raise RuntimeError(
            "Camera worker failed. " + worker.stderr[-400:].decode(errors="replace")
        )
    return worker.stdout


def bake(spec, camera, folder):
    count = camera.maze.frames
    length = count * 4096
    key = fingerprint(camera)
    # Eight direct-mapped slots bound the cache to 62.5 MiB for all projects.
    path = Path(folder) / f"view-{key[0] % 8}.bin"
    try:
        if path.stat().st_size == length + 64:
            with path.open("rb") as f:
                if f.read(32) == key:
                    digest = f.read(32)
                    pages = f.read(length)
                    if len(pages) == length and sha256(pages).digest() == digest:
                        print(f"Reusing {count} checked views", flush=True)
                        return pages
    except OSError:
        pass

    jobs = max(
        1,
        min(
            count // 250, int(os.environ.get("TURNTABLE_JOBS", 6)), os.cpu_count() or 1
        ),
    )
    if jobs == 1:
        pages = section(camera, 0, count)
    else:
        data = json.dumps(spec).encode()
        # Give the local renderer a little extra work while workers start.
        step = int(count / (jobs + 0.4))
        with ThreadPoolExecutor(jobs - 1) as pool:
            pending = [
                pool.submit(stripe, data, i * step, (i + 1) * step)
                for i in range(jobs - 1)
            ]
            last = section(camera, (jobs - 1) * step, count)
            pages = b"".join(f.result() for f in pending) + last
    if len(pages) != length:
        raise ValueError("Wrong number of camera bytes")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=path.parent) as tmp:
            output = Path(tmp) / path.name
            output.write_bytes(key + sha256(pages).digest() + pages)
            output.replace(path)
    except OSError:
        pass  # A read-only kit still produces a playable cartridge.
    return pages


if __name__ == "__main__":
    maze, nights = parse(json.load(sys.stdin))
    sys.stdout.buffer.write(
        section(Lens(maze, nights), int(sys.argv[1]), int(sys.argv[2]))
    )

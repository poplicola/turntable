"""Pack one island into the 47-bank archive used by the Highwater campaign."""

import json, hashlib
from pathlib import Path
from orbit128 import pack, world, cinema
from orbit128.cartridge import BANK


def anchors(w):
    needed = {k for k, c in enumerate(world.cells(w)) if c in world.WALK}
    needed.update(range(6))
    needed.update((52, 108, 172, 116, 112))
    if len(needed) > 85:
        raise ValueError(
            "The ground camera needs at most 85 anchor slots including the six crossing markers and encounter sites."
        )
    compact = sorted(needed)
    lookup = bytes(compact.index(i) if i in needed else 255 for i in range(225))
    return compact, lookup


def tail_offset(j):
    # 43 tile patterns fit into the unused ends of two dictionary
    # banks and the tails of the eight half-bank zoom views.
    if j < 14:
        return (40 + j // 7) * BANK + 11520 + (j % 7) * 688
    if j < 16:
        return 42 * BANK + 14080 + (j - 14) * 688
    return 43 * BANK + ((j - 16) // 2) * 8192 + 6400 + (j % 2) * 688


def poses(opening):
    for z, count in enumerate((128, 32, 32)):
        for i in range(count):
            yield (128 * i // count, z)
    for grade in (2, 6):
        for bearing in (0, 32, 64, 96):
            yield bearing, grade / 4
    if opening:
        for grade in (1, 3, 5, 7):
            yield 0, grade / 4


def remap(p, parity):
    b = bytearray(p)
    b[4736:5632] = bytes((c & 247) | (parity << 3) for c in b[4736:5632])
    return bytes(b)


def bake(w, opening=False):
    angles = list(poses(opening))
    if opening and w["cinema"].get("dive"):
        angles += cinema.dive(w)
    data = []
    frames = []
    stats = []
    originals = []
    for i, (a, z) in enumerate(angles):
        p, f, s = pack.pack_view(w, a, z, originals=originals)
        if 192 <= i < 200:
            p = remap(p, 1)
        data.append(p)
        frames.append(f)
        stats.append(s)
    stops = {
        i: pack.decode(data[i]).crop((48, 32, 208, 160)).tobytes()
        for i in range(192)
        if i % (32 if i < 128 else 8) == 0
    }
    for start, size in ((0, 128), (128, 32), (160, 32)):
        data, frames = pack.smooth_turns(
            w,
            data,
            frames,
            stats,
            starts=(start,),
            count=size,
            prefix=(96 if start != 160 else 64),
            originals=originals,
        )
    if not all(
        pack.decode(data[i]).crop((48, 32, 208, 160)).tobytes() == value
        for i, value in stops.items()
    ):
        raise ValueError("Compass images changed")
    archive = bytearray(BANK * 47)
    compact, lookup = anchors(w)
    # Each ground view needs only walkable anchors and encounter sites.
    # Four 3584-byte views leave room for one fixed-crop Sky view.
    for i, p in enumerate(data[:128]):
        start = i // 4 * BANK + (i % 4) * 3584
        assert len(compact) <= 85
        xy = b"".join(p[5632 + 2 * k : 5634 + 2 * k] for k in compact).ljust(170, b"\0")
        actors = bytes(p[6146 + k] for k in compact)
        part = p[:1536] + p[3840:5632] + xy + actors
        archive[start : start + len(part)] = part
    for j, p in enumerate(data[128:160]):
        off = 32 * BANK + j * 4096
        trimmed = p[:1536] + p[3840:]
        archive[off : off + 4067] = trimmed
    for j, p in enumerate(data[160:192]):
        off = j * BANK + 14336
        part = p[:336] + p[3968:4480] + p[4864:5376] + p[5632:6082] + p[6146:]
        assert len(part) == 2035
        archive[off : off + len(part)] = part
        extra = tail_offset(j)
        archive[extra : extra + 688] = p[336:1024]
    for layer, (start, quarter) in enumerate(((0, 32), (128, 8), (160, 8))):
        cut = 1024 if layer == 2 else 1536
        span = 3840 - cut
        for j in range(5):
            idx = start + (quarter * j if j < 4 else 1)
            off = (40 + layer) * BANK + j * span
            archive[off : off + span] = data[idx][cut:3840]
        for i in range(4 * quarter):
            p = data[start + i]
            choices = (
                [4]
                if i % 2
                else [i // quarter]
                if not i % quarter
                else [i // quarter, (i // quarter + 1) % 4]
            )
            for j in choices:
                off = (40 + layer) * BANK + j * span
                for tile in set(p[3840:4736]):
                    n = tile ^ 128
                    if n >= cut // 16:
                        a = n * 16
                        assert (
                            p[a : a + 16] == archive[off + a - cut : off + a - cut + 16]
                        ), (i, j, n)
    for idx, page in enumerate(data[192:200]):
        off = 43 * BANK + idx * 8192
        archive[off : off + len(page)] = page
    if opening:
        for page in data[200:]:
            archive.extend(page.ljust(8192, b"\0"))
        archive.extend(bytes(60 * BANK - len(archive)))
    assert len(archive) == (60 if opening else 47) * BANK
    # First Ground page carries the map palette externally, in mission WRAM.
    archive[42 * BANK + 15872 : 42 * BANK + 15936] = data[0][6082:6146]
    return archive, stats


def key(w, first):
    h = hashlib.sha256()
    for f in [
        "bank.py",
        "orbit128/pack.py",
        "orbit128/refit.py",
        "orbit128/render.py",
        "orbit128/shores.py",
        "orbit128/aerie.py",
        "orbit128/cartridge.py",
        "orbit128/cinema.py",
        "orbit128/world.py",
    ]:
        h.update((Path(__file__).parent / f).read_bytes())
    keys = (
        "map",
        "heights",
        "camera",
        "theme",
        "colors",
        "scenery",
        "reflections",
        "framing",
        "terrain",
        "bridges",
        "crossings",
        "tides",
        "cutaway",
        "views",
        "inkSets",
        "tram",
    )
    h.update(
        json.dumps(
            [
                first,
                {k: w.get(k) for k in keys},
                w["cinema"].get("light"),
                w["cinema"].get("dive"),
                w["cinema"].get("shots") if first else None,
            ],
            sort_keys=True,
        ).encode()
    )
    return h.hexdigest()


def cached(folder, fingerprint):
    page = folder / f"{fingerprint}.bin"
    try:
        metadata = json.loads(page.with_suffix(".json").read_text())
        if (
            isinstance(metadata, dict)
            and metadata.get("key") == fingerprint
            and page.stat().st_size == metadata["bytes"]
            and hashlib.sha256(page.read_bytes()).hexdigest() == metadata["sha256"]
        ):
            return page
    except (OSError, KeyError, ValueError):
        pass
    return None


def atomic_write(path, data):
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    Path(f.name).replace(path)


def bake_one(w, folder, first, fingerprint):
    filename = folder / f"{fingerprint}.bin"
    statsfile = filename.with_suffix(".json")
    data, stats = bake(w, first)
    report = dict(
        title=w["title"],
        key=fingerprint,
        bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        views=len(stats),
        error=round(sum(s["error"] for s in stats) / len(stats), 3),
        stops=12,
    )
    atomic_write(filename, data)
    atomic_write(statsfile, (json.dumps(report, indent=2) + "\n").encode())

    return filename


def prepare(boards, folder):
    """Render independent islands in parallel. Reuse checked pages on edits."""
    import os
    from concurrent.futures import ThreadPoolExecutor

    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    pending = {}
    order = []
    for i, w in enumerate(boards):
        k = key(w, not i)
        order.append(folder / f"{k}.bin")
        if k not in pending and not cached(folder, k):
            pending[k] = (w, folder, not i, k)
    if pending:
        print(f"Rendering {len(pending)} of {len(order)} islands", flush=True)
    else:
        print(f"Reusing {len(order)} rendered islands", flush=True)
    jobs = min(
        len(pending), int(os.environ.get("TURNTABLE_JOBS", 5)), os.cpu_count() or 1
    )
    if jobs > 1:
        # Spawn the renderer directly. macOS's multiprocessing would re-run
        # any unguarded caller, including the user's build script.
        with ThreadPoolExecutor(jobs) as pool:
            for f in [pool.submit(render_worker, *args) for args in pending.values()]:
                f.result()
    else:
        for args in pending.values():
            bake_one(*args)
    return order


def render_worker(w, folder, first, k):
    import subprocess, sys

    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--render"],
        input=json.dumps([w, str(folder.resolve()), first, k]).encode(),
        stderr=subprocess.PIPE,
    )
    if proc.returncode or not cached(folder, k):
        raise RuntimeError(
            f"Rendering {w['title']} failed. "
            + proc.stderr.decode(errors="replace")[-1000:]
        )


def bake_file(src, out, first):
    w = world.load(src)
    folder = Path(out)
    folder.mkdir(exist_ok=True, parents=True)
    k = key(w, first)
    return cached(folder, k) or bake_one(w, folder, first, k)


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--render"]:
        w, folder, first, k = json.load(sys.stdin.buffer)
        bake_one(w, Path(folder), first, k)

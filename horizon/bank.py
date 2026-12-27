"""Pack one island into the 47-bank archive used by the Highwater campaign."""

import hashlib
import json
from pathlib import Path

from orbit128 import cinema, pack, weather, world
from orbit128.cartridge import BANK
from orbit128.refit import ground_points
from orbit128.render import coastal_palette

# Each ground record ends with 255 bytes and a weather/tile-count byte.
# Above 85 anchors, keep three arbitrary bridge heights there and put
# ordinary sprite indices in unused CGB attribute bit 4. Up to 126 XY
# pairs fit directly. Larger maps use every interior square if needed.
INLINE_ANCHORS = 85
DIRECT_ANCHORS = 126
GROUND_ANCHORS = 175
TRACK_START = 43


def anchors(w):
    needed = {k for k, c in enumerate(world.cells(w)) if c in world.WALK}
    needed.update(range(6))
    needed.update((52, 108, 172, 116, 112))
    if len(needed) > GROUND_ANCHORS:
        raise ValueError(
            f"The ground camera needs at most {GROUND_ANCHORS} anchor slots including the six crossing markers and encounter sites."
        )
    compact = sorted(needed)
    lookup = bytes(compact.index(i) if i in needed else 255 for i in range(225))
    return compact, lookup


def ground_record(prefix, page, compact):
    dense = len(compact) > DIRECT_ANCHORS
    direct = compact[:TRACK_START] if dense else compact
    xy = b"".join(page[5632 + 2 * k : 5634 + 2 * k] for k in direct)
    actors = bytes(page[6146 + k] for k in compact)
    if len(compact) <= INLINE_ANCHORS:
        return prefix + xy.ljust(INLINE_ANCHORS * 2, b"\0") + actors
    record = bytearray(prefix + xy.ljust(DIRECT_ANCHORS * 2, b"\0") + actors[:3])
    for j in range(3, len(actors)):
        code, remainder = divmod(actors[j], 14)
        if remainder or code > 8:
            raise ValueError("Invalid ground sprite base")
        pos = 3328 - (768 if dense else 512) + 4 * j
        for bit in range(4):
            if record[pos + bit] & 16:
                raise ValueError("Ground attribute bit already in use")
            record[pos + bit] |= (code >> (3 - bit) & 1) << 4
    return record


def track_offset(angle, slot):
    # Each of the four 3584-byte pages holds 43 direct pairs, 33 tracks,
    # one pad byte, and three deck heights before the weather byte.
    q = slot - TRACK_START
    page = (angle // 4) * BANK + (q & 3) * 3584
    return page + 3328 + 2 * TRACK_START + 5 * (q >> 2)


def write_tracks(archive, pages, compact):
    # The nearer edge travels farther to the left than the far edge does
    # to the right. The current ground lenses fit X in [-10, 5] and Y in
    # [-8, 7]. Reject a lens outside those bounds instead of truncating.
    # The six outer markers always stay in the direct portion.
    for angle in range(0, 128, 4):
        for j in range(TRACK_START, len(compact)):
            k = 5632 + 2 * compact[j]
            p = track_offset(angle, j)
            x, y = pages[angle][k : k + 2]
            archive[p : p + 2] = bytes((x, y))
            for tick in range(1, 4):
                u, v = pages[angle + tick][k : k + 2]
                dx, dy = u - x + 10, v - y + 8
                if not (0 <= dx < 16 and 0 <= dy < 16):
                    raise ValueError(
                        f"Ground anchor {compact[j]} exceeds track range at angle {angle + tick}"
                    )
                archive[p + tick + 1] = (dx << 4) | dy
                x, y = u, v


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


def extra_tiles(w, frames):
    # Moving ground pages alone follow every walkable anchor and the
    # fixed arena sites. All stops and every other lens keep their format.
    points = ground_points(w)
    extra = []
    for i, (_, xy) in enumerate(frames[:128]):
        # The follow camera centers boots at row 72. On a deck (or in
        # battle) the framing only moves up. Keep a full 17-row DMA window.
        last = max(32, int(xy[points, 1].max()) - 72)
        dead = max(0, min(4, (95 - last) // 8))
        extra.append(4 * dead if i % 32 else 0)
    return extra


def share_ground(w):
    # An interactive turn always leaves a compass stop on an odd view,
    # which loads the resident patterns in VRAM bank 1. A scripted ground
    # shot can address an intermediate view directly, so keep independent
    # dictionaries on islands with a ground-level circle or swing.
    return not any(
        shot["lens"] == 0 and "circle" in shot
        for shot in w.get("cinema", {}).get("shots", [])
    )


def bake(w, opening=False):
    angles = list(poses(opening))
    if opening and w["cinema"].get("dive"):
        angles += cinema.dive(w)
    data = []
    frames = []
    stats = []
    originals = []
    waves = coastal_palette(w)
    reserve = weather.RESERVED if waves else 0
    flags = {i: [] for i in range(0, 128, 32)}
    for i, (a, z) in enumerate(angles):
        if i < 128 and a % 32:
            p, f, s = pack.prepare_ground(w, a, originals)
        else:
            p, f, s = pack.pack_view(
                w,
                a,
                z,
                originals=originals,
                reserve=reserve if not z and not a % 32 else 0,
                flags=flags.get(i) if waves else None,
                defer=i < 192 and a % 32 != 0,
            )
        if 192 <= i < 200:
            p = remap(p, 1)
        data.append(p)
        frames.append(f)
        stats.append(s)
    extra = extra_tiles(w, frames)
    share = share_ground(w)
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
            reserve=reserve if not start else 0,
            extra=extra if not start else None,
            share=share and not start,
            # Verify every image and metric without retaining RGB copies.
            keep_previews=False,
        )
    if not all(
        pack.decode(data[i]).crop((48, 32, 208, 160)).tobytes() == value
        for i, value in stops.items()
    ):
        raise ValueError("Compass images changed")
    archive = bytearray(BANK * 47)
    if waves:
        # One phase in each free gap after the second Sky tail (7,776).
        # The 384-byte payload ends exactly at the half-bank boundary.
        for phase in range(8):
            off = 43 * BANK + phase * 8192 + weather.OFFSET
            assert tail_offset(17 + 2 * phase) + 688 <= off
            archive[off : off + 128] = weather.crests(phase, w.get("water_motion"))
        for i in range(0, 128, 32):
            data[i], banner = weather.animate(w, data[i], originals[i], flags[i])
            stats[i]["tiles"] = len(set(data[i][3840:4736]))
            stats[i]["error"] = pack.packed_error(w, originals[i], data[i])
            for phase in range(8):
                off = 43 * BANK + phase * 8192 + weather.OFFSET + 128 + i * 2
                archive[off : off + 64] = banner[phase].tobytes()
            archive[(i // 4) * BANK + 3583] = weather.MARKER
    compact, _ = anchors(w)
    # Each ground view needs only walkable anchors and encounter sites.
    # Four 3584-byte views leave room for one fixed-crop Sky view.
    for i, p in enumerate(data[:128]):
        start = i // 4 * BANK + (i % 4) * 3584
        # Each unreachable pair of 32-byte map and attribute rows
        # buys four extra 16-byte CHRs. XY starts at 3328 either way.
        cut = 1536 + extra[i] * 16
        rows = 896 - extra[i] * 8
        prefix = p[:cut] + p[3840 : 3840 + rows] + p[4736 : 4736 + rows]
        part = ground_record(prefix, p, compact)
        if i % 32:
            archive[start + 3583] = extra[i]
        archive[start : start + len(part)] = part
    if len(compact) > DIRECT_ANCHORS:
        write_tracks(archive, data, compact)
    for j, p in enumerate(data[128:160]):
        off = 32 * BANK + j * 4096
        trimmed = p[:1536] + p[3840:]
        archive[off : off + 4067] = trimmed
    for j, p in enumerate(data[160:192]):
        off = j * BANK + 14336
        part = p[:336] + p[3968:4480] + p[4864:5376] + p[5632:6082] + p[6146:]
        assert len(part) == 2035
        archive[off : off + len(part)] = part
        tail = tail_offset(j)
        archive[tail : tail + 688] = p[336:1024]
    # Retain the four full compass dictionaries even when both moving
    # pages share the fifth one. Verify each referenced slot, not just
    # the dictionaries at the ends of the turn.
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
                if i % 2 or (not layer and share and i % quarter)
                else [i // quarter]
                if not i % quarter
                else [i // quarter, (i // quarter + 1) % 4]
            )
            for j in choices:
                off = (40 + layer) * BANK + j * span
                for tile in set(p[3840:4736]):
                    n = tile ^ 128
                    if n >= cut // 16 + (extra[i] if not layer else 0):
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
    from PIL import __version__ as pillow
    from numpy import __version__ as numpy

    h = hashlib.sha256(f"{pillow}/{numpy}/".encode())
    for f in [
        "bank.py",
        "orbit128/pack.py",
        "orbit128/weather.py",
        "orbit128/refit.py",
        "orbit128/render.py",
        "orbit128/highlands.py",
        "orbit128/cascades.py",
        "orbit128/geometry.py",
        "orbit128/landmarks.py",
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
        "shading",
        "waterfalls",
        "water_motion",
        "landmarks",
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
                # The film is rebuilt on every edit. The archive only
                # needs the actual descent, whether Ground tiles are
                # shared, and which centers compete for them. Repeated
                # centers get extra votes, so keep duplicates.
                cinema.dive(w) if first and w["cinema"].get("dive") else None,
                share_ground(w),
                sorted((shot["x"], shot["z"]) for shot in w["cinema"].get("shots", [])),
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
    import subprocess
    import sys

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

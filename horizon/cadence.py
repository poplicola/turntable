"""Measure camera cadence on the ROM and test pixels visible between sprites."""

from collections import Counter
from hashlib import sha256
import json
import numpy as np
from PIL import Image
from inspector import extract
from islands import frame, B
from orbit128.pack import decode
from verify import Tester


def check_pixels(pad, expected, sprites, where):
    shown = pad.gb.screen.ndarray[:128, :, :3]
    if expected.shape != shown.shape:
        raise RuntimeError(f"Invalid camera range on {where}")
    bad = np.any(shown != expected, axis=-1)
    # CGB sprite coordinates include an 8px horizontal and 16px vertical bias.
    for y, x in zip(sprites[::4], sprites[1::4]):
        if x and y:
            bad[max(0, y - 16) : y, max(0, x - 8) : x] = False
    if bad.any():
        y, x = np.argwhere(bad)[0]
        raise RuntimeError(f"{where} differs at ({x}, {y}) on frame {pad.frames}")


def lap(pad, pages, pics, direction, title):
    n = len(pages)
    delta = 128 // n
    m = pad.m
    start = m[0xC501]
    last = m[0xC502]
    pad.expect(not last and not m[0xC504], "Camera must start at north")
    begin = pad.frames
    turns = []
    while pad.frames - begin < 480:
        bearing = m[0xC502]
        visible = None
        if bearing != last:
            pad.expect(
                bearing == (last + direction * delta) % 128, "Skipped camera angle"
            )
            pad.expect(m[0xC501] == start and m[0xC500] == 1, "Left the starting point")
            page, xy = pages[bearing // delta]
            sx, sy, px, py = m[0xC506:0xC50A]
            pad.expect((px, py) == xy, "Camera anchor changed")
            pad.expect((m[0xFF43], m[0xFF42]) == (sx, sy + 32), "Unexpected scroll")
            visible = page[sy : sy + 128, sx : sx + 160]
            oam = m[0xFE00:0xFE30]
            turns.append(pad.frames - begin)
            last = bearing
        pad.act(
            1, ("b right" if direction > 0 else "b left") if len(turns) < n - 2 else ""
        )
        if visible is not None:
            check_pixels(pad, visible, oam, f"{title}, angle {bearing}")
            if direction > 0 and len(turns) in (1, n // 8, n // 4, n // 2):
                pics.append(pad.gb.screen.image.convert("RGB"))
        if len(turns) == n:
            break
    pad.act(15)
    pad.expect(
        len(turns) == n and m[0xC502] == 0 and not m[0xC504], "Incomplete rotation"
    )
    gaps = [b - a for a, b in zip(turns, turns[1:])]
    return dict(
        direction="right" if direction == 1 else "left",
        angles=n,
        total_frames=turns[-1],
        first_change=turns[0],
        interval_histogram=dict(sorted(Counter(gaps).items())),
        longest_gap=max(gaps),
        change_frames=turns,
    )


def measure(path, folder, island=None):
    if path.stat().st_size in (32 * B, 64 * B, 512 * B):
        with path.open("rb") as f:
            f.seek(0x4020)
            signature=f.read(24)
        if signature[:8]==b"TTFLY001" or signature[16:]==b"TTDEPTH1":
            from instruments import bench
            if island is not None:
                raise ValueError("Remove --island to check the whole cartridge")
            return bench(path,folder)
    if path.stat().st_size == 32768:
        from channel.lens import measure as race_camera

        return race_camera(path, path.read_bytes(), folder, island)
    if path.stat().st_size not in (32 * B, 64 * B, 128 * B, 256 * B):
        raise ValueError("Choose a Turntable cartridge")
    rom = path.read_bytes()
    if rom[0x8001:0x8009] == b"TTARCADE":
        from cabinet.lens import measure as board_camera

        return board_camera(path, rom, folder, island)
    maps = extract(rom)["maps"]
    if island is not None and island not in range(1, len(maps) + 1):
        raise ValueError(f"Choose island 1 to {len(maps)}")
    report = dict(
        rom=path.name, sha256=sha256(rom).hexdigest(), camera=[], verified_views=0
    )
    import questplay
    save = None
    if island != 1 and questplay.installed(rom):
        save, _, _ = questplay.voyage(rom)
        report["day_unlock"] = "Played from a blank battery in PyBoy"
    for i, level in enumerate(maps, 1):
        if island is not None and island != i:
            continue
        pad = Tester(path, save=save)
        shots = []
        try:
            pad.act(205)
            for _ in range(i - 1):
                pad.tap("right", 92)
            pad.expect(pad.m[0xC51B] == i - 1, "Could not select island")
            pad.tap("start", 32)
            if pad.m[0xC500] == 4:
                pad.tap("start", 30)
            pad.expect(pad.m[0xC500] == 1, "Could not enter island")
            blob = rom[level["base"] : level["base"] + level["banks"] * B]
            survey, sky = level["upper_views"]
            anchor = 5632 + 2 * level["anchor"]
            for z, (start, n, lens) in enumerate(
                [(0, 128, "ground"), (128, survey, "survey"), (128 + survey, sky, "sky")]
            ):
                if z:
                    pad.tap("b up", 35)
                record = dict(island=i, title=level["title"], lens=lens)
                report["camera"].append(record)
                if pad.m[0xC50F] != z * 4:
                    record["skipped"] = "Lens unavailable from the start"
                    print(i, lens, record["skipped"])
                    continue
                pages = []
                for slot in range(start, start + n):
                    data = frame(blob, slot, None, lookup=level["lookup"])
                    pages.append(
                        (np.asarray(decode(data)), tuple(data[anchor : anchor + 2]))
                    )
                results = [lap(pad, pages, shots, d, level["title"]) for d in (1, -1)]
                report["verified_views"] += 2 * n
                record["laps"] = results
                print(
                    i,
                    lens,
                    n,
                    "angles, right and left",
                    *(v["total_frames"] for v in results),
                    "frames",
                    flush=True,
                )
            sheet = Image.new("RGB", (640, 144 * (len(shots) // 4)))
            for k, pic in enumerate(shots):
                sheet.paste(pic, (k % 4 * 160, k // 4 * 144))
            sheet.save(folder / f"island-{i}.png")
            (folder / f"island-{i}-inputs.json").write_text(json.dumps(pad.log))
        except Exception:
            pad.gb.screen.image.save(folder / f"failure-{i}.png")
            raise
        finally:
            pad.gb.stop(False)
    (folder / "camera.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Checked", report["verified_views"], "turning views against the ROM in PyBoy")
    return report

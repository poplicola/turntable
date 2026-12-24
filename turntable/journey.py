"""Connect two to four cinematic islands on one 4 MiB cartridge."""

import json
from pathlib import Path

from . import cinema, kernel, music, postcards
from .build import build, dump, staging
from .cartridge import BANK, DATA_SIZE, NOTICE, inspect_rom
from .world import WorldError, art_bytes, cells, validate

MAGIC = b"TTROUTE1"
# 3 KiB director window in WRAM, including 3 bytes for patrol details.
FILM_SIZE = 3072
TICK_LIMIT = (FILM_SIZE - cinema.TRACK - 3) // 3


def prepare(worlds):
    if len(worlds) not in (2, 3, 4):
        raise WorldError("A journey connects two to four islands")
    n = 64 if len(worlds) == 2 else 32
    stages = []
    for j, world in enumerate(worlds, 1):
        source = validate(world)
        scene = dict(source.get("cinema", {}))
        shots = []
        for k, shot in enumerate(scene.get("shots", [])):
            if shot.get("circle") or (not k and scene.get("orbit")):
                minimum = 2 * n + 1 + (48 if k else 0)
                shot = {**shot, "frames": max(minimum, shot["frames"])}
            shots.append(shot)
        w = validate(
            {**source, "views": n, "camera": "perspective", "cinema": {**scene, "shots": shots}}
        )
        shots = w["cinema"]["shots"]
        if shots and sum(s["frames"] for s in shots) + cinema.RETURN > TICK_LIMIT:
            raise WorldError(f"Island {j} opening exceeds {TICK_LIMIT - cinema.RETURN} shot frames")
        stages.append(w)
    return stages


def _join(stages, folder, race=None, prize=None):
    kernels = kernel.templates()
    if not kernels or "journey" not in kernels:
        raise RuntimeError("Rebuild the journey runtime with tools/link.py")
    n = stages[0]["views"]
    rom = bytearray(256 * BANK)
    rom[:BANK] = kernel.base_page(kernels, n, family="journey")
    rom[254 * BANK : 255 * BANK] = kernel.director(kernels, n, family="journey")
    rom[255 * BANK : 255 * BANK + len(NOTICE)] = NOTICE
    header = rom[:BANK]
    if header.count(MAGIC) != 1 or header[header.index(MAGIC) + 8] != n:
        raise ValueError("Wrong journey template")
    rom[header.index(MAGIC) + 9] = len(stages)
    banks = []
    for j, w in enumerate(stages, 1):
        single = (folder / f"island-{j}" / "game.gbc").read_bytes()
        views = [single[i * BANK : i * BANK + DATA_SIZE] for i in range(1, 3 * n + 25)]
        start = (249 + j) * BANK
        if race:
            rom[start + 1023] = race[j - 1]
        if prize and j == len(stages):
            # Keep the same VRAM parity as the last story frame.
            pages = w["postcards"]
            rom[start + 1022] = 5 + len(pages)
            alternate = {**w, "postcards": [*pages[:-1], prize]}
            _, image = list(postcards.banks(alternate))[-1]
            bonus = (242 + 2 * (j - 1)) * BANK + BANK // 2
            rom[bonus : bonus + len(image)] = image
        keys = cinema.lighting(w, views[0])
        for payload in views:
            payload += keys
            address = BANK + len(banks) * (BANK // 2)
            rom[address : address + len(payload)] = payload
            banks.append(payload)
        # Six half-banks per two islands, reserved above all terrain.
        for k, (_, card) in enumerate(postcards.banks(w)):
            slot = (241 + 2 * (j - 1)) * BANK + k * (BANK // 2)
            rom[slot : slot + len(card)] = card
        # One chapter metadata block per bank mirrors C700-DAFF.
        film = cinema.program(w, views)
        for offset, block in (
            (0, kernel.configuration(w)),
            (0x400, art_bytes(w)),
            (0x700, music.song_bytes(w)),
            (0x800, film[: FILM_SIZE - 3] + film[-3:]),
        ):
            dest = start + offset
            rom[dest : dest + len(block)] = block
    rom[0x134:0x143] = stages[0]["title"].replace(" ", "")[:11].encode("ascii").ljust(15, b"\0")
    rom[0x148] = 7
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 255
    rom[0x14E:0x150] = b"\0\0"
    rom[0x14E:0x150] = (sum(rom) & 65535).to_bytes(2, "big")
    for i, payload in enumerate(banks):
        address = BANK + i * (BANK // 2)
        if rom[address : address + len(payload)] != payload:
            raise ValueError(f"Chapter view {i} changed during assembly")
    info = inspect_rom(rom, [])
    (folder / "game.gbc").write_bytes(rom)
    return info


def verify(stages, folder):
    import numpy as np

    from .pack import decode
    from .playtest import Controller, assert_landscape, check, verify_lcd

    r = Controller(folder / "game.gbc")
    dest = folder / "test"
    dest.mkdir()
    results = []
    try:
        for j, w in enumerate(stages):
            src = folder / f"island-{j + 1}" / "test"
            tape = json.loads((src / "buttons.json").read_text())
            # Split a held input at the standalone game’s first playable
            # frame. Check the actual scanout against the original bank.
            spawn = (
                r.frames
                + json.loads((src / "checkpoints.json").read_text())["points"]["spawn"]["frame"]
            )
            latch = None
            verified = False
            win = False
            crossing_frames = 0
            plates = 0
            for i, cmd in enumerate(tape):
                end = r.frames + cmd["frames"]
                if r.frames < spawn <= end:
                    r.act(spawn - r.frames, cmd["buttons"])
                    cell = cells(w).index("@")
                    check(r.m[0xC500:0xC504] == [1, cell, 0, 0], "wrong arrival")
                    with (src.parent / "game.gbc").open("rb") as stream:
                        stream.seek(BANK)
                        payload = stream.read(DATA_SIZE)
                    xy = 5632 + 2 * cell
                    latch = assert_landscape(
                        r, np.asarray(decode(payload)), payload[xy : xy + 2], cell
                    )
                if latch is not None and end > r.frames:
                    r.act(1, cmd["buttons"])
                    verify_lcd(r, latch)
                    r.snap().save(dest / f"spawn-{j + 1}.png")
                    verified = True
                    latch = None
                if win:
                    # A working next title can hide a half-second white
                    # flash. Inspect the actual frames between islands.
                    while r.frames < end:
                        r.act(1, cmd["buttons"])
                        check(
                            r.m[0xFF40] & 128 and np.ptp(r.gb.screen.ndarray[:, :, 0]) > 0,
                            f"blank chapter transition on frame {r.frames}",
                        )
                        crossing_frames += 1
                elif r.frames < end:
                    r.act(end - r.frames, cmd["buttons"])
                if i == 0:
                    check(r.m[0xC500] == 0 and r.m[0xC51B] == j, f"island {j + 1} title")
                    check(
                        bytes(r.m[0xC700 : 0xC700 + kernel.SIZE]) == kernel.configuration(w),
                        "wrong active map",
                    )
                    r.snap().save(dest / f"title-{j + 1}.png")
                if r.m[0xC500] == 2 and not win:
                    check(r.m[0xC501] == cells(w).index(">"), "wrong gate")
                    win = True
                    if not w.get("postcards"):
                        r.snap().save(dest / f"win-{j + 1}.png")
                if (
                    w.get("postcards")
                    and win
                    and not cmd["buttons"]
                    and r.m[0xC500] == 2
                    and r.m[0xC50D] == 6 + plates
                ):
                    image = r.snap()
                    postcards.verify_lcd(w, plates, image)
                    plates += 1
                    image.save(dest / f"ending-{j + 1}-{plates}.png")
                    if plates == len(w["postcards"]):
                        image.save(dest / f"win-{j + 1}.png")
            check(plates == len(w.get("postcards", [])), "missing chapter artwork")
            check(
                verified and win and r.m[0xC500] == 0 and r.m[0xC51B] == (j + 1) % len(stages),
                f"island {j + 1} advance, scene {r.m[0xC500]}, chapter {r.m[0xC51B]}",
            )
            results.append(
                {
                    "title": w["title"],
                    "won": True,
                    "lcd_checked": verified,
                    "transition_frames_checked": crossing_frames,
                    "end_frame": r.frames,
                }
            )
        dump(dest / "buttons.json", r.log)
        return results
    finally:
        r.stop()


def journey(worlds, output, *, record=False, race=None, prize=None):
    stages = prepare(worlds)
    if race is not None and (
        not isinstance(race, list)
        or len(race) != len(stages)
        or any(type(n) is not int or not 1 <= n <= 255 for n in race)
        or any(w.get("seconds") for w in stages)
    ):
        raise WorldError("Race needs one 1–255 second limit for each untimed island")
    if prize is not None:
        if not race or not stages[-1].get("postcards"):
            raise WorldError("A prize needs race times and an illustrated final island")
        last = stages[-1]
        postcards.check({**last, "postcards": [*last["postcards"][:-1], prize]})
    with staging(Path(output)) as folder:
        for i, w in enumerate(stages, 1):
            build(w, folder / f"island-{i}", verify=True)
        report = {"rom": _join(stages, folder, race, prize), "views": stages[0]["views"]}
        if race:
            report["race"] = race
        if prize:
            report["race_prize"] = True
            dump(folder / "prize.json", prize)
        report["chapters"] = verify(stages, folder)
        if record:
            from .lcd import follow
            from .replay import replay

            guided = follow(folder / "game.gbc", folder / "test/guide")
            if guided["chapters"] != len(stages) or guided["sha256"] != report["rom"]["sha256"]:
                raise RuntimeError("Screen-only playthrough disagrees with the linked ROM")
            report["guide"] = guided
            replay(folder)
        dump(folder / "report.json", report)
        return report

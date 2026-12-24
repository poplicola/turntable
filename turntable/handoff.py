"""Local emulator checks and a read-only cartridge handoff. No device access."""

import hashlib
import json
import tempfile
from pathlib import Path

from .cartridge import inspect_rom


def a_only(rom):
    """An accessibility shortcut can accidentally solve an entire adventure."""
    from turntable.playtest import Controller

    r = Controller(rom)
    try:
        r.act(180)
        for _ in range(140):
            r.act(25, "a")
            r.act(5)
            if r.m[0xC500] == 2:
                return True
        return False
    finally:
        r.stop()


def playtest(w, folder):
    from turntable.build import build, dump, pickup_plan
    from turntable.lcd import follow
    from turntable.replay import replay

    report = build(w, folder, verify=True)
    test = report["gameplay"]
    guide = follow(folder / "game.gbc", folder / "test" / "guide", turns=0 if "seconds" in w else 1)
    if not (test["won"] and test["restarted"] and guide["won"] and guide["sha256"] == test["sha256"]):
        raise RuntimeError("The guide and controller tests did not both pass.")
    replay(folder)
    result = {
        "title": w["title"],
        "folder": str(folder),
        **pickup_plan(w, json.loads((folder / "route.json").read_text())),
        "files": [
            f
            for f in (
                "game.gbc",
                "world.json",
                "inspector.html",
                "playthrough.gif",
                "test/proof.png",
                "test/camera.png",
                "test/shots.png",
                "test/story.png",
            )
            if (folder / f).is_file()
        ],
        "won": True,
        "restarted": True,
        "guide_won": True,
        "checkpoints": test["checkpoints"],
        "sha256": test["sha256"],
    }
    if w["auto_walk"] and a_only(folder / "game.gbc"):
        result["warning"] = (
            "A alone reached the ending. To require steering, set auto_walk to false. "
            "Select will still show the guide."
        )
    dump(folder / "result.json", result)
    return result


def adventure_check(folder, report, binary):
    from .playtest import Controller

    if (
        len(binary) not in (2097152, 4194304)
        or binary[0x143] != 0xC0
        or binary[0x147] != 0x1B
        or len(binary) != 32768 << binary[0x148]
        or binary[0x149] != 2
    ):
        raise ValueError("Expected a GBC Adventure with MBC5 and 8 KiB battery RAM")
    if binary[0x14D] != (-sum(binary[0x134:0x14D]) - 25) & 255:
        raise ValueError("Adventure header checksum mismatch")
    checksum = (sum(binary) - sum(binary[0x14E:0x150])) & 65535
    if int.from_bytes(binary[0x14E:0x150], "big") != checksum:
        raise ValueError("Adventure global checksum mismatch")
    doc = json.loads((folder / "adventure.json").read_text(encoding="utf-8"))
    fingerprint = hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).digest()[:4]
    areas = len(doc["worlds"])
    if not (
        2 <= areas <= 5
        and areas == report["areas"]
        and fingerprint.hex() == report["save_id"]
        and b"TTQUEST2" + bytes([areas]) + fingerprint in binary
    ):
        raise ValueError("Adventure source or save ID differs from this ROM")
    info = {"sha256": hashlib.sha256(binary).hexdigest(), "bytes": len(binary), "mapper": "MBC5"}
    if any(info[key] != report[key] for key in ("sha256", "bytes")):
        raise ValueError("Different ROM than the Adventure build")
    r = Controller(folder / "game.gbc")
    try:
        r.act(180)
        if (
            r.m[0xC500] != 0
            or not r.m[0xFF4D] & 128
            or not any(a != b for a, b in r.snap().getextrema())
        ):
            raise ValueError("Adventure failed to boot in double speed")
    finally:
        r.stop()
    return info


def check_progress(folder, report, binary):
    """Play a private copy, then test both checkpoint records on cold boots."""
    from io import BytesIO

    from pyboy import PyBoy

    from .questtest import CHAPTER, COVER, SCENE, verify

    doc = json.loads((folder / "adventure.json").read_text(encoding="utf-8"))
    save = BytesIO()
    with tempfile.TemporaryDirectory() as work:
        (Path(work) / "game.gbc").write_bytes(binary)
        run = verify(work, doc, gift=report.get("gameplay", {}).get("gift", "reach"), battery=save)
    saved = save.getvalue()
    if len(saved) != 8192:
        raise ValueError("Unexpected size for Adventure checkpoint data")
    last = report["areas"] - 1
    for broken in ((), (0,), (16,), (0, 16)):
        sample = bytearray(saved)
        for marker in broken:
            sample[marker] = 0
        player = PyBoy(BytesIO(binary), window="null", ram_file=BytesIO(sample))
        try:
            player.set_emulation_speed(0)
            player.tick(185, True)
            expected = 0 if len(broken) == 2 else last
            if (player.memory[SCENE], player.memory[CHAPTER]) != (COVER, expected):
                raise ValueError("Could not recover the expected Adventure checkpoint")
        finally:
            player.stop(False)
    return {
        "won": run["won"],
        "frames": run["frames"],
        "resumed_area": last + 1,
        "both_records_checked": True,
        "invalid_save_rejected": True,
    }


def deploy_check(folder):
    """Validate the exact on-disk ROM, then independently follow its visible guide."""
    folder = Path(folder).resolve()
    rom = folder / "game.gbc"
    if rom.is_symlink() or not rom.is_file() or rom.stat().st_size > 4194304:
        raise ValueError("Choose a build folder with its original game.gbc")
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    binary = rom.read_bytes()
    if "areas" in report:
        info = adventure_check(folder, report, binary)
        evidence = {
            "areas": report["areas"],
            "save_id": report["save_id"],
            "guide_won": None,
            "boot_checked": True,
            "rom_sram_bytes": 8192,
            "emulator_progress": check_progress(folder, report, binary),
            "save_requirement": "Confirm 8 KiB battery-backed SRAM support. Physical saves unverified.",
        }
    else:
        info = inspect_rom(binary, [])
        evidence = check_guide(folder, rom, report, info)
    return handoff(folder, rom, info, evidence)


def check_guide(folder, rom, report, info):
    from .lcd import follow

    sha = info["sha256"]
    if sha != report["rom"]["sha256"] or info["bytes"] != report["rom"]["bytes"]:
        raise ValueError("Different ROM than the verified build")
    if "chapters" in report:
        tests = report["chapters"]
        if not (2 <= len(tests) <= 4 and all(t["won"] and t["lcd_checked"] for t in tests)):
            raise ValueError("Missing verified chapters")
        chapters = len(tests)
    else:
        from .playtest import verify_build

        verify_build(folder)
        test = report.get("gameplay", {})
        if not (test.get("won") and test.get("restarted") and test.get("sha256") == sha):
            raise ValueError("Use a verified build with a win and restart")
        chapters = 1
    with tempfile.TemporaryDirectory() as tmp:
        guide = follow(rom, Path(tmp) / "guide")
    if not guide["won"] or guide["sha256"] != sha or guide["chapters"] != chapters:
        raise ValueError("Visible guide disagrees with the verified cartridge")
    return {"rom_sram_bytes": 0, "guide_won": True, "chapters": chapters}


def handoff(folder, rom, info, evidence):
    saves = [
        f.name
        for f in folder.iterdir()
        if f.suffix.lower() in (".sav", ".sram", ".ram", ".rtc", ".srm")
    ]
    return {
        "rom_ready": True,
        "hardware_checked": False,
        "written": False,
        "romPath": str(rom),
        "expectedSha256": info["sha256"],
        "expectedSizeBytes": info["bytes"],
        "mapper": info["mapper"],
        **evidence,
        "local_saves_untouched": sorted(saves),
        "confirmation_required": True,
        "warning": "Flashing erases existing cartridge game data. Saves may be lost. No backup is made.",
        "handoff": [
            "Use ModRetro Chromatic rom_inspect and match the exact path, SHA-256 and size.",
            "Discover and select the intended device. Never assume player 1. Check cartridge capacity and protect existing SRAM first.",
            "Identify the selected device and ROM to the owner. Confirm their write request and explicit acceptance of the loss warning for this device.",
            "Only then use the plugin flash tool with a fresh device token and unique request ID. Check the original operation status. Never retry an uncertain write.",
            "Verify boot and controls on the device separately.",
        ],
    }

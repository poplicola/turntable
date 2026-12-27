"""Check a Turntable ROM, replay it in isolation and prepare a handheld test."""

import base64
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
from pathlib import Path
import sys

BANK = 16384
KEYS = set("a b start select left right up down".split())


def identify(data):
    from channel.link import checksums, validate
    from islands import verify_header

    if len(data) not in (32768, 32 * BANK, 64 * BANK, 128 * BANK, 256 * BANK, 512 * BANK):
        raise ValueError("Expected a Horizon .gbc file")
    if data[323] != 192 or (32768 << data[328]) != len(data):
        raise ValueError("Header does not match the size or color mode")
    buf = bytearray(data)
    checksums(buf)
    if data != buf:
        raise ValueError("Cartridge checksum mismatch")
    banks = len(data) // BANK
    if banks == 2:
        validate(data)
        return "Race", 3, 3, "courses"
    if banks in (32, 64) and data[0x4020:0x4028] == b"TTFLY001":
        from instruments import flights
        return "Flightway",len(flights(data)["routes"]),6,"routes"
    if banks==512:
        if data[327]!=25 or data[329]!=0 or data[0x4030:0x4038]!=b"TTDEPTH1":
            raise ValueError("Expected a Depths cartridge")
        n=data[0x4010]
        if not 1<=n<=5:
            raise ValueError("Expected 1–5 nights")
        return "Depths",n,5,"nights"
    if data[327] != 27 or data[329] != 2:
        raise ValueError("Expected MBC5 with battery RAM")
    if data[0x8001:0x8009] == b"TTARCADE":
        n = data[0x8000]
        cap = (banks - 4) // 16
        if not 1 <= n <= cap:
            raise ValueError("Too many boards for this cartridge")
        return "Boards", n, cap, "stages"
    verify_header(data)
    n = data[data.index(b"TTRUN128", 0, BANK) + 9]
    cap = 2 if banks == 128 else 5
    if not 1 <= n <= cap:
        raise ValueError("Island count does not fit")
    return "Islands", n, cap, "islands"


def read(path):
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError(f"Unexpected file size for {path.name}")
    return json.loads(path.read_bytes())


def plan(root, family, digest, count, boot, alternate=False):
    if boot:
        return [{"frames": 210, "buttons": ""}], [{"frame": 210, "label": "Title"}]
    src = root / "replay" if family == "Islands" else root
    if alternate:
        src = src / "alternate"
    manifest = root / "SHA256.txt"
    if not manifest.is_file() or not (src / "inputs.json").is_file():
        raise ValueError(
            "Use a verified build with its replay, or add --boot for a standalone ROM."
        )
    if manifest.read_text().split()[:1] != [digest]:
        raise ValueError("ROM differs from SHA256.txt. Rebuild before testing.")
    inputs = read(src / "inputs.json")
    if not inputs or not isinstance(inputs, list):
        raise ValueError("Empty button replay")
    total = 0
    for event in inputs:
        frames = event["frames"]
        if (
            type(frames) is not int
            or not 1 <= frames <= 300000
            or not set(event["buttons"].split()) <= KEYS
        ):
            raise ValueError("Invalid input length or buttons")
        total += frames
    if total > 300000:
        raise ValueError("Replay exceeds 300000 frames")
    if family=="Flightway":
        meta=read(root/"results.json")
        if meta["sha256"]!=digest or meta["frames"]!=total or len(meta["routes"])!=count:
            raise ValueError("Flight replay differs from the build")
        rows=[dict(frame=205,label="Title")]
        at=205
        for i,r in enumerate(meta["routes"]):
            if at!=r["start"]:
                raise ValueError("Flight start differs from the recording")
            rows.append(dict(frame=at+24,label=r["name"],course=i))
            at+=r["frames"]
            # Each passenger requires a pickup and a delivery in the flight counter.
            score = 2 * r["pilots"] if "pilots" in r else r["rings"]
            rows.append(dict(frame=at,label="Landing",course=i,score=score,points=r["points"]))
        if at!=total:
            raise ValueError("Flight duration differs from replay")
    elif family=="Depths":
        rows=read(root/"checkpoints.json")
        meta=read(root/"verified.json")
        if (meta["sha256"]!=digest or meta["frames"]!=total or meta["checks"]!=len(rows)
                or len(meta["nights"])!=count or any(len(r["state"])!=7 for r in rows)):
            raise ValueError("Dungeon replay differs from the build")
        if [r["state"][:2] for r in rows if r["label"]=="win"]!=[[2,i] for i in range(count)]:
            raise ValueError("Missing nights in the dungeon replay")
    elif family == "Race":
        at = 205
        rows = [dict(frame=at, label="Title")]
        results = read(root / "results.json")
        if len(results) != count:
            raise ValueError("Incomplete race results")
        for i, course in enumerate(results):
            rows.append(dict(frame=at + 120, label=course["name"], course=i))
            at += course["frames"] + 66
            rows.append(dict(frame=at, label="Finish", course=i, score=course["score"]))
        if at != total:
            raise ValueError("Race replay length mismatch")
    else:
        rows = read(src / "checkpoints.json")
        boards = family == "Boards"
        if not boards:
            meta = read(root / "replay" / "verified.json")
            trip = meta["alternate"] if alternate else meta
            if (
                meta["sha256"] != digest
                or trip["frames"] != total
                or trip["checks"] != len(rows)
            ):
                raise ValueError("Island replay differs from the build")
            if alternate:
                if [r["chapter"] for r in rows if r["label"] == "win"] != trip[
                    "islands"
                ]:
                    raise ValueError("Alternate guide visited the wrong islands")
            else:
                count = meta["missions"]
        wins = [r for r in rows if r["label"] == ("clear" if boards else "win")]
        if len(wins) != count or not count or any(r["state"][0] != 2 for r in wins):
            raise ValueError("Missing stage clears")
        for r in rows:
            if len(r["state"]) != (29 if boards else 4):
                raise ValueError("Invalid checkpoint data")
    if not rows or any(
        type(r["frame"]) is not int or not 0 < r["frame"] <= total for r in rows
    ):
        raise ValueError("Checkpoint is outside the replay")
    return inputs, rows


def replay(data, inputs, rows):
    from pyboy import PyBoy
    from PIL import Image

    gb = PyBoy(
        BytesIO(data),
        window="null",
        sound_emulated=True,
        sound_sample_rate=48000,
        ram_file=BytesIO(b"\xff" * 8192),
    )
    gb.set_emulation_speed(0)
    stops = {}
    for r in rows:
        stops.setdefault(r["frame"], []).append(r)
    held = set()
    f = 0
    save = BytesIO()
    pix, apu = sha256(), sha256()
    examples = []
    seen = set()
    try:
        for action in inputs:
            keys = set(action["buttons"].split())
            for k in sorted(held - keys):
                gb.button_release(k)
            for k in sorted(keys - held):
                gb.button_press(k)
            held = keys
            for _ in range(action["frames"]):
                gb.tick(1, True, True)
                f += 1
                pix.update(gb.screen.ndarray[:, :, :3].tobytes())
                apu.update(gb.sound.ndarray.tobytes())
                for row in stops.get(f, ()):
                    m = gb.memory
                    label = str(row["label"])
                    if "chapter" in row and m[0xC51B] + 1 != row["chapter"]:
                        raise ValueError(f"Unexpected island at frame {f}")
                    if "state" in row:
                        want = row["state"]
                        if list(m[0xC500 : 0xC500 + len(want)]) != want:
                            raise ValueError(f"{label} state differs at frame {f}")
                    if "course" in row:
                        if (
                            m[0xC507] != row["course"]
                            or m[0xC500] != (3 if "score" in row else 1)
                            or ("score" in row and m[0xC505] != row["score"])
                        ):
                            kind = "flight" if data[0x4020:0x4028] == b"TTFLY001" else "race"
                            raise ValueError(f"Unexpected {kind} result at frame {f}")
                        if "points" in row and m[0xc510]+256*m[0xc511]!=row["points"]:
                            raise ValueError(f"Unexpected flight score at frame {f}")
                    im = Image.fromarray(gb.screen.ndarray[:, :, :3])
                    if len(im.getcolors(23040)) < 4 and f <= 210:
                        raise ValueError("No color title at boot")
                    if label not in seen and len(examples) < 10:
                        out = BytesIO()
                        im.save(out, "PNG")
                        examples.append(
                            dict(
                                frame=f,
                                label=label,
                                image=base64.b64encode(out.getvalue()).decode(),
                            )
                        )
                    seen.add(label)
    finally:
        gb.stop(ram_file=save)
    return dict(
        frames=f,
        checks=len(rows),
        video=pix.hexdigest(),
        audio=apu.hexdigest(),
        save=sha256(save.getvalue()).hexdigest() if save.tell() else None,
    ), examples


def check(rom, boot=False):
    if rom.stat().st_size > 512 * BANK:
        raise ValueError("Expected a Horizon ROM up to 8 MiB")
    data = rom.read_bytes()
    digest = sha256(data).hexdigest()
    kind, count, cap, unit = identify(data)
    inputs, rows = plan(rom.parent, kind, digest, count, boot)
    marks, examples = replay(data, inputs, rows)
    other = None
    if not boot and kind == "Islands":
        from quest import OFFSET

        start = len(data) - 3 * BANK + OFFSET
        if data[start] == 1:
            sequence, stops = plan(
                rom.parent, kind, digest, count, False, alternate=True
            )
            if [r["chapter"] - 1 for r in stops if r["label"] == "win"] != list(
                data[start + 6 : start + 6 + count]
            ):
                raise ValueError("Alternate itinerary differs from the cartridge.")
            other, _ = replay(data, sequence, stops)
            other["inputs"] = sha256(
                json.dumps(sequence, sort_keys=True).encode()
            ).hexdigest()
            other["islands"] = [r["chapter"] for r in stops if r["label"] == "win"]
            other["guide"] = (
                data[start + 20 : start + 29].split(b"\0")[0].decode("ascii")
            )
    return dict(
        alternate=other,
        schema=1,
        rom=rom.name,
        sha256=digest,
        kind=kind,
        count=count,
        capacity=cap,
        unit=unit,
        banks=len(data) // BANK,
        mode="boot" if boot else "replay",
        pyboy=version("pyboy"),
        inputs=sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest(),
        **marks,
    ), examples


def differences(old, new):
    if (
        old.get("schema") != 1
        or old.get("mode") != new["mode"]
        or old.get("kind") != new["kind"]
    ):
        raise ValueError("Compare reports for the same game type and test mode")
    return [
        key
        for key in (
            "pyboy",
            "banks",
            "count",
            "inputs",
            "frames",
            "checks",
            "video",
            "audio",
            "save",
            "sha256",
            "alternate",
        )
        if old.get(key) != new[key]
    ]


def run(args):
    from workshop import next_build

    try:
        result, shots = check(args.rom, args.boot)
        diff = differences(read(args.against), result) if args.against else None
        template = Path(__file__).with_name("handheld.html").read_text(encoding="utf8")
        payload = json.dumps(dict(report=result, shots=shots, changes=diff)).replace(
            "<", "\\u003c"
        )
        out = next_build(args.out or args.rom.parent / "cart-tests")
        (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        (out / "Handheld.html").write_text(
            template.replace("__EVIDENCE__", payload), encoding="utf8"
        )
    except (TypeError, IndexError, KeyError, AttributeError) as exc:
        raise ValueError("Invalid replay or baseline. Use a fresh build.") from exc
    print(
        result["kind"],
        result["count"],
        result["unit"].removesuffix("s") if result["count"] == 1 else result["unit"],
        "• capacity",
        result["capacity"],
        "•",
        result["banks"],
        "banks",
    )
    print(
        result["frames"],
        "frames •",
        result["checks"],
        "PyBoy checkpoints • hardware untested",
    )
    if result["alternate"]:
        print(
            "Second guide",
            result["alternate"]["guide"],
            "•",
            result["alternate"]["checks"],
            "additional checkpoints",
        )
    print((out / "Handheld.html").resolve())
    if diff is not None:
        print("Changed fields", ", ".join(diff) if diff else "none")
        if diff:
            sys.exit(2)

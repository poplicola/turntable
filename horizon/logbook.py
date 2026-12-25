"""A local, self-contained gallery built only from recorded emulator screens."""

from base64 import b64encode
from io import BytesIO
import json
from html import escape
from pathlib import Path
from PIL import Image


def objective(entry):
    if "course" in entry:
        return "Match height and direction at each ring. Hold B and tap left or right to turn."
    if "shots" in entry:
        return f"Face the Wyrm and tap A on gold. Land {entry['shots']} hits to win."
    if "gust_period" in entry:
        return "Hold B and tap A to fly. Change height with B and up or down. Hold A against the wind."
    if entry.get("rides"):
        return "Board at the dock with A. The cable car counts toward your walking distance."
    if entry.get("medal") == "land":
        return "Once flight opens, hold B and tap A to take off. Tap A over open ground to land."
    if entry.get("medal") == "three_turns":
        return "Cross each bridge at the right angle. Use three turns or fewer to earn the medal."
    return "Follow the guide to each pickup and the gate. Select toggles the guide."


def sheet(rom, details, proof):
    folder = rom.parent
    shots = json.loads((folder / "replay/checkpoints.json").read_text())
    with Image.open(folder / "replay/play.png") as image:
        data = []
        count = sum(d["voyage"] == "day" for d in details)
        for j, entry in enumerate(details):
            trip = entry["voyage"]
            row = dict(
                i=j % count + 1,
                trip=trip,
                name=entry["title"],
                moves=entry["moves"],
                turns=entry["quarter_turns"],
                hint=objective(entry),
                frames=[],
            )
            for i, shot in enumerate(shots):
                mode = "sky" if shot["sky"] else "night" if shot["night"] else "day"
                if shot["chapter"] != row["i"] or mode != trip:
                    continue
                x, y = 160 * (i % 5), 144 * (i // 5)
                buf = BytesIO()
                image.crop((x, y, x + 160, y + 144)).save(buf, "PNG")
                row["frames"].append(
                    [
                        shot["label"],
                        shot["frame"],
                        b64encode(buf.getvalue()).decode("ascii"),
                    ]
                )
            preferred = ["locked", "cable", "glide", "rings", "path", "launch", "start"]
            row["focus"] = min(
                range(len(row["frames"])),
                key=lambda k: (
                    preferred.index(row["frames"][k][0])
                    if row["frames"][k][0] in preferred
                    else 90
                ),
            )
            data.append(row)
    page = Path(__file__).with_name("logbook.html").read_text(encoding="utf-8")
    values = dict(
        title=escape(details[0]["title"].title()),
        rom=escape(rom.name),
        count=str(len(data)),
        frames=f"{proof['frames']:,}",
        data=json.dumps(data, separators=(",", ":")).replace("<", "\\u003c"),
    )
    for name, value in values.items():
        page = page.replace("@@" + name + "@@", value)
    out = folder / "Logbook.html"
    out.write_text(page, encoding="utf-8")
    return out

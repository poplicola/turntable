"""A local, self-contained gallery built only from recorded emulator screens."""

from base64 import b64encode
from io import BytesIO
import json
from html import escape
from pathlib import Path
from PIL import Image


def objective(entry, guide=0):
    info = entry.get("quest")
    if info:
        contact = info["npc"].title()
        if "gust_period" in entry:
            return "Hold B and tap A to launch. When you hear the wind rise, hold A to brace. Match each ring's height with B and Up or Down."
        if info["routes"][guide] == 1:
            partner = info.get("partners", ["Guide A", "Guide B"])[guide].title()
            perk = "takes the first hit" if guide else "gives you more time to react"
            return (
                f"Follow the arrow to {contact}. Preview {partner} with {'B' if guide else 'A'} "
                f"and tap A to choose. Your guide {perk}. Press Start, then Right to see your bag."
            )
        if "shots" in entry:
            return (
                "Follow the pulsing arrow around the ledge if the gate looks close. "
                "Hold B and turn to aim. Tap A on gold, then B to block the fire. "
                "One block rearms your next ward."
            )
        move = {"moth": "tap Up to dodge", "claw": "tap B to block"}.get(info["enemy"])
        if move:
            tip = f"Meet {contact}. Wait for the dive, {move}, then tap A to strike."
            if entry.get("rides"):
                tip += " Tap A at the dock to board the lift."
            return tip

    if "course" in entry:
        return "Match height and direction at each ring. Hold B and tap left or right to turn."
    if "shots" in entry:
        return f"Face the Wyrm and tap A on gold. Land {entry['shots']} hits to win."
    if "gust_period" in entry:
        return "Hold B and tap A to fly. Change height with B and up or down. Hold A against the wind."
    if entry.get("rides"):
        return "Board at the dock with A. The cable car counts toward your walking distance."
    if entry.get("medal") == "land":
        return "Look for the flight hint on solid ground. Hold B and tap A to launch. Press A over clear ground to earn the landing medal."
    if entry.get("medal") == "three_turns":
        return "Cross each bridge at the right angle. Use three turns or fewer to earn the medal."
    return "Follow the guide to each pickup and the gate. Select toggles the guide."


def gallery(replay, details, guide=0):
    shots = json.loads((replay / "checkpoints.json").read_text())
    with Image.open(replay / "play.png") as image:
        data = []
        count = sum(d["voyage"] == "day" for d in details)
        for j, entry in enumerate(details):
            trip = entry["voyage"]
            row = dict(
                i=j % count + 1,
                trip="alternate" if guide else trip,
                name=entry["title"],
                moves=entry["moves"],
                turns=entry["quarter_turns"],
                hint=objective(entry, guide),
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
            if "quest" in entry:
                if j == 0:
                    preferred.insert(0, "route" if guide else "start")
                elif "shots" in entry:
                    preferred.insert(0, "fire")
                elif not entry.get("rides"):
                    preferred.insert(0, "dive")
            row["focus"] = min(
                range(len(row["frames"])),
                key=lambda k: (
                    preferred.index(row["frames"][k][0])
                    if row["frames"][k][0] in preferred
                    else 90
                ),
            )
            data.append(row)
    # Use the recorded visit order. The island number stays stable when
    # a player switches guides or looks at the same place after dark.
    return sorted(data, key=lambda row: row["frames"][0][1])


def sheet(rom, details, proof):
    folder = rom.parent
    data = gallery(folder / "replay", details)
    trips = {"day": "Day voyage"}
    visits, frames = str(len(data)), proof["frames"]
    if "alternate" in proof:
        days = [d for d in details if d["voyage"] == "day"]
        guides = days[0]["quest"].get("partners", ["Day voyage", proof["alternate"]["partner"]])
        trips.update(day=guides[0].title(), alternate=guides[1].title())
        second = gallery(folder / "replay/alternate", days, guide=1)
        data.extend(second)
        visits += f" missions + {len(second)} alternate stops"
        frames += proof["alternate"]["frames"]
    else:
        visits += " mission" if len(data) == 1 else " missions"
    trips.update(night="Night voyage", sky="Sky trials")
    page = Path(__file__).with_name("logbook.html").read_text(encoding="utf-8")
    values = dict(
        title=escape(details[0]["title"].title()),
        rom=escape(rom.name),
        count=visits,
        frames=f"{frames:,}",
        trips=json.dumps(trips).replace("<", "\\u003c"),
        data=json.dumps(data, separators=(",", ":")).replace("<", "\\u003c"),
    )
    for name, value in values.items():
        page = page.replace("@@" + name + "@@", value)
    out = folder / "Logbook.html"
    out.write_text(page, encoding="utf-8")
    return out

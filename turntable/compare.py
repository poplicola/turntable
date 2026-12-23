"""Compare measured scene budgets and screenshots for two builds."""

import json
from pathlib import Path

from PIL import Image, ImageDraw

from .build import dump, staging


def compare(before, after, output):
    docs = []
    posters = []
    for folder in (Path(before), Path(after)):
        result = json.loads((folder / "report.json").read_text(encoding="utf-8"))
        info = {
            k: result[k]
            for k in ("title", "views", "peak_patterns", "mean_color_error", "shortest_steps")
        }
        if result.get("rom"):
            info["rom_bytes"] = result["rom"]["bytes"]
        if result.get("gameplay"):
            info["turn_frames"] = result["gameplay"]["turn_frames"]
        docs.append(info)
        with Image.open(folder / "island.png") as im:
            if im.size != (256, 224):
                raise ValueError("Expected Turntable 256 x 224 panoramas")
            posters.append(im.convert("RGB"))
    pair = Image.new("RGB", (528, 260), "#13232a")
    draw = ImageDraw.Draw(pair)
    for i, (doc, image) in enumerate(zip(docs, posters)):
        pair.paste(image, (4 + i * 264, 32))
        draw.text(
            (10 + i * 264, 10),
            ("A" if not i else "B") + "    " + doc["title"] + "    " + str(doc["views"]) + " VIEWS",
            fill="#fff5de",
        )
    result = {"before": docs[0], "after": docs[1]}
    with staging(output) as dest:
        dump(dest / "comparison.json", result)
        pair.resize((1056, 520), Image.Resampling.NEAREST).save(dest / "comparison.png")
    return result

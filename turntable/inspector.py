"""Bundle the packed panorama, projected foot points and world editor offline."""

import json
from base64 import b64encode
from io import BytesIO
from pathlib import Path


def write_inspector(path, world, frames, stats, pages=None, cores=None):
    """Write a portable HTML document, with no server or adjacent files needed."""
    from .cinema import lenses, track

    if not len(frames) == len(stats) == sum(1 for _ in lenses(world)):
        raise ValueError("Inspector requires one image and report per view")
    views = []
    for (frame, positions), info in zip(frames, stats, strict=True):
        if frame.size != (256, 224) or positions.shape != (225, 2):
            raise ValueError("Expected a 256 × 224 frame and 225 projected positions")
        png = BytesIO()
        frame.save(png, format="PNG")
        views.append(
            {
                "png": b64encode(png.getvalue()).decode("ascii"),
                "xy": positions.tolist(),
                "actors": list(pages[len(views)][6146:6371]) if pages else None,
                "tiles": int(info["tiles"]),
                "error": float(info["error"]),
            }
        )

    # JSON lives inside a script element. Keep the end tag impossible in the payload.
    root = Path(__file__).parent
    from .cartridge import NOTICE

    kit = None
    modules = []
    if pages and cores:
        from .create import EXAMPLES, example

        kit = {
            "pages": [b64encode(p).decode("ascii") for p in pages],
            "cores": {**cores, "notice": NOTICE.decode("ascii")},
            "examples": {name: example(name) for name in EXAMPLES},
        }
        modules = [
            (root / name).read_text(encoding="utf-8")
            for name in ("terrain.js", "pack.js", "export.js")
        ]
    payload = json.dumps(
        {
            "world": world,
            "views": views,
            "kit": kit,
            "film": list(track(world, pages)) if pages else [],
        },
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).replace("<", r"\u003c")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    template = template.replace("@@LICENSE@@", NOTICE.decode("ascii"))
    template = template.replace("@@MODULES@@", "\n;\n".join(modules))
    template = template.replace(
        "@@STUDIO@@", (root / "studio.js").read_text(encoding="utf-8") if kit else ""
    )
    Path(path).write_text(template.replace("@@WORLD@@", payload), encoding="utf-8")

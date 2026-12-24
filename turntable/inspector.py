"""Bundle the packed panorama, projected foot points and world editor offline."""

import json
import zlib
from base64 import b64decode, b64encode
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
    from . import __version__
    from .cartridge import NOTICE
    from .music import songbook

    kit = None
    modules = [(root / "export.js").read_text(encoding="utf-8")]
    if pages and cores:
        from .cartridge import resources
        from .create import EXAMPLES, example
        from .world import load

        def adventure_core(name):
            data = zlib.decompress(b64decode((root / f"{name}.b64").read_bytes()))
            return b64encode(data).decode("ascii")

        kit = {
            "adventure": {
                name: adventure_core(name) for name in ("compact", "adventure", "trio", "dual")
            },
            "castle": json.loads((root / "castle.json").read_text(encoding="utf-8")),
            "pages": [b64encode(p).decode("ascii") for p in pages],
            "cores": {**cores, "notice": NOTICE.decode("ascii")},
            "examples": {name: example(name) for name in EXAMPLES},
            "trip": [load(resources("examples") / f"duck-{i}.json") for i in (1, 2, 3)],
        }
        modules.extend(
            (root / name).read_text(encoding="utf-8") for name in ("terrain.js", "pack.js")
        )
    payload = json.dumps(
        {
            "world": world,
            "songbook": songbook(),
            "views": views,
            "kit": kit,
            "film": list(track(world, pages)) if pages else [],
        },
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).replace("<", r"\u003c")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    template = template.replace("@@VERSION@@", __version__)
    template = template.replace("@@LICENSE@@", NOTICE.decode("ascii"))
    template = template.replace("@@MODULES@@", "\n;\n".join(modules))
    studio = ("studio.js", "journey.js", "trio.js", "adventure.js", "workshop.js") if kit else ()
    template = template.replace(
        "@@STUDIO@@", "\n;\n".join((root / name).read_text(encoding="utf-8") for name in studio)
    )
    template = template.replace("@@MUSIC@@", (root / "music.js").read_text(encoding="utf-8"))
    Path(path).write_text(template.replace("@@WORLD@@", payload), encoding="utf-8")

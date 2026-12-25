"""Package a self-contained offline course editor with a patchable CGB image."""

import json, base64
from .course import HERE, defaults, LIGHTS, as_color
from .artwork import PENS

from .build import cartridge


def write(out, courses=None):
    base = defaults()
    if courses is None:
        courses = base
    data = cartridge(courses)
    viewer = json.loads((HERE / "runtime.json").read_text())["viewer"]
    from soundtrack import LIGHT, THEMES, RACE_OFFSET, compile_track

    configuration = dict(
        music={k: list(compile_track(k, k)) for k in THEMES},
        roots={k: v[2] for k, v in THEMES.items()},
        lights=LIGHT,
        songOffset=RACE_OFFSET,
        courses=courses,
        defaults=base,
        **viewer,
        palette={k: [as_color(c) for row in colors for c in row] for k, colors in LIGHTS.items()},
        inks=[as_color(c) for row in PENS for c in row],
        rom=base64.b64encode(data).decode(),
    )
    template = (HERE / "editor.html").read_text()
    with out.open("x", encoding="utf-8") as f:
        f.write(template.replace("/*KIT*/", json.dumps(configuration, separators=(",", ":"))))
    return out

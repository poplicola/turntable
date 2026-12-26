"""Package a self-contained offline course editor with a patchable CGB image."""

import json, base64, re
from .course import HERE, defaults, LIGHTS, as_color
from .artwork import PENS

from .build import cartridge


def preview_tables():
    """Bundle the same pitch, timbre and arrangement tables as the ROM."""
    source=(HERE.parent / "runtime" / "score.h").read_text()
    def values(name):
        match=re.search(rf"\b{name}\[.*?=\s*\{{(.*?)\}};",source,re.S)
        if not match:
            raise ValueError(f"Missing score table {name}")
        return [int(n,0) for n in re.findall(r"0x[0-9a-fA-F]+|[0-9]+",match[1])]
    return {
        "pitches": values("pitches"),
        "waves": values("score_colors"),
        "timbres": values("score_timbre"),
        "beats": values("score_rhythms"),
        "intro": values("score_overture"),
        "win": values("score_reprise"),
        "ending": values("score_sprint"),
    }


def audio_kit():
    from soundtrack import LIGHT, THEMES, compile_track, TONES, GROOVES

    return dict(
        parts=preview_tables(),
        tones=TONES, grooves=GROOVES,
        music={k: list(compile_track(k, k)) for k in THEMES},
        roots={k: v[2] for k, v in THEMES.items()},
        lights=LIGHT,
    )


def render_editor(template, configuration):
    # The page may contain untrusted JSON. Keep '<' out of the script data.
    data = json.dumps(configuration, separators=(",", ":"), allow_nan=False)
    script = (HERE / "score.js").read_text(encoding="utf-8")
    return template.replace("/*VOICE*/", script).replace("/*KIT*/", data.replace("<", "\\u003c"))


def write(out, courses=None):
    base = defaults()
    if courses is None:
        courses = base
    data = cartridge(courses)
    viewer = json.loads((HERE / "runtime.json").read_text())["viewer"]
    from soundtrack import RACE_OFFSET

    configuration = dict(
        **audio_kit(),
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
        from consolekit import inject
        html = render_editor(template, configuration)
        f.write(inject(html,"<button class=primary id=export>", "()=>{hush();stop();return build()}"))
    return out

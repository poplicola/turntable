"""Build a self-contained Flightway course authoring page."""

import base64
import json
from pathlib import Path

import consolekit
from channel.editor import audio_kit
from firmament import build, routes, world

HERE = Path(__file__).resolve().parent


def configuration(source):
    routes.check(source)
    # Always start from all three stock slots so reverting an edited route
    # or loading another project restores its original scenery.
    stock = dict(title=source["title"], routes=[
        {k: v for k, v in route.items() if k != "world"} for route in source["routes"]
    ])
    return dict(
        landscape=world.settings(),
        source=source,
        voices=audio_kit(),
        lights=list(routes.LIGHTS),
        themes=routes.THEMES,
        rom=base64.b64encode(build.cartridge(stock)).decode("ascii"),
    )


def write(out, seed="142", spec=None):
    if out.exists():
        raise FileExistsError("Choose a new path for the editor")
    settings = configuration(routes.generate(seed) if spec is None else spec)
    page = (HERE / "hangar.html").read_text(encoding="utf-8")
    for name in ("../channel/score.js", "flight.js", "world.js", "paint.js", "editor.js"):
        page = page.replace(
            "/*" + name + "*/", (HERE / name).read_text(encoding="utf-8")
        )
    page = page.replace(
        "/*configuration*/",
        json.dumps(settings, separators=(",", ":")).replace("<", r"\u003c"),
    )
    page = consolekit.inject(
        page,
        '<button id="export">',
        """()=>{
        stopFlight();
        return assemble(project);
    }""",
    )
    out.parent.mkdir(exist_ok=True, parents=True)
    with out.open("x", encoding="utf-8") as f:
        f.write(page)
    print("Open", out.resolve())

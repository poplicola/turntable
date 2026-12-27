"""Build a self-contained Flightway course authoring page."""

import base64
import json
from pathlib import Path

import consolekit
from channel.editor import audio_kit
from firmament import build, rescue, routes, world

HERE = Path(__file__).resolve().parent


def configuration(source):
    plan = rescue.flight(source) if isinstance(source, dict) and source.get("mission") == "rescue" else source
    routes.check(plan)
    # Always start from all three stock slots so reverting an edited route
    # or loading another project restores its original scenery.
    stock = dict(title=source["title"], routes=[
        {k: v for k, v in route.items() if k not in ("world", "hover")} for route in plan["routes"]
    ])
    rescue_stock = rescue.generate()
    for route in rescue_stock["routes"]:
        route.pop("world", None)
    return dict(
        landscape=world.settings(),
        source=source,
        voices=audio_kit(),
        lights=list(routes.LIGHTS),
        themes=routes.THEMES,
        rom=base64.b64encode(build.cartridge(stock)).decode("ascii"),
        rescueRom=base64.b64encode(rescue.cartridge(rescue_stock)).decode("ascii"),
    )


def write(out, seed="142", spec=None, *, mission="rings"):
    if mission not in ("rings", "rescue"):
        raise ValueError("Choose rings or rescue")
    if out.exists():
        raise FileExistsError("Choose a new path for the editor")
    settings = configuration((rescue.generate(seed) if mission == "rescue" else routes.generate(seed)) if spec is None else spec)
    page = (HERE / "hangar.html").read_text(encoding="utf-8")
    for name in ("../channel/score.js", "flight.js", "world.js", "mission.js", "paint.js", "inspect.js", "editor.js"):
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
